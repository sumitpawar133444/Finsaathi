import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../../widgets/voice.dart';
import '../assistant/assistant_routes.dart';
import 'coach_widgets.dart';
import 'plan_page.dart' show goalMove;

/// The months that can be reviewed (Coach C9), newest first.
class ReviewsPage extends ConsumerWidget {
  const ReviewsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final locale = context.localeName;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachReviewTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(reviewsProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            AsyncView<ReviewList>(
              value: ref.watch(reviewsProvider),
              onRetry: () => ref.invalidate(reviewsProvider),
              builder: (list) => Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (list.needs.isNotEmpty) ...[
                    CoachNeedsCard(needs: list.needs),
                    const SizedBox(height: SaathiSpace.m),
                  ],
                  if (list.months.isEmpty) Text(l10n.coachReviewEmpty),
                  for (final month in list.months)
                    Padding(
                      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                      child: SaathiCard(
                        onTap: () => context.push('/reviews/${month.month}'),
                        child: Row(
                          children: [
                            const Icon(Icons.event_note_outlined, color: SaathiColors.cyanDark),
                            const SizedBox(width: SaathiSpace.m),
                            Expanded(
                              child: Text(
                                month.labels[locale] ?? formatMonth(month.month, locale),
                                style: const TextStyle(fontWeight: FontWeight.w600),
                              ),
                            ),
                            const Icon(Icons.chevron_right),
                          ],
                        ),
                      ),
                    ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// One month's review: every section built from the server's facts, each with its sources, the narration with
/// Listen, the one scenario to try (opens What if filled in) and the disclosure. The app only formats figures.
class ReviewPage extends ConsumerWidget {
  const ReviewPage({super.key, required this.month});

  /// YYYY-MM.
  final String month;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final locale = context.localeName;
    final provider = reviewProvider((month, locale));
    return Scaffold(
      appBar: AppBar(title: Text(context.l10n.coachReviewTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(provider.future),
        child: AsyncView<MonthlyReview>(
          value: ref.watch(provider),
          onRetry: () => ref.invalidate(provider),
          builder: (review) =>
              ListView(padding: const EdgeInsets.all(SaathiSpace.l), children: _sections(context, review)),
        ),
      ),
    );
  }

  List<Widget> _sections(BuildContext context, MonthlyReview review) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final narration = review.narration.textIn(locale);
    final disclosure = review.disclosure[locale] ?? review.disclosure['en'];
    final health = review.health;
    final fund = review.emergencyFund;
    final scenario = review.scenario;
    final target = scenario == null
        ? null
        : targetFor(
            ChatAction(
              kind: 'open',
              label: scenario.nameIn(locale),
              route: scenario.route ?? 'plan',
              params: scenario.params,
            ),
          );
    String day(String? iso) => iso == null ? l10n.coachPlanNotReached : formatDay(iso, locale);
    return [
      Semantics(
        header: true,
        child: Text(
          review.labelIn(locale),
          style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
        ),
      ),
      if (review.asOf case final asOf?) Text(l10n.coachReviewAsOf(formatDay(asOf, locale)), style: muted),

      SectionTitle(l10n.coachReviewInShort),
      _Section(
        facts: review.factsFor(keys: const {'month', 'income', 'spending', 'savings'}),
        children: [
          if (narration.isNotEmpty) ...[
            Text(narration),
            Align(
              alignment: AlignmentDirectional.centerStart,
              child: ListenButton(text: narration),
            ),
            const Divider(),
          ],
          CoachLine(l10n.coachReviewMoneyIn, formatInr(review.income)),
          CoachLine(l10n.coachReviewSpending, formatInr(review.spending)),
          CoachLine(l10n.coachReviewKept, formatInr(review.savings)),
        ],
      ),

      SectionTitle(l10n.coachReviewPlanTitle),
      _Section(
        facts: review.factsFor(keys: const {'month_net_over'}, prefixes: const ['cat_', 'planned_']),
        children: [
          for (final category in review.categories)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
              child: MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    CoachLine(category.nameIn(locale), formatInr(category.spent)),
                    Wrap(
                      spacing: SaathiSpace.s,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        _statusTag(context, category.status),
                        if (category.plan != null)
                          Text(l10n.coachReviewPlanAmount(formatInr(category.plan)), style: muted),
                        if (category.status != 'on_plan' && category.difference != null)
                          Text(signedInr(category.difference), style: muted),
                      ],
                    ),
                  ],
                ),
              ),
            ),
          if (review.plannedTotal != null) ...[
            const Divider(),
            CoachLine(l10n.coachReviewPlannedTotal, formatInr(review.plannedSpent)),
            Text(l10n.coachReviewPlanAmount(formatInr(review.plannedTotal)), style: muted),
          ],
        ],
      ),

