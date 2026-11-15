import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/biometrics.dart';
import '../state/providers.dart';
import 'common.dart';

/// Every approval asks for biometrics first (spec §10). Returns the method to record with the approval, or null
/// if the person did not approve.
Future<String?> confirmApproval(BuildContext context, WidgetRef ref) async {
  final l10n = context.l10n;
  final result = await ref.read(biometricsProvider).confirm(l10n.approvalReason);
  if (!context.mounted) return null;
  switch (result) {
    case GateResult.passed:
      return 'biometric';
    case GateResult.unavailable:
      final ok = await confirmDialog(
        context,
        title: l10n.approvalConfirmTitle,
        message: l10n.approvalConfirmBody,
        confirmLabel: l10n.approve,
      );
      return ok ? 'tap' : null;
    case GateResult.failed:
      showMessage(context, l10n.approvalCancelled);
      return null;
  }
}
