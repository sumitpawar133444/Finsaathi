import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/models.dart';
import '../core/approval_keys.dart';
import '../core/format.dart';
import '../state/approval.dart';
import '../state/live_voice.dart';
import '../state/providers.dart';
import '../state/session.dart';
import '../state/settings.dart';
import '../theme/tokens.dart';
import 'common.dart';
import 'live_voice.dart';

/// How the approval sheet closed. Closing it any other way (null) leaves everything undone.
sealed class ApprovalEnd {
  const ApprovalEnd();
}

/// The actions ran. [result] is the body the journey endpoint used to return; null when the approval was carried out
/// elsewhere, so the caller reloads.
class ApprovalExecuted extends ApprovalEnd {
  const ApprovalExecuted(this.result);

  final Json? result;
}

/// The approval was cancelled or expired: ask the journey for a new one.
class ApprovalRestart extends ApprovalEnd {
  const ApprovalRestart();
}

Future<ApprovalEnd?> showApprovalSheet(BuildContext context, ApprovalView approval) =>
    showModalBottomSheet<ApprovalEnd>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => ApprovalSheet(approval: approval),
    );

/// A journey's final answer once it was carried out; [value] is null when it was carried out elsewhere and the caller
/// should reload.
class Approved<T> {
  const Approved(this.value);

  final T? value;
}

/// Calls a journey endpoint ([prepare]) and, when its answer waits for an approval, runs the approval sheet; a
/// cancelled or expired approval starts again with a fresh one. Null when the user did not approve: nothing was done.
/// ApiExceptions from [prepare] reach the caller.
Future<Approved<T>?> approveJourney<T>(
  BuildContext context, {
  required Future<T> Function() prepare,
  required ApprovalView? Function(T answer) approvalOf,
  required T Function(Json body) parse,
}) async {
  while (true) {
    final answer = await prepare();
    final approval = approvalOf(answer);
    if (approval == null) return Approved(answer);
    if (!context.mounted) return null;
    switch (await showApprovalSheet(context, approval)) {
      case ApprovalExecuted(:final result):
        return Approved(result == null ? null : parse(result));
      case ApprovalRestart():
        if (!context.mounted) return null;
      case null:
        return null;
    }
  }
}

/// The approval protocol (plan §5) for the person holding the phone: the loan's Key Fact Statement, then saying
/// "haan, approve" and the amounts to Saathi (the server checks the words), then a fingerprint or face that unlocks
/// this phone's key to sign. Every figure is the server's, shown as sent.
class ApprovalSheet extends ConsumerStatefulWidget {
  const ApprovalSheet({super.key, required this.approval});

  final ApprovalView approval;

  @override
  ConsumerState<ApprovalSheet> createState() => _ApprovalSheetState();
}

class _ApprovalSheetState extends ConsumerState<ApprovalSheet> {
  late final ApprovalController _approval;
  LiveVoiceController? _voice;
  StreamSubscription<VoiceApprovalCheck>? _checks;
  final _typed = TextEditingController();
  bool _voiceTried = false;
  bool _closed = false;

  @override
  void initState() {
    super.initState();
    _approval = ApprovalController(
      approval: widget.approval,
      api: ref.read(apiProvider),
      keys: ref.read(approvalKeysProvider),
      store: ref.read(secureStoreProvider),
      userId: ref.read(sessionProvider).me?.id ?? '',
      platform: ref.read(approvalPlatformProvider),
    )..addListener(_onChange);
    WidgetsBinding.instance.addPostFrameCallback((_) => _onChange());
  }

  @override
  void dispose() {
    _approval
      ..removeListener(_onChange)
      ..dispose();
    unawaited(_checks?.cancel());
    _voice?.dispose();
    _typed.dispose();
    super.dispose();
  }

  void _onChange() {
    if (!mounted) return;
    final stage = _approval.stage;
    if (stage == ApprovalStage.done && !_closed) {
      _closed = true;
      Navigator.of(context).pop(ApprovalExecuted(_approval.result));
      return;
    }
    if (stage == ApprovalStage.spoken) {
      // Start listening at once when the user already agreed to live voice; otherwise the Speak button asks.
      if (!_voiceTried && ref.read(settingsProvider).liveVoiceConsent) unawaited(_startVoice());
    } else if (_voice?.active ?? false) {
      unawaited(_voice!.stop());
    }
    setState(() {});
  }

