import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:audioplayers/audioplayers.dart';
import 'package:file_picker/file_picker.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

/// Records a short voice SOS. The file lives in the temp directory only until it is uploaded.
abstract interface class VoiceRecorder {
  /// False when the microphone permission is refused.
  Future<bool> start();

  /// The recording (AAC in an m4a container), or null if nothing was recorded.
  Future<List<int>?> stop();

  Future<void> cancel();
}

class DeviceVoiceRecorder implements VoiceRecorder {
  final _recorder = AudioRecorder();
  String? _path;

  @override
  Future<bool> start() async {
    if (!await _recorder.hasPermission()) return false;
    final dir = await getTemporaryDirectory();
    _path = '${dir.path}/sos_${DateTime.now().millisecondsSinceEpoch}.m4a';
    await _recorder.start(
      const RecordConfig(encoder: AudioEncoder.aacLc, numChannels: 1, sampleRate: 16000, bitRate: 32000),
      path: _path!,
    );
    return true;
  }

  @override
  Future<List<int>?> stop() async {
    final path = await _recorder.stop() ?? _path;
    _path = null;
    if (path == null) return null;
    final file = File(path);
    if (!file.existsSync()) return null;
    final bytes = await file.readAsBytes();
    await file.delete();
    return bytes.isEmpty ? null : bytes;
  }

  @override
  Future<void> cancel() async {
    await _recorder.cancel();
    _path = null;
  }
}

/// Plays read-aloud audio from memory; one clip at a time, nothing written to disk.
abstract interface class AudioPlayback {
  /// Plays [bytes] and completes when the clip ends or [stop] is called (also by the next [play]).
  Future<void> play(List<int> bytes, {required String mimeType});

  Future<void> stop();
}

class DeviceAudioPlayback implements AudioPlayback {
  AudioPlayer? _player;
  Completer<void>? _done;

  @override
  Future<void> play(List<int> bytes, {required String mimeType}) async {
    await stop();
    final player = _player ??= AudioPlayer();
    final done = _done = Completer<void>();
    final ended = player.onPlayerComplete.listen((_) {
      if (!done.isCompleted) done.complete();
    });
    try {
      await player.play(BytesSource(Uint8List.fromList(bytes), mimeType: mimeType));
      await done.future;
    } finally {
      await ended.cancel();
    }
  }

  @override
  Future<void> stop() async {
    final done = _done;
    _done = null;
    if (done != null && !done.isCompleted) done.complete();
    await _player?.stop();
  }
}

class PickedFile {
  const PickedFile({required this.bytes, required this.contentType});

  final List<int> bytes;
  final String contentType;
}

/// Photos of hospital estimates, bills and letters.
abstract interface class PhotoSource {
  Future<PickedFile?> takePhoto();
  Future<PickedFile?> pickFromGallery();
}

class DevicePhotoSource implements PhotoSource {
  final _picker = ImagePicker();

  @override
  Future<PickedFile?> takePhoto() => _pick(ImageSource.camera);

  @override
  Future<PickedFile?> pickFromGallery() => _pick(ImageSource.gallery);

  Future<PickedFile?> _pick(ImageSource source) async {
    final file = await _picker.pickImage(source: source, maxWidth: 2000, imageQuality: 80);
    if (file == null) return null;
    final bytes = await file.readAsBytes();
    final isPng = file.name.toLowerCase().endsWith('.png');
    return PickedFile(bytes: bytes, contentType: isPng ? 'image/png' : 'image/jpeg');
  }
}

class PickedDocument {
  const PickedDocument({required this.name, required this.bytes});

  final String name;
  final List<int> bytes;
}

/// A bank statement file the user chooses (PDF or CSV).
abstract interface class StatementPicker {
  /// Null when the user cancels.
  Future<PickedDocument?> pick();
}

class DeviceStatementPicker implements StatementPicker {
  @override
  Future<PickedDocument?> pick() async {
    final file = await FilePicker.pickFile(type: FileType.custom, allowedExtensions: const ['pdf', 'csv']);
    if (file == null) return null;
    return PickedDocument(name: file.name, bytes: await file.readAsBytes());
  }
}
