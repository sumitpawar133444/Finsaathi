import 'dart:async';
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/foundation.dart';

import '../core/live_voice.dart';

/// The voice gateway's protocol (gemini/voice-gateway/voice_gateway/bridge.py): 16 kHz 16-bit mono PCM up in frames
/// of 20-100 ms, the agent's PCM down (24 kHz unless it says otherwise), JSON for everything else.
const inputFrameBytes = 3200; // 100 ms
const defaultOutputRate = 24000;
const _notSignedIn = 4401;
const _notConfigured = 1013;

enum VoiceStatus { idle, connecting, live, ended }

enum VoiceProblem { microphone, signIn, unavailable, dropped, failed }

enum VoiceRole { user, agent }

class TranscriptLine {
  TranscriptLine(this.role, this.text, {required this.isFinal});

  final VoiceRole role;
  String text;
  bool isFinal;
  bool interrupted = false;
}

/// The gateway's check of a spoken approval: it sent the user's final transcript to the pending approval itself, so
/// the app never posts it. [status] is the approval's status afterwards.
class VoiceApprovalCheck {
  const VoiceApprovalCheck({
    required this.approvalId,
    required this.matched,
    required this.heard,
    required this.missing,
    required this.extra,
    this.reason,
    this.status,
  });

  static VoiceApprovalCheck? fromMessage(Map<Object?, Object?> message) {
    final id = message['approval_id'];
    if (id is! String) return null;
    List<String> strings(Object? value) => value is List ? [for (final item in value) '$item'] : const [];
    return VoiceApprovalCheck(
      approvalId: id,
      matched: message['matched'] == true,
      reason: message['reason'] as String?,
      status: message['status'] as String?,
      heard: strings(message['heard']),
      missing: strings(message['missing']),
      extra: strings(message['extra']),
    );
  }

  final String approvalId;
  final bool matched;
  final String? reason;
  final String? status;
  final List<String> heard;
  final List<String> missing;
  final List<String> extra;
}

class _Session {
  _Session({required this.pushToTalk, required this.retried});

  final bool pushToTalk;
  final bool retried;
  VoiceConnection? connection;
  StreamSubscription<Uint8List>? mic;
  StreamSubscription<Object?>? socket;
  final pending = BytesBuilder(copy: false);
  bool micStarted = false;
  bool holding = false;
  bool ready = false;
  bool ended = false;
  int outputRate = defaultOutputRate;

  /// Not awaited: nothing depends on the cancellations finishing, and a cancel's future can complete in another zone.
  void cancel() {
    unawaited(mic?.cancel());
    unawaited(socket?.cancel());
  }
}

/// A live voice conversation with Saathi. The microphone streams 100 ms frames; the agent's voice plays as it arrives
/// and stops the moment the user talks over it. Push-to-talk (vad=manual) is the fallback for very noisy places: only
/// what is said while holding is sent.
class LiveVoiceController extends ChangeNotifier {
  LiveVoiceController({
    required this.mic,
    required this.player,
    required this.connect,
    required this.auth,
    required this.uriFor,
    DateTime Function()? clock,
  }) : _clock = clock ?? DateTime.now;

  final MicStream mic;
  final PcmPlayer player;
  final VoiceConnector connect;
  final VoiceAuth auth;
  final Uri Function({required bool pushToTalk}) uriFor;
  final DateTime Function() _clock;

  VoiceStatus status = VoiceStatus.idle;
  VoiceProblem? problem;
  bool pushToTalk = false;
  bool holding = false;
  bool agentSpeaking = false;
  bool hearing = false;
  int? latencyMs;
  final lines = <TranscriptLine>[];

  _Session? _session;
  DateTime? _playingUntil;
  Timer? _speakingTimer;
  bool _disposed = false;
  final _approvalChecks = StreamController<VoiceApprovalCheck>.broadcast();

  /// Spoken approvals the gateway checked, as they arrive.
  Stream<VoiceApprovalCheck> get approvalChecks => _approvalChecks.stream;

