import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/models.dart';
import '../state/providers.dart';
import '../state/settings.dart';
import '../theme/tokens.dart';
import 'common.dart';

/// The longest text POST /speech/speak takes.
const maxSpokenChars = 1500;

/// Before the first voice use: explains that audio and read-aloud text go to Sarvam AI and asks once. True when the
/// user has agreed (now or before); the answer is kept on the phone and sent with every voice request.
Future<bool> ensureVoiceConsent(BuildContext context, WidgetRef ref) async {
  if (ref.read(settingsProvider).voiceConsent) return true;
  final l10n = context.l10n;
  final allowed = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      icon: const Icon(Icons.record_voice_over_outlined),
      title: Text(l10n.voiceConsentTitle),
      content: Text(l10n.voiceConsentBody),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(l10n.voiceConsentDecline)),
        FilledButton(onPressed: () => Navigator.of(context).pop(true), child: Text(l10n.voiceConsentAllow)),
      ],
    ),
  );
  if (allowed != true) {
    if (context.mounted) showMessage(context, l10n.voiceConsentDeclined);
    return false;
  }
  await ref.read(settingsProvider.notifier).setVoiceConsent(true);
  return true;
}

enum _ListenState { idle, loading, playing }

/// "Listen": reads [text] aloud in the app's language through POST /speech/speak. Tap again to stop. The clip keeps
/// playing if the button scrolls away; the page stops it when it closes.
class ListenButton extends ConsumerStatefulWidget {
  const ListenButton({super.key, required this.text});

  final String text;

  @override
  ConsumerState<ListenButton> createState() => _ListenButtonState();
}

class _ListenButtonState extends ConsumerState<ListenButton> {
  _ListenState _state = _ListenState.idle;

  Future<void> _toggle() async {
    final playback = ref.read(audioPlaybackProvider);
    if (_state == _ListenState.playing) {
      await playback.stop();
      return;
    }
    if (_state == _ListenState.loading || !await ensureVoiceConsent(context, ref)) return;
    if (!mounted) return;
    setState(() => _state = _ListenState.loading);
    try {
      final text = widget.text.length > maxSpokenChars ? widget.text.substring(0, maxSpokenChars) : widget.text;
      final clip = await ref.read(apiProvider).speak(text, language: ref.read(settingsProvider).locale, consent: true);
      if (!mounted) return;
      setState(() => _state = _ListenState.playing);
      await playback.play(clip.bytes, mimeType: clip.mimeType);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } on Exception {
      if (mounted) showMessage(context, context.l10n.errorGeneric);
    } finally {
      if (mounted) setState(() => _state = _ListenState.idle);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final playing = _state == _ListenState.playing;
    return TextButton.icon(
      style: TextButton.styleFrom(
        foregroundColor: SaathiColors.cyanDark,
        visualDensity: VisualDensity.compact,
        minimumSize: const Size(kMinTouchTarget, kMinTouchTarget),
      ),
      onPressed: _state == _ListenState.loading ? null : _toggle,
      icon: _state == _ListenState.loading
          ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
          : Icon(playing ? Icons.stop_circle_outlined : Icons.volume_up_outlined, size: 20),
      label: Text(playing ? l10n.voiceStop : l10n.voiceListen),
    );
  }
}
