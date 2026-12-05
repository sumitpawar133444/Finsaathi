import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/app.dart';
import 'package:saathi/core/config.dart';
import 'package:saathi/core/secure_store.dart';
import 'package:saathi/features/onboarding/onboarding_pages.dart';
import 'package:saathi/router.dart';
import 'package:saathi/state/providers.dart';
import 'package:saathi/state/session.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fakes.dart';

/// The fixture moment of Rahul's family SOS (spec §13): 9 Dec 2026, 2:10 AM IST.
final fixtureNow = DateTime.utc(2026, 12, 8, 20, 40);

class FakeSession extends SessionController {
  FakeSession(this.initial);

  final SessionState initial;

  @override
  SessionState build() => initial;
}

SessionState signedInAs(String meFixture) =>
    SessionState(SessionStatus.signedIn, me: Me.fromJson(fixtureMap(meFixture)));

class Harness {
  Harness({FakeSaathiApi? api, FakeBiometrics? biometrics})
    : api = api ?? FakeSaathiApi(),
      biometrics = biometrics ?? FakeBiometrics();

  final FakeSaathiApi api;
  final FakeBiometrics biometrics;
  final mic = FakeMic();
  final pcm = FakePcmPlayer();
  final voice = FakeVoiceServer();
  final voiceAuth = FakeVoiceAuth();
  final playback = FakePlayback();
  final stream = FakeCaseStream();
  final vault = MemoryEncryptedStore();
  final secure = MemorySecureStore();
  final location = FakeLocation();
  final sms = FakeSmsCodes();
  final statements = FakeStatementPicker();
  final keys = FakeApprovalKeys();

  /// The Account Aggregator page: the URL the app opened, and whether the user approves there.
  String? aaOpened;
  bool aaApproves = true;

  /// Web pages the app asked to open outside itself, and whether opening works.
  final opened = <Uri>[];
  bool linksOpen = true;

  /// Debug and demo builds show the seed, sign-in and time-travel tools; clear for a release build.
  bool demoTools = true;
  late ProviderContainer container;

  GoRouter get router => container.read(routerProvider);

  /// Pumps the whole app. [session] null runs the real session controller (signed out: no stored tokens).
  Future<void> pump(
    WidgetTester tester, {
    SessionState? session,
    String locale = 'en',
    bool biometricLock = false,
    bool languageChosen = true,
    bool voiceConsent = true,
    bool liveVoiceConsent = true,
  }) async {
    SharedPreferences.setMockInitialValues({
      if (languageChosen) 'settings.locale': locale,
      'settings.biometric_lock': biometricLock,
      'settings.voice_consent': voiceConsent,
      'settings.live_voice_consent': liveVoiceConsent,
    });
    final prefs = await SharedPreferences.getInstance();
    addTearDown(stream.close);
    await tester.pumpWidget(
      ProviderScope(
        retry: (_, _) => null,
        overrides: [
          sharedPreferencesProvider.overrideWithValue(prefs),
          configProvider.overrideWithValue(AppConfig(apiBaseUrl: 'http://test', demoTools: demoTools)),
          apiProvider.overrideWithValue(api),
          secureStoreProvider.overrideWithValue(secure),
          biometricsProvider.overrideWithValue(biometrics),
          approvalKeysProvider.overrideWithValue(keys),
          smsCodeReaderProvider.overrideWithValue(sms),
          aaApprovalProvider.overrideWithValue((_, url) async {
            aaOpened = url;
            return aaApproves;
          }),
          micStreamProvider.overrideWithValue(mic),
          pcmPlayerProvider.overrideWithValue(pcm),
          voiceConnectorProvider.overrideWithValue(voice.connect),
          voiceAuthProvider.overrideWithValue(voiceAuth),
          audioPlaybackProvider.overrideWithValue(playback),
          photoSourceProvider.overrideWithValue(FakePhotos()),
          statementPickerProvider.overrideWithValue(statements),
          caseStreamClientProvider.overrideWithValue(stream),
          localVaultProvider.overrideWithValue(vault),
          locationSourceProvider.overrideWithValue(location),
          clockProvider.overrideWithValue(() => fixtureNow),
          externalLinkProvider.overrideWithValue((uri) async {
            opened.add(uri);
            return linksOpen;
          }),
          if (session != null) sessionProvider.overrideWith(() => FakeSession(session)),
        ],
        child: const SaathiApp(),
      ),
    );
    container = ProviderScope.containerOf(tester.element(find.byType(SaathiApp)));
    await tester.pumpAndSettle();
  }

  Future<void> go(WidgetTester tester, String location, {Object? extra}) async {
    router.go(location, extra: extra);
    await tester.pumpAndSettle();
  }
}

/// Scrolls the page's main list (not a text field's own scrollable) until [finder] is on screen.
Future<void> scrollTo(WidgetTester tester, Finder finder) =>
    tester.scrollUntilVisible(finder, 200, scrollable: find.byType(Scrollable).first);

/// Phones in tests: a small Android screen at a large text size, the hardest case for layouts (spec §10).
void useSmallPhone(WidgetTester tester, {double textScale = 1}) {
  tester.view
    ..physicalSize = const Size(1080, 2280)
    ..devicePixelRatio = 3;
  tester.platformDispatcher.textScaleFactorTestValue = textScale;
  addTearDown(() {
    tester.view.reset();
    tester.platformDispatcher.clearTextScaleFactorTestValue();
  });
}