  /// Everything the user said in this conversation, for the form they came from.
  String get userText => lines
      .where((line) => line.role == VoiceRole.user && line.text.trim().isNotEmpty)
      .map((line) => line.text.trim())
      .join(' ');

  bool get active => status == VoiceStatus.connecting || status == VoiceStatus.live;

  void _changed() {
    if (!_disposed) notifyListeners();
  }

  Future<void> start({bool? withPushToTalk, bool retried = false}) async {
    if (_session != null || _disposed) return;
    final session = _session = _Session(pushToTalk: withPushToTalk ?? pushToTalk, retried: retried);
    problem = null;
    status = VoiceStatus.connecting;
    _changed();

    final audio = await mic.start();
    session.micStarted = audio != null;
    if (session.ended) {
      if (audio != null) await mic.stop();
      return;
    }
    if (audio == null) return _fail(session, VoiceProblem.microphone);
    final token = await auth.accessToken();
    if (session.ended) return;
    if (token == null) return _fail(session, VoiceProblem.signIn);

    await player.open(defaultOutputRate);
    if (session.ended) return;
    final connection = session.connection = connect(uriFor(pushToTalk: session.pushToTalk), token);
    session.mic = audio.listen((chunk) => _onMic(session, chunk));
    session.socket = connection.messages.listen(
      (message) => _onMessage(session, message),
      onError: (Object _) {},
      onDone: () => unawaited(_onClosed(session)),
    );
  }

  void _onMic(_Session session, Uint8List chunk) {
    if (session.ended) return;
    final sending = session.ready && (!session.pushToTalk || session.holding);
    if (!sending) {
      session.pending.clear();
      return;
    }
    session.pending.add(chunk);
    if (session.pending.length < inputFrameBytes) return;
    final bytes = session.pending.takeBytes();
    var offset = 0;
    for (; offset + inputFrameBytes <= bytes.length; offset += inputFrameBytes) {
      session.connection?.send(Uint8List.sublistView(bytes, offset, offset + inputFrameBytes));
    }
    if (offset < bytes.length) session.pending.add(Uint8List.sublistView(bytes, offset));
  }

  void _onMessage(_Session session, Object? message) {
    if (session.ended) return;
    if (message is List<int>) {
      _play(session, message is Uint8List ? message : Uint8List.fromList(message));
      return;
    }
    if (message is! String) return;
    final Object? decoded;
    try {
      decoded = jsonDecode(message);
    } on FormatException {
      return;
    }
    if (decoded is! Map) return;
    switch (decoded['type']) {
      case 'ready':
        final output = decoded['output'];
        session.outputRate = output is Map && output['sample_rate'] is int
            ? output['sample_rate'] as int
            : defaultOutputRate;
        if (session.outputRate != defaultOutputRate) unawaited(player.open(session.outputRate));
        session.ready = true;
        status = VoiceStatus.live;
      case 'audio_format':
        if (decoded['sample_rate'] case final int rate) {
          session.outputRate = rate;
          unawaited(player.open(rate));
        }
      case 'vad':
        hearing = decoded['state'] == 'speech_start';
      case 'transcript':
        final role = switch (decoded['role']) {
          'user' => VoiceRole.user,
          'agent' => VoiceRole.agent,
          _ => null,
        };
        if (role != null && decoded['text'] is String) {
          _addTranscript(role, decoded['text'] as String, isFinal: decoded['final'] == true);
        }
      case 'interrupted':
        _stopSpeaking();
        unawaited(player.flush());
        final open = lines.lastIndexWhere((line) => line.role == VoiceRole.agent && !line.isFinal);
        if (open >= 0) {
          lines[open]
            ..isFinal = true
            ..interrupted = true;
        }
      case 'turn_complete':
        final timing = decoded['timing'];
        if (timing is Map && timing['speech_end_to_first_audio_ms'] is int) {
          latencyMs = timing['speech_end_to_first_audio_ms'] as int;
        }
      case 'error':
        if (decoded['code'] == 'live_session_failed') problem = VoiceProblem.failed;
      case 'approval':
        final check = VoiceApprovalCheck.fromMessage(decoded);
        if (check != null) _approvalChecks.add(check);
        return;
      default:
        return;
    }
    _changed();
  }

