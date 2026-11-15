import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

void main() {
  final appeal = fixtureMap('appeal');
  final owed = fixtureList('money_owed').single;

  testWidgets('appeal draft: ₹18,000, the ground, the letter and its sources', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/recover/appeals/${appeal['id']}');

    expect(find.text('₹18,000 deducted'), findsOneWidget);
    expect(find.text("The higher room was not the patient's choice"), findsOneWidget);
    expect(find.textContaining('I request you to pay the deducted ₹18,000.'), findsOneWidget);
    await scrollTo(tester, find.text('Clause 4.2'));
    expect(find.text('Clause 4.2'), findsOneWidget);
    expect(find.text('Hospital record'), findsOneWidget);
    await scrollTo(tester, find.text("Insurer's Grievance Redressal Officer"));
    expect(find.text('IRDAI Bima Bharosa'), findsOneWidget);
    expect(find.text('Insurance Ombudsman'), findsOneWidget);

    await scrollTo(tester, find.text('Approve and send to insurer'));
    await tester.tap(find.text('Approve and send to insurer'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['approveSendAppeal'], {'id': appeal['id'], 'method': 'biometric'});
  });

  testWidgets('money owed: overdue refund shows compensation and can be disputed', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/recover');
    await tester.tap(find.text('Money owed'));
    await tester.pumpAndSettle();

    expect(find.text('₹20,000'), findsOneWidget);
    expect(find.text('Refund due by Dec 14, 2026'), findsOneWidget);
    expect(find.text('₹100 compensation owed so far'), findsOneWidget);
    expect(find.text('RBI rule: refund within 5 days, then ₹100 for each day late'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Raise dispute'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['raiseDispute'], {'id': owed['id'], 'method': 'biometric'});
  });

  testWidgets('a new appeal is drafted from the pasted letter, for Baba', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/recover/appeals/new');
    await tester.enterText(find.byType(TextField), 'Settlement letter for claim SYN-CLM-2026-0001 ' * 3);
    await tester.tap(find.widgetWithText(ChoiceChip, 'Baba'));
    await tester.pump();
    await tester.tap(find.text('Draft my appeal'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['openAppeal'], {'acting_for': appeal['acting_for_user_id']});
    expect(find.text('₹18,000 deducted'), findsOneWidget);
  });
}
