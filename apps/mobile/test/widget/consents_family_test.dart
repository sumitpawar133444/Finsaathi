import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/theme/tokens.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

void main() {
  testWidgets('consents: each purpose is a switch; turning one off revokes it after a warning', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more/consents');

    expect(find.text('Your data, your switch'), findsOneWidget);
    expect(find.text('504 records held'), findsOneWidget);
    final cashflow = find.widgetWithText(SwitchListTile, 'Cash-flow alerts');
    expect(tester.widget<SwitchListTile>(cashflow).value, isTrue);
    expect(tester.widget<SwitchListTile>(find.widgetWithText(SwitchListTile, 'Money SOS (one time)')).value, isFalse);

    await tester.tap(cashflow);
    await tester.pumpAndSettle();
    expect(find.textContaining('Saathi will delete the data it holds under it'), findsOneWidget);
    await tester.tap(find.text('Turn off'));
    await tester.pumpAndSettle();
    final cashflowId = fixtureList('consents').firstWhere((row) => row['template'] == 'cashflow_alerts')['id'];
    expect(harness.api.calls['revokeConsent'], cashflowId);
    expect(tester.widget<SwitchListTile>(find.widgetWithText(SwitchListTile, 'Cash-flow alerts')).value, isFalse);

    final afford = find.widgetWithText(SwitchListTile, 'Check what you can afford');
    await scrollTo(tester, afford);
    expect(tester.widget<SwitchListTile>(afford).value, isTrue, reason: 'its own consent, untouched');
    expect(tester.takeException(), isNull);
  });

  testWidgets('consents: ?template= scrolls to that purpose and marks it', (tester) async {
    useSmallPhone(tester, textScale: 1.3);
    final harness = Harness()..api.consentRows = [];
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more/consents?template=affordability');

    final title = find.text('Check what you can afford');
    expect(title, findsOneWidget);
    final box = tester.getRect(title);
    expect(box.top, greaterThanOrEqualTo(0));
    expect(box.bottom, lessThanOrEqualTo(tester.view.physicalSize.height / tester.view.devicePixelRatio));
    final cards = tester.widgetList<Card>(find.byType(Card)).toList();
    final marked = cards.where((card) => card.color == SaathiColors.cyanWash).toList();
    expect(marked, hasLength(1), reason: 'only the affordability template is marked');
    expect(
      find.descendant(of: find.byWidget(marked.single), matching: find.text('Check what you can afford')),
      findsOneWidget,
    );
    expect(
      tester.widget<SwitchListTile>(find.widgetWithText(SwitchListTile, 'Check what you can afford')).value,
      isFalse,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('family, as the owner: scopes are switches and moving money is never offered', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..api.familyFixture = 'family_baba';
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/family');

    expect(find.text('Rahul Deshmukh · son'), findsOneWidget);
    for (final (label, on) in [
      ('See your policies', true),
      ('Start claims and SOS for you', true),
      ('See case updates', true),
      ('See your bank data', false),
    ]) {
      expect(tester.widget<SwitchListTile>(find.widgetWithText(SwitchListTile, label)).value, on, reason: label);
    }
    expect(find.textContaining('Nobody in your circle can move your money'), findsOneWidget);
    expect(find.textContaining('move_owner_money'), findsNothing);

    await tester.tap(find.widgetWithText(SwitchListTile, 'See your bank data'));
    await tester.pumpAndSettle();
    final call = harness.api.calls['setScopes']! as Map;
    expect(call['scopes'], {'view_accounts': true});
  });

  testWidgets('family, as a member: Rahul can help Baba and can ask to join another circle', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/family');

    expect(find.text('Baba'), findsOneWidget);
    await scrollTo(tester, find.text("Ask to join a family member's circle"));
    await tester.tap(find.text("Ask to join a family member's circle"));
    await tester.pumpAndSettle();
    await tester.enterText(find.widgetWithText(TextFormField, 'Their mobile number'), '0000000104');
    await tester.enterText(find.widgetWithText(TextFormField, 'Your relation to them (e.g. son)'), 'grandson');
    await tester.enterText(find.widgetWithText(TextFormField, 'What you call them (e.g. Baba)'), 'Aaji');
    await tester.tap(find.text('Send request'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['requestToJoin'], {'phone': '+910000000104', 'relation': 'grandson', 'alias': 'Aaji'});
    expect(find.textContaining('Request sent'), findsOneWidget);
  });
}
