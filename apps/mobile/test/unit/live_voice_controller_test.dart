import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/core/config.dart';
import 'package:saathi/state/live_voice.dart';

import '../support/fakes.dart';

/// Live voice against the voice gateway's protocol (gemini/voice-gateway/voice_gateway/bridge.py), with a fake
/// microphone, speaker and server.
class Rig {
  final mic = FakeMic();
  final player = FakePcmPlayer();
  final server = FakeVoiceServer();
  final auth = FakeVoiceAuth();
  late final controller = LiveVoiceController(
    mic: mic,
    player: player,
    connect: server.connect,
    auth: auth,
    uriFor: const AppConfig(apiBaseUrl: 'http://test', voiceBaseUrl: 'https://voice.test').voiceUri,
  );

  FakeVoiceConnection get socket => server.last;

  /// Lets queued stream events and microtasks run.
  Future<void> settle() async {
    for (var i = 0; i < 5; i++) {
      await Future<void>.delayed(Duration.zero);
    }
  }

  Future<FakeVoiceConnection> live() async {
    await controller.start();
    await settle();
    socket.accept();
    await settle();
    return socket;
  }
}

void main() {
  late Rig rig;

  setUp(() => rig = Rig());
  tearDown(() => rig.controller.dispose());

  test('connects with the access token and streams 100 ms frames only once the server is ready', () async {
    await rig.controller.start();
    await rig.settle();
    expect(rig.socket.uri.toString(), 'wss://voice.test/ws/voice');
    expect(rig.socket.token, 'test-access');
    expect(rig.controller.status, VoiceStatus.connecting);

    rig.mic.speak();
    await rig.settle();
    expect(rig.socket.frames, isEmpty);

    rig.socket.accept();
    await rig.settle();
    expect(rig.controller.status, VoiceStatus.live);
    for (var i = 0; i < 5; i++) {
      rig.mic.speak(1000);
    }
    await rig.settle();
    expect(rig.socket.frames, [3200], reason: '5000 bytes make one full frame; the rest waits for more');
    rig.mic.speak(1400);
    await rig.settle();
    expect(rig.socket.frames, [3200, 3200]);
  });

  test('builds the transcript from partial and final pieces, and keeps what the user said', () async {
    final socket = await rig.live();
    socket
      ..json({'type': 'transcript', 'role': 'user', 'text': 'Aai hospital mein hai', 'final': true})
      ..json({'type': 'transcript', 'role': 'agent', 'text': 'Aai, ', 'final': false})
      ..json({'type': 'transcript', 'role': 'agent', 'text': 'kaunsa hospital?', 'final': false});
    await rig.settle();
    expect(rig.controller.lines.last.text, 'Aai, kaunsa hospital?');
    expect(rig.controller.lines.last.isFinal, isFalse);

    socket
      ..json({'type': 'transcript', 'role': 'agent', 'text': 'Aai, kaunsa hospital?', 'final': true})
      ..json({'type': 'transcript', 'role': 'user', 'text': 'City Care', 'final': true})
      ..json({
        'type': 'turn_complete',
        'timing': {'turn': 1, 'speech_end_to_first_audio_ms': 632, 'speech_end_source': 'server_vad'},
      });
    await rig.settle();
    expect(
      [for (final line in rig.controller.lines) (line.role, line.text, line.isFinal)],
      [
        (VoiceRole.user, 'Aai hospital mein hai', true),
        (VoiceRole.agent, 'Aai, kaunsa hospital?', true),
        (VoiceRole.user, 'City Care', true),
      ],
    );
    expect(rig.controller.userText, 'Aai hospital mein hai City Care');
    expect(rig.controller.latencyMs, 632);
  });

  test("plays the agent's voice and silences it the moment the user talks over it", () async {
    final socket = await rig.live();
    socket
      ..json({'type': 'transcript', 'role': 'agent', 'text': 'Pehle main', 'final': false})
      ..audio(48000);
    await rig.settle();
    expect(rig.player.played, [48000]);
    expect(rig.controller.agentSpeaking, isTrue);

    socket
      ..json({'type': 'vad', 'state': 'speech_start'})
      ..json({'type': 'interrupted'});
    await rig.settle();
    expect(rig.player.flushes, 1);
    expect(rig.controller.agentSpeaking, isFalse);
    expect(rig.controller.hearing, isTrue);
    expect(rig.controller.lines.single.interrupted, isTrue);
  });

  test('switches to push-to-talk by reconnecting with vad=manual, and sends audio only while held', () async {
    final first = await rig.live();
    await rig.controller.setPushToTalk(true);
    await rig.settle();
    expect(first.closed, isTrue);
    expect(rig.server.connections, hasLength(2));
    final socket = rig.socket;
    expect(socket.uri.queryParameters, {'vad': 'manual'});
    socket.accept();
    await rig.settle();

    rig.mic.speak();
    await rig.settle();
    expect(socket.frames, isEmpty);

    rig.controller.holdStart();
    rig.mic
      ..speak()
      ..speak();
    await rig.settle();
    rig.controller.holdEnd();
    rig.mic.speak();
    await rig.settle();

    expect(socket.sent.map((item) => item is String ? item : 'audio'), [
      '{"type":"activity_start"}',
      'audio',
      'audio',
      '{"type":"activity_end"}',
    ]);
    expect(rig.player.flushes, 1, reason: 'pressing to talk silences Saathi at once');
  });

  test('explains each way a session can end', () async {
    for (final (code, problem) in [
      (1013, VoiceProblem.unavailable),
      (1011, VoiceProblem.failed),
      (4400, VoiceProblem.failed),
      (1006, VoiceProblem.dropped),
    ]) {
      final socket = await rig.live();
      socket.hangUp(code);
      await rig.settle();
      expect((code, rig.controller.status, rig.controller.problem), (code, VoiceStatus.ended, problem));
    }
  });

  test('renews the session once when the gateway says not signed in, then asks the user to sign in', () async {
    await rig.live();
    rig.socket.hangUp(4401);
    await rig.settle();
    expect(rig.auth.refreshes, 1);
    expect(rig.server.connections, hasLength(2));

    rig.socket.hangUp(4401);
    await rig.settle();
    expect(rig.server.connections, hasLength(2));
    expect(rig.controller.problem, VoiceProblem.signIn);
  });

  test("hands on the gateway's check of a spoken approval, and sends nothing back", () async {
    final socket = await rig.live();
    final checks = <VoiceApprovalCheck>[];
    final listening = rig.controller.approvalChecks.listen(checks.add);
    addTearDown(listening.cancel);
    socket.json({
      'type': 'approval',
      'approval_id': 'appr-1',
      'matched': false,
      'reason': 'amount_missing',
      'status': 'awaiting_spoken',
      'heard': ['20000.00'],
      'missing': ['30000.00'],
      'extra': <String>[],
    });
    await rig.settle();
    final check = checks.single;
    expect(
      (check.approvalId, check.matched, check.reason, check.status),
      ('appr-1', false, 'amount_missing', 'awaiting_spoken'),
    );
    expect(
      [check.heard, check.missing, check.extra],
      [
        ['20000.00'],
        ['30000.00'],
        <String>[],
      ],
    );
    expect(socket.controls, isEmpty);
  });

  test('a refused microphone opens no connection', () async {
    rig.mic.allowed = false;
    await rig.controller.start();
    await rig.settle();
    expect(rig.server.connections, isEmpty);
    expect(rig.controller.problem, VoiceProblem.microphone);
  });

  test('ending says goodbye to the server and turns the microphone off', () async {
    final socket = await rig.live();
    await rig.controller.stop();
    expect(socket.controls, [
      {'type': 'close'},
    ]);
    expect(socket.closed, isTrue);
    expect(rig.mic.on, isFalse);
    expect(rig.player.sampleRate, isNull);
    expect(rig.controller.status, VoiceStatus.ended);
  });
}
