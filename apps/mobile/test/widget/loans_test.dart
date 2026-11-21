import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/features/consents/consents_page.dart';
import 'package:saathi/features/loans/afford_page.dart';
import 'package:saathi/features/loans/loan_widgets.dart';
import 'package:saathi/features/loans/loans_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

final sbiUrl = fixtureMap('loans_compare_car')['quotes'][0]['url'] as String;
final disclaimer = fixtureMap('loans_compare_car')['disclaimer'] as String;
final checked = en.loansChecked(formatDay('2026-11-15', 'en'));

/// Signs Rahul in and opens [location] on a 360dp phone at 1.3x text, the hardest common case.
Future<Harness> open(WidgetTester tester, String location, {String locale = 'en', Harness? harness}) async {
  useSmallPhone(tester, textScale: 1.3);
  final h = harness ?? Harness();
  await h.pump(tester, session: signedInAs('me'), locale: locale);
  await h.go(tester, location);
  return h;
}

/// A 360dp-wide phone tall enough that the whole comparison is built, to check its order on screen.
void useTallPhone(WidgetTester tester) {
  useSmallPhone(tester, textScale: 1.3);
  tester.view.physicalSize = const Size(1080, 36000);
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Future<void> toTop(WidgetTester tester) async {
  tester.state<ScrollableState>(find.byType(Scrollable).first).position.jumpTo(0);
  await tester.pumpAndSettle();
}

/// Scrolls the page's list down until something [finder] matches is on screen (finders skip list items off screen),
/// then brings the first match fully into view.
Future<void> reveal(WidgetTester tester, Finder finder, {bool fromTop = false}) async {
  final list = find.byType(Scrollable).first;
  if (fromTop) await toTop(tester);
  for (var i = 0; i < 80 && finder.evaluate().isEmpty; i++) {
    await tester.drag(list, const Offset(0, -200));
    await tester.pump();
  }
  await tester.ensureVisible(finder.first);
  await tester.pumpAndSettle();
}

/// Scrolls the page's list from the top until [finder] is on screen, then taps it.
Future<void> tapInList(WidgetTester tester, Finder finder) async {
  await reveal(tester, finder, fromTop: true);
  await tester.tap(finder.first);
  await tester.pumpAndSettle();
}

Future<void> typeInto(WidgetTester tester, String label, String text) async {
  final field = find.widgetWithText(TextFormField, label);
  await tester.ensureVisible(field);
  await tester.pumpAndSettle();
  await tester.enterText(field, text);
  await tester.pump();
}

String fieldText(WidgetTester tester, String label) =>
    tester.widget<TextFormField>(find.widgetWithText(TextFormField, label)).controller!.text;

bool chipSelected(WidgetTester tester, String label) =>
    tester.widget<ChoiceChip>(find.widgetWithText(ChoiceChip, label)).selected;

String location(Harness harness) => harness.router.routerDelegate.currentConfiguration.uri.toString();

double top(WidgetTester tester, Finder finder) => tester.getTopLeft(finder).dy;

/// The afford fixture with a recommended loan and a goal it delays, as the server would send them.
Json affordWithPlan({required bool delayed}) {
  final json = fixtureMap('afford_car');
  json['verdict'] = 'yes_with_plan';
  json['recommended'] = 'loan_0_down';
  json['scenarios'] = [
    for (final scenario in json['scenarios'] as List)
      (scenario as Map)['id'] == 'loan_0_down' ? {...scenario, 'status': 'manageable', 'reason': null} : scenario,
  ];
  json['goal_impact'] = {
    'goal_id': 'goal-car',
    'goal_name': 'Car',
    'contribution': '15000.00',
    'monthly_room': '9000.00',
    'reduced_contribution': '9000.00',
    'affected': delayed,
    'commitment_months': 60,
    'months_before': 46,
    'months_after': delayed ? 53 : 46,
    'delay_months': delayed ? 7 : 0,
    'finish_before': '2030-10-02',
    'finish_after': delayed ? '2031-05-02' : '2030-10-02',
  };
  return json;
}

void main() {
  group('Compare loans', () {
    testWidgets("filled in from the address it compares at once and keeps the server's order", (tester) async {
      useTallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/loans?category=car&amount=640000&tenure_months=60');

      expect(harness.api.compareRequests, [('car', '640000', 60)]);
      expect(chipSelected(tester, en.loansCategoryCar), isTrue);
      expect(fieldText(tester, en.loansAmount), '640000');
      expect(fieldText(tester, en.loansYears), '5', reason: '60 months reads as 5 years');

      expect(find.text(en.loansResultsFor('₹6,40,000', 60)), findsOneWidget);
      expect(find.text(en.loansRankingNote), findsOneWidget);
      expect(find.text(disclaimer), findsOneWidget);
      expect(find.textContaining('You cannot know where in an advertised range'), findsNothing);
      await tapVisible(tester, find.text(en.loansWhyOrder));
      expect(find.textContaining('You cannot know where in an advertised range'), findsOneWidget);

      final ranks = tester.widgetList<QuoteCard>(find.byType(QuoteCard)).map((card) => card.quote.rank).toList();
      expect(ranks, [1, 2, 3, 4, 5, 6, 7], reason: 'eligible quotes in the order the server sent');
      final names = [
        'State Bank of India',
        'Punjab National Bank',
        'Bank of Baroda',
        'Axis Bank',
        'HDFC Bank',
        'ICICI Bank',
        'Tata Capital',
      ];
      for (var i = 1; i < names.length; i++) {
        expect(top(tester, find.text(names[i])), greaterThan(top(tester, find.text(names[i - 1]))), reason: names[i]);
      }

      final sbi = find.ancestor(of: find.text('State Bank of India'), matching: find.byType(QuoteCard));
      Finder inSbi(String text) => find.descendant(of: sbi, matching: find.text(text));
      expect(inSbi('SBI Car Loan (new car)'), findsOneWidget);
      expect(inSbi(en.loansRateRange('8.55', '9.50')), findsWidgets);
      expect(inSbi(en.loansMoneyRange('₹13,146', '₹13,441')), findsWidgets);
      expect(inSbi(en.loansMoneyRange('₹1,49,940', '₹1,67,935')), findsWidgets);
      expect(inSbi(en.loansFeeWithGst(en.loansMoneyRange('₹1,180', '₹1,475'))), findsWidgets);
      expect(inSbi('9.60%'), findsWidgets);
      expect(inSbi(checked), findsOneWidget);
      expect(find.text(en.loansFeeWithGst('₹1,770')), findsNWidgets(2), reason: 'PNB and Baroda charge one fee');

      final tata = find.ancestor(of: find.text('Tata Capital'), matching: find.byType(QuoteCard));
      Finder inTata(String text) => find.descendant(of: tata, matching: find.text(text));
      expect(inTata(en.loansRateFrom('9.49')), findsWidgets);
      expect(inTata(en.loansMoneyFrom('₹13,438')), findsWidgets);
      expect(inTata(en.loansNotPublished), findsWidgets);
      expect(tester.takeException(), isNull);
    });

    testWidgets('products that cannot lend this amount or length start collapsed at the bottom, with the reason', (
      tester,
    ) async {
      useTallPhone(tester);
      final harness = Harness();
      await harness.pump(tester, session: signedInAs('me'));
      await harness.go(tester, '/loans?category=car&amount=640000&tenure_months=60');

      expect(find.text('New Car Loan (36 months or less)'), findsNothing);
      final section = find.text(en.loansIneligibleSection(1));
      expect(top(tester, section), greaterThan(top(tester, find.text('Tata Capital'))));
      await tapVisible(tester, section);
      expect(find.text('New Car Loan (36 months or less)'), findsOneWidget);
      expect(find.text('This loan runs for 12 to 36 months.'), findsOneWidget);
      final ranks = tester.widgetList<QuoteCard>(find.byType(QuoteCard)).map((card) => card.quote.rank).toList();
      expect(ranks, [1, 2, 3, 4, 5, 6, 7, 8]);
      expect(tester.takeException(), isNull);
    });

    testWidgets("Visit lender opens the lender's own page outside the app; a failure says so", (tester) async {
      final harness = await open(tester, '/loans?category=car&amount=640000');
      expect(harness.api.compareRequests, [('car', '640000', null)]);
      await tapInList(tester, find.text(en.loansVisitLender));
      expect(harness.opened, [Uri.parse(sbiUrl)]);

      harness.linksOpen = false;
      await tapInList(tester, find.text(en.loansVisitLender));
      expect(find.text(en.loansOpenFailed), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets("each quote's figures have sources: the lender's page and Saathi's calculation", (tester) async {
      await open(tester, '/loans?category=car&amount=640000&tenure_months=60');
      expect(find.textContaining('Source: saathi_calculation'), findsNothing, reason: 'the sources start collapsed');
      await tapInList(tester, find.text(en.evidenceTitle));
      expect(find.text('Source: $sbiUrl · config/rules/lenders.yaml#sbi/car/SBI Car Loan (new car)'), findsNWidgets(2));
      expect(find.text('Source: saathi_calculation · core.decision.loans:emi'), findsOneWidget);
      expect(find.text('Source: saathi_calculation · core.decision.loans:total_cost'), findsOneWidget);
      expect(find.text('Source: saathi_calculation · core.decision.loans:apr'), findsOneWidget);
      expect(find.textContaining(en.loansAlsoFrom('https://sbi.bank.in/web/interest-rates')), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('empty: nothing is compared until the form is filled in; the loan length can be given in years', (
      tester,
    ) async {
      final harness = await open(tester, '/loans');
      expect(harness.api.compareRequests, isEmpty);
      expect(chipSelected(tester, en.loansCategoryPersonal), isTrue);
      expect(find.text(en.loansTenureUsual(24)), findsOneWidget, reason: "the catalogue's usual length");

      await tapInList(tester, find.text(en.loansCompare));
      await toTop(tester);
      expect(find.text(en.loansFieldRequired), findsOneWidget);
      expect(harness.api.compareRequests, isEmpty);

      await tapVisible(tester, find.widgetWithText(ChoiceChip, en.loansCategoryHome));
      expect(find.text(en.loansTenureUsual(240)), findsOneWidget);
      await typeInto(tester, en.loansAmount, '5,00,000');
      await typeInto(tester, en.loansMonths, '400');
      await tapInList(tester, find.text(en.loansCompare));
      await reveal(tester, find.text(en.loansTenureRange(3, 360)));
      expect(harness.api.compareRequests, isEmpty);

      await tapInList(tester, find.text(en.loansYears));
      await typeInto(tester, en.loansYears, '20');
      await tapInList(tester, find.text(en.loansCompare));
      expect(harness.api.compareRequests, [('home', '500000', 240)]);
      await reveal(tester, find.byType(QuoteCard));
      expect(tester.takeException(), isNull);
    });
  });

  group('Can I afford it?', () {
    testWidgets('with linked accounts: no money fields; the verdict, every option, the lenders and the sources', (
      tester,
    ) async {
      final harness = await open(tester, '/afford');
      expect(find.text(en.affordIncome), findsNothing, reason: 'the affordability consent covers it');
      expect(find.text(en.affordUseBankTitle), findsNothing);

      await typeInto(tester, en.affordItem, 'car');
      await typeInto(tester, en.affordPrice, '8,00,000');
      await tapVisible(tester, find.text(en.affordCheck));
      expect(harness.api.affordRequests, [
        {'item': 'car', 'price': '800000'},
      ]);

      expect(find.text(en.affordVerdictNotNow), findsOneWidget);
      expect(find.text(en.affordWhyNotNow), findsOneWidget);
      expect(find.text(en.affordSourceAccounts), findsOneWidget);
      expect(find.text(en.affordRecommended), findsNothing, reason: 'nothing is recommended');

      await reveal(tester, find.text(en.affordScenarioCash));
      expect(find.text(en.affordReasonShortOfSavings), findsOneWidget);
      expect(find.text('-₹7,29,000'), findsOneWidget);
      await reveal(tester, find.text(en.affordScenarioLoanDown('20')));
      expect(find.text('30%'), findsOneWidget, reason: '"0.300" from the server');
      await reveal(tester, find.text(en.affordScenarioLoanDown('10')));
      await reveal(tester, find.text(en.affordScenarioLoanNoDown));
      expect(find.text('33.7%'), findsOneWidget);
      expect(find.text(en.affordReasonFailsEmiCheck), findsOneWidget);
      await reveal(tester, find.text(en.affordScenarioWait));
      expect(
        find.text('Saving up would take more than 3 years at your current free cash.'),
        findsOneWidget,
        reason: 'the 36-month limit from the wait_long_months fact, not the months it would take',
      );
      expect(find.text(en.affordWaitMonths), findsNothing);
      expect(find.text(en.affordMonthlySaving), findsOneWidget);
      expect(find.text(en.affordStatusNotPossible), findsNWidgets(4));
      expect(find.text(en.affordStatusHighStress), findsOneWidget);

      await reveal(tester, find.text(en.loansTopLenders));
      expect(find.byType(QuoteCard), findsWidgets);
      expect(tester.takeException(), isNull);
      await reveal(tester, find.text(disclaimer));
      await tapVisible(tester, find.text(en.evidenceTitle).last);
      expect(find.textContaining('Source: aa:mock · core.decision.afford:monthly_income'), findsOneWidget);
      await tapVisible(tester, find.text(en.loansCompareAll));
      expect(find.byType(LoansPage), findsOneWidget);
      expect(harness.api.compareRequests.last, ('car', '640000', 60), reason: 'the loan shown, as the server sent it');
    });

    testWidgets('when the server needs income and spending, the fields appear and what is typed is sent', (
      tester,
    ) async {
      final harness = Harness()..api.affordFixture = 'afford_needs_input';
      await open(tester, '/afford?item=car&price=800000.00&category=car', harness: harness);

      expect(harness.api.affordRequests, [
        {'item': 'car', 'price': '800000', 'category': 'car'},
      ], reason: 'filled in from chat, it checks at once');
      expect(find.text(en.affordMoneyTitle), findsOneWidget);
      await reveal(tester, find.text(en.affordNeedsTitle));
      expect(find.text(en.affordNeedsBody), findsOneWidget);
      expect(find.text(en.affordVerdictNotNow, skipOffstage: false), findsNothing);

      await tapInList(tester, find.text(en.affordCheck));
      expect(find.text(en.loansFieldRequired, skipOffstage: false), findsNWidgets(2), reason: 'income and spending');
      expect(harness.api.affordRequests, hasLength(1));

      harness.api.affordFixture = null;
      await typeInto(tester, en.affordIncome, '92000');
      await typeInto(tester, en.affordExpenses, '40,000');
      await typeInto(tester, en.affordSavings, '3,00,000');
      await tapInList(tester, find.text(en.affordCheck));
      expect(harness.api.affordRequests.last, {
        'item': 'car',
        'price': '800000',
        'category': 'car',
        'monthly_income': '92000',
        'monthly_expenses': '40000',
        'savings': '300000',
      });
      expect(find.text(en.affordNeedsTitle, skipOffstage: false), findsNothing);
      await reveal(tester, find.text(en.affordVerdictNotNow));
      expect(find.text(en.affordSourceEntered), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a plan: the recommended option and the goal it delays; or the goal staying on track', (tester) async {
      final harness = Harness()..api.affordJson = affordWithPlan(delayed: true);
      await open(tester, '/afford?item=car&price=800000', harness: harness);

      expect(find.text(en.affordVerdictPlan), findsOneWidget);
      expect(find.text(en.affordWhyLoan), findsOneWidget);
      expect(find.text(en.affordGoalDelayedUntil('Car', 7, formatDay('2031-05-02', 'en'))), findsOneWidget);
      await reveal(tester, find.text(en.affordRecommended));
      final recommended = find.byWidgetPredicate((widget) => widget is ScenarioCard && widget.highlighted);
      expect(recommended, findsOneWidget);
      expect(tester.widget<ScenarioCard>(recommended).scenario.id, 'loan_0_down');
      expect(find.text(en.affordStatusManageable), findsWidgets);
      expect(tester.takeException(), isNull);

      harness.api.affordJson = affordWithPlan(delayed: false);
      await tapInList(tester, find.text(en.affordCheck));
      await reveal(tester, find.text(en.affordGoalOk('Car')));
    });

    testWidgets('without the affordability consent: money fields up front and a way to use bank data instead', (
      tester,
    ) async {
      final harness = Harness();
      harness.api.consentRows = [
        for (final row in fixtureList('consents'))
          if (row['template'] != 'affordability') row,
      ];
      await open(tester, '/afford', harness: harness);

      expect(find.text(en.affordIncome), findsOneWidget);
      expect(find.text(en.affordExpenses), findsOneWidget);
      await reveal(tester, find.text(en.affordUseBankTitle));
      expect(find.text(en.affordUseBankBody), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tapVisible(tester, find.text(en.affordUseBankTitle));
      expect(find.byType(ConsentsPage), findsOneWidget);
      expect(location(harness), '/more/consents?template=affordability');
      expect(tester.widget<ConsentsPage>(find.byType(ConsentsPage)).highlight, 'affordability');
    });
  });

  group('in chat', () {
    Future<Harness> chat(WidgetTester tester, String text) async {
      final harness = await open(tester, '/assistant');
      await tester.enterText(find.byType(TextField), text);
      await tester.tap(find.byTooltip(en.chatSend));
      await tester.pumpAndSettle();
      return harness;
    }

    testWidgets('afford: the verdict card with the top lenders; its actions open the pages filled in', (tester) async {
      final harness = await chat(tester, 'Can I afford a car for 8 lakh?');
      expect(find.text(en.affordTitle), findsOneWidget);
      expect(find.text(en.affordVerdictNotNow), findsOneWidget);
      expect(find.text(en.affordSourceAccounts), findsOneWidget);
      expect(find.text(en.loansTopLenders), findsOneWidget);
      final first = find.text('#1 State Bank of India');
      final second = find.text('#2 Punjab National Bank');
      final third = find.text('#3 Bank of Baroda');
      expect(top(tester, second), greaterThan(top(tester, first)));
      expect(top(tester, third), greaterThan(top(tester, second)));
      expect(find.text(en.loansRateRange('8.55', '9.50')), findsOneWidget);
      expect(find.text(en.loansMoneyRange('₹13,146', '₹13,441')), findsOneWidget);
      expect(find.text(disclaimer), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tapVisible(tester, find.text('See all options'));
      expect(find.byType(AffordPage), findsOneWidget);
      expect(harness.api.affordRequests.single, {'item': 'car', 'price': '800000', 'category': 'car'});
      expect(find.text(en.affordVerdictNotNow), findsOneWidget);

      harness.router.pop();
      await tester.pumpAndSettle();
      await tapVisible(tester, find.text('Compare loans'));
      expect(find.byType(LoansPage), findsOneWidget);
      expect(harness.api.compareRequests.single, ('car', '800000', null));
    });

    testWidgets('a loan: the top three lenders in order with the disclaimer; Compare loans opens the comparison', (
      tester,
    ) async {
      final harness = await chat(tester, 'I need a car loan of 6.4 lakh');
      expect(find.text(en.loansTitle), findsNWidgets(2), reason: "the card's title and the server's action");
      expect(find.text('${en.loansCategoryCar} · ${en.loansResultsFor('₹6,40,000', 60)}'), findsOneWidget);
      final first = find.text('#1 State Bank of India');
      final third = find.text('#3 Bank of Baroda');
      expect(top(tester, third), greaterThan(top(tester, first)));
      expect(find.byType(CompactQuote), findsNWidgets(3));
      expect(find.text(disclaimer), findsOneWidget);
      expect(tester.takeException(), isNull);

      await tapVisible(tester, find.widgetWithText(OutlinedButton, 'Compare loans'));
      expect(find.byType(LoansPage), findsOneWidget);
      expect(harness.api.compareRequests.single, ('car', '640000', 60));
      final page = tester.widget<LoansPage>(find.byType(LoansPage));
      expect((page.category, page.amount, page.tenureMonths), ('car', '640000.00', 60));
    });
  });

  testWidgets('Home has the two tools; More lists them', (tester) async {
    final harness = await open(tester, '/home');
    await reveal(tester, find.text(en.affordTitle));
    expect(find.text(en.loansTitle), findsOneWidget);
    expect(tester.takeException(), isNull);
    await tapVisible(tester, find.text(en.affordTitle));
    expect(find.byType(AffordPage), findsOneWidget);
    harness.router.pop();
    await tester.pumpAndSettle();
    await tapVisible(tester, find.text(en.loansTitle));
    expect(find.byType(LoansPage), findsOneWidget);

    await harness.go(tester, '/more');
    await tapVisible(tester, find.widgetWithText(ListTile, en.affordTitle));
    expect(find.byType(AffordPage), findsOneWidget);
    harness.router.pop();
    await tester.pumpAndSettle();
    await tapVisible(tester, find.widgetWithText(ListTile, en.loansTitle));
    expect(find.byType(LoansPage), findsOneWidget);
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: the comparison and the verdict fit at 1.3x', (tester) async {
      final harness = await open(tester, '/loans?category=car&amount=640000&tenure_months=60', locale: code);
      expect(find.text(l10n.loansTitle), findsOneWidget);
      await reveal(tester, find.text(l10n.loansRankingNote));
      expect(find.text(en.loansRankingNote, skipOffstage: false), findsNothing);
      await reveal(tester, find.text(l10n.loansRateRange('8.55', '9.50')));
      await reveal(tester, find.text(l10n.loansVisitLender));
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/afford?item=car&price=800000');
      expect(find.text(l10n.affordTitle), findsOneWidget);
      await reveal(tester, find.text(l10n.affordVerdictNotNow));
      expect(find.text(l10n.affordSourceAccounts), findsOneWidget);
      await reveal(tester, find.text(l10n.affordScenarioLoanDown('20')));
      expect(find.text(l10n.affordReasonDownPaymentAboveSpare), findsWidgets);
      await reveal(tester, find.text(l10n.affordReasonWaitTooLongYears(3)));
      await reveal(tester, find.text(l10n.loansTopLenders));
      expect(tester.takeException(), isNull);
    });
  }

  test('Hindi and Marathi translate every loans and afford string', () {
    List<String> strings(AppLocalizations l10n) => [
      l10n.loansTitle,
      l10n.loansMoreSubtitle,
      l10n.loansIntro,
      l10n.loansCategory,
      for (final category in loanCategories) loanCategoryLabel(l10n, category),
      l10n.loansAmount,
      l10n.loansTenure,
      l10n.loansTenureUsual(60),
      l10n.loansTenureDefault,
      l10n.loansMonths,
      l10n.loansYears,
      l10n.loansTenureRange(3, 360),
      l10n.loansWholeNumber,
      l10n.loansFieldRequired,
      l10n.loansAmountFormat,
      l10n.loansCompare,
      l10n.loansResultsFor('x', 60),
      l10n.loansRankingNote,
      l10n.loansWhyOrder,
      l10n.loansRate,
      l10n.loansRateRange('1', '2'),
      l10n.loansRateFrom('1'),
      l10n.loansEmi,
      l10n.loansTotalCost,
      l10n.loansFees,
      l10n.loansFeeWithGst('x'),
      l10n.loansAprMax,
      l10n.loansNotPublished,
      l10n.loansMoneyRange('a', 'b'),
      l10n.loansMoneyFrom('a'),
      l10n.loansChecked('x'),
      l10n.loansVisitLender,
      l10n.loansOpenFailed,
      l10n.loansIneligibleSection(1),
      l10n.loansNoQuotes,
      l10n.loansAlsoFrom('x'),
      l10n.loansCompareAll,
      l10n.loansTopLenders,
      l10n.affordTitle,
      l10n.affordMoreSubtitle,
      l10n.affordIntro,
      l10n.affordItem,
      l10n.affordItemHint,
      l10n.affordPrice,
      l10n.affordDownPayment,
      l10n.affordMoneyTitle,
      l10n.affordMoneyBody,
      l10n.affordIncome,
      l10n.affordExpenses,
      l10n.affordEmis,
      l10n.affordSavings,
      l10n.affordCheck,
      l10n.affordNeedsTitle,
      l10n.affordNeedsBody,
      for (final verdict in ['yes', 'yes_with_plan', 'not_now']) verdictTitle(l10n, verdict),
      l10n.affordWhyYes,
      l10n.affordWhyWait(3),
      l10n.affordWhyLoan,
      l10n.affordWhyNotNow,
      l10n.affordRecommended,
      l10n.affordScenarios,
      for (final id in [
        'cash',
        'wait',
        'loan_20_down',
        'loan_0_down',
        'loan_your_down_payment',
        'loan_min_down_payment',
      ])
        scenarioTitle(l10n, AffordScenario(id: id, kind: id.startsWith('loan') ? 'loan' : id, status: 'comfortable')),
      scenarioTitle(l10n, const AffordScenario(id: 'loan', kind: 'loan', status: 'comfortable')),
      l10n.affordStatusComfortable,
      l10n.affordStatusManageable,
      l10n.affordStatusHighStress,
      l10n.affordStatusNotPossible,
      l10n.affordPaidFromSavings,
      l10n.affordSavingsAfter,
      l10n.affordDownPaymentLine,
      l10n.affordLoanAmount,
      l10n.affordEmiToIncome,
      l10n.affordWaitMonths,
      l10n.affordMonthlySaving,
      l10n.affordLender,
      for (final reason in [
        'needs_buffer',
        'short_of_savings',
        'down_payment_above_spare',
        'fails_emi_check',
        'no_lender',
        'no_free_cash',
        'long_wait',
        'wait_too_long',
      ])
        scenarioReason(l10n, reason)!,
      scenarioReason(l10n, 'wait_too_long', waitLimitMonths: 36)!,
      scenarioReason(l10n, 'wait_too_long', waitLimitMonths: 30)!,
      l10n.affordGoalDelayed('x', 2),
      l10n.affordGoalDelayedUntil('x', 2, 'y'),
      l10n.affordGoalOk('x'),
      for (final source in ['accounts', 'you_entered', 'mixed']) dataSourceLabel(l10n, source)!,
      l10n.affordUseBankTitle,
      l10n.affordUseBankBody,
    ];
    final english = strings(en);
    for (final (code, other) in [('hi', strings(hi)), ('mr', strings(mr))]) {
      for (var i = 0; i < english.length; i++) {
        expect(other[i], isNot(english[i]), reason: '$code: "${english[i]}"');
        expect(other[i], isNotEmpty);
      }
    }
  });

  test('amounts typed in the forms are sent as typed, without commas, spaces or ₹', () {
    expect(cleanAmount(' ₹8,00,000 '), '800000');
    expect(amountForInput('800000.00'), '800000');
    expect(amountForInput('800000.50'), '800000.50');
    expect(isAmount('500000'), isTrue);
    expect(isAmount('500000.5'), isTrue);
    expect(isAmount('0'), isFalse);
    expect(isAmount('5 lakh'), isFalse);
  });
}
