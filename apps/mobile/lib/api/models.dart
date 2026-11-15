/// Typed views of the Saathi 2.0 API's JSON (services/saathi_api). Amounts stay decimal strings exactly as the
/// server sent them; the app formats them with `formatInr` and never does arithmetic on money.
library;

typedef Json = Map<String, dynamic>;

Json _map(Object? value) => value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{};

List<Json> _maps(Object? value) => value is List ? value.map(_map).toList() : const [];

List<String> _strings(Object? value) => value is List ? value.map((item) => '$item').toList() : const [];

String? _string(Object? value) => value?.toString();

DateTime? _time(Object? value) => value is String ? DateTime.parse(value) : null;

/// The API failed with a message that is safe to show the user.
class ApiException implements Exception {
  const ApiException(this.message, {this.status, this.code, this.offline = false, this.retryAfter, this.attemptsLeft});

  final String message;
  final int? status;

  /// Machine-readable reason, e.g. "family_scope", "consent_required", "otp_wrong" or "otp_locked".
  final String? code;
  final bool offline;

  /// Seconds to wait before trying again (Retry-After), e.g. after a sign-in lockout.
  final int? retryAfter;

  /// Sign-in tries left after a wrong code.
  final int? attemptsLeft;

  @override
  String toString() => 'ApiException($status, $code): $message';
}

/// Where a figure came from (AGENTS rule 2): shown under every number.
class Evidence {
  const Evidence({required this.source, required this.sourceRef, this.observedAt});

  factory Evidence.fromJson(Json json) => Evidence(
    source: _string(json['source']) ?? '',
    sourceRef: _string(json['source_ref']) ?? '',
    observedAt: _time(json['observed_at']),
  );

  final String source;
  final String sourceRef;
  final DateTime? observedAt;
}

class Me {
  const Me({
    required this.id,
    required this.name,
    required this.phone,
    required this.language,
    this.city,
    this.payNowCap,
  });

  factory Me.fromJson(Json json) => Me(
    id: json['id'] as String,
    name: json['name'] as String? ?? '',
    phone: json['phone'] as String? ?? '',
    language: json['language'] as String? ?? 'en',
    city: json['city'] as String?,
    payNowCap: _string(json['pay_now_cap']),
  );

  final String id;
  final String name;
  final String phone;
  final String language;
  final String? city;
  final String? payNowCap;

  String get firstName => name.trim().split(RegExp(r'\s+')).first;

  Json toJson() => {
    'id': id,
    'name': name,
    'phone': phone,
    'language': language,
    'city': city,
    'pay_now_cap': payNowCap,
  };
}

/// POST /auth/otp/request: where the code went and when to offer "Resend code".
class OtpSent {
  const OtpSent({required this.sentTo, this.resendAfterSeconds = 30});

  factory OtpSent.fromJson(Json json) =>
      OtpSent(sentTo: json['sent_to'] as String? ?? '', resendAfterSeconds: json['resend_after_seconds'] as int? ?? 30);

  final String sentTo;
  final int resendAfterSeconds;
}

class AuthResult {
  const AuthResult({
    required this.accessToken,
    required this.refreshToken,
    required this.expiresIn,
    required this.user,
    required this.needsProfile,
  });

  factory AuthResult.fromJson(Json json) => AuthResult(
    accessToken: json['access_token'] as String,
    refreshToken: json['refresh_token'] as String,
    expiresIn: json['expires_in'] as int,
    user: Me.fromJson(_map(json['user'])),
    needsProfile: json['needs_profile'] as bool? ?? false,
  );

  final String accessToken;
  final String refreshToken;
  final int expiresIn;
  final Me user;
  final bool needsProfile;
}

// --- readiness ------------------------------------------------------------------------------------------------

class ReadinessComponent {
  const ReadinessComponent({required this.key, required this.points, required this.max});

  final String key;
  final String points;
  final int max;
}

class ReadinessFix {
  const ReadinessFix({required this.key, required this.text, required this.estimatedGain, this.amountText});

  factory ReadinessFix.fromJson(Json json) => ReadinessFix(
    key: json['key'] as String,
    text: json['text'] as String,
    estimatedGain: _string(json['estimated_gain']) ?? '0',
    amountText: _string(json['suggested_top_up_text'] ?? json['amount_text']),
  );

