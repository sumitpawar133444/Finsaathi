import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/coach/budget_page.dart';
import 'package:saathi/features/coach/coach_widgets.dart';
import 'package:saathi/features/coach/money_profile_page.dart';
import 'package:saathi/features/coach/plan_page.dart';
import 'package:saathi/features/consents/consents_page.dart';
import 'package:saathi/features/more/more_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const carGoal = '7b8d0016-a70c-4a75-a32c-d490ec65dc3a';
const savedId = '5e5d6aab-8d15-4332-934a-3d1666c685ce';
const diningMessage = 'What if I cut dining out by 30%?';

Future<Harness> open(WidgetTester tester, String location, {String locale = 'en', Harness? harness}) async {
  useSmallPhone(tester, textScale: 1.3);
  final h = harness ?? Harness();
  await h.pump(tester, session: signedInAs('me'), locale: locale);
  await h.go(tester, location);
  return h;
}

/// Scrolls the page's list until [finder] is built: down from where it is, else down from the top (the list only
/// builds what is near the screen).
Future<void> reveal(WidgetTester tester, Finder finder) async {
  final list = find.byType(Scrollable).first;
  try {
    await tester.scrollUntilVisible(finder, 200, scrollable: list, maxScrolls: 40);
  } on StateError {
    tester.state<ScrollableState>(list).position.jumpTo(0);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(finder, 200, scrollable: list, maxScrolls: 80);
  }
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) await reveal(tester, finder);
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder line(String label, String value) =>
    find.descendant(of: find.widgetWithText(CoachLine, label), matching: find.text(value));

/// The table row with [label] and the two values side by side.
void expectRow(String label, String baseline, String scenario) {
  final table = find.ancestor(of: find.text(label), matching: find.byType(CompareTable)).first;
  expect(
    find.descendant(of: table, matching: find.text(baseline)),
    findsWidgets,
    reason: '$label now',
  );
  expect(
    find.descendant(of: table, matching: find.text(scenario)),
    findsWidgets,
    reason: '$label with changes',
  );
}

/// The goal card named [goal] in the planner's results.
Finder goalCard(String goal) => find.widgetWithText(PlanGoalCard, goal);

Future<void> choose(WidgetTester tester, String dropdownKey, String item) async {
  await tapVisible(tester, find.byKey(ValueKey(dropdownKey)));
  await tester.tap(find.text(item).last);
  await tester.pumpAndSettle();
}

Future<void> addChange(WidgetTester tester, String chip) async {
  await tapVisible(tester, find.widgetWithText(ActionChip, chip));
}

Future<void> simulate(WidgetTester tester) =>
    tapVisible(tester, find.widgetWithText(FilledButton, en.coachPlanSimulate));

/// Builds "cut food and dining by 30%" with the chip, the category list and the slider.
Future<void> buildDiningCut(WidgetTester tester) async {
  await addChange(tester, en.coachPlanTypeCategory);
  await choose(tester, 'plan-0-${en.coachPlanCategory}', 'Food and dining');
  tester.widget<Slider>(find.byKey(const ValueKey('plan-0-pct'))).onChanged!(-30);
  await tester.pumpAndSettle();
  expect(find.text(en.coachPlanChangeBy('-30')), findsOneWidget);
}

