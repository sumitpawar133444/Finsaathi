import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';

import '../support/fakes.dart';

/// The typed models against real API responses (test/fixtures/api, from tool/export_fixtures.py).
void main() {
  final now = DateTime.utc(2026, 12, 9);

  test('the family SOS plan reads exactly the fixture figures', () {
    final view = CaseView.fromJson(fixtureMap('case_planned'));
    expect(view.status, 'awaiting_approval');
    expect(view.actingForLabel, 'Baba');
    expect(view.plan.estimate, '160000.00');
    expect(view.plan.cashlessApproved, '110000.00');
    expect(view.plan.payNow, '20000.00');
    expect(view.plan.gap, '30000.00');
    expect(view.plan.recommended, 'Claim + ₹30K plan');
    expect(view.plan.lessBorrowed, '₹1.3 lakh less borrowed than a full loan');
    expect(view.options.first.id, view.plan.recommendedOptionId);
  });

  test('every plan figure has evidence', () {
    final view = CaseView.fromJson(fixtureMap('case_planned'));
    for (final key in ['estimate', 'cashless_approved', 'pay_now', 'gap']) {
      final fact = view.fact(key)!;
      expect(fact.evidence.source, isNotEmpty, reason: key);
      expect(fact.evidence.sourceRef, isNotEmpty, reason: key);
      expect(fact.evidence.observedAt, isNotNull, reason: key);
    }
    final recommended = view.options.firstWhere((option) => option.recommended);
    expect(view.factsById(recommended.evidenceRefs).map((fact) => fact.key), containsAll(['pay_now', 'gap']));
  });

  test('option scores carry only cost, risk, time and effort: never commission', () {
    final view = CaseView.fromJson(fixtureMap('case_planned'));
    for (final option in view.options) {
      expect(option.scores.keys.toSet(), {'cost', 'risk', 'time', 'effort'});
    }
    expect(view.raw.toString().toLowerCase(), isNot(contains('commission')));
  });

  test('readiness is 62 with the two fixture fixes', () {
    final readiness = Readiness.fromJson(fixtureMap('readiness'));
    expect(readiness.score, 62);
    expect(readiness.fixes.map((fix) => fix.text), ['add a health top-up', 'build 1 more month of emergency fund']);
    expect(readiness.components.map((c) => c.key), containsAll(['emergency_fund', 'health_cover', 'debt_load']));
  });

  test('alerts carry their evidence and suggestions', () {
    final alerts = fixtureList('alerts').map(SaathiAlert.fromJson).toList();
    final emi = alerts.firstWhere((alert) => alert.type == 'emi_bounce');
    expect(emi.title, 'EMI on 5th may bounce — move ₹4,400 from savings?');
    expect(emi.facts.firstWhere((fact) => fact.key == 'shortfall').value, '4400.00');
    expect(emi.suggestions.first.amount, '4400.00');
  });

  test('family: Rahul can act for Baba; Baba sees Rahul with three scopes', () {
    final rahul = FamilyOverview.fromJson(fixtureMap('family_rahul'));
    final owners = rahul.canActFor(now);
    expect(owners.single.ownerLabel, 'Baba');
    expect(owners.single.ownerUserId, isNotNull);
    final baba = FamilyOverview.fromJson(fixtureMap('family_baba'));
    final member = baba.members.single;
    expect(
      [
        for (final scope in grantableScopes)
          if (member.hasScope(scope, now)) scope,
      ],
      ['view_policy', 'raise_claim', 'track_case'],
    );
    expect(grantableScopes, isNot(contains('move_owner_money')));
  });

  test('scopes past their expiry no longer count', () {
    final json = fixtureMap('family_rahul');
    final row = Map<String, dynamic>.from((json['member_of'] as List).first as Map);
    row['scopes'] = [
      {'scope': 'raise_claim', 'granted_at': '2026-11-20T12:30:00Z', 'expires_at': '2026-12-01T00:00:00Z'},
    ];
    final member = FamilyMember.fromJson(row);
    expect(member.hasScope('raise_claim', now), isFalse);
  });

  test('the appeal cites clause 4.2 and the hospital record for ₹18,000', () {
    final appeal = Appeal.fromJson(fixtureMap('appeal'));
    expect(appeal.deductedAmount, '18000.00');
    expect(appeal.stage, 'insurer');
    expect(appeal.isDraft, isTrue);
    expect(
      appeal.citedFacts.map((fact) => fact.key),
      containsAll(['clause_4_2', 'hospital_record', 'deducted_amount']),
    );
    expect(appeal.draftRendered, isNot(contains('[F')));
  });

  test('money owed: T+5 deadline and ₹100 compensation after it', () {
    final row = MoneyOwed.fromJson(fixtureList('money_owed').single);
    expect((row.amount, row.txnDate, row.tatDeadline), ('20000.00', '2026-12-09', '2026-12-14'));
    expect(row.compensationDue, '100.00');
    expect(row.overdue, isTrue);
    expect(row.canRaise, isTrue);
    expect(row.rule!.tatDays, 5);
  });

  test('consents report what Saathi holds under them', () {
    final consent = Consent.fromJson(fixtureList('consents').single);
    expect(consent.isOn, isTrue);
    expect(consent.recordsHeld, 504);
    expect(consent.usedBy, contains('emi_bounce_predictor'));
  });

  test('sign-in result and profile', () {
    final result = AuthResult.fromJson(fixtureMap('auth_verify'));
    expect(result.needsProfile, isFalse);
    expect(result.user.firstName, 'Rahul');
    expect(result.user.phone, isNot(contains('0000000101')));
    expect(Me.fromJson(result.user.toJson()).id, result.user.id);
  });
}
