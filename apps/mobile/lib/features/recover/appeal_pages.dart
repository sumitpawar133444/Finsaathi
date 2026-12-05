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

const _stages = ['insurer', 'bima_bharosa', 'ombudsman'];

/// Paste the settlement letter; Saathi reads it and drafts a cited appeal (spec §6.13).
class NewAppealPage extends ConsumerStatefulWidget {
  const NewAppealPage({super.key});

  @override
  ConsumerState<NewAppealPage> createState() => _NewAppealPageState();
}

class _NewAppealPageState extends ConsumerState<NewAppealPage> {
  final _letter = TextEditingController();
  String? _actingFor;
  bool _busy = false;

  @override
  void dispose() {
    _letter.dispose();
    super.dispose();
  }

  Future<void> _draft() async {
    setState(() => _busy = true);
    try {
      final appeal = await ref.read(apiProvider).openAppeal(_letter.text, actingForUserId: _actingFor);
      ref.invalidate(appealsProvider);
      if (mounted) context.pushReplacement('/recover/appeals/${appeal.id}');
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final owners = ref.watch(familyProvider).value?.canActFor(ref.watch(clockProvider)()) ?? const <FamilyMember>[];
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.newAppeal)),
        body: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            TextField(
              controller: _letter,
              minLines: 8,
              maxLines: 16,
              maxLength: 20000,
              decoration: InputDecoration(hintText: l10n.pasteLetter),
              onChanged: (_) => setState(() {}),
            ),
            SectionTitle(l10n.forWhom),
            Wrap(
              spacing: SaathiSpace.s,
              children: [
                ChoiceChip(
                  label: Text(l10n.forMe),
                  selected: _actingFor == null,
                  onSelected: (_) => setState(() => _actingFor = null),
                ),
                for (final owner in owners)
                  ChoiceChip(
                    label: Text(owner.ownerLabel),
                    selected: _actingFor == owner.ownerUserId,
                    onSelected: (_) => setState(() => _actingFor = owner.ownerUserId),
                  ),
              ],
            ),
            const SizedBox(height: SaathiSpace.xl),
            FilledButton(
              onPressed: _busy || _letter.text.trim().length < 50 ? null : _draft,
              child: _busy
                  ? const SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2))
                  : Text(l10n.draftAppeal),
            ),
          ],
        ),
      ),
    );
  }
}

class AppealDetailPage extends ConsumerStatefulWidget {
  const AppealDetailPage({super.key, required this.appealId});

  final String appealId;

  @override
  ConsumerState<AppealDetailPage> createState() => _AppealDetailPageState();
}

class _AppealDetailPageState extends ConsumerState<AppealDetailPage> {
  bool _busy = false;

  Future<void> _send(Appeal appeal) async {
    setState(() => _busy = true);
    try {
      final sent = await approveJourney(
        context,
        prepare: () => ref.read(apiProvider).approveSendAppeal(appeal.id),
        approvalOf: (answer) => answer.approval,
        parse: Appeal.fromJson,
      );
      if (sent == null && mounted) showMessage(context, context.l10n.approvalCancelled);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      ref
        ..invalidate(appealProvider(widget.appealId))
        ..invalidate(appealsProvider);
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final provider = appealProvider(widget.appealId);
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.appealsTab)),
        body: AsyncView<Appeal>(
          value: ref.watch(provider),
          onRetry: () => ref.invalidate(provider),
          builder: (appeal) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              Text(
                l10n.deducted(formatInr(appeal.deductedAmount)),
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
              ),
              if (appeal.reason != null) ...[const SizedBox(height: SaathiSpace.s), Text(appeal.reason!)],
              SectionTitle(l10n.whyAppeal),
              for (final ground in appeal.grounds)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.gavel, color: SaathiColors.cyanDark),
                  title: Text(ground.title),
                ),
              SectionTitle(l10n.yourLetter),
              SaathiCard(child: SelectableText(appeal.draftRendered ?? '')),
              SectionTitle(l10n.sources),
              EvidenceList(rows: [for (final fact in appeal.citedFacts) EvidenceRow.fromCaseFact(context, fact)]),
              SectionTitle(l10n.ladderTitle),
              _StageLadder(current: appeal.stage, currentTitle: appeal.stageTitle),
              if (appeal.grievanceRef != null) ...[
                const SizedBox(height: SaathiSpace.m),
                Text(l10n.sentRef(appeal.grievanceRef!), style: const TextStyle(color: SaathiColors.green)),
              ],
              if (appeal.nextActionAt != null)
                Text(l10n.nextStepBy(formatDate(appeal.nextActionAt!, context.localeName))),
              const SizedBox(height: SaathiSpace.xl),
              if (appeal.isDraft)
                FilledButton.icon(
                  onPressed: _busy ? null : () => _send(appeal),
                  icon: const Icon(Icons.fingerprint),
                  label: Text(appeal.stage == 'insurer' ? l10n.approveAndSend : l10n.openPortal),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StageLadder extends StatelessWidget {
  const _StageLadder({required this.current, required this.currentTitle});

  final String current;
  final String currentTitle;

  @override
  Widget build(BuildContext context) {
    final position = _stages.indexOf(current);
    return Row(
      children: [
        for (var i = 0; i < _stages.length; i++) ...[
          Expanded(
            child: Semantics(
              selected: i == position,
              child: Container(
                padding: const EdgeInsets.all(SaathiSpace.s),
                decoration: BoxDecoration(
                  color: i == position
                      ? SaathiColors.cyanDark
                      : (i < position ? SaathiColors.card : SaathiColors.white),
                  border: Border.all(color: SaathiColors.line),
                  borderRadius: BorderRadius.circular(SaathiRadius.chip),
                ),
                child: Text(
                  i == position ? currentTitle : _stageName(_stages[i]),
                  textAlign: TextAlign.center,
                  style: TextStyle(color: i == position ? SaathiColors.white : SaathiColors.navy, fontSize: 12),
                ),
              ),
            ),
          ),
          if (i < _stages.length - 1) const Icon(Icons.chevron_right, size: 16),
        ],
      ],
    );
  }

  static String _stageName(String stage) => switch (stage) {
    'insurer' => 'Insurer',
    'bima_bharosa' => 'IRDAI Bima Bharosa',
    _ => 'Insurance Ombudsman',
  };
}
