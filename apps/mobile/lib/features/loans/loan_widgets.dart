import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../ds/ds.dart' show IconTile, Panel, TileTone;
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';

/// Pieces shared by the loan comparison, "Can I afford it?" and the chat cards (M11). Every figure is the server's
/// (core/decision/loans.py), shown as sent; quotes stay in the server's order (AGENTS rules 1 to 3).

String loanCategoryLabel(AppLocalizations l10n, String? category) => switch (category) {
  'car' => l10n.loansCategoryCar,
  'two_wheeler' => l10n.loansCategoryTwoWheeler,
  'home' => l10n.loansCategoryHome,
  _ => l10n.loansCategoryPersonal,
};

/// "8.55% to 9.50% a year", or "From 8.40% a year" when the lender publishes no highest rate.
String rateText(AppLocalizations l10n, String min, String? max) =>
    max == null ? l10n.loansRateFrom(min) : l10n.loansRateRange(min, max);

/// Two server amounts as a range; one amount when both ends are the same; "From …" when the top is unknown.
String moneyRange(AppLocalizations l10n, String? min, String? max) {
  if (min == null) return max == null ? '—' : formatInr(max);
  if (max == null) return l10n.loansMoneyFrom(formatInr(min));
  if (min == max) return formatInr(min);
  return l10n.loansMoneyRange(formatInr(min), formatInr(max));
}

final _amountPattern = RegExp(r'^\d+(\.\d{1,2})?$');

/// What the user typed, without spaces, commas or ₹: sent to the server as is.
String cleanAmount(String text) => text.replaceAll(RegExp(r'[\s,₹]'), '');

/// A server amount for a text field: "800000.00" reads as "800000".
String amountForInput(String? amount) => amount == null ? '' : amount.replaceFirst(RegExp(r'\.0*$'), '');

/// Rupees in digits above zero, like 500000 or 500000.50.
bool isAmount(String text) => _amountPattern.hasMatch(text) && text.contains(RegExp('[1-9]'));

String feeText(AppLocalizations l10n, LenderQuote quote) {
  final fee = moneyRange(l10n, quote.feeMin, quote.feeMax);
  return quote.feePlusGst ? l10n.loansFeeWithGst(fee) : fee;
}

/// Opens the lender's own page outside the app.
Future<void> openLender(BuildContext context, WidgetRef ref, String url) async {
  final uri = Uri.tryParse(url);
  final opened = uri != null && await ref.read(externalLinkProvider)(uri);
  if (!opened && context.mounted) showMessage(context, context.l10n.loansOpenFailed);
}

/// The server's disclaimer, word for word.
class LoanDisclaimer extends StatelessWidget {
  const LoanDisclaimer(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
      const SizedBox(width: SaathiSpace.s),
      Expanded(
        child: Text(text, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted)),
      ),
    ],
  );
}

class LoanLine extends StatelessWidget {
  const LoanLine({super.key, required this.label, required this.value, this.color});

  final String label;
  final String value;
  final Color? color;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: Text(label)),
          const SizedBox(width: SaathiSpace.s),
          Flexible(
            child: Text(
              value,
              textAlign: TextAlign.end,
              style: TextStyle(fontWeight: FontWeight.w700, color: color, fontFeatures: SaathiType.tabular),
            ),
          ),
        ],
      ),
    ),
  );
}

/// One lender's quote with everything the comparison shows, the day it was checked, a link to the lender and the
/// sources of its figures.
class QuoteCard extends ConsumerWidget {
  const QuoteCard({super.key, required this.quote});