  final String key;
  final String text;
  final String estimatedGain;
  final String? amountText;
}

class Readiness {
  const Readiness({required this.score, required this.components, required this.fixes, this.computedAt});

  factory Readiness.fromJson(Json json) {
    final components = <ReadinessComponent>[];
    _map(json['components']).forEach((key, value) {
      if (value is Map) {
        components.add(
          ReadinessComponent(key: key, points: _string(value['points']) ?? '0', max: (value['max'] as num).toInt()),
        );
      }
    });
    return Readiness(
      score: json['score'] as int,
      components: components,
      fixes: _maps(json['fixes']).map(ReadinessFix.fromJson).toList(),
      computedAt: _time(json['computed_at']),
    );
  }

  final int score;
  final List<ReadinessComponent> components;
  final List<ReadinessFix> fixes;
  final DateTime? computedAt;
}

// --- alerts ---------------------------------------------------------------------------------------------------

class AlertFact {
  const AlertFact({required this.key, required this.label, required this.value, required this.evidence, this.text});

  factory AlertFact.fromJson(Json json) => AlertFact(
    key: json['key'] as String,
    label: json['label'] as String? ?? json['key'] as String,
    value: json['value'],
    text: json['text'] as String?,
    evidence: Evidence.fromJson(json),
  );

  final String key;
  final String label;

  /// A decimal string for amounts, an ISO date, a number or text.
  final Object? value;
  final String? text;
  final Evidence evidence;
}

class AlertSuggestion {
  const AlertSuggestion({required this.kind, required this.text, this.amount});

  factory AlertSuggestion.fromJson(Json json) =>
      AlertSuggestion(kind: json['kind'] as String, text: json['text'] as String, amount: _string(json['amount']));

  final String kind;
  final String text;
  final String? amount;
}

class SaathiAlert {
  const SaathiAlert({
    required this.id,
    required this.type,
    required this.severity,
    required this.title,
    required this.body,
    required this.status,
    required this.facts,
    required this.suggestions,
    this.dueAt,
    this.createdAt,
    this.kind,
  });

  factory SaathiAlert.fromJson(Json json) {
    final data = _map(json['data']);
    return SaathiAlert(
      kind: data['kind'] as String?,
      id: json['id'] as String,
      type: json['type'] as String,
      severity: json['severity'] as String,
      title: json['title'] as String,
      body: json['body'] as String,
      status: json['status'] as String,
      dueAt: _time(json['due_at']),
      createdAt: _time(json['created_at']),
      facts: _maps(data['facts']).map(AlertFact.fromJson).toList(),
      suggestions: _maps(data['suggestions']).map(AlertSuggestion.fromJson).toList(),
    );
  }

  final String id;
  final String type;
  final String severity;
  final String title;
  final String body;
  final String status;
  final DateTime? dueAt;
  final DateTime? createdAt;
  final List<AlertFact> facts;
  final List<AlertSuggestion> suggestions;

  /// For fraud alerts: "payments" or "collect_request".
  final String? kind;

  bool get offersScamSos => suggestions.any((suggestion) => suggestion.kind == 'scam_sos');
}

// --- consents -------------------------------------------------------------------------------------------------

class ConsentTemplate {
  const ConsentTemplate({
    required this.name,
    required this.title,
    required this.purposeText,
    required this.fiTypes,
    required this.fetchType,
    required this.dataRangeMonths,
    required this.usedBy,
  });

  factory ConsentTemplate.fromJson(Json json) => ConsentTemplate(
    name: json['name'] as String,
    title: json['title'] as String,
    purposeText: json['purpose_text'] as String,
    fiTypes: _strings(json['fi_types']),
    fetchType: json['fetch_type'] as String,
    dataRangeMonths: json['data_range_months'] as int,
    usedBy: _strings(json['used_by']),
  );

  final String name;
  final String title;
  final String purposeText;
  final List<String> fiTypes;
  final String fetchType;
  final int dataRangeMonths;
  final List<String> usedBy;
}

class Consent {
  const Consent({
    required this.id,
    required this.status,
    required this.fiTypes,
    required this.usedBy,
    required this.dataHeld,
    this.template,
    this.title,
    this.purposeText,
    this.expiresAt,
  });

