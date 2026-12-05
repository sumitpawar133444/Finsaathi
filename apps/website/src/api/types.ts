// The Saathi 2.0 API's JSON, as sent (services/saathi_api). Amounts are decimal strings; never compute on them.

export interface Evidence {
  source: string;
  source_ref: string;
  observed_at: string | null;
}

export interface Me {
  id: string;
  name: string;
  phone: string;
  language: 'en' | 'hi' | 'mr' | 'hinglish';
  city: string | null;
  pay_now_cap: string | null;
}

export interface AuthResult {
  access_token: string;
  refresh_token: string | null;
  token_type: 'bearer';
  expires_in: number;
  user: Me;
  needs_profile: boolean;
}

// --- the public demo (a synthetic family, no sign-up) -----------------------------------------------------------

export interface DemoAvailability {
  enabled: boolean;
}

/** The Account Aggregator sandbox's own test login for one demo person. */
export interface DemoAaSandbox {
  provider: string;
  mobile: string;
  fip: string;
  fip_id: string;
  otp: string;
}

export interface DemoPerson {
  key: string;
  name: string;
  role: string;
  is_you: boolean;
  aa_sandbox: DemoAaSandbox | null;
}

export interface DemoView {
  workspace: string;
  expires_at: string;
  aa_mode: 'sandbox' | 'synthetic';
  aa_label: string;
  /** The `key` of the person this session acts as. */
  you: string;
  people: DemoPerson[];
}

/** POST /demo/start and /demo/switch: a sign-in like POST /auth/otp/verify, plus the demo. */
export interface DemoSession extends AuthResult {
  demo: DemoView;
}

// --- signals ---------------------------------------------------------------------------------------------------

export interface ReadinessComponent {
  points: string;
  max: number;
  measure?: Record<string, unknown>;
}

export interface ReadinessFix {
  key: string;
  text: string;
  estimated_gain: string;
  amount_text?: string;
  suggested_top_up_text?: string;
}

export interface Readiness {
  score: number;
  components: Record<string, ReadinessComponent | string>;
  fixes: ReadinessFix[];
  computed_at: string | null;
}

export interface CashflowFlow {
  label: string;
  category: string | null;
  amount: string;
}

export interface CashflowDay {
  date: string;
  /** Expected balance that day, before any EMI due that day. */
  balance: string;
  emis: CashflowFlow[];
  credits: CashflowFlow[];
}

export interface AccountCashflow {
  account_id: string;
  account_label: string;
  masked_number: string;
  as_of: string;
  daily_spend: string;
  days: CashflowDay[];
  source: string;
  facts: AlertFact[];
}

export interface Cashflow {
  horizon_days: number;
  accounts: AccountCashflow[];
}

export interface AlertFact extends Evidence {
  key: string;
  label?: string;
  value: unknown;
  text?: string;
}

export interface AlertSuggestion {
  kind: string;
  text: string;
  amount?: string | null;
  /** The same suggestion in each language (subscription alerts). */
  texts?: Partial<Record<'en' | 'hi' | 'mr', string>>;
  /** `feedback` suggestions: the answer to send to PATCH /subscriptions/{id}. */
  answer?: SubscriptionFeedback;
  /** `open` suggestions (Coach C8, C9): the screen and its params, e.g. `plan` with `scenarios` and `allocate_to`. */
  route?: string;
  params?: Record<string, unknown> | null;
}

export interface SaathiAlert {
  id: string;
  type: string;
  severity: 'high' | 'medium' | 'low' | string;
  title: string;
  body: string;
  status: string;
  due_at: string | null;
  created_at: string | null;
  data: {
    facts?: AlertFact[];
    suggestions?: AlertSuggestion[];
    kind?: string;
    portal?: string;
    /** The title and body in each language (subscription alerts). */
    text?: Partial<Record<'en' | 'hi' | 'mr', { title: string; body: string }>>;
    [key: string]: unknown;
  };
}

// --- consents --------------------------------------------------------------------------------------------------

export interface ConsentTemplate {
  name: string;
  title: string;
  purpose_text: string;
  purpose_code: string;
  fi_types: string[];
  data_range_months: number;
  fetch_type: string;
  consent_validity: string;
  data_life: string;
  used_by: string[];
}

export type ConsentStatus = 'PENDING' | 'ACTIVE' | 'PAUSED' | 'REVOKED' | 'EXPIRED' | 'REJECTED' | string;

export interface Consent {
  id: string;
  template: string | null;
  title: string | null;
  purpose_text: string | null;
  status: ConsentStatus;
  fi_types: string[];
  expires_at: string | null;
  created_at: string | null;
  used_by: string[];
  data_held: Record<string, number>;
}

export interface ConsentCreated {
  consent: Consent;
  redirect_url: string;
}

export interface ConsentRevoked {
  consent: Consent;
  deleted: Record<string, number>;
  provider_notified: boolean | null;
  provider_error: string | null;
}

// --- Family Circle ---------------------------------------------------------------------------------------------

/** Scopes an owner can grant (spec §6.3). `move_owner_money` is deliberately absent: it can never be granted. */
export const GRANTABLE_SCOPES = ['view_policy', 'raise_claim', 'track_case', 'view_accounts'] as const;

export interface ScopeGrant {
  scope: string;
  granted_at?: string | null;
  expires_at: string | null;
}

export interface FamilyMember {
  id: string;
  user_id: string;
  name: string | null;
  relation: string;
  owner_alias: string | null;
  status: 'active' | 'invited' | 'revoked' | string;
  scopes: ScopeGrant[];
  owner?: { user_id: string; name: string };
}

export interface FamilyOverview {
  my_circle: { id: string; members: FamilyMember[] } | null;
  member_of: FamilyMember[];
}

export interface InviteResult {
  invite_id: string;
  status: string;
  requested_scopes: string[];
}

// --- cases -----------------------------------------------------------------------------------------------------

export interface CaseFact extends Evidence {
  id: string;
  key: string;
  value: { amount?: string; text?: string; [key: string]: unknown };
}

export interface Guardrail {
  rule: string;
  passed: boolean;
  detail: string;
  blocking?: boolean;
}

export interface CaseOption {
  id: string;
  label: string;
  score: string;
  key: string | null;
  summary: string | null;
  feasible: boolean;
  recommended: boolean;
  scores: Record<string, string>;
  metrics?: { extra_cost?: string; risk?: string; time_to_funds_days?: number; effort_steps?: number };
  writes?: string[];
  guardrails: Guardrail[];
  data?: Record<string, unknown>;
  flags?: string[];
  evidence_refs: string[];
}

export interface CasePlan {
  estimate?: string | null;
  cashless_approved?: string | null;
  pay_now?: string | null;
  gap?: string | null;
  recommended?: string | null;
  recommended_option_id?: string | null;
  less_borrowed?: string | null;
}

export interface TimelineEntry {
  type: string;
  title: string;
  detail: string | null;
  at: string | null;
}

export interface CaseView {
  id: string;
  /** What the family reads out to the hospital desk or insurer helpline (hospital-bill cases only). */
  reference?: string;
  playbook: string;
  status: string;
  summary: string | null;
  raised_by: { user_id: string; name: string } | null;
  acting_for: { user_id: string; label: string } | null;
  plan: CasePlan;
  facts: CaseFact[];
  options: CaseOption[];
  timeline: TimelineEntry[];
}

