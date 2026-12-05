import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/approval_sheet.dart';
import '../../widgets/common.dart';

/// Recover (spec §10 screen 7): claim appeals and money owed back to the user.
class RecoverPage extends ConsumerWidget {
  const RecoverPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return SecureScreen(
      child: DefaultTabController(
        length: 2,
        child: Scaffold(
          appBar: AppBar(
            title: Text(l10n.recoverTitle),
            bottom: TabBar(
              tabs: [
                Tab(text: l10n.appealsTab),
                Tab(text: l10n.moneyOwedTab),
              ],
            ),
          ),
          body: const TabBarView(children: [_AppealsTab(), MoneyOwedList()]),
        ),
      ),
    );
  }
}

class _AppealsTab extends ConsumerWidget {
  const _AppealsTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return RefreshIndicator(
      onRefresh: () => ref.refresh(appealsProvider.future),
      child: ListView(
        padding: const EdgeInsets.all(SaathiSpace.l),
        children: [
          FilledButton.icon(
            onPressed: () => context.go('/recover/appeals/new'),
            icon: const Icon(Icons.edit_document),
            label: Text(l10n.newAppeal),
          ),
          const SizedBox(height: SaathiSpace.l),
          AsyncView<List<Appeal>>(
            value: ref.watch(appealsProvider),
            onRetry: () => ref.invalidate(appealsProvider),
            builder: (appeals) => appeals.isEmpty
                ? Text(l10n.noAppeals)
                : Column(
                    children: [
                      for (final appeal in appeals)
                        Padding(
                          padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                          child: SaathiCard(
                            onTap: () => context.go('/recover/appeals/${appeal.id}'),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  l10n.deducted(formatInr(appeal.deductedAmount)),
                                  style: const TextStyle(fontWeight: FontWeight.w700),
                                ),
                                Text(appeal.stageTitle),
                                if (appeal.nextActionAt != null)
                                  Text(
                                    l10n.nextStepBy(formatDate(appeal.nextActionAt!, context.localeName)),
                                    style: const TextStyle(color: SaathiColors.muted),
                                  ),
                              ],
                            ),
                          ),
                        ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}

class MoneyOwedList extends ConsumerStatefulWidget {
  const MoneyOwedList({super.key});

  @override
  ConsumerState<MoneyOwedList> createState() => _MoneyOwedListState();
}

class _MoneyOwedListState extends ConsumerState<MoneyOwedList> {
  String? _busy;

  Future<void> _raise(MoneyOwed row) async {
    setState(() => _busy = row.id);
    try {
      final raised = await approveJourney(
        context,
        prepare: () => ref.read(apiProvider).raiseDispute(row.id),
        approvalOf: (answer) => answer.approval,
        parse: MoneyOwed.fromJson,
      );
      if (mounted) showMessage(context, raised == null ? context.l10n.approvalCancelled : context.l10n.disputeRaised);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      ref.invalidate(moneyOwedProvider);
      if (mounted) setState(() => _busy = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    return RefreshIndicator(
      onRefresh: () => ref.refresh(moneyOwedProvider.future),
      child: ListView(
        padding: const EdgeInsets.all(SaathiSpace.l),
        children: [
          AsyncView<List<MoneyOwed>>(
            value: ref.watch(moneyOwedProvider),
            onRetry: () => ref.invalidate(moneyOwedProvider),
            builder: (rows) => rows.isEmpty
                ? Text(l10n.noMoneyOwed)
                : Column(
                    children: [
                      for (final row in rows)
                        Padding(
                          padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                          child: SaathiCard(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    Expanded(
                                      child: Text(
                                        formatInr(row.amount),
                                        style: Theme.of(context).textTheme.titleLarge
                                            ?.copyWith(fontWeight: FontWeight.w700),
                                      ),
                                    ),
                                    Text(
                                      formatDay(row.txnDate, locale),
                                      style: const TextStyle(color: SaathiColors.muted),
                                    ),
                                  ],
                                ),
                                if (row.payee != null) Text(row.payee!),
                                Text(row.txnRef, style: const TextStyle(color: SaathiColors.muted)),
                                const SizedBox(height: SaathiSpace.s),
                                if (row.status == 'resolved')
                                  Text(
                                    '${l10n.refunded}${row.resolvedOn == null ? '' : ' · ${formatDay(row.resolvedOn!, locale)}'}',
                                    style: const TextStyle(color: SaathiColors.green, fontWeight: FontWeight.w600),
                                  )
                                else ...[
                                  Text(l10n.owedDueBy(formatDay(row.tatDeadline, locale))),
                                  Text(
                                    row.overdue
                                        ? l10n.owedCompensation(formatInr(row.compensationDue))
                                        : l10n.owedWithinTime,
                                    style: TextStyle(
                                      color: row.overdue ? SaathiColors.red : SaathiColors.green,
                                      fontWeight: FontWeight.w600,
                                    ),
                                  ),
                                ],
                                if (row.rule != null)
                                  Text(
                                    l10n.owedRule(row.rule!.tatDays, formatInr(row.rule!.compensationPerDay)),
                                    style: const TextStyle(color: SaathiColors.muted),
                                  ),
                                if (row.status == 'disputed')
                                  Text(l10n.disputeRaised, style: const TextStyle(fontWeight: FontWeight.w600)),
                                if (row.canRaise)
                                  Align(
                                    alignment: Alignment.centerRight,
                                    child: FilledButton(
                                      onPressed: _busy == null ? () => _raise(row) : null,
                                      child: Text(l10n.raiseDispute),
                                    ),
                                  ),
                              ],
                            ),
                          ),
                        ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}
