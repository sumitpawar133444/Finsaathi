import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../ds/ds.dart' show IconTile, Panel, PillTone, StatusPill, TileTone;
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../assistant/assistant_page.dart' show chatFactValue;
import 'goal_form.dart';

/// Savings goals (M10, docs/V1_TO_V2_PARITY.md §5). Every amount, percentage and date on this screen is the
/// server's (core/decision/goals.py), shown as sent with its sources (AGENTS rules 1 and 2): the app only counts
/// goals, it never adds up or works out money.
class GoalsPage extends ConsumerStatefulWidget {
  const GoalsPage({super.key, this.prefill});

  /// Opens the add form on arrival, filled in from Saathi's goal draft (or empty, from Home's Set a goal).
  final GoalDraft? prefill;

  @override
  ConsumerState<GoalsPage> createState() => _GoalsPageState();
}

class _GoalsPageState extends ConsumerState<GoalsPage> {
  bool _formOpen = false;

  @override
  void initState() {
    super.initState();
    if (widget.prefill != null) WidgetsBinding.instance.addPostFrameCallback((_) => _openPrefilled());
  }

  @override
  void didUpdateWidget(GoalsPage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.prefill != null && oldWidget.prefill == null) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _openPrefilled());
    }
  }

  Future<void> _openPrefilled() async {
    if (!mounted || _formOpen) return;
    await _openForm(draft: widget.prefill);
    // Drop the draft from the address so arriving with one again opens the form again.
    if (mounted) context.go('/goals');
  }

  Future<void> _openForm({Goal? goal, GoalDraft? draft}) async {
    _formOpen = true;
    try {
      await showGoalForm(context, goal: goal, draft: draft);
    } finally {
      _formOpen = false;
    }
  }

  Future<void> _act(Goal goal, GoalAction action) async {
    final l10n = context.l10n;
    final api = ref.read(apiProvider);
    try {
      switch (action) {
        case GoalAction.edit:
          await _openForm(goal: goal);
          return;
        case GoalAction.pause:
          await api.updateGoal(goal.id, {'status': 'paused'});
        case GoalAction.resume || GoalAction.reopen:
          await api.updateGoal(goal.id, {'status': 'active'});
        case GoalAction.complete:
          await api.updateGoal(goal.id, {'status': 'completed'});
        case GoalAction.delete:
          final confirmed = await confirmDialog(
            context,
            message: l10n.goalsDeleteConfirm(goal.name),
            confirmLabel: l10n.goalsDelete,
          );
          if (!confirmed) return;
          await api.deleteGoal(goal.id);
      }
      ref.invalidate(goalsProvider);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.goalsTitle),
        actions: [IconButton(tooltip: l10n.goalsAdd, icon: const Icon(Icons.add), onPressed: _openForm)],
      ),
      body: RefreshIndicator(
        onRefresh: () => refreshProvider(ref, goalsProvider),
        child: AsyncView<List<Goal>>(
          value: ref.watch(goalsProvider),
          onRetry: () => ref.invalidate(goalsProvider),
          builder: (goals) => goals.isEmpty ? _EmptyGoals(onAdd: _openForm) : _list(context, goals),
        ),
      ),
    );
  }

  Widget _list(BuildContext context, List<Goal> goals) {
    final l10n = context.l10n;
    final open = goals.where((goal) => !goal.isCompleted).toList();
    final completed = goals.where((goal) => goal.isCompleted).toList();
    Widget card(Goal goal) => Padding(
      padding: const EdgeInsets.only(top: SaathiSpace.m),
      child: GoalCard(goal: goal, onAction: (action) => _act(goal, action)),
    );
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        _Summary(
          active: open.where((goal) => goal.isActive).length,
          paused: open.where((goal) => goal.isPaused).length,
          completed: completed.length,
        ),
        for (final goal in open) card(goal),
        if (open.isEmpty)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: SaathiSpace.l),
            child: Text(l10n.goalsAllComplete),
          ),
        if (completed.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.m),
            child: ExpansionTile(
              tilePadding: EdgeInsets.zero,
              childrenPadding: EdgeInsets.zero,
              shape: const Border(),
              collapsedShape: const Border(),
              title: Text(
                l10n.goalsCompletedSection(completed.length),
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              children: [for (final goal in completed) card(goal)],
            ),
          ),
      ],
    );
  }
}

