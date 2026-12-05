import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:dio/io.dart';

import '../core/config.dart';
import '../core/pinning.dart';
import '../core/secure_store.dart';
import 'models.dart';
import 'saathi_api.dart';

const _noAuth = 'saathi.no_auth';
const _retried = 'saathi.retried';

/// [SaathiApi] over HTTP. Adds the access token to each call, refreshes it shortly before it expires (and once
/// more on a 401), and turns failures into [ApiException]s with the server's message.
class DioSaathiApi implements SaathiApi {
  DioSaathiApi(this._dio, this._tokens, {this.onSignedOut}) {
    _dio.interceptors.add(_AuthInterceptor(this));
  }

  factory DioSaathiApi.create(AppConfig config, TokenStore tokens, {void Function()? onSignedOut}) {
    final dio = Dio(
      BaseOptions(
        baseUrl: config.apiBaseUrl,
        connectTimeout: const Duration(seconds: 10),
        sendTimeout: const Duration(seconds: 30),
        receiveTimeout: const Duration(seconds: 30),
      ),
    )..httpClientAdapter = IOHttpClientAdapter(createHttpClient: () => pinnedHttpClient(config.certPins));
    return DioSaathiApi(dio, tokens, onSignedOut: onSignedOut);
  }

  final Dio _dio;
  final TokenStore _tokens;

  /// Called when the session cannot be refreshed: the user must sign in again.
  void Function()? onSignedOut;

  Future<bool>? _refreshing;

  /// Swap the refresh token for a new pair. Concurrent callers share one request.
  Future<bool> refreshSession() => _refreshing ??= _refresh().whenComplete(() => _refreshing = null);

  Future<bool> _refresh() async {
    final refresh = await _tokens.refreshToken();
    if (refresh == null) return false;
    try {
      final response = await _dio.post<Object?>(
        '/auth/refresh',
        data: {'refresh_token': refresh},
        options: Options(extra: {_noAuth: true}),
      );
      final result = AuthResult.fromJson(response.data! as Json);
      await _tokens.save(access: result.accessToken, refresh: result.refreshToken);
      return true;
    } on DioException catch (error) {
      if (error.response?.statusCode == 401) {
        await _tokens.clear();
        onSignedOut?.call();
      }
      return false;
    }
  }

  Future<T> _send<T>(
    String method,
    String path,
    T Function(Object? data) parse, {
    Object? body,
    Map<String, Object?>? query,
    bool auth = true,
  }) async {
    try {
      final response = await _dio.request<Object?>(
        path,
        data: body,
        queryParameters: query,
        options: Options(method: method, extra: {_noAuth: !auth}),
      );
      return parse(response.data);
    } on DioException catch (error) {
      throw translateError(error);
    }
  }

  Future<T> _get<T>(String path, T Function(Object? data) parse) => _send('GET', path, parse);

  Future<T> _post<T>(String path, T Function(Object? data) parse, {Object? body, Map<String, Object?>? query}) =>
      _send('POST', path, parse, body: body, query: query);

  static Json _json(Object? data) => data! as Json;

  static List<T> _list<T>(Object? data, T Function(Json json) parse) =>
      (data! as List).map((item) => parse(item as Json)).toList();

  // --- sign-in and profile ---

  @override
  Future<OtpSent> requestOtp(String phone, {String? language}) => _send(
    'POST',
    '/auth/otp/request',
    (data) => OtpSent.fromJson(_json(data)),
    body: {'phone': phone, 'language': ?language},
    auth: false,
  );

  @override
  Future<AuthResult> verifyOtp(String phone, String code, {String? device}) async {
    final result = await _send(
      'POST',
      '/auth/otp/verify',
      (data) => AuthResult.fromJson(_json(data)),
      body: {'phone': phone, 'code': code, 'device': ?device},
      auth: false,
    );
    await _tokens.save(access: result.accessToken, refresh: result.refreshToken);
    return result;
  }

