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
  const ApiException(
    this.message, {
    this.status,
    this.code,
    this.offline = false,
    this.retryAfter,
    this.attemptsLeft,
    this.needsConsent,
  });

  final String message;
  final int? status;

  /// Machine-readable reason, e.g. "family_scope", "consent_required", "otp_wrong" or "otp_locked".
  final String? code;
  final bool offline;

  /// Seconds to wait before trying again (Retry-After), e.g. after a sign-in lockout.
  final int? retryAfter;

  /// Sign-in tries left after a wrong code.
  final int? attemptsLeft;

  /// The consent template the call needs first (a 403 with `needs_consent`), e.g. "insights" or "credit_report".
  final String? needsConsent;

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

// --- try the demo ---------------------------------------------------------------------------------------------

/// The Account Aggregator sandbox's test login for one demo person: what to pick and type on the AA's page.
class DemoSandboxAccount {
  const DemoSandboxAccount({
    required this.provider,
    required this.mobile,
    required this.fip,
    required this.fipId,
    required this.otp,
  });

  factory DemoSandboxAccount.fromJson(Json json) => DemoSandboxAccount(
    provider: _string(json['provider']) ?? '',
    mobile: _string(json['mobile']) ?? '',
    fip: _string(json['fip']) ?? '',
    fipId: _string(json['fip_id']) ?? '',
    otp: _string(json['otp']) ?? '',
  );

  final String provider;
  final String mobile;
  final String fip;
  final String fipId;
  final String otp;
}

/// One synthetic person of the demo family.
class DemoPerson {
  const DemoPerson({required this.key, required this.name, required this.role, this.isYou = false, this.aaSandbox});

  factory DemoPerson.fromJson(Json json) => DemoPerson(
    key: json['key'] as String,
    name: _string(json['name']) ?? '',
    role: _string(json['role']) ?? '',
    isYou: json['is_you'] as bool? ?? false,
    aaSandbox: json['aa_sandbox'] is Map ? DemoSandboxAccount.fromJson(_map(json['aa_sandbox'])) : null,
  );

  /// "rahul", "baba": what POST /demo/switch takes.
  final String key;
  final String name;
  final String role;
  final bool isYou;
  final DemoSandboxAccount? aaSandbox;

  String get firstName => name.trim().split(RegExp(r'\s+')).first;
}

/// GET /demo: the demo family the signed-in person belongs to, and how bank linking works in it.
class DemoView {
  const DemoView({
    required this.workspace,
    required this.aaMode,
    required this.aaLabel,
    required this.you,
    required this.people,
    this.expiresAt,
  });

  factory DemoView.fromJson(Json json) => DemoView(
    workspace: _string(json['workspace']) ?? '',
    expiresAt: _time(json['expires_at']),
    aaMode: _string(json['aa_mode']) ?? 'synthetic',
    aaLabel: _string(json['aa_label']) ?? '',
    you: _string(json['you']) ?? '',
    people: _maps(json['people']).map(DemoPerson.fromJson).toList(),
  );

  final String workspace;
  final DateTime? expiresAt;

  /// "sandbox" (linking opens the AA's sandbox) or "synthetic" (bank data is made up).
  final String aaMode;
  final String aaLabel;

  /// The key of the person signed in.
  final String you;
  final List<DemoPerson> people;

  bool get sandbox => aaMode == 'sandbox';

  DemoPerson? get me {
    for (final person in people) {
      if (person.isYou) return person;
    }
    for (final person in people) {
      if (person.key == you) return person;
    }
    return null;
  }

  /// Everyone the user can act as instead.
  List<DemoPerson> get others => [
    for (final person in people)
      if (person.key != me?.key) person,
  ];
}

/// POST /demo/start and /demo/switch: a sign-in like POST /auth/otp/verify, plus the demo family.
class DemoSession {
  const DemoSession({required this.auth, this.demo});

  factory DemoSession.fromJson(Json json) => DemoSession(
    auth: AuthResult.fromJson(json),
    demo: json['demo'] is Map ? DemoView.fromJson(_map(json['demo'])) : null,
  );

  final AuthResult auth;
  final DemoView? demo;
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

Map<String, String> _texts(Object? value) => {
  for (final MapEntry(:key, :value) in _map(value).entries)
    if (value is String) key: value,
};

class AlertSuggestion {
  const AlertSuggestion({
    required this.kind,
    required this.text,
    this.amount,
    this.answer,
    this.texts = const {},
    this.route,
    this.params = const {},
  });

  factory AlertSuggestion.fromJson(Json json) => AlertSuggestion(
    kind: json['kind'] as String,
    text: json['text'] as String,
    amount: _string(json['amount']),
    answer: _string(json['answer']),
    texts: _texts(json['texts']),
    route: _string(json['route']),
    params: _map(json['params']),
  );

  final String kind;
  final String text;
  final String? amount;

  /// For subscription "feedback" suggestions: the answer to send ("using", "not_using" or "ignore").
  final String? answer;

  /// The text in each language the server wrote it in.
  final Map<String, String> texts;

  /// For "open" suggestions (coach nudges and reviews): the screen, as in chat actions ("plan", "reviews"), and its
  /// parameters exactly as sent.
  final String? route;
  final Json params;

  String textIn(String locale) => texts[locale] ?? text;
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
    this.subscriptionId,
    this.texts = const {},
    this.month,
  });

  factory SaathiAlert.fromJson(Json json) {
    final data = _map(json['data']);
    return SaathiAlert(
      kind: data['kind'] as String?,
      subscriptionId: _string(data['subscription_id']),
      month: _string(data['month']),
      texts: {for (final MapEntry(:key, :value) in _map(data['text']).entries) key: _texts(value)},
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

  /// For subscription alerts about one subscription (not duplicates, which name several).
  final String? subscriptionId;

  /// Title and body by language, when the server wrote them in several ("en", "hi", "mr").
  final Map<String, Map<String, String>> texts;

  /// For "monthly_review_ready": the month reviewed (YYYY-MM).
  final String? month;

  bool get offersScamSos => suggestions.any((suggestion) => suggestion.kind == 'scam_sos');

  /// One of the subscription kinds (Coach C5): price change, missed, stopped, duplicate, check-in, new, cancel.
  bool get isSubscription => type.startsWith('subscription_');

  /// Not yet acted on or dismissed (GET /alerts returns "new" and "seen" by default).
  bool get isActive => status == 'new' || status == 'seen';

  /// "Your November 2026 review is ready" (Coach C9), still open.
  String? get readyReviewMonth => type == 'monthly_review_ready' && isActive ? month : null;

  String titleIn(String locale) => texts[locale]?['title'] ?? title;
  String bodyIn(String locale) => texts[locale]?['body'] ?? body;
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
    this.reference,
    this.actingForLabel,
    this.actingForUserId,
    this.approval,
  });

  factory CaseView.fromJson(Json json) {
    final actingFor = json['acting_for'] is Map ? _map(json['acting_for']) : null;
    return CaseView(
      id: json['id'] as String,
      playbook: json['playbook'] as String,
      status: json['status'] as String,
      summary: json['summary'] as String?,
      reference: json['reference'] as String?,
      raisedByName: _map(json['raised_by'])['name'] as String?,
      actingForLabel: actingFor?['label'] as String?,
      actingForUserId: actingFor?['user_id'] as String?,
      plan: CasePlan.fromJson(_map(json['plan'])),
      facts: _maps(json['facts']).map(CaseFact.fromJson).toList(),
      // A re-plan keeps the options it replaced, flagged superseded, as the record; they are not choices.
      options: _maps(json['options'])
          .where((option) => !((option['flags'] as List?) ?? const []).contains('superseded'))
          .map(CaseOption.fromJson)
          .toList(),
      timeline: _maps(json['timeline']).map(TimelineEntry.fromJson).toList(),
      approval: ApprovalView.maybe(json['approval']),
      raw: json,
    );
  }

  final String id;
  final String playbook;
  final String status;
  final String? summary;

  /// What the family reads out to the hospital desk or insurer helpline (hospital-bill cases only).
  final String? reference;
  final String? raisedByName;
  final String? actingForLabel;
  final String? actingForUserId;
  final CasePlan plan;
  final List<CaseFact> facts;
  final List<CaseOption> options;
  final List<TimelineEntry> timeline;

  /// Set when approving an option: nothing has been carried out until this approval is completed.
  final ApprovalView? approval;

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
  const Transcript({required this.text, required this.language, this.languageCode});

  factory Transcript.fromJson(Json json) => Transcript(
    text: json['text'] as String,
    language: json['language'] as String,
    languageCode: json['language_code'] as String?,
  );

  final String text;
  final String language;

  /// What the speech service detected (BCP-47, e.g. hi-IN), when it says.
  final String? languageCode;
}

/// Read-aloud audio from POST /speech/speak.
class SpeechClip {
  const SpeechClip({required this.bytes, required this.mimeType});

  final List<int> bytes;
  final String mimeType;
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
    this.approval,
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
    approval: ApprovalView.maybe(json['approval']),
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

  /// Set when sending to the insurer: nothing is filed until this approval is completed.
  final ApprovalView? approval;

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
    this.approval,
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
    approval: ApprovalView.maybe(json['approval']),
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

  /// Set when raising the dispute: it is raised only once this approval is completed.
  final ApprovalView? approval;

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
    this.approval,
  });

  factory ScamSosResult.fromJson(Json json) => ScamSosResult(
    caseView: CaseView.fromJson(_map(json['case'])),
    blocks: _maps(json['blocks']).map(BankBlock.fromJson).toList(),
    blockedAnything: json['blocked_anything'] as bool? ?? false,
    generalSteps: _strings(json['general_steps']),
    helpline: Helpline.fromJson(_map(json['helpline'])),
    reportSummary: json['report_summary'] as String? ?? '',
    disputeText: json['dispute'] is Map ? _map(json['dispute'])['text'] as String? : null,
    approval: ApprovalView.maybe(json['approval']),
  );

  final CaseView caseView;
  final List<BankBlock> blocks;
  final bool blockedAnything;
  final List<String> generalSteps;
  final Helpline helpline;
  final String reportSummary;
  final String? disputeText;

  /// Set when there is something to block: the banks are asked only once this approval is completed.
  final ApprovalView? approval;
}

// --- strict approvals (G4) -------------------------------------------------------------------------------------

/// The loan's Key Fact Statement, every figure as the server worked it out.
class KeyFactStatement {
  const KeyFactStatement({
    required this.product,
    required this.principal,
    required this.annualRatePct,
    required this.months,
    required this.emi,
    required this.totalInterest,
    required this.processingFee,
    required this.extraCost,
    required this.disburseTo,
    required this.offerId,
    this.offerEvidence,
  });

  factory KeyFactStatement.fromJson(Json json) => KeyFactStatement(
    product: _string(json['product']) ?? '',
    principal: _string(json['principal']) ?? '0',
    annualRatePct: _string(json['annual_rate_pct']) ?? '',
    months: _int(json['months']) ?? 0,
    emi: _string(json['emi']) ?? '0',
    totalInterest: _string(json['total_interest']) ?? '0',
    processingFee: _string(json['processing_fee']) ?? '0',
    extraCost: _string(json['extra_cost']) ?? '0',
    disburseTo: _string(json['disburse_to']) ?? '',
    offerId: _string(json['offer_id']) ?? '',
    offerEvidence: json['offer_evidence'] is Map ? Evidence.fromJson(_map(json['offer_evidence'])) : null,
  );

  final String product;
  final String principal;
  final String annualRatePct;
  final int months;
  final String emi;
  final String totalInterest;
  final String processingFee;
  final String extraCost;
  final String disburseTo;
  final String offerId;
  final Evidence? offerEvidence;
}

/// One action the approval covers, as hashed by the server.
class ApprovalIntent {
  const ApprovalIntent({
    required this.id,
    required this.tool,
    required this.action,
    required this.intentHash,
    this.amount,
    this.counterparty,
    this.accountOrPolicyRef,
  });

  factory ApprovalIntent.fromJson(Json json) => ApprovalIntent(
    id: json['id'] as String,
    tool: json['tool'] as String? ?? '',
    action: json['action'] as String? ?? '',
    amount: _string(json['amount']),
    counterparty: json['counterparty'] as String?,
    accountOrPolicyRef: json['account_or_policy_ref'] as String?,
    intentHash: json['intent_hash'] as String? ?? '',
  );

  final String id;
  final String tool;
  final String action;
  final String? amount;
  final String? counterparty;
  final String? accountOrPolicyRef;
  final String intentHash;
}

/// A write a journey prepared and that waits for the user (plan §5): the Key Fact Statement for loans, the spoken
/// "haan, approve" with the amounts (checked by the server), then a signature by this phone's hardware key.
class ApprovalView {
  const ApprovalView({
    required this.id,
    required this.kind,
    required this.status,
    required this.readBack,
    required this.amounts,
    required this.needsKfs,
    required this.kfsAcknowledged,
    required this.requiredApproverUserId,
    required this.actorUserId,
    required this.spokenAttempts,
    required this.maxSpokenAttempts,
    required this.bundleHash,
    required this.intents,
    this.caseId,
    this.kfs,
    this.expiresAt,
  });

  factory ApprovalView.fromJson(Json json) => ApprovalView(
    id: json['id'] as String,
    caseId: json['case_id'] as String?,
    kind: json['kind'] as String? ?? '',
    status: json['status'] as String,
    readBack: json['read_back'] as String? ?? '',
    amounts: _strings(json['amounts']),
    needsKfs: json['needs_kfs'] as bool? ?? false,
    kfs: json['kfs'] is Map ? KeyFactStatement.fromJson(_map(json['kfs'])) : null,
    kfsAcknowledged: json['kfs_acknowledged'] as bool? ?? false,
    requiredApproverUserId: json['required_approver_user_id'] as String? ?? '',
    actorUserId: json['actor_user_id'] as String? ?? '',
    spokenAttempts: _int(json['spoken_attempts']) ?? 0,
    maxSpokenAttempts: _int(json['max_spoken_attempts']) ?? 0,
    bundleHash: json['bundle_hash'] as String? ?? '',
    expiresAt: _time(json['expires_at']),
    intents: _maps(json['intents']).map(ApprovalIntent.fromJson).toList(),
  );

  static ApprovalView? maybe(Object? value) => value is Map ? ApprovalView.fromJson(_map(value)) : null;

  final String id;
  final String? caseId;
  final String kind;

  /// awaiting_kfs, awaiting_spoken, awaiting_signature, approved, executed, cancelled or expired.
  final String status;
  final String readBack;

