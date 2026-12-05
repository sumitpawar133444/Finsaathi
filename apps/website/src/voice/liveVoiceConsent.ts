// Live voice consent: before the first live conversation, Saathi explains that what the user says streams to Google's
// Gemini on Google Cloud (which may process it outside India) and that Saathi keeps neither the audio nor the
// transcript, and asks once. Kept in this browser; Settings shows and withdraws it.

import { useCallback, useSyncExternalStore } from 'react';

import { useConfirm } from '../components/feedback';
import { useI18n } from '../i18n/I18nProvider';

const KEY = 'saathi.liveVoiceConsent';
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

export function setLiveVoiceConsent(allowed: boolean): void {
  try {
    if (allowed) localStorage.setItem(KEY, 'yes');
    else localStorage.removeItem(KEY);
  } catch {
    // Storage blocked: the question comes back next time.
  }
  listeners.forEach((listener) => listener());
}

export function useLiveVoiceConsent() {
  const { t } = useI18n();
  const confirm = useConfirm();
  const allowed = useSyncExternalStore(subscribe, stored, () => false);

  /** True when the user has agreed, now or before. */
  const ask = useCallback(async (): Promise<boolean> => {
    if (stored()) return true;
    const ok = await confirm({
      title: t('liveVoiceConsentTitle'),
      body: t('liveVoiceConsentBody'),
      confirmLabel: t('liveVoiceConsentAllow'),
      cancelLabel: t('liveVoiceConsentDecline'),
    });
    if (ok) setLiveVoiceConsent(true);
    return ok;
  }, [confirm, t]);

  const revoke = useCallback(() => setLiveVoiceConsent(false), []);

  return { allowed, ask, revoke };
}
