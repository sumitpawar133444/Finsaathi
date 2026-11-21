import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';

import type { Locale } from '../lib/format';
import { hasMessages, loadMessages, LOCALES, translate, type Params } from './messages';

const STORAGE_KEY = 'saathi.locale';

interface I18n {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: string, params?: Params) => string;
}

const I18nContext = createContext<I18n | null>(null);

/** Saathi's server languages include "hinglish", which the website shows in English. */
export function toLocale(language: string | null | undefined): Locale {
  return LOCALES.includes(language as Locale) ? (language as Locale) : 'en';
}

/** The visitor's saved language, else the browser's. */
export function initialLocale(): Locale {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) return toLocale(saved);
  } catch {
    // Storage can be blocked; fall back to the browser's language.
  }
  const browser = typeof navigator === 'undefined' ? 'en' : navigator.language.slice(0, 2);
  return toLocale(browser);
}

export function hasSavedLocale(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) !== null;
  } catch {
    return false;
  }
}

export function I18nProvider({
  children,
  locale: fixed,
  startLocale,
}: {
  children: ReactNode;
  locale?: Locale;
  /** Render this first (to match prerendered HTML), then switch to the visitor's own choice. */
  startLocale?: Locale;
}) {
  const [locale, setLocaleState] = useState<Locale>(() => {
    const wanted = fixed ?? startLocale ?? initialLocale();
    return hasMessages(wanted) ? wanted : 'en';
  });
  const requested = useRef(locale);

  /** Switches once the language's strings are here; the latest request wins. */
  const show = useCallback((next: Locale) => {
    requested.current = next;
    loadMessages(next).then(
      () => requested.current === next && setLocaleState(next),
      () => undefined, // Offline: stay in the language already shown.
    );
  }, []);

  useEffect(() => {
    show(fixed ?? initialLocale());
  }, [fixed, show]);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const setLocale = useCallback(
    (next: Locale) => {
      show(next);
      try {
        localStorage.setItem(STORAGE_KEY, next);
      } catch {
        // Not saved; the choice still applies to this visit.
      }
    },
    [show],
  );

  const value = useMemo<I18n>(
    () => ({ locale, setLocale, t: (key, params) => translate(locale, key, params) }),
    [locale, setLocale],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const context = useContext(I18nContext);
  if (!context) throw new Error('useI18n needs <I18nProvider>');
  return context;
}