  /// The amounts to say, as decimal strings.
  final List<String> amounts;
  final bool needsKfs;
  final KeyFactStatement? kfs;
  final bool kfsAcknowledged;
  final String requiredApproverUserId;
  final String actorUserId;
  final int spokenAttempts;
  final int maxSpokenAttempts;
  final String bundleHash;
  final DateTime? expiresAt;
  final List<ApprovalIntent> intents;

  int get attemptsLeft => (maxSpokenAttempts - spokenAttempts).clamp(0, maxSpokenAttempts);

  bool get finished => const {'executed', 'cancelled', 'expired'}.contains(status);

  ApprovalView withStatus(String next) => ApprovalView(
    id: id,
    caseId: caseId,
    kind: kind,
    status: next,
    readBack: readBack,
    amounts: amounts,
    needsKfs: needsKfs,
    kfs: kfs,
    kfsAcknowledged: kfsAcknowledged,
    requiredApproverUserId: requiredApproverUserId,
    actorUserId: actorUserId,
    spokenAttempts: spokenAttempts,
    maxSpokenAttempts: maxSpokenAttempts,
    bundleHash: bundleHash,
    expiresAt: expiresAt,
    intents: intents,
  );
}

/// The server's check of a spoken confirmation. A mismatch is not an error: show what was heard and ask again.
class SpokenCheck {
  const SpokenCheck({
    required this.matched,
    required this.heard,
    required this.missing,
    required this.extra,
    this.reason,
    this.approval,
  });

  factory SpokenCheck.fromJson(Json json) => SpokenCheck(
    matched: json['matched'] as bool? ?? false,
    reason: json['reason'] as String?,
    heard: _strings(json['heard']),
    missing: _strings(json['missing']),
    extra: _strings(json['extra']),
    approval: ApprovalView.maybe(json['approval']),
  );

  final bool matched;

  /// Why it did not match, e.g. "amount_missing" or "no_approval_phrase".
  final String? reason;
  final List<String> heard;
  final List<String> missing;
  final List<String> extra;

  /// The approval after the check (POST /spoken only; the voice gateway's message carries just the status).
  final ApprovalView? approval;
}

/// What this phone's key must sign for one approval: [payload] is standard base64 of the exact bytes.
class SigningChallenge {
  const SigningChallenge({required this.challenge, required this.payload, this.bundleHash, this.expiresAt});

  factory SigningChallenge.fromJson(Json json) => SigningChallenge(
    challenge: json['challenge'] as String,
    payload: json['payload'] as String,
    bundleHash: json['bundle_hash'] as String?,
    expiresAt: _time(json['expires_at']),
  );

  /// base64url, sent back with the signature (and, at registration, the Android attestation challenge).
  final String challenge;
  final String payload;
  final String? bundleHash;
  final DateTime? expiresAt;
}

/// A phone (or passkey) registered to sign this user's approvals.
class ApprovalDevice {
  const ApprovalDevice({
    required this.id,
    required this.platform,
    required this.label,
    required this.status,
    this.createdAt,
    this.lastUsedAt,
    this.attestation = const {},
  });

  factory ApprovalDevice.fromJson(Json json) => ApprovalDevice(
    id: json['id'] as String,
    platform: json['platform'] as String,
    label: json['label'] as String? ?? '',
    status: json['status'] as String,
    createdAt: _time(json['created_at']),
    lastUsedAt: _time(json['last_used_at']),
    attestation: _map(json['attestation']),
  );

  final String id;

  /// android, ios or web.
  final String platform;
  final String label;

  /// active or revoked.
  final String status;
  final DateTime? createdAt;
  final DateTime? lastUsedAt;
  final Json attestation;

  bool get active => status == 'active';
}

/// The answer to a verified signature: the actions ran once, and [result] is the body the journey endpoint used to
/// return when it carried them out directly.
class ApprovalOutcome {
  const ApprovalOutcome({required this.status, required this.approval, required this.result});

  factory ApprovalOutcome.fromJson(Json json) => ApprovalOutcome(
    status: json['status'] as String,
    approval: ApprovalView.fromJson(_map(json['approval'])),
    result: json['result'] is Map ? _map(json['result']) : null,
  );

  final String status;
  final ApprovalView approval;
  final Json? result;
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

// --- savings goals (M10, docs/V1_TO_V2_PARITY.md §5) ------------------------------------------------------------

const goalTypes = [
  'emergency_fund',
  'home',
  'vehicle',
  'education',
  'wedding',
  'travel',
  'retirement',
  'debt_repayment',
  'custom',
];

const goalPriorities = ['high', 'medium', 'low'];

/// A savings goal. [remaining], [progressPct], [monthsLeft], [requiredMonthly], [expectedCompletion] and [onTrack]
/// are computed by the server (core/decision/goals.py) and shown exactly as sent; each has a fact in [facts].
class Goal {
  const Goal({
    required this.id,
    required this.name,
    required this.type,
    required this.targetAmount,
    required this.currentSavings,
    required this.priority,
    required this.status,
    required this.remaining,
    required this.progressPct,
    required this.facts,
    this.targetDate,
    this.monthlyContribution,
    this.createdAt,
    this.updatedAt,
    this.monthsLeft,
    this.requiredMonthly,
    this.expectedCompletion,
    this.onTrack,
  });

  factory Goal.fromJson(Json json) => Goal(
    id: json['id'] as String,
    name: json['name'] as String? ?? '',
    type: json['type'] as String? ?? 'custom',
    targetAmount: _string(json['target_amount']) ?? '0',
    targetDate: json['target_date'] as String?,
    currentSavings: _string(json['current_savings']) ?? '0',
    monthlyContribution: _string(json['monthly_contribution']),
    priority: json['priority'] as String? ?? 'medium',
    status: json['status'] as String? ?? 'active',
    createdAt: _time(json['created_at']),
    updatedAt: _time(json['updated_at']),
    remaining: _string(json['remaining']) ?? '0',
    progressPct: (json['progress_pct'] as num?)?.toInt() ?? 0,
    monthsLeft: (json['months_left'] as num?)?.toInt(),
    requiredMonthly: _string(json['required_monthly']),
    expectedCompletion: json['expected_completion'] as String?,
    onTrack: json['on_track'] as bool?,
    facts: _maps(json['facts']).map(ChatFact.fromJson).toList(),
  );

  final String id;
  final String name;

  /// One of [goalTypes].
  final String type;
  final String targetAmount;

  /// Calendar date, "2027-12-31"; the last day of the month the user picked.
  final String? targetDate;
  final String currentSavings;
  final String? monthlyContribution;

  /// One of [goalPriorities].
  final String priority;

  /// active, paused or completed.
  final String status;
  final DateTime? createdAt;
  final DateTime? updatedAt;
  final String remaining;
  final int progressPct;
  final int? monthsLeft;

  /// Null without a target date.
  final String? requiredMonthly;

  /// Calendar date; null unless active with a monthly contribution.
  final String? expectedCompletion;

  /// Null without a target date or a monthly contribution.
  final bool? onTrack;
  final List<ChatFact> facts;

  bool get isActive => status == 'active';
  bool get isPaused => status == 'paused';
  bool get isCompleted => status == 'completed';
}

/// A goal Saathi drafted from a chat message (the `goal_draft` card and the `goals` action's params), used to fill
/// in the add-goal form. Every value is as the server sent it.
class GoalDraft {
  const GoalDraft({
    this.name,
    this.type,
    this.targetAmount,
    this.targetDate,
    this.currentSavings,
    this.requiredMonthly,
  });

  factory GoalDraft.fromJson(Map<String, Object?> json) => GoalDraft(
    name: _string(json['name']),
    type: _string(json['type']),
    targetAmount: _string(json['target_amount']),
    targetDate: _string(json['target_date']),
    currentSavings: _string(json['current_savings']),
    requiredMonthly: _string(json['required_monthly']),
  );

  final String? name;
  final String? type;
  final String? targetAmount;
  final String? targetDate;
  final String? currentSavings;
  final String? requiredMonthly;

  /// The fields the form takes, as query parameters for /goals.
  Map<String, String> toQuery() => {
    'name': ?name,
    'type': ?type,
    'target_amount': ?targetAmount,
    'target_date': ?targetDate,
  };
}

// --- Loans and "Can I afford it?" (M11, docs/V1_TO_V2_PARITY.md §7) ------------------------------------------

const loanCategories = ['personal', 'car', 'two_wheeler', 'home'];

/// One product in the lender catalogue (GET /lenders): the published rate range, the page it was read on and when.
class LenderProduct {
  const LenderProduct({
    required this.category,
    required this.name,
    required this.rateMinPct,
    required this.url,
    required this.lastVerified,
    this.rateMaxPct,
    this.tenureMonthsMin,
    this.tenureMonthsMax,
    this.amountMin,
    this.amountMax,
  });

  factory LenderProduct.fromJson(Json json) => LenderProduct(
    category: json['category'] as String? ?? 'personal',
    name: json['name'] as String? ?? '',
    rateMinPct: _string(json['rate_min_pct']) ?? '',
    rateMaxPct: _string(json['rate_max_pct']),
    tenureMonthsMin: (json['tenure_months_min'] as num?)?.toInt(),
    tenureMonthsMax: (json['tenure_months_max'] as num?)?.toInt(),
    amountMin: _string(json['amount_min']),
    amountMax: _string(json['amount_max']),
    url: json['url'] as String? ?? '',
    lastVerified: json['last_verified'] as String? ?? '',
  );

  final String category;
  final String name;
  final String rateMinPct;
  final String? rateMaxPct;
  final int? tenureMonthsMin;
  final int? tenureMonthsMax;
  final String? amountMin;
  final String? amountMax;
  final String url;
  final String lastVerified;
}

class Lender {
  const Lender({required this.id, required this.name, required this.kind, required this.products, this.website});

  factory Lender.fromJson(Json json) => Lender(
    id: json['id'] as String,
    name: json['name'] as String? ?? '',
    kind: json['kind'] as String? ?? '',
    website: json['website'] as String?,
    products: _maps(json['products']).map(LenderProduct.fromJson).toList(),
  );

  final String id;
  final String name;

  /// bank or nbfc.
  final String kind;
  final String? website;
  final List<LenderProduct> products;
}

/// GET /lenders (config/rules/lenders.yaml): the catalogue, the disclaimer, the ranking rule and tenure defaults.
class LenderCatalogue {
  const LenderCatalogue({
    required this.disclaimer,
    required this.ranking,
    required this.rankingRationale,
    required this.lastVerified,
    required this.defaultTenureMonths,
    required this.lenders,
    this.source,
    this.tenureMonthsMin,
    this.tenureMonthsMax,
  });

  factory LenderCatalogue.fromJson(Json json) {
    final limits = _map(json['tenure_months_limits']);
    return LenderCatalogue(
      source: json['source'] as String?,
      lastVerified: json['last_verified'] as String? ?? '',
      disclaimer: json['disclaimer'] as String? ?? '',
      ranking: json['ranking'] as String? ?? '',
      rankingRationale: json['ranking_rationale'] as String? ?? '',
      defaultTenureMonths: _map(json['default_tenure_months'])
          .map((key, value) => MapEntry(key, (value as num).toInt())),
      tenureMonthsMin: (limits['min'] as num?)?.toInt(),
      tenureMonthsMax: (limits['max'] as num?)?.toInt(),
      lenders: _maps(json['lenders']).map(Lender.fromJson).toList(),
    );
  }

  final String? source;
  final String lastVerified;
  final String disclaimer;
  final String ranking;
  final String rankingRationale;

  /// The loan length Saathi assumes for each category when the user doesn't choose one.
  final Map<String, int> defaultTenureMonths;
  final int? tenureMonthsMin;
  final int? tenureMonthsMax;
  final List<Lender> lenders;
}

/// One lender's product quoted for a loan, at its lowest and highest published rate and fee
/// (core/decision/loans.py). The `*Max` figures are null when the lender publishes no highest rate. The chat cards
/// carry a compact form with fewer fields, so most fields are optional.
class LenderQuote {
  const LenderQuote({
    required this.rank,
    required this.lenderId,
    required this.lenderName,
    required this.product,
    required this.rateMin,
    required this.url,
    required this.lastVerified,
    this.lenderKind,
    this.category,
    this.principal,
    this.tenureMonths,
    this.rateMax,
    this.rateBasis,
    this.rateNote,
    this.emiMin,
    this.emiMax,
    this.interestMin,
    this.interestMax,
    this.feeMin,
    this.feeMax,
    this.feePlusGst = false,
    this.totalCostMin,
    this.totalCostMax,
    this.aprMin,
    this.aprMax,
    this.eligible = true,
    this.ineligibleReason,
    this.alsoFrom = const [],
    this.sourceRef,
  });

  factory LenderQuote.fromJson(Json json) => LenderQuote(
    rank: (json['rank'] as num?)?.toInt() ?? 0,
    lenderId: json['lender_id'] as String? ?? '',
    lenderName: json['lender_name'] as String? ?? '',
    lenderKind: json['lender_kind'] as String?,
    product: json['product'] as String? ?? '',
    category: json['category'] as String?,
    principal: _string(json['principal']),
    tenureMonths: (json['tenure_months'] as num?)?.toInt(),
    rateMin: _string(json['rate_min']) ?? '',
    rateMax: _string(json['rate_max']),
    rateBasis: json['rate_basis'] as String?,
    rateNote: json['rate_note'] as String?,
    emiMin: _string(json['emi_min']),
    emiMax: _string(json['emi_max']),
    interestMin: _string(json['interest_min']),
    interestMax: _string(json['interest_max']),
    feeMin: _string(json['fee_min']),
    feeMax: _string(json['fee_max']),
    feePlusGst: json['fee_plus_gst'] as bool? ?? false,
    totalCostMin: _string(json['total_cost_min']),
    totalCostMax: _string(json['total_cost_max']),
    aprMin: _string(json['apr_min']),
    aprMax: _string(json['apr_max']),
    eligible: json['eligible'] as bool? ?? true,
    ineligibleReason: json['ineligible_reason'] as String?,
    url: json['url'] as String? ?? '',
    alsoFrom: _strings(json['also_from']),
    lastVerified: json['last_verified'] as String? ?? '',
    sourceRef: json['source_ref'] as String?,
  );

  /// The server's rank (1 costs the least at worst). Lists keep the server's order; the app never re-sorts.
  final int rank;
  final String lenderId;
  final String lenderName;
  final String? lenderKind;
  final String product;
  final String? category;
  final String? principal;
  final int? tenureMonths;

  /// % a year, as published.
  final String rateMin;
  final String? rateMax;

