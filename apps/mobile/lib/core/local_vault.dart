import 'dart:convert';
import 'dart:io';

import 'package:cryptography/cryptography.dart';

import 'secure_store.dart';

/// Named blobs kept encrypted on the phone.
abstract interface class EncryptedStore {
  Future<void> putBytes(String name, List<int> data);
  Future<List<int>?> getBytes(String name);
  Future<void> putJson(String name, Object? value);
  Future<Object?> getJson(String name);
  Future<void> delete(String name);

  /// Removes every file and the key, so nothing left behind can be read (account deletion).
  Future<void> wipe();
}

/// An encrypted folder on the phone: emergency-vault documents and the last copy of each case, readable offline
/// (spec §6.4, §10). AES-256-GCM with a random key kept in the platform keystore; each file's name is bound in
/// as associated data, so files cannot be swapped.
class LocalVault implements EncryptedStore {
  LocalVault({required this._keys, required this._directory});

  static const _keyName = 'vault.key.v1';
  static final _name = RegExp(r'^[a-z0-9_-]{1,80}$');

  final SecureStore _keys;
  final Future<Directory> Function() _directory;
  final _algorithm = AesGcm.with256bits();
  SecretKey? _key;

  Future<SecretKey> _secretKey() async {
    if (_key != null) return _key!;
    final stored = await _keys.read(_keyName);
    if (stored != null) return _key = SecretKey(base64.decode(stored));
    final fresh = await _algorithm.newSecretKey();
    await _keys.write(_keyName, base64.encode(await fresh.extractBytes()));
    return _key = fresh;
  }

  Future<File> _file(String name) async {
    if (!_name.hasMatch(name)) throw ArgumentError.value(name, 'name', 'use a-z, 0-9, _ and -');
    final dir = await _directory();
    return File('${dir.path}${Platform.pathSeparator}$name.bin');
  }

  @override
  Future<void> putBytes(String name, List<int> data) async {
    final box = await _algorithm.encrypt(data, secretKey: await _secretKey(), aad: utf8.encode(name));
    final file = await _file(name);
    await file.parent.create(recursive: true);
    await file.writeAsBytes(box.concatenation(), flush: true);
  }

  @override
  Future<List<int>?> getBytes(String name) async {
    final file = await _file(name);
    if (!file.existsSync()) return null;
    final box = SecretBox.fromConcatenation(
      await file.readAsBytes(),
      nonceLength: _algorithm.nonceLength,
      macLength: _algorithm.macAlgorithm.macLength,
    );
    try {
      return await _algorithm.decrypt(box, secretKey: await _secretKey(), aad: utf8.encode(name));
    } on SecretBoxAuthenticationError {
      return null;
    }
  }

  @override
  Future<void> putJson(String name, Object? value) => putBytes(name, utf8.encode(jsonEncode(value)));

  @override
  Future<Object?> getJson(String name) async {
    final bytes = await getBytes(name);
    return bytes == null ? null : jsonDecode(utf8.decode(bytes));
  }

  @override
  Future<void> delete(String name) async {
    final file = await _file(name);
    if (file.existsSync()) await file.delete();
  }

  @override
  Future<void> wipe() async {
    await _keys.write(_keyName, null);
    _key = null;
    final dir = await _directory();
    if (!dir.existsSync()) return;
    for (final entity in dir.listSync()) {
      if (entity is File && entity.path.endsWith('.bin')) await entity.delete();
    }
  }
}
