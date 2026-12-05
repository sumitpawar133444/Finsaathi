import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:saathi/api/case_stream.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/api/saathi_api.dart';
import 'package:saathi/core/approval_keys.dart';
import 'package:saathi/core/biometrics.dart';
import 'package:saathi/core/live_voice.dart';
import 'package:saathi/core/local_vault.dart';
import 'package:saathi/core/location.dart';
import 'package:saathi/core/media.dart';
import 'package:saathi/core/sms_code.dart';

/// A response the real API returned for the Rahul scenario (tool/export_fixtures.py).
Object? fixture(String name) => jsonDecode(File('test/fixtures/api/$name.json').readAsStringSync());

Json fixtureMap(String name) => Map<String, dynamic>.from(fixture(name)! as Map);

List<Json> fixtureList(String name) => fixtureMaps(fixture(name));

List<Json> fixtureMaps(Object? list) => (list! as List).map((item) => Map<String, dynamic>.from(item as Map)).toList();

/// GET /demo for a synthetic demo family as the demo API contract describes it (no server fixture exists yet).
/// [aaMode] "sandbox" gives Rahul the Setu AA sandbox's test login; "synthetic" gives nobody one.
Json demoFamilyJson({String aaMode = 'sandbox'}) => {
  'workspace': 'Demo family 48213',
  'expires_at': '2026-12-09T12:00:00Z',
  'aa_mode': aaMode,
  'aa_label': aaMode == 'sandbox' ? 'Setu AA sandbox, test bank Setu FIP-2' : 'Synthetic bank data',
  'you': 'rahul',
  'people': [
    {
      'key': 'rahul',
      'name': 'Rahul Deshmukh',
      'role': 'Son; raises the hospital SOS for Baba',
      'is_you': true,
      'aa_sandbox': aaMode == 'sandbox'
          ? {
              'provider': 'Setu AA sandbox',
              'mobile': '9999999999',
              'fip': 'Setu FIP-2',
              'fip_id': 'setu-fip-2',
              'otp': '123456',
            }
          : null,
    },
    {
      'key': 'baba',
      'name': 'Vasant Deshmukh',
      'role': 'Father; in hospital, shares his policy with Rahul',
      'is_you': false,
      'aa_sandbox': null,
    },
  ],
};

/// Answers from the fixtures and records every call, so tests can check what the app asked the server to do.
class FakeSaathiApi implements SaathiApi {
  final calls = <String, Object?>{};

  /// Set to make the next openCase fail like the gateway would.
  ApiException? openCaseError;
  String familyFixture = 'family_rahul';
  List<Json> consentRows = fixtureList('consents');

  /// Sign-in: how many codes were asked for, a failure for verifyOtp, and whether the user is new.
  int otpRequests = 0;
  ApiException? requestOtpError;
  ApiException? verifyError;
  bool newUser = true;

  void _record(String name, [Object? args]) => calls[name] = args;

  @override
  Future<OtpSent> requestOtp(String phone, {String? language}) async {
    otpRequests++;
    _record('requestOtp', {'phone': phone, 'language': language});
    if (requestOtpError != null) throw requestOtpError!;
    return const OtpSent(sentTo: '+91 ••••• 0555', resendAfterSeconds: 30);
  }

  @override
  Future<AuthResult> verifyOtp(String phone, String code, {String? device}) async {
    _record('verifyOtp', {'phone': phone, 'code': code});
    if (verifyError != null) throw verifyError!;
    if (code != '123456') {
      throw const ApiException('That code is not right.', status: 400, code: 'otp_wrong', attemptsLeft: 4);
    }
    return AuthResult.fromJson({...fixtureMap('auth_verify'), 'needs_profile': newUser});
  }

  @override
  Future<void> logout() async => _record('logout');

  @override
  Future<Me> me() async => Me.fromJson(fixtureMap('me'));

  @override
  Future<Me> updateMe({String? name, String? language, String? city}) async {
    _record('updateMe', {'name': name, 'language': language, 'city': city});
    return Me.fromJson({...fixtureMap('me'), 'name': ?name, 'city': ?city, 'language': ?language});
  }

  @override
  Future<String> requestDeleteCode() async {
    _record('requestDeleteCode');
    return '+91 ••••• 0555';
  }

  @override
  Future<void> deleteAccount(String code) async {
    _record('deleteAccount', code);
    if (code != '123456') throw const ApiException('That code is not right.', status: 400);
  }

  // --- try the demo ---

  /// GET /demo/available, and one-shot failures for it, POST /demo/start and POST /demo/switch.
  bool demoEnabled = false;
  ApiException? demoAvailableError;
  ApiException? startDemoError;
  ApiException? switchDemoError;

  /// What GET /demo returns: null for someone who is not a demo person (the server's 404).
  Json? demoJson;

  /// The demo family POST /demo/start creates.
  Json Function() newDemo = demoFamilyJson;

  /// Holds POST /demo/start open until completed, to see the button while it waits.
  Completer<void>? startDemoGate;

  @override
  Future<bool> demoAvailable() async {
    _record('demoAvailable');
    if (demoAvailableError != null) throw demoAvailableError!;
    return demoEnabled;
  }

  @override
  Future<DemoSession> startDemo({required String language}) async {
    _record('startDemo', {'language': language});
    await startDemoGate?.future;
    final error = startDemoError;
    startDemoError = null;
    if (error != null) throw error;
    demoJson = newDemo();
    return DemoSession.fromJson(_demoSignIn());
  }

  @override
  Future<DemoView?> demo() async {
    _record('demo');
    return demoJson == null ? null : DemoView.fromJson(demoJson!);
  }

  @override
  Future<DemoSession> switchDemoPerson(String person) async {
    _record('switchDemoPerson', person);
    final error = switchDemoError;
    switchDemoError = null;
    if (error != null) throw error;
    demoJson = {
      ...demoJson!,
      'you': person,
      'people': [
        for (final row in fixtureMaps(demoJson!['people'])) {...row, 'is_you': row['key'] == person},
      ],
    };
    return DemoSession.fromJson(_demoSignIn());
  }