  /// advertised, or disclosed_range (what the lender says it charged last quarter).
  final String? rateBasis;
  final String? rateNote;
  final String? emiMin;
  final String? emiMax;
  final String? interestMin;
  final String? interestMax;

  /// Processing fee in rupees, with GST when [feePlusGst] (the lender quotes it before GST).
  final String? feeMin;
  final String? feeMax;
  final bool feePlusGst;

  /// Interest plus processing fee.
  final String? totalCostMin;
  final String? totalCostMax;
  final String? aprMin;
  final String? aprMax;
  final bool eligible;
  final String? ineligibleReason;

  /// The lender's page the rate and fee were read on.
  final String url;
  final List<String> alsoFrom;

  /// Calendar date the figures were read, "2026-11-15".
  final String lastVerified;
  final String? sourceRef;
}

/// GET /loans/compare: every lender's product for a category, ranked by worst-case total cost.
class LoanComparison {
  const LoanComparison({
    required this.category,
    required this.amount,
    required this.tenureMonths,
    required this.disclaimer,
    required this.ranking,
    required this.rankingRationale,
    required this.quotes,
    this.catalogueLastVerified,
  });

  factory LoanComparison.fromJson(Json json) => LoanComparison(
    category: json['category'] as String? ?? 'personal',
    amount: _string(json['amount']) ?? '',
    tenureMonths: (json['tenure_months'] as num?)?.toInt() ?? 0,
    disclaimer: json['disclaimer'] as String? ?? '',
    ranking: json['ranking'] as String? ?? '',
    rankingRationale: json['ranking_rationale'] as String? ?? '',
    catalogueLastVerified: json['catalogue_last_verified'] as String?,
    quotes: _maps(json['quotes']).map(LenderQuote.fromJson).toList(),
  );

  final String category;
  final String amount;
  final int tenureMonths;
  final String disclaimer;
  final String ranking;
  final String rankingRationale;
  final String? catalogueLastVerified;

  /// In the server's order: eligible products first, then those that can't lend this amount or length.
  final List<LenderQuote> quotes;
}

/// The lender a loan scenario was worked out with.
class ScenarioLender {
  const ScenarioLender({
    required this.lenderId,
    required this.lenderName,
    required this.product,
    required this.rateMin,
    required this.url,
    required this.lastVerified,
    this.rateMax,
  });

  factory ScenarioLender.fromJson(Json json) => ScenarioLender(
    lenderId: json['lender_id'] as String? ?? '',
    lenderName: json['lender_name'] as String? ?? '',
    product: json['product'] as String? ?? '',
    rateMin: _string(json['rate_min']) ?? '',
    rateMax: _string(json['rate_max']),
    url: json['url'] as String? ?? '',
    lastVerified: json['last_verified'] as String? ?? '',
  );

  final String lenderId;
  final String lenderName;
  final String product;
  final String rateMin;
  final String? rateMax;
  final String url;
  final String lastVerified;
}

/// One way to pay for the purchase (core/decision/afford.py), with every figure as the server worked it out.
class AffordScenario {
  const AffordScenario({
    required this.id,
    required this.kind,
    required this.status,
    this.reason,
    this.upfront,
    this.savingsAfter,
    this.downPayment,
    this.principal,
    this.tenureMonths,
    this.emiMin,
    this.emiMax,
    this.totalCostMin,
    this.totalCostMax,
    this.emiToIncome,
    this.waitMonths,
    this.monthlySaving,
    this.lender,
  });

  factory AffordScenario.fromJson(Json json) => AffordScenario(
    id: json['id'] as String? ?? '',
    kind: json['kind'] as String? ?? '',
    status: json['status'] as String? ?? '',
    reason: json['reason'] as String?,
    upfront: _string(json['upfront']),
    savingsAfter: _string(json['savings_after']),
    downPayment: _string(json['down_payment']),
    principal: _string(json['principal']),
    tenureMonths: (json['tenure_months'] as num?)?.toInt(),
    emiMin: _string(json['emi_min']),
    emiMax: _string(json['emi_max']),
    totalCostMin: _string(json['total_cost_min']),
    totalCostMax: _string(json['total_cost_max']),
    emiToIncome: _string(json['emi_to_income']),
    waitMonths: (json['wait_months'] as num?)?.toInt(),
    monthlySaving: _string(json['monthly_saving']),
    lender: json['lender'] is Map ? ScenarioLender.fromJson(_map(json['lender'])) : null,
  );

  /// cash, wait, loan, or loan_20_down, loan_10_down, loan_0_down, loan_min_down_payment, loan_your_down_payment.
  final String id;

  /// cash, wait or loan.
  final String kind;

  /// comfortable, manageable, high_stress or not_possible.
  final String status;

  /// Why it is not comfortable: needs_buffer, short_of_savings, down_payment_above_spare, fails_emi_check,
  /// no_lender, no_free_cash, long_wait, or wait_too_long (then [waitMonths] is null and the limit is the
  /// `wait_long_months` fact, [AffordResult.waitLimitMonths]).
  final String? reason;
  final String? upfront;
  final String? savingsAfter;
  final String? downPayment;
  final String? principal;
  final int? tenureMonths;
  final String? emiMin;
  final String? emiMax;
  final String? totalCostMin;
  final String? totalCostMax;

  /// All EMIs as a share of income at the worst-case rate, a ratio like "0.300".
  final String? emiToIncome;
  final int? waitMonths;
  final String? monthlySaving;
  final ScenarioLender? lender;
}

/// How the plan changes the user's top goal; null on the result when no goal is affected or none has a contribution.
class GoalImpact {
  const GoalImpact({
    required this.goalId,
    required this.goalName,
    required this.affected,
    required this.delayMonths,
    this.contribution,
    this.monthlyRoom,
    this.reducedContribution,
    this.commitmentMonths,
    this.monthsBefore,
    this.monthsAfter,
    this.finishBefore,
    this.finishAfter,
  });

  factory GoalImpact.fromJson(Json json) => GoalImpact(
    goalId: json['goal_id'] as String? ?? '',
    goalName: json['goal_name'] as String? ?? '',
    contribution: _string(json['contribution']),
    monthlyRoom: _string(json['monthly_room']),
    reducedContribution: _string(json['reduced_contribution']),
    affected: json['affected'] as bool? ?? false,
    commitmentMonths: (json['commitment_months'] as num?)?.toInt(),
    monthsBefore: (json['months_before'] as num?)?.toInt(),
    monthsAfter: (json['months_after'] as num?)?.toInt(),
    delayMonths: (json['delay_months'] as num?)?.toInt() ?? 0,
    finishBefore: json['finish_before'] as String?,
    finishAfter: json['finish_after'] as String?,
  );

  final String goalId;
  final String goalName;
  final String? contribution;
  final String? monthlyRoom;
  final String? reducedContribution;
  final bool affected;
  final int? commitmentMonths;
  final int? monthsBefore;
  final int? monthsAfter;
  final int delayMonths;

  /// Calendar dates, "2028-06-02".
  final String? finishBefore;
  final String? finishAfter;
}

/// What POST /afford takes. Amounts are rupees as decimal strings, exactly as the user typed them.
class AffordRequest {
  const AffordRequest({
    required this.item,
    required this.price,
    this.category,
    this.downPayment,
    this.monthlyIncome,
    this.monthlyExpenses,
    this.existingEmis,
    this.savings,
  });

  final String item;
  final String price;
  final String? category;
  final String? downPayment;
  final String? monthlyIncome;
  final String? monthlyExpenses;
  final String? existingEmis;
  final String? savings;

  Json toJson() => {
    'item': item,
    'price': price,
    'category': ?category,
    'down_payment': ?downPayment,
    'monthly_income': ?monthlyIncome,
    'monthly_expenses': ?monthlyExpenses,
    'existing_emis': ?existingEmis,
    'savings': ?savings,
  };
}

/// POST /afford: the verdict, every scenario, the goal impact and the lenders for the loan shown. Without income and
/// spending (typed, or from accounts under the affordability consent), [verdict] is null and [needs] lists them.
class AffordResult {
  const AffordResult({
    required this.item,
    required this.category,
    required this.price,
    required this.scenarios,
    required this.quotes,
    required this.needs,
    required this.facts,
    required this.disclaimer,
    this.downPayment,
    this.tenureMonths,
    this.verdict,
    this.recommended,
    this.goalImpact,
    this.dataSource,
    this.rankingRationale,
  });

  factory AffordResult.fromJson(Json json) => AffordResult(
    item: json['item'] as String? ?? '',
    category: json['category'] as String? ?? 'personal',
    price: _string(json['price']) ?? '',
    downPayment: _string(json['down_payment']),
    tenureMonths: (json['tenure_months'] as num?)?.toInt(),
    verdict: json['verdict'] as String?,
    recommended: json['recommended'] as String?,
    scenarios: _maps(json['scenarios']).map(AffordScenario.fromJson).toList(),
    goalImpact: json['goal_impact'] is Map ? GoalImpact.fromJson(_map(json['goal_impact'])) : null,
    quotes: _maps(json['quotes']).map(LenderQuote.fromJson).toList(),
    dataSource: json['data_source'] as String?,
    needs: _strings(json['needs']),
    facts: _maps(json['facts']).map(ChatFact.fromJson).toList(),
    disclaimer: json['disclaimer'] as String? ?? '',
    rankingRationale: json['ranking_rationale'] as String?,
  );

  final String item;
  final String category;
  final String price;
  final String? downPayment;
  final int? tenureMonths;

  /// yes, yes_with_plan, not_now, or null when [needs] is not empty.
  final String? verdict;

  /// The id of the recommended scenario, if any.
  final String? recommended;
  final List<AffordScenario> scenarios;
  final GoalImpact? goalImpact;

  /// The top eligible lenders for the loan scenario shown, in the server's order.
  final List<LenderQuote> quotes;

  /// accounts, you_entered, mixed, or null.
  final String? dataSource;

  /// monthly_income and/or monthly_expenses when they are missing.
  final List<String> needs;
  final List<ChatFact> facts;
  final String disclaimer;
  final String? rankingRationale;

  AffordScenario? get recommendedScenario => scenarios.where((s) => s.id == recommended).firstOrNull;

  /// The longest wait Saathi plans for, in months, from the `wait_long_months` fact (config/rules/affordability.yaml);
  /// sent when saving up would take longer.
  int? get waitLimitMonths => switch (facts.where((fact) => fact.key == 'wait_long_months').firstOrNull?.value) {
    final num months => months.toInt(),
    final String months => int.tryParse(months),
    _ => null,
  };
}

/// The `afford` chat card: the verdict, the recommended scenario and the top three lenders, compact.
class AffordCard {
  const AffordCard({
    required this.item,
    required this.category,
    required this.price,
    required this.quotes,
    required this.disclaimer,
    this.verdict,
    this.dataSource,
    this.recommended,
    this.goalImpact,
  });

  factory AffordCard.fromJson(Json json) => AffordCard(
    item: json['item'] as String? ?? '',
    category: json['category'] as String? ?? 'personal',
    price: _string(json['price']) ?? '',
    verdict: json['verdict'] as String?,
    dataSource: json['data_source'] as String?,
    recommended: json['recommended'] is Map ? AffordScenario.fromJson(_map(json['recommended'])) : null,
    goalImpact: json['goal_impact'] is Map ? GoalImpact.fromJson(_map(json['goal_impact'])) : null,
    quotes: _maps(json['quotes']).map(LenderQuote.fromJson).toList(),
    disclaimer: json['disclaimer'] as String? ?? '',
  );

  final String item;
  final String category;
  final String price;
  final String? verdict;
  final String? dataSource;
  final AffordScenario? recommended;
  final GoalImpact? goalImpact;
  final List<LenderQuote> quotes;
  final String disclaimer;
}

/// The `loan_compare` chat card: the top three eligible lenders for the loan asked about, compact.
class LoanCompareCard {
  const LoanCompareCard({
    required this.category,
    required this.amount,
    required this.quotes,
    required this.disclaimer,
    this.tenureMonths,
    this.ranking,
  });

  factory LoanCompareCard.fromJson(Json json) => LoanCompareCard(
    category: json['category'] as String? ?? 'personal',
    amount: _string(json['amount']) ?? '',
    tenureMonths: (json['tenure_months'] as num?)?.toInt(),
    quotes: _maps(json['quotes']).map(LenderQuote.fromJson).toList(),
    disclaimer: json['disclaimer'] as String? ?? '',
    ranking: json['ranking'] as String?,
  );

  final String category;
  final String amount;
  final int? tenureMonths;
  final List<LenderQuote> quotes;
  final String disclaimer;
  final String? ranking;
}

// --- Saathi chat (M9, docs/V1_TO_V2_PARITY.md §7) --------------------------------------------------------------

class ConversationSummary {
  const ConversationSummary({
    required this.id,
    required this.title,
    required this.intent,
    this.createdAt,
    this.updatedAt,
    this.lastMessage,
  });

  factory ConversationSummary.fromJson(Json json) => ConversationSummary(
    id: json['id'] as String,
    title: json['title'] as String? ?? '',
    intent: json['intent'] as String? ?? 'general',
    createdAt: _time(json['created_at']),
    updatedAt: _time(json['updated_at']),
    lastMessage: json['last_message'] as String?,
  );

  final String id;
  final String title;
  final String intent;
  final DateTime? createdAt;
  final DateTime? updatedAt;
  final String? lastMessage;
}

/// A figure in a Saathi reply or on a goal, with where it came from (AGENTS rule 2).
class ChatFact {
  const ChatFact({required this.key, required this.label, required this.value, required this.evidence});

  factory ChatFact.fromJson(Json json) => ChatFact(
    key: json['key'] as String,
    label: json['label'] as String? ?? json['key'] as String,
    value: json['value'],
    evidence: Evidence.fromJson(json),
  );

  final String key;
  final String label;

  /// A decimal string for amounts, an ISO date ("2026-12-05") or month ("2027-06"), a number or text.
  final Object? value;
  final Evidence evidence;
}

/// A button under a reply: "open" goes to a screen ([route] with [params]); "reply" sends [reply] as the next message.
class ChatAction {
  const ChatAction({required this.kind, required this.label, this.route, this.params = const {}, this.reply});

  factory ChatAction.fromJson(Json json) => ChatAction(
    kind: json['kind'] as String,
    label: json['label'] as String? ?? '',
    route: json['route'] as String?,
    params: _map(json['params']),
    reply: json['reply'] as String?,
  );

  final String kind;
  final String label;

  /// One of sos, scam_sos, money_owed, appeal_new, hospitals, consents, alerts, readiness, help, goals, afford,
  /// loans, subscriptions, plan, reviews.
  final String? route;
  final Json params;
  final String? reply;

