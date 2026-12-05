import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it } from 'vitest';

import authVerify from '../../../mobile/test/fixtures/api/auth_verify.json';
import { getAccessToken } from '../api/client';
import type { DemoView } from '../api/types';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const SANDBOX_LOGIN = { provider: 'Setu AA sandbox', mobile: '9999999999', fip: 'Setu FIP-2', fip_id: 'setu-fip-2', otp: '123456' };

const DEMO: DemoView = {
  workspace: 'Demo family 48213',
  expires_at: '2026-12-03T12:00:00Z',
  aa_mode: 'sandbox',
  aa_label: 'Setu AA sandbox, test bank Setu FIP-2',
  you: 'rahul',
  people: [
    { key: 'rahul', name: 'Rahul Deshmukh', role: 'Son; raises the hospital SOS for Baba', is_you: true, aa_sandbox: SANDBOX_LOGIN },
    {
      key: 'baba',
      name: 'Vasant Deshmukh',
      role: 'Father; the policy holder, approves money from his own account',
      is_you: false,
      aa_sandbox: { ...SANDBOX_LOGIN, mobile: '8888888888' },
    },
  ],
};

const AS_BABA: DemoView = {
  ...DEMO,
  you: 'baba',
  people: DEMO.people.map((person) => ({ ...person, is_you: person.key === 'baba' })),
};

function demoSession(token: string, demo: DemoView, name = 'Rahul Deshmukh') {
  return { ...authVerify, access_token: token, refresh_token: null, user: { ...authVerify.user, name }, demo };
}

function created(body: unknown): Response {
  return new Response(JSON.stringify(body), { status: 201, headers: { 'content-type': 'application/json' } });
}

const SIGNED_OUT = { ...SIGNED_IN, 'POST /auth/refresh': () => status(401) };

/** Lets the first queries answer. */
const settle = () => act(() => new Promise((resolve) => setTimeout(resolve, 50)));

beforeEach(() => sessionStorage.clear());

