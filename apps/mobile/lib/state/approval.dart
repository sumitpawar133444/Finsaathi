import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../api/models.dart';
import '../api/saathi_api.dart';
import '../core/approval_keys.dart';
import '../core/secure_store.dart';
import 'live_voice.dart';

/// Where an approval stands for the person holding this phone.
enum ApprovalStage {
  /// Loans: read and accept the Key Fact Statement.
  kfs,

  /// Say "haan, approve" and the amounts; the server checks the words.
  spoken,

  /// Sign with this phone's key after a strong biometric.
  device,

  /// Carried out.
  done,

  /// Cancelled (too many spoken tries) or expired: nothing was done; start again.
  ended,

  /// Someone else must approve (the account owner, on their own phone).
  otherApprover,
}

enum ApprovalIssue {
  biometricUnavailable,
  biometricLockout,
  biometricCancelled,

  /// The key stopped working (biometrics changed): register this phone again.
  keyInvalidated,

  /// The server did not accept the signature: register this phone again.
  signatureRefused,

  /// The challenge expired or was used: try again for a fresh one.
  challengeStale,
  failed,
}

/// This phone's registered approval key: the server's device id and the key's alias in the keystore.
class _LocalDevice {
  const _LocalDevice(this.id, this.alias);

  final String id;
  final String alias;
}

/// Drives one approval the server prepared (plan §5): the Key Fact Statement, the spoken confirmation (checked by the
/// server, from live voice or, in debug builds, typed), then this phone's hardware key signs the server's challenge
/// after a strong biometric. Every amount shown comes from the server; this never computes or changes one.
class ApprovalController extends ChangeNotifier {
  ApprovalController({
    required this._approval,
    required this.api,
    required this.keys,
    required this.store,
    required this.userId,
    required this.platform,
    this.pollEvery = const Duration(milliseconds: 1500),
  }) {
    _sync();
  }

  final SaathiApi api;
  final ApprovalKeys keys;
  final SecureStore store;

  /// The signed-in user: the approval needs [ApprovalView.requiredApproverUserId] to be them.
  final String userId;

  /// android or ios: the kind of key this phone registers.
  final String platform;

  /// How often the approval is re-read while waiting for the spoken confirmation.
  final Duration pollEvery;

  ApprovalView _approval;
  ApprovalView get approval => _approval;

  /// The body the journey endpoint used to return, once the actions ran.
  Json? result;

  /// The last spoken check: what the server heard against the amounts it expected.
  SpokenCheck? lastCheck;
  bool busy = false;
  ApprovalIssue? issue;

  /// The server's message for [ApprovalIssue.failed], or other error to show.
  Object? error;

  bool _otherApprover = false;
  bool _disposed = false;
  Timer? _poll;

  String get _deviceKey => _deviceKeyFor(userId);

  ApprovalStage get stage {
    if (result != null || _approval.status == 'executed') return ApprovalStage.done;
    if (_approval.status == 'cancelled' || _approval.status == 'expired') return ApprovalStage.ended;
    if (_otherApprover || _approval.requiredApproverUserId != userId) return ApprovalStage.otherApprover;
    return switch (_approval.status) {
      'awaiting_kfs' => ApprovalStage.kfs,
      'awaiting_spoken' => ApprovalStage.spoken,
      _ => ApprovalStage.device,
    };
  }

  void _changed() {
    if (!_disposed) notifyListeners();
  }

  void _set(ApprovalView next) {
    _approval = next;
    _sync();
  }

  /// Polls while the spoken confirmation is awaited (the voice gateway checks it on the server).
  void _sync() {
    final waiting = stage == ApprovalStage.spoken && !_disposed;
    if (waiting && _poll == null) {
      _poll = Timer.periodic(pollEvery, (_) => unawaited(refresh()));
    } else if (!waiting) {
      _poll?.cancel();
      _poll = null;
    }
  }

  /// Re-reads the approval; tells listeners only when something changed.
  Future<void> refresh() async {
    try {
      final next = await api.approval(_approval.id);
      if (_disposed) return;
      final changed = next.status != _approval.status || next.spokenAttempts != _approval.spokenAttempts;
      _set(next);
      if (changed) _changed();
    } on ApiException {
      // The next poll tries again.
    }
  }

  Future<void> _run(Future<void> Function() step) async {
    if (busy) return;
    busy = true;
    issue = null;
    error = null;
    _changed();
    try {
      await step();
    } on ApprovalKeyException catch (failure) {
      issue = switch (failure.failure) {
        ApprovalKeyFailure.cancelled => ApprovalIssue.biometricCancelled,
        ApprovalKeyFailure.lockout => ApprovalIssue.biometricLockout,
        ApprovalKeyFailure.unavailable => ApprovalIssue.biometricUnavailable,
        ApprovalKeyFailure.keyInvalidated => ApprovalIssue.keyInvalidated,
        ApprovalKeyFailure.failed => ApprovalIssue.failed,
      };
    } on ApiException catch (failure) {
      await _apiFailure(failure);
    } finally {
      busy = false;
      _sync();
      _changed();
    }
  }

  Future<void> _apiFailure(ApiException failure) async {
    switch (failure.code) {
      case 'approver_mismatch':
        _otherApprover = true;
      case 'approval_state' || 'kfs_required':
        await refresh();
        if (stage != ApprovalStage.ended) {
          issue = ApprovalIssue.failed;
          error = failure;
        }
      case 'challenge':
        issue = ApprovalIssue.challengeStale;
      case 'signature':
        issue = ApprovalIssue.signatureRefused;
      default:
        issue = ApprovalIssue.failed;
        error = failure;
    }
  }

