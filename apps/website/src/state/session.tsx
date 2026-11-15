import { useQueryClient } from '@tanstack/react-query';
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { Lock } from 'lucide-react';
import { Link, Navigate, useLocation } from 'react-router';

import { onSignedOut, refreshSession, setAccessToken } from '../api/client';
import { api } from '../api/endpoints';
import type { AuthResult, Me } from '../api/types';
import { Spinner } from '../components/ui';
import { dsButton } from '../ds/core';
import { config } from '../lib/config';
import { hasSavedLocale, toLocale, useI18n } from '../i18n/I18nProvider';

type Status = 'loading' | 'signedOut' | 'signedIn';

interface Session {
  status: Status;
  user: Me | null;
  signedIn: (result: AuthResult) => void;
  setUser: (user: Me) => void;
  /** `idle`: signed out for inactivity (design system §9), which shows its own message. */
  signOut: (reason?: 'idle') => Promise<void>;
  /** The session ended on its own (expired, or signed out elsewhere). */
  expired: boolean;
  /** The last sign-out was for inactivity. */
  idle: boolean;
}

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const { setLocale } = useI18n();
  const [status, setStatus] = useState<Status>('loading');
  const [user, setUserState] = useState<Me | null>(null);
  const [expired, setExpired] = useState(false);
  const [idle, setIdle] = useState(false);

  const adoptLanguage = useCallback(
    (me: Me) => {
      if (!hasSavedLocale()) setLocale(toLocale(me.language));
    },
    [setLocale],
  );

  useEffect(() => {
    let cancelled = false;
    onSignedOut(() => {
      setUserState(null);
      setStatus('signedOut');
      setExpired(true);
      queryClient.clear();
    });
    (async () => {
      const restored = await refreshSession();
      if (!restored) {
        if (!cancelled) setStatus('signedOut');
        return;
      }
      try {
        const me = await api.me();
        if (cancelled) return;
        setUserState(me);
        adoptLanguage(me);
        setStatus('signedIn');
      } catch {
        if (!cancelled) setStatus('signedOut');
      }
    })();
    return () => {
      cancelled = true;
      onSignedOut(null);
    };
  }, [adoptLanguage, queryClient]);

  const value = useMemo<Session>(
    () => ({
      status,
      user,
      expired,
      idle,
      signedIn(result) {
        setAccessToken(result.access_token);
        setUserState(result.user);
        adoptLanguage(result.user);
        setExpired(false);
        setIdle(false);
        setStatus('signedIn');
      },
      setUser: setUserState,
      async signOut(reason) {
        try {
          await api.logout();
        } catch {
          // Signed out here regardless; the refresh cookie is cleared or expires on its own.
        } finally {
          queryClient.clear();
          setUserState(null);
          setIdle(reason === 'idle');
          setStatus('signedOut');
        }
      },
    }),
    [status, user, expired, idle, adoptLanguage, queryClient],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const session = useContext(SessionContext);
  if (!session) throw new Error('useSession needs <SessionProvider>');
  return session;
}

/** The signed-in user. Only use under <RequireSession>. */
export function useMe(): Me {
  const { user } = useSession();
  if (!user) throw new Error('useMe outside a signed-in page');
  return user;
}

export function RequireSession({ children }: { children: ReactNode }) {
  const { status, idle } = useSession();
  const location = useLocation();
  if (status === 'loading') {
    return (
      <div className="grid min-h-screen place-items-center">
        <Spinner />
      </div>
    );
  }
  if (status === 'signedOut') {
    const next = `/login?next=${encodeURIComponent(`${location.pathname}${location.search}`)}`;
    return idle ? <SignedOutForSafety login={next} /> : <Navigate to={next} replace />;
  }
  return <>{children}</>;
}

/** §9: after the idle timeout the page says why, rather than dropping the person on the log-in form. */
function SignedOutForSafety({ login }: { login: string }) {
  const { t } = useI18n();
  return (
    <main id="main" className="grid min-h-dvh place-items-center bg-night px-6 text-white">
      <div className="max-w-md text-center">
        <span className="mx-auto mb-6 grid size-14 place-items-center rounded-full bg-night-2 text-cyan" aria-hidden>
          <Lock size={26} strokeWidth={1.8} />
        </span>
        <h1 className="font-display text-[34px] leading-[1.1] font-bold wdth-86">{t('idleTitle')}</h1>
        <p className="mt-3 text-on-night-body">{t('idleBody', { minutes: config.idleMinutes })}</p>
        <Link to={login} className={dsButton('cyan', 'md', 'mt-8 w-full')}>
          {t('idleLogIn')}
        </Link>
      </div>
    </main>
  );
}
