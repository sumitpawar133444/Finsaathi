import { describe, expect, it, vi } from 'vitest';

import { fakeApi, status } from '../test/harness';
import {
  ApiError,
  errorFrom,
  getAccessToken,
  isUnavailable,
  refreshSession,
  request,
  retryWhileUnavailable,
  setAccessToken,
  socketUrl,
  wakeServer,
} from './client';

describe('socketUrl', () => {
  it('stays on this origin under /api by default', () => {
    const scheme = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    expect(socketUrl('/ws/cases/c1')).toBe(`${scheme}//${window.location.host}/api/ws/cases/c1`);
    expect(socketUrl('/ws/cases/c1', '')).toBe(`${scheme}//${window.location.host}/api/ws/cases/c1`);
  });

  it('goes straight to the API origin when one is configured', () => {
    expect(socketUrl('/ws/cases/c1', 'https://finsaathi-9sh6.onrender.com')).toBe(
      'wss://finsaathi-9sh6.onrender.com/ws/cases/c1',
    );
    expect(socketUrl('/ws/cases/c1', 'http://127.0.0.1:8200')).toBe('ws://127.0.0.1:8200/ws/cases/c1');
  });
});

describe('errors', () => {
  it('reads every shape of FastAPI error', async () => {
    expect((await errorFrom(status(404, { detail: 'No current hospital admission was found for you.' }))).message).toBe(
      'No current hospital admission was found for you.',
    );
    const gateway = await errorFrom(status(403, { detail: { code: 'family_scope', message: 'Baba has not allowed this.' } }));
    expect([gateway.code, gateway.message, gateway.status]).toEqual(['family_scope', 'Baba has not allowed this.', 403]);
    expect((await errorFrom(status(422, { detail: [{ msg: 'Enter a 10-digit Indian mobile number.' }] }))).message).toBe(
      'Enter a 10-digit Indian mobile number.',
    );
  });
});

describe('session', () => {
  it('sends the website header and the bearer token', async () => {
    const calls = fakeApi({ 'GET /me': { id: '1' } });
    setAccessToken('abc');
    await request('GET', '/me');
    expect(calls[0].headers).toMatchObject({ 'X-Saathi-Client': 'web', Authorization: 'Bearer abc' });
  });

  it('refreshes once on a 401 and retries', async () => {
    let first = true;
    const calls = fakeApi({
      'GET /alerts': () => {
        if (first) {
          first = false;
          return status(401, { detail: 'Token expired' });
        }
        return [];
      },
      'POST /auth/refresh': { access_token: 'fresh', refresh_token: null },
    });
    setAccessToken('stale');
    await expect(request('GET', '/alerts')).resolves.toEqual([]);
    expect(calls.map((call) => `${call.method} ${call.path}`)).toEqual(['GET /alerts', 'POST /auth/refresh', 'GET /alerts']);
    expect(calls[2].headers.Authorization).toBe('Bearer fresh');
    expect(calls[1].body).toBeUndefined();
  });

  it('shares one refresh between concurrent callers', async () => {
    const calls = fakeApi({ 'POST /auth/refresh': { access_token: 'fresh' } });
    await Promise.all([refreshSession(), refreshSession(), refreshSession()]);
    expect(calls).toHaveLength(1);
    expect(getAccessToken()).toBe('fresh');
  });

  it('reports a network failure as offline', async () => {
    fakeApi({});
    const failing = globalThis.fetch;
    globalThis.fetch = () => Promise.reject(new TypeError('Failed to fetch'));
    await expect(request('GET', '/me')).rejects.toMatchObject({ offline: true });
    globalThis.fetch = failing;
    expect(new ApiError('x').offline).toBe(false);
  });
});

/** A reply the way a proxy or the API sends it while the server wakes or is busy; Retry-After 0 keeps tests fast. */
function unavailable(code: number, body?: unknown): Response {
  const headers = { 'Retry-After': '0', 'content-type': body === undefined ? 'text/plain' : 'application/json' };
  return new Response(body === undefined ? 'Bad Gateway' : JSON.stringify(body), { status: code, headers });
}

describe('waking server', () => {
  it('knows which failures are worth trying again', async () => {
    const failure = async (response: Response) => errorFrom(response);
    expect(isUnavailable(await failure(unavailable(502)))).toBe(true);
    expect(isUnavailable(await failure(unavailable(504)))).toBe(true);
    expect(isUnavailable(await failure(unavailable(503)))).toBe(true);
    expect(isUnavailable(await failure(unavailable(503, { detail: { code: 'busy', message: 'Busy.' } })))).toBe(true);
    expect(isUnavailable(await failure(unavailable(503, { detail: { code: 'otp_unavailable', message: 'No SMS.' } })))).toBe(false);
    expect(isUnavailable(await failure(unavailable(500)))).toBe(false);
    expect(isUnavailable(await failure(status(400, { detail: 'Bad.' })))).toBe(false);
    expect(isUnavailable(new ApiError('offline', { offline: true }))).toBe(false);
  });

  it('tries again while the API wakes up, then returns the answer', async () => {
    let n = 0;
    const calls = fakeApi({
      'POST /auth/otp/request': () => (++n < 3 ? unavailable(n === 1 ? 502 : 503, n === 1 ? undefined : { detail: { code: 'busy' } }) : { sent_to: 'x' }),
    });
    const retries: number[] = [];
    const sent = await retryWhileUnavailable(() => request('POST', '/auth/otp/request', { auth: false }), {
      onRetry: (attempt) => retries.push(attempt),
    });
    expect(sent).toEqual({ sent_to: 'x' });
    expect(retries).toEqual([1, 2]);
    expect(calls).toHaveLength(3);
  });

  it('gives up after the last attempt, and never retries a real error', async () => {
    const calls = fakeApi({ 'POST /auth/otp/request': () => unavailable(504), 'POST /auth/otp/verify': status(400, { detail: 'No.' }) });
    await expect(retryWhileUnavailable(() => request('POST', '/auth/otp/request', { auth: false }), { attempts: 3 })).rejects.toMatchObject({ status: 504 });
    await expect(retryWhileUnavailable(() => request('POST', '/auth/otp/verify', { auth: false }))).rejects.toMatchObject({ status: 400 });
    expect(calls.map((call) => call.path)).toEqual(['/auth/otp/request', '/auth/otp/request', '/auth/otp/request', '/auth/otp/verify']);
  });

  it('wakes the API with a health check and ignores the outcome', async () => {
    const calls = fakeApi({ 'GET /health': unavailable(502) });
    wakeServer();
    await vi.waitFor(() => expect(calls.map((call) => call.path)).toEqual(['/health']));
    expect(calls[0].headers['X-Saathi-Client']).toBe('web');
  });
});
