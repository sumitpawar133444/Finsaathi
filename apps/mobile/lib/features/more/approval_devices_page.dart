import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/approval.dart';
import '../../state/providers.dart';
import '../../state/session.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';

final _thisPhoneProvider = FutureProvider.autoDispose<String?>((ref) async {
  final me = ref.watch(sessionProvider).me;
  return me == null ? null : thisPhoneDeviceId(ref.watch(secureStoreProvider), me.id);
});

/// The phones whose keys can sign this user's approvals (G4), with a way to remove one (a lost phone).
class ApprovalDevicesPage extends ConsumerWidget {
  const ApprovalDevicesPage({super.key});

  Future<void> _revoke(BuildContext context, WidgetRef ref, ApprovalDevice device) async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.approvalDeviceRevokeConfirm,
      confirmLabel: l10n.approvalDeviceRevoke,
    );
    if (!ok || !context.mounted) return;
    try {
      await ref.read(apiProvider).revokeApprovalDevice(device.id);
      final me = ref.read(sessionProvider).me;
      if (me != null) {
        await forgetApprovalDevice(ref.read(secureStoreProvider), ref.read(approvalKeysProvider), me.id, device.id);
      }
      if (context.mounted) showMessage(context, l10n.approvalDeviceRevokedDone);
    } on ApiException catch (error) {
      if (context.mounted) showMessage(context, messageFor(context, error));
    } finally {
      ref
        ..invalidate(approvalDevicesProvider)
        ..invalidate(_thisPhoneProvider);
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final thisPhone = ref.watch(_thisPhoneProvider).value;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.approvalDevicesTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(approvalDevicesProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            Text(l10n.approvalDevicesSubtitle),
            const SizedBox(height: SaathiSpace.m),
            AsyncView<List<ApprovalDevice>>(
              value: ref.watch(approvalDevicesProvider),
              onRetry: () => ref.invalidate(approvalDevicesProvider),
              builder: (devices) => devices.isEmpty
                  ? Text(l10n.approvalDevicesEmpty)
                  : Column(
                      children: [
                        for (final device in devices)
                          _DeviceTile(
                            device: device,
                            thisPhone: device.id == thisPhone,
                            onRevoke: device.active ? () => _revoke(context, ref, device) : null,
                          ),
                      ],
                    ),
            ),
          ],
        ),
      ),
    );
  }
}

class _DeviceTile extends StatelessWidget {
  const _DeviceTile({required this.device, required this.thisPhone, this.onRevoke});

  final ApprovalDevice device;
  final bool thisPhone;
  final VoidCallback? onRevoke;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final details = [
      if (thisPhone) l10n.approvalDeviceThisPhone,
      if (device.createdAt != null) l10n.approvalDeviceAdded(formatDate(device.createdAt!, locale)),
      if (device.lastUsedAt != null) l10n.approvalDeviceLastUsed(formatDate(device.lastUsedAt!, locale)),
      if (!device.active) l10n.approvalDeviceRevoked,
    ];
    return SaathiCard(
      child: Row(
        children: [
          Icon(switch (device.platform) {
            'ios' => Icons.phone_iphone,
            'web' => Icons.key,
            _ => Icons.phone_android,
          }, color: device.active ? SaathiColors.navy : SaathiColors.muted),
          const SizedBox(width: SaathiSpace.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(device.label, style: const TextStyle(fontWeight: FontWeight.w700)),
                Text(details.join(' · '), style: const TextStyle(color: SaathiColors.muted)),
              ],
            ),
          ),
          if (onRevoke != null)
            TextButton(
              onPressed: onRevoke,
              style: TextButton.styleFrom(foregroundColor: SaathiColors.red),
              child: Text(l10n.approvalDeviceRevoke),
            ),
        ],
      ),
    );
  }
}