  @override
  Future<void> logout() async {
    final refresh = await _tokens.refreshToken();
    await _tokens.clear();
    if (refresh == null) return;
    try {
      await _send('POST', '/auth/logout', (_) {}, body: {'refresh_token': refresh}, auth: false);
    } on ApiException {
      // Signed out on this phone either way; the server session expires on its own.
    }
  }

  @override
  Future<Me> me() => _get('/me', (data) => Me.fromJson(_json(data)));

  @override
  Future<Me> updateMe({String? name, String? language, String? city}) => _send(
    'PATCH',
    '/me',
    (data) => Me.fromJson(_json(data)),
    body: {'name': ?name, 'language': ?language, 'city': ?city},
  );

  @override
  Future<String> requestDeleteCode() => _send('POST', '/me/delete/code', (data) => _json(data)['sent_to']! as String);

  @override
  Future<void> deleteAccount(String code) => _send('DELETE', '/me', (_) {}, body: {'code': code});

  // --- try the demo ---

  @override
  Future<bool> demoAvailable() =>
      _send('GET', '/demo/available', (data) => _json(data)['enabled'] == true, auth: false);

  /// The app takes the refresh token from the body, so it never sends the web client's header.
  @override
  Future<DemoSession> startDemo({required String language}) => _storeDemoSession(
    _send(
      'POST',
      '/demo/start',
      (data) => DemoSession.fromJson(_json(data)),
      body: {'language': language},
      auth: false,
    ),
  );

  @override
  Future<DemoView?> demo() async {
    try {
      return await _get('/demo', (data) => DemoView.fromJson(_json(data)));
    } on ApiException catch (error) {
      if (error.status == 404) return null;
      rethrow;
    }
  }

  @override
  Future<DemoSession> switchDemoPerson(String person) =>
      _storeDemoSession(_post('/demo/switch', (data) => DemoSession.fromJson(_json(data)), body: {'person': person}));

  Future<DemoSession> _storeDemoSession(Future<DemoSession> request) async {
    final session = await request;
    await _tokens.save(access: session.auth.accessToken, refresh: session.auth.refreshToken);
    return session;
  }

  // --- signals ---

  @override
  Future<Readiness> readiness() => _get('/readiness', (data) => Readiness.fromJson(_json(data)));

  @override
  Future<List<SaathiAlert>> alerts() => _get('/alerts', (data) => _list(data, SaathiAlert.fromJson));

  @override
  Future<SaathiAlert> actOnAlert(String id) => _post('/alerts/$id/act', (data) => SaathiAlert.fromJson(_json(data)));

  @override
  Future<SaathiAlert> dismissAlert(String id) =>
      _post('/alerts/$id/dismiss', (data) => SaathiAlert.fromJson(_json(data)));

  // --- consents ---

  @override
  Future<List<ConsentTemplate>> consentTemplates() =>
      _get('/aa/templates', (data) => _list(data, ConsentTemplate.fromJson));

  @override
  Future<List<Consent>> consents() => _get('/aa/consents', (data) => _list(data, Consent.fromJson));

  @override
  Future<ConsentCreated> createConsent(String template) =>
      _post('/aa/consents', (data) => ConsentCreated.fromJson(_json(data)), body: {'template': template});

  @override
  Future<Consent> revokeConsent(String id) =>
      _post('/aa/consents/$id/revoke', (data) => Consent.fromJson(_json(data)['consent'] as Json));

  @override
  Future<void> revokeAllConsents() => _post('/aa/consents/revoke-all', (_) {});

  // --- Family Circle ---

  @override
  Future<FamilyOverview> family() => _get('/family', (data) => FamilyOverview.fromJson(_json(data)));

  @override
  Future<InviteResult> requestToJoin({required String ownerPhone, required String relation, String? ownerAlias}) =>
      _post(
        '/family/invites',
        (data) => InviteResult.fromJson(_json(data)),
        body: {'owner_phone': ownerPhone, 'relation': relation, 'owner_alias': ?ownerAlias},
      );

