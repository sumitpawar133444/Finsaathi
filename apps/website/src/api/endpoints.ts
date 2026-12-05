import { ApiError, request, requestBlob, requestUpload, setAccessToken } from './client';
import type {
  AffordInput,
  AffordResult,
  Appeal,
  ApplyTo,
  ApprovalDevice,
  ApprovalView,
  AuthResult,
  AwaitingApproval,
  Budget,
  CaseDocument,
  CaseView,
  Cashflow,
  CategoryOption,
  CategoryRule,
  ChatTurn,
  Consent,
  ConsentCreated,
  ConsentRevoked,
  ConsentTemplate,
  Conversation,
  ConversationSummary,
  CreditRevoked,
  CreditScenario,
  CreditSimulation,
  CreditView,
  DemoAvailability,
  DemoSession,
  DemoView,
  DevClock,
  DeviceChallenge,
  FamilyMember,
  FamilyOverview,
  FraudScan,
  Goal,
  GoalInput,
  GoalPatch,
  HospitalSearch,
  ImportDeleted,
  ImportList,
  Insights,
  InviteResult,
  LenderCatalogue,
  LoanCompareQuery,
  LoanComparison,
  Me,
  MonthlyReview,
  MoneyOwed,
  MoneyProfile,
  NeedsConsent,
  NetWorth,
  OnTrackPlan,
  PasskeyAssertion,
  PasskeyRegistration,
  PlanSimulation,
  PlanUnavailable,
  PolicySummary,
  PreauthStatus,
  ProfileHistory,
  ProfilePatch,
  Readiness,
  Recategorised,
  ReviewMonths,
  RuleDeleted,
  SaathiAlert,
  SavedScenario,
  ScamSosResult,
  ScenarioSpec,
  SignChallenge,
  Signed,
  SimilarPreview,
  SmsIn,
  SpokenResult,
  StatementImportDetail,
  Subscription,
  SubscriptionFeedback,
  SubscriptionList,
  TxnPage,
  TxnQuery,
  VaultDoc,
  WhatIf,
  WhatIfQuery,
} from './types';

export function isNeedsConsent(value: unknown): value is NeedsConsent {
  return typeof value === 'object' && value !== null && typeof (value as { needs_consent?: unknown }).needs_consent === 'string';
}

/** The answer, or the 403 body naming the consent it needs (AGENTS rule 4: nothing was read without it). */
async function orNeedsConsent<T>(call: Promise<T>): Promise<T | NeedsConsent> {
  try {
    return await call;
  } catch (error) {
    if (error instanceof ApiError && error.status === 403 && isNeedsConsent(error.body)) return error.body;
    throw error;
  }
}

export function isPlanUnavailable(value: unknown): value is PlanUnavailable {
  if (typeof value !== 'object' || value === null || 'label' in value) return false;
  const body = value as { detail?: unknown; needs?: unknown };
  return typeof body.detail === 'string' && Array.isArray(body.needs);
}

/** The planner's answer, or its 403 / 404 body saying what it needs first (a consent, or the user's income). */
async function orPlanUnavailable<T>(call: Promise<T>): Promise<T | PlanUnavailable> {
  try {
    return await call;
  } catch (error) {
    if (error instanceof ApiError && (error.status === 403 || error.status === 404) && isPlanUnavailable(error.body)) {
      return error.body;
    }
    throw error;
  }
}