  /// The sign-in answer for whoever is "you" in [demoJson], shaped like POST /auth/otp/verify plus `demo`.
  Json _demoSignIn() {
    final auth = fixtureMap('auth_verify');
    final you = fixtureMaps(demoJson!['people']).firstWhere((row) => row['is_you'] == true);
    return {
      ...auth,
      'access_token': 'demo-access-${you['key']}',
      'refresh_token': 'demo-refresh-${you['key']}',
      'user': {...auth['user'] as Map, 'id': 'demo-${you['key']}', 'name': you['name']},
      'needs_profile': false,
      'demo': demoJson,
    };
  }

  @override
  Future<Readiness> readiness() async => Readiness.fromJson(fixtureMap('readiness'));

  /// The alerts GET /alerts returns, e.g. with the coach nudges of 'alerts_coach' added.
  List<Json> alertRows = fixtureList('alerts');

  @override
  Future<List<SaathiAlert>> alerts() async => alertRows.map(SaathiAlert.fromJson).toList();

  @override
  Future<SaathiAlert> actOnAlert(String id) async {
    _record('actOnAlert', id);
    return (await alerts()).firstWhere((alert) => alert.id == id);
  }

  @override
  Future<SaathiAlert> dismissAlert(String id) async {
    _record('dismissAlert', id);
    return (await alerts()).firstWhere((alert) => alert.id == id);
  }

  @override
  Future<List<ConsentTemplate>> consentTemplates() async =>
      fixtureList('consent_templates').map(ConsentTemplate.fromJson).toList();

  @override
  Future<List<Consent>> consents() async => consentRows.map(Consent.fromJson).toList();

  @override
  Future<ConsentCreated> createConsent(String template) async {
    _record('createConsent', template);
    final consent = {...consentRows.first, 'status': 'PENDING', 'template': template};
    return ConsentCreated(
      consent: Consent.fromJson(consent),
      redirectUrl: 'https://aa.example.test/consent?handle=SYN-HANDLE',
    );
  }

  @override
  Future<Consent> revokeConsent(String id) async {
    _record('revokeConsent', id);
    consentRows = [
      for (final row in consentRows)
        row['id'] == id ? {...row, 'status': 'REVOKED', 'data_held': <String, int>{}} : row,
    ];
    return Consent.fromJson(consentRows.firstWhere((row) => row['id'] == id));
  }

  @override
  Future<void> revokeAllConsents() async => _record('revokeAllConsents');

  @override
  Future<FamilyOverview> family() async => FamilyOverview.fromJson(fixtureMap(familyFixture));

  @override
  Future<InviteResult> requestToJoin({required String ownerPhone, required String relation, String? ownerAlias}) async {
    _record('requestToJoin', {'phone': ownerPhone, 'relation': relation, 'alias': ownerAlias});
    return const InviteResult(inviteId: 'invite-1', status: 'invited');
  }

  @override
  Future<FamilyMember> acceptInvite(String inviteId, String code) async {
    _record('acceptInvite', {'invite': inviteId, 'code': code});
    return (await family()).members.first;
  }

  @override
  Future<FamilyMember> setScopes(String memberId, Map<String, bool> scopes) async {
    _record('setScopes', {'member': memberId, 'scopes': scopes});
    return (await family()).members.first;
  }

  @override
  Future<FamilyMember> removeMember(String memberId) async {
    _record('removeMember', memberId);
    return (await family()).members.first;
  }

  // --- voice ---

  /// The consent flag each transcribe call carried, in order.
  final transcribeConsents = <bool>[];

  /// Every read-aloud request: (text, language, consent).
  final spoken = <(String, String, bool)>[];

  /// Makes speak fail while set.
  ApiException? speakError;

  @override
  Future<Transcript> transcribe(
    List<int> audio, {
    String mimeType = 'audio/m4a',
    String? languageHint,
    bool consent = false,
  }) async {
    _record('transcribe', audio.length);
    transcribeConsents.add(consent);
    return Transcript.fromJson(fixtureMap('transcript'));
  }

  @override
  Future<SpeechClip> speak(String text, {required String language, bool consent = false}) async {
    spoken.add((text, language, consent));
    if (speakError != null) throw speakError!;
    return const SpeechClip(bytes: [0x52, 0x49, 0x46, 0x46], mimeType: 'audio/wav');
  }

  @override
  Future<CaseView> openCase(String text, {String? actingForUserId}) async {
    _record('openCase', {'text': text, 'acting_for': actingForUserId});
    if (openCaseError != null) throw openCaseError!;
    return CaseView.fromJson(fixtureMap('case_planned'));
  }

  @override
  Future<List<CaseView>> cases() async => [CaseView.fromJson(fixtureMap('case_planned'))];

  @override
  Future<CaseView> getCase(String id) async => CaseView.fromJson(fixtureMap('case_planned'));

  @override
  Future<CaseDocument> addCaseDocument(
    String caseId, {
    required List<int> bytes,
    required String contentType,
    required String docType,
  }) async {
    _record('addCaseDocument', {'case': caseId, 'type': contentType, 'doc_type': docType});
    return CaseDocument(id: 'doc-1', title: 'Hospital estimate', docType: docType);
  }

  @override
  Future<CaseView> approveCase(String caseId, String optionId) async {
    _record('approveCase', {'case': caseId, 'option': optionId});
    return CaseView.fromJson(_prepare('case_approve_pending', executed: 'case_approved'));
  }

  @override
  Future<List<Appeal>> appeals() async => fixtureList('appeals').map(Appeal.fromJson).toList();

  @override
  Future<Appeal> appeal(String id) async => Appeal.fromJson(fixtureMap('appeal'));

  @override
  Future<Appeal> openAppeal(String letterText, {String? actingForUserId}) async {
    _record('openAppeal', {'acting_for': actingForUserId});
    return Appeal.fromJson(fixtureMap('appeal'));
  }

  @override
  Future<Appeal> approveSendAppeal(String id) async {
    _record('approveSendAppeal', id);
    return Appeal.fromJson(_prepare('appeal_send_pending', executed: 'appeal_sent'));
  }

  @override
  Future<List<MoneyOwed>> moneyOwed() async => fixtureList('money_owed').map(MoneyOwed.fromJson).toList();

  @override
  Future<MoneyOwed> raiseDispute(String id) async {
    _record('raiseDispute', id);
    return MoneyOwed.fromJson(_prepare('money_owed_raise_pending', executed: 'money_owed_raised'));
  }

