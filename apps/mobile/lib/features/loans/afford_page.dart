import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../ds/ds.dart' show Panel, PillTone, StatusPill;
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../goals/goals_page.dart' show GoalSources;
import 'loan_widgets.dart';

/// The consent template whose purpose is affordability checks (config/rules/aa_consents.yaml).
const affordTemplate = 'affordability';

/// "Can I afford it?" (M11, docs/V1_TO_V2_PARITY.md §7): what the user wants to buy in, the server's verdict,
/// scenarios, goal impact and lenders out. Every figure is the server's (core/decision/afford.py), shown as sent
/// with its sources; the app does no money maths (AGENTS rules 1 and 2). Income and spending come from accounts
/// only under the affordability consent; without it, or when the server asks, the user types them.
class AffordPage extends ConsumerStatefulWidget {
  const AffordPage({super.key, this.item, this.price, this.category, this.downPayment});

  final String? item;
  final String? price;
  final String? category;
  final String? downPayment;

  @override
  ConsumerState<AffordPage> createState() => _AffordPageState();
}

class _AffordPageState extends ConsumerState<AffordPage> {
  final _form = GlobalKey<FormState>();
  late final _item = TextEditingController(text: widget.item ?? '');
  late final _price = TextEditingController(text: amountForInput(widget.price));
  late final _down = TextEditingController(text: amountForInput(widget.downPayment));
  final _income = TextEditingController();
  final _expenses = TextEditingController();
  final _emis = TextEditingController();
  final _savings = TextEditingController();

  /// The server said it needs income and spending.
  bool _asked = false;
  AffordResult? _result;
  bool _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    if (_item.text.trim().isNotEmpty && isAmount(cleanAmount(_price.text))) {
      WidgetsBinding.instance.addPostFrameCallback((_) => _check());
    }
  }

  @override
  void dispose() {
    for (final controller in [_item, _price, _down, _income, _expenses, _emis, _savings]) {
      controller.dispose();
    }
    super.dispose();
  }

  /// Null while the consents are loading.
  bool? _hasConsent(AsyncValue<List<Consent>> consents) => consents.value?.any(
    (consent) =>
        consent.status == 'ACTIVE' &&
        (consent.template == affordTemplate || consent.usedBy.contains('affordability_check')),
  );

  bool get _showMoney => _asked || _hasConsent(ref.read(consentsProvider)) == false;

  String? _typed(TextEditingController controller) {
    final text = cleanAmount(controller.text);
    return text.isEmpty ? null : text;
  }

  Future<void> _check() async {
    if (!(_form.currentState?.validate() ?? false)) return;
    FocusScope.of(context).unfocus();
    final money = _showMoney;
    final item = _item.text.trim();
    final request = AffordRequest(
      item: item,
      price: cleanAmount(_price.text),
      category: item == widget.item ? widget.category : null,
      downPayment: _typed(_down),
      monthlyIncome: money ? _typed(_income) : null,
      monthlyExpenses: money ? _typed(_expenses) : null,
      existingEmis: money ? _typed(_emis) : null,
      savings: money ? _typed(_savings) : null,
    );
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await ref.read(apiProvider).afford(request);
      if (!mounted) return;
      setState(() {
        _result = result;
        if (result.needs.isNotEmpty) _asked = true;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String? _required(String? text) => (text ?? '').trim().isEmpty ? context.l10n.loansFieldRequired : null;

  String? _amount(String? text, {required bool required}) {
    final amount = cleanAmount(text ?? '');
    if (amount.isEmpty) return required ? context.l10n.loansFieldRequired : null;
    return isAmount(amount) || (!required && RegExp(r'^0+(\.0{1,2})?$').hasMatch(amount))
        ? null
        : context.l10n.loansAmountFormat;
  }

  Widget _field(
    TextEditingController controller,
    String label, {
    bool required = false,
    bool amount = true,
    String? hint,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: SaathiSpace.m),
    child: TextFormField(
      controller: controller,
      keyboardType: amount ? const TextInputType.numberWithOptions(decimal: true) : TextInputType.text,
      textInputAction: TextInputAction.next,
      maxLength: amount ? null : 60,
      decoration: InputDecoration(labelText: label, hintText: hint, counterText: amount ? null : ''),
      validator: amount ? (text) => _amount(text, required: required) : _required,
    ),
  );

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final hasConsent = _hasConsent(ref.watch(consentsProvider));
    final showMoney = _asked || hasConsent == false;
    final result = _result;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.affordTitle)),
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            Text(l10n.affordIntro, style: const TextStyle(color: SaathiColors.muted)),
            const SizedBox(height: SaathiSpace.l),
            _field(_item, l10n.affordItem, amount: false, hint: l10n.affordItemHint),
            _field(_price, l10n.affordPrice, required: true),
            _field(_down, l10n.affordDownPayment),
            if (showMoney)
              Panel(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Text(l10n.affordMoneyTitle, style: const TextStyle(fontWeight: FontWeight.w700)),
                    const SizedBox(height: SaathiSpace.xs),
                    Text(l10n.affordMoneyBody, style: const TextStyle(color: SaathiColors.muted)),
                    const SizedBox(height: SaathiSpace.m),
                    _field(_income, l10n.affordIncome, required: true),
                    _field(_expenses, l10n.affordExpenses, required: true),
                    _field(_emis, l10n.affordEmis),
                    _field(_savings, l10n.affordSavings),
                  ],
                ),
              ),
            if (hasConsent == false) ...[const SizedBox(height: SaathiSpace.m), const UseBankDataCard()],
            const SizedBox(height: SaathiSpace.l),
            FilledButton.icon(
              onPressed: _loading ? null : _check,
              icon: const Icon(Icons.fact_check_outlined),
              label: Text(l10n.affordCheck),
            ),
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(SaathiSpace.xl),
                child: Center(child: CircularProgressIndicator()),
              ),
            if (_error case final error? when !_loading)
              ErrorPanel(message: messageFor(context, error), onRetry: _check),
            if (result != null && !_loading) ...[
              const SizedBox(height: SaathiSpace.l),
              if (result.verdict == null) const _NeedsNote() else AffordResultView(result: result),
            ],
          ],
        ),
      ),
    );
  }
}

