import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../state/live_voice.dart';
import '../state/providers.dart';
import '../state/settings.dart';
import '../theme/tokens.dart';
import 'common.dart';

/// Before the first live conversation: explains that the user's voice streams to Google's Gemini on Google Cloud
/// (which may process it outside India) and that Saathi keeps neither the audio nor the transcript, and asks once.
Future<bool> ensureLiveVoiceConsent(BuildContext context, WidgetRef ref) async {
  if (ref.read(settingsProvider).liveVoiceConsent) return true;
  final l10n = context.l10n;
  final allowed = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      icon: const Icon(Icons.record_voice_over_outlined),
      title: Text(l10n.liveVoiceConsentTitle),
      content: Text(l10n.liveVoiceConsentBody),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(l10n.liveVoiceConsentDecline)),
        FilledButton(onPressed: () => Navigator.of(context).pop(true), child: Text(l10n.liveVoiceConsentAllow)),
      ],
    ),
  );
  if (allowed != true) {
    if (context.mounted) showMessage(context, l10n.liveVoiceConsentDeclined);
    return false;
  }
  await ref.read(settingsProvider.notifier).setLiveVoiceConsent(true);
  return true;
}

/// A live voice conversation with Saathi in a bottom sheet. Returns what the user said when they choose
/// "Use what I said", for the form they came from to show them to check.
Future<String?> talkToSaathi(BuildContext context, WidgetRef ref) async {
  if (!await ensureLiveVoiceConsent(context, ref) || !context.mounted) return null;
  return showModalBottomSheet<String>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    builder: (_) => const LiveVoiceSheet(),
  );
}

class LiveVoiceSheet extends ConsumerStatefulWidget {
  const LiveVoiceSheet({super.key});

  @override
  ConsumerState<LiveVoiceSheet> createState() => _LiveVoiceSheetState();
}

class _LiveVoiceSheetState extends ConsumerState<LiveVoiceSheet> {
  late final LiveVoiceController _voice;

  @override
  void initState() {
    super.initState();
    _voice = LiveVoiceController(
      mic: ref.read(micStreamProvider),
      player: ref.read(pcmPlayerProvider),
      connect: ref.read(voiceConnectorProvider),
      auth: ref.read(voiceAuthProvider),
      uriFor: ref.read(configProvider).voiceUri,
    );
    unawaited(_voice.start());
  }

  @override
  void dispose() {
    _voice.dispose();
    super.dispose();
  }

  String _status(BuildContext context) {
    final l10n = context.l10n;
    return switch (_voice.status) {
      VoiceStatus.connecting => l10n.liveVoiceConnecting,
      VoiceStatus.live when _voice.holding => l10n.liveVoiceHolding,
      VoiceStatus.live when _voice.agentSpeaking => l10n.liveVoiceSpeaking,
      VoiceStatus.live when _voice.pushToTalk => l10n.liveVoiceHold,
      VoiceStatus.live => l10n.liveVoiceListening,
      VoiceStatus.ended when _voice.problem == null => l10n.liveVoiceEnded,
      _ => '',
    };
  }

  String _problem(BuildContext context, VoiceProblem problem) {
    final l10n = context.l10n;
    return switch (problem) {
      VoiceProblem.microphone => l10n.micDenied,
      VoiceProblem.signIn => l10n.liveVoiceSignIn,
      VoiceProblem.unavailable => l10n.liveVoiceUnavailable,
      VoiceProblem.dropped => l10n.liveVoiceDropped,
      VoiceProblem.failed => l10n.liveVoiceFailed,
    };
  }