  factory Consent.fromJson(Json json) => Consent(
    id: json['id'] as String,
    template: json['template'] as String?,
    title: json['title'] as String?,
    purposeText: json['purpose_text'] as String?,
    status: json['status'] as String,
    fiTypes: _strings(json['fi_types']),
    expiresAt: _time(json['expires_at']),
    usedBy: _strings(json['used_by']),
    dataHeld: _map(json['data_held']).map((key, value) => MapEntry(key, (value as num).toInt())),
  );

  final String id;
  final String? template;
  final String? title;
  final String? purposeText;
  final String status;
  final List<String> fiTypes;
  final DateTime? expiresAt;
  final List<String> usedBy;
  final Map<String, int> dataHeld;

  bool get isOn => status == 'ACTIVE' || status == 'PENDING' || status == 'PAUSED';
  bool get isPending => status == 'PENDING';
  int get recordsHeld => dataHeld.values.fold(0, (sum, count) => sum + count);
}

class ConsentCreated {
  const ConsentCreated({required this.consent, required this.redirectUrl});

  factory ConsentCreated.fromJson(Json json) =>
      ConsentCreated(consent: Consent.fromJson(_map(json['consent'])), redirectUrl: json['redirect_url'] as String);

  final Consent consent;
  final String redirectUrl;
}

// --- Family Circle --------------------------------------------------------------------------------------------

/// Scopes an owner can grant (spec §6.3). `move_owner_money` is deliberately absent: it can never be granted.
const grantableScopes = ['view_policy', 'raise_claim', 'track_case', 'view_accounts'];

class ScopeGrant {
  const ScopeGrant({required this.scope, this.expiresAt});

  factory ScopeGrant.fromJson(Json json) =>
      ScopeGrant(scope: json['scope'] as String, expiresAt: _time(json['expires_at']));

  final String scope;
  final DateTime? expiresAt;
}

class FamilyMember {
  const FamilyMember({
    required this.id,
    required this.userId,
    required this.relation,
    required this.status,
    required this.scopes,
    this.name,
    this.ownerAlias,
    this.ownerUserId,
    this.ownerName,
  });

  factory FamilyMember.fromJson(Json json) {
    final owner = json['owner'] is Map ? _map(json['owner']) : null;
    return FamilyMember(
      id: json['id'] as String,
      userId: json['user_id'] as String,
      name: json['name'] as String?,
      relation: json['relation'] as String,
      ownerAlias: json['owner_alias'] as String?,
      status: json['status'] as String,
      scopes: _maps(json['scopes']).map(ScopeGrant.fromJson).toList(),
      ownerUserId: owner?['user_id'] as String?,
      ownerName: owner?['name'] as String?,
    );
  }

  final String id;
  final String userId;
  final String? name;
  final String relation;
  final String? ownerAlias;
  final String status;
  final List<ScopeGrant> scopes;

  /// Set when this row describes a circle the signed-in user belongs to.
  final String? ownerUserId;
  final String? ownerName;

  bool get isActive => status == 'active';
  bool get isInvited => status == 'invited';

  bool hasScope(String scope, DateTime now) =>
      isActive && scopes.any((grant) => grant.scope == scope && (grant.expiresAt?.isAfter(now) ?? true));

  /// How the member refers to the owner: "Baba", else the owner's first name.
  String get ownerLabel => ownerAlias ?? (ownerName ?? '').split(' ').first;
}

class FamilyOverview {
  const FamilyOverview({required this.members, required this.memberOf, this.circleId});

  factory FamilyOverview.fromJson(Json json) {
    final circle = json['my_circle'] is Map ? _map(json['my_circle']) : null;
    return FamilyOverview(
      circleId: circle?['id'] as String?,
      members: _maps(circle?['members']).map(FamilyMember.fromJson).toList(),
      memberOf: _maps(json['member_of']).map(FamilyMember.fromJson).toList(),
    );
  }

  final String? circleId;
  final List<FamilyMember> members;
  final List<FamilyMember> memberOf;

  /// Owners the user may raise an SOS for right now.
  List<FamilyMember> canActFor(DateTime now) => memberOf.where((row) => row.hasScope('raise_claim', now)).toList();
}