      SectionTitle(l10n.coachReviewChangesTitle),
      _Section(
        facts: review.factsFor(keys: const {'previous_month'}, prefixes: const ['change_']),
        children: [
          if (review.previousMonth case final previous?)
            Text(l10n.coachReviewComparedWith(formatMonth(previous, locale)), style: muted),
          if (review.changes.isEmpty) Text(l10n.coachReviewNoChanges),
          for (final change in review.changes)
            MergeSemantics(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  CoachLine(
                    change.nameIn(locale),
                    signedInr(change.delta),
                    color: change.direction == 'up' ? SaathiColors.amberInk : SaathiColors.greenInk,
                  ),
                  Text('${formatInr(change.then)} → ${formatInr(change.now)}', style: muted),
                ],
              ),
            ),
        ],
      ),

      SectionTitle(l10n.coachSubsTitle),
      _Section(
        facts: review.factsFor(prefixes: const ['sub_', 'subscriptions_']),
        children: [
          if (!review.hasSubscriptionData)
            Text(l10n.coachReviewSubsNoData)
          else ...[
            Text(
              l10n.coachReviewSubsCounts(
                review.subscriptionsAdded.length,
                review.subscriptionsChanged.length,
                review.subscriptionsUnused.length,
              ),
            ),
            for (final (subs, tag) in [
              (review.subscriptionsAdded, l10n.coachSubsStatusNew),
              (review.subscriptionsChanged, l10n.coachSubsStatusPriceChanged),
              (review.subscriptionsUnused, l10n.coachSubsStatusUnused),
            ])
              for (final sub in subs)
                Padding(
                  padding: const EdgeInsets.only(top: SaathiSpace.s),
                  child: MergeSemantics(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        CoachLine(sub.merchant, formatInr(sub.amount)),
                        Wrap(
                          spacing: SaathiSpace.s,
                          crossAxisAlignment: WrapCrossAlignment.center,
                          children: [
                            CoachTag(tag),
                            if (sub.priceChange case final change?)
                              Text(
                                l10n.coachSubsPriceChange(formatInr(change.from), formatInr(change.to)),
                                style: muted,
                              ),
                            if (sub.yearlyCost case final yearly?)
                              Text('${l10n.coachSubsYearly}: ${formatInr(yearly)}', style: muted),
                          ],
                        ),
                      ],
                    ),
                  ),
                ),
          ],
        ],
      ),

      if (review.goals.isNotEmpty) ...[
        SectionTitle(l10n.coachPlanGoalsTitle),
        _Section(
          facts: review.factsFor(prefixes: const ['goal_']),
          children: [
            for (final goal in review.goals)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
                child: MergeSemantics(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(goal.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                      if (goal.progressPct case final pct?) Text(l10n.coachReviewGoalSaved(pct)),
                      if (goal.progressPct case final pct?)
                        Padding(
                          padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
                          child: LinearProgressIndicator(
                            value: pct.clamp(0, 100) / 100,
                            color: SaathiColors.cyanDark,
                            backgroundColor: SaathiColors.cyanWash,
                          ),
                        ),
                      CoachLine(l10n.coachProfileGoalFinish, day(goal.expectedCompletion)),
                      CoachLine(l10n.coachReviewGoalThisMonth, goalMove(context, goal.monthDeltaMonths)),
                      if (goal.onTrack case final onTrack?)
                        onTrack
                            ? CoachTag(
                                l10n.coachProfileOnTrack,
                                color: SaathiColors.greenWash,
                                ink: SaathiColors.greenInk,
                              )
                            : CoachTag(
                                l10n.coachProfileBehind,
                                color: SaathiColors.amberWash,
                                ink: SaathiColors.amberInk,
                              ),
                    ],
                  ),
                ),
              ),
          ],
        ),
      ],

      if (fund != null) ...[
        SectionTitle(l10n.coachProfileEmergency),
        _Section(
          facts: review.factsFor(keys: const {'liquid'}, prefixes: const ['emergency_']),
          children: [
            Text(
              l10n.coachProfileEmergencyCover(trimDecimal(fund.months), trimDecimal(fund.targetMonths)),
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            if (fund.liquid != null) CoachLine(l10n.coachProfileLiquid, formatInr(fund.liquid)),
            if (fund.essentialMonthly != null) CoachLine(l10n.coachProfileEssential, formatInr(fund.essentialMonthly)),
          ],
        ),
      ],

      if (health != null) ...[
        SectionTitle(l10n.coachReviewHealthTitle),
        _Section(
          facts: review.factsFor(prefixes: const ['health_']),
          children: [
            Text(
              '${health.score}/${health.max}',
              style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800),
            ),
            if (health.change case final change?)
              Text(
                change == 0
                    ? l10n.coachReviewHealthSame
                    : l10n.coachReviewHealthChange(change > 0 ? '+$change' : '$change'),
              ),
          ],
        ),
      ],

      SectionTitle(l10n.coachReviewWinsTitle),
      _Section(
        facts: review.factsFor(prefixes: const ['win_']),
        children: [
          if (review.wins.isEmpty) Text(l10n.coachReviewNoWins),
          for (final win in review.wins)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
              child: MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(win.nameIn(locale), style: const TextStyle(fontWeight: FontWeight.w600)),
                    Text(
                      l10n.coachReviewWinLine(formatInr(win.under)),
                      style: const TextStyle(color: SaathiColors.greenInk, fontFeatures: SaathiType.tabular),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),

      if (scenario != null) ...[
        SectionTitle(l10n.coachReviewScenarioTitle),
        _Section(
          facts: review.factsFor(prefixes: const ['scenario_']),
          children: [
            const Align(alignment: AlignmentDirectional.centerStart, child: ModellingTag()),
            const SizedBox(height: SaathiSpace.xs),
            Text(scenario.nameIn(locale), style: const TextStyle(fontWeight: FontWeight.w700)),
            if (scenario.saving case final saving?) Text(l10n.coachReviewScenarioSaving(formatInr(saving))),
            for (final goal in scenario.goals) CoachLine(goal.name, goalMove(context, goal.deltaMonths)),
            if (target != null)
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: OutlinedButton.icon(
                  onPressed: () => context.push(target.location),
                  icon: const Icon(Icons.tune),
                  label: Text(l10n.coachReviewTryInPlan),
                ),
              ),
          ],
        ),
      ],

      const SizedBox(height: SaathiSpace.l),
      if (disclosure != null) Text(disclosure, style: muted),
      const SizedBox(height: SaathiSpace.xs),
      CoachRulesLine(source: review.rulesSource, lastVerified: review.rulesVerified),
      const SizedBox(height: SaathiSpace.xl),
    ];
  }

  Widget _statusTag(BuildContext context, String status) {
    final l10n = context.l10n;
    return switch (status) {
      'over' => CoachTag(l10n.coachReviewOver, color: SaathiColors.amberWash, ink: SaathiColors.amberInk),
      'under' => CoachTag(l10n.coachReviewUnder, color: SaathiColors.greenWash, ink: SaathiColors.greenInk),
      _ => CoachTag(l10n.coachReviewOnPlan),
    };
  }
}

/// A review section: its lines on a card, and where its numbers come from.
class _Section extends StatelessWidget {
  const _Section({required this.children, required this.facts});

  final List<Widget> children;
  final List<ChatFact> facts;

  @override
  Widget build(BuildContext context) => SaathiCard(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ...children,
        if (facts.isNotEmpty) CoachSources(facts: facts),
      ],
    ),
  );
}
