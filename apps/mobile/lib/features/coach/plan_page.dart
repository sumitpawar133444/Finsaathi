import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'coach_widgets.dart';

final _amount = RegExp(r'^\d+(\.\d{1,2})?$');

/// The changes in a `scenarios` query parameter (a JSON list, as the chat's "plan" action sends them).
List<PlanScenario> planScenariosFromQuery(String? value) {
  if (value == null || value.isEmpty) return const [];
  try {
    final decoded = jsonDecode(value);
    if (decoded is! List) return const [];
    return [
      for (final item in decoded)
        if (item is Map) PlanScenario.fromJson(Map<String, dynamic>.from(item)),
    ];
  } on FormatException {
    return const [];
  }
}

/// The planner's change types, in the order of the chips.
const planTypes = [
  'category_change',
  'fixed_cost_change',
  'income_change',
  'one_off',
  'contribution_change',
  'pause_subscription',
];

String planTypeLabel(AppLocalizations l10n, String type) => switch (type) {
  'category_change' => l10n.coachPlanTypeCategory,
  'fixed_cost_change' => l10n.coachPlanTypeFixed,
  'income_change' => l10n.coachPlanTypeIncome,
  'one_off' => l10n.coachPlanTypeOneOff,
  'contribution_change' => l10n.coachPlanTypeContribution,
  _ => l10n.coachPlanTypePause,
};

IconData planTypeIcon(String type) => switch (type) {
  'category_change' => Icons.content_cut,
  'fixed_cost_change' => Icons.home_work_outlined,
  'income_change' => Icons.payments_outlined,
  'one_off' => Icons.event_outlined,
  'contribution_change' => Icons.savings_outlined,
  _ => Icons.pause_circle_outline,
};

/// A percentage as sent, with its sign: "-30%" or "+10%".
String _signedPct(String pct) => '${pct.startsWith('-') ? pct : '+$pct'}%';

/// How a change reads, from its parameters as sent ([names]: category, goal and subscription names by id).
String describeScenario(BuildContext context, PlanScenario scenario, {Map<String, String> names = const {}}) {
  final l10n = context.l10n;
  final locale = context.localeName;
  String name(String? id, String fallback) => names[id] ?? (id == null ? fallback : id.replaceAll('_', ' '));
  String from(String change) => scenario['from_month'] == null
      ? change
      : l10n.coachPlanDescFrom(change, formatMonth(scenario['from_month']!, locale));
  String change() => switch (scenario) {
    PlanScenario(params: {'delta': final delta}) => signedInr(delta),
    PlanScenario(params: {'pct': final pct}) => _signedPct(pct),
    PlanScenario(params: {'amount': final amount}) => l10n.coachPlanDescNewAmount(formatInr(amount)),
    _ => '',
  };
  return switch (scenario.type) {
    'category_change' => l10n.coachPlanDescChange(
      name(scenario['category'], l10n.coachPlanCategory),
      from(_signedPct(scenario['pct'] ?? '0')),
    ),
    'fixed_cost_change' => l10n.coachPlanDescChange(
      name(scenario['category'] ?? scenario['stream_id'], l10n.coachPlanTypeFixed),
      from(change()),
    ),
    'income_change' => l10n.coachPlanDescChange(l10n.coachPlanDescIncome, from(change())),
    'one_off' => () {
      final text = l10n.coachPlanDescOneOff(
        formatInr(scenario['amount']),
        scenario['month'] == null ? '—' : formatMonth(scenario['month']!, locale),
      );
      return scenario['label'] == null ? text : l10n.coachPlanDescChange(scenario['label']!, text);
    }(),
    'contribution_change' => l10n.coachPlanDescContribution(
      names[scenario['goal_id']] ?? l10n.coachPlanGoal,
      formatInr(scenario['amount']),
    ),
    _ => l10n.coachPlanDescPause(names[scenario['subscription_id']] ?? l10n.coachPlanSubscription),
  };
}

/// One change being built: its parameters only. The amounts are sent as typed; the server does the maths.
class _Draft {
  _Draft(
    this.type, {
    this.category,
    this.pct = -10,
    this.up = true,
    this.byPct = false,
    this.month,
    this.goalId,
    this.subscriptionId,
    String amount = '',
    String label = '',
    this.fixed,
  }) : amount = TextEditingController(text: amount),
       label = TextEditingController(text: label);

