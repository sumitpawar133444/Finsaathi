// Passkeys (WebAuthn) for approvals on the web. The API sends the options as JSON with base64url fields and wants
// the credential back the same way. User verification (fingerprint, face or screen lock) is required by the API's
// options; the browser enforces it and the API checks the flag.

import type { PasskeyAssertion, PasskeyRegistration } from '../api/types';

export function base64urlToBuffer(value: string): ArrayBuffer {
  const base64 = value.replace(/-/g, '+').replace(/_/g, '/');
  const binary = atob(base64 + '='.repeat((4 - (base64.length % 4)) % 4));
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) bytes[i] = binary.charCodeAt(i);
  return bytes.buffer;
}

export function bufferToBase64url(buffer: ArrayBuffer | ArrayBufferView): string {
  const bytes = ArrayBuffer.isView(buffer)
    ? new Uint8Array(buffer.buffer, buffer.byteOffset, buffer.byteLength)
    : new Uint8Array(buffer);
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  return btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function descriptor(item: PublicKeyCredentialDescriptorJSON): PublicKeyCredentialDescriptor {
  return {
    type: item.type as PublicKeyCredentialType,
    id: base64urlToBuffer(item.id),
    transports: item.transports as AuthenticatorTransport[] | undefined,
  };
}

export function creationOptions(json: PublicKeyCredentialCreationOptionsJSON): PublicKeyCredentialCreationOptions {
  if (typeof PublicKeyCredential.parseCreationOptionsFromJSON === 'function') {
    return PublicKeyCredential.parseCreationOptionsFromJSON(json);
  }
  return {
    rp: json.rp,
    user: { name: json.user.name, displayName: json.user.displayName, id: base64urlToBuffer(json.user.id) },
    challenge: base64urlToBuffer(json.challenge),
    pubKeyCredParams: json.pubKeyCredParams,
    timeout: json.timeout,
    excludeCredentials: json.excludeCredentials?.map(descriptor),
    authenticatorSelection: json.authenticatorSelection,
    attestation: json.attestation as AttestationConveyancePreference | undefined,
    extensions: json.extensions as AuthenticationExtensionsClientInputs | undefined,
  };
}

export function requestOptions(json: PublicKeyCredentialRequestOptionsJSON): PublicKeyCredentialRequestOptions {
  if (typeof PublicKeyCredential.parseRequestOptionsFromJSON === 'function') {
    return PublicKeyCredential.parseRequestOptionsFromJSON(json);
  }
  return {
    challenge: base64urlToBuffer(json.challenge),
    timeout: json.timeout,
    rpId: json.rpId,
    allowCredentials: json.allowCredentials?.map(descriptor),
    userVerification: json.userVerification as UserVerificationRequirement | undefined,
    extensions: json.extensions as AuthenticationExtensionsClientInputs | undefined,
  };
}

/** toJSON() where the browser has it (some password-manager extensions hand back credentials without it). */
function credentialJSON<T>(credential: PublicKeyCredential): T | null {
  return typeof credential.toJSON === 'function' ? (credential.toJSON() as T) : null;
}

function extensionResults(credential: PublicKeyCredential): AuthenticationExtensionsClientOutputsJSON {
  return credential.getClientExtensionResults() as AuthenticationExtensionsClientOutputsJSON;
}

export function registrationJSON(credential: PublicKeyCredential): PasskeyRegistration {
  const json = credentialJSON<RegistrationResponseJSON>(credential);
  const response = credential.response as AuthenticatorAttestationResponse;
  return {
    id: credential.id,
    rawId: json?.rawId ?? bufferToBase64url(credential.rawId),
    type: 'public-key',
    response: {
      clientDataJSON: json?.response.clientDataJSON ?? bufferToBase64url(response.clientDataJSON),
      attestationObject: json?.response.attestationObject ?? bufferToBase64url(response.attestationObject),
      transports: json?.response.transports ?? response.getTransports?.(),
    },
    clientExtensionResults: json?.clientExtensionResults ?? extensionResults(credential),
    authenticatorAttachment: credential.authenticatorAttachment ?? undefined,
  };
}

function assertionJSON(credential: PublicKeyCredential): PasskeyAssertion {
  const json = credentialJSON<AuthenticationResponseJSON>(credential);
  const response = credential.response as AuthenticatorAssertionResponse;
  const userHandle = json ? json.response.userHandle : response.userHandle ? bufferToBase64url(response.userHandle) : undefined;
  return {
    id: credential.id,
    rawId: json?.rawId ?? bufferToBase64url(credential.rawId),
    type: 'public-key',
    response: {
      clientDataJSON: json?.response.clientDataJSON ?? bufferToBase64url(response.clientDataJSON),
      authenticatorData: json?.response.authenticatorData ?? bufferToBase64url(response.authenticatorData),
      signature: json?.response.signature ?? bufferToBase64url(response.signature),
      ...(userHandle ? { userHandle } : {}),
    },
    clientExtensionResults: json?.clientExtensionResults ?? extensionResults(credential),
  };
}

/** A new passkey on this device, for POST /approvals/devices. */
export async function createPasskey(options: PublicKeyCredentialCreationOptionsJSON): Promise<PasskeyRegistration> {
  const credential = await navigator.credentials.create({ publicKey: creationOptions(options) });
  if (!(credential && 'rawId' in credential)) throw new DOMException('No passkey was made.', 'NotAllowedError');
  return registrationJSON(credential as PublicKeyCredential);
}

/** The passkey's signature over an approval's challenge, for POST /approvals/{id}/signature. */
export async function getPasskeyAssertion(options: PublicKeyCredentialRequestOptionsJSON): Promise<PasskeyAssertion> {
  const credential = await navigator.credentials.get({ publicKey: requestOptions(options) });
  if (!(credential && 'rawId' in credential)) throw new DOMException('No passkey was used.', 'NotAllowedError');
  return assertionJSON(credential as PublicKeyCredential);
}

/** This browser can make and use a passkey that checks it is the user (fingerprint, face or screen lock). */
export async function passkeysSupported(): Promise<boolean> {
  if (typeof window === 'undefined' || typeof window.PublicKeyCredential === 'undefined' || !navigator.credentials) {
    return false;
  }
  try {
    return await PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
  } catch {
    return false;
  }
}

export type PasskeyProblem = 'cancelled' | 'exists' | 'failed';

/** Why the browser refused: the user cancelled or it timed out, the device already has one, or anything else. */
export function passkeyProblem(error: unknown): PasskeyProblem | null {
  if (!(error instanceof DOMException)) return null;
  if (error.name === 'NotAllowedError' || error.name === 'AbortError') return 'cancelled';
  if (error.name === 'InvalidStateError') return 'exists';
  return 'failed';
}
