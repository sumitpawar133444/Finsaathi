import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_pcm_sound/flutter_pcm_sound.dart';
import 'package:record/record.dart' hide IosAudioCategory;
import 'package:web_socket_channel/io.dart';

import 'config.dart';
import 'pinning.dart';

/// Microphone audio for live voice: 16 kHz, 16-bit little-endian mono PCM, in chunks of any size.
abstract interface class MicStream {
  /// Null when the microphone permission is refused.
  Future<Stream<Uint8List>?> start();

  Future<void> stop();
}

class DeviceMicStream implements MicStream {
  final _recorder = AudioRecorder();

  @override
  Future<Stream<Uint8List>?> start() async {
    if (!await _recorder.hasPermission()) return null;
    // Echo cancellation keeps Saathi's own voice out of the microphone (so it can't interrupt itself); noise
    // suppression and gain control help in hospital corridors. Android applies its echo canceller to the
    // voice-communication source in communication mode.
    // TODO(verify): on a device, that the echo canceller also removes flutter_pcm_sound's playback.
    return _recorder.startStream(
      const RecordConfig(
        encoder: AudioEncoder.pcm16bits,
        sampleRate: 16000,
        numChannels: 1,
        echoCancel: true,
        noiseSuppress: true,
        autoGain: true,
        androidConfig: AndroidRecordConfig(
          audioSource: AndroidAudioSource.voiceCommunication,
          audioManagerMode: AudioManagerMode.modeInCommunication,
        ),
      ),
    );
  }

  @override
  Future<void> stop() async {
    await _recorder.stop();
  }
}

/// Plays the agent's voice (16-bit little-endian mono PCM) as it arrives.
abstract interface class PcmPlayer {
  Future<void> open(int sampleRate);

  void play(Uint8List pcm);

  /// Drops everything queued, at once: the user spoke over Saathi.
  Future<void> flush();

  Future<void> close();
}

class DevicePcmPlayer implements PcmPlayer {
  int? _sampleRate;

  /// Native calls in order: a flush or close must not overtake the audio fed before it.
  Future<void> _queue = Future.value();

  Future<void> _run(Future<void> Function() step) => _queue = _queue.then((_) => step()).catchError((Object _) {});

  Future<void> _setup(int sampleRate) async {
    await FlutterPcmSound.setLogLevel(LogLevel.none);
    // playAndRecord: the microphone stays on while Saathi speaks.
    // TODO(verify): on an iPhone, that this category works alongside record's voice processing.
    await FlutterPcmSound.setup(
      sampleRate: sampleRate,
      channelCount: 1,
      iosAudioCategory: IosAudioCategory.playAndRecord,
    );
  }

  @override
  Future<void> open(int sampleRate) => _run(() async {
    if (_sampleRate == sampleRate) return;
    if (_sampleRate != null) await FlutterPcmSound.release();
    _sampleRate = sampleRate;
    await _setup(sampleRate);
  });

  @override
  void play(Uint8List pcm) {
    // TODO(verify): on a device, that feeding without a feed callback starts playback at once.
    unawaited(_run(() => FlutterPcmSound.feed(PcmArrayInt16(bytes: ByteData.sublistView(pcm)))));
  }

  @override
  Future<void> flush() => _run(() async {
    final sampleRate = _sampleRate;
    if (sampleRate == null) return;
    // flutter_pcm_sound has no way to drop queued audio; a fresh player starts silent.
    await FlutterPcmSound.release();
    await _setup(sampleRate);
  });

  @override
  Future<void> close() => _run(() async {
    if (_sampleRate == null) return;
    _sampleRate = null;
    await FlutterPcmSound.release();
  });
}

/// One live voice connection: text frames are JSON, binary frames are audio.
abstract interface class VoiceConnection {
  /// `String` (JSON) or `List<int>` (audio) messages; done when the connection closes.
  Stream<Object?> get messages;

  /// The server's close code, once [messages] is done.
  int? get closeCode;

  void send(Object message);

  Future<void> close();
}

typedef VoiceConnector = VoiceConnection Function(Uri uri, String accessToken);

class WebSocketVoiceConnection implements VoiceConnection {
  WebSocketVoiceConnection(this._channel);

  final IOWebSocketChannel _channel;

  @override
  Stream<Object?> get messages => _channel.stream.cast<Object?>();

  @override
  int? get closeCode => _channel.closeCode;

  @override
  void send(Object message) => _channel.sink.add(message);

  @override
  Future<void> close() async {
    await _channel.sink.close(1000);
  }
}

/// The gateway checks the 2.0 API's access token, sent as a header (never in the URL).
VoiceConnector webSocketVoiceConnector(AppConfig config) =>
    (uri, accessToken) => WebSocketVoiceConnection(
      IOWebSocketChannel.connect(
        uri,
        headers: {'Authorization': 'Bearer $accessToken'},
        pingInterval: const Duration(seconds: 20),
        connectTimeout: const Duration(seconds: 10),
        customClient: pinnedHttpClient(config.voiceCertPins),
      ),
    );

/// A current access token for the gateway, and a way to renew it when the gateway refuses it (close 4401).
abstract interface class VoiceAuth {
  Future<String?> accessToken();

  Future<bool> refresh();
}