  factory _Draft.from(PlanScenario scenario) {
    final delta = scenario['delta'];
    final pct = double.tryParse(scenario['pct'] ?? '');
    final editable = switch (scenario.type) {
      'category_change' => scenario['category'] != null,
      'fixed_cost_change' => scenario['category'] != null && scenario['amount'] == null,
      'income_change' => scenario['amount'] == null,
      _ => planTypes.contains(scenario.type),
    };
    return _Draft(
      scenario.type,
      category: scenario['category'],
      pct: (pct ?? -10).clamp(-50, 50).toDouble(),
      byPct: scenario.type != 'category_change' && pct != null,
      up: !(delta ?? '').startsWith('-'),
      amount: trimDecimal(delta?.replaceFirst('-', '') ?? scenario['amount'] ?? ''),
      month: scenario['from_month'] ?? scenario['month'],
      goalId: scenario['goal_id'],
      subscriptionId: scenario['subscription_id'],
      label: scenario['label'] ?? '',
      fixed: editable ? null : scenario,
    );
  }

  final String type;
  String? category;
  double pct;
  bool up;
  bool byPct;
  String? month;
  String? goalId;
  String? subscriptionId;
  final TextEditingController amount;
  final TextEditingController label;

  /// A change from chat or a saved scenario the builder can't edit (e.g. a new total for a payment): kept as sent.
  final PlanScenario? fixed;

  String get _typed => amount.text.trim().replaceAll(',', '');

  bool get amountOk => _amount.hasMatch(_typed);

  bool get usesAmount => switch (type) {
    'fixed_cost_change' || 'income_change' => !byPct,
    'one_off' || 'contribution_change' => true,
    _ => false,
  };

  /// The change as the API takes it, or null while something is missing.
  PlanScenario? toScenario() {
    if (fixed case final kept?) return kept;
    if (usesAmount && !amountOk) return null;
    final pctText = '${pct.round()}';
    final value = up ? _typed : '-$_typed';
    final change = byPct ? {'pct': pctText} : {'delta': value};
    final from = {'from_month': ?month};
    return switch (type) {
      'category_change' when category != null => PlanScenario(type, {'category': category!, 'pct': pctText, ...from}),
      'fixed_cost_change' when category != null => PlanScenario(type, {'category': category!, ...change, ...from}),
      'income_change' => PlanScenario(type, {...change, ...from}),
      'one_off' when month != null => PlanScenario(type, {
        'amount': _typed,
        'month': month!,
        if (label.text.trim().isNotEmpty) 'label': label.text.trim(),
      }),
      'contribution_change' when goalId != null => PlanScenario(type, {'goal_id': goalId!, 'amount': _typed}),
      'pause_subscription' when subscriptionId != null => PlanScenario(type, {
        'subscription_id': subscriptionId!,
        ...from,
      }),
      _ => null,
    };
  }

  void dispose() {
    amount.dispose();
    label.dispose();
  }
}

/// "What if…" (Coach C7): build changes with chips, sliders and amounts (parameters only), and the server models
/// them: baseline against scenario, side by side, with every goal's finish date and its sources. Changes can be
/// saved by name; a goal behind can ask for the cheapest cuts that bring it back. All of it is modelling, not advice.
class PlanPage extends ConsumerStatefulWidget {
  const PlanPage({super.key, this.scenarios = const [], this.allocateTo, this.goalId});

  /// Filled in from chat: these are modelled straight away.
  final List<PlanScenario> scenarios;
  final String? allocateTo;

  /// A goal to bring back on track straight away.
  final String? goalId;

  @override
  ConsumerState<PlanPage> createState() => _PlanPageState();
}

class _PlanPageState extends ConsumerState<PlanPage> {
  late List<_Draft> _drafts = widget.scenarios.map(_Draft.from).toList();
  late String? _allocateTo = widget.allocateTo;
  PlanSimulation? _result;
  OnTrackPlan? _onTrack;
  bool _busy = false;
  bool _showErrors = false;