  @override
  Future<FamilyMember> acceptInvite(String inviteId, String code) =>
      _post('/family/invites/$inviteId/accept', (data) => FamilyMember.fromJson(_json(data)), body: {'otp': code});

  @override
  Future<FamilyMember> setScopes(String memberId, Map<String, bool> scopes) => _send(
    'PATCH',
    '/family/members/$memberId/scopes',
    (data) => FamilyMember.fromJson(_json(data)),
    body: {'scopes': scopes},
  );

  @override
  Future<FamilyMember> removeMember(String memberId) =>
      _send('DELETE', '/family/members/$memberId', (data) => FamilyMember.fromJson(_json(data)));

  // --- voice ---

  @override
  Future<Transcript> transcribe(
    List<int> audio, {
    String mimeType = 'audio/m4a',
    String? languageHint,
    bool consent = false,
  }) => _post(
    '/speech/transcribe',
    (data) => Transcript.fromJson(_json(data)),
    body: FormData.fromMap({
      'audio': MultipartFile.fromBytes(audio, filename: 'sos.m4a', contentType: DioMediaType.parse(mimeType)),
      'language_hint': ?languageHint,
      'consent_to_process_voice': '$consent',
    }),
  );

  @override
  Future<SpeechClip> speak(String text, {required String language, bool consent = false}) async {
    try {
      final response = await _dio.post<List<int>>(
        '/speech/speak',
        data: {'text': text, 'language': language, 'consent_to_process_voice': consent},
        options: Options(responseType: ResponseType.bytes),
      );
      return SpeechClip(
        bytes: response.data ?? const [],
        mimeType: response.headers.value('content-type')?.split(';').first ?? 'audio/wav',
      );
    } on DioException catch (error) {
      throw translateError(_decodedError(error));
    }
  }

  // --- Money SOS and cases ---

  @override
  Future<CaseView> openCase(String text, {String? actingForUserId}) => _post(
    '/cases',
    (data) => CaseView.fromJson(_json(data)),
    body: {'text': text, 'acting_for_user_id': ?actingForUserId},
  );

  @override
  Future<List<CaseView>> cases() => _get('/cases', (data) => _list(data, CaseView.fromJson));

  @override
  Future<CaseView> getCase(String id) => _get('/cases/$id', (data) => CaseView.fromJson(_json(data)));

  @override
  Future<CaseDocument> addCaseDocument(
    String caseId, {
    required List<int> bytes,
    required String contentType,
    required String docType,
  }) => _post(
    '/cases/$caseId/documents',
    (data) => CaseDocument.fromJson(_json(data)),
    body: FormData.fromMap({
      'file': MultipartFile.fromBytes(
        bytes,
        filename: contentType == 'application/pdf' ? 'document.pdf' : 'photo.${contentType.split('/').last}',
        contentType: DioMediaType.parse(contentType),
      ),
      'doc_type': docType,
    }),
  );

  @override
  Future<CaseView> approveCase(String caseId, String optionId) =>
      _post('/cases/$caseId/approve', (data) => CaseView.fromJson(_json(data)), body: {'option_id': optionId});

  // --- recover ---

  @override
  Future<List<Appeal>> appeals() => _get('/appeals', (data) => _list(data, Appeal.fromJson));

  @override
  Future<Appeal> appeal(String id) => _get('/appeals/$id', (data) => Appeal.fromJson(_json(data)));

  @override
  Future<Appeal> openAppeal(String letterText, {String? actingForUserId}) => _post(
    '/appeals',
    (data) => Appeal.fromJson(_json(data)),
    body: {'letter_text': letterText, 'acting_for_user_id': ?actingForUserId},
  );

  @override
  Future<Appeal> approveSendAppeal(String id) =>
      _post('/appeals/$id/approve-send', (data) => Appeal.fromJson(_json(data)), body: <String, Object?>{});

  @override
  Future<List<MoneyOwed>> moneyOwed() => _get('/money-owed', (data) => _list(data, MoneyOwed.fromJson));

