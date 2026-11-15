import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/local_vault.dart';
import 'package:saathi/core/offline.dart';
import 'package:saathi/core/secure_store.dart';

import '../support/fakes.dart';

void main() {
  late Directory dir;
  late MemorySecureStore keys;
  late LocalVault vault;

  setUp(() {
    dir = Directory.systemTemp.createTempSync('saathi-vault-');
    keys = MemorySecureStore();
    vault = LocalVault(keys: keys, directory: () async => dir);
  });

  tearDown(() => dir.deleteSync(recursive: true));

  List<int> onDisk(String name) => File('${dir.path}${Platform.pathSeparator}$name.bin').readAsBytesSync();

  test('files are encrypted on disk and read back', () async {
    final secret = utf8.encode('Baba policy SYN-POLICY-7781, nominee Rahul');
    await vault.putBytes('doc_1', secret);
    expect(utf8.decode(onDisk('doc_1'), allowMalformed: true), isNot(contains('SYN-POLICY')));
    expect(await vault.getBytes('doc_1'), secret);
  });

  test('the key lives in the secure store and survives a restart', () async {
    await vault.putJson('case_x', {'gap': '30000.00'});
    expect(await keys.read('vault.key.v1'), isNotNull);
    final again = LocalVault(keys: keys, directory: () async => dir);
    expect(await again.getJson('case_x'), {'gap': '30000.00'});
  });

  test('a file copied under another name does not open', () async {
    await vault.putBytes('doc_1', [1, 2, 3]);
    File('${dir.path}${Platform.pathSeparator}doc_2.bin').writeAsBytesSync(onDisk('doc_1'));
    expect(await vault.getBytes('doc_2'), isNull);
  });

  test('without the key nothing opens', () async {
    await vault.putBytes('doc_1', [1, 2, 3]);
    final stranger = LocalVault(keys: MemorySecureStore(), directory: () async => dir);
    expect(await stranger.getBytes('doc_1'), isNull);
  });

  test('names are restricted so paths cannot escape the folder', () {
    expect(() => vault.putBytes('../outside', [1]), throwsArgumentError);
    expect(() => vault.putBytes('A B', [1]), throwsArgumentError);
  });

  test('offline copies of vault documents stay current and leave with the document', () async {
    final offline = OfflineVault(vault);
    final [policy] = fixtureList('vault_rahul').map(VaultDoc.fromJson).toList();
    await offline.saveList([policy]);
    expect(await offline.hasCurrentCopy(policy), isFalse);
    await offline.saveCopy(policy, [1, 2, 3]);
    expect(await offline.hasCurrentCopy(policy), isTrue);
    expect(await offline.copyOf(policy), [1, 2, 3]);
    expect((await offline.cachedList()).single.title, policy.title);

    final changed = VaultDoc.fromJson({...policy.raw, 'sha256': 'different'});
    expect(await offline.hasCurrentCopy(changed), isFalse, reason: 'a changed file is downloaded again');

    await offline.saveList([]);
    expect(await offline.copyOf(policy), isNull, reason: 'unshared documents are removed from the phone');
    expect(await offline.savedIds(), isEmpty);
  });

  test('the last copy of a case is kept for offline use', () async {
    final cache = CaseCache(vault);
    final view = CaseView.fromJson(fixtureMap('case_planned'));
    await cache.save(view);
    final saved = await cache.load(view.id);
    expect(saved!.plan.gap, '30000.00');
    expect(saved.timeline.length, view.timeline.length);
    expect(await cache.load('00000000-0000-0000-0000-000000000000'), isNull);
  });
}