class _NeedsNote extends StatelessWidget {
  const _NeedsNote();

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Semantics(
      liveRegion: true,
      child: Panel(
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Icon(Icons.edit_note, color: SaathiColors.cyanDark),
            const SizedBox(width: SaathiSpace.s),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.affordNeedsTitle, style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text(l10n.affordNeedsBody),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Offered when there is no affordability consent: link the bank for this check instead of typing.
class UseBankDataCard extends StatelessWidget {
  const UseBankDataCard({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Panel(
      onTap: () => context.go(Uri(path: '/more/consents', queryParameters: {'template': affordTemplate}).toString()),
      child: Row(
        children: [
          const Icon(Icons.account_balance_outlined, color: SaathiColors.cyanDark),
          const SizedBox(width: SaathiSpace.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(l10n.affordUseBankTitle, style: const TextStyle(fontWeight: FontWeight.w700)),
                Text(l10n.affordUseBankBody, style: const TextStyle(color: SaathiColors.muted)),
              ],
            ),
          ),
          const Icon(Icons.chevron_right),
        ],
      ),
    );
  }
}

/// The verdict, the recommended scenario, every scenario, the goal impact, the lenders for the loan shown, where the
/// figures come from and the disclaimer.
class AffordResultView extends StatelessWidget {
  const AffordResultView({super.key, required this.result});

  final AffordResult result;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final recommended = result.recommendedScenario;
    final impact = result.goalImpact;
    final first = result.quotes.firstOrNull;
    final waitLimit = result.waitLimitMonths;
    Widget gap(Widget child) => Padding(
      padding: const EdgeInsets.only(top: SaathiSpace.m),
      child: child,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        VerdictBanner(verdict: result.verdict, recommended: recommended, dataSource: result.dataSource),
        if (impact != null) gap(GoalImpactLine(impact: impact)),
        if (recommended != null) ...[
          SectionTitle(l10n.affordRecommended),
          ScenarioCard(scenario: recommended, highlighted: true, waitLimitMonths: waitLimit),
        ],
        SectionTitle(l10n.affordScenarios),
        for (final (index, scenario) in result.scenarios.indexed)
          index == 0
              ? ScenarioCard(scenario: scenario, waitLimitMonths: waitLimit)
              : gap(ScenarioCard(scenario: scenario, waitLimitMonths: waitLimit)),
        if (first != null) ...[
          SectionTitle(l10n.loansTopLenders),
          for (final (index, quote) in result.quotes.indexed)
            index == 0 ? QuoteCard(quote: quote) : gap(QuoteCard(quote: quote)),
          gap(
            OutlinedButton.icon(
              onPressed: () => unawaited(
                context.push(
                  Uri(
                    path: '/loans',
                    queryParameters: {
                      'category': first.category ?? result.category,
                      'amount': ?first.principal,
                      if (first.tenureMonths case final months?) 'tenure_months': '$months',
                    },
                  ).toString(),
                ),
              ),
              icon: const Icon(Icons.compare_arrows),
              label: Text(l10n.loansCompareAll),
            ),
          ),
        ],
        if (result.facts.isNotEmpty) gap(GoalSources(facts: result.facts)),
        gap(LoanDisclaimer(result.disclaimer)),
      ],
    );
  }
}

