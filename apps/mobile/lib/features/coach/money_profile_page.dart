import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'coach_widgets.dart';

final _amount = RegExp(r'^\d+(\.\d{1,2})?$');

/// The money profile (Coach C6): income, fixed costs, variable spending, emergency fund, debts, goals and net worth,
/// each figure from the server with its source. The user can replace income, rent and the fund target with their own
/// figures; "What changed" lists the server's snapshot comparisons.
class MoneyProfilePage extends ConsumerWidget {
  const MoneyProfilePage({super.key});

  Future<void> _edit(BuildContext context, WidgetRef ref, MoneyProfile profile) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _OverridesSheet(profile: profile),
    );
    if (saved == true) ref.invalidate(profileHistoryProvider);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final value = ref.watch(moneyProfileProvider);
    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.coachProfileTitle),
        actions: [
          if (value.value case final profile?)
            IconButton(
              tooltip: l10n.coachProfileEdit,
              icon: const Icon(Icons.edit_outlined),
              onPressed: () => _edit(context, ref, profile),
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () async {
          ref.invalidate(profileHistoryProvider);
          await refreshProvider(ref, moneyProfileProvider);
        },
        child: AsyncView<MoneyProfile>(
          value: value,
          onRetry: () => ref.invalidate(moneyProfileProvider),
          builder: (profile) => _ProfileBody(profile: profile, onEdit: () => _edit(context, ref, profile)),
        ),
      ),
    );
  }
}

class _ProfileBody extends ConsumerWidget {
  const _ProfileBody({required this.profile, required this.onEdit});

  final MoneyProfile profile;
  final VoidCallback onEdit;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    Widget heading(String text, {Widget? trailing}) => SectionTitle(text, trailing: trailing);
    final entered = CoachTag(l10n.coachYouEntered, icon: Icons.edit_outlined);
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        Text(l10n.coachProfileIntro, style: muted),
        if (profile.needs.isNotEmpty) ...[
          const SizedBox(height: SaathiSpace.m),
          CoachNeedsCard(needs: profile.needs, onEnterIncome: onEdit),
        ],
        heading(l10n.coachProfileIncome, trailing: profile.incomeSource == 'user_input' ? entered : null),
        SaathiCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              CoachLine(
                l10n.coachProfileIncomeMonthly,
                profile.income == null ? l10n.coachProfileUnknown : formatInr(profile.income),
              ),
              for (final stream in profile.salaryStreams)
                Text('${stream.label} · ${formatInr(stream.amount)}', style: muted),
            ],
          ),
        ),
        heading(l10n.coachProfileFixed),
        SaathiCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              CoachLine(l10n.coachProfileFixedTotal, formatInr(profile.fixedTotal)),
              const Divider(),
              for (final category in profile.fixed) ...[
                CoachLine(category.nameIn(locale), formatInr(category.amount)),
                if (category.userSet) Align(alignment: AlignmentDirectional.centerStart, child: entered),
              ],
            ],
          ),
        ),
        heading(l10n.coachProfileVariable),
        SaathiCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              CoachLine(
                l10n.coachProfileVariableTotal('${profile.windowMonths ?? 3}'),
                formatInr(profile.variableTotal),
              ),
              const Divider(),
              for (final category in profile.variable) CoachLine(category.nameIn(locale), formatInr(category.amount)),
            ],
          ),
        ),
        if (profile.freeCash case final free?) ...[
          const SizedBox(height: SaathiSpace.m),
          SaathiCard(
            child: CoachLine(
              l10n.coachProfileFreeCash,
              formatInr(free),
              color: free.startsWith('-') ? SaathiColors.red : null,
            ),
          ),
        ],
        heading(l10n.coachProfileEmergency, trailing: profile.targetSource == 'user_input' ? entered : null),
        SaathiCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                l10n.coachProfileEmergencyCover(
                  trimDecimal(profile.emergencyMonths),
                  trimDecimal(profile.targetMonths),
                ),
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              CoachLine(l10n.coachProfileLiquid, formatInr(profile.liquid)),
              CoachLine(l10n.coachProfileEssential, formatInr(profile.essentialMonthly)),
              CoachLine(l10n.coachProfileTarget, formatInr(profile.targetAmount)),
              CoachLine(l10n.coachProfileGap, formatInr(profile.emergencyGap)),
            ],
          ),
        ),
        if (profile.emis.isNotEmpty || profile.liabilities.isNotEmpty) ...[
          heading(l10n.coachProfileDebts),
          SaathiCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                CoachLine(l10n.coachProfileEmis, formatInr(profile.monthlyEmis)),
                for (final emi in profile.emis)
                  Text(
                    '${emi.label.isEmpty ? l10n.coachProfileEmiNoLender : emi.label} · ${formatInr(emi.amount)}',
                    style: muted,
                  ),
                if (profile.liabilities.isNotEmpty) ...[
                  const Divider(),
                  for (final debt in profile.liabilities)
                    CoachLine([debt.lender, ?debt.accountId].join(' · '), formatInr(debt.outstanding)),
                  if (profile.totalOutstanding case final total?)
                    CoachLine(l10n.coachProfileOutstanding, formatInr(total)),
                ],
              ],
            ),
          ),
        ],
        if (profile.goals.isNotEmpty) ...[
          heading(l10n.coachProfileGoals),
          for (final goal in profile.goals) _GoalCard(goal: goal),
        ],
        if (profile.hasNetWorth) ...[
          heading(l10n.coachProfileNetWorth),
          SaathiCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                CoachLine(l10n.insightsAssets, formatInr(profile.totalAssets)),
                CoachLine(l10n.insightsLiabilities, formatInr(profile.totalLiabilities)),
                CoachLine(l10n.insightsNetWorth, formatInr(profile.netWorth)),
              ],
            ),
          ),
        ],
        const SizedBox(height: SaathiSpace.m),
        if (profile.facts.isNotEmpty) CoachSources(facts: profile.facts),
        CoachRulesLine(source: profile.rulesSource, lastVerified: profile.rulesLastVerified),
        heading(l10n.coachProfileHistory),
        const _History(),
      ],
    );
  }
}

