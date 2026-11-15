import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'goals_page.dart';

/// The add form (filled in from [draft] when given), or the edit form for [goal]. Once saved it shows the
/// server's figures for the goal.
Future<void> showGoalForm(BuildContext context, {Goal? goal, GoalDraft? draft}) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  useRootNavigator: true,
  showDragHandle: true,
  builder: (_) => GoalFormSheet(goal: goal, draft: draft),
);

final _isoDay = RegExp(r'^\d{4}-\d{2}-\d{2}$');
final _amountPattern = RegExp(r'^\d+(\.\d{1,2})?$');

/// "150000.00" as "150000" for editing: the server's digits, without the trailing zero paise.
String _forInput(String? amount) => amount == null ? '' : amount.replaceFirst(RegExp(r'\.0*$'), '');

/// What the user typed, without grouping commas, spaces or a rupee sign.
String _clean(String text) => text.replaceAll(RegExp(r'[\s,₹]'), '');

class GoalFormSheet extends ConsumerStatefulWidget {
  const GoalFormSheet({super.key, this.goal, this.draft});

  final Goal? goal;
  final GoalDraft? draft;

  @override
  ConsumerState<GoalFormSheet> createState() => _GoalFormSheetState();
}

class _GoalFormSheetState extends ConsumerState<GoalFormSheet> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _name;
  late final TextEditingController _target;
  late final TextEditingController _current;
  late final TextEditingController _monthly;
  String? _type;
  String? _targetDate;
  late String _priority;
  late final Json _before;
  bool _typeMissing = false;
  bool _busy = false;

  /// The server's reason the goal was not saved (a 422 message), shown above the button.
  String? _error;
  Goal? _saved;

  @override
  void initState() {
    super.initState();
    final goal = widget.goal;
    final draft = widget.draft;
    _name = TextEditingController(text: goal?.name ?? draft?.name ?? '');
    _target = TextEditingController(text: _forInput(goal?.targetAmount ?? draft?.targetAmount));
    _current = TextEditingController(text: _forInput(goal?.currentSavings ?? draft?.currentSavings));
    _monthly = TextEditingController(text: _forInput(goal?.monthlyContribution));
    final type = goal?.type ?? draft?.type;
    _type = goalTypes.contains(type) ? type : null;
    final date = goal?.targetDate ?? draft?.targetDate;
    _targetDate = date != null && _isoDay.hasMatch(date) ? date : null;
    _priority = goal?.priority ?? 'medium';
    _before = _values();
  }

  @override
  void dispose() {
    _name.dispose();
    _target.dispose();
    _current.dispose();
    _monthly.dispose();
    super.dispose();
  }

  /// The form as the API takes it; empty optional fields are null.
  Json _values() {
    String? optional(TextEditingController field) => _clean(field.text).isEmpty ? null : _clean(field.text);
    return {
      'name': _name.text.trim(),
      'type': _type,
      'target_amount': _clean(_target.text),
      'target_date': _targetDate,
      'current_savings': optional(_current),
      'monthly_contribution': optional(_monthly),
      'priority': _priority,
    };
  }

  String? _required(String? text) => (text ?? '').trim().isEmpty ? context.l10n.goalsFieldRequired : null;

  String? _requiredAmount(String? text) => _required(text) ?? _optionalAmount(text);

  String? _optionalAmount(String? text) {
    final amount = _clean(text ?? '');
    return amount.isEmpty || _amountPattern.hasMatch(amount) ? null : context.l10n.goalsAmountFormat;
  }

  Future<void> _pickMonth() async {
    final picked = await showMonthPicker(context, now: ref.read(clockProvider)(), initial: _targetDate);
    if (picked != null && mounted) setState(() => _targetDate = picked);
  }

  Future<void> _save() async {
    final valid = _form.currentState!.validate();
    setState(() => _typeMissing = _type == null);
    if (!valid || _type == null) return;
    final api = ref.read(apiProvider);
    final goal = widget.goal;
    final values = _values();
    final Json? changes;
    if (goal == null) {
      changes = null;
    } else {
      changes = {
        for (final MapEntry(:key, :value) in values.entries)
          if (value != _before[key]) key: value,
      };
      // The server keeps a saved amount; clearing the field means nothing saved yet.
      if (changes.containsKey('current_savings') && changes['current_savings'] == null) {
        changes['current_savings'] = '0';
      }
      if (changes.isEmpty) {
        Navigator.of(context).pop();
        return;
      }
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final saved = goal == null
          ? await api.createGoal({for (final MapEntry(:key, :value) in values.entries) key: ?value})
          : await api.updateGoal(goal.id, changes!);
      if (!mounted) return;
      ref.invalidate(goalsProvider);
      setState(() => _saved = saved);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final saved = _saved;
    return Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.viewInsetsOf(context).bottom),
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(SaathiSpace.side, 0, SaathiSpace.side, SaathiSpace.xl),
        child: saved == null ? _formView(context) : _savedView(context, saved),
      ),
    );
  }

  Widget _formView(BuildContext context) {
    final l10n = context.l10n;
    final heading = Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700);
    const amountKeyboard = TextInputType.numberWithOptions(decimal: true);
    return Form(
      key: _form,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            header: true,
            child: Text(
              widget.goal == null ? l10n.goalsNewTitle : l10n.goalsEditTitle,
              style: Theme.of(context).textTheme.titleLarge,
            ),
          ),
          const SizedBox(height: SaathiSpace.l),
          TextFormField(
            controller: _name,
            maxLength: 60,
            textCapitalization: TextCapitalization.sentences,
            decoration: InputDecoration(labelText: l10n.goalsName),
            validator: _required,
          ),
          const SizedBox(height: SaathiSpace.s),
          Text(l10n.goalsType, style: heading),
          const SizedBox(height: SaathiSpace.s),
          Wrap(
            spacing: SaathiSpace.s,
            runSpacing: SaathiSpace.s,
            children: [
              for (final type in goalTypes)
                ChoiceChip(
                  avatar: Icon(goalTypeIcon(type), size: 18),
                  showCheckmark: false,
                  label: Text(goalTypeLabel(l10n, type)),
                  selected: _type == type,
                  onSelected: (_) => setState(() {
                    _type = type;
                    _typeMissing = false;
                  }),
                ),
            ],
          ),
          if (_typeMissing)
            Padding(
              padding: const EdgeInsets.only(top: SaathiSpace.xs),
              child: Text(l10n.goalsChooseType, style: const TextStyle(color: SaathiColors.redInk)),
            ),
          const SizedBox(height: SaathiSpace.l),
          TextFormField(
            controller: _target,
            keyboardType: amountKeyboard,
            decoration: InputDecoration(labelText: l10n.goalsTargetAmount),
            validator: _requiredAmount,
          ),
          const SizedBox(height: SaathiSpace.m),
          TextFormField(
            controller: _current,
            keyboardType: amountKeyboard,
            decoration: InputDecoration(labelText: l10n.goalsCurrentSavings),
            validator: _optionalAmount,
          ),
          const SizedBox(height: SaathiSpace.m),
          TextFormField(
            controller: _monthly,
            keyboardType: amountKeyboard,
            decoration: InputDecoration(labelText: l10n.goalsMonthlyContribution),
            validator: _optionalAmount,
          ),
          const SizedBox(height: SaathiSpace.m),
          _MonthField(value: _targetDate, onPick: _pickMonth, onClear: () => setState(() => _targetDate = null)),
          const SizedBox(height: SaathiSpace.l),
          Text(l10n.goalsPriority, style: heading),
          const SizedBox(height: SaathiSpace.s),
          Wrap(
            spacing: SaathiSpace.s,
            runSpacing: SaathiSpace.s,
            children: [
              for (final priority in goalPriorities)
                ChoiceChip(
                  label: Text(goalPriorityLabel(l10n, priority)),
                  selected: _priority == priority,
                  onSelected: (_) => setState(() => _priority = priority),
                ),
            ],
          ),
          if (_error case final error?) ...[const SizedBox(height: SaathiSpace.l), _InlineError(message: error)],
          const SizedBox(height: SaathiSpace.l),
          FilledButton(
            onPressed: _busy ? null : _save,
            child: _busy
                ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                : Text(l10n.goalsSave),
          ),
        ],
      ),
    );
  }

  Widget _savedView(BuildContext context, Goal saved) {
    final l10n = context.l10n;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            const Icon(Icons.check_circle, color: SaathiColors.green),
            const SizedBox(width: SaathiSpace.s),
            Expanded(
              child: Semantics(
                header: true,
                liveRegion: true,
                child: Text(l10n.goalsSavedTitle, style: Theme.of(context).textTheme.titleLarge),
              ),
            ),
          ],
        ),
        const SizedBox(height: SaathiSpace.xs),
        Text(l10n.goalsSavedBody, style: const TextStyle(color: SaathiColors.muted)),
        const SizedBox(height: SaathiSpace.l),
        Text(saved.name, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
        const SizedBox(height: SaathiSpace.s),
        GoalFigures(goal: saved),
        const SizedBox(height: SaathiSpace.l),
        FilledButton(onPressed: () => Navigator.of(context).pop(), child: Text(l10n.goalsDone)),
      ],
    );
  }
}

