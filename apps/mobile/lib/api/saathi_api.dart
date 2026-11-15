import 'models.dart';

/// Typed client for the Saathi 2.0 API (spec §9). [DioSaathiApi] talks to the server; tests use fakes.
abstract interface class SaathiApi {
  // Sign-in and profile
  Future<OtpSent> requestOtp(String phone, {String? language});
  Future<AuthResult> verifyOtp(String phone, String code, {String? device});
  Future<void> logout();
  Future<Me> me();
  Future<Me> updateMe({String? name, String? language, String? city});

  /// Sends a code to the user's phone; returns where it went (masked).
  Future<String> requestDeleteCode();

  /// Deletes the account and everything held under it, with the code from [requestDeleteCode].
  Future<void> deleteAccount(String code);

  // Signals
  Future<Readiness> readiness();
  Future<List<SaathiAlert>> alerts();
  Future<SaathiAlert> actOnAlert(String id);
  Future<SaathiAlert> dismissAlert(String id);

  // Account Aggregator consents
  Future<List<ConsentTemplate>> consentTemplates();
  Future<List<Consent>> consents();
  Future<ConsentCreated> createConsent(String template);
  Future<Consent> revokeConsent(String id);
  Future<void> revokeAllConsents();

  // Family Circle
  Future<FamilyOverview> family();
  Future<InviteResult> requestToJoin({required String ownerPhone, required String relation, String? ownerAlias});
  Future<FamilyMember> acceptInvite(String inviteId, String code);
  Future<FamilyMember> setScopes(String memberId, Map<String, bool> scopes);
  Future<FamilyMember> removeMember(String memberId);

  // Money SOS and cases
  Future<Transcript> transcribe(List<int> audio, {String mimeType = 'audio/m4a', String? languageHint});
  Future<CaseView> openCase(String text, {String? actingForUserId});
  Future<List<CaseView>> cases();
  Future<CaseView> getCase(String id);
  Future<CaseDocument> addCaseDocument(
    String caseId, {
    required List<int> bytes,
    required String contentType,
    required String docType,
  });
  Future<CaseView> approveCase(String caseId, String optionId, {required String method});

  // Recover
  Future<List<Appeal>> appeals();
  Future<Appeal> appeal(String id);
  Future<Appeal> openAppeal(String letterText, {String? actingForUserId});
  Future<Appeal> approveSendAppeal(String id, {required String method});
  Future<List<MoneyOwed>> moneyOwed();
  Future<MoneyOwed> raiseDispute(String id, {required String method});

  // Fraud shield and Scam SOS
  Future<FraudScanResult> suspiciousActivity();
  Future<ScamSosResult> raiseScamSos({required String method, List<String>? txnRefs});
  Future<ScamSosResult> scamSos(String caseId);

  // Cashless navigator
  Future<List<PolicySummary>> policies();
  Future<HospitalSearch> networkHospitals(String policyId, {double? lat, double? lng});
  Future<PreauthStatus> preauthStatus(String caseId);

  // Emergency vault
  Future<List<VaultDoc>> vaultDocuments();
  Future<VaultDoc> uploadVaultDocument({
    required List<int> bytes,
    required String contentType,
    required String docType,
    String? title,
    String? ownerUserId,
  });
  Future<List<int>> vaultContent(String documentId);
  Future<void> deleteVaultDocument(String documentId);
  Future<VaultDoc> shareVaultDocument(String documentId, String memberUserId);
  Future<VaultDoc> unshareVaultDocument(String documentId, String memberUserId);

  // Demo tools (dev builds of the API only)
  Future<void> seedRahul();
  Future<DevClock> timeTravel(String target);
  Future<void> runSignals();
}
