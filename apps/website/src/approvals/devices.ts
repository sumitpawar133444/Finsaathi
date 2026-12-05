// Approval devices on the web: a passkey made in this browser, registered with the API (GET/POST /approvals/devices).

import { useEffect, useState } from 'react';

import { api } from '../api/endpoints';
import type { ApprovalDevice } from '../api/types';
import { createPasskey, passkeysSupported, type PasskeyProblem } from './webauthn';

export const DEVICES_KEY = ['approval-devices'];

/** What to tell the user when the browser refused a passkey. */
export const PASSKEY_PROBLEMS: Record<PasskeyProblem, string> = {
  cancelled: 'webApprovalPasskeyCancelled',
  exists: 'webApprovalPasskeyExists',
  failed: 'webApprovalPasskeyFailed',
};

const THIS_BROWSER = 'saathi.approvalDevice';

/** Makes a passkey here and registers it; this browser then signs with it. */
export async function registerPasskey(): Promise<ApprovalDevice> {
  const { challenge, webauthn } = await api.approvalDeviceChallenge();
  const credential = await createPasskey(webauthn);
  const device = await api.registerApprovalDevice(challenge, credential);
  localStorage.setItem(THIS_BROWSER, device.id);
  return device;
}

export function isThisBrowser(device: ApprovalDevice): boolean {
  return device.id === localStorage.getItem(THIS_BROWSER);
}

/** The active web passkey made in this browser, else any active web passkey (it may sync, e.g. iCloud Keychain). */
export function webDevice(devices: ApprovalDevice[]): ApprovalDevice | undefined {
  const active = devices.filter((device) => device.platform === 'web' && device.status === 'active');
  return active.find(isThisBrowser) ?? active[0];
}

/** Null while the browser is asked. */
export function usePasskeySupport(): boolean | null {
  const [supported, setSupported] = useState<boolean | null>(null);
  useEffect(() => {
    let live = true;
    void passkeysSupported().then((ok) => live && setSupported(ok));
    return () => {
      live = false;
    };
  }, []);
  return supported;
}
