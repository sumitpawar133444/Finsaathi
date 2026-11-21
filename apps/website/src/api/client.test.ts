import { describe, expect, it } from 'vitest';

import { fakeApi, status } from '../test/harness';
import { ApiError, errorFrom, getAccessToken, refreshSession, request, setAccessToken, socketUrl } from './client';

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
