import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/approval_keys.dart';
import 'package:saathi/core/secure_store.dart';
import 'package:saathi/state/approval.dart';
import 'package:saathi/state/live_voice.dart';

import '../support/fakes.dart';

const register = BiometricPromptText(title: 'Set up', subtitle: 'once', cancel: 'Cancel');
const sign = BiometricPromptText(title: 'Approve', subtitle: 'what you said', cancel: 'Cancel');

/// The approval protocol (plan §5) against a fake API that moves the approval on as the server does, a software key
/// and an in-memory keystore.
class Rig {
  Rig({String fixture = 'case_approve_pending', Json Function(Json approval)? edit}) {
    api.approvalEdit = edit;
    pending = switch (fixture) {
      'appeal_send_pending' => api.approveSendAppeal('appeal-1').then((answer) => answer.approval!),
      _ => api.approveCase('case-1', 'option-1').then((answer) => answer.approval!),
    };
  }

  final api = FakeSaathiApi();
  final keys = FakeApprovalKeys();
  final store = MemorySecureStore();
  late final Future<ApprovalView> pending;
  final userId = fixtureMap('me')['id'] as String;

  Future<ApprovalController> controller({Duration pollEvery = const Duration(hours: 1)}) async => ApprovalController(
    approval: await pending,
    api: api,
    keys: keys,
    store: store,
    userId: userId,
    platform: 'android',
    pollEvery: pollEvery,
  );

  Future<void> approveOnDevice(ApprovalController controller) =>
      controller.approveOnDevice(register: register, sign: sign, label: 'Android phone');
}

/// The gateway's socket message, as LiveVoiceController hands it on.
VoiceApprovalCheck check(Map<String, Object?> message) => VoiceApprovalCheck.fromMessage(message)!;