  bool get isOpen => kind == 'open';
  bool get isReply => kind == 'reply';

  /// What tapping a reply sends.
  String get replyText => reply ?? label;
}

class CashflowDay {
  const CashflowDay({required this.date, required this.balance});

  final String date;
  final String balance;
}

/// The cash-flow card: balance now, the lowest expected balance, the next EMI and any shortfall.
class CashflowCard {
  const CashflowCard({
    required this.balance,
    required this.asOf,
    required this.lowestBalance,
    required this.lowestDate,
    required this.days,
    required this.source,
    this.accountLabel,
    this.maskedNumber,
    this.nextEmiAmount,
    this.nextEmiDate,
    this.nextEmiLender,
    this.shortfallAmount,
    this.shortfallDate,
  });

  factory CashflowCard.fromJson(Json json) {
    final lowest = _map(json['lowest']);
    final emi = json['next_emi'] is Map ? _map(json['next_emi']) : null;
    final shortfall = json['shortfall'] is Map ? _map(json['shortfall']) : null;
    return CashflowCard(
      accountLabel: json['account_label'] as String?,
      maskedNumber: json['masked_number'] as String?,
      balance: _string(json['balance']) ?? '0',
      asOf: json['as_of'] as String? ?? '',
      lowestBalance: _string(lowest['balance']) ?? '0',
      lowestDate: lowest['date'] as String? ?? '',
      nextEmiAmount: _string(emi?['amount']),
      nextEmiDate: emi?['date'] as String?,
      nextEmiLender: emi?['lender'] as String?,
      shortfallAmount: _string(shortfall?['amount']),
      shortfallDate: shortfall?['date'] as String?,
      days: [
        for (final day in _maps(json['days']))
          CashflowDay(date: day['date'] as String? ?? '', balance: _string(day['balance']) ?? '0'),
      ],
      source: json['source'] as String? ?? '',
    );
  }

  final String? accountLabel;
  final String? maskedNumber;
  final String balance;
  final String asOf;
  final String lowestBalance;
  final String lowestDate;
  final String? nextEmiAmount;
  final String? nextEmiDate;
  final String? nextEmiLender;
  final String? shortfallAmount;
  final String? shortfallDate;
  final List<CashflowDay> days;
  final String source;
}

class ReadinessChatCard {
  const ReadinessChatCard({required this.score, required this.fixes, this.computedAt});

  factory ReadinessChatCard.fromJson(Json json) => ReadinessChatCard(
    score: (json['score'] as num).toInt(),
    computedAt: _time(json['computed_at']),
    fixes: _maps(json['fixes']).map(ReadinessFix.fromJson).toList(),
  );

  final int score;
  final DateTime? computedAt;
  final List<ReadinessFix> fixes;
}

class ChatCard {
  const ChatCard({required this.type, required this.data});

  factory ChatCard.fromJson(Json json) => ChatCard(type: json['type'] as String, data: _map(json['data']));

  final String type;
  final Json data;

  ReadinessChatCard? get readiness => type == 'readiness' ? ReadinessChatCard.fromJson(data) : null;
  CashflowCard? get cashflow => type == 'cashflow' ? CashflowCard.fromJson(data) : null;
  GoalDraft? get goalDraft => type == 'goal_draft' ? GoalDraft.fromJson(data) : null;
  AffordCard? get afford => type == 'afford' ? AffordCard.fromJson(data) : null;
  LoanCompareCard? get loanCompare => type == 'loan_compare' ? LoanCompareCard.fromJson(data) : null;
  InsightsReport? get insights => type == 'insights' ? InsightsReport.fromJson(data) : null;
  NetWorth? get netWorth => type == 'net_worth' ? NetWorth.fromJson(data) : null;
  CreditHealth? get credit => type == 'credit' ? CreditHealth.fromJson(data) : null;
  WhatIfResult? get whatIf => type == 'what_if' ? WhatIfResult.fromJson(data) : null;
  SubscriptionRegister? get subscriptions => type == 'subscriptions' ? SubscriptionRegister.fromJson(data) : null;
  ScenarioChatCard? get scenario => type == 'scenario' ? ScenarioChatCard.fromJson(data) : null;
}

class ChatMessage {
  const ChatMessage({
    required this.id,
    required this.role,
    required this.text,
    required this.facts,
    required this.actions,
    this.intent,
    this.createdAt,
    this.card,
    this.disclosure = const {},
  });

  factory ChatMessage.fromJson(Json json) => ChatMessage(
    id: json['id'] as String,
    role: json['role'] as String,
    text: json['text'] as String? ?? '',
    intent: json['intent'] as String?,
    createdAt: _time(json['created_at']),
    facts: _maps(json['facts']).map(ChatFact.fromJson).toList(),
    actions: _maps(json['actions']).map(ChatAction.fromJson).toList(),
    card: json['card'] is Map ? ChatCard.fromJson(_map(json['card'])) : null,
    disclosure: _labels(json['disclosure']),
  );

  final String id;

  /// "user" or "saathi".
  final String role;
  final String text;
  final String? intent;
  final DateTime? createdAt;
  final List<ChatFact> facts;
  final List<ChatAction> actions;
  final ChatCard? card;

  /// On investment, scenario and planner answers: the server's "educates and models, not advice" wording by
  /// language; empty otherwise.
  final Map<String, String> disclosure;

  bool get fromUser => role == 'user';
}

/// GET /assistant/conversations/{id}: the summary and every message, oldest first.
class ConversationDetail {
  const ConversationDetail({required this.summary, required this.messages});

  factory ConversationDetail.fromJson(Json json) => ConversationDetail(
    summary: ConversationSummary.fromJson(json),
    messages: _maps(json['messages']).map(ChatMessage.fromJson).toList(),
  );

  final ConversationSummary summary;
  final List<ChatMessage> messages;
}

/// POST /assistant/messages: the user's message as saved, and Saathi's reply.
class SendResult {
  const SendResult({required this.conversation, required this.user, required this.reply});

  factory SendResult.fromJson(Json json) => SendResult(
    conversation: ConversationSummary.fromJson(_map(json['conversation'])),
    user: ChatMessage.fromJson(_map(json['user'])),
    reply: ChatMessage.fromJson(_map(json['reply'])),
  );

  final ConversationSummary conversation;
  final ChatMessage user;
  final ChatMessage reply;
}

class DevClock {
  const DevClock({required this.mode, required this.now});

  factory DevClock.fromJson(Json json) =>
      DevClock(mode: json['mode'] as String, now: DateTime.parse(json['now'] as String));

  final String mode;
  final DateTime now;
}

// --- Money picture (M12): spending insights, net worth, credit health and what-if ---

List<ChatFact> _facts(Object? value) => _maps(value).map(ChatFact.fromJson).toList();

int? _int(Object? value) => value is num ? value.toInt() : int.tryParse('${value ?? ''}');

class SpendCategory {
  const SpendCategory({required this.category, required this.amount, this.change});

  factory SpendCategory.fromJson(Json json) =>
      SpendCategory(category: '${json['category']}', amount: '${json['amount']}', change: _string(json['change']));

  final String category;
  final String amount;
  final String? change;
}

class InsightTip {
  const InsightTip({required this.id, required this.kind, required this.tone, required this.title, this.detail});

  factory InsightTip.fromJson(Json json) => InsightTip(
    id: '${json['id']}',
    kind: '${json['kind']}',
    tone: _string(json['tone']) ?? 'info',
    title: _string(json['title']) ?? '',
    detail: _string(json['detail']),
  );

  final String id;
  final String kind;
  final String tone;
  final String title;
  final String? detail;
}

class HealthPart {
  const HealthPart({required this.key, required this.label, required this.points, required this.maxPoints});

  factory HealthPart.fromJson(Json json) => HealthPart(
    key: '${json['key']}',
    label: _string(json['label']) ?? '',
    points: '${json['points']}',
    maxPoints: '${json['max_points']}',
  );

  final String key;
  final String label;
  final String points;
  final String maxPoints;
}

class HealthScore {
  const HealthScore({required this.score, required this.max, required this.label, required this.parts, this.about});

  factory HealthScore.fromJson(Json json) => HealthScore(
    score: _int(json['score']) ?? 0,
    max: _int(json['max']) ?? 100,
    label: _string(json['label']) ?? '',
    about: _string(json['about']),
    parts: _maps(json['parts']).map(HealthPart.fromJson).toList(),
  );

  final int score;
  final int max;
  final String label;
  final String? about;
  final List<HealthPart> parts;
}

/// GET /insights: one month's income, spending and savings with tips and the health score, all server figures.
class InsightsReport {
  const InsightsReport({
    required this.month,
    required this.monthLabel,
    required this.income,
    required this.spending,
    required this.savings,
    required this.categories,
    required this.tips,
    required this.facts,
    this.invested,
    this.changePct,
    this.previousMonthLabel,
    this.health,
  });

  factory InsightsReport.fromJson(Json json) {
    final mom = _map(json['month_over_month']);
    return InsightsReport(
      month: '${json['month']}',
      monthLabel: _string(json['month_label']) ?? '${json['month']}',
      income: '${json['income']}',
      spending: '${json['spending']}',
      invested: _string(json['invested']),
      savings: '${json['savings']}',
      changePct: _int(mom['change_pct']),
      previousMonthLabel: _string(mom['previous_month_label']),
      categories: _maps(json['categories']).map(SpendCategory.fromJson).toList(),
      tips: _maps(json['tips']).map(InsightTip.fromJson).toList(),
      health: json['health'] is Map ? HealthScore.fromJson(_map(json['health'])) : null,
      facts: _facts(json['facts']),
    );
  }

  final String month;
  final String monthLabel;
  final String income;
  final String spending;
  final String? invested;
  final String savings;
  final int? changePct;
  final String? previousMonthLabel;
  final List<SpendCategory> categories;
  final List<InsightTip> tips;
  final HealthScore? health;
  final List<ChatFact> facts;
}

class AssetShare {
  const AssetShare({required this.assetClass, required this.label, required this.value, required this.share});

  factory AssetShare.fromJson(Json json) => AssetShare(
    assetClass: '${json['asset_class']}',
    label: _string(json['label']) ?? '',
    value: '${json['value']}',
    share: '${json['share']}',
  );

  final String assetClass;
  final String label;
  final String value;

  /// A ratio as a decimal string ("0.4945").
  final String share;
}

class Liability {
  const Liability({required this.kind, required this.lender, required this.outstanding});

  factory Liability.fromJson(Json json) =>
      Liability(kind: '${json['kind']}', lender: _string(json['lender']) ?? '', outstanding: '${json['outstanding']}');

  final String kind;
  final String lender;
  final String outstanding;
}

/// GET /net-worth. Without the credit-report consent [totalLiabilities] and [netWorth] are null and [needs] names it.
class NetWorth {
  const NetWorth({
    required this.asOf,
    required this.totalAssets,
    required this.liquid,
    required this.allocation,
    required this.liabilities,
    required this.needs,
    required this.facts,
    this.totalLiabilities,
    this.netWorth,
  });

  factory NetWorth.fromJson(Json json) => NetWorth(
    asOf: _string(json['as_of']),
    totalAssets: '${json['total_assets']}',
    totalLiabilities: _string(json['total_liabilities']),
    netWorth: _string(json['net_worth']),
    liquid: '${json['liquid']}',
    allocation: _maps(json['allocation']).map(AssetShare.fromJson).toList(),
    liabilities: _maps(json['liabilities']).map(Liability.fromJson).toList(),
    needs: _strings(json['needs']),
    facts: _facts(json['facts']),
  );

  final String? asOf;
  final String totalAssets;
  final String? totalLiabilities;
  final String? netWorth;
  final String liquid;
  final List<AssetShare> allocation;
  final List<Liability> liabilities;
  final List<String> needs;
  final List<ChatFact> facts;
}

class CreditFactor {
  const CreditFactor({
    required this.id,
    required this.label,
    required this.value,
    required this.points,
    required this.maxPoints,
    required this.status,
    this.detail,
    this.tip,
  });

  factory CreditFactor.fromJson(Json json) => CreditFactor(
    id: '${json['id']}',
    label: _string(json['label']) ?? '',
    value: _string(json['value']) ?? '',
    points: '${json['points']}',
    maxPoints: '${json['max_points']}',
    status: _string(json['status']) ?? '',
    detail: _string(json['detail']),
    tip: _string(json['tip']),
  );

  final String id;
  final String label;
  final String value;
  final String points;
  final String maxPoints;
  final String status;
  final String? detail;
  final String? tip;
}

class CreditScenario {
  const CreditScenario({required this.scenario, required this.label});

  factory CreditScenario.fromJson(Json json) =>
      CreditScenario(scenario: '${json['scenario']}', label: _string(json['label']) ?? '');

  final String scenario;
  final String label;
}

/// GET /credit (also POST /credit/consent): Saathi's own estimate from the credit report, not a bureau score.
class CreditHealth {
  const CreditHealth({
    required this.label,
    required this.disclaimer,
    required this.factors,
    required this.simulations,
    required this.facts,
    this.score,
    this.bandLabel,
    this.scaleMin,
    this.scaleMax,
    this.consentTitle,
    this.consentText,
  });

  factory CreditHealth.fromJson(Json json) {
    final scale = _map(json['scale']);
    final consent = _map(json['consent']);
    return CreditHealth(
      label: _string(json['label']) ?? '',
      disclaimer: _string(json['disclaimer']) ?? '',
      score: _int(json['score']),
      bandLabel: _string(json['band_label']),
      scaleMin: _int(scale['min']),
      scaleMax: _int(scale['max']),
      consentTitle: _string(consent['title']),
      consentText: _string(consent['text']),
      factors: _maps(json['factors']).map(CreditFactor.fromJson).toList(),
      simulations: _maps(json['simulations']).map(CreditScenario.fromJson).toList(),
      facts: _facts(json['facts']),
    );
  }

  final String label;
  final String disclaimer;
  final int? score;
  final String? bandLabel;
  final int? scaleMin;
  final int? scaleMax;
  final String? consentTitle;
  final String? consentText;
  final List<CreditFactor> factors;
  final List<CreditScenario> simulations;
  final List<ChatFact> facts;
}

/// POST /credit/simulate: the estimate before and after one hypothetical change, and the server's difference.
class CreditSimulation {
  const CreditSimulation({
    required this.scenario,
    required this.label,
    required this.change,
    required this.facts,
    this.before,
    this.after,
  });

  factory CreditSimulation.fromJson(Json json) => CreditSimulation(
    scenario: '${json['scenario']}',
    label: _string(json['label']) ?? '',
    before: _int(_map(json['before'])['score']),
    after: _int(_map(json['after'])['score']),
    change: _int(json['change']) ?? 0,
    facts: _facts(json['facts']),
  );

