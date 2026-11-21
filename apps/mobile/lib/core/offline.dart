import '../api/models.dart';
import 'local_vault.dart';

/// Document types a user can add to the emergency vault (spec §6.4).
const vaultDocTypes = ['health_policy', 'prescription', 'discharge_summary', 'kyc_masked', 'nominee_details', 'other'];

/// Encrypted offline copies of the emergency vault (spec §6.4: "offline copy on device"). The list of documents and
/// each file are kept, so the vault opens with no network; a copy is current when its SHA-256 matches the server's.
class OfflineVault {
  OfflineVault(this._store);

  static const _index = 'vault_index_v2';
  static const _hashes = 'vault_hashes_v2';
  final EncryptedStore _store;

  static String _file(String documentId) => 'vdoc_${documentId.toLowerCase()}';

  Future<List<VaultDoc>> cachedList() async {
    final raw = await _store.getJson(_index);
    if (raw is! List) return [];
    return raw.map((item) => VaultDoc.fromJson(Map<String, dynamic>.from(item as Map))).toList();
  }

  Future<void> saveList(List<VaultDoc> documents) async {
    await _store.putJson(_index, [for (final document in documents) document.raw]);
    // Copies of documents the user can no longer see are removed from the phone.
    final hashes = await _hashMap();
    final keep = {for (final document in documents) document.id};
    for (final id in hashes.keys.where((id) => !keep.contains(id)).toList()) {
      await _store.delete(_file(id));
      hashes.remove(id);
    }
    await _store.putJson(_hashes, hashes);
  }

  Future<Map<String, String>> _hashMap() async {
    final raw = await _store.getJson(_hashes);
    return raw is Map ? raw.map((key, value) => MapEntry('$key', '$value')) : <String, String>{};
  }

  Future<bool> hasCurrentCopy(VaultDoc document) async =>
      (await _hashMap())[document.id] == (document.sha256 ?? '') && await _store.getBytes(_file(document.id)) != null;

  Future<Set<String>> savedIds() async => (await _hashMap()).keys.toSet();

  Future<void> saveCopy(VaultDoc document, List<int> bytes) async {
    await _store.putBytes(_file(document.id), bytes);
    final hashes = await _hashMap()
      ..[document.id] = document.sha256 ?? '';
    await _store.putJson(_hashes, hashes);
  }

  Future<List<int>?> copyOf(VaultDoc document) => _store.getBytes(_file(document.id));
}

/// The last copy of each case the user opened, so the timeline still shows when offline.
class CaseCache {
  CaseCache(this._vault);

  final EncryptedStore _vault;

  static String _name(String caseId) => 'case_${caseId.toLowerCase()}';

  Future<void> save(CaseView view) => _vault.putJson(_name(view.id), view.raw);

  Future<CaseView?> load(String caseId) async {
    final raw = await _vault.getJson(_name(caseId));
    return raw is Map ? CaseView.fromJson(Map<String, dynamic>.from(raw)) : null;
  }
}
