import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/sms_code.dart';
import 'package:saathi/ds/ds.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/state/settings.dart';

import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final mr = lookupAppLocalizations(const Locale('mr'));

/// Taps [text], scrolling it into view first (the bottom actions sit below the fold on a small phone).
Future<void> tapText(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.text(text));
  await tester.pumpAndSettle();
  await tester.tap(find.text(text));
  await tester.pumpAndSettle();
}

/// From the phone step: enter the number and ask for a code.
Future<void> sendCode(WidgetTester tester, AppLocalizations l10n, [String phone = '0000000555']) async {
  await tester.enterText(find.byType(TextField), phone);
  await tapText(tester, l10n.sendCode);
}

Finder dashes(int step) => find.bySemanticsLabel(en.obStepOf(step, 4));

void main() {
  testWidgets('first run in Marathi: welcome, language, phone, SMS code, about you, link (skipped), all set', (
    tester,
  ) async {
    useSmallPhone(tester);
    final harness = Harness();
    harness.api.consentRows = [];
    await harness.pump(tester, languageChosen: false);

    // mobile/welcome
    expect(find.text(en.obWelcomeTitle), findsOneWidget);
    expect(find.text(en.obHaveAccount), findsOneWidget);
    await tapText(tester, en.obGetStarted);

    // mobile/language: step 1 of 4, native script first; choosing switches the screens straight away.
    expect(find.text(en.obLanguageTitle), findsOneWidget);
    expect(dashes(1), findsOneWidget);
    expect(find.bySemanticsLabel('मराठी, Marathi'), findsOneWidget);
    await tester.tap(find.text('मराठी'));
    await tester.pumpAndSettle();
    expect(find.text(mr.obLanguageTitle), findsOneWidget);
    await tapText(tester, mr.continueLabel);

    // Phone number: step 2.
    expect(find.text(mr.phoneTitle), findsOneWidget);
    await sendCode(tester, mr, '12345');
    expect(find.text(mr.phoneInvalid), findsOneWidget);
    await sendCode(tester, mr);
    expect(harness.api.calls['requestOtp'], {'phone': '+910000000555', 'language': 'mr'});

    // mobile/otp: still step 2. The code arrives by SMS (with consent) and is verified without a tap.
    expect(find.text(mr.otpTitle), findsOneWidget);
    expect(find.textContaining('+91 00000 00555', findRichText: true), findsOneWidget);
    expect(find.text(mr.obNeverShare), findsOneWidget);
    harness.sms.arrive('123456');
    await tester.pumpAndSettle();
    expect(harness.api.calls['verifyOtp'], {'phone': '+910000000555', 'code': '123456'});

    // A new user says who they are, then links accounts (step 3) — or skips.
    expect(find.text(mr.profileTitle), findsOneWidget);
    await tester.enterText(find.byType(TextFormField).at(0), 'Asha Kulkarni');
    await tester.enterText(find.byType(TextFormField).at(1), 'Pune');
    await tapText(tester, mr.continueLabel);
    expect(find.text(mr.obLinkTitle), findsOneWidget);
    expect(find.text(mr.obLinkSosNote), findsOneWidget);
    await tapText(tester, mr.skipForNow);

    // mobile/all-set: step 4. Without linked accounts the score waits; Money SOS is ready.
    expect(find.text(mr.obAllSetTitle('Asha')), findsOneWidget);
    expect(find.text(mr.obAllSetSkipped), findsOneWidget);
    expect(find.text(mr.obScoreLater), findsOneWidget);
    await tapText(tester, mr.obGoHome);
    expect(find.text(mr.moneySos), findsWidgets);
  });

  testWidgets('skipping the link step still leaves Money SOS working', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    harness.api.consentRows = [];
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/onboarding/link');
    await tapText(tester, en.skipForNow);
    await tapText(tester, en.obGoHome);

    await harness.go(tester, '/sos');
    await tester.enterText(find.byType(TextField), 'Aai ki surgery hai, deposit maang rahe hain.');
    await scrollTo(tester, find.text('Get my plan'));
    await tester.tap(find.text('Get my plan'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['openCase'], {'text': 'Aai ki surgery hai, deposit maang rahe hain.', 'acting_for': null});
    expect(find.text('₹30,000'), findsOneWidget);
  });

  testWidgets('"Link accounts" opens the Account Aggregator and, once approved, shows the first score', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/onboarding/link');
    expect(dashes(3), findsOneWidget);
    expect(find.text(en.obLink1Title), findsOneWidget);
    await tapText(tester, en.obLinkAction);

    expect(harness.api.calls['createConsent'], 'cashflow_alerts');
    expect(harness.aaOpened, 'https://aa.example.test/consent?handle=SYN-HANDLE');
    expect(dashes(4), findsOneWidget);
    expect(find.text(en.obAllSetTitle('Rahul')), findsOneWidget);
    expect(find.text(en.obAllSetLinked), findsOneWidget);
    expect(find.text(en.obScoreOf(62)), findsOneWidget);
    expect(find.text(en.obTopFix('add a health top-up')), findsOneWidget);

    expect(find.text(en.obFingerprint), findsOneWidget);
    await tester.tap(find.byType(SaathiToggle));
    await tester.pumpAndSettle();
    expect(harness.container.read(settingsProvider).biometricLock, isTrue);
  });

  testWidgets('if the Account Aggregator is closed without approving, the step stays and says so', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..aaApproves = false;
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/onboarding/link');
    await tapText(tester, en.obLinkAction);
    expect(find.text(en.obLinkNotDone), findsOneWidget);
    expect(find.text(en.obLinkTitle), findsOneWidget);
  });

  testWidgets('a returning user goes from the code straight to Home', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..api.newUser = false;
    await harness.pump(tester);
    expect(find.text(en.phoneTitle), findsOneWidget);
    await sendCode(tester, en);
    await tester.enterText(find.byType(TextField), '123456');
    await tester.pumpAndSettle();
    expect(find.text('Namaste, Rahul'), findsOneWidget);
  });

  testWidgets('the resend countdown, then a new code', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester);
    await tester.enterText(find.byType(TextField), '0000000555');
    await tester.tap(find.text(en.sendCode));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text(en.obResendIn('0:30')), findsOneWidget);
    await tester.pump(const Duration(seconds: 6));
    expect(find.text(en.obResendIn('0:24')), findsOneWidget);

    await tester.pump(const Duration(seconds: 25));
    expect(find.text(en.obResendIn('0:00')), findsNothing);
    await tester.tap(find.text(en.obResend));
    await tester.pump();
    expect(harness.api.otpRequests, 2);
    expect(find.text(en.obResent), findsOneWidget);
    expect(find.text(en.obResendIn('0:30')), findsOneWidget);
    await tester.pump(const Duration(seconds: 31));
  });

  testWidgets('a wrong code turns the boxes red; too many locks the step', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester);
    await sendCode(tester, en);

    await tester.enterText(find.byType(TextField), '000000');
    await tester.pumpAndSettle();
    expect(find.text(en.obCodeWrong), findsOneWidget);
    expect(find.text('Namaste, Rahul'), findsNothing);

    harness.api.verifyError = const ApiException('Locked', status: 429, code: 'otp_locked', retryAfter: 600);
    await tester.enterText(find.byType(TextField), '111111');
    await tester.pump();
    expect(find.text(en.obLocked(10)), findsOneWidget);
    final verify = tester.widget<TextButton>(
      find.ancestor(of: find.text(en.verify), matching: find.byType(TextButton)),
    );
    expect(verify.onPressed, isNull);
    expect(tester.widget<TextField>(find.byType(TextField)).enabled, isFalse);
    expect(find.text(en.obResend), findsNothing);
    // The lock lifts after ten minutes, and a new code can be asked for.
    await tester.pump(const Duration(minutes: 10, seconds: 1));
    expect(find.textContaining('Too many attempts'), findsNothing);
    expect(find.text(en.obResend), findsOneWidget);
  });

  testWidgets('"I already have an account" goes straight to the phone number', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, languageChosen: false);
    await tapText(tester, en.obHaveAccount);
    expect(find.text(en.phoneTitle), findsOneWidget);
    expect(dashes(2), findsOneWidget);
  });

  testWidgets('demo builds can load Rahul and fill in his number', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester);
    await tapText(tester, en.seedRahul);
    expect(harness.api.calls.containsKey('seedRahul'), isTrue);
    expect(find.text('00000 00101'), findsOneWidget);
  });

  test('the six-digit code is read from the SMS, not amounts or phone numbers', () {
    expect(codeFrom('482913 is your Saathi code. Never share it.'), '482913');
    expect(codeFrom('Your Saathi code is 482913. Pay ₹1,60,000? Call 18001234567.'), '482913');
    expect(codeFrom('Call 9822041763 about ₹150000'), isNull);
  });

  testWidgets('home in Hindi', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'), locale: 'hi');
    expect(find.text('नमस्ते, Rahul'), findsOneWidget);
    expect(find.text('संकट के लिए तैयारी'), findsOneWidget);
    expect(find.text('मनी SOS'), findsOneWidget);
    expect(find.text('होम'), findsOneWidget);
  });

  testWidgets('home in Marathi', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'), locale: 'mr');
    expect(find.text('नमस्कार, Rahul'), findsOneWidget);
    expect(find.text('संकटासाठी तयारी'), findsOneWidget);
    expect(find.text('कुटुंब'), findsOneWidget);
  });

  test('English, Hindi and Marathi define every string', () {
    expect(AppLocalizations.supportedLocales.map((locale) => locale.languageCode).toSet(), {'en', 'hi', 'mr'});
    final english = lookupAppLocalizations(const Locale('en'));
    for (final code in ['hi', 'mr']) {
      final other = lookupAppLocalizations(Locale(code));
      expect(other.moneySos, isNot(english.chooseLanguage));
      expect(other.chooseLanguage, isNot(english.chooseLanguage), reason: code);
      expect(other.neverMoveMoney, isNot(english.neverMoveMoney), reason: code);
      expect(other.obWelcomeTitle, isNot(english.obWelcomeTitle), reason: code);
      expect(other.obLinkTitle, isNot(english.obLinkTitle), reason: code);
      expect(other.obAllSetTitle('X'), isNot(english.obAllSetTitle('X')), reason: code);
    }
  });
}
