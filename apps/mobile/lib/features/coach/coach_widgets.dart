import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../goals/goals_page.dart' show goalFactValue;

/// A label with a server figure on the right, as on the Insights cards.
class CoachLine extends StatelessWidget {
  const CoachLine(this.label, this.value, {super.key, this.color});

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
          Text(
            value,
            style: TextStyle(fontWeight: FontWeight.w700, fontFeatures: SaathiType.tabular, color: color),
          ),
        ],
      ),
    ),
  );
}

/// A small coloured tag: a transaction's category, or how it got it.
class CoachTag extends StatelessWidget {
  const CoachTag(
    this.text, {
    super.key,
    this.icon,
    this.color = SaathiColors.cyanWash,
    this.ink = SaathiColors.cyanInk,
  });

  final String text;
  final IconData? icon;
  final Color color;
  final Color ink;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.s, vertical: 2),
    decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(SaathiRadius.chip)),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (icon != null) ...[Icon(icon, size: 14, color: ink), const SizedBox(width: SaathiSpace.xs)],
        Flexible(
          child: Text(
            text,
            style: TextStyle(color: ink, fontSize: 12, fontWeight: FontWeight.w600),
          ),
        ),
      ],
    ),
  );
}

/// "Modelling, not advice": on every planner figure (AGENTS: planner output is modelling, never advice).
class ModellingTag extends StatelessWidget {
  const ModellingTag({super.key});

  @override
  Widget build(BuildContext context) => CoachTag(
    context.l10n.coachModelling,
    icon: Icons.science_outlined,
    color: SaathiColors.amberWash,
    ink: SaathiColors.amberInk,
  );
}

/// A decimal the server sent without trailing zeros: "6.00" reads "6", "1.20" reads "1.2". Text only, no maths.
String trimDecimal(String? value) {
  if (value == null) return '—';
  if (!value.contains('.')) return value;
  return value.replaceFirst(RegExp(r'0+$'), '').replaceFirst(RegExp(r'\.$'), '');
}

/// A signed rupee amount as sent: "+₹5,000" or "-₹1,200".
String signedInr(String? amount) {
  final text = formatInr(amount);
  return amount == null || amount.startsWith('-') ? text : '+$text';
}

/// Fact keys whose decimals are months or percentages, not rupees.
final _notRupees = RegExp(r'(months|_pct|_cap|_emergency_fund|emergency_months_\w+)$');

/// How a coach fact's value reads: months and percentages as sent, everything else as on goals and in chat.
String coachFactValue(BuildContext context, ChatFact fact) {
  final value = fact.value;
  if (value is String && _notRupees.hasMatch(fact.key) && RegExp(r'^-?\d+(\.\d+)?$').hasMatch(value)) {
    return trimDecimal(value);
  }
  return goalFactValue(context, fact);
}

/// Collapsed "Where these numbers come from" with every fact's source and when it was seen (AGENTS rule 2).
class CoachSources extends StatelessWidget {
  const CoachSources({super.key, required this.facts});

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
            EvidenceRow(label: fact.label, value: coachFactValue(context, fact), evidence: fact.evidence),
        ],
      ),
    ],
  );
}

/// "Rules: config/rules/plan.yaml, checked 21 Nov 2026".
class CoachRulesLine extends StatelessWidget {
  const CoachRulesLine({super.key, required this.source, this.lastVerified});

  final String? source;
  final String? lastVerified;

  @override
  Widget build(BuildContext context) {
    final source = this.source;
    if (source == null) return const SizedBox.shrink();
    return Text(
      context.l10n.coachRules(source, lastVerified == null ? '—' : formatDay(lastVerified!, context.localeName)),
      style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted),
    );
  }
}

/// What the profile, plan or simulation is missing, each with the screen that fills it in.
class CoachNeedsCard extends StatelessWidget {
  const CoachNeedsCard({super.key, required this.needs, this.onEnterIncome});

  final List<CoachNeed> needs;

  /// Opens the user's own figures; without it the income need only explains.
  final VoidCallback? onEnterIncome;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    String reason(CoachNeed need) => switch (need.key) {
      'account_data' when need.needsConsent != null => l10n.coachProfileNeedAccountData,
      'income' => l10n.coachProfileNeedIncome,
      'net_worth' => l10n.coachProfileNeedNetWorth,
      'liabilities' => l10n.coachProfileNeedLiabilities,
      'goals' => l10n.coachProfileNeedGoals,
      'thirty_day' when need.needsConsent != null => l10n.coachProfileNeedThirtyDay,
      _ => need.reason,
    };
    Widget? action(CoachNeed need) {
      if (need.needsConsent case final template?) {
        return OutlinedButton(
          onPressed: () => context.go(Uri(path: '/more/consents', queryParameters: {'template': template}).toString()),
          child: Text(l10n.coachProfileGiveConsent),
        );
      }
      return switch (need.key) {
        'account_data' => OutlinedButton(
          onPressed: () => context.push('/statements'),
          child: Text(l10n.coachHomeAddStatement),
        ),
        'income' when onEnterIncome != null => OutlinedButton(
          onPressed: onEnterIncome,
          child: Text(l10n.coachProfileEnterIncome),
        ),
        'goals' => OutlinedButton(onPressed: () => context.go('/goals'), child: Text(l10n.coachProfileAddGoal)),
        _ => null,
      };
    }

    return SaathiCard(
      color: SaathiColors.amberWash,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(l10n.coachProfileNeedsTitle, style: const TextStyle(fontWeight: FontWeight.w700)),
          for (final need in needs) ...[
            const SizedBox(height: SaathiSpace.s),
            Text(reason(need)),
            if (action(need) case final button?) Align(alignment: AlignmentDirectional.centerStart, child: button),
          ],
        ],
      ),
    );
  }
}