class InviteResult {
  const InviteResult({required this.inviteId, required this.status});

  factory InviteResult.fromJson(Json json) =>
      InviteResult(inviteId: json['invite_id'] as String, status: json['status'] as String);

  final String inviteId;
  final String status;
}

// --- cases ----------------------------------------------------------------------------------------------------

class CaseFact {
  const CaseFact({required this.id, required this.key, required this.value, required this.evidence});

  factory CaseFact.fromJson(Json json) => CaseFact(
    id: json['id'] as String,
    key: json['key'] as String,
    value: _map(json['value']),
    evidence: Evidence.fromJson(json),
  );

  final String id;
  final String key;
  final Json value;
  final Evidence evidence;

  String? get amount => _string(value['amount']);
  String? get text => _string(value['text']);
}

class Guardrail {
  const Guardrail({required this.rule, required this.passed, required this.detail, this.blocking = true});

  factory Guardrail.fromJson(Json json) => Guardrail(
    rule: json['rule'] as String,
    passed: json['passed'] as bool,
    detail: json['detail'] as String,
    blocking: json['blocking'] as bool? ?? true,
  );

  final String rule;
  final bool passed;
  final String detail;

  /// False for a check Saathi couldn't make (for example affordability with no bank account linked): it is shown
  /// as "not checked" and does not stop the option.
  final bool blocking;
}

class CaseOption {
  const CaseOption({
    required this.id,
    required this.label,
    required this.score,
    required this.feasible,
    required this.recommended,
    required this.scores,
    required this.guardrails,
    required this.evidenceRefs,
    this.key,
    this.summary,
    this.extraCost,
  });

  factory CaseOption.fromJson(Json json) => CaseOption(
    id: json['id'] as String,
    label: json['label'] as String,
    score: _string(json['score']) ?? '0',
    key: json['key'] as String?,
    summary: json['summary'] as String?,
    feasible: json['feasible'] as bool? ?? false,
    recommended: json['recommended'] as bool? ?? false,
    scores: _map(json['scores']).map((key, value) => MapEntry(key, '$value')),
    guardrails: _maps(json['guardrails']).map(Guardrail.fromJson).toList(),
    evidenceRefs: _strings(json['evidence_refs']),
    extraCost: _string(_map(json['metrics'])['extra_cost']),
  );

  final String id;
  final String label;
  final String score;
  final String? key;
  final String? summary;
  final bool feasible;
  final bool recommended;

  /// Scorer components: cost, risk, time, effort. Commission never appears here (AGENTS rule 3).
  final Map<String, String> scores;
  final List<Guardrail> guardrails;
  final List<String> evidenceRefs;
  final String? extraCost;
}

class CasePlan {
  const CasePlan({
    this.estimate,
    this.cashlessApproved,
    this.payNow,
    this.gap,
    this.recommended,
    this.recommendedOptionId,
    this.lessBorrowed,
  });

  factory CasePlan.fromJson(Json json) => CasePlan(
    estimate: _string(json['estimate']),
    cashlessApproved: _string(json['cashless_approved']),
    payNow: _string(json['pay_now']),
    gap: _string(json['gap']),
    recommended: json['recommended'] as String?,
    recommendedOptionId: json['recommended_option_id'] as String?,
    lessBorrowed: json['less_borrowed'] as String?,
  );

  final String? estimate;
  final String? cashlessApproved;
  final String? payNow;
  final String? gap;
  final String? recommended;
  final String? recommendedOptionId;
  final String? lessBorrowed;
}

class TimelineEntry {
  const TimelineEntry({required this.type, required this.title, this.detail, this.at});

  factory TimelineEntry.fromJson(Json json) => TimelineEntry(
    type: json['type'] as String,
    title: json['title'] as String,
    detail: json['detail'] as String?,
    at: _time(json['at']),
  );

  final String type;
  final String title;
  final String? detail;
  final DateTime? at;
}

class CaseView {
  const CaseView({
    required this.id,
    required this.playbook,
    required this.status,
    required this.raisedByName,
    required this.plan,
    required this.facts,
    required this.options,
    required this.timeline,
    required this.raw,
    this.summary,
    this.actingForLabel,
    this.actingForUserId,
  });