  /// The user read the Key Fact Statement and accepts it.
  Future<void> acceptKfs() => _run(() async => _set(await api.acknowledgeKfs(_approval.id)));

  /// The voice gateway checked what the user said. Ignores checks for other approvals.
  void voiceCheck(VoiceApprovalCheck check) {
    if (_disposed || check.approvalId != _approval.id) return;
    lastCheck = SpokenCheck(
      matched: check.matched,
      reason: check.reason,
      heard: check.heard,
      missing: check.missing,
      extra: check.extra,
    );
    if (check.status != null && check.status != _approval.status) _set(_approval.withStatus(check.status!));
    _changed();
    unawaited(refresh());
  }

  /// Debug builds only: the typed confirmation, checked by the same server code as live voice.
  Future<void> confirmTyped(String transcript) {
    assert(kDebugMode, 'typed approval is a debug fallback');
    return _run(() async {
      final check = await api.confirmSpoken(_approval.id, transcript);
      lastCheck = check;
      if (check.approval != null) _set(check.approval!);
    });
  }

  /// Registers this phone's key if needed, then signs the server's challenge after the biometric. [register] and
  /// [sign] are the biometric prompt's words for each; [label] names this phone in the device list.
  Future<void> approveOnDevice({
    required BiometricPromptText register,
    required BiometricPromptText sign,
    required String label,
  }) => _run(() async {
    final availability = await keys.isAvailable();
    if (!availability.available) {
      issue = ApprovalIssue.biometricUnavailable;
      return;
    }
    var device = await _activeDevice() ?? await _register(register, label);
    SigningChallenge started;
    try {
      started = await api.approvalChallenge(_approval.id, device.id);
    } on ApiException catch (failure) {
      if (failure.code != 'device_mismatch') rethrow;
      // Revoked from another phone or the website: this key is no longer registered.
      await _forget(device);
      device = await _register(register, label);
      started = await api.approvalChallenge(_approval.id, device.id);
    }
    final signature = await keys.sign(device.alias, started.payload, sign);
    final outcome = await api.submitApprovalSignature(
      _approval.id,
      deviceId: device.id,
      challenge: started.challenge,
      signature: signature,
    );
    result = outcome.result;
    _set(outcome.approval);
  });

  /// After the key stopped working or its signature was refused: a new key, registered, then the approval signed.
  Future<void> registerAgainAndApprove({
    required BiometricPromptText register,
    required BiometricPromptText sign,
    required String label,
  }) async {
    final device = await _localDevice();
    if (device != null) {
      try {
        await api.revokeApprovalDevice(device.id);
      } on ApiException {
        // Already revoked, or offline: the new registration stands on its own.
      }
      await _forget(device);
    }
    await approveOnDevice(register: register, sign: sign, label: label);
  }

  Future<_LocalDevice?> _localDevice() async {
    final raw = await store.read(_deviceKey);
    if (raw == null) return null;
    final json = jsonDecode(raw) as Map;
    return _LocalDevice(json['id'] as String, json['alias'] as String);
  }

  /// This phone's registration, if the server still has it active.
  Future<_LocalDevice?> _activeDevice() async {
    final device = await _localDevice();
    if (device == null) return null;
    final registered = await api.approvalDevices();
    if (registered.any((row) => row.id == device.id && row.active)) return device;
    await _forget(device);
    return null;
  }

  Future<void> _forget(_LocalDevice device) async {
    await store.write(_deviceKey, null);
    await keys.deleteKey(device.alias);
  }

  /// A new hardware key; its first signature (over the server's registration payload) proves it to the server.
  Future<_LocalDevice> _register(BiometricPromptText prompt, String label) async {
    final alias = 'in.finsaathi.approval.$userId';
    final started = await api.deviceRegistrationChallenge(platform);
    final key = await keys.createKey(
      alias,
      attestationChallenge: base64Url.decode(base64Url.normalize(started.challenge)),
    );
    final proof = await keys.sign(alias, started.payload, prompt);
    final device = await api.registerApprovalDevice(
      platform: platform,
      challenge: started.challenge,
      label: label,
      publicKey: key.publicKey,
      proof: proof,
      attestation: key.attestation.isEmpty ? null : key.attestation,
    );
    await store.write(_deviceKey, jsonEncode({'id': device.id, 'alias': alias}));
    return _LocalDevice(device.id, alias);
  }

  @override
  void dispose() {
    _disposed = true;
    _poll?.cancel();
    _poll = null;
    super.dispose();
  }
}

/// Where this phone keeps its registration for [userId]: {"id": device id, "alias": keystore alias}.
String _deviceKeyFor(String userId) => 'approval.device.$userId';

/// The server id of this phone's own approval key for [userId], if it registered one.
Future<String?> thisPhoneDeviceId(SecureStore store, String userId) async {
  final raw = await store.read(_deviceKeyFor(userId));
  return raw == null ? null : (jsonDecode(raw) as Map)['id'] as String?;
}

/// Forgets this phone's key for [userId] after its device [deviceId] was revoked from the device list.
Future<void> forgetApprovalDevice(SecureStore store, ApprovalKeys keys, String userId, String deviceId) async {
  final raw = await store.read(_deviceKeyFor(userId));
  if (raw == null) return;
  final json = jsonDecode(raw) as Map;
  if (json['id'] != deviceId) return;
  await store.write(_deviceKeyFor(userId), null);
  await keys.deleteKey(json['alias'] as String);
}
