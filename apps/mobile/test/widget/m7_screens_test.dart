import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/features/fraud/scam_sos_page.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

const scamRefs = ['SYNUPI2026122600101', 'SYNUPI2026122600102', 'SYNUPI2026122600103'];

void main() {
  group('Scam SOS', () {
    testWidgets('shows what looks wrong, then blocks and reports after the spoken and signed approval', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/scam-sos');

      expect(find.text('₹9,999 to lucky-prize-desk@synupi'), findsNWidgets(2));
      await scrollTo(tester, find.text('₹4,999 to lucky-prize-desk@synupi'));
      expect(find.textContaining('3 or more payments within 10 minutes'), findsNWidgets(3));
      await scrollTo(tester, find.text("Don't approve"));
      expect(find.text('₹15,000 request from kyc-update-desk@synupi'), findsOneWidget);

      await scrollTo(tester, find.text('Block and report'));
      await tester.tap(find.text('Block and report'));
      await tester.pumpAndSettle();
      final call = harness.api.calls['raiseScamSos']! as Map;
      expect((call['txn_refs'] as List).toSet(), scamRefs.toSet());
      expect(find.textContaining('block UPI and cards on account XXXXXXXX4521'), findsOneWidget);
      expect(find.text('Say “haan, approve”.'), findsOneWidget);
      expect(find.byType(ScamSosResultPage), findsNothing, reason: 'nothing is blocked before the approval');

      harness.voice.last
        ..accept()
        ..json(harness.api.voiceApproval(matched: true));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Approve with fingerprint or face'));
      await tester.pumpAndSettle();
      expect(harness.api.signatures, hasLength(1));
      expect(find.byType(ScamSosResultPage), findsOneWidget);
      expect(find.text('Only what is marked blocked is blocked. Do the steps for the rest now.'), findsOneWidget);
    });

    testWidgets('the result says blocked only where the bank confirmed, and gives steps for the rest', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      final result = fixtureMap('fraud_sos');
      await harness.go(tester, '/scam-sos/${(result['case'] as Map)['id']}');

      expect(find.text('Only what is marked blocked is blocked. Do the steps for the rest now.'), findsOneWidget);
      await scrollTo(tester, find.text('UPI on XXXXXXXX4521 is NOT blocked. Saathi cannot block it for you.'));
      await scrollTo(tester, find.text('Debit card on XXXXXXXX4521 is NOT blocked. Saathi cannot block it for you.'));
      await scrollTo(tester, find.textContaining('Open the Demo Salary Bank (synthetic) app'));
      await scrollTo(tester, find.text('UPI blocked on XXXXXXXX7710, confirmed by Demo Savings Bank (synthetic)'));
      await scrollTo(
        tester,
        find.text('Debit card blocked on XXXXXXXX7710, confirmed by Demo Savings Bank (synthetic)'),
      );
      expect(find.textContaining('Bank reference SYN-BLK-'), findsWidgets);

      await scrollTo(tester, find.text('Call 1930'));
      expect(find.text('Open cybercrime.gov.in'), findsOneWidget);
      await scrollTo(tester, find.textContaining('Total: ₹24,997'));
      await scrollTo(tester, find.textContaining('In total ₹24,997 was taken.'));
    });

    testWidgets('a "blocked" answer without a bank reference is not shown as blocked', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      final result = fixtureMap('fraud_sos');
      harness.api.scamSosOverride = {
        ...result,
        'blocked_anything': false,
        'blocks': [
          {
            'fip_name': 'Demo Savings Bank (synthetic)',
            'masked_number': 'XXXXXXXX7710',
            'outcomes': [
              {
                'channel': 'upi',
                'state': 'blocked',
                'reference': null,
                'steps': ['Call your bank.'],
              },
            ],
          },
        ],
      };
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/scam-sos/${(result['case'] as Map)['id']}');
      expect(find.text('Nothing was blocked automatically. Do the steps below now.'), findsOneWidget);
      expect(find.text('UPI on XXXXXXXX7710 is NOT blocked. Saathi cannot block it for you.'), findsOneWidget);
      expect(find.textContaining('blocked on'), findsNothing);
      expect(find.text('1. Call your bank.'), findsOneWidget);
    });

    testWidgets('Home opens Scam SOS', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await tester.tap(find.text('Scam SOS'));
      await tester.pumpAndSettle();
      expect(find.byType(ScamSosPage), findsOneWidget);
    });
  });

  group('cashless hospitals', () {
    testWidgets('network hospitals for Baba\'s policy, cashless first', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/hospitals');

      expect(find.text("Baba's policy"), findsOneWidget);
      expect(find.text('Near you'), findsOneWidget);
      expect(find.text('Demo Multispeciality Hospital, Pune (synthetic)'), findsOneWidget);
      expect(find.text('Cashless'), findsWidgets);
      expect(find.textContaining('km away'), findsWidgets);
      final call = harness.api.calls['networkHospitals']! as Map;
      expect((call['lat'], call['lng']), (18.5913, 73.7389));
      await scrollTo(tester, find.text('Not in network'));
      expect(find.text('In network: pay, then claim'), findsOneWidget);
    });

    testWidgets('without the phone\'s location the city centre is used and said', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()..location.where = null;
      harness.api.hospitalsOverride = {
        ...fixtureMap('hospitals'),
        'origin': {'lat': '18.520', 'lng': '73.857', 'source': 'city:Pune'},
      };
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/hospitals');
      expect(find.text('Near the centre of Pune (location not shared)'), findsOneWidget);
      expect((harness.api.calls['networkHospitals']! as Map)['lat'], isNull);
    });

    testWidgets('the case timeline shows the pre-authorisation', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/cases/${fixtureMap('case_planned')['id']}');
      expect(find.text('Cashless pre-authorisation'), findsOneWidget);
      expect(find.text('Approved: ₹1,10,000'), findsOneWidget);
    });
  });

  group('emergency vault', () {
    testWidgets('a shared document is listed and saved on the phone', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/more/vault');

      final [policy] = fixtureList('vault_rahul').map(VaultDoc.fromJson).toList();
      expect(find.text('Policy schedule: Suraksha Health (synthetic)'), findsOneWidget);
      expect(find.text('Shared with you by Baba'), findsOneWidget);
      expect(find.text('Saved on this phone'), findsOneWidget);
      expect(harness.vault.files.keys, contains('vdoc_${policy.id}'));
      expect(harness.api.calls['vaultContent'], policy.id);
      expect(find.byType(PopupMenuButton<String>), findsNothing, reason: 'only the owner shares or deletes');
    });

    testWidgets('offline, the saved list and copies still open', (tester) async {
      useSmallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/more/vault');

      harness.api.vaultOffline = true;
      harness.api.calls.remove('vaultContent');
      await tester.fling(find.text('Policy schedule: Suraksha Health (synthetic)'), const Offset(0, 500), 1000);
      await tester.pumpAndSettle();
      expect(find.text('Offline: showing the copies saved on this phone'), findsOneWidget);
      await tester.tap(find.text('Policy schedule: Suraksha Health (synthetic)'));
      await tester.pumpAndSettle();
      expect(find.textContaining('The encrypted copy is saved on this phone'), findsOneWidget);
      expect(harness.api.calls.containsKey('vaultContent'), isFalse);
    });

    testWidgets('the owner can share with a circle member and stop sharing', (tester) async {
      useSmallPhone(tester);
      final harness = Harness()
        ..api.vaultFixture = 'vault_baba'
        ..api.familyFixture = 'family_baba';
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/more/vault');
      expect(find.text('Shared with Rahul Deshmukh'), findsOneWidget);

      await tester.tap(find.byType(PopupMenuButton<String>));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Stop sharing with Rahul Deshmukh'));
      await tester.pumpAndSettle();
      final rahulId = (fixtureMap('family_baba')['my_circle'] as Map)['members'][0]['user_id'];
      expect((harness.api.calls['unshareVaultDocument']! as Map)['member'], rahulId);
    });
  });
}
