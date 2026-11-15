import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../ds/ds.dart' show Panel;
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'loan_widgets.dart';

/// The honest loan comparison (M11, docs/V1_TO_V2_PARITY.md §7): every lender's product for the loan, in the
/// server's order (worst-case total cost, never commission). The app shows the server's figures as sent and never
/// re-sorts them (AGENTS rules 1 to 3). Opened from Home, More, "Can I afford it?" and chat, optionally filled in
/// with a category, an amount and a loan length; with an amount it compares straight away.
class LoansPage extends ConsumerStatefulWidget {
  const LoansPage({super.key, this.category, this.amount, this.tenureMonths});

  final String? category;
  final String? amount;
  final int? tenureMonths;

  @override
  ConsumerState<LoansPage> createState() => _LoansPageState();
}

class _LoansPageState extends ConsumerState<LoansPage> {
  final _form = GlobalKey<FormState>();
  late String _category = loanCategories.contains(widget.category) ? widget.category! : 'personal';
  late final _amount = TextEditingController(text: amountForInput(widget.amount));

  /// Whole years read better than months ("5 years"); anything else stays in months.
  late bool _years = (widget.tenureMonths ?? 0) > 0 && widget.tenureMonths! % 12 == 0;
  late final _tenure = TextEditingController(
    text: widget.tenureMonths == null ? '' : '${_years ? widget.tenureMonths! ~/ 12 : widget.tenureMonths}',
  );
  LoanComparison? _result;
  bool _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    if (isAmount(cleanAmount(_amount.text))) WidgetsBinding.instance.addPostFrameCallback((_) => _compare());
  }

  @override
  void dispose() {
    _amount.dispose();
    _tenure.dispose();
    super.dispose();
  }

  int? get _tenureMonths {
    final value = int.tryParse(_tenure.text.trim());
    if (value == null) return null;
    return _years ? value * 12 : value;
  }

  Future<void> _compare() async {
    if (!(_form.currentState?.validate() ?? false)) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await ref
          .read(apiProvider)
          .compareLoans(_category, cleanAmount(_amount.text), tenureMonths: _tenureMonths);
      if (mounted) setState(() => _result = result);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String? _validateAmount(String? text) {
    final l10n = context.l10n;
    final amount = cleanAmount(text ?? '');
    if (amount.isEmpty) return l10n.loansFieldRequired;
    return isAmount(amount) ? null : l10n.loansAmountFormat;
  }

  String? _validateTenure(String? text, LenderCatalogue? catalogue) {
    final l10n = context.l10n;
    final raw = (text ?? '').trim();
    if (raw.isEmpty) return null;
    final value = int.tryParse(raw);
    if (value == null || value <= 0) return l10n.loansWholeNumber;
    final months = _years ? value * 12 : value;
    final min = catalogue?.tenureMonthsMin;
    final max = catalogue?.tenureMonthsMax;
    if (min != null && max != null && (months < min || months > max)) return l10n.loansTenureRange(min, max);
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final catalogue = ref.watch(lendersProvider).value;
    final usual = catalogue?.defaultTenureMonths[_category];
    return Scaffold(
      appBar: AppBar(title: Text(l10n.loansTitle)),
      body: Form(
        key: _form,
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            Text(l10n.loansIntro, style: const TextStyle(color: SaathiColors.muted)),
            const SizedBox(height: SaathiSpace.l),
            Text(l10n.loansCategory, style: const TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: SaathiSpace.s),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.s,
              children: [
                for (final category in loanCategories)
                  ChoiceChip(
                    label: Text(loanCategoryLabel(l10n, category)),
                    selected: _category == category,
                    onSelected: _loading
                        ? null
                        : (_) => setState(() {
                            _category = category;
                            _result = null;
                            _error = null;
                          }),
                  ),
              ],
            ),
            const SizedBox(height: SaathiSpace.l),
            TextFormField(
              controller: _amount,
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              textInputAction: TextInputAction.next,
              decoration: InputDecoration(labelText: l10n.loansAmount),
              validator: _validateAmount,
            ),
            const SizedBox(height: SaathiSpace.l),
            Text(l10n.loansTenure, style: const TextStyle(fontWeight: FontWeight.w600)),
            const SizedBox(height: SaathiSpace.s),
            SegmentedButton<bool>(
              segments: [
                ButtonSegment(value: false, label: Text(l10n.loansMonths)),
                ButtonSegment(value: true, label: Text(l10n.loansYears)),
              ],
              selected: {_years},
              showSelectedIcon: false,
              onSelectionChanged: (choice) => setState(() => _years = choice.single),
            ),
            const SizedBox(height: SaathiSpace.s),
            TextFormField(
              controller: _tenure,
              keyboardType: TextInputType.number,
              textInputAction: TextInputAction.done,
              onFieldSubmitted: (_) => _compare(),
              decoration: InputDecoration(
                labelText: _years ? l10n.loansYears : l10n.loansMonths,
                helperText: usual == null ? l10n.loansTenureDefault : l10n.loansTenureUsual(usual),
                helperMaxLines: 2,
              ),
              validator: (text) => _validateTenure(text, catalogue),
            ),
            const SizedBox(height: SaathiSpace.l),
            FilledButton.icon(
              onPressed: _loading ? null : _compare,
              icon: const Icon(Icons.compare_arrows),
              label: Text(l10n.loansCompare),
            ),
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(SaathiSpace.xl),
                child: Center(child: CircularProgressIndicator()),
              ),
            if (_error case final error? when !_loading)
              ErrorPanel(message: messageFor(context, error), onRetry: _compare),
            if (_result case final result? when !_loading) ..._results(context, result),
          ],
        ),
      ),
    );
  }

  List<Widget> _results(BuildContext context, LoanComparison result) {
    final l10n = context.l10n;
    final eligible = result.quotes.where((quote) => quote.eligible).toList();
    final ineligible = result.quotes.where((quote) => !quote.eligible).toList();
    Widget card(LenderQuote quote) => Padding(
      padding: const EdgeInsets.only(top: SaathiSpace.m),
      child: QuoteCard(quote: quote),
    );
    return [
      SectionTitle(l10n.loansResultsFor(formatInr(result.amount), result.tenureMonths)),
      RankingNote(disclaimer: result.disclaimer, rationale: result.rankingRationale),
      for (final quote in eligible) card(quote),
      if (eligible.isEmpty)
        Padding(
          padding: const EdgeInsets.only(top: SaathiSpace.m),
          child: Text(l10n.loansNoQuotes),
        ),
      if (ineligible.isNotEmpty)
        Padding(
          padding: const EdgeInsets.only(top: SaathiSpace.m),
          child: ExpansionTile(
            tilePadding: EdgeInsets.zero,
            childrenPadding: EdgeInsets.zero,
            shape: const Border(),
            collapsedShape: const Border(),
            title: Text(
              l10n.loansIneligibleSection(ineligible.length),
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            children: [for (final quote in ineligible) card(quote)],
          ),
        ),
    ];
  }
}

/// How the list is ordered and that FinSaathi earns nothing from lenders, with the server's disclaimer and, folded,
/// its reasoning.
class RankingNote extends StatelessWidget {
  const RankingNote({super.key, required this.disclaimer, this.rationale});

  final String disclaimer;
  final String? rationale;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final why = rationale;
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(l10n.loansRankingNote, style: const TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: SaathiSpace.s),
          LoanDisclaimer(disclaimer),
          if (why != null && why.isNotEmpty)
            ExpansionTile(
              tilePadding: EdgeInsets.zero,
              childrenPadding: const EdgeInsets.only(bottom: SaathiSpace.s),
              shape: const Border(),
              collapsedShape: const Border(),
              title: Text(
                l10n.loansWhyOrder,
                style: const TextStyle(color: SaathiColors.cyanDark, fontWeight: FontWeight.w600),
              ),
              children: [Text(why)],
            ),
        ],
      ),
    );
  }
}
