import 'package:flutter/services.dart';
import 'package:local_auth/local_auth.dart';

enum GateResult {
  /// The person confirmed with fingerprint, face or the device PIN.
  passed,

  /// They cancelled or failed.
  failed,

  /// This phone has no screen lock, so the app asks for an in-app confirmation instead.
  unavailable,
}

/// Biometric confirmation for opening the app and for approvals (spec §10).
abstract interface class Biometrics {
  Future<GateResult> confirm(String reason);
}

class DeviceBiometrics implements Biometrics {
  DeviceBiometrics([LocalAuthentication? auth]) : _auth = auth ?? LocalAuthentication();

  final LocalAuthentication _auth;

  @override
  Future<GateResult> confirm(String reason) async {
    try {
      if (!await _auth.isDeviceSupported()) return GateResult.unavailable;
      final ok = await _auth.authenticate(localizedReason: reason, persistAcrossBackgrounding: true);
      return ok ? GateResult.passed : GateResult.failed;
    } on PlatformException {
      return GateResult.failed;
    } on LocalAuthException catch (error) {
      return error.code == LocalAuthExceptionCode.noBiometricHardware ||
              error.code == LocalAuthExceptionCode.noCredentialsSet
          ? GateResult.unavailable
          : GateResult.failed;
    }
  }
}
