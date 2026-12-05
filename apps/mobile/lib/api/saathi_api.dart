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

  // Try the demo: a synthetic family, no sign-up.
  /// Whether the server offers "Try the demo" (GET /demo/available).
  Future<bool> demoAvailable();

  /// Signs in as a fresh demo family's first person and stores the session like [verifyOtp]. [language] is the
  /// app's (en, hi or mr). Throws an [ApiException] with code demo_off (404), rate_limited (429, with
  /// [ApiException.retryAfter]) or demo_full (503).
  Future<DemoSession> startDemo({required String language});

  /// The demo family of the signed-in person; null when they are not a demo person (404).
  Future<DemoView?> demo();

  /// Signs in as another person of the same demo family ([person] is their key, e.g. "baba").
  Future<DemoSession> switchDemoPerson(String person);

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
  // The four journeys that write (G4): each answer carries `approval` when something waits for the user's approval;
  // nothing has been carried out until that approval's signature is accepted. A null approval is final as before.
  Future<CaseView> approveCase(String caseId, String optionId);

  // Recover
  Future<List<Appeal>> appeals();
  Future<Appeal> appeal(String id);
  Future<Appeal> openAppeal(String letterText, {String? actingForUserId});
  Future<Appeal> approveSendAppeal(String id);
  Future<List<MoneyOwed>> moneyOwed();
  Future<MoneyOwed> raiseDispute(String id);

  // Fraud shield and Scam SOS
  Future<FraudScanResult> suspiciousActivity();
  Future<ScamSosResult> raiseScamSos({List<String>? txnRefs});
  Future<ScamSosResult> scamSos(String caseId);

  // Strict approvals (G4, docs/GEMINI_PROTOTYPE_PLAN.md §5)
  Future<List<ApprovalDevice>> approvalDevices();

  /// [platform] is android or ios; the payload is what the new key signs as proof.
  Future<SigningChallenge> deviceRegistrationChallenge(String platform);

  /// [publicKey]: base64 SPKI DER (Android) or the 65-byte X9.63 point (iOS); [proof]: base64 DER signature by the
  /// new key over the registration payload; [attestation]: the key's certificate chain, base64 DER, when there is one.
  Future<ApprovalDevice> registerApprovalDevice({
    required String platform,
    required String challenge,
    required String label,
    required String publicKey,
    required String proof,
    List<String>? attestation,
  });
  Future<ApprovalDevice> revokeApprovalDevice(String id);
  Future<ApprovalView> approval(String id);

  /// Loans: the Key Fact Statement was read and accepted.
  Future<ApprovalView> acknowledgeKfs(String id);

  /// The typed fallback (debug builds); live voice sends the transcript to the server itself.
  Future<SpokenCheck> confirmSpoken(String id, String transcript, {String? audioSha256});
  Future<SigningChallenge> approvalChallenge(String id, String deviceId);

  /// [signature]: base64 DER over the challenge's payload. The actions run once the server accepts it.
  Future<ApprovalOutcome> submitApprovalSignature(
    String id, {
    required String deviceId,
    required String challenge,
    required String signature,
  });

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

  // Statement uploads (Coach C1-C3). [agree]: the user read the consent wording and agrees to the upload.
  /// Throws an [ApiException] with status 413 (too big), 415 (not a CSV or PDF) or 422 (nothing readable, no
  /// consent, or code "pdf_password_required" when a protected PDF's [password] is missing or wrong). The password
  /// is sent once with the file and never kept.
  Future<StatementImport> uploadImport(
    List<int> bytes,
    String name, {
    required bool agree,
    String? password,
    void Function(int sent, int total)? onProgress,
  });

  /// Pasted or shared bank SMS as one upload of kind "sms" (POST /imports/sms).
  Future<StatementImport> importSms(List<SmsIn> messages, {required bool agree});
  Future<ImportList> imports();
  Future<StatementImport> getImport(String id);

  /// Deletes the upload, its file and its transactions; returns how many transactions went.
  Future<int> deleteImport(String id);

  // Subscriptions (Coach C5)
  Future<SubscriptionRegister> subscriptions();

  /// The user's answer to "still using it?": [feedback] is "using", "not_using" or "ignore".
  Future<Subscription> subscriptionFeedback(String id, String feedback);

  // Transactions and learned categories (Coach C4)
  Future<TxnPage> transactions({TxnFilter filter = const TxnFilter(), int page = 1});

  /// What "apply to similar" with [category] would change.
  Future<SimilarPreview> similarTransactions(String txnId, {String? category});

  /// [applyTo] is "this" or "similar" (which also teaches a rule).
  Future<RecategoriseResult> recategorise(String txnId, String category, {String applyTo = 'this'});
  Future<List<TxnCategory>> categories();
  Future<List<CategoryRule>> categoryRules();

  /// Deletes the rule; returns how many transactions went back to their earlier category.
  Future<int> deleteCategoryRule(String id);

  // Living profile and budget plan (Coach C6)
  Future<MoneyProfile> moneyProfile();

  /// The user's own figures: keys income, rent and emergency_fund_target_months with decimal strings; a null value
  /// removes that figure so the worked-out one is used again.
  Future<MoneyProfile> updateMoneyProfile(Map<String, String?> overrides);
  Future<ProfileHistory> profileHistory();
  Future<BudgetPlan> budget();

  /// [amounts]: category to monthly amount as typed (decimal strings). The server checks the plan.
  Future<BudgetPlan> saveBudget(Map<String, String> amounts);

  // What-if planner (Coach C7). Modelling, not advice: the server works out every figure.
  Future<PlanSimulation> simulatePlan(List<PlanScenario> scenarios, {String? allocateTo});
  Future<List<SavedScenario>> savedScenarios();
  Future<SavedScenario> saveScenario(String name, List<PlanScenario> scenarios, {String? allocateTo});
  Future<void> deleteScenario(String id);

  /// The cheapest category cuts (within the server's caps) that bring the goal back on track.
  Future<OnTrackPlan> goalOnTrack(String goalId);

  // Monthly review (Coach C9)
  Future<ReviewList> reviews();

  /// [month] as YYYY-MM; [language] (en, hi or mr) for the narration. 404 for a month without a review.
  Future<MonthlyReview> review(String month, {String? language});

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

  /// The coach persona Priya (docs/COACH_BUILD_PLAN.md §5); [stage] is none, start, mid_month or month_end.
  Future<void> seedPriya({String stage = 'mid_month'});
  Future<DevClock> timeTravel(String target);
  Future<void> runSignals();
}
