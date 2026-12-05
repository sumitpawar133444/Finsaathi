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

  test('options a re-plan superseded are not offered again', () {
    final json = fixtureMap('case_planned');
    final options = (json['options'] as List).cast<Map<String, dynamic>>();
    final old = {
      ...options.first,
      'id': 'old-option',
      'feasible': false,
      'recommended': false,
      'flags': ['superseded'],
    };
    final view = CaseView.fromJson({
      ...json,
      'options': [...options, old],
    });
    expect(view.options.map((option) => option.id), isNot(contains('old-option')));
    expect(view.options, hasLength(options.length));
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
    expect((emi.isSubscription, emi.subscriptionId, emi.titleIn('hi')), (false, null, emi.title));
  });

  test('subscription alerts carry the subscription, answers and their text in each language', () {
    final alerts = fixtureList('alerts').map(SaathiAlert.fromJson).toList();
    expect(alerts.where((alert) => alert.isSubscription), hasLength(7));
    final checkIn = alerts.firstWhere((alert) => alert.type == 'subscription_check_in');
    expect(checkIn.subscriptionId, '64ca0919-00e3-576b-8a7c-3336c49f013a');
    expect(checkIn.titleIn('mr'), 'तुम्ही अजूनही Google One वापरता का?');
    expect(checkIn.suggestions.map((s) => s.answer), ['using', 'not_using', 'ignore']);
    expect(checkIn.suggestions.first.textIn('hi'), 'हाँ, मैं इसे इस्तेमाल करता हूँ');
    final duplicate = alerts.firstWhere((alert) => alert.type == 'subscription_duplicate');
    expect(duplicate.subscriptionId, isNull);
    expect(duplicate.suggestions, isEmpty);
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

  test('consents report what Saathi holds under them; affordability has its own consent', () {
    final consents = fixtureList('consents').map(Consent.fromJson).toList();
    expect(consents.map((consent) => consent.template), [
      'affordability',
      'what_if',
      'net_worth',
      'insights',
      'cashflow_alerts',
    ]);
    final cashflow = consents.firstWhere((consent) => consent.template == 'cashflow_alerts');
    expect(cashflow.isOn, isTrue);
    expect(cashflow.recordsHeld, 504);
    expect(cashflow.usedBy, contains('emi_bounce_predictor'));
    expect(cashflow.usedBy, isNot(contains('affordability_check')));
    final afford = consents.firstWhere((consent) => consent.template == 'affordability');
    expect((afford.status, afford.recordsHeld), ('ACTIVE', 255));
    expect(afford.usedBy, ['affordability_check']);
  });

  test('eight consent templates; affordability reads deposits once, for six months', () {
    final templates = fixtureList('consent_templates').map(ConsentTemplate.fromJson).toList();
    expect(templates.map((template) => template.name), [
      'cashflow_alerts',
      'emergency_once',
      'family_policy',
      'readiness_full',
      'affordability',
      'insights',
      'what_if',
      'net_worth',
    ]);
    final afford = templates.firstWhere((template) => template.name == 'affordability');
    expect((afford.fetchType, afford.dataRangeMonths), ('ONETIME', 6));
    expect(afford.fiTypes, ['DEPOSIT']);
    expect(afford.usedBy, ['affordability_check']);
  });

  group('Saathi chat', () {
    const chatFixtures = [
      'assistant_greeting',
      'assistant_greeting_hi',
      'assistant_greeting_mr',
      'assistant_car_1',
      'assistant_car_2',
      'assistant_emi',
      'assistant_readiness',
      'assistant_hospital',
      'assistant_goal_draft',
      'assistant_afford',
      'assistant_loan',
    ];

    test('every reply parses, and every figure in it has a source, a reference and a time', () {
      for (final name in chatFixtures) {
        final turn = SendResult.fromJson(fixtureMap(name));
        expect(turn.user.fromUser, isTrue, reason: name);
        expect(turn.reply.fromUser, isFalse, reason: name);
        expect(turn.conversation.lastMessage, turn.reply.text, reason: name);
        expect(turn.user.facts, isEmpty, reason: name);
        expect(turn.user.actions, isEmpty, reason: name);
        expect(turn.user.card, isNull, reason: name);
        for (final fact in turn.reply.facts) {
          expect(fact.evidence.source, isNotEmpty, reason: '$name ${fact.key}');
          expect(fact.evidence.sourceRef, isNotEmpty, reason: '$name ${fact.key}');
          expect(fact.evidence.observedAt, isNotNull, reason: '$name ${fact.key}');
        }
      }
    });

    test('the greeting offers four quick replies that send their own text', () {
      final reply = SendResult.fromJson(fixtureMap('assistant_greeting')).reply;
      expect(reply.intent, 'greeting');
      expect(reply.actions.every((action) => action.isReply), isTrue);
      expect(reply.actions.map((action) => action.replyText), [
        'I want to buy a car',
        'My salary is late',
        'Hospital emergency',
        'I was scammed',
      ]);
    });

    test('the car purchase: price asked, then the verdict with the afford card, all options and the loans', () {
      final first = SendResult.fromJson(fixtureMap('assistant_car_1'));
      final second = SendResult.fromJson(fixtureMap('assistant_car_2'));
      expect(second.conversation.id, first.conversation.id);
      expect(first.reply.actions, isEmpty);
      expect(first.reply.card, isNull);
      expect(second.reply.actions.map((action) => (action.kind, action.route)), [
        ('open', 'afford'),
        ('open', 'loans'),
      ]);
      expect(second.reply.actions.first.params, {'item': 'car', 'price': '800000.00', 'category': 'car'});
      expect(second.reply.actions.last.params, {'category': 'car', 'amount': '800000.00'});
      final price = second.reply.facts.first;
      expect((price.key, price.value, price.evidence.source), ('price', '800000.00', 'user_message'));
      final card = second.reply.card!.afford!;
      expect((card.verdict, card.dataSource, card.recommended, card.goalImpact), ('not_now', 'accounts', null, null));
      expect(card.quotes.map((quote) => quote.lenderId), ['sbi', 'pnb', 'bank_of_baroda']);
    });

    test('afford in chat: the verdict card with the top three lenders and both actions', () {
      final reply = SendResult.fromJson(fixtureMap('assistant_afford')).reply;
      expect(reply.intent, 'afford');
      final card = reply.card!.afford!;
      expect(reply.card!.loanCompare, isNull);
      expect((card.item, card.category, card.price, card.verdict), ('car', 'car', '800000.00', 'not_now'));
      final sbi = card.quotes.first;
      expect(
        (sbi.rank, sbi.rateMin, sbi.rateMax, sbi.emiMin, sbi.emiMax, sbi.lastVerified),
        (1, '8.55', '9.50', '13146', '13441', '2026-11-15'),
      );
      expect(card.disclaimer, contains('FinSaathi earns nothing'));
      expect(reply.actions.map((action) => action.route), ['afford', 'loans']);
    });

    test('a loan in chat: the loan_compare card and the loans action with the amount and length', () {
      final reply = SendResult.fromJson(fixtureMap('assistant_loan')).reply;
      final card = reply.card!.loanCompare!;
      expect(
        (card.category, card.amount, card.tenureMonths, card.ranking),
        ('car', '640000.00', 60, 'worst_case_total_cost'),
      );
      expect(card.quotes.map((quote) => quote.rank), [1, 2, 3]);
      final action = reply.actions.single;
      expect(action.route, 'loans');
      expect(action.params, {'category': 'car', 'tenure_months': 60, 'amount': '640000.00'});
    });

    test('the EMI reply: shortfall facts and the cash-flow card', () {
      final reply = SendResult.fromJson(fixtureMap('assistant_emi')).reply;
      final facts = {for (final fact in reply.facts) fact.key: fact.value};
      expect((facts['emi_amount'], facts['projected_balance'], facts['shortfall']), ('14200.00', '9800.00', '4400.00'));
      expect(facts['salary_usual_day'], 7);
      final card = reply.card!.cashflow!;
      expect(reply.card!.readiness, isNull);
      expect((card.balance, card.asOf, card.accountLabel), ('11000.00', '2026-12-02', 'salary account'));
      expect((card.lowestBalance, card.lowestDate), ('-17000.00', '2026-12-09'));
      expect((card.nextEmiAmount, card.nextEmiDate), ('14200.00', '2026-12-05'));
      expect((card.shortfallAmount, card.shortfallDate), ('4400.00', '2026-12-05'));
      expect(card.days, hasLength(14));
      expect(card.source, 'core.signals.cashflow_forecast');
      expect(reply.actions.single.route, 'alerts');
    });

    test('the readiness reply: score 62 with its fixes', () {
      final reply = SendResult.fromJson(fixtureMap('assistant_readiness')).reply;
      final card = reply.card!.readiness!;
      expect(card.score, 62);
      expect(card.fixes.map((fix) => (fix.text, fix.estimatedGain)), [
        ('add a health top-up', '12.00'),
        ('build 1 more month of emergency fund', '5.00'),
      ]);
      expect(reply.facts.single.value, 62);
      expect(reply.actions.single.route, 'readiness');
    });

    test('the hospital reply hands over to Money SOS with the text', () {
      final turn = SendResult.fromJson(fixtureMap('assistant_hospital'));
      final action = turn.reply.actions.single;
      expect((action.route, action.params['text']), ('sos', turn.user.text));
    });

    test('conversations list newest first, and one reopens with every message', () {
      final list = fixtureList('assistant_conversations').map(ConversationSummary.fromJson).toList();
      expect(list, hasLength(7));
      expect(list.every((c) => c.title.isNotEmpty && c.updatedAt != null && c.lastMessage != null), isTrue);
      final detail = ConversationDetail.fromJson(fixtureMap('assistant_car_conversation'));
      expect(detail.summary.title, 'I want to buy a car');
      expect(detail.messages.map((m) => (m.role, m.intent)), [
        ('user', 'afford'),
        ('saathi', 'afford'),
        ('user', 'afford'),
        ('saathi', 'afford'),
      ]);
    });
  });

  group('savings goals', () {
    test("every figure is the server's decimal string, as sent, and each has its fact", () {
      final goals = fixtureList('goals').map(Goal.fromJson).toList();
      expect(goals.map((goal) => (goal.name, goal.type, goal.priority, goal.status)), [
        ('Emergency fund', 'emergency_fund', 'high', 'active'),
        ('Car', 'vehicle', 'medium', 'active'),
      ]);
      final fund = goals.first;
      expect((fund.targetAmount, fund.currentSavings, fund.monthlyContribution), ('150000.00', '60000.00', '8000.00'));
      expect((fund.remaining, fund.progressPct, fund.monthsLeft), ('90000.00', 40, 12));
      expect(
        (fund.requiredMonthly, fund.targetDate, fund.expectedCompletion, fund.onTrack),
        ('7500.00', '2027-12-31', '2027-12-02', true),
      );
      expect(goals.last.onTrack, isFalse);
      for (final goal in goals) {
        final keys = {for (final fact in goal.facts) fact.key};
        expect(keys, containsAll(['remaining', 'progress_pct', 'required_monthly', 'expected_completion', 'on_track']));
        for (final fact in goal.facts) {
          expect(fact.evidence.source, anyOf('user_input', 'saathi_calculation'), reason: fact.key);
          expect(fact.evidence.sourceRef, isNotEmpty, reason: fact.key);
          expect(fact.evidence.observedAt, isNotNull, reason: fact.key);
        }
      }
      expect(Goal.fromJson(fixtureMap('goal')).id, fund.id);
    });

    test('a goal without a date or monthly amount has no monthly need, finish or on-track: they stay null', () {
      final goal = Goal.fromJson({
        ...fixtureMap('goal'),
        'target_date': null,
        'monthly_contribution': null,
        'months_left': null,
        'required_monthly': null,
        'expected_completion': null,
        'on_track': null,
      });
      expect((goal.targetDate, goal.monthlyContribution, goal.requiredMonthly), (null, null, null));
      expect((goal.expectedCompletion, goal.onTrack, goal.monthsLeft), (null, null, null));
    });

    test("Saathi's goal draft: the card's figures and the action's params for the form", () {
      final reply = SendResult.fromJson(fixtureMap('assistant_goal_draft')).reply;
      final card = reply.card!.goalDraft!;
      expect(reply.card!.cashflow, isNull);
      expect(
        (card.name, card.type, card.targetAmount, card.targetDate),
        ('Car', 'vehicle', '1000000.00', '2028-12-31'),
      );
      expect((card.currentSavings, card.requiredMonthly), ('0.00', '41700.00'));
      final action = reply.actions.single;
      expect((action.kind, action.route, action.label), ('open', 'goals', 'Create this goal'));
      expect(GoalDraft.fromJson(action.params).toQuery(), {
        'name': 'Car',
        'type': 'vehicle',
        'target_amount': '1000000.00',
        'target_date': '2028-12-31',
      });
      expect(reply.facts.firstWhere((fact) => fact.key == 'required_monthly').value, '41700.00');
    });
  });

  group('loans and affordability', () {
    test('the catalogue: lenders, tenure defaults and limits, the disclaimer', () {
      final catalogue = LenderCatalogue.fromJson(fixtureMap('lenders'));
      expect(catalogue.lenders, hasLength(10));
      expect(catalogue.defaultTenureMonths, {'personal': 24, 'car': 60, 'two_wheeler': 36, 'home': 240});
      expect((catalogue.tenureMonthsMin, catalogue.tenureMonthsMax), (3, 360));
      expect(catalogue.ranking, 'worst_case_total_cost');
      expect(catalogue.disclaimer, contains('does not rank by commission'));
      final sbi = catalogue.lenders.first;
      expect(
        (sbi.id, sbi.kind, sbi.products.first.rateMinPct, sbi.products.first.lastVerified),
        ('sbi', 'bank', '10.00', '2026-11-15'),
      );
    });

    test("the comparison keeps the server's order; unknown highest rates stay null; the ineligible one is last", () {
      final comparison = LoanComparison.fromJson(fixtureMap('loans_compare_car'));
      expect((comparison.category, comparison.amount, comparison.tenureMonths), ('car', '640000', 60));
      expect(comparison.quotes.map((quote) => quote.rank), [1, 2, 3, 4, 5, 6, 7, 8]);
      expect(comparison.quotes.map((quote) => quote.eligible), [true, true, true, true, true, true, true, false]);
      final sbi = comparison.quotes.first;
      expect(
        (sbi.totalCostMin, sbi.totalCostMax, sbi.feeMin, sbi.feeMax, sbi.aprMax),
        ('149940', '167935', '1180', '1475', '9.60'),
      );
      expect(sbi.alsoFrom, hasLength(2));
      final icici = comparison.quotes[5];
      expect((icici.rateMax, icici.emiMax, icici.totalCostMax, icici.aprMax), (null, null, null, null));
      expect(comparison.quotes.last.ineligibleReason, 'This loan runs for 12 to 36 months.');
    });

    test('the afford verdict: every scenario as sent, the lenders for the loan shown and every fact sourced', () {
      final result = AffordResult.fromJson(fixtureMap('afford_car'));
      expect(
        (result.verdict, result.recommended, result.recommendedScenario, result.dataSource),
        ('not_now', null, null, 'accounts'),
      );
      expect(result.scenarios.map((s) => (s.id, s.kind, s.status, s.reason)), [
        ('cash', 'cash', 'not_possible', 'short_of_savings'),
        ('loan_20_down', 'loan', 'not_possible', 'down_payment_above_spare'),
        ('loan_10_down', 'loan', 'not_possible', 'down_payment_above_spare'),
        ('loan_0_down', 'loan', 'high_stress', 'fails_emi_check'),
        ('wait', 'wait', 'not_possible', 'wait_too_long'),
      ]);
      final loan = result.scenarios[1];
      expect(
        (loan.downPayment, loan.principal, loan.emiToIncome, loan.lender!.lenderName),
        ('160000', '640000', '0.300', 'State Bank of India'),
      );
      expect((result.scenarios.last.waitMonths, result.scenarios.last.monthlySaving), (null, '618'));
      expect(result.waitLimitMonths, 36, reason: 'the wait_long_months fact');
      final limit = result.facts.singleWhere((fact) => fact.key == 'wait_long_months').evidence;
      expect((limit.source, limit.sourceRef), ('saathi_config', 'config/rules/affordability.yaml:wait_long_months'));
      expect(AffordResult.fromJson(fixtureMap('afford_needs_input')).waitLimitMonths, isNull);
      expect(result.quotes.map((quote) => quote.principal), ['640000', '640000', '640000']);
      expect(result.needs, isEmpty);
      for (final fact in result.facts) {
        expect(fact.evidence.source, isNotEmpty, reason: fact.key);
        expect(fact.evidence.observedAt, isNotNull, reason: fact.key);
      }
    });

    test('without income and spending: no verdict, what is needed, and the lenders for the price', () {
      final result = AffordResult.fromJson(fixtureMap('afford_needs_input'));
      expect((result.verdict, result.dataSource), (null, null));
      expect(result.scenarios, isEmpty);
      expect(result.needs, ['monthly_income', 'monthly_expenses']);
      expect(result.quotes, hasLength(3));
    });

    test('an afford request sends only what was given, as typed', () {
      expect(const AffordRequest(item: 'car', price: '800000').toJson(), {'item': 'car', 'price': '800000'});
      expect(
        const AffordRequest(
          item: 'car',
          price: '800000',
          category: 'car',
          downPayment: '100000',
          monthlyIncome: '92000',
          monthlyExpenses: '40000',
          existingEmis: '0',
          savings: '300000',
        ).toJson(),
        {
          'item': 'car',
          'price': '800000',
          'category': 'car',
          'down_payment': '100000',
          'monthly_income': '92000',
          'monthly_expenses': '40000',
          'existing_emis': '0',
          'savings': '300000',
        },
      );
    });
  });

  test('sign-in result and profile', () {
    final result = AuthResult.fromJson(fixtureMap('auth_verify'));
    expect(result.needsProfile, isFalse);
    expect(result.user.firstName, 'Rahul');
    expect(result.user.phone, isNot(contains('0000000101')));
    expect(Me.fromJson(result.user.toJson()).id, result.user.id);
  });
}
