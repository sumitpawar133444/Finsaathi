// Voice consent (M15): before the first voice use (the microphone or Listen), Saathi explains that the recording or the
// text goes to Sarvam AI for processing and that Saathi doesn't store the audio, and asks once. The answer is kept in
// this browser and sent with every voice request (the API refuses an external provider without it); Settings shows
// and withdraws it.

import { useCallback, useSyncExternalStore } from 'react';

import { useI18n } from '../i18n/I18nProvider';
import { useConfirm } from './feedback';

const KEY = 'saathi.voiceConsent';
const listeners = new Set<() => void>();

function stored(): boolean {
  try {
    return localStorage.getItem(KEY) === 'yes';
  } catch {
    return false;
  }
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function setVoiceConsent(allowed: boolean): void {
  try {
    if (allowed) localStorage.setItem(KEY, 'yes');
    else localStorage.removeItem(KEY);
  } catch {
    // Storage blocked: the question comes back next time.
  }
  listeners.forEach((listener) => listener());
}

export function useVoiceConsent() {
  const { t } = useI18n();
  const confirm = useConfirm();
  const allowed = useSyncExternalStore(subscribe, stored, () => false);

  /** True when the user has agreed, now or before. */
  const ask = useCallback(async (): Promise<boolean> => {
    if (stored()) return true;
    const ok = await confirm({
      title: t('webVoiceConsentTitle'),
      body: t('webVoiceConsentBody'),
      confirmLabel: t('webVoiceConsentAllow'),
      cancelLabel: t('webVoiceConsentDecline'),
    });
    if (ok) setVoiceConsent(true);
    return ok;
  }, [confirm, t]);

  const revoke = useCallback(() => setVoiceConsent(false), []);

  return { allowed, ask, revoke };
}
