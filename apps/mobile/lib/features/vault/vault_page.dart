import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/media.dart';
import '../../core/offline.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import 'vault_controller.dart';

String docTypeLabel(BuildContext context, String type) {
  final l10n = context.l10n;
  return switch (type) {
    'health_policy' => l10n.doc_health_policy,
    'prescription' => l10n.doc_prescription,
    'discharge_summary' => l10n.doc_discharge_summary,
    'kyc_masked' => l10n.doc_kyc_masked,
    'nominee_details' => l10n.doc_nominee_details,
    'settlement_letter' => l10n.doc_settlement_letter,
    'estimate' => l10n.doc_estimate,
    'bill' => l10n.doc_bill,
    _ => l10n.doc_other,
  };
}

/// Emergency vault (spec §6.4): the family's documents, encrypted, with a copy on this phone for offline use.
class VaultPage extends ConsumerWidget {
  const VaultPage({super.key});

  Future<void> _run(BuildContext context, Future<void> Function() action) async {
    try {
      await action();
    } on ApiException catch (error) {
      if (context.mounted) showMessage(context, messageFor(context, error));
    }
  }

  Future<void> _add(BuildContext context, WidgetRef ref) async {
    final l10n = context.l10n;
    final choice = await showModalBottomSheet<(String, bool)>(
      context: context,
      showDragHandle: true,
      builder: (context) => SafeArea(
        child: ListView(
          shrinkWrap: true,
          children: [
            for (final type in vaultDocTypes) ...[
              ListTile(
                leading: const Icon(Icons.photo_camera_outlined),
                title: Text(docTypeLabel(context, type)),
                subtitle: Text(l10n.takePhoto),
                onTap: () => Navigator.of(context).pop((type, true)),
              ),
              ListTile(
                leading: const Icon(Icons.photo_library_outlined),
                title: Text(docTypeLabel(context, type)),
                subtitle: Text(l10n.fromGallery),
                onTap: () => Navigator.of(context).pop((type, false)),
              ),
            ],
          ],
        ),
      ),
    );
    if (choice == null) return;
    final (type, camera) = choice;
    final source = ref.read(photoSourceProvider);
    final PickedFile? file = camera ? await source.takePhoto() : await source.pickFromGallery();
    if (file == null || !context.mounted) return;
    await _run(
      context,
      () => ref.read(vaultProvider.notifier).upload(bytes: file.bytes, contentType: file.contentType, docType: type),
    );
  }

  Future<void> _open(BuildContext context, WidgetRef ref, VaultDoc document) async {
    final bytes = await ref.read(offlineVaultProvider).copyOf(document);
    if (bytes == null || !context.mounted) return;
    final title = document.title ?? docTypeLabel(context, document.docType);
    await showDialog<void>(
      context: context,
      builder: (context) => Dialog.fullscreen(
        child: Scaffold(
          appBar: AppBar(title: Text(title), leading: const CloseButton()),
          body: document.isImage
              ? InteractiveViewer(child: Center(child: Image.memory(Uint8List.fromList(bytes))))
              : Padding(
                  padding: const EdgeInsets.all(SaathiSpace.xl),
                  child: Column(
                    children: [
                      const Icon(Icons.picture_as_pdf, size: 72, color: SaathiColors.red),
                      const SizedBox(height: SaathiSpace.l),
                      Text(context.l10n.pdfSavedOffline((bytes.length / 1024).toStringAsFixed(1))),
                    ],
                  ),
                ),
        ),
      ),
    );
  }

