import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/approval_keys.dart';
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

  testWidgets('approving: the Key Fact Statement, "haan, approve" and the amounts by voice, then the phone signs', (
    tester,
  ) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();
    final planned = CaseView.fromJson(fixtureMap('case_planned'));
    expect(harness.api.calls['approveCase'], {'case': planned.id, 'option': planned.plan.recommendedOptionId});

    // The loan's Key Fact Statement, as the server worked it out.
    expect(find.text('Key Fact Statement'), findsOneWidget);
    expect(find.textContaining('To confirm for Baba'), findsOneWidget);
    expect(find.text('₹10,234'), findsOneWidget);
    expect(find.text('14% a year'), findsOneWidget);
    expect(find.text('3 months'), findsOneWidget);
    expect(find.text('₹1,002'), findsOneWidget);
    final sheet = find.byType(Scrollable).last;
    await tester.scrollUntilVisible(find.text('I have read it. Accept'), 100, scrollable: sheet);
    await tester.tap(find.text('I have read it. Accept'));
    await tester.pumpAndSettle();

    // The spoken step listens at once; the gateway checks the words on the server.
    expect(find.text('Say your approval'), findsOneWidget);
    expect(find.text('₹1,60,000'), findsWidgets);
    harness.voice.last
      ..accept()
      ..json({'type': 'transcript', 'role': 'user', 'text': 'haan, approve 20,000', 'final': true})
      ..json(harness.api.voiceApproval(matched: false));
    await tester.pumpAndSettle();
    expect(find.text('That did not match. Please say it again.'), findsOneWidget);
    expect(find.text('You said: haan, approve 20,000'), findsOneWidget);
    expect(find.text('Still needed: ₹20,000, ₹30,000, ₹1,60,000'), findsOneWidget);
    expect(find.text('4 tries left'), findsOneWidget);

    harness.voice.last.json(harness.api.voiceApproval(matched: true));
    await tester.pumpAndSettle();
    expect(find.text('Confirm on this phone'), findsOneWidget);
    expect(harness.voice.last.closed, isTrue, reason: 'listening stops once the words are accepted');
    expect(harness.api.calls.containsKey('confirmSpoken'), isFalse);

    await tester.tap(find.text('Approve with fingerprint or face'));
    await tester.pumpAndSettle();
    expect(harness.keys.signed.map((s) => s.$3), ['Set up approvals on this phone', 'Approve with Saathi']);
    expect(harness.api.registrations.single['platform'], 'android');
    expect(harness.api.signatures, hasLength(1));
    expect(find.byType(CaseTimelinePage), findsOneWidget);
  });

  testWidgets('a cancelled fingerprint prompt carries nothing out', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..api.approvalEdit = (approval) => {...approval, 'status': 'awaiting_signature'};
    harness.keys.signFailure = ApprovalKeyFailure.cancelled;
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Approve with fingerprint or face'));
    await tester.pumpAndSettle();
    expect(find.text('Not signed. Nothing has been done yet; you can try again.'), findsOneWidget);
    expect(harness.api.signatures, isEmpty);

    await tester.ensureVisible(find.text('Cancel'));
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(find.text('Not approved. Nothing was done.'), findsOneWidget);
    expect(find.byType(CaseTimelinePage), findsNothing);
  });

  testWidgets("approving for a parent's own money says the parent must approve on their phone", (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..api.approvalEdit = (approval) => {...approval, 'required_approver_user_id': 'baba'};
    await harness.pump(tester, session: signedInAs('me'));
    await raiseSosForBaba(tester, harness);

    await scrollTo(tester, find.text('Approve this plan'));
    await tester.tap(find.text('Approve this plan'));
    await tester.pumpAndSettle();
    expect(find.textContaining("This needs the account owner's approval, on their own phone."), findsOneWidget);
    expect(find.text('I have read it. Accept'), findsNothing);
    expect(find.text('Approve with fingerprint or face'), findsNothing);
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

  testWidgets('opened from the home-screen widget, it starts talking; what was said comes back to check', (
    tester,
  ) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/sos?mic=1');
    expect(find.text('Connecting…'), findsOneWidget);
    harness.voice.last
      ..accept()
      ..json({'type': 'transcript', 'role': 'user', 'text': sosText, 'final': true});
    await tester.pumpAndSettle();
    await tester.tap(find.text('Use what I said'));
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