  final String scenario;
  final String label;
  final int? before;
  final int? after;
  final int change;
  final List<ChatFact> facts;
}

class RecurringPayment {
  const RecurringPayment({
    required this.id,
    required this.label,
    required this.kind,
    required this.amount,
    required this.skipped,
  });

  factory RecurringPayment.fromJson(Json json) => RecurringPayment(
    id: '${json['id']}',
    label: _string(json['label']) ?? '',
    kind: _string(json['kind']) ?? '',
    amount: '${json['amount']}',
    skipped: json['skipped'] == true,
  );

  final String id;
  final String label;
  final String kind;
  final String amount;
  final bool skipped;
}

class WhatIfShortfall {
  const WhatIfShortfall({required this.amount, this.firstDate, this.lowestDate, this.lowestBalance});

  factory WhatIfShortfall.fromJson(Json json) => WhatIfShortfall(
    amount: '${json['amount']}',
    firstDate: _string(json['first_date']),
    lowestDate: _string(json['lowest_date']),
    lowestBalance: _string(json['lowest_balance']),
  );

  final String amount;
  final String? firstDate;
  final String? lowestDate;
  final String? lowestBalance;
}

class WhatIfFix {
  const WhatIfFix({required this.id, required this.kind, required this.title, this.detail, this.cost, this.relief});

  factory WhatIfFix.fromJson(Json json) => WhatIfFix(
    id: '${json['id']}',
    kind: '${json['kind']}',
    title: _string(json['title']) ?? '',
    detail: _string(json['detail']),
    cost: _string(json['cost']),
    relief: _string(json['relief']),
  );

  final String id;
  final String kind;
  final String title;
  final String? detail;

  /// Null when the cost is not known (e.g. a lender's fee).
  final String? cost;
  final String? relief;
}

class WhatIfPlan {
  const WhatIfPlan({required this.summary, required this.usesLoan, this.cost});

  factory WhatIfPlan.fromJson(Json json) => WhatIfPlan(
    summary: _string(json['summary']) ?? '',
    cost: _string(json['cost']),
    usesLoan: json['uses_loan'] == true,
  );

  final String summary;
  final String? cost;
  final bool usesLoan;
}

/// GET /cashflow/what-if: the next days' balance with the salary late and some bills skipped, and ranked fixes.
class WhatIfResult {
  const WhatIfResult({
    required this.salaryDelayDays,
    required this.recurring,
    required this.fixes,
    required this.facts,
    this.payday,
    this.shortfall,
    this.withoutWhatIf,
    this.cheapestPlan,
    this.method,
  });

  factory WhatIfResult.fromJson(Json json) => WhatIfResult(
    salaryDelayDays: _int(_map(json['scenario'])['salary_delay_days'] ?? json['salary_delay_days']) ?? 0,
    payday: _string(_map(json['salary'])['expected_date'] ?? json['payday']),
    recurring: _maps(json['recurring']).map(RecurringPayment.fromJson).toList(),
    shortfall: json['shortfall'] is Map ? WhatIfShortfall.fromJson(_map(json['shortfall'])) : null,
    withoutWhatIf: json['without_what_if'] is Map ? WhatIfShortfall.fromJson(_map(json['without_what_if'])) : null,
    fixes: _maps(json['fixes']).map(WhatIfFix.fromJson).toList(),
    cheapestPlan: json['cheapest_plan'] is Map ? WhatIfPlan.fromJson(_map(json['cheapest_plan'])) : null,
    method: _string(json['method']),
    facts: _facts(json['facts']),
  );

  final int salaryDelayDays;
  final String? payday;
  final List<RecurringPayment> recurring;
  final WhatIfShortfall? shortfall;
  final WhatIfShortfall? withoutWhatIf;
  final List<WhatIfFix> fixes;
  final WhatIfPlan? cheapestPlan;
  final String? method;
  final List<ChatFact> facts;
}

// --- FinSaathi Coach: statement uploads (C1), transactions and learned categories (C4) ---------------------------

Map<String, String> _labels(Object? value) => {
  for (final MapEntry(:key, :value) in _map(value).entries)
    if (value != null) key: '$value',
};

/// A category's name in the user's language as the server sent it, else English, else the key.
String categoryName(String id, Map<String, String> labels, String locale) => labels[locale] ?? labels['en'] ?? id;

/// A row of the uploaded file that couldn't be read, and why.
class UnreadableRow {
  const UnreadableRow({required this.reason, required this.text, this.row});

  factory UnreadableRow.fromJson(Json json) =>
      UnreadableRow(reason: _string(json['reason']) ?? '', text: _string(json['text']) ?? '', row: _int(json['row']));

  final String reason;
  final String text;
  final int? row;
}

/// Why the server wants the user to check an upload (status `needs_review`): "balance_mismatch" (the rows read
/// don't add up to the printed closing balance; [gap] is the server's difference, also among the upload's facts),
/// "scanned_pdf_ocr_unavailable" or "llm_rows_dropped".
class ImportReview {
  const ImportReview({required this.code, required this.detail, this.gap});

  factory ImportReview.fromJson(Json json) =>
      ImportReview(code: _string(json['code']) ?? '', detail: _string(json['detail']) ?? '', gap: _string(json['gap']));

  final String code;
  final String detail;
  final String? gap;
}

/// One statement upload: the counts are the server's, with a fact for each in [facts] (detail views only).
class StatementImport {
  const StatementImport({
    required this.id,
    required this.kind,
    required this.status,
    required this.originalName,
    required this.rowsParsed,
    required this.rowsAdded,
    required this.rowsDuplicate,
    required this.rowsUnreadable,
    this.rowsIgnored,
    this.bank,
    this.maskedAccount,
    this.importedAt,
    this.periodFrom,
    this.periodTo,
    this.unreadableRows = const [],
    this.review = const [],
    this.facts = const [],
  });

  factory StatementImport.fromJson(Json json) {
    final rows = _map(json['rows']);
    final period = _map(json['period']);
    return StatementImport(
      id: '${json['id']}',
      kind: _string(json['kind']) ?? 'csv',
      status: _string(json['status']) ?? '',
      originalName: _string(json['original_name']) ?? '',
      bank: _string(json['bank']),
      maskedAccount: _string(json['masked_account']),
      importedAt: _time(json['imported_at']),
      periodFrom: _string(period['from']),
      periodTo: _string(period['to']),
      rowsParsed: _int(rows['parsed']) ?? 0,
      rowsAdded: _int(rows['added']) ?? 0,
      rowsDuplicate: _int(rows['duplicate']) ?? 0,
      rowsUnreadable: _int(rows['unreadable']) ?? 0,
      rowsIgnored: rows['ignored'] == null ? null : _int(rows['ignored']),
      unreadableRows: _maps(json['unreadable_rows']).map(UnreadableRow.fromJson).toList(),
      review: _maps(json['review']).map(ImportReview.fromJson).toList(),
      facts: _facts(json['facts']),
    );
  }

  final String id;

  /// "csv", "pdf" or "sms".
  final String kind;

  /// "completed" or "needs_review" (see [review]).
  final String status;
  final String originalName;
  final String? bank;
  final String? maskedAccount;
  final DateTime? importedAt;
  final String? periodFrom;
  final String? periodTo;
  final int rowsParsed;
  final int rowsAdded;
  final int rowsDuplicate;
  final int rowsUnreadable;

  /// Messages or lines that weren't transactions (OTPs, offers, totals), when the server reports them.
  final int? rowsIgnored;
  final List<UnreadableRow> unreadableRows;
  final List<ImportReview> review;
  final List<ChatFact> facts;

  bool get needsReview => status == 'needs_review';
  bool get isSms => kind == 'sms';
}

/// GET /imports: the uploads, the consent wording to show before uploading, and the limits.
class ImportList {
  const ImportList({
    required this.imports,
    required this.consentText,
    this.consentTitle,
    this.maxBytes,
    this.smsMaxMessages,
  });

  factory ImportList.fromJson(Json json) {
    final consent = _map(json['consent']);
    return ImportList(
      imports: _maps(json['imports']).map(StatementImport.fromJson).toList(),
      consentTitle: _string(consent['title']),
      consentText: _string(consent['text']) ?? '',
      maxBytes: _int(_map(json['limits'])['max_bytes']),
      smsMaxMessages: _int(_map(json['sms'])['max_messages']),
    );
  }

  final List<StatementImport> imports;
  final String? consentTitle;
  final String consentText;
  final int? maxBytes;

  /// How many SMS one POST /imports/sms takes.
  final int? smsMaxMessages;
}

/// One pasted or shared bank SMS for POST /imports/sms. A [receivedAt] without a zone is read as IST.
class SmsIn {
  const SmsIn({required this.sender, required this.body, required this.receivedAt});

  final String sender;
  final String body;
  final DateTime receivedAt;

  Json toJson() => {'sender': sender, 'body': body, 'received_at': receivedAt.toIso8601String()};
}

// --- FinSaathi Coach: subscriptions (C5) ----------------------------------------------------------------------

/// The latest price against the usual one, as the server worked it out.
class PriceChange {
  const PriceChange({required this.from, required this.to, required this.extra});

  factory PriceChange.fromJson(Json json) => PriceChange(
    from: _string(json['from']) ?? '0',
    to: _string(json['to']) ?? '0',
    extra: _string(json['extra']) ?? '0',
  );

  final String from;
  final String to;
  final String extra;
}

/// A "still using it?" question that is due: [reason] e.g. "3_months" or "annual_renewal".
class SubscriptionCheckIn {
  const SubscriptionCheckIn({required this.key, required this.reason, this.dueOn});

  factory SubscriptionCheckIn.fromJson(Json json) => SubscriptionCheckIn(
    key: _string(json['key']) ?? '',
    reason: _string(json['reason']) ?? '',
    dueOn: _string(json['due_on']),
  );

  final String key;
  final String reason;
  final String? dueOn;
}

/// One subscription in the register (GET /subscriptions), with a fact for each figure.
class Subscription {
  const Subscription({
    required this.id,
    required this.merchant,
    required this.category,
    required this.amount,
    required this.cadence,
    required this.status,
    required this.facts,
    this.cadenceConfirmed = true,
    this.isNew = false,
    this.usualAmount,
    this.yearlyCost,
    this.nextExpected,
    this.firstSeen,
    this.lastSeen,
    this.charges,
    this.missedCharges = 0,
    this.priceChange,
    this.checkIn,
    this.duplicateOf = const [],
    this.answer,
    this.bank,
    this.maskedNumber,
  });

  factory Subscription.fromJson(Json json) {
    final account = _map(json['account']);
    return Subscription(
      id: '${json['id']}',
      merchant: _string(json['merchant']) ?? '',
      category: _string(json['category']) ?? 'other',
      amount: _string(json['amount']) ?? '0',
      usualAmount: _string(json['usual_amount']),
      cadence: _string(json['cadence']) ?? 'monthly',
      cadenceConfirmed: json['cadence_confirmed'] as bool? ?? true,
      nextExpected: _string(json['next_expected']),
      firstSeen: _string(json['first_seen']),
      lastSeen: _string(json['last_seen']),
      charges: _int(json['charges']),
      status: _string(json['status']) ?? 'active',
      isNew: json['new'] as bool? ?? false,
      yearlyCost: _string(json['yearly_cost']),
      priceChange: json['price_change'] is Map ? PriceChange.fromJson(_map(json['price_change'])) : null,
      missedCharges: _int(json['missed_charges']) ?? 0,
      checkIn: json['check_in'] is Map ? SubscriptionCheckIn.fromJson(_map(json['check_in'])) : null,
      duplicateOf: _strings(json['duplicate_of']),
      answer: _string(_map(json['feedback'])['answer']),
      bank: _string(account['bank']),
      maskedNumber: _string(account['masked_number']),
      facts: _facts(json['facts']),
    );
  }

  final String id;
  final String merchant;
  final String category;
  final String amount;
  final String? usualAmount;

  /// "monthly", "quarterly" or "annual".
  final String cadence;

  /// False while only one charge has been seen (a new subscription).
  final bool cadenceConfirmed;
  final String? nextExpected;
  final String? firstSeen;
  final String? lastSeen;
  final int? charges;

  /// "active", "price_changed", "missed", "stopped", "marked_unused" or "paused_by_user".
  final String status;
  final bool isNew;
  final String? yearlyCost;
  final PriceChange? priceChange;
  final int missedCharges;
  final SubscriptionCheckIn? checkIn;
  final List<String> duplicateOf;

  /// The user's answer: "using", "not_using" or "ignore".
  final String? answer;
  final String? bank;
  final String? maskedNumber;
  final List<ChatFact> facts;
}

/// Subscriptions of the same kind the user may not need both of, with the server's yearly cost together.
class SubscriptionDuplicate {
  const SubscriptionDuplicate({required this.kind, required this.ids, required this.merchants, this.yearly});

  factory SubscriptionDuplicate.fromJson(Json json) => SubscriptionDuplicate(
    kind: _string(json['kind']) ?? '',
    ids: _strings(json['ids']),
    merchants: _strings(json['merchants']),
    yearly: _string(json['yearly']),
  );

  final String kind;
  final List<String> ids;
  final List<String> merchants;
  final String? yearly;
}

/// GET /subscriptions (and the chat card of type "subscriptions"): the register and the server's totals.
class SubscriptionRegister {
  const SubscriptionRegister({
    required this.subscriptions,
    required this.duplicates,
    required this.facts,
    this.hasData = true,
    this.asOf,
    this.count,
    this.monthly,
    this.yearly,
    this.rulesSource,
    this.rulesLastVerified,
  });

  factory SubscriptionRegister.fromJson(Json json) {
    final totals = _map(json['totals']);
    final rules = _map(json['rules']);
    return SubscriptionRegister(
      asOf: _string(json['as_of']),
      hasData: json['has_data'] as bool? ?? true,
      subscriptions: _maps(json['subscriptions']).map(Subscription.fromJson).toList(),
      duplicates: _maps(json['duplicates']).map(SubscriptionDuplicate.fromJson).toList(),
      count: _int(totals['count']),
      monthly: _string(totals['monthly']),
      yearly: _string(totals['yearly']),
      facts: _facts(json['facts']),
      rulesSource: _string(rules['source']),
      rulesLastVerified: _string(rules['last_verified']),
    );
  }

  final String? asOf;

