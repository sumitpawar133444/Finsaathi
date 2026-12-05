// The public demo: a synthetic family anyone can try without signing up (POST /demo/start). A demo session is an
// ordinary sign-in (the same token and refresh cookie as a verified code); GET /demo says who is who in it.

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback } from 'react';
import { useNavigate } from 'react-router';

import { ApiError, isUnavailable } from '../api/client';
import { api } from '../api/endpoints';
import type { DemoSession, DemoView } from '../api/types';
import type { Params } from '../i18n/messages';
import { useSession } from '../state/session';

export const DEMO_KEY = ['demo'] as const;

/** Whether the landing page offers the demo. Rides out a waking server; any other failure just hides the button. */
export function useDemoAvailable(): boolean {
  const available = useQuery({
    queryKey: ['demo-available'],
    queryFn: api.demoAvailable,
    staleTime: 60_000,
    retry: (count, error) => count < 3 && isUnavailable(error),
  });
  return available.data?.enabled === true;
}

/** The demo the signed-in user belongs to; no data (a 404) for everyone else. */
export function useDemo(): DemoView | undefined {
  return useQuery({ queryKey: DEMO_KEY, queryFn: api.demo }).data;
}

/** Takes a demo session as a sign-in, drops what was cached for whoever was signed in before, and opens Home. */
export function useDemoSignIn(): (result: DemoSession) => void {
  const session = useSession();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  return useCallback(
    (result: DemoSession) => {
      session.signedIn(result);
      queryClient.setQueryData(DEMO_KEY, result.demo);
      void queryClient.resetQueries({ predicate: (query) => query.queryKey[0] !== DEMO_KEY[0] });
      navigate('/app');
    },
    [session, queryClient, navigate],
  );
}

/** Words for a failed /demo/start or /demo/switch (codes: demo_off, rate_limited, demo_full). */
export function demoFailureText(failure: unknown, t: (key: string, params?: Params) => string): string {
  if (!(failure instanceof ApiError)) return t('errorGeneric');
  if (failure.offline) return t('loginOffline');
  if (isUnavailable(failure)) return t('loginServerBusy');
  if (failure.code === 'demo_off') return t('webDemoOff');
  if (failure.code === 'demo_full') return t('webDemoFull');
  if (failure.code === 'rate_limited' || failure.status === 429) {
    return t('webDemoRateLimited', { minutes: Math.max(1, Math.ceil((failure.retryAfter ?? 60) / 60)) });
  }
  return failure.status !== undefined && failure.status >= 500 ? t('errorGeneric') : failure.message;
}