class _GoalCard extends StatelessWidget {
  const _GoalCard({required this.goal});

  final ProfileGoal goal;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final onTrack = goal.onTrack;
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Text(goal.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
                if (onTrack != null)
                  Flexible(
                    child: onTrack
                        ? CoachTag(l10n.coachProfileOnTrack, color: SaathiColors.greenWash, ink: SaathiColors.greenInk)
                        : CoachTag(l10n.coachProfileBehind, color: SaathiColors.redWash, ink: SaathiColors.redInk),
                  ),
              ],
            ),
            if (goal.targetDate case final date?)
              Text(l10n.coachProfileGoalTarget(formatInr(goal.targetAmount), formatDay(date, locale))),
            if (goal.requiredMonthly case final needed?) CoachLine(l10n.coachProfileGoalNeeded, formatInr(needed)),
            if (goal.expectedCompletion case final finish?)
              CoachLine(l10n.coachProfileGoalFinish, formatDay(finish, locale)),
            if (onTrack == false)
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: TextButton.icon(
                  onPressed: () => context.push(Uri(path: '/plan', queryParameters: {'goal': goal.id}).toString()),
                  icon: const Icon(Icons.route_outlined),
                  label: Text(l10n.coachProfileBackOnTrack),
                ),
              ),
          ],
        ),
      ),
    );
  }
}