export interface CaseDocument {
  id: string;
  title: string;
  doc_type: string;
}

export interface PreauthStatus {
  found: boolean;
  status?: 'approved' | 'final_bill_submitted' | 'settled' | string;
  label?: string;
  approved_amount?: string | null;
  final_bill?: string | null;
  deducted_amount?: string | null;
  evidence?: Evidence;
}

// --- recover ---------------------------------------------------------------------------------------------------

export interface AppealGround {
  key: string;
  title: string;
  supported_by: string[];
}

export interface Citation {
  n: number;
  fact_id: string;
  key: string;
}

export interface Appeal {
  id: string;
  case_id: string;
  status: 'draft' | 'sent' | 'escalation_due' | 'resolved' | string;
  stage: 'insurer' | 'bima_bharosa' | 'ombudsman' | string;
  stage_title: string;
  deducted_amount: string;
  reason: string | null;
  clause_refs: string[];
  grounds: AppealGround[];
  draft_rendered: string | null;
  citations: Citation[];
  drafted_by: string | null;
  grievance_ref: string | null;
  next_action_at: string | null;
  acting_for_user_id: string | null;
  facts: CaseFact[];
}

export interface MoneyOwed {
  id: string;
  kind: string;
  amount: string;
  payee: string | null;
  txn_ref: string;
  txn_date: string;
  tat_deadline: string;
  status: 'open' | 'disputed' | 'resolved' | string;
  compensation_due: string;
  resolved_on: string | null;
  case_id: string | null;
  overdue: boolean;
  rule: { key: string; tat_days: number; compensation_per_day: string; source: string } | null;
  evidence: Evidence;
}

// --- fraud shield and Scam SOS ---------------------------------------------------------------------------------

export interface FraudFlag {
  code: string;
  text: string;
}

export interface SuspiciousPayment {
  txn_ref: string;
  amount: string;
  payee: string;
  at: string | null;
  from_account: string | null;
  flags: FraudFlag[];
}

export interface SuspiciousRequest {
  request_ref: string;
  amount: string;
  from_handle: string;
  note: string | null;
  at: string | null;
  flags: FraudFlag[];
}

export interface FraudScan {
  payments: SuspiciousPayment[];
  collect_requests: SuspiciousRequest[];
  flagged_total: string;
}

export interface BlockOutcome {
  channel: 'upi' | 'card' | string;
  /** Only "blocked" with a bank reference may be shown as blocked. */
  state: 'blocked' | 'requested' | 'not_blocked' | string;
  text?: string;
  reference: string | null;
  steps: string[];
}

export interface BankBlock {
  fip_name: string;
  masked_number: string;
  outcomes: BlockOutcome[];
}

export interface ScamSosResult {
  case: CaseView;
  blocks: BankBlock[];
  blocked_anything: boolean;
  general_steps: string[];
  helpline: { number: string; name: string; portal: string; file_within_hours: number };
  report_summary: string;
  dispute: { text: string } | null;
}

// --- strict approvals (G4): the Key Fact Statement, a spoken confirmation, then a passkey ---------------------

export type ApprovalKind = 'money_sos' | 'scam_sos' | 'money_owed' | 'appeal';

export type ApprovalStatus =
  | 'awaiting_kfs'
  | 'awaiting_spoken'
  | 'awaiting_signature'
  | 'approved'
  | 'executed'
  | 'cancelled'
  | 'expired';

/** A loan's Key Fact Statement exactly as the server worked it out; money values are decimal strings. */
export interface KeyFactStatement {
  product: string;
  principal: string;
  annual_rate_pct: string;
  months: number | string;
  emi: string;
  total_interest: string;
  processing_fee: string;
  extra_cost: string;
  disburse_to: string;
  offer_id: string;
  offer_evidence: Evidence | null;
}

export interface ApprovalIntent {
  id: string;
  tool: string;
  action: string;
  amount: string | null;
  counterparty: string | null;
  account_or_policy_ref: string | null;
  intent_hash: string;
}

export interface ApprovalView {
  id: string;
  case_id: string;
  kind: ApprovalKind;
  status: ApprovalStatus;
  /** What the user confirms, in words, ending with what to say. */
  read_back: string;
  amounts: string[];
  needs_kfs: boolean;
  kfs: KeyFactStatement | null;
  kfs_acknowledged: boolean;
  required_approver_user_id: string;
  actor_user_id: string;
  spoken_attempts: number;
  max_spoken_attempts: number;
  bundle_hash: string;
  expires_at: string;
  intents: ApprovalIntent[];
}

/** A journey's answer: carried out when `approval` is null, otherwise nothing has happened until it is approved. */
export type AwaitingApproval<T> = T & { approval: ApprovalView | null };

export type SpokenReason = 'ok' | 'no_approval_phrase' | 'negated' | 'amount_missing' | 'amount_extra';

/** The server's check of what was said, from POST /approvals/{id}/spoken or the voice gateway's `approval` message. */
export interface SpokenCheck {
  matched: boolean;
  reason: SpokenReason;
  heard: string[];
  missing: string[];
  extra: string[];
}

export interface SpokenResult extends SpokenCheck {
  approval: ApprovalView;
}

export interface ApprovalDevice {
  id: string;
  platform: 'android' | 'ios' | 'web';
  label: string;
  status: 'active' | 'revoked';
  created_at: string;
  last_used_at: string | null;
  attestation: Record<string, unknown> | null;
}

export interface DeviceChallenge {
  challenge: string;
  webauthn: PublicKeyCredentialCreationOptionsJSON;
  expires_at: string;
}

/** navigator.credentials.create() as JSON, base64url fields. */
export interface PasskeyRegistration {
  id: string;
  rawId: string;
  type: 'public-key';
  response: { clientDataJSON: string; attestationObject: string; transports?: string[] };
  clientExtensionResults: AuthenticationExtensionsClientOutputsJSON;
  authenticatorAttachment?: string;
}

/** navigator.credentials.get() as JSON, base64url fields. */
export interface PasskeyAssertion {
  id: string;
  rawId: string;
  type: 'public-key';
  response: { clientDataJSON: string; authenticatorData: string; signature: string; userHandle?: string };
  clientExtensionResults: AuthenticationExtensionsClientOutputsJSON;
}

export interface SignChallenge {
  challenge: string;
  bundle_hash: string;
  payload: string;
  /** Null for phone keys, which sign `payload` themselves. */
  webauthn: PublicKeyCredentialRequestOptionsJSON | null;
  expires_at: string;
}

/** `result` is exactly what the journey endpoint answers when it runs directly. */
export interface Signed<T> {
  status: 'executed';
  approval: ApprovalView;
  result: T;
}

// --- cashless navigator ----------------------------------------------------------------------------------------

export interface PolicySummary {
  id: string;
  owner_user_id: string;
  owner_label: string;
  mine: boolean;
  insurer: string;
  policy_number_masked: string;
  sum_insured: string;
  renewal_date?: string | null;
}

export interface NetworkHospital {
  id: string;
  name: string;
  area: string;
  city?: string;
  lat: number;
  lng: number;
  distance_km: number;
  in_network: boolean;
  cashless: boolean;
  emergency_24x7: boolean;
  specialities?: string[];
}