  @override
  Future<MoneyOwed> raiseDispute(String id) =>
      _post('/money-owed/$id/raise', (data) => MoneyOwed.fromJson(_json(data)), body: <String, Object?>{});

  // --- fraud shield and Scam SOS ---

  @override
  Future<FraudScanResult> suspiciousActivity() =>
      _get('/fraud/suspicious', (data) => FraudScanResult.fromJson(_json(data)));

  @override
  Future<ScamSosResult> raiseScamSos({List<String>? txnRefs}) =>
      _post('/fraud/sos', (data) => ScamSosResult.fromJson(_json(data)), body: {'txn_refs': ?txnRefs});

  @override
  Future<ScamSosResult> scamSos(String caseId) =>
      _get('/fraud/sos/$caseId', (data) => ScamSosResult.fromJson(_json(data)));

  // --- strict approvals ---

  @override
  Future<List<ApprovalDevice>> approvalDevices() =>
      _get('/approvals/devices', (data) => _list(data, ApprovalDevice.fromJson));

  @override
  Future<SigningChallenge> deviceRegistrationChallenge(String platform) => _post(
    '/approvals/devices/challenge',
    (data) => SigningChallenge.fromJson(_json(data)),
    body: {'platform': platform},
  );

  @override
  Future<ApprovalDevice> registerApprovalDevice({
    required String platform,
    required String challenge,
    required String label,
    required String publicKey,
    required String proof,
    List<String>? attestation,
  }) => _post(
    '/approvals/devices',
    (data) => ApprovalDevice.fromJson(_json(data)),
    body: {
      'platform': platform,
      'challenge': challenge,
      'label': label,
      'public_key': publicKey,
      'proof': proof,
      'attestation': ?attestation,
    },
  );

  @override
  Future<ApprovalDevice> revokeApprovalDevice(String id) =>
      _send('DELETE', '/approvals/devices/$id', (data) => ApprovalDevice.fromJson(_json(data)));

  @override
  Future<ApprovalView> approval(String id) => _get('/approvals/$id', (data) => ApprovalView.fromJson(_json(data)));

  @override
  Future<ApprovalView> acknowledgeKfs(String id) =>
      _post('/approvals/$id/kfs', (data) => ApprovalView.fromJson(_json(data)), body: <String, Object?>{});

  @override
  Future<SpokenCheck> confirmSpoken(String id, String transcript, {String? audioSha256}) => _post(
    '/approvals/$id/spoken',
    (data) => SpokenCheck.fromJson(_json(data)),
    body: {'transcript': transcript, 'audio_sha256': ?audioSha256},
  );

  @override
  Future<SigningChallenge> approvalChallenge(String id, String deviceId) => _post(
    '/approvals/$id/challenge',
    (data) => SigningChallenge.fromJson(_json(data)),
    body: {'device_id': deviceId},
  );

  @override
  Future<ApprovalOutcome> submitApprovalSignature(
    String id, {
    required String deviceId,
    required String challenge,
    required String signature,
  }) => _post(
    '/approvals/$id/signature',
    (data) => ApprovalOutcome.fromJson(_json(data)),
    body: {'device_id': deviceId, 'challenge': challenge, 'signature': signature},
  );

  // --- cashless navigator ---

  @override
  Future<List<PolicySummary>> policies() => _get('/policies', (data) => _list(data, PolicySummary.fromJson));

  @override
  Future<HospitalSearch> networkHospitals(String policyId, {double? lat, double? lng}) => _send(
    'GET',
    '/hospitals/network',
    (data) => HospitalSearch.fromJson(_json(data)),
    query: {'policy_id': policyId, 'lat': ?lat, 'lng': ?lng},
  );

  @override
  Future<PreauthStatus> preauthStatus(String caseId) =>
      _get('/cases/$caseId/preauth', (data) => PreauthStatus.fromJson(_json(data)));

  // --- emergency vault ---

