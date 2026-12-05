import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/state/session.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final mr = lookupAppLocalizations(const Locale('mr'));

Future<void> tapText(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.text(text));
  await tester.pumpAndSettle();
  await tester.tap(find.text(text));
  await tester.pumpAndSettle();
}

void main() {
  group('sign-in: try the demo', () {
    testWidgets('the button and its promise show when the server offers the demo', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoEnabled = true;
      await harness.pump(tester);
      expect(find.text(en.phoneTitle), findsOneWidget);
      expect(find.text(en.demoTry), findsOneWidget);
      expect(find.text(en.demoTryNote), findsOneWidget);
      expect(find.bySemanticsLabel(en.demoTry), findsOneWidget);
    });

    testWidgets('the welcome screen offers it too', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoEnabled = true;
      await harness.pump(tester, languageChosen: false);
      expect(find.text(en.obWelcomeTitle), findsOneWidget);
      expect(find.text(en.demoTry), findsOneWidget);
    });

    testWidgets('no button when the demo is off', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester);
      expect(harness.api.calls.containsKey('demoAvailable'), isTrue);
      expect(find.text(en.demoTry), findsNothing);
      expect(find.text(en.demoTryNote), findsNothing);
    });

    testWidgets('no button when asking whether the demo is on failed', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()
        ..api.demoEnabled = true
        ..api.demoAvailableError = const ApiException('No connection', offline: true);
      await harness.pump(tester);
      expect(find.text(en.demoTry), findsNothing);
      expect(find.text(en.sendCode), findsOneWidget);
    });

    testWidgets('tapping it signs in like a code would, in the app language, and opens Home with the demo card', (
      tester,
    ) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoEnabled = true;
      await harness.pump(tester, locale: 'mr');
      await tapText(tester, mr.demoTry);

      expect(harness.api.calls['startDemo'], {'language': 'mr'});
      final session = harness.container.read(sessionProvider);
      expect(session.status, SessionStatus.signedIn);
      expect(session.me?.name, 'Rahul Deshmukh');
      expect(session.needsProfile, isFalse);
      expect(await harness.secure.read('session.me'), contains('Rahul Deshmukh'));
      expect(harness.router.state.matchedLocation, '/home');
      expect(find.text('नमस्कार, Rahul'), findsOneWidget);
      expect(find.text(mr.demoYouAre('Rahul Deshmukh')), findsOneWidget);
    });

    for (final (name, error, message) in [
      ('demo_off', const ApiException('Off', status: 404, code: 'demo_off'), en.demoOff),
      (
        'rate_limited',
        const ApiException('Slow down', status: 429, code: 'rate_limited', retryAfter: 120),
        en.demoRateLimited(2),
      ),
      ('demo_full', const ApiException('Full', status: 503, code: 'demo_full'), en.demoFull),
      ('anything else', const ApiException('Boom', status: 500), en.demoFailed),
    ]) {
      testWidgets('a $name answer is said in words and stays on sign-in', (tester) async {
        useSmallPhone(tester);
        final harness = Harness()
          ..api.demoEnabled = true
          ..api.startDemoError = error;
        await harness.pump(tester);
        await tapText(tester, en.demoTry);
        expect(find.text(message), findsOneWidget);
        expect(harness.container.read(sessionProvider).signedIn, isFalse);
        expect(find.text(en.phoneTitle), findsOneWidget);
      });
    }

    testWidgets('while starting, the button says so and cannot be tapped again', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoEnabled = true;
      await harness.pump(tester);
      await tester.ensureVisible(find.text(en.demoTry));
      await tester.pumpAndSettle();
      final gate = harness.api.startDemoGate = Completer<void>();
      await tester.tap(find.text(en.demoTry));
      await tester.pump();
      expect(find.text(en.demoStarting), findsOneWidget);
      final button = tester.widget<TextButton>(
        find.ancestor(of: find.text(en.demoStarting), matching: find.byType(TextButton)),
      );
      expect(button.onPressed, isNull);
      gate.complete();
      await tester.pumpAndSettle();
      expect(harness.router.state.matchedLocation, '/home');
    });
  });

  group('Home demo card', () {
    testWidgets('people who are not in a demo see no card', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      expect(harness.api.calls.containsKey('demo'), isTrue);
      expect(find.text(en.demoBankTitle), findsNothing);
      expect(find.text('Namaste, Rahul'), findsOneWidget);
    });

    testWidgets('shows the family, who you are, and acting as someone else switches the session', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoJson = demoFamilyJson();
      await harness.pump(tester, session: signedInAs('me'));

      final ends = formatDateTime(DateTime.parse('2026-12-09T12:00:00Z'), 'en');
      expect(find.text(en.demoCardTitle(ends)), findsOneWidget);
      expect(find.text(en.demoYouAre('Rahul Deshmukh')), findsOneWidget);
      expect(find.text('Son; raises the hospital SOS for Baba'), findsOneWidget);
      expect(find.text(en.demoActAs('Rahul')), findsNothing);

      await tapText(tester, en.demoActAs('Vasant'));
      expect(harness.api.calls['switchDemoPerson'], 'baba');
      expect(harness.container.read(sessionProvider).me?.name, 'Vasant Deshmukh');
      expect(find.text(en.demoYouAre('Vasant Deshmukh')), findsOneWidget);
      await tester.scrollUntilVisible(find.text('Namaste, Vasant'), -200, scrollable: find.byType(Scrollable).first);
      expect(find.text(en.demoActAs('Rahul')), findsOneWidget);
      expect(find.text(en.demoSwitched('Vasant Deshmukh')), findsOneWidget);
    });

    testWidgets('a failed switch says why and keeps the person', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()
        ..api.demoJson = demoFamilyJson()
        ..api.switchDemoError = const ApiException('Full', status: 503, code: 'demo_full');
      await harness.pump(tester, session: signedInAs('me'));
      await tapText(tester, en.demoActAs('Vasant'));
      expect(find.text(en.demoFull), findsOneWidget);
      expect(find.text(en.demoYouAre('Rahul Deshmukh')), findsOneWidget);
    });

    testWidgets('sandbox mode: how to link a bank in the Setu AA sandbox', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoJson = demoFamilyJson();
      await harness.pump(tester, session: signedInAs('me'));
      final text = en.demoBankSandbox('Setu AA sandbox', 'Setu FIP-2', '123456', '9999999999');
      expect(find.text(text), findsNothing, reason: 'collapsed until opened');
      await tapText(tester, en.demoBankTitle);
      expect(
        find.text(
          'Linking a bank opens the Setu AA sandbox. Choose the test bank Setu FIP-2 and enter OTP 123456. '
          'Mobile on file: 9999999999.',
        ),
        findsOneWidget,
      );

      // Baba has no sandbox login of his own: the card (still open) points to who does.
      await tapText(tester, en.demoActAs('Vasant'));
      expect(find.text(en.demoBankOthers('Rahul')), findsOneWidget);
    });

    testWidgets('synthetic mode: bank data is synthetic', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoJson = demoFamilyJson(aaMode: 'synthetic');
      await harness.pump(tester, session: signedInAs('me'));
      await tapText(tester, en.demoBankTitle);
      expect(find.text('Synthetic bank data: bank data in this demo is synthetic.'), findsOneWidget);
      expect(find.textContaining('OTP'), findsNothing);
    });

    testWidgets('the card in Hindi', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..api.demoJson = demoFamilyJson();
      await harness.pump(tester, session: signedInAs('me'), locale: 'hi');
      expect(find.text('आप Rahul Deshmukh हैं'), findsOneWidget);
      expect(find.text('Vasant बनकर देखें'), findsOneWidget);
    });
  });

  test('DemoView reads the contract, including a missing sandbox login', () {
    final view = DemoView.fromJson(demoFamilyJson());
    expect(view.workspace, 'Demo family 48213');
    expect(view.sandbox, isTrue);
    expect(view.expiresAt, DateTime.utc(2026, 12, 9, 12));
    expect(view.me?.key, 'rahul');
    expect(view.me?.aaSandbox?.fipId, 'setu-fip-2');
    expect(view.others.single.key, 'baba');
    expect(view.others.single.aaSandbox, isNull);
    expect(view.others.single.firstName, 'Vasant');
  });

  test('Hindi and Marathi translate every demo string', () {
    for (final code in ['hi', 'mr']) {
      final other = lookupAppLocalizations(Locale(code));
      final pairs = <(String, String)>[
        (other.demoTry, en.demoTry),
        (other.demoTryNote, en.demoTryNote),
        (other.demoStarting, en.demoStarting),
        (other.demoOff, en.demoOff),
        (other.demoRateLimited(3), en.demoRateLimited(3)),
        (other.demoFull, en.demoFull),
        (other.demoFailed, en.demoFailed),
        (other.demoCardTitle('x'), en.demoCardTitle('x')),
        (other.demoYouAre('x'), en.demoYouAre('x')),
        (other.demoActAs('x'), en.demoActAs('x')),
        (other.demoSwitched('x'), en.demoSwitched('x')),
        (other.demoBankTitle, en.demoBankTitle),
        (other.demoBankSandbox('p', 'f', 'o', 'm'), en.demoBankSandbox('p', 'f', 'o', 'm')),
        (other.demoBankOthers('x'), en.demoBankOthers('x')),
        (other.demoBankSynthetic('x'), en.demoBankSynthetic('x')),
      ];
      for (final (translated, english) in pairs) {
        expect(translated, isNot(english), reason: code);
        expect(RegExp('[\u0900-\u097F]').hasMatch(translated), isTrue, reason: '$code: $translated');
      }
    }
  });
}