export interface HospitalSearch {
  policy: { id: string; insurer: string; policy_number_masked: string };
  origin: { lat: string; lng: string; source: string };
  radius_km: string;
  hospitals: NetworkHospital[];
}

// --- emergency vault -------------------------------------------------------------------------------------------

export interface VaultDoc {
  id: string;
  doc_type: string;
  type_label?: string;
  title: string | null;
  owner: { user_id: string; label: string };
  content_type: string | null;
  size_bytes: number | null;
  sha256: string | null;
  created_at: string | null;
  mine: boolean;
  shared_with: Array<{ member_user_id: string; name: string | null }>;
}

// --- Saathi chat (docs/V1_TO_V2_PARITY.md §7) -------------------------------------------------------------------

export type AssistantRoute =
  | 'sos'
  | 'scam_sos'
  | 'money_owed'
  | 'appeal_new'
  | 'hospitals'
  | 'consents'
  | 'alerts'
  | 'readiness'
  | 'help'
  | 'goals'
  | 'afford'
  | 'loans'
  | 'insights'
  | 'net_worth'
  | 'credit'
  | 'what_if'
  | 'transactions'
  | 'statements'
  | 'category_rules'
  | 'subscriptions'
  | 'plan'
  | 'reviews';

export interface ChatFact extends Evidence {
  key: string;
  label: string;
  value: unknown;
  observed_at: string;
}

export interface ChatAction {
  kind: 'open' | 'reply';
  label: string;
  route?: AssistantRoute | null;
  params?: Record<string, unknown> | null;
  reply?: string | null;
}

export interface ReadinessCardData {
  score: number;
  computed_at: string;
  fixes: ReadinessFix[];
}

export interface CashflowCardData {
  account_label: string;
  masked_number: string;
  as_of: string;
  balance: string;
  daily_spend: string;
  lowest: { date: string; balance: string };
  next_emi: { date: string; amount: string; lender: string | null } | null;
  /** Only with an EMI shortfall. */
  shortfall?: { date: string; amount: string };
  days: Array<{ date: string; balance: string; emis: string[]; credits: string[] }>;
  source: string;
}

/** A goal Saathi heard in the chat, before it is saved; "Create this goal" opens the form with it filled in. */
export interface GoalDraftCardData {
  name: string;
  type: GoalType;
  target_amount: string;
  target_date: string | null;
  current_savings: string;
  required_monthly: string | null;
}

/** "Can I afford it?" in the chat: the verdict, the recommended plan and the top three lenders, compact. */
export interface AffordCardData {
  item: string;
  category: LoanCategory | string;
  price: string;
  verdict: AffordVerdict | null;
  data_source: AffordDataSource | null;
  recommended: AffordScenario | null;
  goal_impact: AffordGoalImpact | null;
  quotes: CompactQuote[];
  disclaimer: string;
}

/** A loan question in the chat: the three cheapest eligible lenders at their highest published rate, compact. */
export interface LoanCompareCardData {
  category: LoanCategory | string;
  amount: string;
  tenure_months: number;
  quotes: CompactQuote[];
  disclaimer: string;
  ranking: string;
}

export type ChatCard =
  | { type: 'readiness'; data: ReadinessCardData }
  | { type: 'cashflow'; data: CashflowCardData }
  | { type: 'goal_draft'; data: GoalDraftCardData }
  | { type: 'afford'; data: AffordCardData }
  | { type: 'loan_compare'; data: LoanCompareCardData }
  | { type: 'insights'; data: InsightsCardData }
  | { type: 'net_worth'; data: NetWorthCardData }
  | { type: 'credit'; data: CreditCardData }
  | { type: 'what_if'; data: WhatIfCardData }
  | { type: 'subscriptions'; data: SubscriptionsCardData }
  | { type: 'scenario'; data: ScenarioCardData };

export interface ChatMessage {
  id: string;
  role: 'user' | 'saathi';
  text: string;
  intent: string | null;
  created_at: string;
  facts: ChatFact[];
  actions: ChatAction[];
  card: ChatCard | null;
  /** Only on investment answers and modelled scenarios: "not investment advice" (Coach C10). */
  disclosure?: LocalisedLabel;
}

export interface ConversationSummary {
  id: string;
  title: string;
  intent: string;
  created_at: string;
  updated_at: string;
  last_message: string | null;
}

export interface Conversation extends ConversationSummary {
  messages: ChatMessage[];
}

export interface ChatTurn {
  conversation: ConversationSummary;
  user: ChatMessage;
  reply: ChatMessage;
}

// --- savings goals (M10, services/saathi_api/routers/goals.py) --------------------------------------------------

export const GOAL_TYPES = [
  'emergency_fund',
  'home',
  'vehicle',
  'education',
  'wedding',
  'travel',
  'retirement',
  'debt_repayment',
  'custom',
] as const;
export type GoalType = (typeof GOAL_TYPES)[number];

export const GOAL_PRIORITIES = ['high', 'medium', 'low'] as const;
export type GoalPriority = (typeof GOAL_PRIORITIES)[number];

export type GoalStatus = 'active' | 'paused' | 'completed';

export interface GoalFact extends Evidence {
  key: string;
  label: string;
  value: unknown;
  observed_at: string;
}

/** A goal with the server's computed figures (core/decision/goals.py); each has a fact naming its source. */
export interface Goal {
  id: string;
  name: string;
  type: GoalType | string;
  target_amount: string;
  target_date: string | null;
  current_savings: string;
  monthly_contribution: string | null;
  priority: GoalPriority | string;
  status: GoalStatus | string;
  created_at: string;
  updated_at: string;
  remaining: string;
  progress_pct: number;
  months_left: number | null;
  /** null without a target date. */
  required_monthly: string | null;
  /** null unless active with a monthly contribution. */
  expected_completion: string | null;
  /** null without a target date or a monthly contribution. */
  on_track: boolean | null;
  facts: GoalFact[];
}

/** POST /goals. Amounts are decimal strings in rupees; target_date is a calendar date after today. */
export interface GoalInput {
  name: string;
  type: GoalType;
  target_amount: string;
  target_date?: string | null;
  current_savings?: string;
  monthly_contribution?: string | null;
  priority?: GoalPriority;
}

/** PATCH /goals/:id: only what changes. target_date and monthly_contribution can be cleared with null. */
export type GoalPatch = Partial<GoalInput> & { status?: GoalStatus };

// --- loans and "Can I afford it?" (M11, services/saathi_api/routers/loans.py) -----------------------------------

export const LOAN_CATEGORIES = ['personal', 'car', 'two_wheeler', 'home'] as const;
export type LoanCategory = (typeof LOAN_CATEGORIES)[number];

/** The quote fields the chat cards carry. */
export interface CompactQuote {
  rank: number;
  lender_id: string;
  lender_name: string;
  product: string;
  rate_min: string;
  /** null when the lender publishes only a "from" rate; so are the other *_max figures. */
  rate_max: string | null;
  emi_min: string;
  emi_max: string | null;
  fee_max: string;
  total_cost_min: string;
  total_cost_max: string | null;
  /** The lender's own page, where the rate and fee were read and where the user applies. */
  url: string;
  last_verified: string;
}