/// How many goals are in each state. Counts only: there is no server total to show for the amounts.
class _Summary extends StatelessWidget {
  const _Summary({required this.active, required this.paused, required this.completed});

  final int active;
  final int paused;
  final int completed;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Panel(
      child: Row(
        children: [
          Expanded(
            child: _Count(count: active, label: l10n.goalsStatusActive),
          ),
          Expanded(
            child: _Count(count: paused, label: l10n.goalsStatusPaused),
          ),
          Expanded(
            child: _Count(count: completed, label: l10n.goalsStatusCompleted),
          ),
        ],
      ),
    );
  }
}

class _Count extends StatelessWidget {
  const _Count({required this.count, required this.label});

  final int count;
  final String label;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Column(
      children: [
        Text(
          '$count',
          style: Theme.of(context).textTheme.headlineSmall
              ?.copyWith(fontWeight: FontWeight.w800, fontFeatures: SaathiType.tabular),
        ),
        Text(
          label,
          textAlign: TextAlign.center,
          style: const TextStyle(color: SaathiColors.muted),
        ),
      ],
    ),
  );
}

class _EmptyGoals extends StatelessWidget {
  const _EmptyGoals({required this.onAdd});

  final VoidCallback onAdd;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.side),
      children: [
        const SizedBox(height: SaathiSpace.xl),
        const Icon(Icons.savings_outlined, size: 48, color: SaathiColors.cyanDark),
        const SizedBox(height: SaathiSpace.m),
        Semantics(
          header: true,
          child: Text(
            l10n.goalsEmptyTitle,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
        ),
        const SizedBox(height: SaathiSpace.s),
        Text(
          l10n.goalsEmptyBody,
          textAlign: TextAlign.center,
          style: const TextStyle(color: SaathiColors.muted),
        ),
        const SizedBox(height: SaathiSpace.xl),
        Center(
          child: FilledButton.icon(onPressed: onAdd, icon: const Icon(Icons.add), label: Text(l10n.goalsAdd)),
        ),
        const SizedBox(height: SaathiSpace.xl),
        Text(
          l10n.goalsAskHint,
          textAlign: TextAlign.center,
          style: const TextStyle(color: SaathiColors.muted),
        ),
        Center(
          child: TextButton.icon(
            onPressed: () => unawaited(context.push('/assistant')),
            icon: const Icon(Icons.forum_outlined),
            label: Text(l10n.goalsAskSaathi),
          ),
        ),
      ],
    );
  }
}

enum GoalAction { edit, pause, resume, complete, reopen, delete }

/// One goal: what it is for, its state, the server's figures with their sources, and a menu to change it.
class GoalCard extends StatelessWidget {
  const GoalCard({super.key, required this.goal, required this.onAction});

  final Goal goal;
  final ValueChanged<GoalAction> onAction;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final actions = [
      (GoalAction.edit, l10n.goalsEdit),
      if (goal.isActive) (GoalAction.pause, l10n.goalsPause),
      if (goal.isPaused) (GoalAction.resume, l10n.goalsResume),
      if (goal.isCompleted) (GoalAction.reopen, l10n.goalsReopen) else (GoalAction.complete, l10n.goalsComplete),
      (GoalAction.delete, l10n.goalsDelete),
    ];
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconTile(
                tone: goal.isCompleted ? TileTone.green : TileTone.cyan,
                child: Icon(
                  goalTypeIcon(goal.type),
                  size: kIconSize,
                  color: goal.isCompleted ? SaathiColors.greenInk : SaathiColors.cyanInk,
                ),
              ),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      goal.name,
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 16, color: SaathiColors.ink),
                    ),
                    Text(
                      goalTypeLabel(l10n, goal.type),
                      style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate),
                    ),
                    const SizedBox(height: SaathiSpace.xs),
                    goalStatusPill(l10n, goal.status),
                  ],
                ),
              ),
              PopupMenuButton<GoalAction>(
                tooltip: l10n.goalsOptionsFor(goal.name),
                icon: const Icon(Icons.more_vert),
                onSelected: onAction,
                itemBuilder: (_) => [
                  for (final (action, label) in actions)
                    PopupMenuItem(
                      value: action,
                      child: Text(
                        label,
                        style: action == GoalAction.delete ? const TextStyle(color: SaathiColors.red) : null,
                      ),
                    ),
                ],
              ),
            ],
          ),
          const SizedBox(height: SaathiSpace.m),
          GoalFigures(goal: goal),
        ],
      ),
    );
  }
}

