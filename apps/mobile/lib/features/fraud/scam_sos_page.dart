import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/approval_sheet.dart';
import '../../widgets/common.dart';

/// Scam SOS (spec §6.6): what looks wrong, then one tap to block and report.
class ScamSosPage extends ConsumerStatefulWidget {
  const ScamSosPage({super.key});

  @override
  ConsumerState<ScamSosPage> createState() => _ScamSosPageState();
}

class _ScamSosPageState extends ConsumerState<ScamSosPage> {
  Set<String>? _selected;
  bool _busy = false;

  Future<void> _raise(FraudScanResult scan) async {
    setState(() => _busy = true);
    try {
      final refs = (_selected ?? scan.payments.map((p) => p.txnRef).toSet()).toList();
      String? caseId;
      final raised = await approveJourney(
        context,
        prepare: () async {
          final answer = await ref.read(apiProvider).raiseScamSos(txnRefs: refs);
          caseId = answer.caseView.id;
          return answer;
        },
        approvalOf: (answer) => answer.approval,
        parse: ScamSosResult.fromJson,
      );
      if (!mounted) return;
      if (raised == null) {
        showMessage(context, context.l10n.approvalCancelled);
        return;
      }
      final result = raised.value;
      context.pushReplacement('/scam-sos/${result?.caseView.id ?? caseId}', extra: result);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.scamSos),
          backgroundColor: SaathiColors.red,
          foregroundColor: SaathiColors.white,
        ),
        body: AsyncView<FraudScanResult>(
          value: ref.watch(suspiciousProvider),
          onRetry: () => ref.invalidate(suspiciousProvider),
          builder: (scan) {
            final selected = _selected ?? scan.payments.map((p) => p.txnRef).toSet();
            return ListView(
              padding: const EdgeInsets.all(SaathiSpace.l),
              children: [
                Text(l10n.scamSosIntro),
                SectionTitle(l10n.suspiciousPayments),
                if (scan.payments.isEmpty) Text(l10n.noSuspicious),
                for (final payment in scan.payments)
                  Padding(
                    padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                    child: SaathiCard(
                      color: SaathiColors.red.withValues(alpha: 0.06),
                      child: CheckboxListTile(
                        contentPadding: EdgeInsets.zero,
                        value: selected.contains(payment.txnRef),
                        onChanged: (on) => setState(() {
                          final next = {...selected};
                          on == true ? next.add(payment.txnRef) : next.remove(payment.txnRef);
                          _selected = next;
                        }),
                        title: Text(
                          l10n.paymentTo(formatInr(payment.amount), payment.payee),
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            if (payment.at != null) Text(formatDateTime(payment.at!, context.localeName)),
                            for (final flag in payment.flags)
                              Text('• ${flag.text}', style: const TextStyle(color: SaathiColors.red)),
                          ],
                        ),
                      ),
                    ),
                  ),
                for (final request in scan.requests)
                  Padding(
                    padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                    child: SaathiCard(
                      color: SaathiColors.amber.withValues(alpha: 0.12),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.do_not_disturb_on, color: SaathiColors.red),
                          const SizedBox(width: SaathiSpace.m),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(l10n.dontApprove, style: const TextStyle(fontWeight: FontWeight.w800)),
                                Text(l10n.collectRequestFrom(formatInr(request.amount), request.fromHandle)),
                                if (request.note != null) Text('"${request.note}"'),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                const SizedBox(height: SaathiSpace.xl),
                FilledButton.icon(
                  style: FilledButton.styleFrom(
                    backgroundColor: SaathiColors.red,
                    minimumSize: const Size.fromHeight(56),
                  ),
                  onPressed: _busy ? null : () => _raise(scan),
                  icon: const Icon(Icons.shield),
                  label: Text(l10n.blockAndReport),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}

/// What Scam SOS did. Blocked is shown only for channels the bank confirmed with a reference.
class ScamSosResultPage extends ConsumerWidget {
  const ScamSosResultPage({super.key, required this.caseId, this.initial});

  final String caseId;
  final ScamSosResult? initial;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final value = initial != null ? AsyncValue.data(initial!) : ref.watch(scamSosProvider(caseId));
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.scamSos)),
        body: AsyncView<ScamSosResult>(
          value: value,
          onRetry: () => ref.invalidate(scamSosProvider(caseId)),
          builder: (result) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              SectionTitle(l10n.blockingTitle),
              SaathiCard(
                color: (result.blockedAnything ? SaathiColors.amber : SaathiColors.red).withValues(alpha: 0.12),
                child: Text(
                  result.blockedAnything ? l10n.partlyBlocked : l10n.nothingBlocked,
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
              ),
              const SizedBox(height: SaathiSpace.s),
              for (final bank in result.blocks) _BankBlockCard(bank: bank),
              if (result.generalSteps.isNotEmpty) _Steps(steps: result.generalSteps),
              SectionTitle(l10n.reportTitle),
              Wrap(
                spacing: SaathiSpace.s,
                runSpacing: SaathiSpace.s,
                children: [
                  FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: SaathiColors.red),
                    onPressed: () => launchUrl(Uri(scheme: 'tel', path: result.helpline.number)),
                    icon: const Icon(Icons.call),
                    label: Text(l10n.callNumber(result.helpline.number)),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => launchUrl(Uri.parse(result.helpline.portal), mode: LaunchMode.externalApplication),
                    icon: const Icon(Icons.open_in_new),
                    label: Text(l10n.openReportPortal),
                  ),
                ],
              ),
              const SizedBox(height: SaathiSpace.s),
              Text(l10n.fileWithin(result.helpline.portal, result.helpline.fileWithinHours)),
              _CopyCard(title: l10n.whatToTell, text: result.reportSummary),
              if (result.disputeText != null) _CopyCard(title: l10n.bankComplaint, text: result.disputeText!),
              const SizedBox(height: SaathiSpace.l),
              OutlinedButton(
                onPressed: () => context.push('/cases/${result.caseView.id}'),
                child: Text(l10n.trackCase),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _BankBlockCard extends StatelessWidget {
  const _BankBlockCard({required this.bank});

  final BankBlock bank;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    String channel(String code) => code == 'card' ? l10n.channelCard : l10n.channelUpi;
    final unblocked = bank.outcomes.where((outcome) => !outcome.blocked).toList();
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${bank.fipName} · ${bank.maskedNumber}', style: const TextStyle(fontWeight: FontWeight.w700)),
            const SizedBox(height: SaathiSpace.xs),
            for (final outcome in bank.outcomes)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      outcome.blocked
                          ? Icons.check_circle
                          : outcome.state == 'requested'
                          ? Icons.hourglass_top
                          : Icons.warning_amber,
                      color: outcome.blocked
                          ? SaathiColors.green
                          : outcome.state == 'requested'
                          ? SaathiColors.amber
                          : SaathiColors.red,
                    ),
                    const SizedBox(width: SaathiSpace.s),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            outcome.blocked
                                ? l10n.outcomeBlocked(channel(outcome.channel), bank.maskedNumber, bank.fipName)
                                : outcome.state == 'requested'
                                ? l10n.outcomeRequested(channel(outcome.channel), bank.maskedNumber, bank.fipName)
                                : l10n.outcomeNotBlocked(channel(outcome.channel), bank.maskedNumber),
                          ),
                          if (outcome.blocked)
                            Text(
                              l10n.bankReference(outcome.reference!),
                              style: const TextStyle(color: SaathiColors.muted),
                            ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            if (unblocked.isNotEmpty) _Steps(steps: unblocked.first.steps),
          ],
        ),
      ),
    );
  }
}

class _Steps extends StatelessWidget {
  const _Steps({required this.steps});

  final List<String> steps;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: SaathiSpace.s),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(context.l10n.doTheseSteps, style: const TextStyle(fontWeight: FontWeight.w700)),
        for (final (index, step) in steps.indexed) Text('${index + 1}. $step'),
      ],
    ),
  );
}

class _CopyCard extends StatelessWidget {
  const _CopyCard({required this.title, required this.text});

  final String title;
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: SaathiSpace.l),
    child: SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
              ),
              TextButton.icon(
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: text));
                  if (context.mounted) showMessage(context, context.l10n.copied);
                },
                icon: const Icon(Icons.copy),
                label: Text(context.l10n.copy),
              ),
            ],
          ),
          SelectableText(text),
        ],
      ),
    ),
  );
}
