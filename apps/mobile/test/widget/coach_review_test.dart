import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/coach/coach_widgets.dart';
import 'package:saathi/features/coach/plan_page.dart';
import 'package:saathi/features/coach/review_page.dart';
import 'package:saathi/features/home/home_page.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/widgets/voice.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const goaGoal = '92c53ac8-0ef3-44bf-94d1-7865f3eff2b0';
const driftId = '031f57cb-3b9f-44d7-94af-4b2285dea515';
const reviewAlertId = 'b0bb6507-d6d0-459a-b48b-561c50d38aa3';
const slipId = 'goal-slip-1';
const investmentQuestion = 'Which mutual fund should I buy?';

final review = fixtureMap('review_month');
final investment = fixtureMap('assistant_investment_disclosure');

/// The shopping nudge as a goal_slip (same shape: the overspend of several categories pushes a goal back).
Json goalSlip() {
  final drift = fixtureList('alerts_coach').first;
  return {
    ...drift,
    'id': slipId,
    'type': 'goal_slip',
    'title': 'Your Goa trip goal slips 1 month',
    'data': {...drift['data'] as Json, 'kind': 'goal_slip', 'text': <String, dynamic>{}},
  };
}

/// Rahul's alerts plus the coach nudge, the goal slip and "Your November 2026 review is ready".
Harness coachHarness() =>
    Harness()..api.alertRows = [...fixtureList('alerts'), ...fixtureList('alerts_coach'), goalSlip()];

Future<Harness> open(WidgetTester tester, String location, {String locale = 'en', Harness? harness}) async {
  useSmallPhone(tester, textScale: 1.3);
  final h = harness ?? coachHarness();
  await h.pump(tester, session: signedInAs('me'), locale: locale);
  await h.go(tester, location);
  return h;
}

