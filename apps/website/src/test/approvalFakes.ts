import { vi } from 'vitest';

import me from '../../../mobile/test/fixtures/api/me.json';
import type { ApprovalDevice, ApprovalView } from '../api/types';
import type { Call } from './harness';

const bytes = (...values: number[]) => new Uint8Array(values).buffer;

/**
 * A browser with a platform passkey (fingerprint, face or screen lock); jsdom has no WebAuthn. Its credentials have
 * no toJSON() and PublicKeyCredential has no parse…FromJSON(), so the pages go through the manual conversions.
 * Base64url of what it returns: rawId "AQID", clientDataJSON "e30", attestationObject "of_-", authenticatorData
 * "SZY", signature "MEX7", userHandle "dQ".
 */
export class FakePasskeys {
  created: PublicKeyCredentialCreationOptions[] = [];
  requested: PublicKeyCredentialRequestOptions[] = [];
  platform = true;
  /** Thrown by the next create() or get(), e.g. the user cancelling the fingerprint prompt. */
  refuse: DOMException | null = null;

  install(): void {
    vi.stubGlobal('PublicKeyCredential', { isUserVerifyingPlatformAuthenticatorAvailable: async () => this.platform });
    Object.defineProperty(navigator, 'credentials', {
      configurable: true,
      value: {
        create: async ({ publicKey }: CredentialCreationOptions) => {
          this.check();
          this.created.push(publicKey!);
          return {
            id: 'AQID',
            rawId: bytes(1, 2, 3),
            type: 'public-key',
            authenticatorAttachment: 'platform',
            response: { clientDataJSON: bytes(0x7b, 0x7d), attestationObject: bytes(0xa1, 0xff, 0xfe), getTransports: () => ['internal'] },
            getClientExtensionResults: () => ({}),
          };
        },
        get: async ({ publicKey }: CredentialRequestOptions) => {
          this.check();
          this.requested.push(publicKey!);
          return {
            id: 'AQID',
            rawId: bytes(1, 2, 3),
            type: 'public-key',
            authenticatorAttachment: 'platform',
            response: {
              clientDataJSON: bytes(0x7b, 0x7d),
              authenticatorData: bytes(0x49, 0x96),
              signature: bytes(0x30, 0x45, 0xfb),
              userHandle: bytes(0x75),
            },
            getClientExtensionResults: () => ({}),
          };
        },
      },
    });
  }

  uninstall(): void {
    vi.stubGlobal('PublicKeyCredential', undefined);
    delete (navigator as { credentials?: unknown }).credentials;
  }

  private check() {
    const refusal = this.refuse;
    this.refuse = null;
    if (refusal) throw refusal;
  }
}

export const READ_BACK =
  "To confirm for Baba: send a cashless claim of ₹1,60,000 to the insurer for Demo Hospital, create a payment link of ₹20,000 to the hospital, and take a loan of ₹30,000, paid to the hospital (ref SYN-GAP-3M). Say 'haan, approve' and the amounts: ₹20,000 and ₹30,000 and ₹1,60,000.";

/** A synthetic Money SOS approval waiting for its Key Fact Statement, approved by the signed-in user (Rahul). */
export function approvalView(overrides: Partial<ApprovalView> = {}): ApprovalView {
  return {
    id: 'apv-1',
    case_id: 'case-1',
    kind: 'money_sos',
    status: 'awaiting_kfs',
    read_back: READ_BACK,
    amounts: ['20000.00', '30000.00', '160000.00'],
    needs_kfs: true,
    kfs: {
      product: 'Exact-gap plan',
      principal: '30000.00',
      annual_rate_pct: '14',
      months: 3,
      emi: '10234.00',
      total_interest: '702.00',
      processing_fee: '300.00',
      extra_cost: '1002.00',
      disburse_to: 'hospital',
      offer_id: 'SYN-GAP-3M',
      offer_evidence: { source: 'mcp:lender', source_ref: 'lender.get_offers#SYN-GAP-3M', observed_at: '2026-12-08T20:40:00+00:00' },
    },
    kfs_acknowledged: false,
    required_approver_user_id: me.id,
    actor_user_id: me.id,
    spoken_attempts: 0,
    max_spoken_attempts: 3,
    bundle_hash: '5d51054fe0cdc3abbe8e0e599b124b6219f1d4b1d986e9454ece4957989d0d60',
    expires_at: '2026-12-09T20:50:00Z',
    intents: [],
    ...overrides,
  };
}

export const WEB_DEVICE: ApprovalDevice = {
  id: 'dev-web-1',
  platform: 'web',
  label: 'Web · Chrome',
  status: 'active',
  created_at: '2026-12-02T09:00:00Z',
  last_used_at: null,
  attestation: { provided: false },
};

/** The API's approval endpoints over one approval, moving through its states as the real one does. */
export function approvalServer(start: ApprovalView, result: unknown) {
  let view = start;
  const devices: ApprovalDevice[] = [];
  const set = (patch: Partial<ApprovalView>) => (view = { ...view, ...patch });
  return {
    get view() {
      return view;
    },
    set,
    devices,
    routes: {
      'GET /approvals/devices': () => devices,
      'POST /approvals/devices/challenge': {
        challenge: 'reg-challenge',
        webauthn: {
          rp: { id: 'localhost', name: 'FinSaathi' },
          user: { id: 'dXNlcg', name: 'rahul', displayName: 'Rahul' },
          challenge: 'cmVn',
          pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
          timeout: 60000,
          excludeCredentials: [{ id: 'BAUG', type: 'public-key' }],
          authenticatorSelection: { residentKey: 'preferred', userVerification: 'required' },
          attestation: 'none',
        },
        expires_at: '2026-12-09T20:45:00Z',
      },
      'POST /approvals/devices': (call: Call) => {
        const device = { ...WEB_DEVICE, label: (call.body as { label: string }).label };
        devices.push(device);
        return device;
      },
      'DELETE /approvals/devices/:id': (_call: Call, params: Record<string, string>) => {
        const device = devices.find((item) => item.id === params.id)!;
        device.status = 'revoked';
        return device;
      },
      'GET /approvals/:id': () => view,
      'POST /approvals/:id/kfs': () => set({ status: 'awaiting_spoken', kfs_acknowledged: true }),
      'POST /approvals/:id/challenge': {
        challenge: 'sign-challenge',
        bundle_hash: start.bundle_hash,
        payload: 'c2lnbg==',
        webauthn: {
          challenge: 'c2lnbg',
          rpId: 'localhost',
          allowCredentials: [{ id: 'AQID', type: 'public-key', transports: ['internal'] }],
          userVerification: 'required',
          timeout: 60000,
        },
        expires_at: '2026-12-09T20:45:00Z',
      },
      'POST /approvals/:id/signature': () => ({ status: 'executed', approval: set({ status: 'executed' }), result }),
    },
  };
}
