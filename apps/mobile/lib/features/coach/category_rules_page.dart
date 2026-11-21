import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'coach_widgets.dart';

/// The category rules FinSaathi learned from "All similar" fixes (Coach C4); deleting one undoes only its changes.
class CategoryRulesPage extends ConsumerWidget {
  const CategoryRulesPage({super.key});

  Future<void> _delete(BuildContext context, WidgetRef ref, CategoryRule rule) async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.coachRuleDeleteConfirm(rule.transactionsNow ?? rule.hits),
      confirmLabel: l10n.coachRuleDelete,
    );
    if (!ok || !context.mounted) return;
    try {
      final reverted = await ref.read(apiProvider).deleteCategoryRule(rule.id);
      ref
        ..invalidate(categoryRulesProvider)
        ..invalidate(insightsProvider);
      if (context.mounted) showMessage(context, l10n.coachRuleDeleted(reverted));
    } on ApiException catch (error) {
      if (context.mounted) showMessage(context, messageFor(context, error));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachRulesTitle)),
      body: RefreshIndicator(
        onRefresh: () => refreshProvider(ref, categoryRulesProvider),
        child: AsyncView<List<CategoryRule>>(
          value: ref.watch(categoryRulesProvider),
          onRetry: () => ref.invalidate(categoryRulesProvider),
          builder: (rules) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              if (rules.isEmpty) Text(l10n.coachRulesEmpty),
              for (final rule in rules) _RuleTile(rule: rule, onDelete: () => _delete(context, ref, rule)),
            ],
          ),
        ),
      ),
    );
  }
}

String _kind(AppLocalizations l10n, String kind) => switch (kind) {
  'upi_handle' => l10n.coachRuleKindUpi,
  'counterparty' => l10n.coachRuleKindCounterparty,
  _ => l10n.coachRuleKindNarration,
};

class _RuleTile extends StatelessWidget {
  const _RuleTile({required this.rule, required this.onDelete});

  final CategoryRule rule;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Row(
          children: [
            const Icon(Icons.auto_awesome_outlined, color: SaathiColors.cyanDark),
            const SizedBox(width: SaathiSpace.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(rule.matchValue, style: const TextStyle(fontWeight: FontWeight.w600)),
                  Text(_kind(l10n, rule.matchKind), style: muted),
                  const SizedBox(height: SaathiSpace.xs),
                  Wrap(
                    spacing: SaathiSpace.s,
                    runSpacing: SaathiSpace.xs,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      CoachTag(rule.categoryIn(context.localeName)),
                      Text(l10n.coachRuleHits(rule.hits), style: muted),
                    ],
                  ),
                ],
              ),
            ),
            IconButton(
              tooltip: l10n.coachRuleDelete,
              icon: const Icon(Icons.delete_outline, color: SaathiColors.red),
              onPressed: onDelete,
            ),
          ],
        ),
      ),
    );
  }
}