describe('try the demo, on the landing page', () => {
  it('is hidden when the demo is off, or its availability cannot be read', async () => {
    for (const available of [{ enabled: false }, () => status(500, { detail: 'Oops' })]) {
      const calls = fakeApi({ ...SIGNED_OUT, 'GET /demo/available': available });
      const { unmount } = renderAt('/');
      await screen.findByRole('heading', { level: 1 });
      await waitFor(() => expect(calls.some((call) => call.path === '/demo/available')).toBe(true));
      await settle();
      expect(screen.queryByRole('button', { name: 'Try the demo' })).not.toBeInTheDocument();
      expect(screen.queryByText(/Synthetic family, no sign-up/)).not.toBeInTheDocument();
      unmount();
    }
  });

  it('starts a demo: signs in like a verified code, then opens the web app', async () => {
    let answer: (value: Response) => void = () => undefined;
    const calls = fakeApi({
      ...SIGNED_OUT,
      'GET /demo/available': { enabled: true },
      'POST /demo/start': () => new Promise<Response>((resolve) => (answer = resolve)),
    });
    const user = userEvent.setup();
    const { router } = renderAt('/');
    const start = await screen.findByRole('button', { name: 'Try the demo' });
    expect(start).toHaveAccessibleDescription('Synthetic family, no sign-up. Every person, account and policy is invented.');

    await user.click(start);
    const busy = screen.getByRole('button', { name: 'Setting up the demo family…' });
    expect(busy).toBeDisabled();
    expect(busy).toHaveAttribute('aria-busy', 'true');
    answer(created(demoSession('demo-access', DEMO)));

    await waitFor(() => expect(router.state.location.pathname).toBe('/app'));
    expect(getAccessToken()).toBe('demo-access');
    const startCall = calls.find((call) => call.path === '/demo/start')!;
    expect(startCall.method).toBe('POST');
    expect(startCall.body).toEqual({ language: 'en' });
    expect(startCall.headers['X-Saathi-Client']).toBe('web');
    expect(startCall.headers.Authorization).toBeUndefined();

    // The app uses the demo token, and shows the demo banner from the start answer without asking again.
    expect(await screen.findByText('You are Rahul Deshmukh')).toBeInTheDocument();
    await waitFor(() => expect(calls.some((call) => call.path === '/alerts')).toBe(true));
    expect(calls.find((call) => call.path === '/alerts')!.headers.Authorization).toBe('Bearer demo-access');
    expect(calls.some((call) => call.method === 'GET' && call.path === '/demo')).toBe(false);
  });

  it('sends the page language', async () => {
    const calls = fakeApi({
      ...SIGNED_OUT,
      'GET /demo/available': { enabled: true },
      'POST /demo/start': () => created(demoSession('demo-access', DEMO)),
    });
    const user = userEvent.setup();
    const { router } = renderAt('/', 'hi');
    expect(await screen.findByText(/काल्पनिक परिवार, साइन-अप की ज़रूरत नहीं।/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'डेमो आज़माएँ' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app'));
    expect(calls.find((call) => call.path === '/demo/start')?.body).toEqual({ language: 'hi' });
  });

  it.each([
    [
      'demo_off',
      () => status(404, { detail: { code: 'demo_off', message: 'Demo is off.' } }),
      'The demo is switched off right now. Try again later.',
    ],
    [
      'rate_limited',
      () =>
        new Response(JSON.stringify({ detail: { code: 'rate_limited', message: 'Slow down.' } }), {
          status: 429,
          headers: { 'content-type': 'application/json', 'Retry-After': '120' },
        }),
      'Too many demos were started from here. Try again in 2 minutes.',
    ],
    [
      'demo_full',
      () => status(503, { detail: { code: 'demo_full', message: 'Full.' } }),
      'The demo is full right now. Try again in a few minutes.',
    ],
  ])('says why it could not start (%s), and can be tried again', async (_code, reply, text) => {
    const calls = fakeApi({ ...SIGNED_OUT, 'GET /demo/available': { enabled: true }, 'POST /demo/start': reply });
    const user = userEvent.setup();
    const { router } = renderAt('/');
    await user.click(await screen.findByRole('button', { name: 'Try the demo' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(text);
    expect(router.state.location.pathname).toBe('/');
    expect(getAccessToken()).toBeNull();
    // Not retried on its own: these are answers, not a server waking up.
    expect(calls.filter((call) => call.path === '/demo/start')).toHaveLength(1);
    expect(screen.getByRole('button', { name: 'Try the demo' })).toBeEnabled();
  });

  it('falls back to the server message for other refusals', async () => {
    fakeApi({
      ...SIGNED_OUT,
      'GET /demo/available': { enabled: true },
      'POST /demo/start': () => status(400, { detail: { code: 'something_else', message: 'Not today.' } }),
    });
    const user = userEvent.setup();
    renderAt('/');
    await user.click(await screen.findByRole('button', { name: 'Try the demo' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Not today.');
  });
});

describe('the demo banner in the web app', () => {
  function banner() {
    return screen.getByRole('region', { name: 'Demo' });
  }

  it('is not shown to someone who is not a demo person', async () => {
    const calls = fakeApi(SIGNED_IN);
    renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await waitFor(() => expect(calls.some((call) => call.path === '/demo')).toBe(true));
    await settle();
    expect(screen.queryByRole('region', { name: 'Demo' })).not.toBeInTheDocument();
  });

  it('says it is a synthetic demo family, who you are, and switches to another person', async () => {
    const calls: Call[] = fakeApi({
      ...SIGNED_IN,
      'GET /demo': DEMO,
      'POST /demo/switch': () => demoSession('baba-access', AS_BABA, 'Vasant Deshmukh'),
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/alerts');
    expect(await screen.findByText('You are Rahul Deshmukh')).toBeInTheDocument();
    expect(within(banner()).getByText(/^Demo family · synthetic people · ends 3 Dec 2026/)).toBeInTheDocument();
    expect(within(banner()).queryByRole('button', { name: 'Act as Rahul Deshmukh' })).not.toBeInTheDocument();

    const before = calls.length;
    await user.click(within(banner()).getByRole('button', { name: 'Act as Vasant Deshmukh' }));
    expect(await within(banner()).findByText('You are Vasant Deshmukh')).toBeInTheDocument();
    expect(within(banner()).getByRole('button', { name: 'Act as Rahul Deshmukh' })).toBeInTheDocument();
    expect(await screen.findByText('You are now Vasant Deshmukh.')).toBeInTheDocument();

    const switchCall = calls.find((call) => call.path === '/demo/switch')!;
    expect(switchCall.method).toBe('POST');
    expect(switchCall.body).toEqual({ person: 'baba' });
    expect(switchCall.headers['X-Saathi-Client']).toBe('web');
    expect(switchCall.headers.Authorization).toBe('Bearer test-access');
    expect(getAccessToken()).toBe('baba-access');
    await waitFor(() => expect(router.state.location.pathname).toBe('/app'));
    // The app's data is read again, as Baba.
    await waitFor(() =>
      expect(calls.slice(before).some((call) => call.path === '/alerts' && call.headers.Authorization === 'Bearer baba-access')).toBe(true),
    );
  });

  it('says so when a switch is refused', async () => {
    fakeApi({
      ...SIGNED_IN,
      'GET /demo': DEMO,
      'POST /demo/switch': () => status(404, { detail: { code: 'demo_off', message: 'Demo is off.' } }),
    });
    const user = userEvent.setup();
    renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Act as Vasant Deshmukh' }));
    expect(await screen.findByText('The demo is switched off right now. Try again later.')).toBeInTheDocument();
    expect(getAccessToken()).toBe('test-access');
    expect(within(banner()).getByText('You are Rahul Deshmukh')).toBeInTheDocument();
  });

  it("explains bank linking with the AA sandbox's test login", async () => {
    fakeApi({ ...SIGNED_IN, 'GET /demo': DEMO });
    const user = userEvent.setup();
    renderAt('/app');
    const toggle = await screen.findByRole('button', { name: 'Bank linking in the demo' });
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    const text =
      'Linking a bank opens the Setu AA sandbox. Choose the test bank Setu FIP-2 and enter OTP 123456. Mobile on file: 9999999999.';
    expect(screen.queryByText(text)).not.toBeVisible();

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'true');
    const panel = document.getElementById(toggle.getAttribute('aria-controls')!)!;
    expect(panel).toBeVisible();
    expect(panel).toHaveTextContent(text);

    await user.click(toggle);
    expect(toggle).toHaveAttribute('aria-expanded', 'false');
    expect(panel).not.toBeVisible();
  });

  it('says bank data is synthetic when the AA sandbox is not connected', async () => {
    fakeApi({
      ...SIGNED_IN,
      'GET /demo': {
        ...DEMO,
        aa_mode: 'synthetic',
        aa_label: 'Synthetic bank data (AA sandbox not connected)',
        people: DEMO.people.map((person) => ({ ...person, aa_sandbox: null })),
      },
    });
    const user = userEvent.setup();
    renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Bank linking in the demo' }));
    expect(
      screen.getByText('Synthetic bank data (AA sandbox not connected): bank data in this demo is synthetic.'),
    ).toBeVisible();
    expect(screen.queryByText(/Choose the test bank/)).not.toBeInTheDocument();
  });

  it('can be hidden for the rest of the session', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /demo': DEMO });
    const user = userEvent.setup();
    const { unmount } = renderAt('/app');
    await user.click(await screen.findByRole('button', { name: 'Hide the demo banner' }));
    expect(screen.queryByRole('region', { name: 'Demo' })).not.toBeInTheDocument();

    unmount();
    renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await settle();
    expect(screen.queryByRole('region', { name: 'Demo' })).not.toBeInTheDocument();
  });

  it('works in Marathi', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /demo': DEMO });
    localStorage.setItem('saathi.locale', 'mr');
    renderAt('/app', 'mr');
    expect(await screen.findByText('तुम्ही Rahul Deshmukh आहात')).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'डेमो' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Vasant Deshmukh म्हणून पाहा' })).toBeInTheDocument();
  });
});
