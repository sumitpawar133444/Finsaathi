import { render } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { vi } from 'vitest';

import alerts from '../../../mobile/test/fixtures/api/alerts.json';
import consents from '../../../mobile/test/fixtures/api/consents.json';
import templates from '../../../mobile/test/fixtures/api/consent_templates.json';
import family from '../../../mobile/test/fixtures/api/family_rahul.json';
import goals from '../../../mobile/test/fixtures/api/goals.json';
import me from '../../../mobile/test/fixtures/api/me.json';
import readiness from '../../../mobile/test/fixtures/api/readiness.json';
import { makeQueryClient, Providers, routes } from '../App';
import type { Locale } from '../lib/format';

export interface Call {
  method: string;
  path: string;
  query: Record<string, string>;
  body: unknown;
  headers: Record<string, string>;
}

type Reply = unknown | ((call: Call, params: Record<string, string>) => unknown);

/** Synthetic 14-day projection shaped like GET /cashflow: ₹11,000 falling ₹400 a day, the ₹14,200 EMI on 5 Dec. */
function cashflowDays() {
  let balance = 11000;
  return Array.from({ length: 14 }, (_, i) => {
    const date = `2026-12-${String(3 + i).padStart(2, '0')}`;
    balance -= 400;
    if (i === 3) balance -= 14200;
    if (i === 7) balance += 92000;
    return {
      date,
      balance: `${balance.toFixed(2)}`,
      emis: i === 2 ? [{ label: 'Demo Home Finance', category: 'emi', amount: '14200.00' }] : [],
      credits: i === 7 ? [{ label: 'Demo Employer', category: 'salary', amount: '92000.00' }] : [],
    };
  });
}

export const CASHFLOW = {
  horizon_days: 14,
  accounts: [
    {
      account_id: '7c1d1f04-0000-4000-8000-000000004821',
      account_label: 'salary account',
      masked_number: 'XXXXXXXX4821',
      as_of: '2026-12-02',
      daily_spend: '400.00',
      days: cashflowDays(),
      source: 'core.signals.cashflow_forecast',
      facts: [
        {
          key: 'starting_balance',
          label: 'Balance',
          value: '11000.00',
          source: 'mock_aa',
          source_ref: 'statement 2026-12-02',
          observed_at: '2026-12-02T09:00:00Z',
        },
      ],
    },
  ],
};

export const SIGNED_IN: Record<string, Reply> = {
  'POST /auth/refresh': { access_token: 'test-access', refresh_token: null, expires_in: 900, user: me, needs_profile: false },
  'GET /me': me,
  'GET /alerts': alerts,
  'GET /readiness': readiness,
  'GET /family': family,
  'GET /aa/consents': consents,
  'GET /aa/templates': templates,
  'GET /cases': [],
  'GET /money-owed': [],
  'GET /appeals': [],
  'GET /cashflow': CASHFLOW,
  'GET /goals': goals,
  'GET /dev/clock': { mode: 'frozen', now: '2026-12-02T14:00:00Z', now_ist: '2026-12-02T19:30:00+05:30', offset_seconds: 0 },
  // Not a demo person.
  'GET /demo': () => status(404, { detail: 'Not found' }),
};

/** A status other than 200, e.g. `status(401, { detail: 'Sign in first.' })`. */
export function status(code: number, body: unknown = {}): Response {
  return new Response(JSON.stringify(body), { status: code, headers: { 'content-type': 'application/json' } });
}

function matcher(key: string): { method: string; pattern: RegExp; names: string[] } {
  const [method, path] = key.split(' ');
  const names: string[] = [];
  const pattern = new RegExp(`^${path.replace(/:(\w+)/g, (_, name: string) => (names.push(name), '([^/]+)'))}$`);
  return { method, pattern, names };
}

/** XMLHttpRequest (uploads with progress) answered by the faked fetch, with one progress event at 100%. */
class FakeXhr {
  status = 0;
  responseText = '';
  upload: { onprogress: ((event: { lengthComputable: boolean; loaded: number; total: number }) => void) | null } = { onprogress: null };
  onload: (() => void) | null = null;
  onerror: (() => void) | null = null;
  private method = 'GET';
  private url = '';
  private headers: Record<string, string> = {};
  private responseHeaders = new Headers();

  open(method: string, url: string) {
    this.method = method;
    this.url = url;
  }

  setRequestHeader(name: string, value: string) {
    this.headers[name] = value;
  }

  getResponseHeader(name: string): string | null {
    return this.responseHeaders.get(name);
  }

  send(body: XMLHttpRequestBodyInit | null) {
    fetch(this.url, { method: this.method, headers: this.headers, body }).then(
      async (response) => {
        this.upload.onprogress?.({ lengthComputable: true, loaded: 1, total: 1 });
        this.status = response.status;
        this.responseHeaders = response.headers;
        this.responseText = await response.text();
        this.onload?.();
      },
      () => this.onerror?.(),
    );
  }
}

/** Replaces fetch (and XMLHttpRequest) with the given routes (relative to /api). Unknown routes fail loudly with 599. */
export function fakeApi(routes: Record<string, Reply>): Call[] {
  vi.stubGlobal('XMLHttpRequest', FakeXhr);
  const calls: Call[] = [];
  const table = Object.entries(routes).map(([key, reply]) => ({ ...matcher(key), reply }));
  vi.stubGlobal('fetch', async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), 'http://localhost');
    const path = url.pathname.replace(/^\/api/, '');
    const method = (init.method ?? 'GET').toUpperCase();
    let body: unknown = init.body;
    if (typeof body === 'string') body = JSON.parse(body);
    const query = Object.fromEntries(url.searchParams);
    const call: Call = { method, path, query, body, headers: (init.headers ?? {}) as Record<string, string> };
    calls.push(call);
    for (const route of table) {
      const match = route.method === method ? route.pattern.exec(path) : null;
      if (!match) continue;
      const params = Object.fromEntries(route.names.map((name, i) => [name, match[i + 1]]));
      const result: unknown = typeof route.reply === 'function' ? await route.reply(call, params) : route.reply;
      if (result instanceof Response) return result;
      if (result === undefined) return new Response(null, { status: 204 });
      return new Response(JSON.stringify(result), { status: 200, headers: { 'content-type': 'application/json' } });
    }
    return status(599, { detail: `No fake for ${method} ${path}` });
  });
  return calls;
}

export function renderAt(path: string, locale: Locale = 'en') {
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  const client = makeQueryClient();
  client.setDefaultOptions({ queries: { retry: false, staleTime: Infinity }, mutations: { retry: false } });
  const view = render(
    <Providers client={client} locale={locale}>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { ...view, router };
}