/** One lender's product quoted at its best and worst published rate and fee (core/decision/loans.py). */
export interface LoanQuote extends CompactQuote {
  lender_kind: string;
  category: LoanCategory | string;
  principal: string;
  tenure_months: number;
  rate_basis: 'advertised' | 'disclosed_range' | string;
  rate_note: string | null;
  interest_min: string;
  interest_max: string | null;
  fee_min: string;
  /** The lender quotes its fee before GST; the fee figures here include it. */
  fee_plus_gst: boolean;
  apr_min: string;
  apr_max: string | null;
  eligible: boolean;
  ineligible_reason: string | null;
  also_from: string[];
  source_ref: string;
}

export interface LoanCatalogueHeader {
  disclaimer: string;
  ranking: string;
  ranking_rationale: string;
  gst_pct: string;
  catalogue_last_verified: string;
}

/** GET /loans/compare: quotes in the server's order (worst-case total cost); never re-sorted here. */
export interface LoanComparison extends LoanCatalogueHeader {
  category: LoanCategory | string;
  amount: string;
  tenure_months: number;
  quotes: LoanQuote[];
}

export interface LoanCompareQuery {
  category: LoanCategory;
  amount: string;
  tenure_months?: number;
}

export interface LenderProduct {
  category: LoanCategory | string;
  name: string;
  rate_min_pct: string;
  rate_max_pct: string | null;
  rate_basis: string;
  rate_note: string | null;
  processing_fee: { plus_gst: boolean; slabs: Array<Record<string, string | null>> };
  tenure_months_min: number;
  tenure_months_max: number;
  amount_min: string;
  amount_max: string;
  url: string;
  also_from: string[];
  last_verified: string;
}

/** GET /lenders: the catalogue (config/rules/lenders.yaml). */
export interface LenderCatalogue {
  source: string;
  last_verified: string;
  disclaimer: string;
  ranking: string;
  ranking_rationale: string;
  gst_pct: string;
  gst_source: string;
  default_tenure_months: Record<LoanCategory, number>;
  tenure_months_limits: { min: number; max: number };
  lenders: Array<{ id: string; name: string; kind: string; website: string; products: LenderProduct[] }>;
}

export type AffordVerdict = 'yes' | 'yes_with_plan' | 'not_now';
export type AffordDataSource = 'accounts' | 'you_entered' | 'mixed';
export type AffordStatus = 'comfortable' | 'manageable' | 'high_stress' | 'not_possible';

/** One way to buy it (core/decision/afford.py). Loans are judged at the lender's highest published rate. */
export interface AffordScenario {
  id: string;
  kind: 'cash' | 'wait' | 'loan';
  status: AffordStatus | string;
  /**
   * needs_buffer, short_of_savings, down_payment_above_spare, fails_emi_check, no_lender, no_free_cash, long_wait, or
   * wait_too_long (then wait_months is null and the limit is the `wait_long_months` fact).
   */
  reason: string | null;
  upfront: string;
  savings_after: string;
  down_payment: string | null;
  principal: string | null;
  tenure_months: number | null;
  emi_min: string | null;
  emi_max: string | null;
  total_cost_min: string | null;
  total_cost_max: string | null;
  /** All EMIs as a share of income at the worst case, e.g. "0.337". */
  emi_to_income: string | null;
  wait_months: number | null;
  monthly_saving: string | null;
  lender: {
    lender_id: string;
    lender_name: string;
    product: string;
    rate_min: string;
    rate_max: string | null;
    url: string;
    last_verified: string;
  } | null;
}

export interface AffordGoalImpact {
  goal_id: string;
  goal_name: string;
  contribution: string;
  monthly_room: string;
  reduced_contribution: string;
  affected: boolean;
  commitment_months: number;
  months_before: number;
  months_after: number;
  delay_months: number;
  finish_before: string | null;
  finish_after: string | null;
}

/** POST /afford. Amounts are decimal strings in rupees; leave out what the user didn't give. */
export interface AffordInput {
  item: string;
  price: string;
  category?: LoanCategory;
  down_payment?: string;
  monthly_income?: string;
  monthly_expenses?: string;
  existing_emis?: string;
  savings?: string;
}

export type AffordMoneyKey = 'monthly_income' | 'monthly_expenses' | 'existing_emis' | 'savings';

/** Without income and spending (typed, or from accounts under the affordability consent), `verdict` is null and
 * `needs` lists what to ask for. */
export interface AffordResult extends LoanCatalogueHeader {
  item: string;
  category: LoanCategory | string;
  price: string;
  down_payment: string | null;
  tenure_months: number;
  verdict: AffordVerdict | null;
  recommended: string | null;
  scenarios: AffordScenario[];
  context: { free_cash: string; safety_buffer: string; spare_savings: string; max_new_emi: string; monthly_saving: string } | null;
  goal_impact: AffordGoalImpact | null;
  quotes: LoanQuote[];
  data_source: AffordDataSource | null;
  needs: AffordMoneyKey[];
  rules_source: string;
  facts: GoalFact[];
}

// --- insights and the money picture (M12, docs/V1_TO_V2_PARITY.md §7) --------------------------------------------

export interface MoneyFact extends Evidence {
  key: string;
  label: string;
  value: unknown;
}

/**
 * 403 from an M12 endpoint without its consent; nothing was read. `needs_consent` names the AA template to offer
 * (`insights`, `what_if`, `net_worth`), or `credit_report` with the words to agree to in `consent`.
 */
export interface NeedsConsent {
  detail: string;
  needs_consent: string;
  purpose?: string;
  consent?: { title: string; text: string; used_by: string[] };
}

export interface SpendingCategory {
  category: string;
  amount: string;
  previous: string | null;
  change: string | null;
}

export interface MonthOverMonth {
  previous_month: string;
  previous_month_label?: string;
  previous_income?: string;
  previous_spending: string;
  /** A fraction, e.g. "0.1374". */
  change: string | null;
  change_pct: number | null;
}

export interface UpcomingPayment {
  id: string;
  label: string;
  category: string | null;
  kind: string;
  amount: string;
  due_date: string;
  fact_key: string;
}

export interface UpcomingPayments {
  days: number;
  total: string;
  count: number;
  items: UpcomingPayment[];
}

export interface HealthPart {
  key: string;
  label: string;
  points: number;
  max_points: number;
  measure: Record<string, unknown>;
}

/** The financial health score (core/signals/health.py): everyday money this month, not crisis readiness. */
export interface HealthScore {
  score: number;
  max: number;
  band: 'healthy' | 'fair' | 'needs_attention' | string;
  label: string;
  parts: HealthPart[];
  rules_source?: string;
  about?: string;
}

export interface InsightTip {
  id: string;
  kind: 'spending_change' | 'emi_due' | 'shortfall' | 'emergency_fund' | 'policy_renewal' | string;
  tone: 'info' | 'warn' | 'alert' | string;
  title: string;
  detail: string;
  /** A question to ask Saathi about it. */
  ask?: string;
  data?: Record<string, unknown>;
  fact_keys?: string[];
}

export interface EmergencyFund {
  liquid: string;
  average_spending: string;
  /** Months of spending the bank balance covers, e.g. "0.78". */
  months: string;
  window: { from: string; to: string };
  goal: { goal_id: string; name: string; target: string; saved: string } | null;
}