  /// Something changed since the last simulation.
  bool _stale = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_drafts.isNotEmpty) _simulate();
      if (widget.goalId case final goal?) _bringBack(goal);
    });
  }

  @override
  void dispose() {
    for (final draft in _drafts) {
      draft.dispose();
    }
    super.dispose();
  }

  void _changed(VoidCallback change) => setState(() {
    change();
    if (_result != null) _stale = true;
  });

  void _load(List<PlanScenario> scenarios, String? allocateTo) {
    final old = _drafts;
    setState(() {
      _drafts = scenarios.map(_Draft.from).toList();
      _allocateTo = allocateTo;
      _showErrors = false;
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      for (final draft in old) {
        draft.dispose();
      }
    });
    _simulate();
  }

  List<PlanScenario>? _scenarios() {
    final scenarios = [for (final draft in _drafts) draft.toScenario()];
    if (scenarios.contains(null)) {
      setState(() => _showErrors = true);
      return null;
    }
    return scenarios.cast<PlanScenario>();
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _simulate() async {
    final scenarios = _scenarios();
    if (scenarios == null || scenarios.isEmpty) return;
    await _run(() async {
      final result = await ref.read(apiProvider).simulatePlan(scenarios, allocateTo: _allocateTo);
      if (mounted) {
        setState(() {
          _result = result;
          _stale = false;
        });
      }
    });
  }

  Future<void> _save() async {
    final l10n = context.l10n;
    final scenarios = _scenarios();
    if (scenarios == null || scenarios.isEmpty) return;
    final name = await promptForText(
      context,
      title: l10n.coachPlanSaveTitle,
      confirmLabel: l10n.coachProfileSave,
      maxLength: 80,
    );
    if (name == null || name.isEmpty || !mounted) return;
    await _run(() async {
      await ref.read(apiProvider).saveScenario(name, scenarios, allocateTo: _allocateTo);
      if (!mounted) return;
      ref.invalidate(savedScenariosProvider);
      showMessage(context, l10n.coachPlanSaved);
    });
  }

  Future<void> _delete(SavedScenario saved) async {
    final l10n = context.l10n;
    final sure = await confirmDialog(
      context,
      message: l10n.coachPlanDeleteConfirm(saved.name),
      confirmLabel: l10n.coachPlanDelete,
    );
    if (!sure || !mounted) return;
    await _run(() async {
      await ref.read(apiProvider).deleteScenario(saved.id);
      if (!mounted) return;
      ref.invalidate(savedScenariosProvider);
      showMessage(context, l10n.coachPlanDeleted);
    });
  }

  Future<void> _bringBack(String goalId) => _run(() async {
    final plan = await ref.read(apiProvider).goalOnTrack(goalId);
    if (mounted) setState(() => _onTrack = plan);
  });

  /// Months a change can start from: the 24 after the profile's date.
  static List<String> _months(String? asOf) {
    final today = asOf == null ? null : DateTime.tryParse(asOf);
    if (today == null) return const [];
    return [
      for (var i = 1; i <= 24; i++)
        () {
          final month = DateTime(today.year, today.month + i);
          return '${month.year}-${'${month.month}'.padLeft(2, '0')}';
        }(),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachPlanTitle)),
      body: AsyncView<MoneyProfile>(
        value: ref.watch(moneyProfileProvider),
        onRetry: () => ref.invalidate(moneyProfileProvider),
        builder: _body,
      ),
    );
  }

  Widget _body(MoneyProfile profile) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final names = {
      for (final category in [...profile.fixed, ...profile.variable]) category.category: category.nameIn(locale),
      for (final goal in profile.goals) goal.id: goal.name,
      for (final sub in ref.watch(subscriptionsProvider).value?.subscriptions ?? const <Subscription>[])
        sub.id: sub.merchant,
    };
    final months = _months(profile.asOf);
    final result = _result;
    final onTrack = _onTrack;
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        Text(l10n.coachPlanIntro, style: muted),
        const SizedBox(height: SaathiSpace.s),
        const Align(alignment: AlignmentDirectional.centerStart, child: ModellingTag()),
        SectionTitle(l10n.coachPlanAdd),
        Wrap(
          spacing: SaathiSpace.s,
          runSpacing: SaathiSpace.xs,
          children: [
            for (final type in planTypes)
              ActionChip(
                avatar: Icon(planTypeIcon(type), size: 18),
                label: Text(planTypeLabel(l10n, type)),
                onPressed: () => _changed(
                  () => _drafts = [
                    ..._drafts,
                    _Draft(type, month: type == 'one_off' && months.isNotEmpty ? months.first : null),
                  ],
                ),
              ),
          ],
        ),
        const SizedBox(height: SaathiSpace.m),
        if (_drafts.isEmpty) Text(l10n.coachPlanEmpty, style: muted),
        for (final (index, draft) in _drafts.indexed) _draftCard(index, draft, profile, months, names),
        const SizedBox(height: SaathiSpace.s),
        Wrap(
          spacing: SaathiSpace.s,
          runSpacing: SaathiSpace.s,
          children: [
            FilledButton.icon(
              onPressed: _busy || _drafts.isEmpty ? null : _simulate,
              icon: const Icon(Icons.play_arrow),
              label: Text(l10n.coachPlanSimulate),
            ),
            OutlinedButton.icon(
              onPressed: _busy || _drafts.isEmpty ? null : _save,
              icon: const Icon(Icons.bookmark_add_outlined),
              label: Text(l10n.coachPlanSave),
            ),
          ],
        ),
        if (_busy)
          const Padding(
            padding: EdgeInsets.only(top: SaathiSpace.s),
            child: LinearProgressIndicator(),
          ),
        if (_stale)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.s),
            child: Text(l10n.coachPlanStale, style: const TextStyle(color: SaathiColors.amberInk)),
          ),
        if (result != null) ..._resultView(result),
        if (onTrack != null) ..._onTrackView(onTrack),
        SectionTitle(l10n.coachPlanSavedTitle),
        AsyncView<List<SavedScenario>>(
          value: ref.watch(savedScenariosProvider),
          onRetry: () => ref.invalidate(savedScenariosProvider),
          builder: (saved) => saved.isEmpty
              ? Text(l10n.coachPlanSavedEmpty, style: muted)
              : Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [for (final item in saved) _savedCard(item, names)],
                ),
        ),
      ],
    );
  }

  Widget _draftCard(int index, _Draft draft, MoneyProfile profile, List<String> months, Map<String, String> names) {
    final l10n = context.l10n;
    final locale = context.localeName;
    Widget dropdown({
      required String label,
      required String? value,
      required Map<String, String> options,
      required ValueChanged<String?> onChanged,
      String? nullLabel,
      bool required = false,
    }) {
      final items = {...options, if (value != null && !options.containsKey(value)) value: names[value] ?? value};
      return InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          isDense: true,
          errorText: _showErrors && required && value == null ? l10n.coachPlanNoChoices : null,
        ),
        child: DropdownButtonHideUnderline(
          child: DropdownButton<String?>(
            key: ValueKey('plan-$index-$label'),
            value: value,
            isDense: true,
            isExpanded: true,
            hint: Text(nullLabel ?? ''),
            items: [
              if (nullLabel != null) DropdownMenuItem<String?>(child: Text(nullLabel, overflow: TextOverflow.ellipsis)),
              for (final MapEntry(:key, value: text) in items.entries)
                DropdownMenuItem<String?>(
                  value: key,
                  child: Text(text, overflow: TextOverflow.ellipsis),
                ),
            ],
            onChanged: (choice) => _changed(() => onChanged(choice)),
          ),
        ),
      );
    }

    Widget fromMonth() => dropdown(
      label: l10n.coachPlanFrom,
      value: draft.month,
      nullLabel: l10n.coachPlanFromNow,
      options: {for (final month in months) month: formatMonth(month, locale)},
      onChanged: (month) => draft.month = month,
    );

    Widget slider() => Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(l10n.coachPlanChangeBy('${draft.pct.round()}')),
        Slider(
          key: ValueKey('plan-$index-pct'),
          value: draft.pct,
          min: -50,
          max: 50,
          divisions: 20,
          label: '${draft.pct.round()}%',
          onChanged: (pct) => _changed(() => draft.pct = pct),
        ),
      ],
    );

    Widget amount(String label) => TextField(
      key: ValueKey('plan-$index-amount'),
      controller: draft.amount,
      keyboardType: const TextInputType.numberWithOptions(decimal: true),
      onChanged: (_) => _changed(() {}),
      decoration: InputDecoration(
        labelText: label,
        isDense: true,
        errorText: _showErrors && !draft.amountOk ? l10n.coachInvalidAmount : null,
      ),
    );

    Widget direction() => Wrap(
      spacing: SaathiSpace.s,
      runSpacing: SaathiSpace.xs,
      children: [
        SegmentedButton<bool>(
          showSelectedIcon: false,
          segments: [
            ButtonSegment(value: true, label: Text(l10n.coachPlanUp)),
            ButtonSegment(value: false, label: Text(l10n.coachPlanDown)),
          ],
          selected: {draft.byPct ? draft.pct >= 0 : draft.up},
          onSelectionChanged: (choice) => _changed(() {
            draft.up = choice.first;
            if (draft.byPct && (draft.pct >= 0) != draft.up) draft.pct = -draft.pct;
          }),
        ),
        SegmentedButton<bool>(
          showSelectedIcon: false,
          segments: [
            ButtonSegment(value: false, label: Text(l10n.coachPlanByAmount)),
            ButtonSegment(value: true, label: Text(l10n.coachPlanByPct)),
          ],
          selected: {draft.byPct},
          onSelectionChanged: (choice) => _changed(() => draft.byPct = choice.first),
        ),
      ],
    );

    const gap = SizedBox(height: SaathiSpace.s);
    final List<Widget> fields = switch (draft.fixed) {
      final PlanScenario kept => [Text(describeScenario(context, kept, names: names))],
      null => switch (draft.type) {
        'category_change' => [
          dropdown(
            label: l10n.coachPlanCategory,
            value: draft.category,
            required: true,
            options: {for (final category in profile.variable) category.category: category.nameIn(locale)},
            onChanged: (category) => draft.category = category,
          ),
          gap,
          slider(),
        ],
        'fixed_cost_change' => [
          dropdown(
            label: l10n.coachPlanCategory,
            value: draft.category,
            required: true,
            options: {for (final category in profile.fixed) category.category: category.nameIn(locale)},
            onChanged: (category) => draft.category = category,
          ),
          gap,
          direction(),
          gap,
          if (draft.byPct) slider() else amount(l10n.coachPlanAmount),
          gap,
          fromMonth(),
        ],
        'income_change' => [
          direction(),
          gap,
          if (draft.byPct) slider() else amount(l10n.coachPlanAmount),
          gap,
          fromMonth(),
        ],
        'one_off' => [
          amount(l10n.coachPlanAmount),
          gap,
          dropdown(
            label: l10n.coachPlanMonth,
            value: draft.month,
            required: true,
            options: {for (final month in months) month: formatMonth(month, locale)},
            onChanged: (month) => draft.month = month,
          ),
          gap,
          TextField(
            key: ValueKey('plan-$index-label'),
            controller: draft.label,
            maxLength: 80,
            decoration: InputDecoration(labelText: l10n.coachPlanLabel, isDense: true),
          ),
        ],
        'contribution_change' => [
          dropdown(
            label: l10n.coachPlanGoal,
            value: draft.goalId,
            required: true,
            options: {for (final goal in profile.goals) goal.id: goal.name},
            onChanged: (goal) => draft.goalId = goal,
          ),
          gap,
          amount(l10n.coachPlanNewContribution),
        ],
        _ => [
          dropdown(
            label: l10n.coachPlanSubscription,
            value: draft.subscriptionId,
            required: true,
            options: {
              for (final sub in ref.watch(subscriptionsProvider).value?.subscriptions ?? const <Subscription>[])
                if (sub.status != 'stopped') sub.id: '${sub.merchant} · ${formatInr(sub.amount)}',
            },
            onChanged: (sub) => draft.subscriptionId = sub,
          ),
          gap,
          fromMonth(),
        ],
      },
    };
    return Padding(
      key: ObjectKey(draft),
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(planTypeIcon(draft.type), color: SaathiColors.cyanDark),
                const SizedBox(width: SaathiSpace.s),
                Expanded(
                  child: Text(planTypeLabel(l10n, draft.type), style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
                IconButton(
                  tooltip: l10n.coachPlanRemove,
                  icon: const Icon(Icons.close),
                  onPressed: () => _changed(() {
                    _drafts = [..._drafts]..removeAt(index);
                    WidgetsBinding.instance.addPostFrameCallback((_) => draft.dispose());
                  }),
                ),
              ],
            ),
            ...fields,
          ],
        ),
      ),
    );
  }

  List<Widget> _resultView(PlanSimulation result) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final summary = result.summary;
    final month = summary.changeMonth ?? summary.firstMonth;
    final thirty = result.thirtyDay;
    String shortfall(PlanShortfall? value) =>
        value == null || !value.isShort ? l10n.coachPlanNone : formatInr(value.amount);
    return [
      SectionTitle(l10n.coachPlanResult),
      _Disclosure(texts: result.disclosure),
      if (result.needs.isNotEmpty) ...[const SizedBox(height: SaathiSpace.s), CoachNeedsCard(needs: result.needs)],
      const SizedBox(height: SaathiSpace.s),
      SaathiCard(
        child: CompareTable(
          rows: [
            if (month != null)
              CompareRow(
                l10n.coachPlanFreeCash(formatMonth(month, locale)),
                formatInr(summary.freeCashChangeMonth.baseline),
                formatInr(summary.freeCashChangeMonth.scenario),
              ),
            CompareRow(
              l10n.coachPlanEmergencyMonths,
              trimDecimal(summary.emergencyMonthsNow.baseline),
              trimDecimal(summary.emergencyMonthsNow.scenario),
            ),
            if (thirty != null)
              CompareRow(
                l10n.coachPlanShortfall,
                shortfall(thirty.baselineShortfall),
                shortfall(thirty.scenarioShortfall),
              ),
          ],
        ),
      ),
      if (result.goals.isNotEmpty) SectionTitle(l10n.coachPlanGoalsTitle),
      for (final goal in result.goals)
        PlanGoalCard(goal: goal, onBringBack: goal.scenario.onTrack == false ? () => _bringBack(goal.goalId) : null),
      if (result.facts.isNotEmpty) CoachSources(facts: result.facts),
    ];
  }

  List<Widget> _onTrackView(OnTrackPlan plan) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return [
      SectionTitle(l10n.coachPlanOnTrackTitle(plan.goalName)),
      _Disclosure(texts: plan.disclosure),
      const SizedBox(height: SaathiSpace.s),
      SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (plan.alreadyOnTrack)
              Text(l10n.coachPlanOnTrackAlready)
            else ...[
              if (plan.neededExtra case final extra?)
                Text(
                  l10n.coachPlanOnTrackNeeded(formatInr(extra)),
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              for (final cut in plan.cuts)
                Padding(
                  padding: const EdgeInsets.only(top: SaathiSpace.s),
                  child: MergeSemantics(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(l10n.coachPlanCut(cut.nameIn(locale), cut.pct)),
                        Text(
                          l10n.coachPlanCutDetail(formatInr(cut.before), formatInr(cut.after), formatInr(cut.saving)),
                          style: muted,
                        ),
                      ],
                    ),
                  ),
                ),
              if (plan.totalSaving case final total?) CoachLine(l10n.coachPlanTotalSaving, formatInr(total)),
              if (!plan.possible)
                Padding(
                  padding: const EdgeInsets.only(top: SaathiSpace.xs),
                  child: Text(l10n.coachPlanOnTrackPartly, style: const TextStyle(color: SaathiColors.amberInk)),
                ),
            ],
          ],
        ),
      ),
      if (plan.result case final goal?) ...[const SizedBox(height: SaathiSpace.s), PlanGoalCard(goal: goal)],
      if (plan.scenarios.isNotEmpty)
        Align(
          alignment: AlignmentDirectional.centerStart,
          child: OutlinedButton.icon(
            onPressed: _busy ? null : () => _load(plan.scenarios, plan.allocateTo),
            icon: const Icon(Icons.tune),
            label: Text(l10n.coachPlanTryThese),
          ),
        ),
      if (plan.facts.isNotEmpty) CoachSources(facts: plan.facts),
    ];
  }

  Widget _savedCard(SavedScenario saved, Map<String, String> names) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(saved.name, style: const TextStyle(fontWeight: FontWeight.w700)),
            for (final scenario in saved.scenarios)
              Text(describeScenario(context, scenario, names: names), style: muted),
            Wrap(
              spacing: SaathiSpace.s,
              children: [
                TextButton.icon(
                  onPressed: _busy ? null : () => _load(saved.scenarios, saved.allocateTo),
                  icon: const Icon(Icons.upload_outlined),
                  label: Text(l10n.coachPlanLoad),
                ),
                TextButton.icon(
                  onPressed: _busy ? null : () => _delete(saved),
                  icon: const Icon(Icons.delete_outline),
                  label: Text(l10n.coachPlanDelete),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// The server's "modelling, not advice" wording in the user's language, under the tag.
class _Disclosure extends StatelessWidget {
  const _Disclosure({required this.texts});

  final Map<String, String> texts;

  @override
  Widget build(BuildContext context) {
    final text = texts[context.localeName] ?? texts['en'];
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const ModellingTag(),
        if (text != null) ...[
          const SizedBox(height: SaathiSpace.xs),
          Text(text, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted)),
        ],
      ],
    );
  }
}

