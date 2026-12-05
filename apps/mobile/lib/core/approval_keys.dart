import 'dart:convert';

import 'package:flutter/services.dart';

/// Why the hardware key could not sign. Each maps to one PlatformException code from the native side.
enum ApprovalKeyFailure {
  /// The user closed the biometric prompt.
  cancelled,

  /// Too many failed tries: biometrics are locked for a while.
  lockout,

  /// No strong biometric (Android BIOMETRIC_STRONG, Face ID or Touch ID) or no secure key storage on this phone.
  unavailable,

  /// The key no longer works (a fingerprint or face was added or removed): register this phone again.
  keyInvalidated,
  failed,
}

class ApprovalKeyException implements Exception {
  const ApprovalKeyException(this.failure, [this.message]);

  final ApprovalKeyFailure failure;
  final String? message;

  @override
  String toString() => 'ApprovalKeyException(${failure.name}): $message';
}

class KeyAvailability {
  const KeyAvailability({required this.available, this.reason});

  final bool available;
  final String? reason;
}

/// A new key pair: [publicKey] is base64 (SPKI DER on Android, the 65-byte X9.63 point on iOS) and [attestation]
/// the key's certificate chain as base64 DER, leaf first (empty on iOS).
class DeviceKey {
  const DeviceKey({required this.publicKey, this.attestation = const []});

  final String publicKey;
  final List<String> attestation;
}

/// The words on the system's biometric prompt.
class BiometricPromptText {
  const BiometricPromptText({required this.title, required this.subtitle, required this.cancel});

  final String title;
  final String subtitle;
  final String cancel;
}

/// An EC P-256 key that never leaves this phone and signs only after a strong biometric: the Android Keystore with
/// BiometricPrompt (BIOMETRIC_STRONG), or the iOS Secure Enclave with Face ID or Touch ID. The server verifies the
/// signatures against the public key the phone registered (plan §5 step 4).
abstract interface class ApprovalKeys {
  Future<KeyAvailability> isAvailable();

  /// Replaces any key under [alias]. [attestationChallenge] goes into the Android key attestation.
  Future<DeviceKey> createKey(String alias, {List<int>? attestationChallenge});

  /// Asks for the biometric, then signs the bytes in [payload] (standard base64) with SHA256withECDSA. Returns the
  /// DER signature, base64. Throws [ApprovalKeyException].
  Future<String> sign(String alias, String payload, BiometricPromptText prompt);

  Future<void> deleteKey(String alias);
}

/// The platform channel to MainActivity.kt (Android) and AppDelegate.swift (iOS).
class PlatformApprovalKeys implements ApprovalKeys {
  const PlatformApprovalKeys();

  static const channel = MethodChannel('in.finsaathi.app/approval_keys');

  static ApprovalKeyFailure _failure(String code) => switch (code) {
    'cancelled' => ApprovalKeyFailure.cancelled,
    'lockout' => ApprovalKeyFailure.lockout,
    'unavailable' => ApprovalKeyFailure.unavailable,
    'key_invalidated' => ApprovalKeyFailure.keyInvalidated,
    _ => ApprovalKeyFailure.failed,
  };

  Future<T> _call<T>(String method, [Map<String, Object?>? arguments]) async {
    try {
      final result = await channel.invokeMethod<T>(method, arguments);
      if (result == null) throw ApprovalKeyException(ApprovalKeyFailure.failed, '$method returned nothing');
      return result;
    } on PlatformException catch (error) {
      throw ApprovalKeyException(_failure(error.code), error.message);
    } on MissingPluginException {
      throw const ApprovalKeyException(ApprovalKeyFailure.unavailable, 'No approval key support on this platform');
    }
  }

  @override
  Future<KeyAvailability> isAvailable() async {
    try {
      final result = await _call<Map<Object?, Object?>>('isAvailable');
      return KeyAvailability(available: result['available'] == true, reason: result['reason'] as String?);
    } on ApprovalKeyException catch (error) {
      return KeyAvailability(available: false, reason: error.message);
    }
  }

  @override
  Future<DeviceKey> createKey(String alias, {List<int>? attestationChallenge}) async {
    final result = await _call<Map<Object?, Object?>>('createKey', {
      'alias': alias,
      if (attestationChallenge != null) 'attestationChallenge': base64Encode(attestationChallenge),
    });
    return DeviceKey(
      publicKey: result['publicKey']! as String,
      attestation: [for (final cert in (result['attestation'] as List?) ?? const []) '$cert'],
    );
  }

  @override
  Future<String> sign(String alias, String payload, BiometricPromptText prompt) async {
    final result = await _call<Map<Object?, Object?>>('sign', {
      'alias': alias,
      'payload': payload,
      'title': prompt.title,
      'subtitle': prompt.subtitle,
      'cancel': prompt.cancel,
    });
    return result['signature']! as String;
  }

  @override
  Future<void> deleteKey(String alias) async {
    try {
      await channel.invokeMethod<void>('deleteKey', {'alias': alias});
    } on MissingPluginException {
      // Nothing was ever stored here.
    } on PlatformException {
      // Best effort: a fresh registration replaces the key anyway.
    }
  }
}