/** GET /insights?month=YYYY-MM, under the `insights` consent. */
export interface Insights {
  month: string;
  month_label: string;
  period: { from: string; to: string };
  complete: boolean;
  as_of: string;
  data_window: { from: string; to: string };
  income: string;
  spending: string;
  invested: string;
  savings: string;
  savings_rate: string | null;
  categories: SpendingCategory[];
  month_over_month: MonthOverMonth | null;
  upcoming: UpcomingPayments;
  debt: {
    monthly_emis: string;
    emis_paid_this_month?: string;
    emi_to_income: string | null;
    loans?: Array<{ id: string; lender: string; amount: string; usual_day: number; next_due: string }>;
  };
  emergency_fund: EmergencyFund;
  salary: { amount: string; expected_date: string; usual_day: number } | null;
  health: HealthScore;
  tips: InsightTip[];
  rules_source: string;
  facts: MoneyFact[];
}

export interface AllocationRow {
  asset_class: string;
  label: string;
  value: string;
  invested: string;
  count: number;
  /** A fraction of what you own, e.g. "0.4945". */
  share: string;
}

export interface Holding {
  asset_class: string;
  name: string;
  institution: string;
  masked_ref: string;
  value: string;
  cost: string | null;
  valued_on: string;
  details: Record<string, unknown>;
  fact_key: string;
}

export interface Liability {
  kind: string;
  lender: string;
  account_id: string;
  outstanding: string;
  emi: string | null;
}

/** GET /net-worth, under the `net_worth` consent. Without the credit consent, liabilities and net worth are null. */
export interface NetWorth {
  as_of: string;
  total_assets: string;
  total_liabilities: string | null;
  net_worth: string | null;
  liquid: string;
  market_value: string;
  market_invested: string;
  market_gain: string;
  allocation: AllocationRow[];
  assets: Holding[];
  liabilities: Liability[] | null;
  liabilities_source: string | null;
  needs: string[];
  not_covered: Array<{ asset_class: string; label: string; reason: string }>;
  trend: null;
  trend_note: string;
  facts: MoneyFact[];
}

export const CREDIT_SCENARIOS = ['pay_card_to_10', 'take_small_loan', 'miss_one_emi', 'close_oldest_card'] as const;
export type CreditScenario = (typeof CREDIT_SCENARIOS)[number];

export interface CreditFactor {
  id: string;
  label: string;
  value: string;
  points: string;
  max_points: number;
  status: 'good' | 'fair' | 'poor' | string;
  detail?: string;
  tip?: string;
  measure?: Record<string, unknown>;
}

export interface CreditConsent {
  id: string;
  purpose: string;
  title: string;
  text: string;
  used_by: string[];
  text_version: string;
  granted_at: string | null;
  revoked_at: string | null;
}

export interface CreditReportAccount {
  account_id: string;
  type: string;
  lender: string;
  secured: boolean;
  status: string;
  opened: string | null;
  closed: string | null;
  limit: string | null;
  sanctioned: string | null;
  outstanding: string;
  emi: string | null;
}

export interface CreditReportSummary {
  id: string;
  report_id: string;
  bureau: string;
  provider: string;
  synthetic: boolean;
  as_of: string;
  fetched_at: string;
  accounts: CreditReportAccount[];
  payment_history: { on_time_payments: number; late_payments: Array<{ account_id: string; dpd: number; months_ago: number }> };
  enquiries_6m: number;
  new_accounts_6m: number;
}

interface CreditHeader {
  model: string;
  label: string;
  disclaimer: string;
  scale: { min: number; max: number };
  rules_source: string;
}

/** GET /credit (and POST /credit/consent): Saathi's estimate (saathi-credit-v1), never a bureau score. */
export interface CreditView extends CreditHeader {
  consent: CreditConsent;
  status: 'ok' | 'no_record';
  score: number | null;
  band: string | null;
  band_label: string | null;
  utilisation?: string | null;
  factors: CreditFactor[];
  report: CreditReportSummary | null;
  simulations: Array<{ scenario: CreditScenario; label: string }>;
  facts: MoneyFact[];
}

export interface CreditRevoked {
  revoked: boolean;
  consent: CreditConsent;
  deleted: Record<string, number>;
}

export interface CreditSimulation extends CreditHeader {
  scenario: CreditScenario;
  before: { score: number; band: string; band_label: string };
  after: { score: number; band: string; band_label: string; factors: CreditFactor[] };
  change: number;
  changed_factors: Array<{ id: string; label: string; before: string; after: string; change: string }>;
  report_id: string;
  facts: MoneyFact[];
}

export interface WhatIfShortfall {
  amount: string;
  first_date: string | null;
  first_amount: string | null;
  lowest_date: string | null;
  lowest_balance: string | null;
}

export interface WhatIfFix {
  id: string;
  kind: 'shift_emi' | 'card_minimum' | 'defer_bill' | 'use_savings' | 'bridge_loan' | string;
  title: string;
  detail?: string;
  /** null: unknown (ask the lender). */
  cost: string | null;
  cost_known: boolean;
  relief: string;
  data?: Record<string, unknown>;
  lender?: {
    lender_id: string;
    lender_name: string;
    product: string;
    principal: string;
    tenure_months: number;
    rate_max: string | null;
    emi_max: string | null;
    total_cost_max: string | null;
    url: string;
    last_verified: string;
  } | null;
}

export interface WhatIfPlan {
  fix_ids: string[];
  cost: string | null;
  cost_known: boolean;
  uses_loan: boolean;
  lowest_balance: string;
  summary: string;
}

export interface RecurringPayment {
  id: string;
  label: string;
  category: string | null;
  kind: string;
  amount: string;
  usual_day: number;
  /** Can be left out or moved (SIP, utilities, subscriptions…). */
  flexible: boolean;
  skipped: boolean;
}

export interface WhatIfDay {
  date: string;
  balance: string;
  events?: Array<{ id: string; label: string; kind: string; amount: string }>;
}

export interface WhatIfQuery {
  salary_delay_days: number;
  skip?: string[];
}

/** GET /cashflow/what-if, under the `what_if` consent: the next 30 days, day by day, and fixes ranked by cost. */
export interface WhatIf {
  as_of: string;
  horizon_days: number;
  from: string;
  to: string;
  scenario: { salary_delay_days: number; skip: string[] };
  account: { account_id: string; label: string; masked_number: string; balance: string; as_of: string } | null;
  salary: { id: string; label: string; amount: string; usual_date: string; expected_date: string } | null;
  daily_spend: string;
  recurring: RecurringPayment[];
  days: WhatIfDay[];
  shortfall: WhatIfShortfall | null;
  without_what_if: WhatIfShortfall | null;
  fixes: WhatIfFix[];
  unavailable: Array<{ kind: string; reason: string }>;
  cheapest_plan: WhatIfPlan | null;
  cheapest_plan_without_loan: WhatIfPlan | null;
  other_accounts: Array<{ label: string; masked_number: string; balance: string }>;
  spare_savings: string;
  rules_source: string;
  method: string;
  facts: MoneyFact[];
}