  factory CaseView.fromJson(Json json) {
    final actingFor = json['acting_for'] is Map ? _map(json['acting_for']) : null;
    return CaseView(
      id: json['id'] as String,
      playbook: json['playbook'] as String,
      status: json['status'] as String,
      summary: json['summary'] as String?,
      raisedByName: _map(json['raised_by'])['name'] as String?,
      actingForLabel: actingFor?['label'] as String?,
      actingForUserId: actingFor?['user_id'] as String?,
      plan: CasePlan.fromJson(_map(json['plan'])),
      facts: _maps(json['facts']).map(CaseFact.fromJson).toList(),
      options: _maps(json['options']).map(CaseOption.fromJson).toList(),
      timeline: _maps(json['timeline']).map(TimelineEntry.fromJson).toList(),
      raw: json,
    );
  }

  final String id;
  final String playbook;
  final String status;
  final String? summary;
  final String? raisedByName;
  final String? actingForLabel;
  final String? actingForUserId;
  final CasePlan plan;
  final List<CaseFact> facts;
  final List<CaseOption> options;
  final List<TimelineEntry> timeline;

  /// The JSON as received, kept for the encrypted offline copy.
  final Json raw;

  bool get awaitingApproval => status == 'awaiting_approval';

  CaseFact? fact(String key) {
    for (final fact in facts) {
      if (fact.key == key) return fact;
    }
    return null;
  }

  List<CaseFact> factsById(Iterable<String> ids) {
    final wanted = ids.toSet();
    return facts.where((fact) => wanted.contains(fact.id)).toList();
  }
}

class CaseDocument {
  const CaseDocument({required this.id, required this.title, required this.docType});

  factory CaseDocument.fromJson(Json json) =>
      CaseDocument(id: json['id'] as String, title: json['title'] as String, docType: json['doc_type'] as String);

  final String id;
  final String title;
  final String docType;
}

class Transcript {
  const Transcript({required this.text, required this.language});

  factory Transcript.fromJson(Json json) =>
      Transcript(text: json['text'] as String, language: json['language'] as String);

  final String text;
  final String language;
}

// --- recover --------------------------------------------------------------------------------------------------

class AppealGround {
  const AppealGround({required this.key, required this.title, required this.supportedBy});

  factory AppealGround.fromJson(Json json) => AppealGround(
    key: json['key'] as String,
    title: json['title'] as String,
    supportedBy: _strings(json['supported_by']),
  );

  final String key;
  final String title;
  final List<String> supportedBy;
}

class Citation {
  const Citation({required this.n, required this.factId, required this.key});

  factory Citation.fromJson(Json json) =>
      Citation(n: json['n'] as int, factId: json['fact_id'] as String, key: json['key'] as String);

  final int n;
  final String factId;
  final String key;
}

class Appeal {
  const Appeal({
    required this.id,
    required this.caseId,
    required this.status,
    required this.stage,
    required this.stageTitle,
    required this.deductedAmount,
    required this.clauseRefs,
    required this.grounds,
    required this.citations,
    required this.facts,
    this.reason,
    this.draftRendered,
    this.grievanceRef,
    this.nextActionAt,
  });

  factory Appeal.fromJson(Json json) => Appeal(
    id: json['id'] as String,
    caseId: json['case_id'] as String,
    status: json['status'] as String,
    stage: json['stage'] as String,
    stageTitle: json['stage_title'] as String,
    deductedAmount: _string(json['deducted_amount']) ?? '0',
    reason: json['reason'] as String?,
    clauseRefs: _strings(json['clause_refs']),
    grounds: _maps(json['grounds']).map(AppealGround.fromJson).toList(),
    draftRendered: json['draft_rendered'] as String?,
    citations: _maps(json['citations']).map(Citation.fromJson).toList(),
    grievanceRef: json['grievance_ref'] as String?,
    nextActionAt: _time(json['next_action_at']),
    facts: _maps(json['facts']).map(CaseFact.fromJson).toList(),
  );