void main() {
  test(
    'KFS, the spoken confirmation from live voice, registering this phone, the signature, then the result',
    () async {
      final rig = Rig();
      final controller = await rig.controller();
      addTearDown(controller.dispose);
      expect(controller.stage, ApprovalStage.kfs);
      expect(controller.approval.kfs!.emi, '10234.00');
      expect(controller.approval.amounts, ['20000.00', '30000.00', '160000.00']);

      await controller.acceptKfs();
      expect(rig.api.calls['acknowledgeKfs'], controller.approval.id);
      expect(controller.stage, ApprovalStage.spoken);

      controller.voiceCheck(check(rig.api.voiceApproval(matched: true)));
      await pumpEventQueue();
      expect(controller.lastCheck!.matched, isTrue);
      expect(controller.stage, ApprovalStage.device);
      expect(rig.api.calls.containsKey('confirmSpoken'), isFalse, reason: 'live voice is checked on the server');

      await rig.approveOnDevice(controller);
      final registration = fixtureMap('approval_device_challenge');
      final challenge = fixtureMap('approval_challenge');
      expect(rig.api.calls['deviceRegistrationChallenge'], 'android');
      expect(
        rig.keys.attestationChallenge,
        base64Url.decode(base64Url.normalize(registration['challenge'] as String)),
        reason: 'the registration challenge goes into the Android key attestation',
      );
      final alias = 'in.finsaathi.approval.${rig.userId}';
      expect(rig.keys.signed, [(alias, registration['payload'], 'Set up'), (alias, challenge['payload'], 'Approve')]);
      expect(rig.api.registrations.single, {
        'platform': 'android',
        'challenge': registration['challenge'],
        'label': 'Android phone',
        'public_key': FakeApprovalKeys.publicKey,
        'proof': base64Encode(utf8.encode('der-signature:${registration['payload']}')),
        'attestation': ['MIIBsynthetic-leaf', 'MIIBsynthetic-root'],
      });
      expect(rig.api.signatures.single, {
        'device_id': 'device-1',
        'challenge': challenge['challenge'],
        'signature': base64Encode(utf8.encode('der-signature:${challenge['payload']}')),
      });
      expect(controller.stage, ApprovalStage.done);
      expect(controller.issue, isNull);
      expect(CaseView.fromJson(controller.result!).status, 'actions_submitted');
    },
  );

  test('a second approval signs with the registered key, without registering again', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    final first = await rig.controller();
    await rig.approveOnDevice(first);
    first.dispose();

    final next = await rig.api.approveSendAppeal('appeal-1');
    final again = ApprovalController(
      approval: next.approval!,
      api: rig.api,
      keys: rig.keys,
      store: rig.store,
      userId: rig.userId,
      platform: 'android',
    );
    addTearDown(again.dispose);
    await rig.approveOnDevice(again);
    expect(rig.api.registrations, hasLength(1));
    expect(rig.api.signatures.map((s) => s['device_id']), ['device-1', 'device-1']);
    expect(Appeal.fromJson(again.result!).status, 'sent');
  });

  test('a wrong confirmation shows what was heard and what is missing, and asks again', () async {
    final rig = Rig();
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    await controller.acceptKfs();
    final before = controller.approval.attemptsLeft;

    rig.api.spokenMatches = false;
    await controller.confirmTyped('haan, approve');
    expect(rig.api.calls['confirmSpoken'], 'haan, approve');
    expect(controller.lastCheck!.matched, isFalse);
    expect(controller.lastCheck!.reason, 'amount_missing');
    expect(controller.lastCheck!.missing, ['20000.00', '30000.00', '160000.00']);
    expect(controller.stage, ApprovalStage.spoken);
    expect(controller.approval.attemptsLeft, before - 1);
    expect(controller.issue, isNull, reason: 'a mismatch is not an error');
    expect(rig.keys.signed, isEmpty);

    rig.api.spokenMatches = true;
    await controller.confirmTyped('haan, approve 20,000 aur 30,000 aur 1,60,000');
    expect(controller.stage, ApprovalStage.device);
  });

  test("a parent's money needs the parent's own approval: nothing to sign on this phone", () async {
    final rig = Rig(edit: (approval) => {...approval, 'required_approver_user_id': 'baba-user-id'});
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    expect(controller.stage, ApprovalStage.otherApprover);
  });

  test('the server refusing the approver (403 approver_mismatch) stops the approval here', () async {
    final rig = Rig()
      ..api.kfsError = const ApiException(
        'This approval must come from the account owner, on their own device.',
        status: 403,
        code: 'approver_mismatch',
      );
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    await controller.acceptKfs();
    expect(controller.stage, ApprovalStage.otherApprover);
    expect(rig.api.approvalJson!['status'], 'awaiting_kfs');
  });

  test('a cancelled biometric prompt signs nothing; trying again works', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    final controller = await rig.controller();
    addTearDown(controller.dispose);

    rig.keys.signFailure = ApprovalKeyFailure.cancelled;
    await rig.approveOnDevice(controller);
    expect(controller.issue, ApprovalIssue.biometricCancelled);
    expect(controller.stage, ApprovalStage.device);
    expect(rig.api.registrations, isEmpty, reason: 'the registration proof was the prompt that was cancelled');
    expect(rig.api.signatures, isEmpty);

    await rig.approveOnDevice(controller);
    expect(controller.stage, ApprovalStage.done);
    expect(rig.api.signatures, hasLength(1));
  });

  test('no strong biometric on the phone: nothing is registered or signed', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    rig.keys.available = false;
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    await rig.approveOnDevice(controller);
    expect(controller.issue, ApprovalIssue.biometricUnavailable);
    expect(rig.keys.created, isEmpty);
    expect(rig.api.signatures, isEmpty);
  });

  test(
    'a key invalidated by new biometrics is replaced: old device revoked, new key registered, then signed',
    () async {
      final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
      final controller = await rig.controller();
      await rig.approveOnDevice(controller);
      controller.dispose();

      final next = await rig.api.approveSendAppeal('appeal-1');
      final again = ApprovalController(
        approval: next.approval!,
        api: rig.api,
        keys: rig.keys,
        store: rig.store,
        userId: rig.userId,
        platform: 'android',
      );
      addTearDown(again.dispose);
      rig.keys.signFailure = ApprovalKeyFailure.keyInvalidated;
      await rig.approveOnDevice(again);
      expect(again.issue, ApprovalIssue.keyInvalidated);

      await again.registerAgainAndApprove(register: register, sign: sign, label: 'Android phone');
      expect(rig.api.calls['revokeApprovalDevice'], 'device-1');
      expect(rig.keys.deleted, contains('in.finsaathi.approval.${rig.userId}'));
      expect(rig.api.registrations, hasLength(2));
      expect(rig.api.signatures.last['device_id'], 'device-2');
      expect(again.stage, ApprovalStage.done);
    },
  );

  test('a refused signature offers to register again; a stale challenge asks to try again', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    final controller = await rig.controller();
    addTearDown(controller.dispose);

    rig.api.signatureError = const ApiException('Bad signature.', status: 401, code: 'signature');
    await rig.approveOnDevice(controller);
    expect(controller.issue, ApprovalIssue.signatureRefused);

    rig.api.challengeError = const ApiException('Expired.', status: 410, code: 'challenge');
    await rig.approveOnDevice(controller);
    expect(controller.issue, ApprovalIssue.challengeStale);

    await rig.approveOnDevice(controller);
    expect(controller.stage, ApprovalStage.done);
  });

  test('a device revoked elsewhere is registered again before signing', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    await rig.store.write('approval.device.${rig.userId}', jsonEncode({'id': 'old', 'alias': 'old-alias'}));
    rig.api.deviceRows = [
      {...fixtureList('approval_devices').first, 'id': 'old', 'status': 'revoked'},
    ];
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    await rig.approveOnDevice(controller);
    expect(rig.keys.deleted, ['old-alias']);
    expect(rig.api.signatures.single['device_id'], 'device-1');
    expect(controller.stage, ApprovalStage.done);
  });

  test('while waiting for the spoken words it polls the approval and moves on when the server does', () async {
    final rig = Rig(fixture: 'appeal_send_pending');
    final controller = await rig.controller(pollEvery: const Duration(milliseconds: 5));
    addTearDown(controller.dispose);
    expect(controller.stage, ApprovalStage.spoken);

    rig.api.voiceApproval(matched: true);
    await Future<void>.delayed(const Duration(milliseconds: 40));
    expect(controller.stage, ApprovalStage.device);
    final reads = rig.api.approvalReads;
    await Future<void>.delayed(const Duration(milliseconds: 40));
    expect(rig.api.approvalReads, reads, reason: 'polling stops once the spoken step is done');
  });

  test('checks for another approval are ignored', () async {
    final rig = Rig(fixture: 'appeal_send_pending');
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    controller.voiceCheck(check({'approval_id': 'someone-else', 'matched': true, 'status': 'awaiting_signature'}));
    expect(controller.stage, ApprovalStage.spoken);
    expect(controller.lastCheck, isNull);
  });

  test('an expired approval ends with nothing done', () async {
    final rig = Rig(edit: (approval) => {...approval, 'status': 'awaiting_signature'});
    final controller = await rig.controller();
    addTearDown(controller.dispose);
    rig.api
      ..approvalJson = {...rig.api.approvalJson!, 'status': 'expired'}
      ..challengeError = const ApiException('This approval is expired.', status: 409, code: 'approval_state');
    await rig.approveOnDevice(controller);
    expect(controller.stage, ApprovalStage.ended);
    expect(rig.api.signatures, isEmpty);
  });
}
