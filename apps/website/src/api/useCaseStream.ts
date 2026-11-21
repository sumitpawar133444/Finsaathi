import { useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

import { getAccessToken, refreshSession, socketUrl } from './client';
import type { CaseView } from './types';

export type StreamState = 'connecting' | 'live' | 'reconnecting' | 'closed';

const NOT_SIGNED_IN = 4401;
const NOT_FOUND = 4404;

/**
 * Keeps ['case', id] in the query cache up to date from WS /ws/cases/{id}. The token travels as a subprotocol
 * (`saathi.bearer, <token>`), never in the URL.
 */
export function useCaseStream(caseId: string | undefined): StreamState {
  const queryClient = useQueryClient();
  const [state, setState] = useState<StreamState>('connecting');

  useEffect(() => {
    if (!caseId || typeof WebSocket === 'undefined') return;
    let socket: WebSocket | null = null;
    let stopped = false;
    let attempt = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const connect = () => {
      const token = getAccessToken();
      if (!token) {
        setState('closed');
        return;
      }
      socket = new WebSocket(socketUrl(`/ws/cases/${caseId}`), ['saathi.bearer', token]);
      socket.onopen = () => {
        attempt = 0;
        setState('live');
      };
      socket.onmessage = (event) => {
        try {
          const message = JSON.parse(String(event.data)) as { type?: string; case?: CaseView };
          if (message.type === 'case' && message.case) queryClient.setQueryData(['case', caseId], message.case);
        } catch {
          // Ignore anything that is not a case update.
        }
      };
      socket.onclose = async (event) => {
        if (stopped) return;
        if (event.code === NOT_FOUND) {
          setState('closed');
          return;
        }
        if (event.code === NOT_SIGNED_IN && !(await refreshSession())) {
          setState('closed');
          return;
        }
        setState('reconnecting');
        attempt += 1;
        timer = setTimeout(connect, Math.min(15000, 1000 * 2 ** Math.min(attempt, 4)));
      };
    };

    connect();
    const ping = setInterval(() => socket?.readyState === WebSocket.OPEN && socket.send('ping'), 25000);
    return () => {
      stopped = true;
      clearTimeout(timer);
      clearInterval(ping);
      socket?.close();
    };
  }, [caseId, queryClient]);

  return state;
}