/// A goal's figures exactly as the server computed them, and where each comes from.
class GoalFigures extends StatelessWidget {
  const GoalFigures({super.key, required this.goal});

  final Goal goal;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final targetDate = goal.targetDate;
    final expected = goal.expectedCompletion;
    final onTrack = goal.onTrack;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        GoalProgressBar(percent: goal.progressPct, completed: goal.isCompleted),
        const SizedBox(height: SaathiSpace.xs),
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              child: Text(
                l10n.goalsSavedOf(formatInr(goal.currentSavings), formatInr(goal.targetAmount)),
                style: const TextStyle(color: SaathiColors.muted, fontFeatures: SaathiType.tabular),
              ),
            ),
            const SizedBox(width: SaathiSpace.s),
            Text(l10n.goalsProgress(goal.progressPct), style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
        ),
        const SizedBox(height: SaathiSpace.s),
        _FigureLine(label: l10n.goalsRemaining, value: formatInr(goal.remaining)),
        if (goal.requiredMonthly case final monthly?)
          _FigureLine(label: l10n.goalsRequiredMonthly, value: formatInr(monthly)),
        if (targetDate != null && targetDate.length >= 7)
          _FigureLine(label: l10n.goalsTargetMonth, value: formatMonth(targetDate.substring(0, 7), locale)),
        if (expected != null) _FigureLine(label: l10n.goalsExpected, value: formatDay(expected, locale)),
        if (onTrack != null)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.xs),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  onTrack ? Icons.check_circle_outline : Icons.error_outline,
                  size: 18,
                  color: onTrack ? SaathiColors.greenInk : SaathiColors.amberInk,
                ),
                const SizedBox(width: SaathiSpace.s),
                Expanded(
                  child: Text(
                    onTrack ? l10n.goalsOnTrack : l10n.goalsOffTrack,
                    style: TextStyle(
                      color: onTrack ? SaathiColors.greenInk : SaathiColors.amberInk,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ],
            ),
          ),
        if (goal.facts.isNotEmpty) GoalSources(facts: goal.facts),
      ],
    );
  }
}

/// The server's progress_pct as a bar: drawing only, the number shown beside it is the server's.
class GoalProgressBar extends StatelessWidget {
  const GoalProgressBar({super.key, required this.percent, this.completed = false});

  final int percent;
  final bool completed;

  @override
  Widget build(BuildContext context) => Semantics(
    label: context.l10n.goalsProgress(percent),
    excludeSemantics: true,
    child: ClipRRect(
      borderRadius: BorderRadius.circular(4),
      child: LinearProgressIndicator(
        value: percent.clamp(0, 100) / 100,
        minHeight: 8,
        backgroundColor: const Color(0xFFEEF2F7),
        color: completed ? SaathiColors.green : SaathiColors.cyanInk,
      ),
    ),
  );
}

class _FigureLine extends StatelessWidget {
  const _FigureLine({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: Text(label)),
          const SizedBox(width: SaathiSpace.s),
          Text(
            value,
            style: const TextStyle(fontWeight: FontWeight.w700, fontFeatures: SaathiType.tabular),
          ),
        ],
      ),
    ),
  );
}

/// Collapsed "Where these numbers come from": each figure with its source and when it was seen (AGENTS rule 2).
class GoalSources extends StatelessWidget {
  const GoalSources({super.key, required this.facts});

  final List<ChatFact> facts;

  @override
  Widget build(BuildContext context) => ExpansionTile(
    tilePadding: EdgeInsets.zero,
    childrenPadding: EdgeInsets.zero,
    shape: const Border(),
    collapsedShape: const Border(),
    leading: const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
    title: Text(
      context.l10n.evidenceTitle,
      style: const TextStyle(color: SaathiColors.cyanDark, fontWeight: FontWeight.w600),
    ),
    children: [
      EvidenceList(
        rows: [
          for (final fact in facts)
            EvidenceRow(label: fact.label, value: goalFactValue(context, fact), evidence: fact.evidence),
        ],
      ),
    ],
  );
}

/// How a goal fact's value reads: yes or no for flags, otherwise as in chat (rupees, dates, numbers as sent).
String goalFactValue(BuildContext context, ChatFact fact) => switch (fact.value) {
  true => context.l10n.goalsYes,
  false => context.l10n.goalsNo,
  _ => chatFactValue(fact, context.localeName),
};