  Future<void> _share(BuildContext context, WidgetRef ref, VaultDoc document) async {
    final l10n = context.l10n;
    final family = await ref.read(familyProvider.future);
    final already = {for (final share in document.sharedWith) share.memberUserId};
    final candidates = family.members.where((m) => m.isActive && !already.contains(m.userId)).toList();
    if (!context.mounted) return;
    if (candidates.isEmpty) {
      showMessage(context, l10n.noOneToShareWith);
      return;
    }
    final memberId = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text(l10n.shareWith),
        children: [
          for (final member in candidates)
            ListTile(
              title: Text(member.name ?? member.relation),
              subtitle: Text(member.relation),
              onTap: () => Navigator.of(context).pop(member.userId),
            ),
        ],
      ),
    );
    if (memberId != null && context.mounted) {
      await _run(context, () => ref.read(vaultProvider.notifier).share(document, memberId));
    }
  }

  Future<void> _delete(BuildContext context, WidgetRef ref, VaultDoc document) async {
    final l10n = context.l10n;
    final ok = await confirmDialog(context, message: l10n.deleteDocConfirm, confirmLabel: l10n.deleteDocument);
    if (ok && context.mounted) await _run(context, () => ref.read(vaultProvider.notifier).delete(document));
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.vaultTitle)),
        floatingActionButton: FloatingActionButton.extended(
          onPressed: () => _add(context, ref),
          icon: const Icon(Icons.add),
          label: Text(l10n.addDocument),
        ),
        body: RefreshIndicator(
          onRefresh: () => ref.read(vaultProvider.notifier).refresh(),
          child: AsyncView<VaultState>(
            value: ref.watch(vaultProvider),
            onRetry: () => ref.invalidate(vaultProvider),
            builder: (vault) => ListView(
              padding: const EdgeInsets.fromLTRB(SaathiSpace.l, SaathiSpace.l, SaathiSpace.l, 96),
              children: [
                Row(
                  children: [
                    const Icon(Icons.lock_outline, color: SaathiColors.green),
                    const SizedBox(width: SaathiSpace.s),
                    Expanded(child: Text(l10n.vaultIntro)),
                  ],
                ),
                if (vault.offline) ...[
                  const SizedBox(height: SaathiSpace.s),
                  Text(l10n.vaultOffline, style: const TextStyle(color: SaathiColors.amber)),
                ],
                const SizedBox(height: SaathiSpace.l),
                if (vault.documents.isEmpty) Text(l10n.noDocuments),
                for (final document in vault.documents)
                  _DocumentTile(
                    document: document,
                    saved: vault.saved.contains(document.id),
                    offline: vault.offline,
                    onOpen: () => _open(context, ref, document),
                    onShare: () => _share(context, ref, document),
                    onUnshare: (memberId) =>
                        _run(context, () => ref.read(vaultProvider.notifier).unshare(document, memberId)),
                    onDelete: () => _delete(context, ref, document),
                  ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _DocumentTile extends StatelessWidget {
  const _DocumentTile({
    required this.document,
    required this.saved,
    required this.offline,
    required this.onOpen,
    required this.onShare,
    required this.onUnshare,
    required this.onDelete,
  });

  final VaultDoc document;
  final bool saved;
  final bool offline;
  final VoidCallback onOpen;
  final VoidCallback onShare;
  final void Function(String memberId) onUnshare;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final names = document.sharedWith.map((share) => share.name ?? '').where((name) => name.isNotEmpty).join(', ');
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        onTap: saved ? onOpen : null,
        child: Row(
          children: [
            Icon(document.isImage ? Icons.image_outlined : Icons.description_outlined, color: SaathiColors.cyanDark),
            const SizedBox(width: SaathiSpace.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    document.title ?? docTypeLabel(context, document.docType),
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  Text(docTypeLabel(context, document.docType), style: muted),
                  if (!document.mine) Text(l10n.sharedBy(document.ownerLabel), style: muted),
                  if (document.mine && names.isNotEmpty) Text(l10n.sharedWithNames(names), style: muted),
                  if (document.createdAt != null)
                    Text(formatDate(document.createdAt!, context.localeName), style: muted),
                  if (saved)
                    Row(
                      children: [
                        const Icon(Icons.offline_pin, size: 16, color: SaathiColors.green),
                        const SizedBox(width: SaathiSpace.xs),
                        Flexible(
                          child: Text(l10n.savedOffline, style: const TextStyle(color: SaathiColors.green)),
                        ),
                      ],
                    ),
                ],
              ),
            ),
            if (document.mine && !offline)
              PopupMenuButton<String>(
                onSelected: (action) => switch (action) {
                  'share' => onShare(),
                  'delete' => onDelete(),
                  _ => onUnshare(action.substring('unshare:'.length)),
                },
                itemBuilder: (context) => [
                  PopupMenuItem(value: 'share', child: Text(l10n.shareDocument)),
                  for (final share in document.sharedWith)
                    PopupMenuItem(
                      value: 'unshare:${share.memberUserId}',
                      child: Text(l10n.stopSharingWith(share.name ?? '')),
                    ),
                  PopupMenuItem(value: 'delete', child: Text(l10n.deleteDocument)),
                ],
              ),
          ],
        ),
      ),
    );
  }
}
