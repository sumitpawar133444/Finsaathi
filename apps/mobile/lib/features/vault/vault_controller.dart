import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../state/providers.dart';

class VaultState {
  const VaultState({required this.documents, required this.offline, required this.saved});

  final List<VaultDoc> documents;

  /// True when the server could not be reached and [documents] is the list saved on the phone.
  final bool offline;

  /// Documents with an encrypted copy on this phone.
  final Set<String> saved;
}

final vaultProvider = AsyncNotifierProvider.autoDispose<VaultController, VaultState>(VaultController.new);

/// The emergency vault (spec §6.4): the server's list, with every document copied to the phone (encrypted) so it
/// opens offline. Offline, the saved list and copies are shown instead.
class VaultController extends AsyncNotifier<VaultState> {
  @override
  Future<VaultState> build() => _load();

  Future<VaultState> _load() async {
    final api = ref.read(apiProvider);
    final offline = ref.read(offlineVaultProvider);
    try {
      final documents = await api.vaultDocuments();
      await offline.saveList(documents);
      for (final document in documents) {
        if (await offline.hasCurrentCopy(document)) continue;
        try {
          await offline.saveCopy(document, await api.vaultContent(document.id));
        } on ApiException {
          // The next refresh tries again; the document stays listed.
        }
      }
      return VaultState(documents: documents, offline: false, saved: await offline.savedIds());
    } on ApiException catch (error) {
      if (!error.offline) rethrow;
      return VaultState(documents: await offline.cachedList(), offline: true, saved: await offline.savedIds());
    }
  }

  Future<void> refresh() async {
    state = await AsyncValue.guard(_load);
  }

  Future<void> upload({required List<int> bytes, required String contentType, required String docType}) async {
    await ref.read(apiProvider).uploadVaultDocument(bytes: bytes, contentType: contentType, docType: docType);
    await refresh();
  }

  Future<void> share(VaultDoc document, String memberUserId) async {
    await ref.read(apiProvider).shareVaultDocument(document.id, memberUserId);
    await refresh();
  }

  Future<void> unshare(VaultDoc document, String memberUserId) async {
    await ref.read(apiProvider).unshareVaultDocument(document.id, memberUserId);
    await refresh();
  }

  Future<void> delete(VaultDoc document) async {
    await ref.read(apiProvider).deleteVaultDocument(document.id);
    await refresh();
  }
}
