import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

void main() {
  final device = fixtureList('approval_devices').single;
  final meId = fixtureMap('me')['id'] as String;

  testWidgets('More lists the approval devices; removing this phone revokes it and forgets its key', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..api.deviceRows = [device];
    await harness.secure.write('approval.device.$meId', jsonEncode({'id': device['id'], 'alias': 'phone-key'}));
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');
    await scrollTo(tester, find.text('Approval devices'));
    await tester.tap(find.text('Approval devices'));
    await tester.pumpAndSettle();

    expect(find.text('Software key (tests and scripts)'), findsOneWidget);
    expect(find.textContaining('This phone'), findsOneWidget);
    await tester.tap(find.widgetWithText(TextButton, 'Remove'));
    await tester.pumpAndSettle();
    expect(find.text('Remove this phone? It will no longer be able to approve anything.'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Remove'));
    await tester.pumpAndSettle();

    expect(harness.api.calls['revokeApprovalDevice'], device['id']);
    expect(harness.keys.deleted, ['phone-key']);
    expect(await harness.secure.read('approval.device.$meId'), isNull);
    expect(find.textContaining('Removed'), findsWidgets);
    expect(find.widgetWithText(TextButton, 'Remove'), findsNothing);
  });

  testWidgets('with no phone set up yet it says the first approval sets this one up', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more/approval-devices');
    expect(
      find.text('No phone is set up yet. Saathi sets this phone up the first time you approve something.'),
      findsOneWidget,
    );
  });
}