  // --- fraud shield ---

  /// Replaces the Scam SOS result (to test how the app words other bank answers).
  Json? scamSosOverride;

  @override
  Future<FraudScanResult> suspiciousActivity() async => FraudScanResult.fromJson(fixtureMap('fraud_suspicious'));

  @override
  Future<ScamSosResult> raiseScamSos({List<String>? txnRefs}) async {
    _record('raiseScamSos', {'txn_refs': txnRefs});
    return ScamSosResult.fromJson(_prepare('fraud_sos_pending', executed: 'fraud_sos'));
  }

  @override
  Future<ScamSosResult> scamSos(String caseId) async =>
      ScamSosResult.fromJson(scamSosOverride ?? fixtureMap('fraud_sos'));

  // --- strict approvals: the server's state for the last prepared approval, moved on as the real API does ---

  /// The approval as the server holds it now.
  Json? approvalJson;

  /// Changes each prepared approval, e.g. to make someone else its approver.
  Json Function(Json approval)? approvalEdit;
  String _executed = 'case_approved';

  /// The devices registered for the user (GET /approvals/devices).
  List<Json> deviceRows = [];

  /// Whether POST /approvals/{id}/spoken hears the right words.
  bool spokenMatches = true;

  /// One-shot failures for the next call of each kind.
  ApiException? kfsError;
  ApiException? challengeError;
  ApiException? signatureError;

  /// Every POST /approvals/devices and /approvals/{id}/signature body, in order.
  final registrations = <Json>[];
  final signatures = <Json>[];
  final challenges = <String>[];
  int approvalReads = 0;

  Json _prepare(String fixture, {required String executed}) {
    final json = fixtureMap(fixture);
    _executed = executed;
    final approval = Map<String, dynamic>.from(json['approval'] as Map);
    approvalJson = approvalEdit?.call(approval) ?? approval;
    return {...json, 'approval': approvalJson};
  }

  ApprovalView get _approvalView => ApprovalView.fromJson(approvalJson!);

  void _moveApproval(Json changes) => approvalJson = {...approvalJson!, ...changes};

  /// What the voice gateway sends after it checked the user's words on the server, with the server's state moved on.
  Map<String, Object?> voiceApproval({required bool matched}) {
    final attempts = (approvalJson!['spoken_attempts'] as int) + 1;
    final status = matched
        ? 'awaiting_signature'
        : attempts >= (approvalJson!['max_spoken_attempts'] as int)
        ? 'cancelled'
        : 'awaiting_spoken';
    _moveApproval({'status': status, 'spoken_attempts': attempts});
    final check = fixtureMap(matched ? 'approval_spoken' : 'approval_spoken_mismatch');
    return {
      'type': 'approval',
      'approval_id': approvalJson!['id'],
      'matched': matched,
      'reason': check['reason'],
      'status': status,
      'heard': check['heard'],
      'missing': check['missing'],
      'extra': check['extra'],
    };
  }

  @override
  Future<List<ApprovalDevice>> approvalDevices() async => deviceRows.map(ApprovalDevice.fromJson).toList();

  @override
  Future<SigningChallenge> deviceRegistrationChallenge(String platform) async {
    _record('deviceRegistrationChallenge', platform);
    return SigningChallenge.fromJson(fixtureMap('approval_device_challenge'));
  }

  @override
  Future<ApprovalDevice> registerApprovalDevice({
    required String platform,
    required String challenge,
    required String label,
    required String publicKey,
    required String proof,
    List<String>? attestation,
  }) async {
    registrations.add({
      'platform': platform,
      'challenge': challenge,
      'label': label,
      'public_key': publicKey,
      'proof': proof,
      'attestation': attestation,
    });
    final row = {
      ...fixtureList('approval_devices').first,
      'id': 'device-${registrations.length}',
      'platform': platform,
      'label': label,
      'last_used_at': null,
    };
    deviceRows = [...deviceRows, row];
    return ApprovalDevice.fromJson(row);
  }

  @override
  Future<ApprovalDevice> revokeApprovalDevice(String id) async {
    _record('revokeApprovalDevice', id);
    deviceRows = [
      for (final row in deviceRows) row['id'] == id ? {...row, 'status': 'revoked'} : row,
    ];
    return ApprovalDevice.fromJson(deviceRows.firstWhere((row) => row['id'] == id));
  }

  @override
  Future<ApprovalView> approval(String id) async {
    approvalReads++;
    return _approvalView;
  }

  @override
  Future<ApprovalView> acknowledgeKfs(String id) async {
    _record('acknowledgeKfs', id);
    if (kfsError case final error?) {
      kfsError = null;
      throw error;
    }
    _moveApproval({'status': 'awaiting_spoken', 'kfs_acknowledged': true});
    return _approvalView;
  }

  @override
  Future<SpokenCheck> confirmSpoken(String id, String transcript, {String? audioSha256}) async {
    _record('confirmSpoken', transcript);
    final message = voiceApproval(matched: spokenMatches);
    final check = fixtureMap(spokenMatches ? 'approval_spoken' : 'approval_spoken_mismatch');
    return SpokenCheck.fromJson({...check, 'matched': message['matched'], 'approval': approvalJson});
  }

  @override
  Future<SigningChallenge> approvalChallenge(String id, String deviceId) async {
    challenges.add(deviceId);
    if (challengeError case final error?) {
      challengeError = null;
      throw error;
    }
    if (!deviceRows.any((row) => row['id'] == deviceId && row['status'] == 'active')) {
      throw const ApiException('That device is not registered to you.', status: 403, code: 'device_mismatch');
    }
    return SigningChallenge.fromJson(fixtureMap('approval_challenge'));
  }

  @override
  Future<ApprovalOutcome> submitApprovalSignature(
    String id, {
    required String deviceId,
    required String challenge,
    required String signature,
  }) async {
    signatures.add({'device_id': deviceId, 'challenge': challenge, 'signature': signature});
    if (signatureError case final error?) {
      signatureError = null;
      throw error;
    }
    _moveApproval({'status': 'executed'});
    final result = _executed == 'fraud_sos' ? scamSosOverride ?? fixtureMap('fraud_sos') : fixtureMap(_executed);
    return ApprovalOutcome.fromJson({'status': 'executed', 'approval': approvalJson, 'result': result});
  }

