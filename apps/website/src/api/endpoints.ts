import { request, requestBlob, setAccessToken } from './client';
import type {
  Appeal,
  AuthResult,
  CaseDocument,
  CaseView,
  Cashflow,
  Consent,
  ConsentCreated,
  ConsentRevoked,
  ConsentTemplate,
  DevClock,
  FamilyMember,
  FamilyOverview,
  FraudScan,
  HospitalSearch,
  InviteResult,
  Me,
  MoneyOwed,
  PolicySummary,
  PreauthStatus,
  Readiness,
  SaathiAlert,
  ScamSosResult,
  Transcript,
  VaultDoc,
} from './types';

/** The web asks for an approval by explicit confirmation ("tap"); it never claims a biometric it did not check. */
export const WEB_APPROVAL = 'tap';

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

  // --- Money SOS and cases ---
  transcribe(audio: Blob, languageHint?: string) {
    const form = new FormData();
    form.append('audio', audio, audio.type.includes('mp4') ? 'sos.m4a' : 'sos.webm');
    if (languageHint) form.append('language_hint', languageHint);
    return request<Transcript>('POST', '/speech/transcribe', { form });
  },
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
    request<CaseView>('POST', `/cases/${caseId}/approve`, { body: { option_id: optionId, method: WEB_APPROVAL } }),
  preauth: (caseId: string) => request<PreauthStatus>('GET', `/cases/${caseId}/preauth`),

  // --- recover ---
  appeals: () => request<Appeal[]>('GET', '/appeals'),
  appeal: (id: string) => request<Appeal>('GET', `/appeals/${id}`),
  openAppeal: (letterText: string, actingForUserId?: string | null) =>
    request<Appeal>('POST', '/appeals', {
      body: { letter_text: letterText, acting_for_user_id: actingForUserId ?? undefined },
    }),
  approveSendAppeal: (id: string) =>
    request<Appeal>('POST', `/appeals/${id}/approve-send`, { body: { method: WEB_APPROVAL } }),
  moneyOwed: () => request<MoneyOwed[]>('GET', '/money-owed'),
  raiseDispute: (id: string) =>
    request<MoneyOwed>('POST', `/money-owed/${id}/raise`, { body: { method: WEB_APPROVAL } }),

  // --- fraud shield and Scam SOS ---
  suspicious: () => request<FraudScan>('GET', '/fraud/suspicious'),
  raiseScamSos: (txnRefs?: string[]) =>
    request<ScamSosResult>('POST', '/fraud/sos', { body: { method: WEB_APPROVAL, txn_refs: txnRefs } }),
  scamSos: (caseId: string) => request<ScamSosResult>('GET', `/fraud/sos/${caseId}`),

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