  @override
  Future<List<VaultDoc>> vaultDocuments() => _get('/vault/documents', (data) => _list(data, VaultDoc.fromJson));

  @override
  Future<VaultDoc> uploadVaultDocument({
    required List<int> bytes,
    required String contentType,
    required String docType,
    String? title,
    String? ownerUserId,
  }) => _post(
    '/vault/documents',
    (data) => VaultDoc.fromJson(_json(data)),
    body: FormData.fromMap({
      'file': MultipartFile.fromBytes(
        bytes,
        filename: contentType == 'application/pdf' ? 'document.pdf' : 'photo.${contentType.split('/').last}',
        contentType: DioMediaType.parse(contentType),
      ),
      'doc_type': docType,
      'title': ?title,
      'owner_user_id': ?ownerUserId,
    }),
  );

  @override
  Future<List<int>> vaultContent(String documentId) async {
    try {
      final response = await _dio.get<List<int>>(
        '/vault/documents/$documentId/content',
        options: Options(responseType: ResponseType.bytes),
      );
      return response.data ?? const [];
    } on DioException catch (error) {
      throw translateError(error);
    }
  }

  @override
  Future<void> deleteVaultDocument(String documentId) => _send('DELETE', '/vault/documents/$documentId', (_) {});

  @override
  Future<VaultDoc> shareVaultDocument(String documentId, String memberUserId) => _post(
    '/vault/documents/$documentId/share',
    (data) => VaultDoc.fromJson(_json(data)),
    body: {'member_user_id': memberUserId},
  );

  @override
  Future<VaultDoc> unshareVaultDocument(String documentId, String memberUserId) =>
      _send('DELETE', '/vault/documents/$documentId/share/$memberUserId', (data) => VaultDoc.fromJson(_json(data)));

  // --- savings goals ---

  @override
  Future<List<Goal>> listGoals() => _get('/goals', (data) => _list(data, Goal.fromJson));

  @override
  Future<Goal> getGoal(String id) => _get('/goals/$id', (data) => Goal.fromJson(_json(data)));

  @override
  Future<Goal> createGoal(Json fields) => _post('/goals', (data) => Goal.fromJson(_json(data)), body: fields);

  @override
  Future<Goal> updateGoal(String id, Json changes) =>
      _send('PATCH', '/goals/$id', (data) => Goal.fromJson(_json(data)), body: changes);

  @override
  Future<void> deleteGoal(String id) => _send('DELETE', '/goals/$id', (_) {});

  // --- loans and affordability ---

  @override
  Future<LenderCatalogue> lenders() => _get('/lenders', (data) => LenderCatalogue.fromJson(_json(data)));

  @override
  Future<LoanComparison> compareLoans(String category, String amount, {int? tenureMonths}) => _send(
    'GET',
    '/loans/compare',
    (data) => LoanComparison.fromJson(_json(data)),
    query: {'category': category, 'amount': amount, 'tenure_months': ?tenureMonths},
  );

  @override
  Future<AffordResult> afford(AffordRequest request) =>
      _post('/afford', (data) => AffordResult.fromJson(_json(data)), body: request.toJson());

  // --- money picture ---

  @override
  Future<InsightsReport> insights({String? month}) =>
      _send('GET', '/insights', (data) => InsightsReport.fromJson(_json(data)), query: {'month': ?month});

  @override
  Future<NetWorth> netWorth() => _get('/net-worth', (data) => NetWorth.fromJson(_json(data)));

  @override
  Future<CreditHealth> credit() => _get('/credit', (data) => CreditHealth.fromJson(_json(data)));

  @override
  Future<CreditHealth> grantCreditConsent() =>
      _post('/credit/consent', (data) => CreditHealth.fromJson(_json(data)), body: {'agree': true});

  @override
  Future<void> revokeCreditConsent() => _send('DELETE', '/credit/consent', (_) {});

  @override
  Future<CreditSimulation> simulateCredit(String scenario) =>
      _post('/credit/simulate', (data) => CreditSimulation.fromJson(_json(data)), body: {'scenario': scenario});