/// Scrolls the page's list until [finder] is built: down from where it is, else down from the top.
Future<void> reveal(WidgetTester tester, Finder finder) async {
  final list = find.byType(Scrollable).first;
  try {
    await tester.scrollUntilVisible(finder, 200, scrollable: list, maxScrolls: 60);
  } on StateError {
    tester.state<ScrollableState>(list).position.jumpTo(0);
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(finder, 200, scrollable: list, maxScrolls: 100);
  }
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  if (finder.evaluate().isEmpty) await reveal(tester, finder);
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

String text(Json json, String code) => (json[code] ?? json['en']) as String;

void main() {
  group('models', () {
    test('coach alerts carry their open route and the reviewed month', () {
      final alerts = fixtureList('alerts_coach').map(SaathiAlert.fromJson).toList();
      final drift = alerts.first;
      expect(drift.type, 'budget_drift');
      expect(drift.suggestions.single.route, 'plan');
      expect(drift.suggestions.single.params['allocate_to'], goaGoal);
      expect(drift.titleIn('hi'), 'खरीदारी का ख़र्च अपनी रफ़्तार के 140% पर है');
      expect(alerts.last.readyReviewMonth, '2026-11');
      final dismissed = SaathiAlert.fromJson({...fixtureList('alerts_coach').last, 'status': 'dismissed'});
      expect(dismissed.readyReviewMonth, isNull);
    });

    test('the review keeps every figure as sent, with its facts', () {
      final parsed = MonthlyReview.fromJson(review);
      expect(parsed.income, '110000.00');
      expect(parsed.categories.first.nameIn('mr'), 'भाडे');
      expect(parsed.changes.first.delta, '-1550.00');
      expect(parsed.subscriptionsChanged.single.priceChange?.to, '139.00');
      expect(parsed.goals.first.progressPct, 35);
      expect(parsed.emergencyFund?.months, '1.61');
      expect(parsed.health?.score, 74);
      expect(parsed.scenario?.nameIn('hi'), 'खरीदारी −20%');
      expect(parsed.narration.textIn('mr'), startsWith('नोव्हेंबर 2026 मध्ये'));
      expect(parsed.disclosure['en'], contains('Not investment advice'));
      expect(parsed.factsFor(prefixes: const ['health_']).map((fact) => fact.key), [
        'health_max',
        'health_score',
        'health_previous',
        'health_change',
      ]);
    });

    test('a reply carries the disclosure', () {
      final reply = ChatMessage.fromJson(Map<String, dynamic>.from(investment['reply'] as Map));
      expect(reply.disclosure['hi'], contains('निवेश सलाह नहीं'));
    });

    test('chat "reviews" actions open the month', () {
      expect(
        targetFor(const ChatAction(kind: 'open', label: 'x', route: 'reviews', params: {'month': '2026-11'}))?.location,
        '/reviews/2026-11',
      );
      expect(targetFor(const ChatAction(kind: 'open', label: 'x', route: 'reviews'))?.location, '/reviews');
    });
  });

  testWidgets('alerts: the shopping nudge opens What if with the overspend and its cut filled in and modelled', (
    tester,
  ) async {
    final harness = await open(tester, '/alerts');
    final drift = fixtureList('alerts_coach').first;
    expect(find.text(drift['title'] as String), findsOneWidget);
    expect(find.text(fixtureList('alerts_coach').last['title'] as String), findsOneWidget);

    await tapVisible(tester, find.text(drift['title'] as String));
    expect(find.text(drift['body'] as String), findsOneWidget);
    await reveal(tester, find.text('Off plan from this share of the pace (%)'));
    expect(find.text('120'), findsOneWidget, reason: 'a percentage, not rupees');
    await tapVisible(tester, find.text('Shopping −20%'));

    expect(find.byType(PlanPage), findsOneWidget);
    final (scenarios, allocateTo) = harness.api.simulateRequests.last;
    expect(scenarios.map((s) => s['type']), ['one_off', 'category_change']);
    expect((scenarios.first['amount'], scenarios.first['month']), ('2001', '2026-12'));
    expect((scenarios.last['category'], scenarios.last['pct']), ('shopping', '-20'));
    expect(allocateTo, goaGoal);
  });

  testWidgets('alerts: a goal slip opens What if too', (tester) async {
    final harness = await open(tester, '/alerts/$slipId');
    expect(find.text('Your Goa trip goal slips 1 month'), findsOneWidget);
    await tapVisible(tester, find.text('Shopping −20%'));
    expect(find.byType(PlanPage), findsOneWidget);
    expect(harness.api.simulateRequests.last.$2, goaGoal);
  });

  testWidgets('alerts: "review is ready" opens the review', (tester) async {
    final harness = await open(tester, '/alerts/$reviewAlertId');
    expect(find.text('Your November 2026 review is ready'), findsOneWidget);
    await tapVisible(tester, find.text(en.coachReviewOpen));
    expect(find.byType(ReviewPage), findsOneWidget);
    expect(harness.api.reviewRequests.last, ('2026-11', 'en'));
  });

  testWidgets('Home shows the review card only while the alert is open', (tester) async {
    useSmallPhone(tester, textScale: 1.3);
    final plain = Harness();
    await plain.pump(tester, session: signedInAs('me'));
    expect(find.byType(ReviewReadyCard), findsNothing);

    final harness = coachHarness();
    await harness.pump(tester, session: signedInAs('me'));
    expect(find.text(en.coachReviewReady('November 2026')), findsOneWidget);
    await tester.tap(find.text(en.coachReviewReady('November 2026')));
    await tester.pumpAndSettle();
    expect(find.byType(ReviewPage), findsOneWidget);

    final dismissed = Harness()
      ..api.alertRows = [
        for (final row in fixtureList('alerts_coach')) {...row, 'status': 'dismissed'},
      ];
    await dismissed.pump(tester, session: signedInAs('me'));
    expect(find.byType(ReviewReadyCard), findsNothing);
  });

  testWidgets('More -> Monthly review lists the months, newest first, and opens one', (tester) async {
    final harness = await open(tester, '/more');
    await tapVisible(tester, find.text(en.coachReviewTitle));
    expect(find.byType(ReviewsPage), findsOneWidget);
    expect(find.text('November 2026'), findsOneWidget);
    expect(find.text('October 2026'), findsOneWidget);
    await tapVisible(tester, find.text('November 2026'));
    expect(find.byType(ReviewPage), findsOneWidget);
    expect(harness.api.reviewRequests.last, ('2026-11', 'en'));
  });

  testWidgets('the review: every section with its sources, Listen, the scenario and the disclosure', (tester) async {
    final harness = await open(tester, '/reviews/2026-11');
    final narration = text(review['narration']['texts'] as Json, 'en');
    expect(find.text('November 2026'), findsOneWidget);
    expect(find.text(narration), findsOneWidget);
    expect(find.text(en.coachReviewMoneyIn), findsOneWidget);
    expect(find.text('₹1,10,000'), findsOneWidget);

    await tapVisible(tester, find.byType(ListenButton));
    expect(harness.api.spoken.single.$1, narration);
    expect(harness.api.spoken.single.$2, 'en');
    harness.playback.finish();
    await tester.pumpAndSettle();

    for (final title in [
      en.coachReviewPlanTitle,
      en.coachReviewChangesTitle,
      en.coachSubsTitle,
      en.coachPlanGoalsTitle,
      en.coachProfileEmergency,
      en.coachReviewHealthTitle,
      en.coachReviewWinsTitle,
      en.coachReviewScenarioTitle,
    ]) {
      await reveal(tester, find.text(title));
    }
    await reveal(tester, find.text('₹6,532'));
    await reveal(tester, find.text(en.coachReviewPlanAmount('₹70,434')));
    await reveal(tester, find.text(en.coachSubsPriceChange('₹119', '₹139')));
    await reveal(tester, find.text(en.coachReviewGoalSaved(35)));
    await reveal(tester, find.text(en.coachProfileEmergencyCover('1.61', '6')));
    await reveal(tester, find.text('74/100'));
    await reveal(tester, find.text(en.coachReviewHealthSame));
    await reveal(tester, find.text(en.coachReviewWinLine('₹1,550')));
    await reveal(tester, find.text(en.coachReviewScenarioSaving('₹1,000')));

    // Each section has its own sources; the health score's show where it came from.
    tester.state<ScrollableState>(find.byType(Scrollable).first).position.jumpTo(0);
    await tester.pumpAndSettle();
    await reveal(tester, find.text('74/100'));
    final healthSources = find.descendant(
      of: find.ancestor(of: find.text('74/100'), matching: find.byType(Card)),
      matching: find.byType(CoachSources),
    );
    expect(healthSources, findsOneWidget);
    await tapVisible(tester, find.descendant(of: healthSources, matching: find.text(en.evidenceTitle)));
    expect(
      find.text(en.evidenceSource('saathi_calculation · core.review.monthly:core.signals.health')),
      findsNWidgets(2),
    );

    await reveal(tester, find.text(text(review['disclosure'] as Json, 'en')));
    await reveal(tester, find.text(en.coachRules('config/coach/review.yaml', formatDay('2026-11-21', 'en'))));

    await tapVisible(tester, find.text(en.coachReviewTryInPlan));
    expect(find.byType(PlanPage), findsOneWidget);
    expect(harness.api.simulateRequests.last.$1.single['category'], 'shopping');
    expect(tester.takeException(), isNull);
  });

  testWidgets('a month without a review says so', (tester) async {
    await open(tester, '/reviews/2026-05');
    expect(find.text('No review for that month yet.'), findsOneWidget);
  });

  testWidgets('chat: the investment answer shows the disclosure, small and muted', (tester) async {
    final harness = Harness()..api.chatReplies[investmentQuestion] = 'assistant_investment_disclosure';
    await open(tester, '/assistant', harness: harness);
    await tester.enterText(find.byType(TextField), investmentQuestion);
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    final disclosure = find.text(text(investment['reply']['disclosure'] as Json, 'en'));
    await reveal(tester, disclosure);
    expect(disclosure, findsOneWidget);
    expect(tester.widget<Text>(disclosure).style?.color, isNotNull);
  });

  testWidgets('demo builds offer the Priya demo data and a Priya sign-in', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester);
    await tapVisible(tester, find.text(en.coachSeedPriya));
    expect(harness.api.calls['seedPriya'], 'mid_month');
    expect(find.text('00000 00301'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();

    await tapVisible(tester, find.text(en.coachSignInPriya));
    expect((harness.api.calls['requestOtp']! as Map)['phone'], '+910000000301');
    expect(find.text(en.otpTitle), findsOneWidget);
  });

  testWidgets('release builds have no Priya demo buttons', (tester) async {
    useSmallPhone(tester);
    final harness = Harness()..demoTools = false;
    await harness.pump(tester);
    expect(find.text(en.phoneTitle), findsOneWidget);
    expect(find.text(en.coachSeedPriya), findsNothing);
    expect(find.text(en.coachSignInPriya), findsNothing);
    expect(find.text(en.seedRahul), findsNothing);
  });

  test('Hindi and Marathi have their own review wording', () {
    for (final l10n in [hi, mr]) {
      expect(l10n.coachReviewTitle, isNot(en.coachReviewTitle));
      expect(l10n.coachReviewReady('X'), contains('X'));
      expect(l10n.coachReviewReady('X'), isNot(en.coachReviewReady('X')));
      expect(l10n.coachReviewSubsCounts(1, 2, 3), allOf(contains('1'), contains('2'), contains('3')));
      expect(l10n.coachSeedPriya, isNot(en.coachSeedPriya));
      expect(l10n.coachReviewTryInPlan, isNot(en.coachReviewTryInPlan));
    }
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: Home card, nudge and review fit at 1.3x on 360dp', (
      tester,
    ) async {
      final harness = await open(tester, '/home', locale: code);
      final card = find.byType(ReviewReadyCard);
      expect(card, findsOneWidget);
      expect(
        find.descendant(of: card, matching: find.text(l10n.coachReviewReady(formatMonth('2026-11', code)))),
        findsOneWidget,
      );
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/alerts/$driftId');
      final drift = fixtureList('alerts_coach').first['data'] as Json;
      expect(find.text(text(drift['text'][code] as Json, 'title')), findsOneWidget);
      await reveal(tester, find.text(text(drift['suggestions'][0]['texts'] as Json, code)));
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/reviews');
      expect(find.text(text(review['label'] as Json, code)), findsOneWidget);
      await tapVisible(tester, find.text(text(review['label'] as Json, code)));
      expect(harness.api.reviewRequests.last, ('2026-11', code));
      expect(find.text(text(review['narration']['texts'] as Json, code)), findsOneWidget);
      expect(find.byType(ListenButton), findsOneWidget);
      for (final title in [
        l10n.coachReviewPlanTitle,
        l10n.coachReviewChangesTitle,
        l10n.coachReviewWinsTitle,
        l10n.coachReviewScenarioTitle,
      ]) {
        await reveal(tester, find.text(title));
        expect(tester.takeException(), isNull);
      }
      await reveal(tester, find.text(text(review['suggested_scenario']['labels'] as Json, code)));
      await reveal(tester, find.text(text(review['disclosure'] as Json, code)));
      expect(tester.takeException(), isNull);
    });
  }
}
