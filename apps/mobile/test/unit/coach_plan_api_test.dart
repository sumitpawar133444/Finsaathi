import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/dio_api.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/secure_store.dart';

import '../support/fakes.dart';

class _Adapter implements HttpClientAdapter {
  _Adapter(this.answer);

  final Object? Function(RequestOptions options) answer;
  final requests = <RequestOptions>[];

  @override
  Future<ResponseBody> fetch(RequestOptions options, Stream<Uint8List>? requestStream, Future<void>? cancel) async {
    requests.add(options);
    final body = answer(options);
    return ResponseBody.fromString(
      body == null ? '' : jsonEncode(body),
      body == null ? 204 : 200,
      headers: {
        Headers.contentTypeHeader: ['application/json'],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  test('profile, history and budget: endpoints, bodies and parsing', () async {
    final adapter = _Adapter(
      (options) => switch ((options.method, options.path)) {
        ('GET', '/profile/history') => fixture('profile_history'),
        ('GET' || 'PATCH', '/profile') => fixture('profile'),
        _ => fixture('budget'),
      },
    );
    final client = DioSaathiApi(
      Dio(BaseOptions(baseUrl: 'http://api.test'))..httpClientAdapter = adapter,
      TokenStore(MemorySecureStore()),
    );

    final profile = await client.moneyProfile();
    expect(profile.income, '92000.00');
    expect(profile.fixed.first.userSet, isTrue);
    expect(profile.overrides, {'emergency_fund_target_months': '6.00', 'rent': '23400.00'});
    expect(profile.goals.last.onTrack, isFalse);
    expect(profile.netWorth, '74450.00');
    expect(profile.facts.firstWhere((fact) => fact.key == 'override_rent').evidence.source, 'user_input');

    await client.updateMoneyProfile({'rent': '25000', 'emergency_fund_target_months': null});
    expect((adapter.requests.last.method, adapter.requests.last.path), ('PATCH', '/profile'));
    expect(adapter.requests.last.data, {'rent': '25000', 'emergency_fund_target_months': null});

    final history = await client.profileHistory();
    expect(history.changes.first.textIn('mr'), startsWith('नोव्हेंबर 2026'));
    expect(history.snapshots.first.fixedCosts, '46698.00');

    final budget = await client.budget();
    expect(budget.fits, isFalse);
    expect(budget.fact(budget.warnings.single.factKey)?.value, '24098.00');
    await client.saveBudget({'food': '3000'});
    expect((adapter.requests.last.method, adapter.requests.last.path), ('PUT', '/budget'));
    expect(adapter.requests.last.data, {
      'categories': [
        {'category': 'food', 'amount': '3000'},
      ],
    });
  });

  test('planner: simulate, saved scenarios and on-track use the C7 endpoints', () async {
    final adapter = _Adapter(
      (options) => switch ((options.method, options.path)) {
        ('POST', '/plan/simulate') => fixture('plan_simulate_rent'),
        ('GET', '/plan/scenarios') => fixture('plan_scenarios'),
        ('POST', '/plan/scenarios') => (fixtureMap('plan_scenarios')['scenarios'] as List).first,
        ('DELETE', _) => null,
        _ => fixture('plan_on_track'),
      },
    );
    final client = DioSaathiApi(
      Dio(BaseOptions(baseUrl: 'http://api.test'))..httpClientAdapter = adapter,
      TokenStore(MemorySecureStore()),
    );
    const rent = PlanScenario('fixed_cost_change', {'category': 'rent', 'delta': '5000', 'from_month': '2027-04'});

    final result = await client.simulatePlan([rent]);
    expect(adapter.requests.last.data, {
      'scenarios': [
        {'type': 'fixed_cost_change', 'category': 'rent', 'delta': '5000', 'from_month': '2027-04'},
      ],
    });
    expect(result.label, 'modelling');
    expect(result.goals.last.deltaMonths, 21);
    expect(result.goals.last.scenario.expectedCompletion, '2032-07-02');
    expect(result.summary.freeCashChangeMonth.scenario, '-6098.00');
    expect(result.thirtyDay?.scenarioShortfall?.amount, '4800.00');

    final saved = await client.savedScenarios();
    expect(saved.single.scenarios.map((s) => s.type), ['category_change', 'fixed_cost_change']);
    await client.saveScenario('Rent up', [rent], allocateTo: 'g1');
    expect(adapter.requests.last.path, '/plan/scenarios');
    expect((adapter.requests.last.data as Map)['allocate_to'], 'g1');
    await client.deleteScenario('s1');
    expect((adapter.requests.last.method, adapter.requests.last.path), ('DELETE', '/plan/scenarios/s1'));

    final plan = await client.goalOnTrack('g1');
    expect(adapter.requests.last.path, '/plan/goals/g1/on-track');
    expect(plan.possible, isFalse);
    expect(plan.cuts.first.nameIn('hi'), 'क्रेडिट कार्ड');
    expect(plan.result?.deltaMonths, -17);
  });

  test('the chat scenario card parses its goals and summary', () {
    final card = ChatCard.fromJson((fixtureMap('assistant_scenario')['reply'] as Map)['card'] as Map<String, dynamic>);
    final scenario = card.scenario!;
    expect(scenario.goals.last.scenarioCompletion, '2030-07-02');
    expect(scenario.goals.last.deltaMonths, -3);
    expect(scenario.summary.changeMonth, '2027-01');
    expect(scenario.disclosure['hi'], isNotEmpty);
  });
}