  @override
  Future<WhatIfResult> whatIf({int salaryDelayDays = 0, List<String> skip = const []}) => _send(
    'GET',
    '/cashflow/what-if',
    (data) => WhatIfResult.fromJson(_json(data)),
    query: {'salary_delay_days': salaryDelayDays, if (skip.isNotEmpty) 'skip': skip},
  );

  // --- statement uploads ---

  @override
  Future<StatementImport> uploadImport(
    List<int> bytes,
    String name, {
    required bool agree,
    String? password,
    void Function(int sent, int total)? onProgress,
  }) async {
    final extension = name.contains('.') ? name.split('.').last.toLowerCase() : '';
    final contentType = switch (extension) {
      'csv' => 'text/csv',
      'pdf' => 'application/pdf',
      _ => 'application/octet-stream',
    };
    try {
      final response = await _dio.post<Object?>(
        '/imports',
        data: FormData.fromMap({
          'file': MultipartFile.fromBytes(bytes, filename: name, contentType: DioMediaType.parse(contentType)),
          'agree': '$agree',
          if (password != null && password.isNotEmpty) 'password': password,
        }),
        onSendProgress: onProgress,
      );
      return StatementImport.fromJson(_json(response.data));
    } on DioException catch (error) {
      throw translateError(error);
    }
  }

  @override
  Future<ImportList> imports() => _get('/imports', (data) => ImportList.fromJson(_json(data)));

  @override
  Future<StatementImport> getImport(String id) => _get('/imports/$id', (data) => StatementImport.fromJson(_json(data)));

  @override
  Future<StatementImport> importSms(List<SmsIn> messages, {required bool agree}) => _post(
    '/imports/sms',
    (data) => StatementImport.fromJson(_json(data)),
    body: {
      'messages': [for (final message in messages) message.toJson()],
      'agree': agree,
    },
  );

  @override
  Future<int> deleteImport(String id) =>
      _send('DELETE', '/imports/$id', (data) => (_json(data)['deleted'] as Map?)?['transactions'] as int? ?? 0);

  // --- subscriptions ---

  @override
  Future<SubscriptionRegister> subscriptions() =>
      _get('/subscriptions', (data) => SubscriptionRegister.fromJson(_json(data)));

  @override
  Future<Subscription> subscriptionFeedback(String id, String feedback) =>
      _send('PATCH', '/subscriptions/$id', (data) => Subscription.fromJson(_json(data)), body: {'feedback': feedback});

  // --- transactions and learned categories ---

  @override
  Future<TxnPage> transactions({TxnFilter filter = const TxnFilter(), int page = 1}) => _send(
    'GET',
    '/transactions',
    (data) => TxnPage.fromJson(_json(data)),
    query: {...filter.toQuery(), 'page': page},
  );

  @override
  Future<SimilarPreview> similarTransactions(String txnId, {String? category}) => _send(
    'GET',
    '/transactions/$txnId/similar',
    (data) => SimilarPreview.fromJson(_json(data)),
    query: {'category': ?category},
  );

  @override
  Future<RecategoriseResult> recategorise(String txnId, String category, {String applyTo = 'this'}) => _send(
    'PATCH',
    '/transactions/$txnId',
    (data) => RecategoriseResult.fromJson(_json(data)),
    body: {'category': category, 'apply_to': applyTo},
  );

  @override
  Future<List<TxnCategory>> categories() => _get('/categories', (data) => _list(data, TxnCategory.fromJson));

  @override
  Future<List<CategoryRule>> categoryRules() => _get('/category-rules', (data) => _list(data, CategoryRule.fromJson));

  @override
  Future<int> deleteCategoryRule(String id) =>
      _send('DELETE', '/category-rules/$id', (data) => _json(data)['reverted'] as int? ?? 0);

  // --- living profile and budget plan ---

