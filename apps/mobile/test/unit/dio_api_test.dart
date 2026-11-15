import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/dio_api.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/secure_store.dart';

import '../support/fakes.dart';

typedef Handler = ResponseBody Function(RequestOptions options);

/// Answers HTTP requests in-process and remembers them.
class FakeAdapter implements HttpClientAdapter {
  FakeAdapter(this.handler);

  final Handler handler;
  final requests = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    return handler(options);
  }

  @override
  void close({bool force = false}) {}
}

ResponseBody json(Object? body, [int status = 200]) => ResponseBody.fromString(
  jsonEncode(body),
  status,
  headers: {
    Headers.contentTypeHeader: ['application/json'],
  },
);

String jwt(DateTime expires) {
  String part(Map<String, Object> value) => base64Url.encode(utf8.encode(jsonEncode(value))).replaceAll('=', '');
  return '${part({'alg': 'HS256'})}.${part({'exp': expires.millisecondsSinceEpoch ~/ 1000, 'sub': 'u'})}.sig';
}

void main() {
  late TokenStore tokens;
  final fresh = jwt(DateTime.now().add(const Duration(minutes: 15)));

  setUp(() => tokens = TokenStore(MemorySecureStore()));

  DioSaathiApi api(FakeAdapter adapter, {void Function()? onSignedOut}) {
    final dio = Dio(BaseOptions(baseUrl: 'http://api.test'))..httpClientAdapter = adapter;
    return DioSaathiApi(dio, tokens, onSignedOut: onSignedOut);
  }

  test('sends the access token and parses the response', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter((_) => json(fixture('readiness')));
    final readiness = await api(adapter).readiness();
    expect(readiness.score, 62);
    expect(adapter.requests.single.headers['Authorization'], 'Bearer $fresh');
  });

  test('a 401 refreshes once and retries with the new token', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final renewed = jwt(DateTime.now().add(const Duration(minutes: 15)));
    var meCalls = 0;
    final adapter = FakeAdapter((options) {
      if (options.path == '/auth/refresh') {
        expect(options.data, {'refresh_token': 'r1'});
        return json({...fixtureMap('auth_verify'), 'access_token': renewed, 'refresh_token': 'r2'});
      }
      meCalls++;
      return meCalls == 1 ? json({'detail': 'Your session has expired.'}, 401) : json(fixture('me'));
    });
    final me = await api(adapter).me();
    expect(me.firstName, 'Rahul');
    expect(await tokens.refreshToken(), 'r2');
    expect(adapter.requests.last.headers['Authorization'], 'Bearer $renewed');
  });

  test('a token about to expire is refreshed before the call', () async {
    await tokens.save(access: jwt(DateTime.now().add(const Duration(seconds: 5))), refresh: 'r1');
    final renewed = jwt(DateTime.now().add(const Duration(minutes: 15)));
    final adapter = FakeAdapter(
      (options) => options.path == '/auth/refresh'
          ? json({...fixtureMap('auth_verify'), 'access_token': renewed, 'refresh_token': 'r2'})
          : json(fixture('me')),
    );
    await api(adapter).me();
    expect(adapter.requests.map((r) => r.path), ['/auth/refresh', '/me']);
    expect(adapter.requests.last.headers['Authorization'], 'Bearer $renewed');
  });

  test('a refused refresh signs the user out and clears the tokens', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    var signedOut = false;
    final adapter = FakeAdapter((_) => json({'detail': 'Sign in again.'}, 401));
    await expectLater(
      api(adapter, onSignedOut: () => signedOut = true).me(),
      throwsA(isA<ApiException>().having((e) => e.status, 'status', 401)),
    );
    expect(signedOut, isTrue);
    expect(await tokens.refreshToken(), isNull);
  });

  test('gateway denials keep their code for the screen to act on', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (_) => json({
        'detail': {'code': 'consent_required', 'message': 'Link your bank first.'},
      }, 409),
    );
    await expectLater(
      api(adapter).openCase('help'),
      throwsA(
        isA<ApiException>()
            .having((e) => e.code, 'code', 'consent_required')
            .having((e) => e.message, 'message', 'Link your bank first.'),
      ),
    );
  });

  test('a sign-in lockout carries its code and how long to wait; a wrong code, the tries left', () async {
    final locked = FakeAdapter(
      (_) => json({
        'detail': {'code': 'otp_locked', 'message': 'Too many attempts.', 'retry_after': 600},
      }, 429),
    );
    await expectLater(
      api(locked).verifyOtp('+910000000555', '000000'),
      throwsA(
        isA<ApiException>()
            .having((e) => e.code, 'code', 'otp_locked')
            .having((e) => e.status, 'status', 429)
            .having((e) => e.retryAfter, 'retryAfter', 600),
      ),
    );
    final wrong = FakeAdapter(
      (_) => json({
        'detail': {'code': 'otp_wrong', 'message': 'No.', 'attempts_left': 3},
      }, 400),
    );
    await expectLater(
      api(wrong).verifyOtp('+910000000555', '000000'),
      throwsA(isA<ApiException>().having((e) => e.attemptsLeft, 'attemptsLeft', 3)),
    );
    final sent = FakeAdapter((_) => json({'sent_to': '+91 ••••• 0555', 'resend_after_seconds': 45}, 202));
    expect((await api(sent).requestOtp('+910000000555')).resendAfterSeconds, 45);
  });

  test('validation errors show the first message', () {
    final error = translateError(
      DioException(
        requestOptions: RequestOptions(path: '/auth/otp/request'),
        response: Response(
          requestOptions: RequestOptions(path: '/auth/otp/request'),
          statusCode: 422,
          data: {
            'detail': [
              {'msg': 'Value error, Enter a 10-digit Indian mobile number.'},
            ],
          },
        ),
      ),
    );
    expect(error.message, contains('10-digit'));
    expect(error.status, 422);
  });

  test('no response means offline', () {
    final error = translateError(
      DioException(
        requestOptions: RequestOptions(path: '/me'),
        type: DioExceptionType.connectionError,
      ),
    );
    expect(error.offline, isTrue);
  });

  test('sign-in sends +91 numbers and stores the tokens', () async {
    final adapter = FakeAdapter(
      (options) => options.path == '/auth/otp/request' ? json({}, 202) : json(fixture('auth_verify')),
    );
    final client = api(adapter);
    await client.requestOtp('+910000000101', language: 'mr');
    expect(adapter.requests.first.data, {'phone': '+910000000101', 'language': 'mr'});
    expect(adapter.requests.first.headers.containsKey('Authorization'), isFalse);
    await client.verifyOtp('+910000000101', '123456');
    expect(await tokens.accessToken(), 'test-access-token');
  });

  test('chat: a message continues its conversation; rename and delete go by id', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('POST', '/assistant/messages') => json(fixture('assistant_car_2'), 201),
        ('GET', '/assistant/conversations') => json(fixture('assistant_conversations')),
        ('PATCH', _) => json(fixtureList('assistant_conversations').first),
        ('DELETE', _) => ResponseBody.fromString('', 204),
        _ => json(fixture('assistant_car_conversation')),
      },
    );
    final client = api(adapter);
    final turn = await client.sendMessage('8 lakh', conversationId: 'c1');
    expect(adapter.requests.last.data, {'text': '8 lakh', 'conversation_id': 'c1'});
    expect(turn.reply.actions.map((action) => action.route), ['afford', 'loans']);
    await client.sendMessage('hello');
    expect(adapter.requests.last.data, {'text': 'hello'});
    expect(await client.conversations(), hasLength(7));
    expect((await client.conversation('c1')).messages, hasLength(4));
    expect(adapter.requests.last.path, '/assistant/conversations/c1');
    await client.renameConversation('c1', 'Car plans');
    expect(adapter.requests.last.method, 'PATCH');
    expect(adapter.requests.last.data, {'title': 'Car plans'});
    await client.deleteConversation('c1');
    expect((adapter.requests.last.method, adapter.requests.last.path), ('DELETE', '/assistant/conversations/c1'));
  });

  test('goals: list, read, create, change (nulls kept, so a field can be cleared) and delete', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('GET', '/goals') => json(fixture('goals')),
        ('POST', '/goals') => json(fixture('goal'), 201),
        ('DELETE', _) => ResponseBody.fromString('', 204),
        _ => json(fixture('goal')),
      },
    );
    final client = api(adapter);
    expect((await client.listGoals()).map((goal) => goal.name), ['Emergency fund', 'Car']);
    expect((await client.getGoal('g1')).requiredMonthly, '7500.00');
    expect(adapter.requests.last.path, '/goals/g1');
    final fields = {'name': 'Car', 'type': 'vehicle', 'target_amount': '1000000', 'priority': 'medium'};
    await client.createGoal(fields);
    expect(adapter.requests.last.method, 'POST');
    expect(adapter.requests.last.data, fields);
    await client.updateGoal('g1', {'target_date': null, 'status': 'paused'});
    expect((adapter.requests.last.method, adapter.requests.last.path), ('PATCH', '/goals/g1'));
    expect(jsonEncode(adapter.requests.last.data), '{"target_date":null,"status":"paused"}');
    await client.deleteGoal('g1');
    expect((adapter.requests.last.method, adapter.requests.last.path), ('DELETE', '/goals/g1'));
  });

  test(
    'loans: the catalogue, a comparison (tenure only when chosen) and an afford check with what was typed',
    () async {
      await tokens.save(access: fresh, refresh: 'r1');
      final adapter = FakeAdapter(
        (options) => switch ((options.method, options.path)) {
          ('GET', '/lenders') => json(fixture('lenders')),
          ('GET', '/loans/compare') => json(fixture('loans_compare_car')),
          _ => json(fixture('afford_car')),
        },
      );
      final client = api(adapter);
      expect((await client.lenders()).lenders, hasLength(10));
      final comparison = await client.compareLoans('car', '640000', tenureMonths: 60);
      expect(adapter.requests.last.queryParameters, {'category': 'car', 'amount': '640000', 'tenure_months': 60});
      expect(comparison.quotes.first.lenderName, 'State Bank of India');
      await client.compareLoans('home', '5000000');
      expect(adapter.requests.last.queryParameters, {'category': 'home', 'amount': '5000000'});
      final result = await client.afford(const AffordRequest(item: 'car', price: '800000', monthlyIncome: '92000'));
      expect((adapter.requests.last.method, adapter.requests.last.path), ('POST', '/afford'));
      expect(adapter.requests.last.data, {'item': 'car', 'price': '800000', 'monthly_income': '92000'});
      expect(result.verdict, 'not_now');
    },
  );

  test("a goal the server refuses (422) carries the server's message", () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter((_) => json({'detail': 'Choose a target date after today.'}, 422));
    await expectLater(
      api(adapter).createGoal({'name': 'Car'}),
      throwsA(
        isA<ApiException>()
            .having((error) => error.status, 'status', 422)
            .having((error) => error.message, 'message', 'Choose a target date after today.'),
      ),
    );
  });

  test('voice requests carry the consent flag; read-aloud returns the audio bytes and type', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => options.path == '/speech/speak'
          ? ResponseBody.fromBytes(
              [0x52, 0x49, 0x46, 0x46],
              200,
              headers: {
                Headers.contentTypeHeader: ['audio/wav'],
              },
            )
          : json({'text': 'hello', 'language': 'hi', 'provider': 'sarvam', 'language_code': 'hi-IN'}),
    );
    final transcript = await api(adapter).transcribe([1, 2, 3], languageHint: 'hi', consent: true);
    expect((transcript.text, transcript.languageCode), ('hello', 'hi-IN'));
    final form = adapter.requests.first.data as FormData;
    expect(Map.fromEntries(form.fields), {'language_hint': 'hi', 'consent_to_process_voice': 'true'});

    final clip = await api(adapter).speak('Your plan is ready.', language: 'hi', consent: true);
    expect(clip.bytes, [0x52, 0x49, 0x46, 0x46]);
    expect(clip.mimeType, 'audio/wav');
    expect(adapter.requests.last.data, {
      'text': 'Your plan is ready.',
      'language': 'hi',
      'consent_to_process_voice': true,
    });
  });

  test("a refused read-aloud carries the server's code and message", () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (_) => json({
        'detail': {'code': 'voice_consent_required', 'message': 'Allow Saathi first.'},
      }, 403),
    );
    await expectLater(
      api(adapter).speak('hello', language: 'en'),
      throwsA(
        isA<ApiException>()
            .having((error) => error.code, 'code', 'voice_consent_required')
            .having((error) => error.message, 'message', 'Allow Saathi first.'),
      ),
    );
  });

  test('reads the expiry from a JWT without verifying it', () {
    final now = DateTime.now();
    expect(secondsUntilExpiry(jwt(now.add(const Duration(seconds: 90))), now), inInclusiveRange(89, 90));
    expect(secondsUntilExpiry('not-a-jwt', now), isNull);
  });
}
