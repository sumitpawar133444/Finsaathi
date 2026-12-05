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

  test('statement uploads go as multipart with the consent flag; 415 carries the status', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('POST', '/imports') => json(fixture('import_detail'), 201),
        ('DELETE', _) => json({
          'id': 'x',
          'deleted': {'transactions': 19, 'file': true},
        }),
        _ => json(fixture('imports')),
      },
    );
    final client = api(adapter);
    final sent = <int>[];
    final result = await client.uploadImport(
      utf8.encode('a,b'),
      'sbi.csv',
      agree: true,
      onProgress: (done, _) => sent.add(done),
    );
    final form = adapter.requests.last.data as FormData;
    expect(Map.fromEntries(form.fields), {'agree': 'true'});
    expect(form.files.single.value.filename, 'sbi.csv');
    expect(form.files.single.value.contentType.toString(), 'text/csv');
    expect((result.rowsParsed, result.rowsUnreadable, result.unreadableRows.first.row), (19, 2, 28));
    expect(result.facts, hasLength(7));
    final list = await client.imports();
    expect((list.imports.single.bank, list.maxBytes), ('State Bank of India', 10485760));
    expect(await client.deleteImport('x'), 19);

    final refused = FakeAdapter((_) => json({'detail': "Images aren't supported."}, 415));
    await expectLater(
      api(refused).uploadImport([1], 'photo.jpg', agree: true),
      throwsA(isA<ApiException>().having((error) => error.status, 'status', 415)),
    );
  });

  test('PDF password, pasted SMS and subscription answers use the C2/C3/C5 endpoints', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('POST', '/imports') when (options.data as FormData).fields.every((field) => field.key != 'password') => json({
          'detail': 'This PDF is password-protected.',
          'code': 'pdf_password_required',
        }, 422),
        ('POST', '/imports') => json(fixture('import_needs_review'), 201),
        ('POST', '/imports/sms') => json(fixture('import_sms'), 201),
        ('GET', '/subscriptions') => json(fixture('subscriptions')),
        _ => json((fixtureMap('subscriptions')['subscriptions'] as List).first),
      },
    );
    final client = api(adapter);
    await expectLater(
      client.uploadImport([1], 'hdfc.pdf', agree: true),
      throwsA(
        isA<ApiException>().having((error) => (error.status, error.code), 'code', (422, 'pdf_password_required')),
      ),
    );
    final review = await client.uploadImport([1], 'hdfc.pdf', agree: true, password: 'RAHU0101');
    final form = adapter.requests.last.data as FormData;
    expect(Map.fromEntries(form.fields), {'agree': 'true', 'password': 'RAHU0101'});
    expect(form.files.single.value.contentType.toString(), 'application/pdf');
    expect(
      (review.needsReview, review.review.single.code, review.review.single.gap),
      (true, 'balance_mismatch', '-2499.00'),
    );

    final sms = await client.importSms([
      SmsIn(sender: 'VM-HDFCBK', body: 'Rs 99 debited', receivedAt: DateTime(2026, 12, 5, 9)),
    ], agree: true);
    expect(adapter.requests.last.data, {
      'messages': [
        {'sender': 'VM-HDFCBK', 'body': 'Rs 99 debited', 'received_at': '2026-12-05T09:00:00.000'},
      ],
      'agree': true,
    });
    expect((sms.isSms, sms.rowsParsed, sms.rowsDuplicate), (true, 72, 6));

    final register = await client.subscriptions();
    expect((register.monthly, register.yearly, register.count), ('1815.00', '21780.00', 6));
    expect(register.duplicates.single.merchants, ['Spotify', 'JioSaavn']);
    final spotify = register.subscriptions.firstWhere((sub) => sub.merchant == 'Spotify');
    expect((spotify.status, spotify.priceChange?.from, spotify.priceChange?.to), ('price_changed', '119.00', '139.00'));
    expect(register.subscriptions.firstWhere((sub) => sub.merchant == 'Netflix').answer, 'not_using');

    await client.subscriptionFeedback('s1', 'not_using');
    expect((adapter.requests.last.method, adapter.requests.last.path), ('PATCH', '/subscriptions/s1'));
    expect(adapter.requests.last.data, {'feedback': 'not_using'});
  });

  test('transactions: filters become from/to/category/q; fixes and rules use the C4 endpoints', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('GET', '/transactions') => json(fixture('transactions_page')),
        ('GET', '/categories') => json(fixture('categories')),
        ('GET', '/category-rules') => json(fixture('category_rules')),
        ('DELETE', _) => json({'deleted': true, 'reverted': 2}),
        ('PATCH', _) => json({
          'rule': (fixture('category_rules')! as List).first,
          'updated': 1,
          'transaction': (fixtureMap('transactions_page')['items'] as List)[1],
        }),
        _ => json(fixture('transactions_similar')),
      },
    );
    final client = api(adapter);
    final page = await client.transactions(
      filter: const TxnFilter(month: '2026-02', category: 'food', query: ' swiggy '),
      page: 2,
    );
    expect(adapter.requests.last.queryParameters, {
      'from': '2026-02-01',
      'to': '2026-02-28',
      'category': 'food',
      'q': 'swiggy',
      'page': 2,
    });
    expect(page.items, hasLength(10));
    expect((page.total, page.hasMore), (19, true));
    expect(page.items.first.isCredit, isTrue);
    expect(page.items[1].categoryIn('hi'), 'अन्य');

    final preview = await client.similarTransactions('t1', category: 'dining');
    expect(adapter.requests.last.path, '/transactions/t1/similar');
    expect(adapter.requests.last.queryParameters, {'category': 'dining'});
    expect((preview.wouldChange, preview.matchValue, preview.sample.length), (2, 'freshmenu@ybl', 2));

    final fixed = await client.recategorise('t1', 'dining', applyTo: 'similar');
    expect(adapter.requests.last.data, {'category': 'dining', 'apply_to': 'similar'});
    expect((fixed.updated, fixed.rule?.matchValue), (1, 'freshmenu@ybl'));

    expect((await client.categories()).last.source, 'user');
    final rules = await client.categoryRules();
    expect((rules.single.hits, rules.single.transactionsNow), (2, 2));
    expect(await client.deleteCategoryRule(rules.single.id), 2);
    expect(adapter.requests.last.path, '/category-rules/${rules.single.id}');
  });

  test('journeys no longer send a method and return the approval to complete; null when final', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch (options.path) {
        '/fraud/sos' => json({...fixtureMap('fraud_sos'), 'approval': null}, 201),
        final path when path.startsWith('/money-owed') => json(fixture('money_owed_raise_pending')),
        final path when path.startsWith('/appeals') => json(fixture('appeal_send_pending')),
        _ => json(fixture('case_approve_pending')),
      },
    );
    final client = api(adapter);

    final prepared = await client.approveCase('c1', 'claim_plus_gap');
    expect(adapter.requests.last.path, '/cases/c1/approve');
    expect(adapter.requests.last.data, {'option_id': 'claim_plus_gap'});
    final approval = prepared.approval!;
    expect((approval.status, approval.needsKfs), ('awaiting_kfs', true));
    expect(approval.amounts, ['20000.00', '30000.00', '160000.00']);
    expect(
      (approval.kfs!.principal, approval.kfs!.emi, approval.kfs!.offerEvidence!.source),
      ('30000.00', '10234.00', 'mcp:lender'),
    );
    expect(approval.intents.map((i) => i.action), ['file_claim', 'send_payment_link', 'accept_loan']);
    expect(approval.attemptsLeft, 5);

    expect((await client.raiseDispute('o1')).approval!.amounts, ['20000.00']);
    expect(adapter.requests.last.data, <String, Object?>{});
    expect((await client.approveSendAppeal('a1')).approval!.kind, 'appeal');
    expect(adapter.requests.last.data, <String, Object?>{});
    expect((await client.raiseScamSos(txnRefs: ['t1'])).approval, isNull);
    expect(adapter.requests.last.data, {
      'txn_refs': ['t1'],
    });
  });

  test('approval endpoints: devices, KFS, the spoken check, the challenge and the signature', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (options) => switch ((options.method, options.path)) {
        ('GET', '/approvals/devices') => json(fixture('approval_devices')),
        ('POST', '/approvals/devices/challenge') => json(fixture('approval_device_challenge')),
        ('POST', '/approvals/devices') => json(fixtureList('approval_devices').single, 201),
        ('DELETE', _) => json({...fixtureList('approval_devices').single, 'status': 'revoked'}),
        ('POST', final path) when path.endsWith('/kfs') => json(fixture('approval_kfs')),
        ('POST', final path) when path.endsWith('/spoken') => json(fixture('approval_spoken_mismatch')),
        ('POST', final path) when path.endsWith('/challenge') => json(fixture('approval_challenge')),
        ('POST', final path) when path.endsWith('/signature') => json(fixture('approval_executed')),
        _ => json(fixtureMap('approval_executed')['approval']),
      },
    );
    final client = api(adapter);

    final devices = await client.approvalDevices();
    expect(
      (devices.single.platform, devices.single.active, devices.single.attestation['provided']),
      ('android', true, false),
    );
    final registration = await client.deviceRegistrationChallenge('ios');
    expect(adapter.requests.last.data, {'platform': 'ios'});
    await client.registerApprovalDevice(
      platform: 'ios',
      challenge: registration.challenge,
      label: 'iPhone',
      publicKey: 'BAAA',
      proof: 'MEUC',
    );
    expect(adapter.requests.last.data, {
      'platform': 'ios',
      'challenge': registration.challenge,
      'label': 'iPhone',
      'public_key': 'BAAA',
      'proof': 'MEUC',
    });
    expect((await client.revokeApprovalDevice('d1')).active, isFalse);
    expect((adapter.requests.last.method, adapter.requests.last.path), ('DELETE', '/approvals/devices/d1'));

    expect((await client.acknowledgeKfs('p1')).status, 'awaiting_spoken');
    expect((await client.approval('p1')).status, 'executed');

    final check = await client.confirmSpoken('p1', 'haan, approve');
    expect(adapter.requests.last.data, {'transcript': 'haan, approve'});
    expect(
      (check.matched, check.reason, check.missing.length, check.approval!.spokenAttempts),
      (false, 'amount_missing', 3, 1),
    );

    final started = await client.approvalChallenge('p1', 'd1');
    expect(adapter.requests.last.path, '/approvals/p1/challenge');
    expect(adapter.requests.last.data, {'device_id': 'd1'});
    final outcome = await client.submitApprovalSignature(
      'p1',
      deviceId: 'd1',
      challenge: started.challenge,
      signature: 'MEUC',
    );
    expect(adapter.requests.last.data, {'device_id': 'd1', 'challenge': started.challenge, 'signature': 'MEUC'});
    expect((outcome.status, outcome.approval.status), ('executed', 'executed'));
    expect(CaseView.fromJson(outcome.result!).status, 'actions_submitted');
  });

  test('a refused device signature (401 "signature") is not replayed after a session refresh', () async {
    await tokens.save(access: fresh, refresh: 'r1');
    final adapter = FakeAdapter(
      (_) => json({
        'detail': {'code': 'signature', 'message': 'The signature does not match this device.'},
      }, 401),
    );
    await expectLater(
      api(adapter).submitApprovalSignature('p1', deviceId: 'd1', challenge: 'c' * 43, signature: 'MEUC'),
      throwsA(isA<ApiException>().having((e) => (e.status, e.code), 'code', (401, 'signature'))),
    );
    expect(adapter.requests.map((r) => r.path), ['/approvals/p1/signature']);
    expect(await tokens.refreshToken(), 'r1');
  });

  group('try the demo', () {
    Json demoSignIn(String person) => {
      ...fixtureMap('auth_verify'),
      'access_token': 'demo-access-$person',
      'refresh_token': 'demo-refresh-$person',
      'demo': demoFamilyJson(),
    };

    test('availability is public and reads "enabled"', () async {
      await tokens.save(access: fresh, refresh: 'r1');
      final adapter = FakeAdapter((_) => json({'enabled': true}));
      expect(await api(adapter).demoAvailable(), isTrue);
      expect(adapter.requests.single.path, '/demo/available');
      expect(adapter.requests.single.headers.containsKey('Authorization'), isFalse);
      expect(await api(FakeAdapter((_) => json({'enabled': false}))).demoAvailable(), isFalse);
    });

    test('starting sends the language, no web-client header and no token, and stores the session', () async {
      final adapter = FakeAdapter((_) => json(demoSignIn('rahul'), 201));
      final started = await api(adapter).startDemo(language: 'hi');
      final request = adapter.requests.single;
      expect((request.method, request.path), ('POST', '/demo/start'));
      expect(request.data, {'language': 'hi'});
      expect(request.headers.keys.map((key) => key.toLowerCase()), isNot(contains('x-saathi-client')));
      expect(request.headers.containsKey('Authorization'), isFalse);
      expect(started.auth.user.name, 'Rahul Deshmukh');
      expect(started.demo?.me?.key, 'rahul');
      expect(await tokens.accessToken(), 'demo-access-rahul');
      expect(await tokens.refreshToken(), 'demo-refresh-rahul');
    });

    test('demo_off, rate_limited (with Retry-After) and demo_full keep their codes', () async {
      final off = FakeAdapter(
        (_) => json({
          'detail': {'code': 'demo_off', 'message': 'The demo is off.'},
        }, 404),
      );
      await expectLater(
        api(off).startDemo(language: 'en'),
        throwsA(isA<ApiException>().having((e) => (e.status, e.code), 'code', (404, 'demo_off'))),
      );
      final limited = FakeAdapter(
        (_) => ResponseBody.fromString(
          jsonEncode({
            'detail': {'code': 'rate_limited', 'message': 'Slow down.'},
          }),
          429,
          headers: {
            Headers.contentTypeHeader: ['application/json'],
            'retry-after': ['90'],
          },
        ),
      );
      await expectLater(
        api(limited).startDemo(language: 'en'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.code, 'code', 'rate_limited')
              .having((e) => e.retryAfter, 'retryAfter', 90),
        ),
      );
      final full = FakeAdapter(
        (_) => json({
          'detail': {'code': 'demo_full', 'message': 'Full.'},
        }, 503),
      );
      await expectLater(
        api(full).startDemo(language: 'en'),
        throwsA(isA<ApiException>().having((e) => e.code, 'code', 'demo_full')),
      );
      expect(await tokens.refreshToken(), isNull);
    });

    test('GET /demo is the family, or null for someone who is not in a demo', () async {
      await tokens.save(access: fresh, refresh: 'r1');
      final view = await api(FakeAdapter((_) => json(demoFamilyJson()))).demo();
      expect(view?.people, hasLength(2));
      final notDemo = await api(FakeAdapter((_) => json({'detail': 'Not a demo person.'}, 404))).demo();
      expect(notDemo, isNull);
    });

    test('switching sends the person with the token and stores the new session', () async {
      await tokens.save(access: fresh, refresh: 'r1');
      final adapter = FakeAdapter((_) => json(demoSignIn('baba')));
      await api(adapter).switchDemoPerson('baba');
      final request = adapter.requests.single;
      expect((request.method, request.path), ('POST', '/demo/switch'));
      expect(request.data, {'person': 'baba'});
      expect(request.headers['Authorization'], 'Bearer $fresh');
      expect(await tokens.refreshToken(), 'demo-refresh-baba');
    });
  });

  test('reads the expiry from a JWT without verifying it', () {
    final now = DateTime.now();
    expect(secondsUntilExpiry(jwt(now.add(const Duration(seconds: 90))), now), inInclusiveRange(89, 90));
    expect(secondsUntilExpiry('not-a-jwt', now), isNull);
  });
}