/// "What changed": the server's sentences comparing snapshots, then each snapshot.
class _History extends ConsumerWidget {
  const _History();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return AsyncView<ProfileHistory>(
      value: ref.watch(profileHistoryProvider),
      onRetry: () => ref.invalidate(profileHistoryProvider),
      builder: (history) {
        if (history.changes.isEmpty && history.snapshots.isEmpty) return Text(l10n.coachProfileHistoryEmpty);
        return Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            for (final change in history.changes)
              Padding(
                padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      change.direction == 'down' ? Icons.trending_down : Icons.trending_up,
                      color: SaathiColors.cyanDark,
                    ),
                    const SizedBox(width: SaathiSpace.s),
                    Expanded(child: Text(change.textIn(locale))),
                  ],
                ),
              ),
            for (final snapshot in history.snapshots.reversed)
              Padding(
                padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                child: MergeSemantics(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        l10n.coachProfileSnapshot(formatMonth(snapshot.month, locale), switch (snapshot.reason) {
                          'edit' => l10n.coachProfileSnapshotEdit,
                          'import' => l10n.coachProfileSnapshotImport,
                          _ => l10n.coachProfileSnapshotMonthly,
                        }),
                        style: const TextStyle(fontWeight: FontWeight.w600),
                      ),
                      Text(
                        l10n.coachProfileSnapshotFigures(
                          formatInr(snapshot.fixedCosts),
                          formatInr(snapshot.variableSpending),
                        ),
                        style: muted,
                      ),
                    ],
                  ),
                ),
              ),
            if (history.facts.isNotEmpty) CoachSources(facts: history.facts),
          ],
        );
      },
    );
  }
}

/// The user's own income, rent and emergency-fund target. Only the fields that change are sent; an emptied field
/// removes the user's figure so the worked-out one is used again.
class _OverridesSheet extends ConsumerStatefulWidget {
  const _OverridesSheet({required this.profile});

  final MoneyProfile profile;

  @override
  ConsumerState<_OverridesSheet> createState() => _OverridesSheetState();
}

class _OverridesSheetState extends ConsumerState<_OverridesSheet> {
  static const _keys = ['income', 'rent', 'emergency_fund_target_months'];
  late final _fields = {
    for (final key in _keys) key: TextEditingController(text: trimDecimal(widget.profile.overrides[key] ?? '')),
  };
  final _errors = <String, String>{};
  bool _busy = false;

  @override
  void dispose() {
    for (final field in _fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    final l10n = context.l10n;
    final changes = <String, String?>{};
    _errors.clear();
    for (final key in _keys) {
      final text = _fields[key]!.text.trim().replaceAll(',', '');
      final before = trimDecimal(widget.profile.overrides[key] ?? '');
      if (text == before) continue;
      if (text.isEmpty) {
        changes[key] = null;
      } else if (_amount.hasMatch(text)) {
        changes[key] = text;
      } else {
        _errors[key] = l10n.coachInvalidAmount;
      }
    }
    if (_errors.isNotEmpty || changes.isEmpty) {
      setState(() {});
      if (_errors.isEmpty) Navigator.of(context).pop(false);
      return;
    }
    setState(() => _busy = true);
    try {
      await ref.read(apiProvider).updateMoneyProfile(changes);
      if (!mounted) return;
      ref.invalidate(moneyProfileProvider);
      showMessage(context, l10n.coachProfileSaved);
      Navigator.of(context).pop(true);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final profile = widget.profile;
    final rent = profile.fixed.where((category) => category.category == 'rent').firstOrNull;
    final now = {
      'income': profile.income == null ? null : formatInr(profile.income),
      'rent': rent == null ? null : formatInr(rent.amount),
      'emergency_fund_target_months': profile.targetMonths == null ? null : trimDecimal(profile.targetMonths),
    };
    final labels = {
      'income': l10n.coachProfileEditIncome,
      'rent': l10n.coachProfileEditRent,
      'emergency_fund_target_months': l10n.coachProfileEditTarget,
    };
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(SaathiSpace.l, 0, SaathiSpace.l, SaathiSpace.l),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(l10n.coachProfileEditTitle, style: Theme.of(context).textTheme.titleLarge),
              const SizedBox(height: SaathiSpace.s),
              Text(l10n.coachProfileEditBody),
              for (final key in _keys) ...[
                const SizedBox(height: SaathiSpace.m),
                TextField(
                  key: ValueKey('override-$key'),
                  controller: _fields[key],
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: InputDecoration(
                    labelText: labels[key],
                    helperText: now[key] == null ? null : l10n.coachProfileEditNow(now[key]!),
                    errorText: _errors[key],
                  ),
                ),
              ],
              const SizedBox(height: SaathiSpace.l),
              FilledButton(onPressed: _busy ? null : _save, child: Text(l10n.coachProfileSave)),
            ],
          ),
        ),
      ),
    );
  }
}