  // --- cashless navigator ---

  Json? hospitalsOverride;

  @override
  Future<List<PolicySummary>> policies() async => fixtureList('policies').map(PolicySummary.fromJson).toList();

  @override
  Future<HospitalSearch> networkHospitals(String policyId, {double? lat, double? lng}) async {
    _record('networkHospitals', {'policy': policyId, 'lat': lat, 'lng': lng});
    return HospitalSearch.fromJson(hospitalsOverride ?? fixtureMap('hospitals'));
  }

  @override
  Future<PreauthStatus> preauthStatus(String caseId) async => PreauthStatus.fromJson(fixtureMap('preauth'));

  // --- vault ---

  String vaultFixture = 'vault_rahul';
  bool vaultOffline = false;
  static final pdf = utf8.encode('%PDF-1.4 synthetic policy schedule');

  @override
  Future<List<VaultDoc>> vaultDocuments() async {
    if (vaultOffline) throw const ApiException('No connection', offline: true);
    return fixtureList(vaultFixture).map(VaultDoc.fromJson).toList();
  }

  @override
  Future<VaultDoc> uploadVaultDocument({
    required List<int> bytes,
    required String contentType,
    required String docType,
    String? title,
    String? ownerUserId,
  }) async {
    _record('uploadVaultDocument', {'type': contentType, 'doc_type': docType});
    return (await vaultDocuments()).first;
  }

  @override
  Future<List<int>> vaultContent(String documentId) async {
    _record('vaultContent', documentId);
    return pdf;
  }

  @override
  Future<void> deleteVaultDocument(String documentId) async => _record('deleteVaultDocument', documentId);

  @override
  Future<VaultDoc> shareVaultDocument(String documentId, String memberUserId) async {
    _record('shareVaultDocument', {'document': documentId, 'member': memberUserId});
    return (await vaultDocuments()).first;
  }

  @override
  Future<VaultDoc> unshareVaultDocument(String documentId, String memberUserId) async {
    _record('unshareVaultDocument', {'document': documentId, 'member': memberUserId});
    return (await vaultDocuments()).first;
  }

  // --- savings goals ---

  /// The goals the server holds, as it returned them (tool/export_fixtures.py).
  List<Json> goalRows = fixtureList('goals');

  /// Makes createGoal and updateGoal fail while set, e.g. with the server's 422.
  ApiException? goalError;

  @override
  Future<List<Goal>> listGoals() async => goalRows.map(Goal.fromJson).toList();

  @override
  Future<Goal> getGoal(String id) async => Goal.fromJson(goalRows.firstWhere((row) => row['id'] == id));

  /// The new goal is the fixture goal with the user's fields: its computed figures are the fixture's, as sent.
  @override
  Future<Goal> createGoal(Json fields) async {
    _record('createGoal', fields);
    if (goalError != null) throw goalError!;
    final row = {...fixtureMap('goal'), ...fields, 'id': 'goal-${goalRows.length + 1}'};
    goalRows = [...goalRows, row];
    return Goal.fromJson(row);
  }

  @override
  Future<Goal> updateGoal(String id, Json changes) async {
    _record('updateGoal', {'id': id, ...changes});
    if (goalError != null) throw goalError!;
    goalRows = [
      for (final row in goalRows) row['id'] == id ? {...row, ...changes} : row,
    ];
    return getGoal(id);
  }

  @override
  Future<void> deleteGoal(String id) async {
    _record('deleteGoal', id);
    goalRows = [
      for (final row in goalRows)
        if (row['id'] != id) row,
    ];
  }

  // --- loans and affordability ---

  /// Replaces the answer to the next afford calls, e.g. 'afford_needs_input'. Null answers like the server: a verdict
  /// from account data under an active affordability consent or from typed income and spending, else the needs.
  String? affordFixture;

  /// Replaces the answer outright (wins over [affordFixture]), e.g. a fixture changed to carry a goal impact.
  Json? affordJson;

  /// Every afford request, in order.
  final affordRequests = <Json>[];

  /// Every compare request, in order: (category, amount, tenure months).
  final compareRequests = <(String, String, int?)>[];

  @override
  Future<LenderCatalogue> lenders() async => LenderCatalogue.fromJson(fixtureMap('lenders'));

  @override
  Future<LoanComparison> compareLoans(String category, String amount, {int? tenureMonths}) async {
    compareRequests.add((category, amount, tenureMonths));
    _record('compareLoans', {'category': category, 'amount': amount, 'tenure_months': tenureMonths});
    return LoanComparison.fromJson(fixtureMap('loans_compare_car'));
  }

  @override
  Future<AffordResult> afford(AffordRequest request) async {
    final body = request.toJson();
    affordRequests.add(body);
    _record('afford', body);
    final typed = body.containsKey('monthly_income') && body.containsKey('monthly_expenses');
    final consented = consentRows.any((row) => row['template'] == 'affordability' && row['status'] == 'ACTIVE');
    if (affordJson case final json?) return AffordResult.fromJson(json);
    final json = fixtureMap(affordFixture ?? (typed || consented ? 'afford_car' : 'afford_needs_input'));
    if (affordFixture == null && typed) json['data_source'] = 'you_entered';
    return AffordResult.fromJson(json);
  }

  // --- money picture ---

  /// Clear to answer like the server without the spending-insights consent (403 with needs_consent).
  bool insightsConsented = true;

  /// Clear to answer like the server without the credit-report consent.
  bool creditConsented = true;

  ApiException _needsConsent(String template) =>
      ApiException(fixtureMap('insights_needs_consent')['detail'] as String, status: 403, needsConsent: template);

  @override
  Future<InsightsReport> insights({String? month}) async {
    _record('insights', month);
    if (!insightsConsented) throw _needsConsent('insights');
    return InsightsReport.fromJson(fixtureMap('insights'));
  }

  @override
  Future<NetWorth> netWorth() async => NetWorth.fromJson(fixtureMap('net_worth'));

  @override
  Future<CreditHealth> credit() async {
    if (!creditConsented) throw _needsConsent('credit_report');
    return CreditHealth.fromJson(fixtureMap('credit'));
  }