/** The spending card in the chat: the month's figures, top five categories, first three bills. */
export interface InsightsCardData {
  month: string;
  month_label: string;
  complete: boolean;
  income: string;
  spending: string;
  invested: string;
  savings: string;
  savings_rate: string | null;
  categories: SpendingCategory[];
  month_over_month: MonthOverMonth | null;
  upcoming: UpcomingPayments;
  debt: { monthly_emis: string; emi_to_income: string | null };
  emergency_fund: EmergencyFund;
  health: HealthScore;
  tips: InsightTip[];
}

export interface NetWorthCardData {
  as_of: string;
  total_assets: string;
  total_liabilities: string | null;
  net_worth: string | null;
  liquid: string;
  allocation: AllocationRow[];
  needs: string[];
  liabilities: Liability[] | null;
  not_covered: Array<{ asset_class: string; label: string; reason: string }>;
}

export interface CreditCardData extends Omit<CreditHeader, 'rules_source'> {
  score: number | null;
  band: string | null;
  band_label: string | null;
  simulations: Array<{ scenario: CreditScenario; label: string }>;
  factors: CreditFactor[];
  report: { report_id: string; bureau: string; as_of: string; synthetic: boolean } | null;
}

export interface WhatIfCardData {
  salary_delay_days: number;
  payday: string | null;
  usual_payday: string | null;
  shortfall: WhatIfShortfall | null;
  without_what_if: WhatIfShortfall | null;
  cheapest_plan: WhatIfPlan | null;
  cheapest_plan_without_loan: WhatIfPlan | null;
  fixes: WhatIfFix[];
  days: WhatIfDay[];
}

// --- statement uploads, transactions and learned categories (FinSaathi Coach C1, C4) -----------------------------

/** The words the user agrees to before an upload (GET /imports `consent`); the server's own text. */
export interface ImportConsentTerms {
  purpose: string;
  title: string;
  text: string;
  used_by: string[];
}

export interface ImportRows {
  parsed: number;
  added: number;
  duplicate: number;
  unreadable: number;
}

export interface StatementImport {
  id: string;
  kind: string;
  status: string;
  original_name: string | null;
  content_type: string | null;
  size_bytes: number | null;
  sha256: string | null;
  profile: string | null;
  bank: string | null;
  masked_account: string | null;
  account_id: string | null;
  imported_at: string;
  period: { from: string | null; to: string | null } | null;
  rows: ImportRows;
  totals: { debit: string; credit: string } | null;
  closing_balance: string | null;
  consent: {
    id: string;
    purpose: string;
    used_by: string[];
    text_version: string | null;
    granted_at: string | null;
    revoked_at: string | null;
  } | null;
}

export interface UnreadableRow {
  reason: string;
  row: number | null;
  text: string | null;
}

/**
 * Why an upload needs a look (status `needs_review`), e.g. `balance_mismatch` (the PDF's transactions don't add up to
 * its printed balances; the figures are also facts) or a scan with no text. `detail` is the server's own words.
 */
export interface ImportReview {
  code: string;
  detail: string;
  [key: string]: unknown;
}

/** GET /imports/{id} and the 201 of POST /imports and POST /imports/sms: the summary with a fact for every number. */
export interface StatementImportDetail extends StatementImport {
  unreadable_rows: UnreadableRow[];
  review?: ImportReview[];
  consent_text: string | null;
  facts: MoneyFact[];
}

export interface ImportList {
  imports: StatementImport[];
  consent: ImportConsentTerms;
  limits: { max_bytes: number; kinds: string[] };
  profiles: Array<{ id: string; bank: string | null }>;
  pdf_profiles?: Array<{ id: string; bank: string | null }>;
  sms?: { max_messages: number; max_body_chars: number };
}

/** One pasted bank SMS for POST /imports/sms. `received_at` is ISO 8601; a time without a zone is read as IST. */
export interface SmsIn {
  sender: string;
  body: string;
  received_at: string;
}

// --- subscriptions (FinSaathi Coach C5) --------------------------------------------------------------------------

export type SubscriptionFeedback = 'using' | 'not_using' | 'ignore';

export type SubscriptionStatus =
  | 'active'
  | 'price_changed'
  | 'missed'
  | 'stopped'
  | 'paused_by_user'
  | 'marked_unused'
  | (string & {});

export interface SubscriptionPriceChange {
  from: string;
  to: string;
  extra: string;
}

export interface SubscriptionCheckIn {
  key: string;
  reason: string;
  due_on: string;
}

export interface Subscription {
  id: string;
  merchant: string;
  merchant_key: string;
  category: string;
  txn_category: string | null;
  account: { id: string; bank: string | null; masked_number: string | null } | null;
  amount: string;
  usual_amount: string | null;
  cadence: 'monthly' | 'quarterly' | 'annual' | (string & {});
  cadence_confirmed: boolean;
  next_expected: string | null;
  first_seen: string;
  last_seen: string;
  charges: number;
  status: SubscriptionStatus;
  new: boolean;
  yearly_cost: string | null;
  counted_in_totals: boolean;
  price_change: SubscriptionPriceChange | null;
  missed_charges: number;
  check_in: SubscriptionCheckIn | null;
  duplicate_of: string[];
  feedback: { answer: SubscriptionFeedback; answered_at: string } | null;
  facts: MoneyFact[];
}

export interface SubscriptionDuplicate {
  kind: string;
  ids: string[];
  merchants: string[];
  yearly: string;
}

export interface SubscriptionTotals {
  count: number;
  monthly: string;
  yearly: string;
}

/** GET /subscriptions: the register, duplicates and the totals, every figure computed by the server. */
export interface SubscriptionList {
  as_of: string;
  has_data: boolean;
  subscriptions: Subscription[];
  duplicates: SubscriptionDuplicate[];
  totals: SubscriptionTotals;
  facts: MoneyFact[];
  rules: { source: string; last_verified: string } | null;
}

/** The chat's compact register (card `subscriptions`); its facts are on the message. */
export interface SubscriptionsCardData {
  as_of: string;
  totals: SubscriptionTotals;
  subscriptions: Array<
    Pick<
      Subscription,
      | 'id'
      | 'merchant'
      | 'category'
      | 'amount'
      | 'cadence'
      | 'cadence_confirmed'
      | 'status'
      | 'new'
      | 'next_expected'
      | 'yearly_cost'
      | 'price_change'
      | 'check_in'
      | 'duplicate_of'
    >
  >;
  duplicates: SubscriptionDuplicate[];
}

export interface ImportDeleted {
  id: string;
  deleted: { transactions: number; file: boolean; account?: boolean; restored_from_other_uploads?: number };
}

export type LocalisedLabel = Partial<Record<'en' | 'hi' | 'mr', string>>;

/** `user`: fixed by hand; `learned`: set by one of the user's rules; `rules` / `fallback`: Saathi's own. */
export type CategorySource = 'rules' | 'fallback' | 'user' | 'learned' | (string & {});

export interface Txn extends Evidence {
  id: string;
  date: string;
  amount: string;
  type: 'DEBIT' | 'CREDIT';
  mode: string | null;
  narration: string | null;
  counterparty: string | null;
  category: string | null;
  category_label: LocalisedLabel | null;
  category_source: CategorySource | null;
  category_rule_id: string | null;
  is_recurring: boolean;
  account: { id: string; bank: string | null; masked_number: string | null; source: 'statement' | 'aa' | (string & {}) };
  import_id: string | null;
  observed_at: string;
}