class CompareRow {
  const CompareRow(this.label, this.baseline, this.scenario);

  final String label;
  final String baseline;
  final String scenario;
}

/// Baseline and scenario side by side: a label, then "Now" and "With changes" as the server sent them.
class CompareTable extends StatelessWidget {
  const CompareTable({super.key, required this.rows});

  final List<CompareRow> rows;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    const bold = TextStyle(fontWeight: FontWeight.w700, fontFeatures: SaathiType.tabular);
    Widget cell(String text, {TextStyle? style, TextAlign align = TextAlign.end}) => Padding(
      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs, horizontal: 2),
      child: Text(text, style: style, textAlign: align),
    );
    return Table(
      columnWidths: const {0: FlexColumnWidth(3), 1: FlexColumnWidth(2), 2: FlexColumnWidth(2)},
      defaultVerticalAlignment: TableCellVerticalAlignment.top,
      children: [
        TableRow(
          children: [
            const SizedBox.shrink(),
            cell(l10n.coachPlanBaseline, style: const TextStyle(color: SaathiColors.muted)),
            cell(
              l10n.coachPlanScenario,
              style: const TextStyle(color: SaathiColors.cyanDark, fontWeight: FontWeight.w600),
            ),
          ],
        ),
        for (final row in rows)
          TableRow(
            children: [
              cell(row.label, align: TextAlign.start),
              cell(row.baseline),
              cell(row.scenario, style: bold),
            ],
          ),
      ],
    );
  }
}