  @override
  Future<CreditHealth> grantCreditConsent() async {
    _record('grantCreditConsent');
    creditConsented = true;
    return CreditHealth.fromJson(fixtureMap('credit'));
  }

  @override
  Future<void> revokeCreditConsent() async {
    _record('revokeCreditConsent');
    creditConsented = false;
  }

  @override
  Future<CreditSimulation> simulateCredit(String scenario) async {
    _record('simulateCredit', scenario);
    return CreditSimulation.fromJson({...fixtureMap('credit_simulate'), 'scenario': scenario});
  }

  @override
  Future<WhatIfResult> whatIf({int salaryDelayDays = 0, List<String> skip = const []}) async {
    _record('whatIf', {'salary_delay_days': salaryDelayDays, 'skip': skip});
    return WhatIfResult.fromJson(fixtureMap('what_if_salary_delay'));
  }

  // --- statement uploads ---

  /// The uploads the server holds, as GET /imports returned them.
  List<Json> importRows = fixtureMaps(fixtureMap('imports')['imports']);

  /// Makes the next uploads fail while set, e.g. with the server's 413 or 415.
  ApiException? uploadError;

  /// The server's answer to the next uploads, e.g. 'import_detail_pdf' or 'import_needs_review'.
  String uploadFixture = 'import_detail';

  /// Replaces the upload answer outright (wins over [uploadFixture]), e.g. a fixture changed to a scanned PDF.
  Json? uploadJson;

  /// When set, a PDF opens only with this password: without it (or with another) the server's 422
  /// `pdf_password_required`.
  String? pdfPassword;

  /// Every password sent with an upload, in order (null: none).
  final uploadPasswords = <String?>[];

  /// Every SMS batch sent, in order.
  final smsBatches = <List<SmsIn>>[];

  void _added(Json detail) => importRows = [
    detail,
    for (final row in importRows)
      if (row['id'] != detail['id']) row,
  ];

  @override
  Future<StatementImport> uploadImport(
    List<int> bytes,
    String name, {
    required bool agree,
    String? password,
    void Function(int sent, int total)? onProgress,
  }) async {
    _record('uploadImport', {'name': name, 'bytes': bytes.length, 'agree': agree});
    uploadPasswords.add(password);
    if (!agree) throw const ApiException('Agree to the statement upload consent first.', status: 422);
    if (uploadError != null) throw uploadError!;
    if (pdfPassword != null && name.toLowerCase().endsWith('.pdf') && password != pdfPassword) {
      throw const ApiException(
        "This PDF is password-protected: send the statement's password.",
        status: 422,
        code: 'pdf_password_required',
      );
    }
    onProgress?.call(bytes.length ~/ 2, bytes.length);
    onProgress?.call(bytes.length, bytes.length);
    final detail = uploadJson ?? fixtureMap(uploadFixture);
    _added(detail);
    return StatementImport.fromJson(detail);
  }

  @override
  Future<StatementImport> importSms(List<SmsIn> messages, {required bool agree}) async {
    _record('importSms', {'messages': messages.length, 'agree': agree});
    smsBatches.add(messages);
    if (!agree) throw const ApiException('Agree to the statement upload consent first.', status: 422);
    final detail = fixtureMap('import_sms');
    _added(detail);
    return StatementImport.fromJson(detail);
  }

  @override
  Future<ImportList> imports() async => ImportList.fromJson({...fixtureMap('imports'), 'imports': importRows});

  @override
  Future<StatementImport> getImport(String id) async {
    _record('getImport', id);
    for (final name in ['import_detail', 'import_detail_pdf', 'import_needs_review', 'import_sms']) {
      final detail = fixtureMap(name);
      if (detail['id'] == id) return StatementImport.fromJson(detail);
    }
    return StatementImport.fromJson(fixtureMap('import_detail'));
  }

  @override
  Future<int> deleteImport(String id) async {
    _record('deleteImport', id);
    final row = importRows.firstWhere((row) => row['id'] == id);
    importRows = [
      for (final other in importRows)
        if (other['id'] != id) other,
    ];
    return (row['rows'] as Map)['added'] as int;
  }

  // --- subscriptions ---

  /// The register as GET /subscriptions returned it; answers change it like the server would.
  Json subscriptionRegister = fixtureMap('subscriptions');

  @override
  Future<SubscriptionRegister> subscriptions() async => SubscriptionRegister.fromJson(subscriptionRegister);

  @override
  Future<Subscription> subscriptionFeedback(String id, String feedback) async {
    _record('subscriptionFeedback', {'id': id, 'feedback': feedback});
    final rows = fixtureMaps(subscriptionRegister['subscriptions']);
    final row = rows.firstWhere((row) => row['id'] == id);
    final updated = {
      ...row,
      'feedback': {'answer': feedback, 'answered_at': '2026-12-26T10:00:00+00:00'},
      'check_in': null,
      'status': switch (feedback) {
        'not_using' => 'marked_unused',
        'ignore' => 'paused_by_user',
        _ => row['status'] == 'marked_unused' || row['status'] == 'paused_by_user' ? 'active' : row['status'],
      },
    };
    subscriptionRegister = {
      ...subscriptionRegister,
      'subscriptions': [for (final other in rows) other['id'] == id ? updated : other],
    };
    return Subscription.fromJson(updated);
  }

  // --- transactions and learned categories ---

  /// The transactions the server holds (one page, as GET /transactions returned it).
  List<Json> txnRows = fixtureMaps(fixtureMap('transactions_page')['items']);
  List<Json> ruleRows = fixtureList('category_rules');

  /// Every transactions request, in order: (filter, page).
  final txnRequests = <(TxnFilter, int)>[];

  Json _categoryLabel(String category) =>
      fixtureList('categories').firstWhere((row) => row['id'] == category)['label'] as Json;

  @override
  Future<TxnPage> transactions({TxnFilter filter = const TxnFilter(), int page = 1}) async {
    txnRequests.add((filter, page));
    return TxnPage.fromJson({...fixtureMap('transactions_page'), 'items': txnRows, 'page': page});
  }