export interface TxnPage {
  items: Txn[];
  page: number;
  page_size: number;
  total: number;
  has_more: boolean;
}

export interface TxnQuery {
  from?: string | null;
  to?: string | null;
  category?: string | null;
  q?: string | null;
  import_id?: string | null;
  page?: number;
  page_size?: number;
}

export interface CategoryOption {
  id: string;
  label: LocalisedLabel;
  source: 'system' | 'user' | (string & {});
}

export interface CategoryRuleSpec {
  match_kind: 'counterparty' | 'narration_contains' | 'upi_handle' | (string & {});
  match_value: string;
  txn_type: 'DEBIT' | 'CREDIT' | null;
  amount_min: string | null;
  amount_max: string | null;
}

export interface CategoryRule extends CategoryRuleSpec {
  id: string;
  category: string;
  category_label: LocalisedLabel;
  created_from_txn: string | null;
  hits: number;
  /** How many transactions the rule sets right now: what deleting it would revert. */
  transactions_now: number | null;
  created_at: string;
  disabled_at: string | null;
}

/** GET /transactions/{id}/similar: what "All similar" would change. */
export interface SimilarPreview {
  transaction_id: string;
  category: string | null;
  rule: CategoryRuleSpec;
  count: number;
  would_change: number;
  kept_user_fixes: number;
  sample: Txn[];
}

export type ApplyTo = 'this' | 'similar';

export interface Recategorised {
  rule: CategoryRule | null;
  updated: number;
  updated_all_copies: number;
  transaction: Txn;
}

export interface RuleDeleted {
  deleted: boolean;
  reverted: number;
  rule: CategoryRule;
}

export interface DevClock {
  mode: 'real' | 'offset' | 'frozen';
  now: string;
  now_ist: string;
  offset_seconds: number;
}

// --- the living profile, the budget plan and the planner (FinSaathi Coach C6, C7) --------------------------------

export interface RulesSource {
  source: string;
  last_verified: string;
}

/** Something the view can't show yet, and what would unlock it (a consent template, or the user's own figure). */
export interface CoachNeed {
  key: 'account_data' | 'income' | 'net_worth' | 'liabilities' | 'goals' | 'thirty_day' | (string & {});
  reason: string;
  needs_consent?: string;
}

/** `computed`: worked out from the user's data; `user_input`: the user's own figure, which wins. */
export type ProfileFigureSource = 'computed' | 'user_input' | (string & {});

export interface ProfileOverride {
  value: string;
  set_at: string;
}

export type ProfileOverrideKey = 'income' | 'rent' | 'emergency_fund_target_months';

/** PATCH /profile: the user's own figures; null removes one so the computed figure applies again. */
export type ProfilePatch = Partial<Record<ProfileOverrideKey, string | null>>;

export interface ProfileFixedCategory {
  category: string;
  label: LocalisedLabel;
  amount: string;
  source: ProfileFigureSource;
  items: Array<{ id: string; label: string; amount: string; usual_day: number | null; fact_key: string }>;
}

export interface ProfileVariableCategory {
  category: string;
  label: LocalisedLabel;
  amount: string;
  transactions: number;
  fact_key: string;
}

export interface ProfileGoal {
  id: string;
  name: string;
  type: GoalType | (string & {});
  priority: GoalPriority | (string & {});
  status: string;
  target_amount: string;
  target_date: string | null;
  current_savings: string;
  monthly_contribution: string;
  required_monthly: string | null;
  expected_completion: string | null;
  on_track: boolean | null;
}

/** GET /profile: every figure computed by the server, each with a fact in `facts`. */
export interface MoneyProfile {
  as_of: string;
  window: { from: string; to: string; months: number } | null;
  data_source: { purpose: string | null; template: string | null; aa_consents: number; statement_uploads: number };
  income: {
    monthly: string | null;
    source: ProfileFigureSource | null;
    average_credits: string | null;
    salary_streams: Array<{ id: string; label: string; amount: string; usual_day: number | null }>;
    override: string | null;
  };
  fixed_costs: { monthly_total: string; by_category: ProfileFixedCategory[] };
  variable_spending: { monthly_total: string; by_category: ProfileVariableCategory[] };
  free_cash: string | null;
  emergency_fund: {
    liquid: string | null;
    essential_monthly: string;
    months: string | null;
    target_months: string;
    target_source: ProfileFigureSource;
    target_amount: string;
    gap: string | null;
  };
  debts: {
    monthly_emis: string | null;
    emis: Array<{ id: string; lender: string; amount: string; usual_day: number | null }>;
    liabilities: Array<{ kind: string; lender: string; account_id: string; outstanding: string; emi: string | null }> | null;
    total_outstanding: string | null;
  };
  goals: ProfileGoal[];
  goal_contributions: string;
  net_worth: { as_of: string; total_assets: string; total_liabilities: string; net_worth: string | null; liquid: string } | null;
  overrides: Partial<Record<ProfileOverrideKey, ProfileOverride>>;
  needs: CoachNeed[];
  rules: RulesSource;
  facts: MoneyFact[];
}

export interface ProfileChange {
  figure: string;
  from_month: string;
  to_month: string;
  before: string;
  after: string;
  delta: string;
  direction: 'up' | 'down' | (string & {});
  category: string | null;
  text: string;
  texts?: LocalisedLabel;
}

export interface ProfileSnapshot {
  id: string;
  month: string;
  reason: 'monthly' | 'import' | 'edit' | (string & {});
  taken_at: string;
  fixed_costs: string;
  variable_spending: string;
  figures: Record<string, unknown>;
}

/** GET /profile/history: snapshots and the server's own sentences about what changed between them. */
export interface ProfileHistory {
  as_of: string;
  keep_months: number;
  snapshots: ProfileSnapshot[];
  months: string[];
  changes: ProfileChange[];
  since: ProfileChange[];
  rules: RulesSource;
  facts: MoneyFact[];
}

export interface BudgetLine {
  category: string;
  label: LocalisedLabel;
  amount: string;
  average: string | null;
  /** `default`: the 3-month average rounded by config; `user`: set by the user; `seed`: synthetic demo data. */
  source: 'default' | 'user' | 'seed' | (string & {});
  fact_key: string;
}

/** GET and PUT /budget: the plan per category and the server's check against income, fixed costs and goals. */
export interface Budget {
  as_of: string;
  source: string;
  categories: BudgetLine[];
  unplanned: Array<{ category: string; label: LocalisedLabel; average: string }>;
  total: string;
  check: { income: string; fixed: string; plan: string; goal_contributions: string; left_over: string; fits: boolean } | null;
  warnings: Array<{ code: string; fact_key: string; text: string }>;
  needs: CoachNeed[];
  rules: RulesSource;
  facts: MoneyFact[];
}

export type ScenarioType =
  | 'category_change'
  | 'fixed_cost_change'
  | 'income_change'
  | 'one_off'
  | 'contribution_change'
  | 'pause_subscription';