  /// Partial pieces extend the speaker's open line; a final one replaces it with the full text.
  void _addTranscript(VoiceRole role, String text, {required bool isFinal}) {
    final open = lines.lastIndexWhere((line) => line.role == role && !line.isFinal);
    if (open < 0) {
      lines.add(TranscriptLine(role, text, isFinal: isFinal));
      return;
    }
    lines[open]
      ..text = isFinal ? text : lines[open].text + text
      ..isFinal = isFinal;
  }

  void _play(_Session session, Uint8List pcm) {
    player.play(pcm);
    final now = _clock();
    final starts = _playingUntil != null && _playingUntil!.isAfter(now) ? _playingUntil! : now;
    final micros = (pcm.length ~/ 2) * Duration.microsecondsPerSecond ~/ math.max(1, session.outputRate);
    _playingUntil = starts.add(Duration(microseconds: micros));
    _speakingTimer?.cancel();
    _speakingTimer = Timer(_playingUntil!.difference(now), () {
      agentSpeaking = false;
      _changed();
    });
    if (!agentSpeaking) {
      agentSpeaking = true;
      _changed();
    }
  }

  void _stopSpeaking() {
    _speakingTimer?.cancel();
    _playingUntil = null;
    agentSpeaking = false;
  }

  Future<void> _onClosed(_Session session) async {
    if (session.ended) return;
    final code = session.connection?.closeCode;
    final wasReady = session.ready;
    await _teardown(session);
    status = VoiceStatus.ended;
    if (code == _notSignedIn) {
      if (!session.retried && await auth.refresh()) {
        unawaited(start(withPushToTalk: session.pushToTalk, retried: true));
        return;
      }
      problem = VoiceProblem.signIn;
    } else if (code == _notConfigured) {
      problem = VoiceProblem.unavailable;
    } else if (code == 1011 || code == 4400) {
      problem = VoiceProblem.failed;
    } else {
      problem = wasReady ? VoiceProblem.dropped : VoiceProblem.unavailable;
    }
    _changed();
  }

  Future<void> _fail(_Session session, VoiceProblem why) async {
    await _teardown(session);
    status = VoiceStatus.ended;
    problem = why;
    _changed();
  }

  Future<void> _teardown(_Session session) async {
    if (session.ended) return;
    session.ended = true;
    if (identical(_session, session)) _session = null;
    holding = false;
    hearing = false;
    _stopSpeaking();
    session.cancel();
    if (session.micStarted) await mic.stop();
    await session.connection?.close();
    await player.close();
  }

  Future<void> stop() async {
    final session = _session;
    if (session == null) return;
    if (session.ready) session.connection?.send(jsonEncode({'type': 'close'}));
    await _teardown(session);
    status = VoiceStatus.ended;
    _changed();
  }

  void holdStart() {
    final session = _session;
    if (session == null || !session.pushToTalk || !session.ready || session.holding) return;
    // Talking over Saathi: stop its voice here at once rather than waiting for the server to say so.
    _stopSpeaking();
    unawaited(player.flush());
    session
      ..holding = true
      ..pending.clear();
    session.connection?.send(jsonEncode({'type': 'activity_start'}));
    holding = true;
    _changed();
  }

  void holdEnd() {
    final session = _session;
    if (session == null || !session.holding) return;
    session.holding = false;
    session.connection?.send(jsonEncode({'type': 'activity_end'}));
    holding = false;
    _changed();
  }

  /// Push-to-talk is fixed for a connection, so switching during a conversation reconnects.
  Future<void> setPushToTalk(bool on) async {
    pushToTalk = on;
    _changed();
    final session = _session;
    if (session == null) return;
    await _teardown(session);
    await start(withPushToTalk: on);
  }

  @override
  void dispose() {
    _disposed = true;
    final session = _session;
    if (session != null) unawaited(_teardown(session));
    _speakingTimer?.cancel();
    unawaited(_approvalChecks.close());
    super.dispose();
  }
}