  @override
  Future<SimilarPreview> similarTransactions(String txnId, {String? category}) async {
    _record('similarTransactions', {'id': txnId, 'category': category});
    return SimilarPreview.fromJson({
      ...fixtureMap('transactions_similar'),
      'transaction_id': txnId,
      'category': ?category,
    });
  }

  /// Like the server: the transaction becomes "user"; for "similar" the others paid to the same UPI ID become
  /// "learned".
  @override
  Future<RecategoriseResult> recategorise(String txnId, String category, {String applyTo = 'this'}) async {
    _record('recategorise', {'id': txnId, 'category': category, 'apply_to': applyTo});
    final handle = fixtureMap('transactions_similar')['rule']['match_value'] as String;
    final label = _categoryLabel(category);
    bool similar(Json row) =>
        applyTo == 'similar' && row['id'] != txnId && (row['narration'] as String).contains(handle);
    final updated = txnRows.where(similar).length;
    txnRows = [
      for (final row in txnRows)
        if (row['id'] == txnId)
          {...row, 'category': category, 'category_label': label, 'category_source': 'user'}
        else if (similar(row))
          {...row, 'category': category, 'category_label': label, 'category_source': 'learned'}
        else
          row,
    ];
    return RecategoriseResult.fromJson({
      'transaction': txnRows.firstWhere((row) => row['id'] == txnId),
      'updated': updated,
      'rule': applyTo == 'similar' ? ruleRows.first : null,
    });
  }

  @override
  Future<List<TxnCategory>> categories() async => fixtureList('categories').map(TxnCategory.fromJson).toList();

  @override
  Future<List<CategoryRule>> categoryRules() async => ruleRows.map(CategoryRule.fromJson).toList();

  @override
  Future<int> deleteCategoryRule(String id) async {
    _record('deleteCategoryRule', id);
    final rule = ruleRows.firstWhere((row) => row['id'] == id);
    ruleRows = [
      for (final row in ruleRows)
        if (row['id'] != id) row,
    ];
    return rule['transactions_now'] as int;
  }

  // --- living profile and budget plan ---

  /// The profile as GET /profile returned it; edits change the overrides (and rent or income) like the server.
  Json profileJson = fixtureMap('profile');
  Json historyJson = fixtureMap('profile_history');

  /// The plan as GET /budget returned it. Saving replaces the amounts; [budgetAfterSave] (e.g. the server's check
  /// and warnings) is merged over the answer when set.
  Json budgetJson = fixtureMap('budget');
  Json? budgetAfterSave;

  @override
  Future<MoneyProfile> moneyProfile() async => MoneyProfile.fromJson(profileJson);

  @override
  Future<MoneyProfile> updateMoneyProfile(Map<String, String?> overrides) async {
    _record('updateMoneyProfile', overrides);
    final kept = Map<String, dynamic>.from(profileJson['overrides'] as Map);
    for (final MapEntry(:key, :value) in overrides.entries) {
      if (value == null) {
        kept.remove(key);
      } else {
        kept[key] = {'value': value, 'set_at': '2026-12-02T15:00:00+00:00'};
      }
    }
    final fixed = Map<String, dynamic>.from(profileJson['fixed_costs'] as Map);
    final income = Map<String, dynamic>.from(profileJson['income'] as Map);
    if (overrides['rent'] case final rent?) {
      fixed['by_category'] = [
        for (final row in fixtureMaps(fixed['by_category']))
          row['category'] == 'rent' ? {...row, 'amount': rent, 'source': 'user_input'} : row,
      ];
    }
    if (overrides['income'] case final monthly?) {
      income
        ..['monthly'] = monthly
        ..['source'] = 'user_input';
    }
    profileJson = {...profileJson, 'overrides': kept, 'fixed_costs': fixed, 'income': income};
    return MoneyProfile.fromJson(profileJson);
  }

  @override
  Future<ProfileHistory> profileHistory() async => ProfileHistory.fromJson(historyJson);

  @override
  Future<BudgetPlan> budget() async => BudgetPlan.fromJson(budgetJson);

  @override
  Future<BudgetPlan> saveBudget(Map<String, String> amounts) async {
    _record('saveBudget', amounts);
    final labels = {
      for (final row in [...fixtureMaps(budgetJson['categories']), ...fixtureMaps(budgetJson['unplanned'])])
        row['category']: row,
    };
    budgetJson = {
      ...budgetJson,
      'source': 'user',
      'categories': [
        for (final MapEntry(:key, :value) in amounts.entries)
          {...?labels[key], 'category': key, 'amount': value, 'source': 'user'},
      ],
      'unplanned': [
        for (final row in fixtureMaps(budgetJson['unplanned']))
          if (!amounts.containsKey(row['category'])) row,
      ],
      ...?budgetAfterSave,
    };
    return BudgetPlan.fromJson(budgetJson);
  }

  // --- what-if planner ---

  /// Every simulate request, in order: the scenarios as sent and allocate_to.
  final simulateRequests = <(List<Json>, String?)>[];
  List<Json> savedScenarioRows = fixtureMaps(fixtureMap('plan_scenarios')['scenarios']);

  /// Replaces the simulate answer; else rent-style changes answer with the rent fixture and the rest with dining.
  Json? simulateJson;

  @override
  Future<PlanSimulation> simulatePlan(List<PlanScenario> scenarios, {String? allocateTo}) async {
    final body = [for (final scenario in scenarios) scenario.toJson()];
    simulateRequests.add((body, allocateTo));
    _record('simulatePlan', {'scenarios': body, 'allocate_to': allocateTo});
    final rent = scenarios.any((scenario) => scenario.type == 'fixed_cost_change');
    return PlanSimulation.fromJson(simulateJson ?? fixtureMap(rent ? 'plan_simulate_rent' : 'plan_simulate_dining'));
  }

  @override
  Future<List<SavedScenario>> savedScenarios() async => savedScenarioRows.map(SavedScenario.fromJson).toList();

  @override
  Future<SavedScenario> saveScenario(String name, List<PlanScenario> scenarios, {String? allocateTo}) async {
    final row = {
      'id': 'scenario-${savedScenarioRows.length + 1}',
      'name': name,
      'scenarios': [for (final scenario in scenarios) scenario.toJson()],
      'allocate_to': allocateTo,
      'created_at': '2026-12-02T15:00:00+00:00',
    };
    _record('saveScenario', row);
    savedScenarioRows = [row, ...savedScenarioRows];
    return SavedScenario.fromJson(row);
  }