/** One change for POST /plan/simulate (core/decision/scenarios.py). Amounts and percents are decimal strings; months YYYY-MM. */
export interface ScenarioSpec {
  type: ScenarioType;
  category?: string;
  stream_id?: string;
  goal_id?: string;
  subscription_id?: string;
  pct?: string;
  amount?: string;
  delta?: string;
  from_month?: string;
  month?: string;
  label?: string;
  direction?: 'expense' | 'income';
}

export interface Compared {
  baseline: string;
  scenario: string;
  delta: string;
}

export interface PlanMonth {
  month: string;
  income: string;
  fixed: string;
  variable: string;
  one_off: string;
  paused_subscriptions: string;
  free_cash: string;
  goal_contributions: string;
  unallocated: string;
  liquid: string;
  essential: string;
  emergency_months: string | null;
}

export interface GoalOutcome {
  months: number | null;
  expected_completion: string | null;
  on_track: boolean | null;
  /** Money going to the goal in `monthly_month` (the first month the scenario changes it, else next month). */
  monthly?: string;
  /** The last projected month's money: 0 once the goal is funded. */
  monthly_at_end: string;
}

export interface PlanGoalResult {
  goal_id: string;
  name: string;
  type: string;
  priority: string;
  target_amount: string;
  target_date: string | null;
  contribution: string;
  required_monthly: string | null;
  /** YYYY-MM of `baseline.monthly` and `scenario.monthly`. */
  monthly_month?: string;
  baseline: GoalOutcome;
  scenario: GoalOutcome;
  delta_months: number | null;
}

export interface ThirtyDayRun {
  days: Array<{ date: string; balance: string }>;
  /** `short` is false (and `amount` "0", `first_date` null) when the balance stays above the minimum. */
  shortfall: { short?: boolean; amount: string; first_date: string | null; lowest_date: string; lowest_balance: string } | null;
}

/** POST /plan/simulate: baseline against the scenario. Modelling from the user's own numbers, never advice. */
export interface PlanSimulation {
  as_of: string;
  label: 'modelling';
  disclosure: LocalisedLabel;
  horizon_months: number;
  scenarios: ScenarioSpec[];
  allocate_to: string | null;
  inputs: Record<string, string>;
  summary: {
    first_month: string;
    last_month: string;
    free_cash_first_month: Compared;
    change_month: string | null;
    free_cash_change_month: Compared;
    emergency_months_now: Compared;
    emergency_months_end: Compared;
    liquid_end: Compared;
  };
  baseline: { months: PlanMonth[] };
  scenario: { months: PlanMonth[] };
  goals: PlanGoalResult[];
  thirty_day: {
    from: string;
    to: string;
    account: { masked_number: string; as_of: string };
    baseline: ThirtyDayRun;
    scenario: ThirtyDayRun;
  } | null;
  needs: CoachNeed[];
  rules: RulesSource;
  facts: MoneyFact[];
}

/** 403 / 404 from the planner when there is nothing to plan from; nothing was modelled. */
export interface PlanUnavailable {
  detail: string;
  needs_consent?: string;
  purpose?: string;
  needs: CoachNeed[];
}

export interface SavedScenario {
  id: string;
  name: string;
  scenarios: ScenarioSpec[];
  allocate_to: string | null;
  created_at: string;
}

/** POST /plan/goals/{id}/on-track: the cheapest category cuts within config caps. Modelling, never advice. */
export interface OnTrackPlan {
  as_of: string;
  label: 'modelling';
  disclosure: LocalisedLabel;
  goal: { id: string; name: string; target_amount: string; target_date: string | null; contribution: string };
  required_monthly: string | null;
  needed_extra: string | null;
  already_on_track: boolean;
  possible: boolean;
  candidates: string[];
  cuts: Array<{ category: string; label: LocalisedLabel; pct: string; before: string; after: string; saving: string; cap_pct: string }>;
  total_saving: string | null;
  scenarios: ScenarioSpec[];
  allocate_to: string | null;
  goal_result: PlanGoalResult | null;
  rules: RulesSource;
  facts: MoneyFact[];
}

/** The chat's compact simulation (card `scenario`); its facts are on the message. */
export interface ScenarioCardData {
  label: 'modelling';
  disclosure: LocalisedLabel;
  scenarios: ScenarioSpec[];
  summary: PlanSimulation['summary'];
  months: Array<{ month: string; baseline: string; scenario: string }>;
  goals: Array<{
    goal_id: string;
    name: string;
    target_date: string | null;
    baseline_completion: string | null;
    scenario_completion: string | null;
    delta_months: number | null;
  }>;
}

// --- the monthly review (Coach C9, services/saathi_api/routers/reviews.py) ---------------------------------------

export interface ReviewMonths {
  as_of: string;
  months: Array<{ month: string; label: LocalisedLabel }>;
  needs: CoachNeed[];
}

export interface ReviewCategory {
  category: string;
  label: LocalisedLabel;
  spent: string;
  spent_variable: string;
  spent_fixed: string;
  plan: string | null;
  plan_budget: string | null;
  plan_fixed: string | null;
  difference: string | null;
  status: 'over' | 'under' | 'on_plan' | 'no_plan' | (string & {});
}

export interface ReviewSubscription {
  id: string;
  merchant: string;
  amount: string;
  cadence: string;
  yearly_cost: string | null;
  status: string;
  first_seen?: string | null;
  price_change?: { from: string; to: string; extra: string } | null;
}

export interface ReviewGoal {
  id: string;
  name: string;
  type: string;
  target_amount: string;
  current_savings: string;
  target_date: string | null;
  progress_pct: number;
  remaining: string;
  required_monthly: string | null;
  expected_completion: string | null;
  on_track: boolean | null;
  /** Whole months the finish date moved during the month (negative: sooner). */
  month_delta_months: number | null;
}

export interface MonthlyReview {
  month: string;
  label: LocalisedLabel;
  as_of: string;
  from: string;
  to: string;
  data_source: { purpose: string; sources: string[] };
  summary: { income: string; spending: string; savings: string; transactions: number };
  categories: ReviewCategory[];
  planned: { spent: string; plan: string };
  changes: {
    previous_month: string | null;
    items: Array<{ category: string; label: LocalisedLabel; now: string; then: string; delta: string; direction: 'up' | 'down' | (string & {}) }>;
  };
  subscriptions: { has_data: boolean; added: ReviewSubscription[]; price_changed: ReviewSubscription[]; unused: ReviewSubscription[] };
  goals: ReviewGoal[];
  emergency_fund: { months: string | null; target_months: string | null; liquid: string | null; essential_monthly: string | null } | null;
  health: { score: number; max: number; band: string; previous_score: number | null; change: number | null } | null;
  wins: Array<{ category: string; label: LocalisedLabel; under: string }>;
  suggested_scenario: {
    category: string;
    pct: string;
    saving: string;
    label: string;
    labels: LocalisedLabel;
    scenarios: ScenarioSpec[];
    route: string;
    params: { scenarios?: unknown; allocate_to?: unknown } | null;
    goals: Array<{ goal_id: string; name: string; delta_months: number | null; baseline_completion: string | null; scenario_completion: string | null }>;
  } | null;
  disclosure: LocalisedLabel;
  rules: RulesSource;
  facts: MoneyFact[];
  narration: { language: string; text: string; texts?: LocalisedLabel; narrated_by: string; rejected?: string[] };
}