  /// False when there are no accounts or uploads to look in yet.
  final bool hasData;
  final List<Subscription> subscriptions;
  final List<SubscriptionDuplicate> duplicates;
  final int? count;
  final String? monthly;
  final String? yearly;
  final List<ChatFact> facts;
  final String? rulesSource;
  final String? rulesLastVerified;
}

/// One of the user's transactions. [categorySource] is "rules", "fallback", "user" (fixed by hand) or "learned"
/// (a rule the user taught applied it).
class Txn {
  const Txn({
    required this.id,
    required this.date,
    required this.amount,
    required this.type,
    required this.narration,
    required this.category,
    required this.categoryLabels,
    required this.categorySource,
    required this.evidence,
    this.mode,
    this.bank,
    this.maskedNumber,
    this.importId,
  });

  factory Txn.fromJson(Json json) {
    final account = _map(json['account']);
    return Txn(
      id: '${json['id']}',
      date: _string(json['date']) ?? '',
      amount: _string(json['amount']) ?? '0',
      type: _string(json['type']) ?? 'DEBIT',
      mode: _string(json['mode']),
      narration: _string(json['narration']) ?? '',
      category: _string(json['category']) ?? 'other',
      categoryLabels: _labels(json['category_label']),
      categorySource: _string(json['category_source']) ?? '',
      bank: _string(account['bank']),
      maskedNumber: _string(account['masked_number']),
      importId: _string(json['import_id']),
      evidence: Evidence.fromJson(json),
    );
  }

  final String id;

  /// ISO date, e.g. "2026-11-14".
  final String date;

  /// A positive decimal string; [type] says which way the money went.
  final String amount;
  final String type;
  final String? mode;
  final String narration;
  final String category;
  final Map<String, String> categoryLabels;
  final String categorySource;
  final String? bank;
  final String? maskedNumber;
  final String? importId;
  final Evidence evidence;

  bool get isCredit => type == 'CREDIT';
  bool get learned => categorySource == 'learned';
  bool get userSet => categorySource == 'user';

  String categoryIn(String locale) => categoryName(category, categoryLabels, locale);
}

/// GET /transactions: one page, newest first.
class TxnPage {
  const TxnPage({required this.items, required this.page, required this.total, required this.hasMore});

  factory TxnPage.fromJson(Json json) => TxnPage(
    items: _maps(json['items']).map(Txn.fromJson).toList(),
    page: _int(json['page']) ?? 1,
    total: _int(json['total']) ?? 0,
    hasMore: json['has_more'] as bool? ?? false,
  );

  final List<Txn> items;
  final int page;
  final int total;
  final bool hasMore;
}

/// The transaction list's filters. [month] is YYYY-MM.
class TxnFilter {
  const TxnFilter({this.month, this.category, this.query});

  final String? month;
  final String? category;
  final String? query;

  /// The month's first and last day as the API's `from` and `to`.
  (String, String)? get range {
    final month = this.month;
    if (month == null) return null;
    final parts = month.split('-').map(int.parse).toList();
    final last = DateTime(parts[0], parts[1] + 1, 0).day;
    return ('$month-01', '$month-${'$last'.padLeft(2, '0')}');
  }

  Map<String, Object?> toQuery() {
    final range = this.range;
    final q = query?.trim() ?? '';
    return {'from': ?range?.$1, 'to': ?range?.$2, 'category': ?category, if (q.isNotEmpty) 'q': q};
  }
}

/// A category chip: the global ones ("system") and any the user made up ("user").
class TxnCategory {
  const TxnCategory({required this.id, required this.labels, required this.source});

  factory TxnCategory.fromJson(Json json) =>
      TxnCategory(id: '${json['id']}', labels: _labels(json['label']), source: _string(json['source']) ?? 'system');

  final String id;
  final Map<String, String> labels;
  final String source;

  String nameIn(String locale) => categoryName(id, labels, locale);
}

/// GET /transactions/{id}/similar: what "apply to similar" would change, before anything changes.
class SimilarPreview {
  const SimilarPreview({
    required this.transactionId,
    required this.category,
    required this.matchKind,
    required this.matchValue,
    required this.count,
    required this.wouldChange,
    required this.sample,
  });

  factory SimilarPreview.fromJson(Json json) {
    final rule = _map(json['rule']);
    return SimilarPreview(
      transactionId: '${json['transaction_id']}',
      category: _string(json['category']) ?? '',
      matchKind: _string(rule['match_kind']) ?? '',
      matchValue: _string(rule['match_value']) ?? '',
      count: _int(json['count']) ?? 0,
      wouldChange: _int(json['would_change']) ?? 0,
      sample: _maps(json['sample']).map(Txn.fromJson).toList(),
    );
  }

  final String transactionId;
  final String category;
  final String matchKind;
  final String matchValue;
  final int count;
  final int wouldChange;
  final List<Txn> sample;
}

/// A rule FinSaathi learned from a fix: transactions matching [matchValue] get [category].
class CategoryRule {
  const CategoryRule({
    required this.id,
    required this.matchKind,
    required this.matchValue,
    required this.category,
    required this.categoryLabels,
    required this.hits,
    this.transactionsNow,
    this.createdAt,
  });

  factory CategoryRule.fromJson(Json json) => CategoryRule(
    id: '${json['id']}',
    matchKind: _string(json['match_kind']) ?? '',
    matchValue: _string(json['match_value']) ?? '',
    category: _string(json['category']) ?? '',
    categoryLabels: _labels(json['category_label']),
    hits: _int(json['hits']) ?? 0,
    transactionsNow: _int(json['transactions_now']),
    createdAt: _time(json['created_at']),
  );

  final String id;

  /// "counterparty", "narration_contains" or "upi_handle".
  final String matchKind;
  final String matchValue;
  final String category;
  final Map<String, String> categoryLabels;
  final int hits;

  /// How many transactions carry the rule's category now: what deleting it changes back.
  final int? transactionsNow;
  final DateTime? createdAt;

  String categoryIn(String locale) => categoryName(category, categoryLabels, locale);
}

/// PATCH /transactions/{id}: the fixed transaction, and the rule and how many others changed for "similar".
class RecategoriseResult {
  const RecategoriseResult({required this.transaction, required this.updated, this.rule});

  factory RecategoriseResult.fromJson(Json json) => RecategoriseResult(
    transaction: Txn.fromJson(_map(json['transaction'])),
    updated: _int(json['updated']) ?? 0,
    rule: json['rule'] is Map ? CategoryRule.fromJson(_map(json['rule'])) : null,
  );

  final Txn transaction;
  final int updated;
  final CategoryRule? rule;
}

// --- living profile, budget plan and what-if planner (Coach C6, C7) ---

/// Something the profile or plan is missing and how to get it: [needsConsent] is a consent template to ask for.
class CoachNeed {
  const CoachNeed({required this.key, required this.reason, this.needsConsent});

  factory CoachNeed.fromJson(Json json) => CoachNeed(
    key: _string(json['key']) ?? '',
    reason: _string(json['reason']) ?? '',
    needsConsent: _string(json['needs_consent']),
  );

  /// "account_data", "income", "net_worth", "liabilities", "goals" or "thirty_day".
  final String key;
  final String reason;
  final String? needsConsent;
}

/// A recurring payment inside a fixed-cost category, or a salary stream, or an EMI.
class ProfileItem {
  const ProfileItem({required this.id, required this.label, required this.amount, this.usualDay});

  factory ProfileItem.fromJson(Json json) => ProfileItem(
    id: _string(json['id']) ?? '',
    label: _string(json['label'] ?? json['lender']) ?? '',
    amount: _string(json['amount']) ?? '0',
    usualDay: _int(json['usual_day']),
  );

  final String id;
  final String label;
  final String amount;
  final int? usualDay;
}

/// A category's monthly amount in the profile: [source] "user_input" when the user's own figure wins.
class ProfileCategory {
  const ProfileCategory({
    required this.category,
    required this.labels,
    required this.amount,
    this.source,
    this.transactions,
    this.items = const [],
  });

  factory ProfileCategory.fromJson(Json json) => ProfileCategory(
    category: _string(json['category']) ?? 'other',
    labels: _labels(json['label']),
    amount: _string(json['amount']) ?? '0',
    source: _string(json['source']),
    transactions: _int(json['transactions']),
    items: _maps(json['items']).map(ProfileItem.fromJson).toList(),
  );

  final String category;
  final Map<String, String> labels;
  final String amount;
  final String? source;
  final int? transactions;
  final List<ProfileItem> items;

  bool get userSet => source == 'user_input';

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// A loan or card from the credit report: what is still owed.
class ProfileLiability {
  const ProfileLiability({
    required this.kind,
    required this.lender,
    required this.outstanding,
    this.accountId,
    this.emi,
  });

  factory ProfileLiability.fromJson(Json json) => ProfileLiability(
    kind: _string(json['kind']) ?? '',
    lender: _string(json['lender']) ?? '',
    accountId: _string(json['account_id']),
    outstanding: _string(json['outstanding']) ?? '0',
    emi: _string(json['emi']),
  );

  final String kind;
  final String lender;
  final String? accountId;
  final String outstanding;
  final String? emi;
}

/// A goal in the profile with the server's required monthly amount and expected finish.
class ProfileGoal {
  const ProfileGoal({
    required this.id,
    required this.name,
    required this.targetAmount,
    this.type,
    this.priority,
    this.status,
    this.targetDate,
    this.currentSavings,
    this.monthlyContribution,
    this.requiredMonthly,
    this.expectedCompletion,
    this.onTrack,
  });

  factory ProfileGoal.fromJson(Json json) => ProfileGoal(
    id: '${json['id']}',
    name: _string(json['name']) ?? '',
    type: _string(json['type']),
    priority: _string(json['priority']),
    status: _string(json['status']),
    targetAmount: _string(json['target_amount']) ?? '0',
    targetDate: _string(json['target_date']),
    currentSavings: _string(json['current_savings']),
    monthlyContribution: _string(json['monthly_contribution']),
    requiredMonthly: _string(json['required_monthly']),
    expectedCompletion: _string(json['expected_completion']),
    onTrack: json['on_track'] as bool?,
  );

  final String id;
  final String name;
  final String? type;
  final String? priority;
  final String? status;
  final String targetAmount;
  final String? targetDate;
  final String? currentSavings;
  final String? monthlyContribution;
  final String? requiredMonthly;
  final String? expectedCompletion;
  final bool? onTrack;
}

/// GET /profile (and PATCH /profile): the living financial profile, each figure with a fact.
class MoneyProfile {
  const MoneyProfile({
    required this.fixed,
    required this.variable,
    required this.salaryStreams,
    required this.emis,
    required this.liabilities,
    required this.goals,
    required this.overrides,
    required this.needs,
    required this.facts,
    this.asOf,
    this.windowMonths,
    this.income,
    this.incomeSource,
    this.fixedTotal,
    this.variableTotal,
    this.freeCash,
    this.liquid,
    this.essentialMonthly,
    this.emergencyMonths,
    this.targetMonths,
    this.targetSource,
    this.targetAmount,
    this.emergencyGap,
    this.monthlyEmis,
    this.totalOutstanding,
    this.goalContributions,
    this.totalAssets,
    this.totalLiabilities,
    this.netWorth,
    this.rulesSource,
    this.rulesLastVerified,
  });

  factory MoneyProfile.fromJson(Json json) {
    final income = _map(json['income']);
    final fixed = _map(json['fixed_costs']);
    final variable = _map(json['variable_spending']);
    final fund = _map(json['emergency_fund']);
    final debts = _map(json['debts']);
    final worth = json['net_worth'] is Map ? _map(json['net_worth']) : null;
    final rules = _map(json['rules']);
    return MoneyProfile(
      asOf: _string(json['as_of']),
      windowMonths: _int(_map(json['window'])['months']),
      income: _string(income['monthly']),
      incomeSource: _string(income['source']),
      salaryStreams: _maps(income['salary_streams']).map(ProfileItem.fromJson).toList(),
      fixedTotal: _string(fixed['monthly_total']),
      fixed: _maps(fixed['by_category']).map(ProfileCategory.fromJson).toList(),
      variableTotal: _string(variable['monthly_total']),
      variable: _maps(variable['by_category']).map(ProfileCategory.fromJson).toList(),
      freeCash: _string(json['free_cash']),
      liquid: _string(fund['liquid']),
      essentialMonthly: _string(fund['essential_monthly']),
      emergencyMonths: _string(fund['months']),
      targetMonths: _string(fund['target_months']),
      targetSource: _string(fund['target_source']),
      targetAmount: _string(fund['target_amount']),
      emergencyGap: _string(fund['gap']),
      monthlyEmis: _string(debts['monthly_emis']),
      emis: _maps(debts['emis']).map(ProfileItem.fromJson).toList(),
      liabilities: _maps(debts['liabilities']).map(ProfileLiability.fromJson).toList(),
      totalOutstanding: _string(debts['total_outstanding']),
      goals: _maps(json['goals']).map(ProfileGoal.fromJson).toList(),
      goalContributions: _string(json['goal_contributions']),
      totalAssets: _string(worth?['total_assets']),
      totalLiabilities: _string(worth?['total_liabilities']),
      netWorth: _string(worth?['net_worth']),
      overrides: {
        for (final MapEntry(:key, :value) in _map(json['overrides']).entries)
          if (value is Map && value['value'] != null) key: '${value['value']}',
      },
      needs: _maps(json['needs']).map(CoachNeed.fromJson).toList(),
      rulesSource: _string(rules['source']),
      rulesLastVerified: _string(rules['last_verified']),
      facts: _facts(json['facts']),
    );
  }

  final String? asOf;
  final int? windowMonths;

  /// Null while FinSaathi doesn't know the income.
  final String? income;

  /// "computed" or "user_input".
  final String? incomeSource;
  final List<ProfileItem> salaryStreams;
  final String? fixedTotal;
  final List<ProfileCategory> fixed;
  final String? variableTotal;
  final List<ProfileCategory> variable;
  final String? freeCash;
  final String? liquid;
  final String? essentialMonthly;

  /// Months of essential spending the bank balance covers, as a decimal string ("1.23").
  final String? emergencyMonths;
  final String? targetMonths;
  final String? targetSource;
  final String? targetAmount;
  final String? emergencyGap;
  final String? monthlyEmis;
  final List<ProfileItem> emis;
  final List<ProfileLiability> liabilities;
  final String? totalOutstanding;
  final List<ProfileGoal> goals;
  final String? goalContributions;
  final String? totalAssets;
  final String? totalLiabilities;
  final String? netWorth;

  /// The user's own figures: income, rent and emergency_fund_target_months, as decimal strings.
  final Map<String, String> overrides;
  final List<CoachNeed> needs;
  final String? rulesSource;
  final String? rulesLastVerified;
  final List<ChatFact> facts;