  @override
  Future<void> deleteScenario(String id) async {
    _record('deleteScenario', id);
    savedScenarioRows = [
      for (final row in savedScenarioRows)
        if (row['id'] != id) row,
    ];
  }

  @override
  Future<OnTrackPlan> goalOnTrack(String goalId) async {
    _record('goalOnTrack', goalId);
    return OnTrackPlan.fromJson(fixtureMap('plan_on_track'));
  }

  // --- monthly review ---

  Json reviewListJson = fixtureMap('reviews');

  /// Every review request, in order: (month, language).
  final reviewRequests = <(String, String?)>[];

  @override
  Future<ReviewList> reviews() async => ReviewList.fromJson(reviewListJson);

  /// The fixture month (2026-11) as the server composed it; other months are the server's 404.
  @override
  Future<MonthlyReview> review(String month, {String? language}) async {
    reviewRequests.add((month, language));
    final json = fixtureMap('review_month');
    if (json['month'] != month) throw const ApiException('No review for that month yet.', status: 404);
    return MonthlyReview.fromJson(json);
  }

  // --- Saathi chat ---

  /// The fixture holding the real API's answer to each message (tool/export_fixtures.py). Other messages get the
  /// greeting reply, with the user's text as sent.
  Map<String, String> chatReplies = {
    'Hello': 'assistant_greeting',
    'नमस्ते': 'assistant_greeting_hi',
    'नमस्कार, तुम्ही काय करू शकता?': 'assistant_greeting_mr',
    'I want to buy a car': 'assistant_car_1',
    '8 lakh': 'assistant_car_2',
    'Mera EMI Friday ko hai lekin salary Monday ko aayegi': 'assistant_emi',
    'How prepared am I for an emergency?': 'assistant_readiness',
    'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.': 'assistant_hospital',
    'I want to save 10 lakh for a car by December 2028': 'assistant_goal_draft',
    'Can I afford a car for 8 lakh?': 'assistant_afford',
    'I need a car loan of 6.4 lakh': 'assistant_loan',
    'How much did I spend last month?': 'assistant_insights',
    'What is my net worth?': 'assistant_net_worth',
    'What is my credit score?': 'assistant_credit',
    'What if my salary is late by 10 days?': 'assistant_what_if',
    'Which mutual fund should I buy?': 'assistant_investment_advice',
    'What am I paying for every month?': 'assistant_subscriptions',
    'What if I cut dining out by 30%?': 'assistant_scenario',
  };

  /// Every message sent, in order: (text, conversation id).
  final sentMessages = <(String, String?)>[];

  /// Makes sendMessage fail while set.
  ApiException? sendError;

  /// Holds sendMessage until completed, so a test can see the typing indicator.
  Completer<void>? holdSend;

  List<Json> conversationRows = fixtureList('assistant_conversations');

  @override
  Future<SendResult> sendMessage(String text, {String? conversationId}) async {
    sentMessages.add((text, conversationId));
    _record('sendMessage', {'text': text, 'conversation_id': conversationId});
    if (holdSend != null) await holdSend!.future;
    if (sendError != null) throw sendError!;
    final json = fixtureMap(chatReplies[text] ?? 'assistant_greeting');
    json['user'] = {...json['user'] as Map, 'text': text};
    if (conversationId != null) json['conversation'] = {...json['conversation'] as Map, 'id': conversationId};
    return SendResult.fromJson(json);
  }

  @override
  Future<List<ConversationSummary>> conversations() async =>
      conversationRows.map(ConversationSummary.fromJson).toList();

  @override
  Future<ConversationDetail> conversation(String id) async {
    _record('conversation', id);
    final detail = fixtureMap('assistant_car_conversation');
    if (detail['id'] != id) throw const ApiException('Conversation not found.', status: 404);
    return ConversationDetail.fromJson(detail);
  }

  @override
  Future<ConversationSummary> renameConversation(String id, String title) async {
    _record('renameConversation', {'id': id, 'title': title});
    conversationRows = [
      for (final row in conversationRows) row['id'] == id ? {...row, 'title': title} : row,
    ];
    return ConversationSummary.fromJson(conversationRows.firstWhere((row) => row['id'] == id));
  }

  @override
  Future<void> deleteConversation(String id) async {
    _record('deleteConversation', id);
    conversationRows = [
      for (final row in conversationRows)
        if (row['id'] != id) row,
    ];
  }

  @override
  Future<void> seedRahul() async => _record('seedRahul');

  @override
  Future<void> seedPriya({String stage = 'mid_month'}) async => _record('seedPriya', stage);

  @override
  Future<DevClock> timeTravel(String target) async {
    _record('timeTravel', target);
    return DevClock.fromJson(fixtureMap('clock'));
  }

  @override
  Future<void> runSignals() async => _record('runSignals');
}

/// Stands in for the Android SMS consent prompt: [arrive] is a code the user allowed Saathi to read.
class FakeSmsCodes implements SmsCodeReader {
  final _codes = StreamController<String>.broadcast();

  void arrive(String code) => _codes.add(code);

  @override
  Stream<String> codes({int length = 6}) => _codes.stream;
}

class FakeBiometrics implements Biometrics {
  FakeBiometrics([this.result = GateResult.passed]);

  GateResult result;
  int asked = 0;

  @override
  Future<GateResult> confirm(String reason) async {
    asked++;
    return result;
  }
}

/// The phone's approval key without hardware: records what it was asked to sign; [signFailure] makes the next
/// biometric prompt fail.
class FakeApprovalKeys implements ApprovalKeys {
  bool available = true;
  ApprovalKeyFailure? signFailure;
  final created = <String>[];
  final deleted = <String>[];

  /// (alias, payload, prompt title) for each signature.
  final signed = <(String, String, String)>[];
  List<int>? attestationChallenge;

  static final publicKey = base64Encode([4, ...List.filled(64, 7)]);

  @override
  Future<KeyAvailability> isAvailable() async =>
      KeyAvailability(available: available, reason: available ? null : 'none_enrolled');