/// How far a goal moves, from the server's whole months: "3 months sooner", "21 months later" or "No change".
String goalMove(BuildContext context, int? deltaMonths) {
  final l10n = context.l10n;
  final delta = deltaMonths ?? 0;
  if (delta == 0) return l10n.coachPlanNoChange;
  return delta < 0 ? l10n.coachPlanSooner(-delta) : l10n.coachPlanLater(delta);
}

/// A goal without and with the changes: the required monthly amount and the finish date side by side.
class PlanGoalCard extends StatelessWidget {
  const PlanGoalCard({super.key, required this.goal, this.onBringBack});

  final PlanGoalResult goal;
  final VoidCallback? onBringBack;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final delta = goal.deltaMonths ?? 0;
    String finish(GoalOutcome outcome) =>
        outcome.expectedCompletion == null ? l10n.coachPlanNotReached : formatDay(outcome.expectedCompletion!, locale);
    final (wash, ink) = delta < 0
        ? (SaathiColors.greenWash, SaathiColors.greenInk)
        : delta > 0
        ? (SaathiColors.redWash, SaathiColors.redInk)
        : (SaathiColors.mist, SaathiColors.slate);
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
                const SizedBox(width: SaathiSpace.s),
                Flexible(
                  child: CoachTag(goalMove(context, goal.deltaMonths), color: wash, ink: ink),
                ),
              ],
            ),
            if (goal.targetDate case final date?)
              Text(
                l10n.coachPlanTargetDate(formatDay(date, locale)),
                style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted),
              ),
            if (goal.requiredMonthly case final needed?) CoachLine(l10n.coachProfileGoalNeeded, formatInr(needed)),
            CompareTable(rows: [CompareRow(l10n.coachPlanFinish, finish(goal.baseline), finish(goal.scenario))]),
            if (onBringBack != null)
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: TextButton.icon(
                  onPressed: onBringBack,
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
