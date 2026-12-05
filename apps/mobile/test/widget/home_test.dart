import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/core/biometrics.dart';
import 'package:saathi/features/assistant/assistant_page.dart';
import 'package:saathi/features/sos/sos_page.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

void main() {
  testWidgets('home shows the readiness score, the SOS button and alerts for Rahul', (tester) async {
    useSmallPhone(tester);
    final semantics = tester.ensureSemantics();
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));

    expect(find.text('Namaste, Rahul'), findsOneWidget);
    expect(find.text('62'), findsOneWidget);
    // The card reads as one node to screen readers: title, score and fixes together.
    expect(find.bySemanticsLabel(RegExp('Crisis readiness.*62 out of 100', dotAll: true)), findsOneWidget);
    expect(find.bySemanticsLabel('Money SOS'), findsOneWidget);
    semantics.dispose();
    expect(find.textContaining('Add a health top-up'), findsOneWidget);
    expect(find.textContaining('+12 points'), findsOneWidget);
    expect(find.text('Money SOS'), findsOneWidget);
    expect(find.text('Scam SOS'), findsOneWidget);
    expect(find.text('Cashless hospitals'), findsOneWidget);
    await scrollTo(tester, find.text('EMI on 5th may bounce — move ₹4,400 from savings?'));
    await scrollTo(tester, find.text("Baba's policy: room-rent cap — consider a top-up"));
    await scrollTo(tester, find.text('Credit card bill of ₹38,000 is 1.6\u00d7 your usual ₹24,000'));
  });

  testWidgets('tapping Money SOS opens Saathi chat, ready for any money worry', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await tester.tap(find.text('Money SOS'));
    await tester.pumpAndSettle();
    expect(find.byType(AssistantPage), findsOneWidget);
    expect(find.byType(SosPage), findsNothing);
    expect(find.text("Hi, I'm Saathi"), findsOneWidget);
    expect(find.widgetWithText(ActionChip, 'Hospital emergency'), findsOneWidget);
  });

  testWidgets('holding Money SOS opens Saathi chat talking, and what was said goes in the box to check', (
    tester,
  ) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await tester.longPress(find.text('Money SOS'));
    await tester.pumpAndSettle();
    expect(find.byType(AssistantPage), findsOneWidget);
    expect(find.text('Connecting…'), findsOneWidget);
    expect(harness.voice.connections, hasLength(1));

    harness.voice.last
      ..accept()
      ..json({
        'type': 'transcript',
        'role': 'user',
        'text': 'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.',
        'final': true,
      });
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use what I said'));
    await tester.pumpAndSettle();
    expect(
      tester.widget<TextField>(find.byType(TextField)).controller!.text,
      'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.',
    );
    expect(find.text('Check this is what you said, then send.'), findsOneWidget);
    expect(harness.api.sentMessages, isEmpty, reason: 'the user checks the transcript before sending');
  });

  testWidgets('an alert opens with its evidence and can be marked done', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await scrollTo(tester, find.text('EMI on 5th may bounce — move ₹4,400 from savings?'));
    await tester.drag(find.byType(Scrollable).first, const Offset(0, -200));
    await tester.pumpAndSettle();
    await tester.tap(find.text('EMI on 5th may bounce — move ₹4,400 from savings?'));
    await tester.pumpAndSettle();
    expect(find.text('Move ₹4,400 from savings'), findsOneWidget);
    await scrollTo(tester, find.text('Shortfall'));
    expect(find.text('Shortfall'), findsOneWidget);
    expect(find.textContaining('core.signals.cashflow_forecast'), findsWidgets);
    await scrollTo(tester, find.text('Mark as done'));
    await tester.tap(find.text('Mark as done'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['actOnAlert'], isNotNull);
  });

  testWidgets('with the biometric lock on, FinSaathi opens locked until the user confirms', (tester) async {
    useSmallPhone(tester);
    final harness = Harness(biometrics: FakeBiometrics(GateResult.failed));
    await harness.pump(tester, session: signedInAs('me'), biometricLock: true);
    expect(find.text('FinSaathi is locked'), findsOneWidget);
    harness.biometrics.result = GateResult.passed;
    await tester.tap(find.text('Unlock'));
    await tester.pumpAndSettle();
    expect(find.text('FinSaathi is locked'), findsNothing);
    expect(find.text('Namaste, Rahul'), findsOneWidget);
  });

  testWidgets('home stays usable at 2x text size on a small phone', (tester) async {
    useSmallPhone(tester, textScale: 2);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    expect(tester.takeException(), isNull);
    await scrollTo(tester, find.text('Money SOS'));
    expect(tester.takeException(), isNull);
    expect(find.byType(NavigationBar), findsOneWidget);
  });
}