  @override
  Widget build(BuildContext context) => ListenableBuilder(
    listenable: _voice,
    builder: (context, _) {
      final l10n = context.l10n;
      final voice = _voice;
      return Padding(
        padding: const EdgeInsets.fromLTRB(SaathiSpace.l, 0, SaathiSpace.l, SaathiSpace.l),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                if (voice.active)
                  Padding(
                    padding: const EdgeInsets.only(right: SaathiSpace.s),
                    child: Icon(
                      Icons.graphic_eq,
                      color: voice.hearing || voice.holding ? SaathiColors.red : SaathiColors.green,
                    ),
                  ),
                Expanded(
                  child: Semantics(
                    liveRegion: true,
                    child: Text(
                      _status(context),
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                ),
              ],
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              value: voice.pushToTalk,
              onChanged: (on) => unawaited(voice.setPushToTalk(on)),
              title: Text(l10n.liveVoicePushToTalk),
              subtitle: voice.active ? Text(l10n.liveVoicePushToTalkNote) : null,
            ),
            if (voice.pushToTalk && voice.status == VoiceStatus.live) _HoldToTalk(voice: voice),
            if (voice.latencyMs case final ms?)
              Align(
                alignment: Alignment.centerLeft,
                child: Chip(
                  label: Text(l10n.liveVoiceLatency((ms / 1000).toStringAsFixed(1))),
                  backgroundColor: SaathiColors.cyan.withValues(alpha: 0.15),
                  side: BorderSide.none,
                ),
              ),
            if (voice.lines.isNotEmpty)
              ConstrainedBox(
                constraints: const BoxConstraints(maxHeight: 240),
                child: ListView(
                  shrinkWrap: true,
                  children: [
                    for (final line in voice.lines)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
                        child: Text.rich(
                          TextSpan(
                            children: [
                              TextSpan(
                                text: '${line.role == VoiceRole.user ? l10n.liveVoiceYou : l10n.liveVoiceSaathi}: ',
                                style: const TextStyle(fontWeight: FontWeight.w700),
                              ),
                              TextSpan(text: line.interrupted ? '${line.text} …' : line.text),
                            ],
                          ),
                          style: TextStyle(color: line.isFinal ? SaathiColors.navy : SaathiColors.muted),
                        ),
                      ),
                  ],
                ),
              ),
            if (voice.problem case final problem?)
              Padding(
                padding: const EdgeInsets.only(top: SaathiSpace.s),
                child: Text(_problem(context, problem), style: const TextStyle(color: SaathiColors.red)),
              ),
            const SizedBox(height: SaathiSpace.m),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.s,
              children: [
                if (voice.active)
                  FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: SaathiColors.red),
                    onPressed: () => unawaited(voice.stop()),
                    icon: const Icon(Icons.stop),
                    label: Text(l10n.liveVoiceEnd),
                  )
                else
                  OutlinedButton.icon(
                    onPressed: () => unawaited(voice.start()),
                    icon: const Icon(Icons.mic),
                    label: Text(l10n.liveVoiceStart),
                  ),
                if (voice.userText.isNotEmpty)
                  FilledButton(
                    onPressed: () => Navigator.of(context).pop(voice.userText),
                    child: Text(l10n.liveVoiceUseWords),
                  ),
                TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(l10n.liveVoiceClose)),
              ],
            ),
          ],
        ),
      );
    },
  );
}

/// Push-to-talk: audio goes out only while this is held. Screen readers tap once to start and again to stop.
class _HoldToTalk extends StatelessWidget {
  const _HoldToTalk({required this.voice});

  final LiveVoiceController voice;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final label = voice.holding ? l10n.liveVoiceHolding : l10n.liveVoiceHold;
    return Semantics(
      button: true,
      toggled: voice.holding,
      label: label,
      excludeSemantics: true,
      onTap: () => voice.holding ? voice.holdEnd() : voice.holdStart(),
      child: Listener(
        onPointerDown: (_) => voice.holdStart(),
        onPointerUp: (_) => voice.holdEnd(),
        onPointerCancel: (_) => voice.holdEnd(),
        child: Container(
          constraints: const BoxConstraints(minHeight: 64),
          margin: const EdgeInsets.only(bottom: SaathiSpace.s),
          padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.m, vertical: SaathiSpace.s),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: voice.holding ? SaathiColors.red : SaathiColors.navy,
            borderRadius: BorderRadius.circular(SaathiRadius.card),
          ),
          child: Row(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              const Icon(Icons.mic, color: SaathiColors.white),
              const SizedBox(width: SaathiSpace.s),
              Flexible(
                child: Text(
                  label,
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: SaathiColors.white, fontWeight: FontWeight.w700),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
