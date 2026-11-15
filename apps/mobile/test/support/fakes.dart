import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:saathi/api/case_stream.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/api/saathi_api.dart';
import 'package:saathi/core/biometrics.dart';
import 'package:saathi/core/local_vault.dart';
import 'package:saathi/core/location.dart';
import 'package:saathi/core/media.dart';
import 'package:saathi/core/sms_code.dart';

/// A response the real API returned for the Rahul scenario (tool/export_fixtures.py).
Object? fixture(String name) => jsonDecode(File('test/fixtures/api/$name.json').readAsStringSync());

Json fixtureMap(String name) => Map<String, dynamic>.from(fixture(name)! as Map);

List<Json> fixtureList(String name) =>
    (fixture(name)! as List).map((item) => Map<String, dynamic>.from(item as Map)).toList();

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

  @override
  Future<Readiness> readiness() async => Readiness.fromJson(fixtureMap('readiness'));

  @override
  Future<List<SaathiAlert>> alerts() async => fixtureList('alerts').map(SaathiAlert.fromJson).toList();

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
  Future<CaseView> approveCase(String caseId, String optionId, {required String method}) async {
    _record('approveCase', {'case': caseId, 'option': optionId, 'method': method});
    return CaseView.fromJson(fixtureMap('case_approved'));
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
  Future<Appeal> approveSendAppeal(String id, {required String method}) async {
    _record('approveSendAppeal', {'id': id, 'method': method});
    return Appeal.fromJson({...fixtureMap('appeal'), 'status': 'sent', 'grievance_ref': 'SYN-GRV-0001'});
  }

  @override
  Future<List<MoneyOwed>> moneyOwed() async => fixtureList('money_owed').map(MoneyOwed.fromJson).toList();

  @override
  Future<MoneyOwed> raiseDispute(String id, {required String method}) async {
    _record('raiseDispute', {'id': id, 'method': method});
    return MoneyOwed.fromJson({...fixtureList('money_owed').first, 'status': 'disputed'});
  }

  // --- fraud shield ---

  /// Replaces the Scam SOS result (to test how the app words other bank answers).
  Json? scamSosOverride;

  @override
  Future<FraudScanResult> suspiciousActivity() async => FraudScanResult.fromJson(fixtureMap('fraud_suspicious'));

  @override
  Future<ScamSosResult> raiseScamSos({required String method, List<String>? txnRefs}) async {
    _record('raiseScamSos', {'method': method, 'txn_refs': txnRefs});
    return ScamSosResult.fromJson(scamSosOverride ?? fixtureMap('fraud_sos'));
  }

  @override
  Future<ScamSosResult> scamSos(String caseId) async =>
      ScamSosResult.fromJson(scamSosOverride ?? fixtureMap('fraud_sos'));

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

class FakeRecorder implements VoiceRecorder {
  bool recording = false;
  bool allowed = true;

  @override
  Future<bool> start() async => recording = allowed;

  @override
  Future<List<int>?> stop() async {
    recording = false;
    return [0, 1, 2, 3];
  }

  @override
  Future<void> cancel() async => recording = false;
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