  Future<void> _startVoice() async {
    _voiceTried = true;
    if (!await ensureLiveVoiceConsent(context, ref) || !mounted) return;
    final voice = _voice ??= LiveVoiceController(
      mic: ref.read(micStreamProvider),
      player: ref.read(pcmPlayerProvider),
      connect: ref.read(voiceConnectorProvider),
      auth: ref.read(voiceAuthProvider),
      uriFor: ref.read(configProvider).voiceUri,
    )..addListener(_onVoice);
    _checks ??= voice.approvalChecks.listen(_approval.voiceCheck);
    await voice.start();
  }

  void _onVoice() {
    if (mounted) setState(() {});
  }

  BiometricPromptText _registerPrompt(BuildContext context) => BiometricPromptText(
    title: context.l10n.approvalRegisterPromptTitle,
    subtitle: context.l10n.approvalRegisterPromptSubtitle,
    cancel: context.l10n.cancel,
  );

  BiometricPromptText _signPrompt(BuildContext context) => BiometricPromptText(
    title: context.l10n.approvalSignPromptTitle,
    subtitle: context.l10n.approvalSignPromptSubtitle,
    cancel: context.l10n.cancel,
  );

  String _deviceLabel(BuildContext context) =>
      _approval.platform == 'ios' ? context.l10n.approvalDeviceLabelIos : context.l10n.approvalDeviceLabelAndroid;

  void _approveOnDevice() => unawaited(
    _approval.approveOnDevice(
      register: _registerPrompt(context),
      sign: _signPrompt(context),
      label: _deviceLabel(context),
    ),
  );

  void _registerAgain() => unawaited(
    _approval.registerAgainAndApprove(
      register: _registerPrompt(context),
      sign: _signPrompt(context),
      label: _deviceLabel(context),
    ),
  );