class _MonthField extends StatelessWidget {
  const _MonthField({required this.value, required this.onPick, required this.onClear});

  /// The last day of the chosen month, "2028-12-31".
  final String? value;
  final VoidCallback onPick;
  final VoidCallback onClear;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final month = value;
    return Semantics(
      button: true,
      child: InkWell(
        onTap: onPick,
        borderRadius: BorderRadius.circular(SaathiRadius.input),
        child: InputDecorator(
          decoration: InputDecoration(
            labelText: l10n.goalsTargetMonthOptional,
            suffixIcon: month == null
                ? const Icon(Icons.calendar_month_outlined)
                : IconButton(tooltip: l10n.goalsClearMonth, icon: const Icon(Icons.close), onPressed: onClear),
          ),
          child: Text(month == null ? l10n.goalsNoTargetMonth : formatMonth(month.substring(0, 7), context.localeName)),
        ),
      ),
    );
  }
}

class _InlineError extends StatelessWidget {
  const _InlineError({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: DecoratedBox(
      decoration: BoxDecoration(color: SaathiColors.redWash, borderRadius: BorderRadius.circular(SaathiRadius.tile)),
      child: Padding(
        padding: const EdgeInsets.all(SaathiSpace.m),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.error_outline, size: 20, color: SaathiColors.redInk),
            const SizedBox(width: SaathiSpace.s),
            Expanded(
              child: Text(message, style: const TextStyle(color: SaathiColors.redInk)),
            ),
          ],
        ),
      ),
    ),
  );
}