  final String id;
  final String caseId;
  final String status;
  final String stage;
  final String stageTitle;
  final String deductedAmount;
  final String? reason;
  final List<String> clauseRefs;
  final List<AppealGround> grounds;
  final String? draftRendered;
  final List<Citation> citations;
  final String? grievanceRef;
  final DateTime? nextActionAt;
  final List<CaseFact> facts;

  bool get isDraft => status == 'draft' || status == 'escalation_due';

  /// The facts the draft cites, in citation order.
  List<CaseFact> get citedFacts {
    final byId = {for (final fact in facts) fact.id: fact};
    return [for (final citation in citations) ?byId[citation.factId]];
  }
}

class TatRule {
  const TatRule({required this.tatDays, required this.compensationPerDay, required this.source});

  factory TatRule.fromJson(Json json) => TatRule(
    tatDays: json['tat_days'] as int,
    compensationPerDay: _string(json['compensation_per_day']) ?? '0',
    source: json['source'] as String,
  );

  final int tatDays;
  final String compensationPerDay;
  final String source;
}

class MoneyOwed {
  const MoneyOwed({
    required this.id,
    required this.kind,
    required this.amount,
    required this.txnRef,
    required this.txnDate,
    required this.tatDeadline,
    required this.status,
    required this.compensationDue,
    required this.overdue,
    required this.evidence,
    this.payee,
    this.rule,
    this.resolvedOn,
  });

  factory MoneyOwed.fromJson(Json json) => MoneyOwed(
    id: json['id'] as String,
    kind: json['kind'] as String,
    amount: _string(json['amount']) ?? '0',
    payee: json['payee'] as String?,
    txnRef: json['txn_ref'] as String,
    txnDate: json['txn_date'] as String,
    tatDeadline: json['tat_deadline'] as String,
    status: json['status'] as String,
    compensationDue: _string(json['compensation_due']) ?? '0',
    resolvedOn: json['resolved_on'] as String?,
    overdue: json['overdue'] as bool? ?? false,
    rule: json['rule'] is Map ? TatRule.fromJson(_map(json['rule'])) : null,
    evidence: Evidence.fromJson(_map(json['evidence'])),
  );

  final String id;
  final String kind;
  final String amount;
  final String? payee;
  final String txnRef;

  /// Calendar dates, "2026-12-09".
  final String txnDate;
  final String tatDeadline;
  final String status;
  final String compensationDue;
  final String? resolvedOn;
  final bool overdue;
  final TatRule? rule;
  final Evidence evidence;

  bool get canRaise => overdue && status == 'open';
}

// --- fraud shield and Scam SOS ---------------------------------------------------------------------------------

class FraudFlag {
  const FraudFlag({required this.code, required this.text});

  factory FraudFlag.fromJson(Json json) => FraudFlag(code: json['code'] as String, text: json['text'] as String);

  final String code;
  final String text;
}

class SuspiciousPayment {
  const SuspiciousPayment({
    required this.txnRef,
    required this.amount,
    required this.payee,
    required this.flags,
    this.at,
    this.fromAccount,
  });

  factory SuspiciousPayment.fromJson(Json json) => SuspiciousPayment(
    txnRef: json['txn_ref'] as String,
    amount: _string(json['amount']) ?? '0',
    payee: json['payee'] as String? ?? '',
    at: _time(json['at']),
    fromAccount: json['from_account'] as String?,
    flags: _maps(json['flags']).map(FraudFlag.fromJson).toList(),
  );

  final String txnRef;
  final String amount;
  final String payee;
  final DateTime? at;
  final String? fromAccount;
  final List<FraudFlag> flags;
}

class SuspiciousRequest {
  const SuspiciousRequest({
    required this.requestRef,
    required this.amount,
    required this.fromHandle,
    required this.flags,
    this.note,
    this.at,
  });

  factory SuspiciousRequest.fromJson(Json json) => SuspiciousRequest(
    requestRef: json['request_ref'] as String,
    amount: _string(json['amount']) ?? '0',
    fromHandle: json['from_handle'] as String,
    note: json['note'] as String?,
    at: _time(json['at']),
    flags: _maps(json['flags']).map(FraudFlag.fromJson).toList(),
  );

  final String requestRef;
  final String amount;
  final String fromHandle;
  final String? note;
  final DateTime? at;
  final List<FraudFlag> flags;
}

