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
  amount: string | null;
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

export interface Transcript {
  text: string;
  language: string;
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

export interface DevClock {
  mode: 'real' | 'offset' | 'frozen';
  now: string;
  now_ist: string;
  offset_seconds: number;
}