  bool get hasNetWorth => netWorth != null;
}

/// A change between two profile snapshots, worded by the server in each language.
class ProfileChange {
  const ProfileChange({
    required this.figure,
    required this.text,
    required this.texts,
    this.fromMonth,
    this.toMonth,
    this.delta,
    this.direction,
    this.category,
  });

  factory ProfileChange.fromJson(Json json) => ProfileChange(
    figure: _string(json['figure']) ?? '',
    fromMonth: _string(json['from_month']),
    toMonth: _string(json['to_month']),
    delta: _string(json['delta']),
    direction: _string(json['direction']),
    category: _string(json['category']),
    text: _string(json['text']) ?? '',
    texts: _labels(json['texts']),
  );

  final String figure;
  final String? fromMonth;
  final String? toMonth;
  final String? delta;

  /// "up" or "down".
  final String? direction;
  final String? category;
  final String text;
  final Map<String, String> texts;

  String textIn(String locale) => texts[locale] ?? text;
}

/// A profile snapshot: taken monthly ("monthly"), after an edit ("edit") or after an upload ("import").
class ProfileSnapshot {
  const ProfileSnapshot({
    required this.id,
    required this.month,
    required this.reason,
    this.takenAt,
    this.income,
    this.fixedCosts,
    this.variableSpending,
    this.emergencyMonths,
  });

  factory ProfileSnapshot.fromJson(Json json) {
    final figures = _map(json['figures']);
    return ProfileSnapshot(
      id: '${json['id']}',
      month: _string(json['month']) ?? '',
      reason: _string(json['reason']) ?? '',
      takenAt: _time(json['taken_at']),
      income: _string(figures['income']),
      fixedCosts: _string(json['fixed_costs']),
      variableSpending: _string(json['variable_spending']),
      emergencyMonths: _string(figures['emergency_fund_months']),
    );
  }

  final String id;

  /// YYYY-MM.
  final String month;
  final String reason;
  final DateTime? takenAt;
  final String? income;
  final String? fixedCosts;
  final String? variableSpending;
  final String? emergencyMonths;
}

/// GET /profile/history: the snapshots and what changed between them.
class ProfileHistory {
  const ProfileHistory({required this.snapshots, required this.changes, required this.facts});

  factory ProfileHistory.fromJson(Json json) => ProfileHistory(
    snapshots: _maps(json['snapshots']).map(ProfileSnapshot.fromJson).toList(),
    changes: _maps(json['changes']).map(ProfileChange.fromJson).toList(),
    facts: _facts(json['facts']),
  );

  final List<ProfileSnapshot> snapshots;
  final List<ProfileChange> changes;
  final List<ChatFact> facts;
}

/// One category of the budget plan; [amount] is null for a category with spending but no plan yet.
class BudgetLine {
  const BudgetLine({required this.category, required this.labels, this.amount, this.average, this.source});

  factory BudgetLine.fromJson(Json json) => BudgetLine(
    category: _string(json['category']) ?? 'other',
    labels: _labels(json['label']),
    amount: _string(json['amount']),
    average: _string(json['average']),
    source: _string(json['source']),
  );

  final String category;
  final Map<String, String> labels;
  final String? amount;
  final String? average;
  final String? source;

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// A server warning on the plan, e.g. code "plan_over_income" with its amount in the fact [factKey].
class BudgetWarning {
  const BudgetWarning({required this.code, required this.text, this.factKey});

  factory BudgetWarning.fromJson(Json json) => BudgetWarning(
    code: _string(json['code']) ?? '',
    text: _string(json['text']) ?? '',
    factKey: _string(json['fact_key']),
  );

  final String code;
  final String text;
  final String? factKey;
}

/// GET /budget and PUT /budget: the monthly plan per category, checked by the server against income, fixed costs
/// and goal contributions.
class BudgetPlan {
  const BudgetPlan({
    required this.categories,
    required this.unplanned,
    required this.warnings,
    required this.needs,
    required this.facts,
    this.asOf,
    this.source,
    this.total,
    this.income,
    this.fixed,
    this.plan,
    this.goalContributions,
    this.leftOver,
    this.fits,
    this.rulesSource,
    this.rulesLastVerified,
  });

  factory BudgetPlan.fromJson(Json json) {
    final check = _map(json['check']);
    final rules = _map(json['rules']);
    return BudgetPlan(
      asOf: _string(json['as_of']),
      source: _string(json['source']),
      categories: _maps(json['categories']).map(BudgetLine.fromJson).toList(),
      unplanned: _maps(json['unplanned']).map(BudgetLine.fromJson).toList(),
      total: _string(json['total']),
      income: _string(check['income']),
      fixed: _string(check['fixed']),
      plan: _string(check['plan']),
      goalContributions: _string(check['goal_contributions']),
      leftOver: _string(check['left_over']),
      fits: check['fits'] as bool?,
      warnings: _maps(json['warnings']).map(BudgetWarning.fromJson).toList(),
      needs: _maps(json['needs']).map(CoachNeed.fromJson).toList(),
      rulesSource: _string(rules['source']),
      rulesLastVerified: _string(rules['last_verified']),
      facts: _facts(json['facts']),
    );
  }

  final String? asOf;

  /// "seed" (from the 3-month averages) or "user".
  final String? source;
  final List<BudgetLine> categories;
  final List<BudgetLine> unplanned;
  final String? total;
  final String? income;
  final String? fixed;
  final String? plan;
  final String? goalContributions;
  final String? leftOver;
  final bool? fits;
  final List<BudgetWarning> warnings;
  final List<CoachNeed> needs;
  final String? rulesSource;
  final String? rulesLastVerified;
  final List<ChatFact> facts;

  ChatFact? fact(String? key) => facts.where((fact) => fact.key == key).firstOrNull;
}

/// One change to model (POST /plan/simulate): [type] is category_change, fixed_cost_change, income_change, one_off,
/// contribution_change or pause_subscription, and [params] its parameters exactly as the API takes them (amounts
/// and percentages as decimal strings, months as YYYY-MM). The server does all the maths.
class PlanScenario {
  const PlanScenario(this.type, [this.params = const {}]);

  factory PlanScenario.fromJson(Json json) => PlanScenario(_string(json['type']) ?? '', {
    for (final MapEntry(:key, :value) in json.entries)
      if (key != 'type' && value != null) key: '$value',
  });

  final String type;
  final Map<String, String> params;

  String? operator [](String key) => params[key];

  Json toJson() => {'type': type, ...params};
}

/// A figure without and with the changes, and the difference, as the server worked them out.
class PlanCompare {
  const PlanCompare({this.baseline, this.scenario, this.delta});

  factory PlanCompare.fromJson(Object? value) {
    final json = _map(value);
    return PlanCompare(
      baseline: _string(json['baseline']),
      scenario: _string(json['scenario']),
      delta: _string(json['delta']),
    );
  }

  final String? baseline;
  final String? scenario;
  final String? delta;
}

/// The month-by-month summary of a simulation.
class PlanSummary {
  const PlanSummary({
    required this.freeCashFirstMonth,
    required this.freeCashChangeMonth,
    required this.emergencyMonthsNow,
    required this.emergencyMonthsEnd,
    required this.liquidEnd,
    this.firstMonth,
    this.lastMonth,
    this.changeMonth,
  });

  factory PlanSummary.fromJson(Json json) => PlanSummary(
    firstMonth: _string(json['first_month']),
    lastMonth: _string(json['last_month']),
    changeMonth: _string(json['change_month']),
    freeCashFirstMonth: PlanCompare.fromJson(json['free_cash_first_month']),
    freeCashChangeMonth: PlanCompare.fromJson(json['free_cash_change_month']),
    emergencyMonthsNow: PlanCompare.fromJson(json['emergency_months_now']),
    emergencyMonthsEnd: PlanCompare.fromJson(json['emergency_months_end']),
    liquidEnd: PlanCompare.fromJson(json['liquid_end']),
  );

  final String? firstMonth;
  final String? lastMonth;

  /// The first month the changes touch.
  final String? changeMonth;
  final PlanCompare freeCashFirstMonth;
  final PlanCompare freeCashChangeMonth;
  final PlanCompare emergencyMonthsNow;
  final PlanCompare emergencyMonthsEnd;
  final PlanCompare liquidEnd;
}

/// When a goal is reached under one projection; [expectedCompletion] null when not within the horizon.
class GoalOutcome {
  const GoalOutcome({this.months, this.expectedCompletion, this.onTrack, this.monthlyAtEnd});

  factory GoalOutcome.fromJson(Object? value) {
    final json = _map(value);
    return GoalOutcome(
      months: _int(json['months']),
      expectedCompletion: _string(json['expected_completion']),
      onTrack: json['on_track'] as bool?,
      monthlyAtEnd: _string(json['monthly_at_end']),
    );
  }

  final int? months;
  final String? expectedCompletion;
  final bool? onTrack;
  final String? monthlyAtEnd;
}

/// A goal without and with the changes: its finish date and how many months it moves ([deltaMonths]).
class PlanGoalResult {
  const PlanGoalResult({
    required this.goalId,
    required this.name,
    required this.baseline,
    required this.scenario,
    this.type,
    this.targetAmount,
    this.targetDate,
    this.contribution,
    this.requiredMonthly,
    this.deltaMonths,
  });

  factory PlanGoalResult.fromJson(Json json) => PlanGoalResult(
    goalId: _string(json['goal_id']) ?? '',
    name: _string(json['name']) ?? '',
    type: _string(json['type']),
    targetAmount: _string(json['target_amount']),
    targetDate: _string(json['target_date']),
    contribution: _string(json['contribution']),
    requiredMonthly: _string(json['required_monthly']),
    baseline: GoalOutcome.fromJson(json['baseline']),
    scenario: GoalOutcome.fromJson(json['scenario']),
    deltaMonths: _int(json['delta_months']),
  );

  final String goalId;
  final String name;
  final String? type;
  final String? targetAmount;
  final String? targetDate;
  final String? contribution;
  final String? requiredMonthly;
  final GoalOutcome baseline;
  final GoalOutcome scenario;

  /// Positive: later; negative: sooner.
  final int? deltaMonths;
}

/// The money the bank balance runs short by within the next 30 days.
class PlanShortfall {
  const PlanShortfall({required this.amount, this.short, this.firstDate, this.lowestDate, this.lowestBalance});

  factory PlanShortfall.fromJson(Json json) => PlanShortfall(
    amount: _string(json['amount']) ?? '0',
    short: json['short'] is bool ? json['short'] as bool : null,
    firstDate: _string(json['first_date']),
    lowestDate: _string(json['lowest_date']),
    lowestBalance: _string(json['lowest_balance']),
  );

  final String amount;

  /// The server's flag; older servers leave it out, and then an amount above 0 decides.
  final bool? short;
  final String? firstDate;
  final String? lowestDate;
  final String? lowestBalance;

  /// Whether the balance actually goes short (never "short by ₹0").
  bool get isShort => short ?? ((double.tryParse(amount) ?? 0) > 0);
}

/// The 30-day day-by-day view's shortfalls without and with the changes.
class PlanThirtyDay {
  const PlanThirtyDay({this.from, this.to, this.maskedNumber, this.baselineShortfall, this.scenarioShortfall});

  factory PlanThirtyDay.fromJson(Json json) {
    PlanShortfall? shortfall(Object? side) {
      final value = _map(side)['shortfall'];
      return value is Map ? PlanShortfall.fromJson(_map(value)) : null;
    }

    return PlanThirtyDay(
      from: _string(json['from']),
      to: _string(json['to']),
      maskedNumber: _string(_map(json['account'])['masked_number']),
      baselineShortfall: shortfall(json['baseline']),
      scenarioShortfall: shortfall(json['scenario']),
    );
  }

  final String? from;
  final String? to;
  final String? maskedNumber;
  final PlanShortfall? baselineShortfall;
  final PlanShortfall? scenarioShortfall;
}

/// The server's "this is modelling, not advice" wording in each language.
Map<String, String> _disclosure(Object? value) => _labels(value);

/// POST /plan/simulate: baseline against the combined changes. Always labelled modelling, never advice.
class PlanSimulation {
  const PlanSimulation({
    required this.scenarios,
    required this.summary,
    required this.goals,
    required this.disclosure,
    required this.needs,
    required this.facts,
    this.asOf,
    this.label,
    this.horizonMonths,
    this.allocateTo,
    this.thirtyDay,
  });

  factory PlanSimulation.fromJson(Json json) => PlanSimulation(
    asOf: _string(json['as_of']),
    label: _string(json['label']),
    disclosure: _disclosure(json['disclosure']),
    horizonMonths: _int(json['horizon_months']),
    scenarios: _maps(json['scenarios']).map(PlanScenario.fromJson).toList(),
    allocateTo: _string(json['allocate_to']),
    summary: PlanSummary.fromJson(_map(json['summary'])),
    goals: _maps(json['goals']).map(PlanGoalResult.fromJson).toList(),
    thirtyDay: json['thirty_day'] is Map ? PlanThirtyDay.fromJson(_map(json['thirty_day'])) : null,
    needs: _maps(json['needs']).map(CoachNeed.fromJson).toList(),
    facts: _facts(json['facts']),
  );

  final String? asOf;

  /// "modelling".
  final String? label;
  final Map<String, String> disclosure;
  final int? horizonMonths;
  final List<PlanScenario> scenarios;
  final String? allocateTo;
  final PlanSummary summary;
  final List<PlanGoalResult> goals;
  final PlanThirtyDay? thirtyDay;
  final List<CoachNeed> needs;
  final List<ChatFact> facts;
}

/// A named set of changes the user kept (POST/GET /plan/scenarios).
class SavedScenario {
  const SavedScenario({required this.id, required this.name, required this.scenarios, this.allocateTo, this.createdAt});

  factory SavedScenario.fromJson(Json json) => SavedScenario(
    id: '${json['id']}',
    name: _string(json['name']) ?? '',
    scenarios: _maps(json['scenarios']).map(PlanScenario.fromJson).toList(),
    allocateTo: _string(json['allocate_to']),
    createdAt: _time(json['created_at']),
  );

  final String id;
  final String name;
  final List<PlanScenario> scenarios;
  final String? allocateTo;
  final DateTime? createdAt;
}

/// One modelled category cut of the on-track planner, within the cap from config.
class PlanCut {
  const PlanCut({
    required this.category,
    required this.labels,
    required this.pct,
    this.before,
    this.after,
    this.saving,
    this.capPct,
  });