  @override
  Future<MoneyProfile> moneyProfile() => _get('/profile', (data) => MoneyProfile.fromJson(_json(data)));

  @override
  Future<MoneyProfile> updateMoneyProfile(Map<String, String?> overrides) =>
      _send('PATCH', '/profile', (data) => MoneyProfile.fromJson(_json(data)), body: overrides);

  @override
  Future<ProfileHistory> profileHistory() => _get('/profile/history', (data) => ProfileHistory.fromJson(_json(data)));

  @override
  Future<BudgetPlan> budget() => _get('/budget', (data) => BudgetPlan.fromJson(_json(data)));

  @override
  Future<BudgetPlan> saveBudget(Map<String, String> amounts) => _send(
    'PUT',
    '/budget',
    (data) => BudgetPlan.fromJson(_json(data)),
    body: {
      'categories': [
        for (final MapEntry(:key, :value) in amounts.entries) {'category': key, 'amount': value},
      ],
    },
  );

  // --- what-if planner ---

  @override
  Future<PlanSimulation> simulatePlan(List<PlanScenario> scenarios, {String? allocateTo}) => _post(
    '/plan/simulate',
    (data) => PlanSimulation.fromJson(_json(data)),
    body: {
      'scenarios': [for (final scenario in scenarios) scenario.toJson()],
      'allocate_to': ?allocateTo,
    },
  );

  @override
  Future<List<SavedScenario>> savedScenarios() =>
      _get('/plan/scenarios', (data) => _list(_json(data)['scenarios'], SavedScenario.fromJson));

  @override
  Future<SavedScenario> saveScenario(String name, List<PlanScenario> scenarios, {String? allocateTo}) => _post(
    '/plan/scenarios',
    (data) => SavedScenario.fromJson(_json(data)),
    body: {
      'name': name,
      'scenarios': [for (final scenario in scenarios) scenario.toJson()],
      'allocate_to': ?allocateTo,
    },
  );

  @override
  Future<void> deleteScenario(String id) => _send('DELETE', '/plan/scenarios/$id', (_) {});

  @override
  Future<OnTrackPlan> goalOnTrack(String goalId) =>
      _post('/plan/goals/$goalId/on-track', (data) => OnTrackPlan.fromJson(_json(data)), body: <String, Object?>{});

  // --- monthly review ---

  @override
  Future<ReviewList> reviews() => _get('/reviews', (data) => ReviewList.fromJson(_json(data)));

  @override
  Future<MonthlyReview> review(String month, {String? language}) =>
      _send('GET', '/reviews/$month', (data) => MonthlyReview.fromJson(_json(data)), query: {'lang': ?language});

  // --- Saathi chat ---

  @override
  Future<SendResult> sendMessage(String text, {String? conversationId}) => _post(
    '/assistant/messages',
    (data) => SendResult.fromJson(_json(data)),
    body: {'text': text, 'conversation_id': ?conversationId},
  );

  @override
  Future<List<ConversationSummary>> conversations() =>
      _get('/assistant/conversations', (data) => _list(data, ConversationSummary.fromJson));

  @override
  Future<ConversationDetail> conversation(String id) =>
      _get('/assistant/conversations/$id', (data) => ConversationDetail.fromJson(_json(data)));

  @override
  Future<ConversationSummary> renameConversation(String id, String title) => _send(
    'PATCH',
    '/assistant/conversations/$id',
    (data) => ConversationSummary.fromJson(_json(data)),
    body: {'title': title},
  );

  @override
  Future<void> deleteConversation(String id) => _send('DELETE', '/assistant/conversations/$id', (_) {});

  // --- demo tools ---

  @override
  Future<void> seedRahul() => _send('POST', '/dev/seed/rahul', (_) {}, auth: false);

  @override
  Future<void> seedPriya({String stage = 'mid_month'}) =>
      _send('POST', '/dev/seed/priya', (_) {}, query: {'stage': stage}, auth: false);