class FraudScanResult {
  const FraudScanResult({required this.payments, required this.requests, required this.flaggedTotal});

  factory FraudScanResult.fromJson(Json json) => FraudScanResult(
    payments: _maps(json['payments']).map(SuspiciousPayment.fromJson).toList(),
    requests: _maps(json['collect_requests']).map(SuspiciousRequest.fromJson).toList(),
    flaggedTotal: _string(json['flagged_total']) ?? '0',
  );

  final List<SuspiciousPayment> payments;
  final List<SuspiciousRequest> requests;
  final String flaggedTotal;
}

/// What happened when Saathi asked a bank to block one channel. Only [blocked] (the bank's own confirmation with a
/// reference) may be shown as blocked.
class BlockOutcome {
  const BlockOutcome({required this.channel, required this.state, required this.steps, this.reference});

  factory BlockOutcome.fromJson(Json json) => BlockOutcome(
    channel: json['channel'] as String,
    state: json['state'] as String,
    reference: json['reference'] as String?,
    steps: _strings(json['steps']),
  );

  final String channel;

  /// blocked, requested or not_blocked.
  final String state;
  final String? reference;
  final List<String> steps;

  bool get blocked => state == 'blocked' && (reference ?? '').isNotEmpty;
}

class BankBlock {
  const BankBlock({required this.fipName, required this.maskedNumber, required this.outcomes});

  factory BankBlock.fromJson(Json json) => BankBlock(
    fipName: json['fip_name'] as String,
    maskedNumber: json['masked_number'] as String,
    outcomes: _maps(json['outcomes']).map(BlockOutcome.fromJson).toList(),
  );

  final String fipName;
  final String maskedNumber;
  final List<BlockOutcome> outcomes;
}

class Helpline {
  const Helpline({required this.number, required this.name, required this.portal, required this.fileWithinHours});

  factory Helpline.fromJson(Json json) => Helpline(
    number: json['number'] as String,
    name: json['name'] as String,
    portal: json['portal'] as String,
    fileWithinHours: (json['file_within_hours'] as num).toInt(),
  );

  final String number;
  final String name;
  final String portal;
  final int fileWithinHours;
}

class ScamSosResult {
  const ScamSosResult({
    required this.caseView,
    required this.blocks,
    required this.blockedAnything,
    required this.generalSteps,
    required this.helpline,
    required this.reportSummary,
    this.disputeText,
  });

  factory ScamSosResult.fromJson(Json json) => ScamSosResult(
    caseView: CaseView.fromJson(_map(json['case'])),
    blocks: _maps(json['blocks']).map(BankBlock.fromJson).toList(),
    blockedAnything: json['blocked_anything'] as bool? ?? false,
    generalSteps: _strings(json['general_steps']),
    helpline: Helpline.fromJson(_map(json['helpline'])),
    reportSummary: json['report_summary'] as String? ?? '',
    disputeText: json['dispute'] is Map ? _map(json['dispute'])['text'] as String? : null,
  );

  final CaseView caseView;
  final List<BankBlock> blocks;
  final bool blockedAnything;
  final List<String> generalSteps;
  final Helpline helpline;
  final String reportSummary;
  final String? disputeText;
}

// --- cashless navigator ---------------------------------------------------------------------------------------

class PolicySummary {
  const PolicySummary({
    required this.id,
    required this.ownerLabel,
    required this.mine,
    required this.insurer,
    required this.policyNumberMasked,
    required this.sumInsured,
  });

  factory PolicySummary.fromJson(Json json) => PolicySummary(
    id: json['id'] as String,
    ownerLabel: json['owner_label'] as String,
    mine: json['mine'] as bool? ?? false,
    insurer: json['insurer'] as String,
    policyNumberMasked: json['policy_number_masked'] as String,
    sumInsured: _string(json['sum_insured']) ?? '0',
  );

  final String id;
  final String ownerLabel;
  final bool mine;
  final String insurer;
  final String policyNumberMasked;
  final String sumInsured;
}

class NetworkHospital {
  const NetworkHospital({
    required this.id,
    required this.name,
    required this.area,
    required this.lat,
    required this.lng,
    required this.distanceKm,
    required this.inNetwork,
    required this.cashless,
    required this.emergency24x7,
  });