export const api = {
  // --- sign-in and profile ---
  requestOtp: (phone: string, language?: string) =>
    request<{ sent_to: string; expires_at: string; resend_after_seconds?: number }>('POST', '/auth/otp/request', {
      body: { phone, language },
      auth: false,
    }),
  async verifyOtp(phone: string, code: string): Promise<AuthResult> {
    const result = await request<AuthResult>('POST', '/auth/otp/verify', {
      body: { phone, code, device: deviceLabel() },
      auth: false,
    });
    setAccessToken(result.access_token);
    return result;
  },
  async logout(): Promise<void> {
    try {
      await request<void>('POST', '/auth/logout', { auth: false });
    } finally {
      setAccessToken(null);
    }
  },
  // --- the public demo: a synthetic family, signed in like a verified code ---
  demoAvailable: () => request<DemoAvailability>('GET', '/demo/available', { auth: false }),
  async startDemo(language?: string): Promise<DemoSession> {
    const result = await request<DemoSession>('POST', '/demo/start', { body: language ? { language } : {}, auth: false });
    setAccessToken(result.access_token);
    return result;
  },
  /** 404 when the signed-in user is not a demo person. */
  demo: () => request<DemoView>('GET', '/demo'),
  async switchDemo(person: string): Promise<DemoSession> {
    const result = await request<DemoSession>('POST', '/demo/switch', { body: { person } });
    setAccessToken(result.access_token);
    return result;
  },

  me: () => request<Me>('GET', '/me'),
  updateMe: (patch: Partial<Pick<Me, 'name' | 'language' | 'city' | 'pay_now_cap'>>) =>
    request<Me>('PATCH', '/me', { body: patch }),
  exportMyData: () => requestBlob('/me/export'),
  requestDeleteCode: () => request<{ sent_to: string }>('POST', '/me/delete/code'),
  deleteAccount: (code: string) => request<{ deleted: boolean }>('DELETE', '/me', { body: { code } }),

  // --- signals ---
  readiness: () => request<Readiness>('GET', '/readiness'),
  cashflow: () => request<Cashflow>('GET', '/cashflow'),
  alerts: () => request<SaathiAlert[]>('GET', '/alerts'),
  actOnAlert: (id: string) => request<SaathiAlert>('POST', `/alerts/${id}/act`),
  dismissAlert: (id: string) => request<SaathiAlert>('POST', `/alerts/${id}/dismiss`),

  // --- consents ---
  consentTemplates: () => request<ConsentTemplate[]>('GET', '/aa/templates', { auth: false }),
  consents: () => request<Consent[]>('GET', '/aa/consents'),
  createConsent: (template: string, returnTo: string) =>
    request<ConsentCreated>('POST', '/aa/consents', { body: { template, return_to: returnTo } }),
  revokeConsent: (id: string) => request<ConsentRevoked>('POST', `/aa/consents/${id}/revoke`),
  revokeAllConsents: () => request<ConsentRevoked[]>('POST', '/aa/consents/revoke-all'),

  // --- Family Circle ---
  family: () => request<FamilyOverview>('GET', '/family'),
  requestToJoin: (body: { owner_phone: string; relation: string; owner_alias?: string }) =>
    request<InviteResult>('POST', '/family/invites', { body }),
  acceptInvite: (inviteId: string, otp: string) =>
    request<FamilyMember>('POST', `/family/invites/${inviteId}/accept`, { body: { otp } }),
  setScopes: (memberId: string, scopes: Record<string, boolean>) =>
    request<FamilyMember>('PATCH', `/family/members/${memberId}/scopes`, { body: { scopes } }),
  removeMember: (memberId: string) => request<FamilyMember>('DELETE', `/family/members/${memberId}`),

  // --- Saathi chat ---
  sendMessage: (body: { text: string; conversation_id?: string }) =>
    request<ChatTurn>('POST', '/assistant/messages', { body }),
  conversations: () => request<ConversationSummary[]>('GET', '/assistant/conversations'),
  conversation: (id: string) => request<Conversation>('GET', `/assistant/conversations/${id}`),
  renameConversation: (id: string, title: string) =>
    request<ConversationSummary>('PATCH', `/assistant/conversations/${id}`, { body: { title } }),
  deleteConversation: (id: string) => request<void>('DELETE', `/assistant/conversations/${id}`),

  // --- savings goals ---
  listGoals: () => request<Goal[]>('GET', '/goals'),
  createGoal: (body: GoalInput) => request<Goal>('POST', '/goals', { body }),
  updateGoal: (id: string, patch: GoalPatch) => request<Goal>('PATCH', `/goals/${id}`, { body: patch }),
  deleteGoal: (id: string) => request<void>('DELETE', `/goals/${id}`),

  // --- loans and "Can I afford it?" ---
  lenders: () => request<LenderCatalogue>('GET', '/lenders'),
  compareLoans: (query: LoanCompareQuery) =>
    request<LoanComparison>('GET', '/loans/compare', {
      query: { category: query.category, amount: query.amount, tenure_months: query.tenure_months },
    }),
  afford: (body: AffordInput) => request<AffordResult>('POST', '/afford', { body }),

  // --- insights and the money picture (M12); each answers 403 needs_consent without its own consent ---
  insights: (month?: string | null) => orNeedsConsent(request<Insights>('GET', '/insights', { query: { month } })),
  netWorth: () => orNeedsConsent(request<NetWorth>('GET', '/net-worth')),
  credit: () => orNeedsConsent(request<CreditView>('GET', '/credit')),
  grantCreditConsent: () => request<CreditView>('POST', '/credit/consent', { body: { agree: true } }),
  revokeCreditConsent: () => request<CreditRevoked>('DELETE', '/credit/consent'),
  simulateCredit: (scenario: CreditScenario) =>
    orNeedsConsent(request<CreditSimulation>('POST', '/credit/simulate', { body: { scenario } })),
  whatIf: (query: WhatIfQuery) =>
    orNeedsConsent(
      request<WhatIf>('GET', '/cashflow/what-if', {
        query: { salary_delay_days: query.salary_delay_days, skip: query.skip?.length ? query.skip.join(',') : undefined },
      }),
    ),

  // --- statement uploads (Coach C1). `agree`: the user ticked the consent wording from GET /imports ---
  imports: () => request<ImportList>('GET', '/imports'),
  importDetail: (id: string) => request<StatementImportDetail>('GET', `/imports/${id}`),
  /** CSV or PDF. `password` opens a protected PDF; it is sent once with this upload and never kept (Coach C2). */
  uploadStatement(file: File, onProgress?: (share: number) => void, password?: string) {
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('agree', 'true');
    if (password) form.append('password', password);
    return requestUpload<StatementImportDetail>('/imports', form, onProgress);
  },
  /** Pasted bank SMS as one upload (Coach C3); the user ticked the same consent wording. */
  importSms: (messages: SmsIn[]) =>
    request<StatementImportDetail>('POST', '/imports/sms', { body: { messages, agree: true } }),
  deleteImport: (id: string) => request<ImportDeleted>('DELETE', `/imports/${id}`),

  // --- subscriptions (Coach C5) ---
  subscriptions: () => request<SubscriptionList>('GET', '/subscriptions'),
  subscriptionFeedback: (id: string, feedback: SubscriptionFeedback) =>
    request<Subscription>('PATCH', `/subscriptions/${id}`, { body: { feedback } }),

  // --- the living profile and the budget plan (Coach C6) ---
  profile: () => request<MoneyProfile>('GET', '/profile'),
  updateProfile: (patch: ProfilePatch) => request<MoneyProfile>('PATCH', '/profile', { body: patch }),
  profileHistory: () => request<ProfileHistory>('GET', '/profile/history'),
  budget: () => request<Budget>('GET', '/budget'),
  saveBudget: (categories: Array<{ category: string; amount: string }>) =>
    request<Budget>('PUT', '/budget', { body: { categories } }),

  // --- the planner and what-if simulator (Coach C7): modelling, never advice ---
  simulatePlan: (scenarios: ScenarioSpec[], allocateTo?: string | null) =>
    orPlanUnavailable(
      request<PlanSimulation>('POST', '/plan/simulate', { body: { scenarios, allocate_to: allocateTo ?? undefined } }),
    ),
  savedScenarios: () => request<{ scenarios: SavedScenario[] }>('GET', '/plan/scenarios'),
  saveScenario: (body: { name: string; scenarios: ScenarioSpec[]; allocate_to?: string | null }) =>
    request<SavedScenario>('POST', '/plan/scenarios', { body }),
  deleteScenario: (id: string) => request<void>('DELETE', `/plan/scenarios/${id}`),
  goalOnTrack: (goalId: string, categories?: string[]) =>
    orPlanUnavailable(
      request<OnTrackPlan>('POST', `/plan/goals/${goalId}/on-track`, { body: categories?.length ? { categories } : {} }),
    ),

  // --- the monthly review (Coach C9) ---
  reviews: () => request<ReviewMonths>('GET', '/reviews'),
  review: (month: string, lang: string) => request<MonthlyReview>('GET', `/reviews/${month}`, { query: { lang } }),
  /** The review as one self-contained HTML page for Print / Save as PDF; fetched with the token, shown from a Blob. */
  reviewPrint: (month: string, lang: string) => requestBlob(`/reviews/${month}/print`, 'GET', { query: { lang } }),

  // --- transactions and learned categories (Coach C4) ---
  transactions: (query: TxnQuery = {}) =>
    request<TxnPage>('GET', '/transactions', {
      query: {
        from: query.from,
        to: query.to,
        category: query.category,
        q: query.q?.trim() || undefined,
        import_id: query.import_id,
        page: query.page,
        page_size: query.page_size,
      },
    }),
  similarTransactions: (id: string, category: string) =>
    request<SimilarPreview>('GET', `/transactions/${id}/similar`, { query: { category } }),
  recategorise: (id: string, category: string, applyTo: ApplyTo) =>
    request<Recategorised>('PATCH', `/transactions/${id}`, { body: { category, apply_to: applyTo } }),
  categories: () => request<CategoryOption[]>('GET', '/categories'),
  categoryRules: () => request<CategoryRule[]>('GET', '/category-rules'),
  deleteCategoryRule: (id: string) => request<RuleDeleted>('DELETE', `/category-rules/${id}`),

  // --- Money SOS and cases ---
  openCase: (text: string, actingForUserId?: string | null) =>
    request<CaseView>('POST', '/cases', { body: { text, acting_for_user_id: actingForUserId ?? undefined } }),
  cases: () => request<CaseView[]>('GET', '/cases'),
  getCase: (id: string) => request<CaseView>('GET', `/cases/${id}`),
  addCaseDocument(caseId: string, file: File, docType: string) {
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('doc_type', docType);
    return request<CaseDocument>('POST', `/cases/${caseId}/documents`, { form });
  },
  approveCase: (caseId: string, optionId: string) =>
    request<AwaitingApproval<CaseView>>('POST', `/cases/${caseId}/approve`, { body: { option_id: optionId } }),
  preauth: (caseId: string) => request<PreauthStatus>('GET', `/cases/${caseId}/preauth`),

  // --- recover ---
  appeals: () => request<Appeal[]>('GET', '/appeals'),
  appeal: (id: string) => request<Appeal>('GET', `/appeals/${id}`),
  openAppeal: (letterText: string, actingForUserId?: string | null) =>
    request<Appeal>('POST', '/appeals', {
      body: { letter_text: letterText, acting_for_user_id: actingForUserId ?? undefined },
    }),
  approveSendAppeal: (id: string) =>
    request<AwaitingApproval<Appeal>>('POST', `/appeals/${id}/approve-send`, { body: {} }),
  moneyOwed: () => request<MoneyOwed[]>('GET', '/money-owed'),
  raiseDispute: (id: string) => request<AwaitingApproval<MoneyOwed>>('POST', `/money-owed/${id}/raise`, { body: {} }),

  // --- fraud shield and Scam SOS ---
  suspicious: () => request<FraudScan>('GET', '/fraud/suspicious'),
  raiseScamSos: (txnRefs?: string[]) =>
    request<AwaitingApproval<ScamSosResult>>('POST', '/fraud/sos', { body: { txn_refs: txnRefs } }),
  scamSos: (caseId: string) => request<ScamSosResult>('GET', `/fraud/sos/${caseId}`),

  // --- strict approvals (G4): read the KFS, say the read-back, sign with a passkey; only then does anything run ---
  approvalDevices: () => request<ApprovalDevice[]>('GET', '/approvals/devices'),
  approvalDeviceChallenge: () =>
    request<DeviceChallenge>('POST', '/approvals/devices/challenge', { body: { platform: 'web' } }),
  registerApprovalDevice: (challenge: string, credential: PasskeyRegistration) =>
    request<ApprovalDevice>('POST', '/approvals/devices', {
      body: { platform: 'web', challenge, label: deviceLabel(), credential },
    }),
  revokeApprovalDevice: (id: string) => request<ApprovalDevice>('DELETE', `/approvals/devices/${id}`),
  approval: (id: string) => request<ApprovalView>('GET', `/approvals/${id}`),
  acknowledgeKfs: (id: string) => request<ApprovalView>('POST', `/approvals/${id}/kfs`, { body: {} }),
  /** Typed words, for local testing only: live voice sends what was said to the approval on the server itself. */
  sayApproval: (id: string, transcript: string) =>
    request<SpokenResult>('POST', `/approvals/${id}/spoken`, { body: { transcript } }),
  approvalChallenge: (id: string, deviceId: string) =>
    request<SignChallenge>('POST', `/approvals/${id}/challenge`, { body: { device_id: deviceId } }),
  signApproval: <T>(id: string, deviceId: string, challenge: string, credential: PasskeyAssertion) =>
    request<Signed<T>>('POST', `/approvals/${id}/signature`, { body: { device_id: deviceId, challenge, credential } }),

  // --- cashless navigator ---
  policies: () => request<PolicySummary[]>('GET', '/policies'),
  networkHospitals: (policyId: string, at?: { lat: number; lng: number }) =>
    request<HospitalSearch>('GET', '/hospitals/network', {
      query: { policy_id: policyId, lat: at?.lat, lng: at?.lng },
    }),

  // --- emergency vault ---
  vault: () => request<VaultDoc[]>('GET', '/vault/documents'),
  uploadVault(file: File, docType: string, title?: string, ownerUserId?: string) {
    const form = new FormData();
    form.append('file', file, file.name);
    form.append('doc_type', docType);
    if (title) form.append('title', title);
    if (ownerUserId) form.append('owner_user_id', ownerUserId);
    return request<VaultDoc>('POST', '/vault/documents', { form });
  },
  vaultContent: (id: string) => requestBlob(`/vault/documents/${id}/content`),
  deleteVault: (id: string) => request<void>('DELETE', `/vault/documents/${id}`),
  shareVault: (id: string, memberUserId: string) =>
    request<VaultDoc>('POST', `/vault/documents/${id}/share`, { body: { member_user_id: memberUserId } }),
  unshareVault: (id: string, memberUserId: string) =>
    request<VaultDoc>('DELETE', `/vault/documents/${id}/share/${memberUserId}`),

  // --- demo tools (not mounted in production) ---
  devClock: () => request<DevClock>('GET', '/dev/clock', { auth: false }),
  seedDemo: () => request<{ users: Record<string, string> }>('POST', '/dev/seed/rahul', { auth: false }),
  seedPriya: (stage: 'none' | 'start' | 'mid_month' | 'month_end' = 'mid_month') =>
    request<unknown>('POST', '/dev/seed/priya', { query: { stage }, auth: false }),
  timeTravel: (date: string) =>
    request<DevClock>('POST', '/dev/time-travel', { query: { date, freeze: false }, auth: false }),
  runSignals: () => request<unknown>('POST', '/dev/signals/run', { auth: false }),
};

function deviceLabel(): string {
  const agent = typeof navigator === 'undefined' ? '' : navigator.userAgent;
  const browser = /Edg\//.test(agent)
    ? 'Edge'
    : /Chrome\//.test(agent)
      ? 'Chrome'
      : /Firefox\//.test(agent)
        ? 'Firefox'
        : /Safari\//.test(agent)
          ? 'Safari'
          : 'Browser';
  return `Web · ${browser}`;
}