  @override
  Future<DevClock> timeTravel(String target) => _send(
    'POST',
    '/dev/time-travel',
    (data) => DevClock.fromJson(_json(data)),
    query: {'date': target, 'freeze': 'false'},
    auth: false,
  );

  @override
  Future<void> runSignals() => _send('POST', '/dev/signals/run', (_) {}, auth: false);
}

ApiException translateError(DioException error) {
  final response = error.response;
  if (response == null) {
    return ApiException(error.message ?? 'No connection', offline: true);
  }
  var message = 'Something went wrong. Please try again.';
  String? code;
  var retryAfter = int.tryParse(response.headers.value('retry-after') ?? '');
  int? attemptsLeft;
  String? needsConsent;
  final data = response.data;
  if (data is Map) {
    needsConsent = data['needs_consent'] as String?;
    code = data['code'] is String ? data['code'] as String : null;
    final detail = data['detail'];
    if (detail is String) {
      message = detail;
    } else if (detail is Map) {
      message = '${detail['message'] ?? message}';
      code = detail['code'] as String? ?? code;
      retryAfter = (detail['retry_after'] as num?)?.ceil() ?? retryAfter;
      attemptsLeft = (detail['attempts_left'] as num?)?.toInt();
    } else if (detail is List && detail.isNotEmpty && detail.first is Map) {
      message = '${(detail.first as Map)['msg']}';
    }
  }
  return ApiException(
    message,
    status: response.statusCode,
    code: code,
    retryAfter: retryAfter,
    attemptsLeft: attemptsLeft,
    needsConsent: needsConsent,
  );
}

/// Error bodies of byte requests arrive as bytes: decode the JSON so [translateError] can read the server's message.
DioException _decodedError(DioException error) {
  final response = error.response;
  final data = response?.data;
  if (response == null || data is! List<int>) return error;
  try {
    response.data = jsonDecode(utf8.decode(data));
  } on FormatException {
    // Not JSON: the generic message stands.
  }
  return error;
}

/// Seconds until a JWT expires, read from its payload without verifying it (the server verifies).
int? secondsUntilExpiry(String token, DateTime now) {
  final parts = token.split('.');
  if (parts.length != 3) return null;
  try {
    final payload = jsonDecode(utf8.decode(base64Url.decode(base64Url.normalize(parts[1])))) as Map;
    final exp = payload['exp'];
    return exp is int ? exp - now.millisecondsSinceEpoch ~/ 1000 : null;
  } on FormatException {
    return null;
  }
}

/// A 401 for an approval's device signature is the server refusing the signature, not an expired session: sending
/// it again after a refresh would only replay a spent challenge.
bool _signatureRefused(Object? data) =>
    data is Map && data['detail'] is Map && (data['detail'] as Map)['code'] == 'signature';

class _AuthInterceptor extends Interceptor {
  _AuthInterceptor(this._api);

  final DioSaathiApi _api;

  @override
  Future<void> onRequest(RequestOptions options, RequestInterceptorHandler handler) async {
    if (options.extra[_noAuth] != true) {
      var token = await _api._tokens.accessToken();
      final left = token == null ? null : secondsUntilExpiry(token, DateTime.now());
      if (left != null && left < 30 && await _api.refreshSession()) {
        token = await _api._tokens.accessToken();
      }
      if (token != null) options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(DioException error, ErrorInterceptorHandler handler) async {
    final options = error.requestOptions;
    final retry =
        error.response?.statusCode == 401 &&
        !_signatureRefused(error.response?.data) &&
        options.extra[_noAuth] != true &&
        options.extra[_retried] != true;
    if (!retry || !await _api.refreshSession()) {
      handler.next(error);
      return;
    }
    options
      ..extra[_retried] = true
      ..headers['Authorization'] = 'Bearer ${await _api._tokens.accessToken()}';
    if (options.data is FormData) options.data = (options.data as FormData).clone();
    try {
      handler.resolve(await _api._dio.fetch<Object?>(options));
    } on DioException catch (retryError) {
      handler.next(retryError);
    }
  }
}