void main() {
  group('money profile', () {
    testWidgets('income, fixed costs, fund, debts, goals and net worth, with sources', (tester) async {
      await open(tester, '/profile-money');
      expect(line(en.coachProfileIncomeMonthly, '₹92,000'), findsOneWidget);
      expect(find.text('ACME SOFTWARE PVT LTD (synthetic) · ₹92,000'), findsOneWidget);
      expect(line(en.coachProfileFixedTotal, '₹49,098'), findsOneWidget);
      expect(line('Rent', '₹23,400'), findsOneWidget);
      expect(find.text(en.coachYouEntered), findsWidgets, reason: 'rent is the user\'s figure');
      await reveal(tester, find.text(en.coachProfileEmergencyCover('1.23', '6')));
      expect(line(en.coachProfileGap, '₹2,75,392'), findsOneWidget);
      await reveal(tester, line(en.coachProfileEmis, '₹14,200'));
      expect(line(en.coachProfileOutstanding, '₹4,28,300'), findsOneWidget);
      await reveal(tester, find.text(en.coachProfileGoalTarget('₹8,00,000', formatDay('2028-12-31', 'en'))));
      expect(find.text(en.coachProfileBehind), findsOneWidget);
      expect(find.text(en.coachProfileOnTrack), findsOneWidget);
      await reveal(tester, line(en.insightsNetWorth, '₹74,450'));
      await tapVisible(tester, find.text(en.evidenceTitle).first);
      expect(find.text('Monthly rent you entered'), findsOneWidget);
      expect(find.text('Months of essential spending your bank balance covers'), findsOneWidget);
      expect(find.text('1.23'), findsOneWidget, reason: 'months, not rupees');
      expect(find.textContaining('saathi_config · config/rules/profile.yaml:average_months'), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('own figures: only changes are sent, an emptied field goes back to the worked-out one', (tester) async {
      final harness = await open(tester, '/profile-money');
      await tester.tap(find.byTooltip(en.coachProfileEdit));
      await tester.pumpAndSettle();
      expect(find.text(en.coachProfileEditTitle), findsOneWidget);
      expect(find.text(en.coachProfileEditNow('₹92,000')), findsOneWidget);
      final rent = find.byKey(const ValueKey('override-rent'));
      final target = find.byKey(const ValueKey('override-emergency_fund_target_months'));
      expect(tester.widget<TextField>(rent).controller!.text, '23400');
      expect(tester.widget<TextField>(target).controller!.text, '6');

      await tester.enterText(find.byKey(const ValueKey('override-income')), 'lots');
      await tapVisible(tester, find.widgetWithText(FilledButton, en.coachProfileSave));
      expect(find.text(en.coachInvalidAmount), findsOneWidget);
      expect(harness.api.calls.containsKey('updateMoneyProfile'), isFalse);

      await tester.enterText(find.byKey(const ValueKey('override-income')), '');
      await tester.enterText(rent, '25000');
      await tester.enterText(target, '');
      await tapVisible(tester, find.widgetWithText(FilledButton, en.coachProfileSave));
      expect(harness.api.calls['updateMoneyProfile'], {'rent': '25000', 'emergency_fund_target_months': null});
      expect(find.text(en.coachProfileSaved), findsOneWidget);
      expect(find.text(en.coachProfileEditTitle), findsNothing);
      expect(line('Rent', '₹25,000'), findsOneWidget, reason: 'the server\'s answer is shown');
    });

    testWidgets('needs lead to the consent, the income field and goals', (tester) async {
      final harness = Harness();
      harness.api.profileJson = {
        ...fixtureMap('profile'),
        'needs': [
          {'key': 'income', 'reason': "Saathi doesn't know your monthly income yet. You can enter it."},
          {'key': 'net_worth', 'needs_consent': 'net_worth', 'reason': 'Net worth needs the net-worth consent.'},
        ],
      };
      await open(tester, '/profile-money', harness: harness);
      expect(find.text(en.coachProfileNeedsTitle), findsOneWidget);
      expect(find.text(en.coachProfileNeedIncome), findsOneWidget);
      await tapVisible(tester, find.widgetWithText(OutlinedButton, en.coachProfileEnterIncome));
      expect(find.text(en.coachProfileEditTitle), findsOneWidget);
      Navigator.of(tester.element(find.text(en.coachProfileEditTitle))).pop();
      await tester.pumpAndSettle();
      await tapVisible(tester, find.widgetWithText(OutlinedButton, en.coachProfileGiveConsent));
      expect(tester.widget<ConsentsPage>(find.byType(ConsentsPage)).highlight, 'net_worth');
    });

    testWidgets('what changed: the server\'s sentences and each snapshot', (tester) async {
      await open(tester, '/profile-money');
      await reveal(tester, find.text('Fixed costs up ₹2,400 since November 2026 (rent)'));
      expect(find.text('Variable spending up ₹4,532 since November 2026 (credit card)'), findsOneWidget);
      await reveal(tester, find.text(en.coachProfileSnapshot('November 2026', en.coachProfileSnapshotEdit)));
      expect(find.text(en.coachProfileSnapshot('December 2026', en.coachProfileSnapshotMonthly)), findsOneWidget);
      expect(find.text(en.coachProfileSnapshotFigures('₹46,698', '₹39,534')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a goal behind opens the planner\'s on-track cuts, labelled modelling', (tester) async {
      final harness = await open(tester, '/profile-money');
      await reveal(tester, find.text(en.coachProfileBackOnTrack));
      await tapVisible(tester, find.text(en.coachProfileBackOnTrack));
      expect(find.byType(PlanPage), findsOneWidget);
      expect(harness.api.calls['goalOnTrack'], carGoal);
      await reveal(tester, find.text(en.coachPlanOnTrackTitle('Car')));
      expect(find.text(en.coachModelling), findsWidgets);
    });
  });

  group('budget', () {
    testWidgets('the plan prefilled from the server, its check and the over-income warning', (tester) async {
      await open(tester, '/budget');
      expect(find.text('Credit card'), findsOneWidget);
      expect(find.text(en.coachBudgetAverage('₹29,333')), findsOneWidget);
      expect(tester.widget<TextField>(find.byKey(const ValueKey('budget-food'))).controller!.text, '4000');
      await reveal(tester, find.text(en.coachBudgetOverIncome('₹24,098')));
      expect(line(en.coachBudgetPlanTotal, '₹44,000'), findsOneWidget);
      expect(line(en.coachBudgetLeftOver, '-₹24,098'), findsOneWidget);
      expect(find.text(en.coachBudgetFits), findsNothing);
      expect(tester.takeException(), isNull);
    });

    testWidgets('edit and save sends the amounts as typed; the server\'s answer replaces the check', (tester) async {
      final harness = Harness();
      harness.api.budgetAfterSave = {
        'total': '43000.00',
        'check': {
          ...fixtureMap('budget')['check'] as Map<String, dynamic>,
          'plan': '43000.00',
          'left_over': '2000.00',
          'fits': true,
        },
        'warnings': <Object>[],
      };
      await open(tester, '/budget', harness: harness);
      final food = find.byKey(const ValueKey('budget-food'));
      await tester.enterText(food, 'abc');
      await tapVisible(tester, find.widgetWithText(FilledButton, en.coachBudgetSave));
      await reveal(tester, find.text(en.coachInvalidAmount));
      expect(find.text(en.coachInvalidAmount), findsOneWidget);
      expect(harness.api.calls.containsKey('saveBudget'), isFalse);

      await tester.enterText(food, '3000');
      await tapVisible(tester, find.widgetWithText(FilledButton, en.coachBudgetSave));
      expect(harness.api.calls['saveBudget'], {
        'credit_card': '29000',
        'food': '3000',
        'groceries': '5500',
        'health': '1400',
        'shopping': '1600',
        'transport': '2500',
      });
      expect(find.text(en.coachBudgetSaved), findsOneWidget);
      await reveal(tester, find.text(en.coachBudgetFits));
      expect(find.text(en.coachBudgetOverIncome('₹24,098')), findsNothing);
      expect(line(en.coachBudgetLeftOver, '₹2,000'), findsOneWidget);
      await reveal(tester, food);
      expect(tester.widget<TextField>(food).controller!.text, '3000');
    });
  });

  group('what if', () {
    testWidgets('dining -30%: built with chips and the slider; both goals finish sooner', (tester) async {
      final harness = await open(tester, '/plan');
      expect(find.text(en.coachPlanEmpty), findsOneWidget);
      expect(find.text(en.coachModelling), findsOneWidget);
      await buildDiningCut(tester);
      await simulate(tester);
      expect(harness.api.simulateRequests.single.$1, [
        {'type': 'category_change', 'category': 'food', 'pct': '-30'},
      ]);
      await reveal(tester, find.text(en.coachPlanFreeCash('January 2027')));
      expectRow(en.coachPlanFreeCash('January 2027'), '-₹1,098', '₹102');
      expectRow(en.coachPlanEmergencyMonths, '0.95', '0.97');
      expectRow(en.coachPlanShortfall, '₹4,800', '₹4,640');
      expect(find.textContaining('Not investment advice'), findsOneWidget);

      await reveal(tester, goalCard('Car'));
      final car = goalCard('Car');
      expect(find.descendant(of: car, matching: find.text(en.coachPlanSooner(3))), findsOneWidget);
      expect(find.descendant(of: car, matching: find.text(formatDay('2030-10-02', 'en'))), findsOneWidget);
      expect(find.descendant(of: car, matching: find.text(formatDay('2030-07-02', 'en'))), findsOneWidget);
      expect(find.descendant(of: car, matching: find.text('₹28,400')), findsOneWidget);
      final fund = goalCard('Emergency fund');
      expect(find.descendant(of: fund, matching: find.text(en.coachPlanSooner(2))), findsOneWidget);
      expect(find.descendant(of: fund, matching: find.text(formatDay('2027-10-02', 'en'))), findsOneWidget);

      await reveal(tester, find.text(en.evidenceTitle));
      await tapVisible(tester, find.text(en.evidenceTitle));
      expect(find.text('Car: expected to finish (scenario)'), findsOneWidget);
      expect(find.text('Change 1 (category_change): pct'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await reveal(tester, find.byKey(const ValueKey('plan-0-pct')));
      tester.widget<Slider>(find.byKey(const ValueKey('plan-0-pct'))).onChanged!(-20);
      await tester.pumpAndSettle();
      await reveal(tester, find.text(en.coachPlanStale));
    });

    testWidgets('rent +₹5,000 from April 2027: the car goal moves 21 months later', (tester) async {
      final harness = await open(tester, '/plan');
      await addChange(tester, en.coachPlanTypeFixed);
      await choose(tester, 'plan-0-${en.coachPlanCategory}', 'Rent');
      await tester.enterText(find.byKey(const ValueKey('plan-0-amount')), '5000');
      await choose(tester, 'plan-0-${en.coachPlanFrom}', 'April 2027');
      await simulate(tester);
      expect(harness.api.simulateRequests.single.$1, [
        {'type': 'fixed_cost_change', 'category': 'rent', 'delta': '5000', 'from_month': '2027-04'},
      ]);
      await reveal(tester, find.text(en.coachPlanFreeCash('April 2027')));
      expectRow(en.coachPlanFreeCash('April 2027'), '-₹1,098', '-₹6,098');
      await reveal(tester, goalCard('Car'));
      final car = goalCard('Car');
      expect(find.descendant(of: car, matching: find.text(en.coachPlanLater(21))), findsOneWidget);
      expect(find.descendant(of: car, matching: find.text(formatDay('2032-07-02', 'en'))), findsOneWidget);
      expect(
        find.descendant(of: goalCard('Emergency fund'), matching: find.text(en.coachPlanNoChange)),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);
    });

    testWidgets('a missing amount is flagged and nothing is sent', (tester) async {
      final harness = await open(tester, '/plan');
      await addChange(tester, en.coachPlanTypeOneOff);
      await simulate(tester);
      expect(find.text(en.coachInvalidAmount), findsOneWidget);
      expect(harness.api.simulateRequests, isEmpty);
      await tester.enterText(find.byKey(const ValueKey('plan-0-amount')), '60000');
      await tester.enterText(find.byKey(const ValueKey('plan-0-label')), 'Laptop');
      await simulate(tester);
      expect(harness.api.simulateRequests.single.$1, [
        {'type': 'one_off', 'amount': '60000', 'month': '2027-01', 'label': 'Laptop'},
      ]);
    });

    testWidgets('save with a name, load a saved scenario and delete it', (tester) async {
      final harness = await open(tester, '/plan');
      await reveal(tester, find.text('Dining down, rent up'));
      expect(find.text('Food and dining: -30%'), findsOneWidget);
      expect(find.text('Rent: +₹5,000 from April 2027'), findsOneWidget);

      await tapVisible(tester, find.widgetWithText(TextButton, en.coachPlanLoad));
      expect(harness.api.simulateRequests.single.$1, [
        {'type': 'category_change', 'category': 'food', 'pct': '-30'},
        {'type': 'fixed_cost_change', 'category': 'rent', 'delta': '5000', 'from_month': '2027-04'},
      ]);
      expect(find.text(en.coachPlanChangeBy('-30')), findsOneWidget);
      expect(tester.widget<TextField>(find.byKey(const ValueKey('plan-1-amount'))).controller!.text, '5000');

      await tapVisible(tester, find.widgetWithText(OutlinedButton, en.coachPlanSave));
      await tester.enterText(find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField)), 'Both');
      await tester.tap(find.widgetWithText(FilledButton, en.coachProfileSave));
      await tester.pumpAndSettle();
      final saved = harness.api.calls['saveScenario']! as Map;
      expect(saved['name'], 'Both');
      expect(saved['scenarios'], [
        {'type': 'category_change', 'category': 'food', 'pct': '-30'},
        {'type': 'fixed_cost_change', 'category': 'rent', 'delta': '5000', 'from_month': '2027-04'},
      ]);
      expect(find.text(en.coachPlanSaved), findsOneWidget);
      await reveal(tester, find.text('Both'));

      final dining = find.ancestor(of: find.text('Dining down, rent up'), matching: find.byType(Card)).first;
      await reveal(tester, find.text('Dining down, rent up'));
      await tapVisible(tester, find.descendant(of: dining, matching: find.text(en.coachPlanDelete)));
      expect(find.text(en.coachPlanDeleteConfirm('Dining down, rent up')), findsOneWidget);
      await tester.tap(find.widgetWithText(FilledButton, en.coachPlanDelete));
      await tester.pumpAndSettle();
      expect(harness.api.calls['deleteScenario'], savedId);
      expect(find.text(en.coachPlanDeleted), findsOneWidget);
      expect(find.text('Dining down, rent up'), findsNothing);
      expect(find.text('Both'), findsOneWidget);
    });

    testWidgets('get back on track: capped cuts labelled modelling; try them in the planner', (tester) async {
      final harness = await open(tester, '/plan?goal=$carGoal');
      expect(harness.api.calls['goalOnTrack'], carGoal);
      await reveal(tester, find.text(en.coachPlanOnTrackTitle('Car')));
      expect(find.text(en.coachModelling), findsWidgets);
      await reveal(tester, find.text(en.coachPlanOnTrackNeeded('₹13,400')));
      expect(find.text(en.coachPlanCut('Credit card', '20')), findsOneWidget);
      expect(find.text(en.coachPlanCutDetail('₹29,000', '₹23,200', '₹5,800')), findsOneWidget);
      expect(find.text(en.coachPlanCut('Food and dining', '50')), findsOneWidget);
      expect(line(en.coachPlanTotalSaving, '₹8,600'), findsOneWidget);
      await reveal(tester, find.text(en.coachPlanOnTrackPartly));
      await reveal(tester, find.text(en.coachPlanSooner(17)));
      expect(find.text(formatDay('2029-05-02', 'en')), findsOneWidget);

      await tapVisible(tester, find.widgetWithText(OutlinedButton, en.coachPlanTryThese));
      final (scenarios, allocate) = harness.api.simulateRequests.single;
      expect(scenarios.map((row) => row['category']), ['credit_card', 'food', 'shopping']);
      expect(allocate, carGoal);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a goal still behind with the changes offers the on-track planner', (tester) async {
      final harness = await open(
        tester,
        '/plan?scenarios=${Uri.encodeQueryComponent(jsonEncode([
          {'type': 'category_change', 'category': 'food', 'pct': '-30'},
        ]))}',
      );
      expect(harness.api.simulateRequests.single.$1.single['category'], 'food', reason: 'modelled straight away');
      final back = find.descendant(of: goalCard('Car'), matching: find.text(en.coachProfileBackOnTrack));
      await reveal(tester, back);
      await tapVisible(tester, back);
      expect(harness.api.calls['goalOnTrack'], carGoal);
      await reveal(tester, find.text(en.coachPlanOnTrackTitle('Car')));
    });
  });

  testWidgets('chat: the scenario card shows the goal dates and opens the planner filled in', (tester) async {
    final harness = await open(tester, '/assistant');
    await tester.enterText(find.byType(TextField), diningMessage);
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    expect(find.text(en.coachPlanTitle), findsOneWidget);
    expect(find.text(en.coachModelling), findsOneWidget);
    expect(find.text(formatDay('2030-07-02', 'en')), findsOneWidget);
    expect(find.text(en.coachPlanSooner(3)), findsOneWidget);
    expect(find.text('₹102'), findsWidgets);

    final action = ChatAction.fromJson(
      (fixtureMap('assistant_scenario')['reply']['actions'] as List).first as Map<String, dynamic>,
    );
    final target = targetFor(action)!;
    expect(target.push, isTrue);
    expect(Uri.parse(target.location).path, '/plan');
    expect(planScenariosFromQuery(Uri.parse(target.location).queryParameters['scenarios']).single.toJson(), {
      'type': 'category_change',
      'category': 'food',
      'pct': '-30',
    });
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.text('Open the planner'));
    expect(find.byType(PlanPage), findsOneWidget);
    expect(harness.api.simulateRequests.single.$1, [
      {'type': 'category_change', 'category': 'food', 'pct': '-30'},
    ]);
    expect(find.text(en.coachPlanChangeBy('-30')), findsOneWidget);
  });

  testWidgets('More leads to Money profile, Budget and What if; Home to What if', (tester) async {
    final harness = await open(tester, '/more');
    for (final (title, page) in [
      (en.coachProfileTitle, MoneyProfilePage),
      (en.coachBudgetTitle, BudgetPage),
      (en.coachPlanTitle, PlanPage),
    ]) {
      await tester.scrollUntilVisible(
        find.widgetWithText(ListTile, title),
        200,
        scrollable: find.descendant(of: find.byType(MorePage), matching: find.byType(Scrollable)).first,
      );
      await tapVisible(tester, find.widgetWithText(ListTile, title));
      expect(find.byType(page), findsOneWidget);
      harness.router.pop();
      await tester.pumpAndSettle();
    }
    await harness.go(tester, '/home');
    await reveal(tester, find.text(en.coachPlanTitle));
    await tapVisible(tester, find.text(en.coachPlanTitle));
    expect(find.byType(PlanPage), findsOneWidget);
  });

  test('Hindi and Marathi have their own coach wording', () {
    for (final l10n in [hi, mr]) {
      expect(l10n.coachModelling, isNot(en.coachModelling));
      expect(l10n.coachProfileTitle, isNot(en.coachProfileTitle));
      expect(l10n.coachBudgetOverIncome('₹1'), contains('₹1'));
      expect(l10n.coachPlanLater(21), contains('21'));
      expect(l10n.coachPlanSimulate, isNot(en.coachPlanSimulate));
    }
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: profile, budget and planner fit at 1.3x on 360dp', (
      tester,
    ) async {
      final harness = await open(tester, '/profile-money', locale: code);
      expect(find.text(l10n.coachProfileTitle), findsOneWidget);
      await reveal(tester, find.text(l10n.coachProfileEmergencyCover('1.23', '6')));
      final change = (fixtureMap('profile_history')['changes'] as List).first as Map;
      await reveal(tester, find.text((change['texts'] as Map)[code] as String));
      expect(tester.takeException(), isNull);
      await tester.tap(find.byTooltip(l10n.coachProfileEdit));
      await tester.pumpAndSettle();
      expect(find.text(l10n.coachProfileEditTitle), findsOneWidget);
      expect(tester.takeException(), isNull);
      Navigator.of(tester.element(find.text(l10n.coachProfileEditTitle))).pop();
      await tester.pumpAndSettle();

      await harness.go(tester, '/budget');
      await reveal(tester, find.text(l10n.coachBudgetOverIncome('₹24,098')));
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/plan');
      for (final type in planTypes) {
        final chip = find.widgetWithText(ActionChip, switch (type) {
          'category_change' => l10n.coachPlanTypeCategory,
          'fixed_cost_change' => l10n.coachPlanTypeFixed,
          'income_change' => l10n.coachPlanTypeIncome,
          'one_off' => l10n.coachPlanTypeOneOff,
          'contribution_change' => l10n.coachPlanTypeContribution,
          _ => l10n.coachPlanTypePause,
        });
        await reveal(tester, chip);
        await tapVisible(tester, chip);
      }
      await reveal(tester, find.widgetWithText(FilledButton, l10n.coachPlanSimulate));
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/budget');
      await harness.go(tester, '/plan');
      await tapVisible(tester, find.widgetWithText(ActionChip, l10n.coachPlanTypeCategory));
      await choose(tester, 'plan-0-${l10n.coachPlanCategory}', code == 'hi' ? 'खाना और रेस्टोरेंट' : 'जेवण आणि हॉटेल');
      await tapVisible(tester, find.widgetWithText(FilledButton, l10n.coachPlanSimulate));
      await reveal(tester, find.text(l10n.coachPlanSooner(3)));
      await reveal(tester, find.text((fixtureMap('plan_simulate_dining')['disclosure'] as Map)[code] as String));
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/budget');
      await harness.go(tester, '/plan?goal=$carGoal');
      await reveal(tester, find.text(l10n.coachPlanOnTrackTitle('Car')));
      await reveal(tester, find.text(l10n.coachPlanCut('क्रेडिट कार्ड', '20')));
      expect(tester.takeException(), isNull);
    });
  }
}