  @override
  Future<DeviceKey> createKey(String alias, {List<int>? attestationChallenge}) async {
    created.add(alias);
    this.attestationChallenge = attestationChallenge;
    return DeviceKey(publicKey: publicKey, attestation: const ['MIIBsynthetic-leaf', 'MIIBsynthetic-root']);
  }

  @override
  Future<String> sign(String alias, String payload, BiometricPromptText prompt) async {
    signed.add((alias, payload, prompt.title));
    if (signFailure case final failure?) {
      signFailure = null;
      throw ApprovalKeyException(failure);
    }
    return base64Encode(utf8.encode('der-signature:$payload'));
  }

  @override
  Future<void> deleteKey(String alias) async => deleted.add(alias);
}

/// The microphone for live voice: [speak] sends audio as the device would, in chunks of any size.
class FakeMic implements MicStream {
  bool allowed = true;
  StreamController<Uint8List>? _audio;

  bool get on => _audio != null;

  @override
  Future<Stream<Uint8List>?> start() async {
    if (!allowed) return null;
    return (_audio = StreamController<Uint8List>()).stream;
  }

  @override
  Future<void> stop() async {
    unawaited(_audio?.close());
    _audio = null;
  }

  void speak([int bytes = 3200]) => _audio?.add(Uint8List(bytes));
}

/// The speaker for live voice: what was played, and how often it was silenced.
class FakePcmPlayer implements PcmPlayer {
  final played = <int>[];
  int flushes = 0;
  int? sampleRate;

  @override
  Future<void> open(int sampleRate) async => this.sampleRate = sampleRate;

  @override
  void play(Uint8List pcm) => played.add(pcm.length);

  @override
  Future<void> flush() async => flushes++;

  @override
  Future<void> close() async => sampleRate = null;
}

/// One connection to the voice gateway, with the server's side ([accept], [json], [audio], [hangUp]) for tests.
class FakeVoiceConnection implements VoiceConnection {
  FakeVoiceConnection(this.uri, this.token);

  final Uri uri;
  final String token;
  final sent = <Object>[];
  final _incoming = StreamController<Object?>();
  int? _closeCode;
  bool closed = false;

  @override
  Stream<Object?> get messages => _incoming.stream;

  @override
  int? get closeCode => _closeCode;

  @override
  void send(Object message) => sent.add(message);

  @override
  Future<void> close() async {
    closed = true;
    unawaited(_incoming.close());
  }

  void accept() => json({
    'type': 'ready',
    'session_id': 's1',
    'vad': uri.queryParameters['vad'] ?? 'auto',
    'output': {'sample_rate': 24000},
  });

  void json(Map<String, Object?> message) => _incoming.add(jsonEncode(message));

  void audio(int bytes) => _incoming.add(Uint8List(bytes));

  void hangUp(int code) {
    _closeCode = code;
    unawaited(_incoming.close());
  }

  List<Object?> get controls => [for (final item in sent.whereType<String>()) jsonDecode(item)];

  List<int> get frames => [for (final item in sent.whereType<List<int>>()) item.length];
}

class FakeVoiceServer {
  final connections = <FakeVoiceConnection>[];

  FakeVoiceConnection get last => connections.last;

  VoiceConnection connect(Uri uri, String accessToken) {
    final connection = FakeVoiceConnection(uri, accessToken);
    connections.add(connection);
    return connection;
  }
}

class FakeVoiceAuth implements VoiceAuth {
  String? token = 'test-access';
  bool refreshWorks = true;
  int refreshes = 0;

  @override
  Future<String?> accessToken() async => token;

  @override
  Future<bool> refresh() async {
    refreshes++;
    return refreshWorks;
  }
}

/// Read-aloud without a speaker: [finish] ends the clip that is playing, as the end of the audio would.
class FakePlayback implements AudioPlayback {
  final played = <(int, String)>[];
  Completer<void>? _playing;

  bool get playing => _playing != null;

  @override
  Future<void> play(List<int> bytes, {required String mimeType}) async {
    await stop();
    played.add((bytes.length, mimeType));
    final playing = _playing = Completer<void>();
    await playing.future;
  }

  void finish() => stop();

  @override
  Future<void> stop() async {
    final playing = _playing;
    _playing = null;
    if (playing != null && !playing.isCompleted) playing.complete();
  }
}

/// The file the user "chooses"; null as if they cancelled. [picks] counts how often the picker opened.
class FakeStatementPicker implements StatementPicker {
  PickedDocument? file = PickedDocument(name: 'sbi_statement.csv', bytes: utf8.encode('Txn Date,Description,Debit'));
  int picks = 0;

  @override
  Future<PickedDocument?> pick() async {
    picks++;
    return file;
  }
}

class FakePhotos implements PhotoSource {
  static const jpeg = PickedFile(bytes: [0xFF, 0xD8, 0xFF, 0xE0, 1, 2, 3], contentType: 'image/jpeg');

  @override
  Future<PickedFile?> takePhoto() async => jpeg;

  @override
  Future<PickedFile?> pickFromGallery() async => jpeg;
}

/// A live timeline the test drives by adding case snapshots.
class FakeCaseStream implements CaseStreamClient {
  final controller = StreamController<CaseView>.broadcast();

  @override
  Stream<CaseView> watch(String caseId) => controller.stream;

  Future<void> close() => controller.close();
}

class FakeLocation implements LocationSource {
  FakeLocation([this.where = const Coordinates(18.5913, 73.7389)]);

  /// Null: location off or refused.
  Coordinates? where;

  @override
  Future<Coordinates?> approximate() async => where;
}

class MemoryEncryptedStore implements EncryptedStore {
  final files = <String, List<int>>{};

  @override
  Future<void> putBytes(String name, List<int> data) async => files[name] = List.of(data);

  @override
  Future<List<int>?> getBytes(String name) async => files[name];

  @override
  Future<void> putJson(String name, Object? value) => putBytes(name, utf8.encode(jsonEncode(value)));

  @override
  Future<Object?> getJson(String name) async => files.containsKey(name) ? jsonDecode(utf8.decode(files[name]!)) : null;

  @override
  Future<void> delete(String name) async => files.remove(name);

  @override
  Future<void> wipe() async => files.clear();
}
