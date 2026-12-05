import { afterEach, describe, expect, it, vi } from 'vitest';

import { FakePasskeys } from '../test/approvalFakes';
import {
  base64urlToBuffer,
  bufferToBase64url,
  createPasskey,
  creationOptions,
  getPasskeyAssertion,
  passkeyProblem,
  passkeysSupported,
  registrationJSON,
  requestOptions,
} from './webauthn';

const list = (buffer: BufferSource | undefined) => [...new Uint8Array(buffer as ArrayBuffer)];

const CREATION: PublicKeyCredentialCreationOptionsJSON = {
  rp: { id: 'localhost', name: 'FinSaathi' },
  user: { id: 'dXNlcg', name: 'rahul', displayName: 'Rahul' },
  challenge: '-_8',
  pubKeyCredParams: [{ type: 'public-key', alg: -7 }],
  excludeCredentials: [{ id: 'BAUG', type: 'public-key', transports: ['internal'] }],
  authenticatorSelection: { userVerification: 'required' },
};

let passkeys: FakePasskeys | null = null;

afterEach(() => {
  passkeys?.uninstall();
  passkeys = null;
});

describe('base64url', () => {
  it('round-trips bytes with the URL-safe alphabet and no padding', () => {
    const all = Uint8Array.from({ length: 256 }, (_, i) => i);
    const text = bufferToBase64url(all.buffer);
    expect(text).not.toMatch(/[+/=]/);
    expect(list(base64urlToBuffer(text))).toEqual([...all]);
    expect(bufferToBase64url(new Uint8Array([0xfb, 0xff]))).toBe('-_8');
    expect(list(base64urlToBuffer('-_8'))).toEqual([0xfb, 0xff]);
    expect(bufferToBase64url(new Uint8Array([1, 2, 3, 4, 5]).subarray(1, 4))).toBe('AgME');
    expect(bufferToBase64url(new ArrayBuffer(0))).toBe('');
  });
});

describe('options from the API', () => {
  it('turns the base64url challenge, user id and credential ids into bytes when the browser cannot parse JSON', () => {
    passkeys = new FakePasskeys();
    passkeys.install();
    const options = creationOptions(CREATION);
    expect(list(options.challenge)).toEqual([0xfb, 0xff]);
    expect(list(options.user.id)).toEqual([...'user'].map((c) => c.charCodeAt(0)));
    expect(options.user.name).toBe('rahul');
    expect(list(options.excludeCredentials![0].id)).toEqual([4, 5, 6]);
    expect(options.excludeCredentials![0].transports).toEqual(['internal']);
    expect(options.authenticatorSelection?.userVerification).toBe('required');

    const request = requestOptions({
      challenge: 'c2lnbg',
      allowCredentials: [{ id: 'AQID', type: 'public-key' }],
      userVerification: 'required',
    });
    expect(list(request.challenge)).toEqual([...'sign'].map((c) => c.charCodeAt(0)));
    expect(list(request.allowCredentials![0].id)).toEqual([1, 2, 3]);
    expect(request.userVerification).toBe('required');
  });

  it("uses the browser's own JSON parsing when it has it", () => {
    const parsed = { challenge: new ArrayBuffer(1) } as PublicKeyCredentialCreationOptions;
    const parseCreationOptionsFromJSON = vi.fn(() => parsed);
    vi.stubGlobal('PublicKeyCredential', { parseCreationOptionsFromJSON });
    expect(creationOptions(CREATION)).toBe(parsed);
    expect(parseCreationOptionsFromJSON).toHaveBeenCalledWith(CREATION);
    vi.stubGlobal('PublicKeyCredential', undefined);
  });
});

describe('credentials to the API', () => {
  it('a new passkey goes back as base64url JSON', async () => {
    passkeys = new FakePasskeys();
    passkeys.install();
    expect(await createPasskey(CREATION)).toEqual({
      id: 'AQID',
      rawId: 'AQID',
      type: 'public-key',
      response: { clientDataJSON: 'e30', attestationObject: 'of_-', transports: ['internal'] },
      clientExtensionResults: {},
      authenticatorAttachment: 'platform',
    });
    expect(list(passkeys.created[0].challenge)).toEqual([0xfb, 0xff]);
  });

  it('a signature goes back as base64url JSON', async () => {
    passkeys = new FakePasskeys();
    passkeys.install();
    expect(await getPasskeyAssertion({ challenge: 'c2lnbg', userVerification: 'required' })).toEqual({
      id: 'AQID',
      rawId: 'AQID',
      type: 'public-key',
      response: { clientDataJSON: 'e30', authenticatorData: 'SZY', signature: 'MEX7', userHandle: 'dQ' },
      clientExtensionResults: {},
    });
  });

  it("keeps only the API's fields from the browser's toJSON()", () => {
    const credential = {
      id: 'AQID',
      rawId: new ArrayBuffer(0),
      authenticatorAttachment: 'cross-platform',
      response: {},
      getClientExtensionResults: () => ({}),
      toJSON: () => ({
        id: 'AQID',
        rawId: 'AQID',
        type: 'public-key',
        response: {
          clientDataJSON: 'e30',
          attestationObject: 'o2N',
          authenticatorData: 'SZY',
          publicKey: 'MFkw',
          publicKeyAlgorithm: -7,
          transports: ['hybrid'],
        },
        clientExtensionResults: { credProps: { rk: true } },
      }),
    } as unknown as PublicKeyCredential;
    expect(registrationJSON(credential)).toEqual({
      id: 'AQID',
      rawId: 'AQID',
      type: 'public-key',
      response: { clientDataJSON: 'e30', attestationObject: 'o2N', transports: ['hybrid'] },
      clientExtensionResults: { credProps: { rk: true } },
      authenticatorAttachment: 'cross-platform',
    });
  });

  it('a cancelled prompt and an existing passkey are told apart', async () => {
    passkeys = new FakePasskeys();
    passkeys.install();
    passkeys.refuse = new DOMException('The operation either timed out or was not allowed.', 'NotAllowedError');
    const cancelled = await createPasskey(CREATION).catch((error: unknown) => error);
    expect(passkeyProblem(cancelled)).toBe('cancelled');
    expect(passkeyProblem(new DOMException('', 'InvalidStateError'))).toBe('exists');
    expect(passkeyProblem(new DOMException('', 'SecurityError'))).toBe('failed');
    expect(passkeyProblem(new Error('network'))).toBeNull();
  });
});

describe('passkeysSupported', () => {
  it('needs WebAuthn and a user-verifying platform authenticator', async () => {
    expect(await passkeysSupported()).toBe(false);
    passkeys = new FakePasskeys();
    passkeys.install();
    expect(await passkeysSupported()).toBe(true);
    passkeys.platform = false;
    expect(await passkeysSupported()).toBe(false);
  });
});
