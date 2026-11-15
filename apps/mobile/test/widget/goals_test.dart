import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/features/assistant/assistant_page.dart';
import 'package:saathi/features/goals/goals_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const goalAsk = 'I want to save 10 lakh for a car by December 2028';

Json emergencyRow() => fixtureList('goals')[0];
Json carRow() => fixtureList('goals')[1];

/// A finished goal, as the server would return it: no monthly need, no expected finish.
Json completedRow() => {
  ...emergencyRow(),
  'id': 'goal-done',
  'name': 'Laptop',
  'type': 'custom',
  'status': 'completed',
  'target_date': null,
  'remaining': '0.00',
  'progress_pct': 100,
  'months_left': null,
  'required_monthly': null,
  'expected_completion': null,
  'on_track': null,
};

/// Signs Rahul in and opens Goals on a 360dp phone at 1.3x text.
Future<Harness> openGoals(WidgetTester tester, {List<Json>? rows, String locale = 'en'}) async {
  useSmallPhone(tester, textScale: 1.3);
  final harness = Harness();
  if (rows != null) harness.api.goalRows = rows;
  await harness.pump(tester, session: signedInAs('me'), locale: locale);
  await harness.go(tester, '/goals');
  return harness;
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

/// Scrolls the page's list from the top until [finder] is built and on screen, then taps it.
Future<void> tapInList(WidgetTester tester, Finder finder) async {
  final list = find.byType(Scrollable).first;
  tester.state<ScrollableState>(list).position.jumpTo(0);
  await tester.pump();
  await tester.scrollUntilVisible(finder, 200, scrollable: list);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<void> typeInto(WidgetTester tester, String label, String text) async {
  await tester.ensureVisible(field(label));
  await tester.pumpAndSettle();
  await tester.enterText(field(label), text);
  await tester.pump();
}

Finder field(String label) => find.widgetWithText(TextFormField, label);

String fieldText(WidgetTester tester, String label) => tester.widget<TextFormField>(field(label)).controller!.text;

Finder inSheet(Finder finder) => find.descendant(of: find.byType(BottomSheet), matching: finder);

bool chipSelected(WidgetTester tester, String label) =>
    tester.widget<ChoiceChip>(find.widgetWithText(ChoiceChip, label)).selected;

String location(Harness harness) => harness.router.routerDelegate.currentConfiguration.uri.toString();

Future<void> openMenu(WidgetTester tester, String goalName, String item) async {
  await tapInList(tester, find.byTooltip(en.goalsOptionsFor(goalName)));
  await tester.tap(find.text(item).last);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets("goals show the server's figures as sent, with their sources; completed goals start collapsed", (
    tester,
  ) async {
    await openGoals(tester, rows: [emergencyRow(), carRow(), completedRow()]);

    expect(find.text(en.goalsTitle), findsOneWidget);
    expect(find.text(en.goalsStatusActive), findsWidgets);
    expect(find.text('2'), findsOneWidget, reason: 'two active goals');
    expect(find.text('0'), findsOneWidget, reason: 'none paused');
    expect(find.text('1'), findsOneWidget, reason: 'one completed');

    expect(find.text('Emergency fund'), findsNWidgets(2), reason: 'the name and the type');
    expect(find.text(en.goalsSavedOf('₹60,000', '₹1,50,000')), findsOneWidget);
    expect(find.text(en.goalsProgress(40)), findsOneWidget);
    expect(find.text('₹90,000'), findsOneWidget);
    expect(find.text('₹7,500'), findsOneWidget);
    expect(find.text('December 2027'), findsOneWidget);
    expect(find.text(formatDay('2027-12-02', 'en')), findsOneWidget);
    expect(find.text(en.goalsOnTrack), findsOneWidget);

    await scrollTo(tester, find.text(en.goalsOffTrack));
    expect(find.text('Car'), findsOneWidget);
    expect(find.text(en.goalsTypeVehicle), findsOneWidget);
    expect(find.text('₹6,80,000'), findsOneWidget);
    expect(find.text('₹28,400'), findsOneWidget);
    expect(find.text(formatDay('2030-10-02', 'en')), findsOneWidget);

    expect(find.textContaining('saathi_calculation'), findsNothing, reason: 'the sources start collapsed');
    await tapVisible(tester, find.text(en.evidenceTitle).first);
    expect(find.text('Needed each month (rounded up to the next ₹100)'), findsOneWidget);
    expect(find.text('Source: saathi_calculation · core.decision.goals:required_monthly'), findsOneWidget);
    expect(find.text('Source: user_input · goals/${emergencyRow()['id']}#target_amount'), findsOneWidget);
    expect(find.text(en.goalsYes), findsOneWidget, reason: 'on_track reads as Yes');

    expect(find.text('Laptop'), findsNothing);
    await tapInList(tester, find.text(en.goalsCompletedSection(1)));
    expect(find.text('Laptop'), findsOneWidget);
    expect(find.text(en.goalsProgress(100)), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('no goals: add one, or ask Saathi', (tester) async {
    await openGoals(tester, rows: []);
    expect(find.text(en.goalsEmptyTitle), findsOneWidget);
    expect(find.text(en.goalsEmptyBody), findsOneWidget);
    expect(find.widgetWithText(FilledButton, en.goalsAdd), findsOneWidget);
    await scrollTo(tester, find.text(en.goalsAskHint));
    expect(tester.takeException(), isNull);

    await tapInList(tester, find.text(en.goalsAskSaathi));
    expect(find.byType(AssistantPage), findsOneWidget);
  });

  testWidgets('adding a goal checks the fields are filled, sends what was typed, then shows the server figures', (
    tester,
  ) async {
    final harness = await openGoals(tester, rows: []);
    await tapVisible(tester, find.widgetWithText(FilledButton, en.goalsAdd));
    expect(find.text(en.goalsNewTitle), findsOneWidget);

    await tapVisible(tester, find.text(en.goalsSave));
    expect(find.text(en.goalsFieldRequired), findsNWidgets(2), reason: 'the name and the target');
    expect(find.text(en.goalsChooseType), findsOneWidget);
    expect(harness.api.calls.containsKey('createGoal'), isFalse);

    await typeInto(tester, en.goalsName, '  Goa trip ');
    await tapVisible(tester, find.widgetWithText(ChoiceChip, en.goalsTypeTravel));
    expect(find.text(en.goalsChooseType), findsNothing);
    await typeInto(tester, en.goalsTargetAmount, '2,00,000');
    await typeInto(tester, en.goalsMonthlyContribution, 'five thousand');
    await tapVisible(tester, find.text(en.goalsSave));
    expect(find.text(en.goalsAmountFormat), findsOneWidget);
    expect(harness.api.calls.containsKey('createGoal'), isFalse);
    await typeInto(tester, en.goalsMonthlyContribution, '5000');

    await tapVisible(tester, find.text(en.goalsNoTargetMonth));
    expect(find.text(en.goalsPickMonth), findsOneWidget);
    expect(find.text('2026'), findsOneWidget, reason: 'the picker starts at this year');
    expect(tester.widget<ChoiceChip>(find.widgetWithText(ChoiceChip, 'Nov')).onSelected, isNull);
    await tester.tap(find.byTooltip(en.goalsNextYear));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(ChoiceChip, 'Jun'));
    await tester.pumpAndSettle();
    expect(find.text('June 2027'), findsOneWidget);

    await tapVisible(tester, find.widgetWithText(ChoiceChip, en.goalsPriorityHigh));
    await tapVisible(tester, find.text(en.goalsSave));
    expect(harness.api.calls['createGoal'], {
      'name': 'Goa trip',
      'type': 'travel',
      'target_amount': '200000',
      'target_date': '2027-06-30',
      'monthly_contribution': '5000',
      'priority': 'high',
    });

    expect(find.text(en.goalsSavedTitle), findsOneWidget);
    expect(inSheet(find.text('₹90,000')), findsOneWidget, reason: "the server's remaining, as sent");
    expect(inSheet(find.text('₹7,500')), findsOneWidget);
    expect(inSheet(find.text(en.goalsOnTrack)), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.text(en.goalsDone));
    expect(find.byType(BottomSheet), findsNothing);
    expect(find.text('Goa trip'), findsOneWidget);
  });

  testWidgets("the server's 422 message shows in the form, which stays open", (tester) async {
    final harness = await openGoals(tester, rows: []);
    harness.api.goalError = const ApiException('Choose a target date after today.', status: 422);
    await tapVisible(tester, find.byTooltip(en.goalsAdd));
    await typeInto(tester, en.goalsName, 'Bike');
    await tapVisible(tester, find.widgetWithText(ChoiceChip, en.goalsTypeVehicle));
    await typeInto(tester, en.goalsTargetAmount, '90000');
    await tapVisible(tester, find.text(en.goalsSave));

    expect(inSheet(find.text('Choose a target date after today.')), findsOneWidget);
    expect(find.text(en.goalsSavedTitle), findsNothing);
    expect(find.text(en.goalsNewTitle), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('edit sends only what changed; pause, resume, complete, and delete after confirming', (tester) async {
    final harness = await openGoals(tester);
    final emergencyId = emergencyRow()['id'];
    final carId = carRow()['id'];

    await openMenu(tester, 'Car', en.goalsEdit);
    expect(find.text(en.goalsEditTitle), findsOneWidget);
    expect(fieldText(tester, en.goalsName), 'Car');
    expect(fieldText(tester, en.goalsTargetAmount), '800000');
    expect(fieldText(tester, en.goalsCurrentSavings), '120000');
    expect(fieldText(tester, en.goalsMonthlyContribution), '15000');
    expect(chipSelected(tester, en.goalsTypeVehicle), isTrue);
    expect(chipSelected(tester, en.goalsPriorityMedium), isTrue);
    expect(inSheet(find.text('December 2028')), findsOneWidget);

    await typeInto(tester, en.goalsMonthlyContribution, '30000');
    await tapVisible(tester, find.byTooltip(en.goalsClearMonth));
    expect(inSheet(find.text(en.goalsNoTargetMonth)), findsOneWidget);
    await tapVisible(tester, find.text(en.goalsSave));
    expect(harness.api.calls['updateGoal'], {'id': carId, 'monthly_contribution': '30000', 'target_date': null});
    await tapVisible(tester, find.text(en.goalsDone));

    await openMenu(tester, 'Emergency fund', en.goalsPause);
    expect(harness.api.calls['updateGoal'], {'id': emergencyId, 'status': 'paused'});
    expect(find.text(en.goalsStatusPaused), findsWidgets);

    await openMenu(tester, 'Emergency fund', en.goalsResume);
    expect(harness.api.calls['updateGoal'], {'id': emergencyId, 'status': 'active'});

    await openMenu(tester, 'Car', en.goalsComplete);
    expect(harness.api.calls['updateGoal'], {'id': carId, 'status': 'completed'});
    expect(find.text(en.goalsCompletedSection(1)), findsOneWidget);

    await openMenu(tester, 'Emergency fund', en.goalsDelete);
    expect(find.text(en.goalsDeleteConfirm('Emergency fund')), findsOneWidget);
    await tester.tap(find.text(en.cancel));
    await tester.pumpAndSettle();
    expect(harness.api.calls.containsKey('deleteGoal'), isFalse);

    await openMenu(tester, 'Emergency fund', en.goalsDelete);
    await tester.tap(find.widgetWithText(FilledButton, en.goalsDelete));
    await tester.pumpAndSettle();
    expect(harness.api.calls['deleteGoal'], emergencyId);
    expect(find.text('Emergency fund'), findsNothing);
    expect(find.text(en.goalsAllComplete), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets("Saathi's goal draft: the card and its sources; Create this goal opens the form filled in", (
    tester,
  ) async {
    useSmallPhone(tester, textScale: 1.3);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/assistant');
    await tester.enterText(find.byType(TextField), goalAsk);
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();

    expect(find.text(en.goalsDraftTitle), findsOneWidget);
    expect(find.text('Car'), findsOneWidget);
    expect(find.text('₹10,00,000'), findsOneWidget);
    expect(find.text('December 2028'), findsOneWidget);
    expect(find.text('₹41,700'), findsOneWidget);
    expect(tester.takeException(), isNull);

    expect(find.textContaining('user_message'), findsNothing, reason: 'the sources start collapsed');
    await tapVisible(tester, find.text(en.evidenceTitle));
    expect(find.text('Amount to save'), findsOneWidget);
    expect(find.textContaining('Source: user_message · conversation_messages/'), findsWidgets);
    expect(find.text('Source: saathi_calculation · core.decision.goals:required_monthly'), findsOneWidget);

    await tapVisible(tester, find.text('Create this goal'));
    expect(find.byType(GoalsPage), findsOneWidget);
    expect(find.text(en.goalsNewTitle), findsOneWidget);
    expect(fieldText(tester, en.goalsName), 'Car');
    expect(fieldText(tester, en.goalsTargetAmount), '1000000');
    expect(fieldText(tester, en.goalsCurrentSavings), '');
    expect(chipSelected(tester, en.goalsTypeVehicle), isTrue);
    expect(inSheet(find.text('December 2028')), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.text(en.goalsSave));
    expect(harness.api.calls['createGoal'], {
      'name': 'Car',
      'type': 'vehicle',
      'target_amount': '1000000',
      'target_date': '2028-12-31',
      'priority': 'medium',
    });
    await tapVisible(tester, find.text(en.goalsDone));
    expect(location(harness), '/goals', reason: 'the draft is dropped once used');
  });

  testWidgets('Home: the top two active goals by priority, with progress and monthly need; See all opens Goals', (
    tester,
  ) async {
    useSmallPhone(tester, textScale: 1.3);
    final harness = Harness();
    harness.api.goalRows = [
      carRow(),
      {...carRow(), 'id': 'goal-bike', 'name': 'Bike', 'priority': 'low'},
      {...emergencyRow(), 'id': 'goal-paused', 'name': 'Holiday', 'status': 'paused'},
      emergencyRow(),
    ];
    await harness.pump(tester, session: signedInAs('me'));

    await scrollTo(tester, find.text(en.goalsNeededEachMonth('₹28,400')));
    expect(find.text(en.goalsHomeTitle), findsOneWidget);
    expect(find.text('Emergency fund'), findsOneWidget);
    expect(find.text('Car'), findsOneWidget);
    expect(find.text('Bike'), findsNothing, reason: 'low priority comes third');
    expect(find.text('Holiday'), findsNothing, reason: 'paused goals are not shown');
    expect(tester.getTopLeft(find.text('Emergency fund')).dy, lessThan(tester.getTopLeft(find.text('Car')).dy));
    expect(find.text(en.goalsProgress(40)), findsOneWidget);
    expect(find.text(en.goalsNeededEachMonth('₹7,500')), findsOneWidget);
    expect(find.text(en.goalsProgress(15)), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.descendant(of: find.byType(GoalsHomeCard), matching: find.text(en.seeAll)));
    expect(find.byType(GoalsPage), findsOneWidget);
    expect(location(harness), '/goals');
  });

  testWidgets('Home without active goals offers Set a goal, which opens an empty add form', (tester) async {
    useSmallPhone(tester, textScale: 1.3);
    final harness = Harness();
    harness.api.goalRows = [completedRow()];
    await harness.pump(tester, session: signedInAs('me'));

    await scrollTo(tester, find.text(en.goalsSetGoal));
    expect(find.text(en.goalsHomeEmpty), findsOneWidget);
    await tapVisible(tester, find.text(en.goalsSetGoal));
    expect(find.byType(GoalsPage), findsOneWidget);
    expect(find.text(en.goalsNewTitle), findsOneWidget);
    expect(fieldText(tester, en.goalsName), '');
    expect(tester.takeException(), isNull);

    Navigator.of(tester.element(find.byType(BottomSheet))).pop();
    await tester.pumpAndSettle();
    expect(find.byType(BottomSheet), findsNothing);
    expect(location(harness), '/goals');
  });

  testWidgets('More lists Goals', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');
    await tester.tap(find.widgetWithText(ListTile, en.goalsTitle));
    await tester.pumpAndSettle();
    expect(find.byType(GoalsPage), findsOneWidget);
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: goals, the form and the month picker fit at 1.3x', (
      tester,
    ) async {
      await openGoals(tester, locale: code);
      expect(find.text(l10n.goalsTitle), findsOneWidget);
      expect(find.text(l10n.goalsOnTrack), findsOneWidget);
      expect(find.text(l10n.goalsSavedOf('₹60,000', '₹1,50,000')), findsOneWidget);
      expect(find.text(en.goalsOnTrack), findsNothing);
      expect(tester.takeException(), isNull);

      await tapVisible(tester, find.byTooltip(l10n.goalsAdd));
      expect(find.text(l10n.goalsNewTitle), findsOneWidget);
      expect(find.widgetWithText(ChoiceChip, l10n.goalsTypeDebtRepayment), findsOneWidget);
      await tapVisible(tester, find.text(l10n.goalsNoTargetMonth));
      expect(find.text(l10n.goalsPickMonth), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }

  test('Hindi and Marathi translate every goals string', () {
    List<String> strings(AppLocalizations l10n) => [
      l10n.goalsTitle,
      l10n.goalsAdd,
      l10n.goalsEmptyTitle,
      l10n.goalsEmptyBody,
      l10n.goalsAskHint,
      l10n.goalsAskSaathi,
      l10n.goalsCompletedSection(2),
      l10n.goalsAllComplete,
      l10n.goalsStatusActive,
      l10n.goalsStatusPaused,
      l10n.goalsStatusCompleted,
      l10n.goalsSavedOf('a', 'b'),
      l10n.goalsProgress(40),
      l10n.goalsRemaining,
      l10n.goalsRequiredMonthly,
      l10n.goalsTargetMonth,
      l10n.goalsExpected,
      l10n.goalsOnTrack,
      l10n.goalsOffTrack,
      l10n.goalsOptionsFor('x'),
      l10n.goalsEdit,
      l10n.goalsPause,
      l10n.goalsResume,
      l10n.goalsComplete,
      l10n.goalsReopen,
      l10n.goalsDelete,
      l10n.goalsDeleteConfirm('x'),
      l10n.goalsNewTitle,
      l10n.goalsEditTitle,
      l10n.goalsName,
      l10n.goalsType,
      l10n.goalsTargetAmount,
      l10n.goalsCurrentSavings,
      l10n.goalsMonthlyContribution,
      l10n.goalsTargetMonthOptional,
      l10n.goalsNoTargetMonth,
      l10n.goalsClearMonth,
      l10n.goalsPickMonth,
      l10n.goalsPreviousYear,
      l10n.goalsNextYear,
      l10n.goalsPriority,
      l10n.goalsPriorityHigh,
      l10n.goalsPriorityMedium,
      l10n.goalsPriorityLow,
      for (final type in goalTypes) goalTypeLabel(l10n, type),
      l10n.goalsFieldRequired,
      l10n.goalsChooseType,
      l10n.goalsAmountFormat,
      l10n.goalsSave,
      l10n.goalsSavedTitle,
      l10n.goalsSavedBody,
      l10n.goalsDone,
      l10n.goalsDraftTitle,
      l10n.goalsTarget,
      l10n.goalsSavedSoFar,
      l10n.goalsHomeTitle,
      l10n.goalsHomeEmpty,
      l10n.goalsSetGoal,
      l10n.goalsNeededEachMonth('x'),
      l10n.goalsYes,
      l10n.goalsNo,
    ];
    final english = strings(en);
    for (final (code, other) in [('hi', strings(hi)), ('mr', strings(mr))]) {
      for (var i = 0; i < english.length; i++) {
        expect(other[i], isNot(english[i]), reason: '$code: "${english[i]}"');
        expect(other[i], isNotEmpty);
      }
    }
  });

  test('Home takes active goals only, high priority first, keeping the server order within a priority', () {
    Goal goal(String id, String priority, [String status = 'active']) =>
        Goal.fromJson({...emergencyRow(), 'id': id, 'priority': priority, 'status': status});
    final goals = [
      goal('a', 'medium'),
      goal('b', 'low'),
      goal('c', 'high', 'paused'),
      goal('d', 'medium'),
      goal('e', 'high'),
    ];
    expect(topActiveGoals(goals, 2).map((goal) => goal.id), ['e', 'a']);
    expect(topActiveGoals(goals, 5).map((goal) => goal.id), ['e', 'a', 'd', 'b']);
  });
}
