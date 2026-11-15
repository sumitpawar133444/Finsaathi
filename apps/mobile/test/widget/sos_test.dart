import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/biometrics.dart';
import 'package:saathi/features/timeline/case_timeline_page.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

const sosText = 'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.';

Future<void> raiseSosForBaba(WidgetTester tester, Harness harness) async {
  await harness.go(tester, '/sos');
  await tester.enterText(find.byType(TextField), sosText);
  await tester.tap(find.widgetWithText(ChoiceChip, 'Baba'));
  await tester.pump();
  await scrollTo(tester, find.text('Get my plan'));
  await tester.tap(find.text('Get my plan'));
  await tester.pumpAndSettle();
}

void main() {
  final babaId = fixtureMap('case_planned')['acting_for']['user_id'] as String;

  testWidgets('family SOS shows cover ₹1,10,000, pay now ₹20,000 and gap ₹30,000', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    expect(harness.api.calls['openCase'], {'text': sosText, 'acting_for': babaId});
    expect(find.text('For Baba'), findsOneWidget);
    expect(find.text('₹1,60,000'), findsOneWidget);
    expect(find.text('₹1,10,000'), findsOneWidget);
    expect(find.text('₹20,000'), findsOneWidget);
    expect(find.text('₹30,000'), findsOneWidget);
    expect(find.text('Claim + ₹30K plan'), findsWidgets);
    expect(find.text('₹1.3 lakh less borrowed than a full loan'), findsOneWidget);
  });

  testWidgets('every plan figure opens its evidence', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await tester.tap(find.text('₹30,000'));
    await tester.pumpAndSettle();
    expect(find.textContaining('core.decision.money_sos'), findsOneWidget);
    expect(find.textContaining('max(0, estimate - cashless_approved - pay_now)'), findsOneWidget);
    Navigator.of(tester.element(find.textContaining('core.decision.money_sos'))).pop();
    await tester.pumpAndSettle();

    await tester.tap(find.text('Why this?').first);
    await tester.pumpAndSettle();
    expect(find.text('Where these numbers come from'), findsOneWidget);
    expect(find.textContaining('aa.fetch_fi_data'), findsWidgets);
    final sheet = find.byType(Scrollable).last;
    await tester.scrollUntilVisible(
      find.textContaining('Commission never affects the ranking'),
      200,
      scrollable: sheet,
    );
    expect(find.textContaining('Commission never affects the ranking'), findsOneWidget);
  });

  testWidgets('approving asks for biometrics, then submits the recommended option', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();

    final planned = CaseView.fromJson(fixtureMap('case_planned'));
    expect(harness.biometrics.asked, 1);
    expect(harness.api.calls['approveCase'], {
      'case': planned.id,
      'option': planned.plan.recommendedOptionId,
      'method': 'biometric',
    });
    expect(find.byType(CaseTimelinePage), findsOneWidget);
  });

  testWidgets('a failed biometric check approves nothing', (tester) async {
    useSmallPhone(tester);
    final harness = Harness(biometrics: FakeBiometrics(GateResult.failed));
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();
    expect(harness.api.calls.containsKey('approveCase'), isFalse);
    expect(find.text('Not approved. Nothing was done.'), findsOneWidget);
  });

  testWidgets('options that cannot work are shown but cannot be chosen', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Claim only'));
    expect(find.textContaining('Not possible now: ₹30,000 still needs funding.'), findsOneWidget);
    await tester.tap(find.text('Claim only'));
    await tester.pump();
    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();
    expect(
      (harness.api.calls['approveCase']! as Map)['option'],
      fixtureMap('case_planned')['plan']['recommended_option_id'],
    );
  });

  testWidgets('the microphone fills in the transcript for the user to check', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    // Not pumpAndSettle: the listening indicator animates until the 60-second limit stops the recording.
    harness.router.go('/sos?mic=1');
    await tester.pump();
    await tester.pump();
    expect(harness.recorder.recording, isTrue);
    expect(find.text("Listening… tap Stop when you're done"), findsOneWidget);
    await tester.tap(find.text('Stop'));
    await tester.pumpAndSettle();
    expect(find.text(sosText), findsOneWidget);
    expect(find.text('Check this is what you said, then continue.'), findsOneWidget);
  });

  testWidgets('a photo of the estimate is attached to the new case', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/sos');
    await tester.enterText(find.byType(TextField), sosText);
    await tester.tap(find.text('Add a photo of the estimate'));
    await tester.pumpAndSettle();
    expect(find.text('Photo added'), findsOneWidget);
    await scrollTo(tester, find.text('Get my plan'));
    await tester.tap(find.text('Get my plan'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['addCaseDocument'], {
      'case': fixtureMap('case_planned')['id'],
      'type': 'image/jpeg',
      'doc_type': 'estimate',
    });
  });

  testWidgets('an SOS without a linked bank asks to link it', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()
      ..api.openCaseError = const ApiException('Consent needed', status: 409, code: 'consent_required');
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/sos');
    await tester.enterText(find.byType(TextField), sosText);
    await scrollTo(tester, find.text('Get my plan'));
    await tester.tap(find.text('Get my plan'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Link your bank through the Account Aggregator first'), findsOneWidget);
    expect(find.text('Link now'), findsOneWidget);
  });
}
