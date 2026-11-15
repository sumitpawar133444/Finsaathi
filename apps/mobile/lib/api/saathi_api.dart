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

  // Voice (M15). [consent]: the user agreed that the audio or text goes to the speech service (Sarvam AI).
  Future<Transcript> transcribe(
    List<int> audio, {
    String mimeType = 'audio/m4a',
    String? languageHint,
    bool consent = false,
  });

  /// Saathi's [text] (at most 1500 characters) read aloud in [language] (en, hi, mr or hinglish).
  Future<SpeechClip> speak(String text, {required String language, bool consent = false});

  // Money SOS and cases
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

  // Savings goals
  /// Active first, then paused, then completed.
  Future<List<Goal>> listGoals();
  Future<Goal> getGoal(String id);

  /// [fields] as the API takes them: name, type, target_amount, target_date, current_savings, monthly_contribution
  /// and priority, with amounts as decimal strings.
  Future<Goal> createGoal(Json fields);

  /// Only the fields that change, including status; target_date and monthly_contribution may be null.
  Future<Goal> updateGoal(String id, Json changes);
  Future<void> deleteGoal(String id);

  // Loans and "Can I afford it?"
  Future<LenderCatalogue> lenders();

  /// [amount] in rupees as typed (a decimal string); without [tenureMonths] the category's usual length.
  Future<LoanComparison> compareLoans(String category, String amount, {int? tenureMonths});
  Future<AffordResult> afford(AffordRequest request);

  // Money picture (M12). Without the purpose's consent these throw an [ApiException] with [ApiException.needsConsent].
  /// [month] as YYYY-MM; without it the last whole month.
  Future<InsightsReport> insights({String? month});
  Future<NetWorth> netWorth();
  Future<CreditHealth> credit();

  /// The user read the consent text and agrees: Saathi fetches the credit report.
  Future<CreditHealth> grantCreditConsent();

  /// Withdraws the consent; the server deletes the report.
  Future<void> revokeCreditConsent();
  Future<CreditSimulation> simulateCredit(String scenario);

  /// [skip]: recurring payment ids to leave out.
  Future<WhatIfResult> whatIf({int salaryDelayDays = 0, List<String> skip = const []});

  // Saathi chat
  /// Sends [text]; without [conversationId] a new conversation starts.
  Future<SendResult> sendMessage(String text, {String? conversationId});

  /// Newest first.
  Future<List<ConversationSummary>> conversations();
  Future<ConversationDetail> conversation(String id);
  Future<ConversationSummary> renameConversation(String id, String title);
  Future<void> deleteConversation(String id);

  // Demo tools (dev builds of the API only)
  Future<void> seedRahul();
  Future<DevClock> timeTravel(String target);
  Future<void> runSignals();
}