  factory PlanCut.fromJson(Json json) => PlanCut(
    category: _string(json['category']) ?? '',
    labels: _labels(json['label']),
    pct: _string(json['pct']) ?? '0',
    before: _string(json['before']),
    after: _string(json['after']),
    saving: _string(json['saving']),
    capPct: _string(json['cap_pct']),
  );

  final String category;
  final Map<String, String> labels;
  final String pct;
  final String? before;
  final String? after;
  final String? saving;
  final String? capPct;

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// POST /plan/goals/{id}/on-track: the cheapest category cuts that bring a goal back on track. Modelling, not
/// advice.
class OnTrackPlan {
  const OnTrackPlan({
    required this.goalId,
    required this.goalName,
    required this.cuts,
    required this.scenarios,
    required this.disclosure,
    required this.facts,
    this.label,
    this.targetDate,
    this.requiredMonthly,
    this.neededExtra,
    this.alreadyOnTrack = false,
    this.possible = false,
    this.totalSaving,
    this.allocateTo,
    this.result,
  });

  factory OnTrackPlan.fromJson(Json json) {
    final goal = _map(json['goal']);
    return OnTrackPlan(
      label: _string(json['label']),
      disclosure: _disclosure(json['disclosure']),
      goalId: _string(goal['id']) ?? '',
      goalName: _string(goal['name']) ?? '',
      targetDate: _string(goal['target_date']),
      requiredMonthly: _string(json['required_monthly']),
      neededExtra: _string(json['needed_extra']),
      alreadyOnTrack: json['already_on_track'] as bool? ?? false,
      possible: json['possible'] as bool? ?? false,
      cuts: _maps(json['cuts']).map(PlanCut.fromJson).toList(),
      totalSaving: _string(json['total_saving']),
      scenarios: _maps(json['scenarios']).map(PlanScenario.fromJson).toList(),
      allocateTo: _string(json['allocate_to']),
      result: json['goal_result'] is Map ? PlanGoalResult.fromJson(_map(json['goal_result'])) : null,
      facts: _facts(json['facts']),
    );
  }

  final String? label;
  final Map<String, String> disclosure;
  final String goalId;
  final String goalName;
  final String? targetDate;
  final String? requiredMonthly;
  final String? neededExtra;
  final bool alreadyOnTrack;

  /// False when even the capped cuts don't fully close the gap.
  final bool possible;
  final List<PlanCut> cuts;
  final String? totalSaving;
  final List<PlanScenario> scenarios;
  final String? allocateTo;
  final PlanGoalResult? result;
  final List<ChatFact> facts;
}

/// A goal on the chat's scenario card: the finish date without and with the change.
class ScenarioGoalLine {
  const ScenarioGoalLine({
    required this.goalId,
    required this.name,
    this.targetDate,
    this.baselineCompletion,
    this.scenarioCompletion,
    this.deltaMonths,
  });

  factory ScenarioGoalLine.fromJson(Json json) => ScenarioGoalLine(
    goalId: _string(json['goal_id']) ?? '',
    name: _string(json['name']) ?? '',
    targetDate: _string(json['target_date']),
    baselineCompletion: _string(json['baseline_completion']),
    scenarioCompletion: _string(json['scenario_completion']),
    deltaMonths: _int(json['delta_months']),
  );

  final String goalId;
  final String name;
  final String? targetDate;
  final String? baselineCompletion;
  final String? scenarioCompletion;
  final int? deltaMonths;
}

/// The chat card of type "scenario": the change modelled, free cash and each goal's date. Modelling, not advice.
class ScenarioChatCard {
  const ScenarioChatCard({
    required this.scenarios,
    required this.summary,
    required this.goals,
    required this.disclosure,
    this.label,
  });

  factory ScenarioChatCard.fromJson(Json json) => ScenarioChatCard(
    label: _string(json['label']),
    disclosure: _disclosure(json['disclosure']),
    scenarios: _maps(json['scenarios']).map(PlanScenario.fromJson).toList(),
    summary: PlanSummary.fromJson(_map(json['summary'])),
    goals: _maps(json['goals']).map(ScenarioGoalLine.fromJson).toList(),
  );

  final String? label;
  final Map<String, String> disclosure;
  final List<PlanScenario> scenarios;
  final PlanSummary summary;
  final List<ScenarioGoalLine> goals;
}

// --- monthly review (Coach C9) ---

/// A month that can be reviewed, with its name in each language.
class ReviewMonth {
  const ReviewMonth({required this.month, required this.labels});

  factory ReviewMonth.fromJson(Json json) =>
      ReviewMonth(month: _string(json['month']) ?? '', labels: _labels(json['label']));

  /// YYYY-MM.
  final String month;
  final Map<String, String> labels;
}

/// GET /reviews: the months that ended with account data, newest first, or what is missing.
class ReviewList {
  const ReviewList({required this.months, required this.needs, this.asOf});

  factory ReviewList.fromJson(Json json) => ReviewList(
    asOf: _string(json['as_of']),
    months: _maps(json['months']).map(ReviewMonth.fromJson).toList(),
    needs: _maps(json['needs']).map(CoachNeed.fromJson).toList(),
  );

  final String? asOf;
  final List<ReviewMonth> months;
  final List<CoachNeed> needs;
}

/// A category's spending against its plan; [status] is "over", "under" or "on_plan".
class ReviewCategory {
  const ReviewCategory({
    required this.category,
    required this.labels,
    required this.spent,
    required this.status,
    this.plan,
    this.difference,
  });

  factory ReviewCategory.fromJson(Json json) => ReviewCategory(
    category: _string(json['category']) ?? 'other',
    labels: _labels(json['label']),
    spent: _string(json['spent']) ?? '0',
    plan: _string(json['plan']),
    difference: _string(json['difference']),
    status: _string(json['status']) ?? 'on_plan',
  );

  final String category;
  final Map<String, String> labels;
  final String spent;
  final String? plan;
  final String? difference;
  final String status;

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// One of the top changes on last month; [direction] is "up" or "down".
class ReviewChange {
  const ReviewChange({
    required this.category,
    required this.labels,
    required this.now,
    required this.then,
    required this.delta,
    required this.direction,
  });

  factory ReviewChange.fromJson(Json json) => ReviewChange(
    category: _string(json['category']) ?? 'other',
    labels: _labels(json['label']),
    now: _string(json['now']) ?? '0',
    then: _string(json['then']) ?? '0',
    delta: _string(json['delta']) ?? '0',
    direction: _string(json['direction']) ?? 'up',
  );

  final String category;
  final Map<String, String> labels;
  final String now;
  final String then;
  final String delta;
  final String direction;

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// A goal at the end of the month, and how many months the month moved its finish date ([monthDeltaMonths]).
class ReviewGoal {
  const ReviewGoal({
    required this.id,
    required this.name,
    this.type,
    this.targetAmount,
    this.currentSavings,
    this.targetDate,
    this.progressPct,
    this.remaining,
    this.expectedCompletion,
    this.onTrack,
    this.monthDeltaMonths,
  });

  factory ReviewGoal.fromJson(Json json) => ReviewGoal(
    id: _string(json['id']) ?? '',
    name: _string(json['name']) ?? '',
    type: _string(json['type']),
    targetAmount: _string(json['target_amount']),
    currentSavings: _string(json['current_savings']),
    targetDate: _string(json['target_date']),
    progressPct: _int(json['progress_pct']),
    remaining: _string(json['remaining']),
    expectedCompletion: _string(json['expected_completion']),
    onTrack: json['on_track'] as bool?,
    monthDeltaMonths: _int(json['month_delta_months']),
  );

  final String id;
  final String name;
  final String? type;
  final String? targetAmount;
  final String? currentSavings;
  final String? targetDate;
  final int? progressPct;
  final String? remaining;
  final String? expectedCompletion;
  final bool? onTrack;
  final int? monthDeltaMonths;
}

/// Months of essential spending the bank balance covers, against the target.
class ReviewEmergencyFund {
  const ReviewEmergencyFund({this.months, this.targetMonths, this.liquid, this.essentialMonthly});

  factory ReviewEmergencyFund.fromJson(Json json) => ReviewEmergencyFund(
    months: _string(json['months']),
    targetMonths: _string(json['target_months']),
    liquid: _string(json['liquid']),
    essentialMonthly: _string(json['essential_monthly']),
  );

  final String? months;
  final String? targetMonths;
  final String? liquid;
  final String? essentialMonthly;
}

/// The financial health score and its change on last month, as the server worked them out.
class ReviewHealth {
  const ReviewHealth({required this.score, required this.max, this.band, this.previousScore, this.change});

  factory ReviewHealth.fromJson(Json json) => ReviewHealth(
    score: _int(json['score']) ?? 0,
    max: _int(json['max']) ?? 100,
    band: _string(json['band']),
    previousScore: _int(json['previous_score']),
    change: _int(json['change']),
  );

  final int score;
  final int max;
  final String? band;
  final int? previousScore;
  final int? change;
}

/// A category that came in under plan, by [under].
class ReviewWin {
  const ReviewWin({required this.category, required this.labels, required this.under});

  factory ReviewWin.fromJson(Json json) => ReviewWin(
    category: _string(json['category']) ?? 'other',
    labels: _labels(json['label']),
    under: _string(json['under']) ?? '0',
  );

  final String category;
  final Map<String, String> labels;
  final String under;

  String nameIn(String locale) => categoryName(category, labels, locale);
}

/// The one scenario to try next month: its name, what it frees a month, how it moves goals, and the planner
/// parameters ([route] "plan" with [params]) to open it with.
class ReviewScenario {
  const ReviewScenario({
    required this.labels,
    required this.label,
    required this.goals,
    required this.params,
    this.saving,
    this.route,
  });

  factory ReviewScenario.fromJson(Json json) => ReviewScenario(
    label: _string(json['label']) ?? '',
    labels: _labels(json['labels']),
    saving: _string(json['saving']),
    route: _string(json['route']),
    params: _map(json['params']),
    goals: _maps(json['goals']).map(ScenarioGoalLine.fromJson).toList(),
  );

  final String label;
  final Map<String, String> labels;
  final String? saving;
  final String? route;
  final Json params;
  final List<ScenarioGoalLine> goals;

  String nameIn(String locale) => labels[locale] ?? label;
}

/// The review read aloud: the server's text in each language (an LLM rephrasing checked by the number guard, or
/// the template).
class ReviewNarration {
  const ReviewNarration({required this.text, required this.texts, this.language});

  factory ReviewNarration.fromJson(Json json) => ReviewNarration(
    language: _string(json['language']),
    text: _string(json['text']) ?? '',
    texts: _labels(json['texts']),
  );

  final String? language;
  final String text;
  final Map<String, String> texts;

  String textIn(String locale) => texts[locale] ?? text;
}

/// GET /reviews/{yyyy-mm}: the month composed from server facts, with a fact for every number. Educates and models;
/// never advice.
class MonthlyReview {
  const MonthlyReview({
    required this.month,
    required this.labels,
    required this.categories,
    required this.changes,
    required this.subscriptionsAdded,
    required this.subscriptionsChanged,
    required this.subscriptionsUnused,
    required this.goals,
    required this.wins,
    required this.disclosure,
    required this.facts,
    required this.narration,
    this.asOf,
    this.income,
    this.spending,
    this.savings,
    this.plannedSpent,
    this.plannedTotal,
    this.previousMonth,
    this.hasSubscriptionData = false,
    this.emergencyFund,
    this.health,
    this.scenario,
    this.rulesSource,
    this.rulesVerified,
  });

  factory MonthlyReview.fromJson(Json json) {
    final summary = _map(json['summary']);
    final planned = _map(json['planned']);
    final changes = _map(json['changes']);
    final subscriptions = _map(json['subscriptions']);
    final rules = _map(json['rules']);
    List<Subscription> subs(String key) => _maps(subscriptions[key]).map(Subscription.fromJson).toList();
    return MonthlyReview(
      month: _string(json['month']) ?? '',
      labels: _labels(json['label']),
      asOf: _string(json['as_of']),
      income: _string(summary['income']),
      spending: _string(summary['spending']),
      savings: _string(summary['savings']),
      categories: _maps(json['categories']).map(ReviewCategory.fromJson).toList(),
      plannedSpent: _string(planned['spent']),
      plannedTotal: _string(planned['plan']),
      previousMonth: _string(changes['previous_month']),
      changes: _maps(changes['items']).map(ReviewChange.fromJson).toList(),
      hasSubscriptionData: subscriptions['has_data'] as bool? ?? false,
      subscriptionsAdded: subs('added'),
      subscriptionsChanged: subs('price_changed'),
      subscriptionsUnused: subs('unused'),
      goals: _maps(json['goals']).map(ReviewGoal.fromJson).toList(),
      emergencyFund: json['emergency_fund'] is Map ? ReviewEmergencyFund.fromJson(_map(json['emergency_fund'])) : null,
      health: json['health'] is Map ? ReviewHealth.fromJson(_map(json['health'])) : null,
      wins: _maps(json['wins']).map(ReviewWin.fromJson).toList(),
      scenario: json['suggested_scenario'] is Map ? ReviewScenario.fromJson(_map(json['suggested_scenario'])) : null,
      disclosure: _disclosure(json['disclosure']),
      rulesSource: _string(rules['source']),
      rulesVerified: _string(rules['last_verified']),
      facts: _facts(json['facts']),
      narration: ReviewNarration.fromJson(_map(json['narration'])),
    );
  }

  /// YYYY-MM.
  final String month;
  final Map<String, String> labels;
  final String? asOf;
  final String? income;
  final String? spending;
  final String? savings;
  final List<ReviewCategory> categories;
  final String? plannedSpent;
  final String? plannedTotal;
  final String? previousMonth;
  final List<ReviewChange> changes;
  final bool hasSubscriptionData;
  final List<Subscription> subscriptionsAdded;
  final List<Subscription> subscriptionsChanged;
  final List<Subscription> subscriptionsUnused;
  final List<ReviewGoal> goals;
  final ReviewEmergencyFund? emergencyFund;
  final ReviewHealth? health;
  final List<ReviewWin> wins;
  final ReviewScenario? scenario;
  final Map<String, String> disclosure;
  final String? rulesSource;
  final String? rulesVerified;
  final List<ChatFact> facts;
  final ReviewNarration narration;

  String labelIn(String locale) => labels[locale] ?? labels['en'] ?? month;

  /// The facts behind one section, by key ([keys] exact, or starting with one of [prefixes]).
  List<ChatFact> factsFor({Set<String> keys = const {}, List<String> prefixes = const []}) => [
    for (final fact in facts)
      if (keys.contains(fact.key) || prefixes.any(fact.key.startsWith)) fact,
  ];
}
