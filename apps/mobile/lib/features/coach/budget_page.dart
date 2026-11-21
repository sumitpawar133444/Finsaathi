import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'coach_widgets.dart';

final _amount = RegExp(r'^\d+(\.\d{1,2})?$');

/// The budget plan (Coach C6): a monthly amount per category, prefilled by the server from the 3-month averages.
/// The user edits the amounts and saves; the server checks the plan against income, fixed costs and goals, and its
/// totals and warning are shown as sent (the app adds nothing up).
class BudgetPage extends ConsumerStatefulWidget {
  const BudgetPage({super.key});

  @override
  ConsumerState<BudgetPage> createState() => _BudgetPageState();
}

class _BudgetPageState extends ConsumerState<BudgetPage> {
  /// The server's plan after the last load or save.
  BudgetPlan? _plan;
  final _fields = <String, TextEditingController>{};
  final _errors = <String, String>{};
  bool _busy = false;

  @override
  void dispose() {
    for (final field in _fields.values) {
      field.dispose();
    }
    super.dispose();
  }

  void _fill(BudgetPlan plan) {
    _plan = plan;
    for (final line in [...plan.categories, ...plan.unplanned]) {
      final text = line.amount == null ? '' : trimDecimal(line.amount);
      (_fields[line.category] ??= TextEditingController()).text = text;
    }
  }

  Future<void> _save() async {
    final l10n = context.l10n;
    final plan = _plan;
    if (plan == null) return;
    final amounts = <String, String>{};
    _errors.clear();
    for (final line in [...plan.categories, ...plan.unplanned]) {
      final text = _fields[line.category]!.text.trim().replaceAll(',', '');
      if (text.isEmpty) continue;
      if (_amount.hasMatch(text)) {
        amounts[line.category] = text;
      } else {
        _errors[line.category] = l10n.coachInvalidAmount;
      }
    }
    if (_errors.isNotEmpty) {
      setState(() {});
      return;
    }
    setState(() => _busy = true);
    try {
      final saved = await ref.read(apiProvider).saveBudget(amounts);
      if (!mounted) return;
      setState(() => _fill(saved));
      showMessage(context, l10n.coachBudgetSaved);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final value = ref.watch(budgetProvider);
    if (_plan == null && value.value != null) _fill(value.value!);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachBudgetTitle)),
      body: AsyncView<BudgetPlan>(
        value: value,
        onRetry: () => ref.invalidate(budgetProvider),
        builder: (_) => _body(context, _plan!),
      ),
    );
  }

  Widget _body(BuildContext context, BudgetPlan plan) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    Widget line(BudgetLine line) => Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(line.nameIn(locale), style: const TextStyle(fontWeight: FontWeight.w700)),
            if (line.average case final average?) Text(l10n.coachBudgetAverage(formatInr(average)), style: muted),
            const SizedBox(height: SaathiSpace.s),
            TextField(
              key: ValueKey('budget-${line.category}'),
              controller: _fields[line.category],
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              decoration: InputDecoration(
                labelText: l10n.coachBudgetAmountLabel,
                errorText: _errors[line.category],
                isDense: true,
              ),
            ),
          ],
        ),
      ),
    );
    final warnings = plan.warnings;
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        Text(l10n.coachBudgetIntro, style: muted),
        if (plan.needs.isNotEmpty) ...[const SizedBox(height: SaathiSpace.m), CoachNeedsCard(needs: plan.needs)],
        const SizedBox(height: SaathiSpace.m),
        for (final category in plan.categories) line(category),
        if (plan.unplanned.isNotEmpty) ...[SectionTitle(l10n.coachBudgetUnplanned), ...plan.unplanned.map(line)],
        SectionTitle(l10n.coachBudgetCheck),
        SaathiCard(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (plan.income case final income?) CoachLine(l10n.coachProfileIncomeMonthly, formatInr(income)),
              if (plan.fixed case final fixed?) CoachLine(l10n.coachProfileFixedTotal, formatInr(fixed)),
              CoachLine(l10n.coachBudgetPlanTotal, formatInr(plan.plan ?? plan.total)),
              if (plan.goalContributions case final goals?) CoachLine(l10n.coachBudgetGoals, formatInr(goals)),
              if (plan.leftOver case final left?)
                CoachLine(
                  l10n.coachBudgetLeftOver,
                  formatInr(left),
                  color: left.startsWith('-') ? SaathiColors.red : null,
                ),
              const SizedBox(height: SaathiSpace.s),
              for (final warning in warnings) _Banner(text: _warningText(context, plan, warning), warn: true),
              if (warnings.isEmpty && plan.fits == true) _Banner(text: l10n.coachBudgetFits, warn: false),
              const SizedBox(height: SaathiSpace.s),
              Text(l10n.coachBudgetTotalsNote, style: muted),
            ],
          ),
        ),
        const SizedBox(height: SaathiSpace.l),
        FilledButton.icon(
          onPressed: _busy ? null : _save,
          icon: const Icon(Icons.save_outlined),
          label: Text(l10n.coachBudgetSave),
        ),
        const SizedBox(height: SaathiSpace.m),
        if (plan.facts.isNotEmpty) CoachSources(facts: plan.facts),
        CoachRulesLine(source: plan.rulesSource, lastVerified: plan.rulesLastVerified),
      ],
    );
  }

  /// The server's warning in the user's language: known codes are worded here with the server's amount, others as
  /// the server sent them.
  String _warningText(BuildContext context, BudgetPlan plan, BudgetWarning warning) {
    final amount = plan.fact(warning.factKey)?.value;
    if (warning.code == 'plan_over_income' && amount is String) {
      return context.l10n.coachBudgetOverIncome(formatInr(amount));
    }
    return warning.text;
  }
}

class _Banner extends StatelessWidget {
  const _Banner({required this.text, required this.warn});

  final String text;
  final bool warn;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(SaathiSpace.m),
    margin: const EdgeInsets.only(bottom: SaathiSpace.s),
    decoration: BoxDecoration(
      color: warn ? SaathiColors.amberWash : SaathiColors.greenWash,
      borderRadius: BorderRadius.circular(SaathiRadius.chip),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(
          warn ? Icons.warning_amber_rounded : Icons.check_circle_outline,
          color: warn ? SaathiColors.amberInk : SaathiColors.greenInk,
        ),
        const SizedBox(width: SaathiSpace.s),
        Expanded(
          child: Text(text, style: TextStyle(color: warn ? SaathiColors.amberInk : SaathiColors.greenInk)),
        ),
      ],
    ),
  );
}