  final LenderQuote quote;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final reason = quote.ineligibleReason;
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              IconTile(
                tone: quote.eligible ? TileTone.cyan : TileTone.slate,
                child: Text('#${quote.rank}', style: const TextStyle(fontWeight: FontWeight.w800)),
              ),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      quote.lenderName,
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 16, color: SaathiColors.ink),
                    ),
                    Text(quote.product, style: const TextStyle(color: SaathiColors.slate)),
                  ],
                ),
              ),
            ],
          ),
          if (!quote.eligible && reason != null) ...[
            const SizedBox(height: SaathiSpace.s),
            Text(
              reason,
              style: const TextStyle(color: SaathiColors.amberInk, fontWeight: FontWeight.w600),
            ),
          ],
          const SizedBox(height: SaathiSpace.s),
          LoanLine(label: l10n.loansRate, value: rateText(l10n, quote.rateMin, quote.rateMax)),
          LoanLine(label: l10n.loansEmi, value: moneyRange(l10n, quote.emiMin, quote.emiMax)),
          LoanLine(label: l10n.loansTotalCost, value: moneyRange(l10n, quote.totalCostMin, quote.totalCostMax)),
          LoanLine(label: l10n.loansFees, value: feeText(l10n, quote)),
          LoanLine(label: l10n.loansAprMax, value: quote.aprMax == null ? l10n.loansNotPublished : '${quote.aprMax}%'),
          if (quote.rateNote case final note?) ...[const SizedBox(height: SaathiSpace.xs), Text(note, style: muted)],
          const SizedBox(height: SaathiSpace.s),
          Wrap(
            alignment: WrapAlignment.spaceBetween,
            crossAxisAlignment: WrapCrossAlignment.center,
            spacing: SaathiSpace.s,
            children: [
              Text(l10n.loansChecked(formatDay(quote.lastVerified, context.localeName)), style: muted),
              OutlinedButton.icon(
                onPressed: () => openLender(context, ref, quote.url),
                icon: const Icon(Icons.open_in_new, size: 18),
                label: Text(l10n.loansVisitLender),
              ),
            ],
          ),
          QuoteSources(quote: quote),
        ],
      ),
    );
  }
}

/// Collapsed "Where these numbers come from" for a quote: rates and fees from the lender's page, the rest worked out
/// by core/decision/loans.py from them (AGENTS rule 2).
class QuoteSources extends StatelessWidget {
  const QuoteSources({super.key, required this.quote});

  final LenderQuote quote;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final page = Evidence(source: quote.url, sourceRef: quote.sourceRef ?? quote.lenderId);
    Evidence calculated(String what) => Evidence(source: 'saathi_calculation', sourceRef: 'core.decision.loans:$what');
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      childrenPadding: EdgeInsets.zero,
      shape: const Border(),
      collapsedShape: const Border(),
      leading: const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
      title: Text(
        l10n.evidenceTitle,
        style: const TextStyle(color: SaathiColors.cyanDark, fontWeight: FontWeight.w600),
      ),
      children: [
        EvidenceList(
          rows: [
            EvidenceRow(label: l10n.loansRate, value: rateText(l10n, quote.rateMin, quote.rateMax), evidence: page),
            EvidenceRow(label: l10n.loansFees, value: feeText(l10n, quote), evidence: page),
            EvidenceRow(
              label: l10n.loansEmi,
              value: moneyRange(l10n, quote.emiMin, quote.emiMax),
              evidence: calculated('emi'),
            ),
            EvidenceRow(
              label: l10n.loansTotalCost,
              value: moneyRange(l10n, quote.totalCostMin, quote.totalCostMax),
              evidence: calculated('total_cost'),
            ),
            EvidenceRow(
              label: l10n.loansAprMax,
              value: quote.aprMax == null ? l10n.loansNotPublished : '${quote.aprMax}%',
              evidence: calculated('apr'),
            ),
          ],
        ),
        Align(
          alignment: Alignment.centerLeft,
          child: Text(
            [
              l10n.loansChecked(formatDay(quote.lastVerified, context.localeName)),
              if (quote.alsoFrom.isNotEmpty) l10n.loansAlsoFrom(quote.alsoFrom.join(', ')),
            ].join('\n'),
            style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted),
          ),
        ),
        const SizedBox(height: SaathiSpace.s),
      ],
    );
  }
}

/// A compact quote for the chat cards: who, the rate range, the EMI range and the day it was checked.
class CompactQuote extends StatelessWidget {
  const CompactQuote({super.key, required this.quote});

  final LenderQuote quote;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(top: SaathiSpace.s),
      child: MergeSemantics(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('#${quote.rank} ${quote.lenderName}', style: const TextStyle(fontWeight: FontWeight.w700)),
            Text(quote.product, style: muted),
            LoanLine(label: l10n.loansRate, value: rateText(l10n, quote.rateMin, quote.rateMax)),
            LoanLine(label: l10n.loansEmi, value: moneyRange(l10n, quote.emiMin, quote.emiMax)),
            if (quote.totalCostMin != null || quote.totalCostMax != null)
              LoanLine(label: l10n.loansTotalCost, value: moneyRange(l10n, quote.totalCostMin, quote.totalCostMax)),
            Text(l10n.loansChecked(formatDay(quote.lastVerified, context.localeName)), style: muted),
          ],
        ),
      ),
    );
  }
}