String verdictTitle(AppLocalizations l10n, String? verdict) => switch (verdict) {
  'yes' => l10n.affordVerdictYes,
  'yes_with_plan' => l10n.affordVerdictPlan,
  _ => l10n.affordVerdictNotNow,
};

String verdictReason(AppLocalizations l10n, String? verdict, AffordScenario? recommended) => switch (verdict) {
  'yes' => l10n.affordWhyYes,
  'yes_with_plan' when recommended?.kind == 'wait' && recommended?.waitMonths != null => l10n.affordWhyWait(
    recommended!.waitMonths!,
  ),
  'yes_with_plan' => l10n.affordWhyLoan,
  _ => l10n.affordWhyNotNow,
};

String? dataSourceLabel(AppLocalizations l10n, String? source) => switch (source) {
  'accounts' => l10n.affordSourceAccounts,
  'you_entered' => l10n.affordSourceEntered,
  'mixed' => l10n.affordSourceMixed,
  _ => null,
};

/// Yes / Yes, with a plan / Not now, why, and where the money figures came from.
class VerdictBanner extends StatelessWidget {
  const VerdictBanner({super.key, required this.verdict, this.recommended, this.dataSource});

  final String? verdict;
  final AffordScenario? recommended;
  final String? dataSource;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final (wash, ink, icon) = switch (verdict) {
      'yes' => (SaathiColors.greenWash, SaathiColors.greenInk, Icons.check_circle_outline),
      'yes_with_plan' => (SaathiColors.cyanWash, SaathiColors.cyanInk, Icons.event_note_outlined),
      _ => (SaathiColors.amberWash, SaathiColors.amberInk, Icons.pause_circle_outline),
    };
    final source = dataSourceLabel(l10n, dataSource);
    return Semantics(
      liveRegion: true,
      child: DecoratedBox(
        decoration: BoxDecoration(color: wash, borderRadius: BorderRadius.circular(SaathiRadius.panel)),
        child: Padding(
          padding: const EdgeInsets.all(SaathiSpace.l),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, color: ink, size: 28),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      verdictTitle(l10n, verdict),
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(color: ink, fontSize: 18),
                    ),
                    const SizedBox(height: SaathiSpace.xs),
                    Text(verdictReason(l10n, verdict, recommended), style: const TextStyle(color: SaathiColors.ink)),
                    if (source != null) ...[
                      const SizedBox(height: SaathiSpace.s),
                      Text(
                        source,
                        style: TextStyle(color: ink, fontWeight: FontWeight.w600),
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

String scenarioTitle(AppLocalizations l10n, AffordScenario scenario) {
  if (scenario.kind == 'cash') return l10n.affordScenarioCash;
  if (scenario.kind == 'wait') return l10n.affordScenarioWait;
  final share = RegExp(r'^loan_(\d+)_down$').firstMatch(scenario.id)?.group(1);
  return switch (scenario.id) {
    'loan_0_down' => l10n.affordScenarioLoanNoDown,
    'loan_your_down_payment' => l10n.affordScenarioLoanYourDown,
    'loan_min_down_payment' => l10n.affordScenarioLoanMinDown,
    _ when share != null => l10n.affordScenarioLoanDown(share),
    _ => l10n.affordScenarioLoan,
  };
}

Widget scenarioStatusPill(AppLocalizations l10n, String status) => switch (status) {
  'comfortable' => StatusPill(l10n.affordStatusComfortable, tone: PillTone.green),
  'manageable' => StatusPill(l10n.affordStatusManageable, tone: PillTone.cyan),
  'high_stress' => StatusPill(l10n.affordStatusHighStress, tone: PillTone.amber),
  _ => StatusPill(l10n.affordStatusNotPossible, tone: PillTone.red),
};

/// Why a scenario is not comfortable. [waitLimitMonths] is the server's `wait_long_months` fact, said in whole years
/// when it is a whole number of years.
String? scenarioReason(AppLocalizations l10n, String? reason, {int? waitLimitMonths}) => switch (reason) {
  'needs_buffer' => l10n.affordReasonNeedsBuffer,
  'short_of_savings' => l10n.affordReasonShortOfSavings,
  'down_payment_above_spare' => l10n.affordReasonDownPaymentAboveSpare,
  'fails_emi_check' => l10n.affordReasonFailsEmiCheck,
  'no_lender' => l10n.affordReasonNoLender,
  'no_free_cash' => l10n.affordReasonNoFreeCash,
  'long_wait' => l10n.affordReasonLongWait,
  'wait_too_long' => switch (waitLimitMonths) {
    final months? when months > 0 && months % 12 == 0 => l10n.affordReasonWaitTooLongYears(months ~/ 12),
    final months? when months > 0 => l10n.affordReasonWaitTooLongMonths(months),
    _ => l10n.affordReasonWaitTooLong,
  },
  _ => null,
};

/// One way to pay: its status, why, and its figures exactly as the server sent them.
class ScenarioCard extends StatelessWidget {
  const ScenarioCard({super.key, required this.scenario, this.highlighted = false, this.waitLimitMonths});

  final AffordScenario scenario;
  final bool highlighted;

  /// The longest wait Saathi plans for, from the result's `wait_long_months` fact.
  final int? waitLimitMonths;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final reason = scenarioReason(l10n, scenario.reason, waitLimitMonths: waitLimitMonths);
    final lender = scenario.lender;
    Color? signed(String? amount) => (amount ?? '').startsWith('-') ? SaathiColors.red : null;
    final lines = <Widget>[
      if (scenario.kind == 'cash') ...[
        if (scenario.upfront case final upfront?)
          LoanLine(label: l10n.affordPaidFromSavings, value: formatInr(upfront)),
        if (scenario.savingsAfter case final after?)
          LoanLine(label: l10n.affordSavingsAfter, value: formatInr(after), color: signed(after)),
      ],
      if (scenario.kind == 'wait') ...[
        if (scenario.waitMonths case final months?) LoanLine(label: l10n.affordWaitMonths, value: '$months'),
        if (scenario.monthlySaving case final saving?)
          LoanLine(label: l10n.affordMonthlySaving, value: formatInr(saving)),
      ],
      if (scenario.kind == 'loan') ...[
        if (scenario.downPayment case final down?) LoanLine(label: l10n.affordDownPaymentLine, value: formatInr(down)),
        if (scenario.principal case final principal?)
          LoanLine(label: l10n.affordLoanAmount, value: formatInr(principal)),
        if (scenario.emiMin != null || scenario.emiMax != null)
          LoanLine(label: l10n.loansEmi, value: moneyRange(l10n, scenario.emiMin, scenario.emiMax)),
        if (scenario.totalCostMin != null || scenario.totalCostMax != null)
          LoanLine(label: l10n.loansTotalCost, value: moneyRange(l10n, scenario.totalCostMin, scenario.totalCostMax)),
        if (scenario.emiToIncome case final ratio?)
          LoanLine(label: l10n.affordEmiToIncome, value: formatRatioPct(ratio)),
        if (scenario.savingsAfter case final after?)
          LoanLine(label: l10n.affordSavingsAfter, value: formatInr(after), color: signed(after)),
        if (lender != null)
          LoanLine(
            label: l10n.affordLender,
            value: '${lender.lenderName}\n${rateText(l10n, lender.rateMin, lender.rateMax)}',
          ),
      ],
    ];
    final body = Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Wrap(
          spacing: SaathiSpace.s,
          runSpacing: SaathiSpace.xs,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text(scenarioTitle(l10n, scenario), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16)),
            scenarioStatusPill(l10n, scenario.status),
          ],
        ),
        if (reason != null) ...[
          const SizedBox(height: SaathiSpace.xs),
          Text(reason, style: const TextStyle(color: SaathiColors.slate)),
        ],
        if (lines.isNotEmpty) const SizedBox(height: SaathiSpace.s),
        ...lines,
      ],
    );
    if (!highlighted) return Panel(child: body);
    return DecoratedBox(
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(SaathiRadius.panel),
        border: Border.all(color: SaathiColors.cyanInk, width: 2),
      ),
      child: Panel(child: body),
    );
  }
}

/// What the plan does to the user's top goal, from the server's goal_impact.
class GoalImpactLine extends StatelessWidget {
  const GoalImpactLine({super.key, required this.impact});

  final GoalImpact impact;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final delayed = impact.affected && impact.delayMonths > 0;
    final finish = impact.finishAfter;
    final text = !delayed
        ? l10n.affordGoalOk(impact.goalName)
        : finish == null
        ? l10n.affordGoalDelayed(impact.goalName, impact.delayMonths)
        : l10n.affordGoalDelayedUntil(impact.goalName, impact.delayMonths, formatDay(finish, context.localeName));
    return Panel(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            delayed ? Icons.schedule : Icons.flag_outlined,
            color: delayed ? SaathiColors.amberInk : SaathiColors.greenInk,
          ),
          const SizedBox(width: SaathiSpace.s),
          Expanded(child: Text(text)),
        ],
      ),
    );
  }
}
