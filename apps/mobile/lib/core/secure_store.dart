import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Small secrets (tokens, the vault key) in the platform keystore. Never in shared preferences or logs.
abstract interface class SecureStore {
  Future<String?> read(String key);
  Future<void> write(String key, String? value);
}

class DeviceSecureStore implements SecureStore {
  const DeviceSecureStore([this._storage = const FlutterSecureStorage()]);

  final FlutterSecureStorage _storage;

  @override
  Future<String?> read(String key) => _storage.read(key: key);

  @override
  Future<void> write(String key, String? value) =>
      value == null ? _storage.delete(key: key) : _storage.write(key: key, value: value);
}

class MemorySecureStore implements SecureStore {
  MemorySecureStore([Map<String, String>? initial]) : _values = {...?initial};

  final Map<String, String> _values;

  @override
  Future<String?> read(String key) async => _values[key];

  @override
  Future<void> write(String key, String? value) async {
    if (value == null) {
      _values.remove(key);
    } else {
      _values[key] = value;
    }
  }
}

/// The signed-in session's tokens.
class TokenStore {
  const TokenStore(this._store);

  static const _access = 'auth.access_token';
  static const _refresh = 'auth.refresh_token';

  final SecureStore _store;

  Future<String?> accessToken() => _store.read(_access);
  Future<String?> refreshToken() => _store.read(_refresh);

  Future<void> save({required String access, required String refresh}) async {
    await _store.write(_access, access);
    await _store.write(_refresh, refresh);
  }

  Future<void> clear() async {
    await _store.write(_access, null);
    await _store.write(_refresh, null);
  }
}