  factory NetworkHospital.fromJson(Json json) => NetworkHospital(
    id: json['id'] as String,
    name: json['name'] as String,
    area: json['area'] as String? ?? '',
    lat: (json['lat'] as num).toDouble(),
    lng: (json['lng'] as num).toDouble(),
    distanceKm: (json['distance_km'] as num).toDouble(),
    inNetwork: json['in_network'] as bool? ?? false,
    cashless: json['cashless'] as bool? ?? false,
    emergency24x7: json['emergency_24x7'] as bool? ?? false,
  );

  final String id;
  final String name;
  final String area;
  final double lat;
  final double lng;
  final double distanceKm;
  final bool inNetwork;
  final bool cashless;
  final bool emergency24x7;
}

class HospitalSearch {
  const HospitalSearch({required this.insurer, required this.originSource, required this.hospitals});

  factory HospitalSearch.fromJson(Json json) => HospitalSearch(
    insurer: _map(json['policy'])['insurer'] as String? ?? '',
    originSource: _map(json['origin'])['source'] as String? ?? 'device',
    hospitals: _maps(json['hospitals']).map(NetworkHospital.fromJson).toList(),
  );

  final String insurer;

  /// "device", or "city:Pune" when the search started from the city centre.
  final String originSource;
  final List<NetworkHospital> hospitals;

  String? get originCity => originSource.startsWith('city:') ? originSource.substring(5) : null;
}

class PreauthStatus {
  const PreauthStatus({required this.found, this.status, this.approvedAmount, this.finalBill, this.deductedAmount});

  factory PreauthStatus.fromJson(Json json) => PreauthStatus(
    found: json['found'] as bool? ?? false,
    status: json['status'] as String?,
    approvedAmount: _string(json['approved_amount']),
    finalBill: _string(json['final_bill']),
    deductedAmount: _string(json['deducted_amount']),
  );

  final bool found;

  /// approved, final_bill_submitted or settled.
  final String? status;
  final String? approvedAmount;
  final String? finalBill;
  final String? deductedAmount;
}

// --- emergency vault ------------------------------------------------------------------------------------------

class VaultShareInfo {
  const VaultShareInfo({required this.memberUserId, this.name});

  factory VaultShareInfo.fromJson(Json json) =>
      VaultShareInfo(memberUserId: json['member_user_id'] as String, name: json['name'] as String?);

  final String memberUserId;
  final String? name;
}

class VaultDoc {
  const VaultDoc({
    required this.id,
    required this.docType,
    required this.ownerUserId,
    required this.ownerLabel,
    required this.mine,
    required this.sharedWith,
    required this.raw,
    this.title,
    this.contentType,
    this.sizeBytes,
    this.sha256,
    this.createdAt,
  });

  factory VaultDoc.fromJson(Json json) {
    final owner = _map(json['owner']);
    return VaultDoc(
      id: json['id'] as String,
      docType: json['doc_type'] as String,
      title: json['title'] as String?,
      ownerUserId: owner['user_id'] as String,
      ownerLabel: owner['label'] as String? ?? '',
      contentType: json['content_type'] as String?,
      sizeBytes: (json['size_bytes'] as num?)?.toInt(),
      sha256: json['sha256'] as String?,
      createdAt: _time(json['created_at']),
      mine: json['mine'] as bool? ?? false,
      sharedWith: _maps(json['shared_with']).map(VaultShareInfo.fromJson).toList(),
      raw: json,
    );
  }

  final String id;
  final String docType;
  final String? title;
  final String ownerUserId;

  /// "You", or how the viewer refers to the owner ("Baba").
  final String ownerLabel;
  final String? contentType;
  final int? sizeBytes;
  final String? sha256;
  final DateTime? createdAt;
  final bool mine;
  final List<VaultShareInfo> sharedWith;
  final Json raw;

  bool get isImage => contentType == 'image/jpeg' || contentType == 'image/png';
}

class DevClock {
  const DevClock({required this.mode, required this.now});

  factory DevClock.fromJson(Json json) =>
      DevClock(mode: json['mode'] as String, now: DateTime.parse(json['now'] as String));

  final String mode;
  final DateTime now;
}