  String? _issueText(BuildContext context) {
    final l10n = context.l10n;
    return switch (_approval.issue) {
      null => null,
      ApprovalIssue.biometricUnavailable => l10n.approvalBiometricUnavailable,
      ApprovalIssue.biometricLockout => l10n.approvalBiometricLockout,
      ApprovalIssue.biometricCancelled => l10n.approvalBiometricCancelled,
      ApprovalIssue.keyInvalidated => l10n.approvalKeyInvalidated,
      ApprovalIssue.signatureRefused => l10n.approvalSignatureRefused,
      ApprovalIssue.challengeStale => l10n.approvalChallengeStale,
      ApprovalIssue.failed => _approval.error != null ? messageFor(context, _approval.error!) : l10n.errorGeneric,
    };
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final approval = _approval.approval;
    final stage = _approval.stage;
    final issue = _issueText(context);
    return Padding(
      padding: EdgeInsets.fromLTRB(
        SaathiSpace.l,
        0,
        SaathiSpace.l,
        SaathiSpace.l + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n.approvalSheetTitle,
              style: Theme.of(context).textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: SaathiSpace.s),
            SaathiCard(color: SaathiColors.cyan.withValues(alpha: 0.08), child: Text(approval.readBack)),
            switch (stage) {
              ApprovalStage.kfs => _KfsStep(
                kfs: approval.kfs,
                busy: _approval.busy,
                onAccept: () => unawaited(_approval.acceptKfs()),
              ),
              ApprovalStage.spoken => _spokenStep(context),
              ApprovalStage.device => _deviceStep(context),
              ApprovalStage.ended => _Notice(
                text: l10n.approvalEnded,
                action: FilledButton(
                  onPressed: () => Navigator.of(context).pop(const ApprovalRestart()),
                  child: Text(l10n.approvalStartAgain),
                ),
              ),
              ApprovalStage.otherApprover => _Notice(text: l10n.approvalOtherApprover),
              ApprovalStage.done => const SizedBox.shrink(),
            },
            if (_approval.busy)
              const Padding(
                padding: EdgeInsets.only(top: SaathiSpace.s),
                child: LinearProgressIndicator(),
              ),
            if (issue != null)
              Padding(
                padding: const EdgeInsets.only(top: SaathiSpace.s),
                child: Semantics(
                  liveRegion: true,
                  child: Text(issue, style: const TextStyle(color: SaathiColors.red)),
                ),
              ),
            const SizedBox(height: SaathiSpace.s),
            Align(
              alignment: Alignment.centerRight,
              child: TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(l10n.cancel)),
            ),
          ],
        ),
      ),
    );
  }

  Widget _spokenStep(BuildContext context) {
    final l10n = context.l10n;
    final approval = _approval.approval;
    final voice = _voice;
    final check = _approval.lastCheck;
    final said = voice?.lines.lastWhere(
      (line) => line.role == VoiceRole.user && line.isFinal && line.text.trim().isNotEmpty,
      orElse: () => TranscriptLine(VoiceRole.user, '', isFinal: true),
    );
    String amounts(List<String> values) => values.map(formatInr).join(', ');
    final status = switch (voice?.status) {
      VoiceStatus.connecting => l10n.liveVoiceConnecting,
      VoiceStatus.live => l10n.approvalSpokenListening,
      _ => null,
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.approvalSpokenTitle),
        Text(approval.amounts.isEmpty ? l10n.approvalSpokenSayNoAmount : l10n.approvalSpokenSay),
        if (approval.amounts.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.s),
            child: Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.s,
              children: [
                for (final amount in approval.amounts)
                  Chip(
                    label: Text(formatInr(amount), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
                  ),
              ],
            ),
          ),
        const SizedBox(height: SaathiSpace.s),
        if (status != null)
          Semantics(
            liveRegion: true,
            child: Row(
              children: [
                Icon(Icons.graphic_eq, color: voice!.hearing ? SaathiColors.red : SaathiColors.green),
                const SizedBox(width: SaathiSpace.s),
                Expanded(
                  child: Text(status, style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
              ],
            ),
          ),
        if (voice?.problem case final problem?)
          Text(_voiceProblem(context, problem), style: const TextStyle(color: SaathiColors.red)),
        if (voice == null && !ref.watch(settingsProvider).liveVoiceConsent) Text(l10n.approvalVoiceNeeded),
        if (said != null && said.text.isNotEmpty) Text(l10n.approvalYouSaid(said.text)),
        if (check != null && !check.matched) ...[
          const SizedBox(height: SaathiSpace.s),
          Text(
            l10n.approvalTryAgain,
            style: const TextStyle(color: SaathiColors.red, fontWeight: FontWeight.w700),
          ),
          if (check.reason == 'no_approval_phrase' || check.reason == 'negated') Text(l10n.approvalNoPhrase),
          Text(check.heard.isEmpty ? l10n.approvalHeardNothing : l10n.approvalHeard(amounts(check.heard))),
          if (check.missing.isNotEmpty) Text(l10n.approvalMissing(amounts(check.missing))),
          if (check.extra.isNotEmpty) Text(l10n.approvalExtra(amounts(check.extra))),
        ],
        if (approval.maxSpokenAttempts > 0)
          Text(l10n.approvalAttemptsLeft(approval.attemptsLeft), style: const TextStyle(color: SaathiColors.muted)),
        const SizedBox(height: SaathiSpace.s),
        Align(
          alignment: Alignment.centerLeft,
          child: voice?.active ?? false
              ? OutlinedButton.icon(
                  onPressed: () => unawaited(voice!.stop()),
                  icon: const Icon(Icons.stop),
                  label: Text(l10n.liveVoiceEnd),
                )
              : FilledButton.icon(
                  onPressed: () => unawaited(_startVoice()),
                  icon: const Icon(Icons.mic),
                  label: Text(l10n.approvalSpokenStart),
                ),
        ),
        if (kDebugMode) ...[
          const SizedBox(height: SaathiSpace.m),
          TextField(
            controller: _typed,
            decoration: InputDecoration(labelText: l10n.approvalTypedLabel),
            onChanged: (_) => setState(() {}),
          ),
          Align(
            alignment: Alignment.centerLeft,
            child: OutlinedButton(
              onPressed: _approval.busy || _typed.text.trim().isEmpty
                  ? null
                  : () => unawaited(_approval.confirmTyped(_typed.text.trim())),
              child: Text(l10n.approvalTypedSend),
            ),
          ),
        ],
      ],
    );
  }

  String _voiceProblem(BuildContext context, VoiceProblem problem) {
    final l10n = context.l10n;
    return switch (problem) {
      VoiceProblem.microphone => l10n.micDenied,
      VoiceProblem.signIn => l10n.liveVoiceSignIn,
      VoiceProblem.unavailable => l10n.liveVoiceUnavailable,
      VoiceProblem.dropped => l10n.liveVoiceDropped,
      VoiceProblem.failed => l10n.liveVoiceFailed,
    };
  }

  Widget _deviceStep(BuildContext context) {
    final l10n = context.l10n;
    final reRegister =
        _approval.issue == ApprovalIssue.keyInvalidated || _approval.issue == ApprovalIssue.signatureRefused;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.approvalDeviceTitle),
        Text(l10n.approvalDeviceBody),
        const SizedBox(height: SaathiSpace.m),
        if (reRegister)
          FilledButton.icon(
            onPressed: _approval.busy ? null : _registerAgain,
            icon: const Icon(Icons.key),
            label: Text(l10n.approvalRegisterAgain),
          )
        else
          FilledButton.icon(
            style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(56)),
            onPressed: _approval.busy ? null : _approveOnDevice,
            icon: const Icon(Icons.fingerprint),
            label: Text(l10n.approvalDeviceButton),
          ),
      ],
    );
  }
}

