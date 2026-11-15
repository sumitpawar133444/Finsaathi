import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/biometrics.dart';
import 'providers.dart';
import 'settings.dart';

/// Locked at start and after a minute in the background, when the biometric lock is on (spec §10).
final appLockProvider = NotifierProvider<AppLockController, bool>(AppLockController.new);

class AppLockController extends Notifier<bool> {
  static const relockAfter = Duration(minutes: 1);

  @override
  bool build() => ref.read(settingsProvider).biometricLock;

  void lock() {
    if (ref.read(settingsProvider).biometricLock) state = true;
  }

  /// Phones with no screen lock cannot be locked by the app, so they stay open.
  Future<void> unlock(String reason) async {
    final result = await ref.read(biometricsProvider).confirm(reason);
    if (result != GateResult.failed) state = false;
  }
}