IconData goalTypeIcon(String? type) => switch (type) {
  'emergency_fund' => Icons.health_and_safety_outlined,
  'home' => Icons.house_outlined,
  'vehicle' => Icons.directions_car_outlined,
  'education' => Icons.school_outlined,
  'wedding' => Icons.favorite_outline,
  'travel' => Icons.flight_outlined,
  'retirement' => Icons.beach_access_outlined,
  'debt_repayment' => Icons.money_off_outlined,
  _ => Icons.flag_outlined,
};

String goalTypeLabel(AppLocalizations l10n, String? type) => switch (type) {
  'emergency_fund' => l10n.goalsTypeEmergencyFund,
  'home' => l10n.goalsTypeHome,
  'vehicle' => l10n.goalsTypeVehicle,
  'education' => l10n.goalsTypeEducation,
  'wedding' => l10n.goalsTypeWedding,
  'travel' => l10n.goalsTypeTravel,
  'retirement' => l10n.goalsTypeRetirement,
  'debt_repayment' => l10n.goalsTypeDebtRepayment,
  _ => l10n.goalsTypeCustom,
};

String goalPriorityLabel(AppLocalizations l10n, String priority) => switch (priority) {
  'high' => l10n.goalsPriorityHigh,
  'low' => l10n.goalsPriorityLow,
  _ => l10n.goalsPriorityMedium,
};

Widget goalStatusPill(AppLocalizations l10n, String status) => switch (status) {
  'paused' => StatusPill(l10n.goalsStatusPaused, tone: PillTone.amber),
  'completed' => StatusPill(l10n.goalsStatusCompleted, tone: PillTone.green),
  _ => StatusPill(l10n.goalsStatusActive, tone: PillTone.cyan),
};

/// The first [count] active goals, high priority first; the server's order otherwise.
List<Goal> topActiveGoals(List<Goal> goals, int count) {
  int rank(Goal goal) => switch (goal.priority) {
    'high' => 0,
    'low' => 2,
    _ => 1,
  };
  final active = [
    for (final (index, goal) in goals.indexed)
      if (goal.isActive) (index, goal),
  ];
  active.sort((a, b) {
    final byPriority = rank(a.$2).compareTo(rank(b.$2));
    return byPriority != 0 ? byPriority : a.$1.compareTo(b.$1);
  });
  return [for (final (_, goal) in active.take(count)) goal];
}

/// Home's "Your goals": the top two active goals with their progress and monthly need, or a way to set one.
class GoalsHomeCard extends ConsumerWidget {
  const GoalsHomeCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(
          l10n.goalsHomeTitle,
          trailing: TextButton(onPressed: () => context.go('/goals'), child: Text(l10n.seeAll)),
        ),
        AsyncView<List<Goal>>(
          value: ref.watch(goalsProvider),
          onRetry: () => ref.invalidate(goalsProvider),
          builder: (goals) {
            final top = topActiveGoals(goals, 2);
            if (top.isEmpty) {
              return SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(l10n.goalsHomeEmpty),
                    const SizedBox(height: SaathiSpace.m),
                    OutlinedButton.icon(
                      onPressed: () => context.go('/goals?add=1'),
                      icon: const Icon(Icons.flag_outlined),
                      label: Text(l10n.goalsSetGoal),
                    ),
                  ],
                ),
              );
            }
            return Column(children: [for (final goal in top) _HomeGoal(goal: goal)]);
          },
        ),
      ],
    );
  }
}

class _HomeGoal extends StatelessWidget {
  const _HomeGoal({required this.goal});

  final Goal goal;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return SaathiCard(
      onTap: () => context.go('/goals'),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              Icon(goalTypeIcon(goal.type), color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(
                child: Text(goal.name, style: const TextStyle(fontWeight: FontWeight.w700)),
              ),
            ],
          ),
          const SizedBox(height: SaathiSpace.s),
          GoalProgressBar(percent: goal.progressPct),
          const SizedBox(height: SaathiSpace.xs),
          Text(l10n.goalsProgress(goal.progressPct)),
          if (goal.requiredMonthly case final monthly?)
            Text(l10n.goalsNeededEachMonth(formatInr(monthly)), style: const TextStyle(color: SaathiColors.muted)),
        ],
      ),
    );
  }
}