class _KfsStep extends StatelessWidget {
  const _KfsStep({required this.kfs, required this.busy, required this.onAccept});

  final KeyFactStatement? kfs;
  final bool busy;
  final VoidCallback onAccept;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final kfs = this.kfs;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(l10n.approvalKfsTitle),
        Text(l10n.approvalKfsIntro),
        if (kfs != null) ...[
          const SizedBox(height: SaathiSpace.s),
          for (final (label, value) in [
            (l10n.approvalKfsProduct, kfs.product),
            (l10n.approvalKfsPrincipal, formatInr(kfs.principal)),
            (l10n.approvalKfsRate, l10n.approvalKfsRateValue(kfs.annualRatePct)),
            (l10n.approvalKfsMonths, l10n.approvalKfsMonthsValue(kfs.months)),
            (l10n.approvalKfsEmi, formatInr(kfs.emi)),
            (l10n.approvalKfsInterest, formatInr(kfs.totalInterest)),
            (l10n.approvalKfsFee, formatInr(kfs.processingFee)),
            (l10n.approvalKfsExtra, formatInr(kfs.extraCost)),
            (l10n.approvalKfsPaidTo, kfs.disburseTo),
            (l10n.approvalKfsOffer, kfs.offerId),
          ])
            MergeSemantics(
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
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          if (kfs.offerEvidence case final evidence?) ...[
            Text(l10n.evidenceSource('${evidence.source} · ${evidence.sourceRef}'), style: muted),
            if (evidence.observedAt != null)
              Text(l10n.evidenceSeen(formatDateTime(evidence.observedAt!, context.localeName)), style: muted),
          ],
        ],
        const SizedBox(height: SaathiSpace.m),
        FilledButton(onPressed: busy ? null : onAccept, child: Text(l10n.approvalKfsAccept)),
      ],
    );
  }
}

class _Notice extends StatelessWidget {
  const _Notice({required this.text, this.action});

  final String text;
  final Widget? action;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: SaathiSpace.l),
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(text, style: const TextStyle(fontWeight: FontWeight.w700)),
        ),
        if (action != null) ...[
          const SizedBox(height: SaathiSpace.m),
          Align(alignment: Alignment.centerLeft, child: action),
        ],
      ],
    ),
  );
}