/// How far ahead the month picker goes.
const _yearsAhead = 50;

/// Asks for a month and year from this month on; returns that month's last day ("2028-12-31"), which the server
/// takes as the target date, or null when cancelled. The server checks the date is after today.
Future<String?> showMonthPicker(BuildContext context, {required DateTime now, String? initial}) {
  final selected = initial == null ? null : parseDay(initial);
  var year = math.max(selected?.year ?? now.year, now.year);
  return showDialog<String>(
    context: context,
    builder: (context) => StatefulBuilder(
      builder: (context, setState) {
        final l10n = context.l10n;
        final locale = context.localeName;
        return AlertDialog(
          title: Text(l10n.goalsPickMonth),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Row(
                  children: [
                    IconButton(
                      tooltip: l10n.goalsPreviousYear,
                      icon: const Icon(Icons.chevron_left),
                      onPressed: year > now.year ? () => setState(() => year--) : null,
                    ),
                    Expanded(
                      child: Text(
                        '$year',
                        textAlign: TextAlign.center,
                        style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                      ),
                    ),
                    IconButton(
                      tooltip: l10n.goalsNextYear,
                      icon: const Icon(Icons.chevron_right),
                      onPressed: year < now.year + _yearsAhead ? () => setState(() => year++) : null,
                    ),
                  ],
                ),
                const SizedBox(height: SaathiSpace.s),
                Wrap(
                  alignment: WrapAlignment.center,
                  spacing: SaathiSpace.s,
                  runSpacing: SaathiSpace.s,
                  children: [
                    for (var month = 1; month <= 12; month++)
                      ChoiceChip(
                        showCheckmark: false,
                        label: Text(DateFormat.MMM(locale).format(DateTime(year, month))),
                        selected: selected?.year == year && selected?.month == month,
                        onSelected: year == now.year && month < now.month
                            ? null
                            : (_) => Navigator.of(context).pop(_lastDayOf(year, month)),
                      ),
                  ],
                ),
              ],
            ),
          ),
          actions: [TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(l10n.cancel))],
        );
      },
    ),
  );
}

/// ISO digits whatever the app's language (Marathi formats would use Devanagari digits).
String _lastDayOf(int year, int month) {
  final last = DateTime(year, month + 1, 0);
  String two(int value) => value.toString().padLeft(2, '0');
  return '${last.year.toString().padLeft(4, '0')}-${two(last.month)}-${two(last.day)}';
}
