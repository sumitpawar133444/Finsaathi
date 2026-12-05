import 'dart:async';
import 'dart:typed_data';

import 'package:audioplayers/audioplayers.dart';
import 'package:file_picker/file_picker.dart';
import 'package:image_picker/image_picker.dart';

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
