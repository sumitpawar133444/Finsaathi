import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import authVerify from '../../../mobile/test/fixtures/api/auth_verify.json';
import me from '../../../mobile/test/fixtures/api/me.json';
import { safeNext, WAKING_HINT_MS } from '../pages/public/Login';
import { fakeApi, renderAt, SIGNED_IN, status } from './harness';

const SENT = { sent_to: '+91 ••••• 0101', expires_at: '2026-12-02T14:05:00Z', resend_after_seconds: 30 };
const VERIFIED = { ...authVerify, refresh_token: null };

/** What the proxy (no body) or the API (`busy`) answers while the server wakes; Retry-After 0 keeps tests fast. */
function unavailable(code: number, body?: unknown): Response {
  const headers = { 'Retry-After': '0', 'content-type': body === undefined ? 'text/plain' : 'application/json' };
  return new Response(body === undefined ? 'Bad Gateway' : JSON.stringify(body), { status: code, headers });
}

function signedOut(extra: Record<string, unknown> = {}) {
  return fakeApi({ ...SIGNED_IN, 'POST /auth/refresh': status(401), 'POST /auth/otp/request': SENT, ...extra });
}

async function askForCode(user: ReturnType<typeof userEvent.setup>, phone = '0000000101') {
  await user.type(await screen.findByRole('textbox', { name: 'Mobile number' }), phone);
  await user.click(screen.getByRole('button', { name: 'Send code' }));
  return screen.findByRole('heading', { name: 'Enter the code' });
}

function codeBoxes(): HTMLInputElement[] {
  return within(screen.getByRole('group', { name: 'Enter the code' })).getAllByRole('textbox') as HTMLInputElement[];
}

describe('log in', () => {
  it('shows the brand panel and the phone step', async () => {
    signedOut();
    renderAt('/login');
    expect(await screen.findByRole('heading', { level: 1, name: 'Welcome back.' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { level: 2, name: 'Log in to FinSaathi' })).toBeInTheDocument();
    expect(screen.getByText("We'll send a 6-digit code to your mobile number.")).toBeInTheDocument();
    expect(screen.getByText('Nothing happens without your approval')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Privacy policy' })).toHaveAttribute('href', '/privacy');
    await waitFor(() => expect(document.title).toBe('Log in · FinSaathi'));
  });

  it('checks the number before asking for a code', async () => {
    const calls = signedOut();
    const user = userEvent.setup();
    renderAt('/login');
    await user.type(await screen.findByRole('textbox', { name: 'Mobile number' }), '98220');
    await user.click(screen.getByRole('button', { name: 'Send code' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Enter a 10-digit mobile number');
    expect(calls.some((call) => call.path === '/auth/otp/request')).toBe(false);
  });

  it('logs a returning user in on the sixth digit and goes back to where they were', async () => {
    const calls = signedOut({ 'POST /auth/otp/verify': VERIFIED });
    const user = userEvent.setup();
    const { router } = renderAt(`/login?next=${encodeURIComponent('/app/alerts')}`);
    await askForCode(user);
    expect(screen.getByText('+91 00000 00101')).toBeInTheDocument();
    expect(screen.getByText('Resend code in 0:30')).toBeInTheDocument();
    expect(screen.getByText('Never share this code. Saathi will never call you to ask for it.')).toBeInTheDocument();

    expect(codeBoxes()[0]).toHaveFocus();
    await user.keyboard('123456');
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/alerts'));
    const request = calls.find((call) => call.path === '/auth/otp/request');
    expect(request?.body).toMatchObject({ phone: '+910000000101', language: 'en' });
    const verify = calls.find((call) => call.path === '/auth/otp/verify');
    expect(verify?.body).toMatchObject({ phone: '+910000000101', code: '123456' });
    expect(verify?.headers['X-Saathi-Client']).toBe('web');
  });

  it('a pasted code fills every box and is sent', async () => {
    const calls = signedOut({
      'POST /auth/otp/verify': status(400, { detail: { code: 'otp_wrong', message: 'No.', attempts_left: 4 } }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await askForCode(user);
    await user.paste('482 913');
    expect(codeBoxes().map((box) => box.value)).toEqual(['4', '8', '2', '9', '1', '3']);
    await waitFor(() => expect(calls.find((call) => call.path === '/auth/otp/verify')?.body).toMatchObject({ code: '482913' }));
  });

  it('turns the boxes red on a wrong code, and clears that when the code changes', async () => {
    signedOut({
      'POST /auth/otp/verify': status(400, {
        detail: { code: 'otp_wrong', message: 'That code is not right.', attempts_left: 4 },
      }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await askForCode(user);
    await user.keyboard('000000');
    expect(await screen.findByRole('alert')).toHaveTextContent("That code didn't match. Check the SMS and try again.");
    expect(codeBoxes().every((box) => box.getAttribute('aria-invalid') === 'true')).toBe(true);

    await user.keyboard('{Backspace}');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(codeBoxes()[0]).not.toHaveAttribute('aria-invalid');
  });

  it('locks after too many wrong codes', async () => {
    signedOut({
      'POST /auth/otp/verify': status(429, {
        detail: { code: 'otp_locked', message: 'Too many attempts.', retry_after: 600 },
      }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await askForCode(user);
    await user.keyboard('000000');
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again in 10 minutes.');
    expect(codeBoxes().every((box) => box.disabled)).toBe(true);
    expect(screen.getByRole('button', { name: 'Verify and continue' })).toBeDisabled();
    expect(screen.queryByRole('button', { name: 'Resend code' })).not.toBeInTheDocument();

    // A different number is not locked.
    await user.click(screen.getByRole('button', { name: 'Change number' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Too many attempts');
    await user.clear(screen.getByRole('textbox', { name: 'Mobile number' }));
    await user.type(screen.getByRole('textbox', { name: 'Mobile number' }), '0000000102');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send code' })).toBeEnabled();
  });

  it('says so when a locked number asks for a code', async () => {
    signedOut({
      'POST /auth/otp/request': status(429, { detail: { code: 'otp_locked', message: 'Locked.', retry_after: 61 } }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await user.type(await screen.findByRole('textbox', { name: 'Mobile number' }), '0000000101');
    await user.click(screen.getByRole('button', { name: 'Send code' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Too many attempts. Try again in 2 minutes.');
    expect(screen.getByRole('button', { name: 'Send code' })).toBeDisabled();
  });

  it('offers a new code when the old one has expired, and says it was sent', async () => {
    const calls = signedOut({
      'POST /auth/otp/request': { ...SENT, resend_after_seconds: 30 },
      'POST /auth/otp/verify': status(400, { detail: { code: 'otp_expired', message: 'Expired.' } }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await askForCode(user);
    await user.keyboard('123456');
    expect(await screen.findByRole('alert')).toHaveTextContent('This code has expired. Ask for a new one.');
    await user.click(screen.getByRole('button', { name: 'Resend code' }));
    expect(await screen.findByText("We've sent a new code.")).toBeInTheDocument();
    expect(calls.filter((call) => call.path === '/auth/otp/request')).toHaveLength(2);
    expect(screen.getByText('Resend code in 0:30')).toBeInTheDocument();
  });

  it('asks a new user for their name and city, then starts them on /app', async () => {
    const calls = signedOut({
      'POST /auth/otp/verify': { ...VERIFIED, needs_profile: true, user: { ...VERIFIED.user, name: '', city: null } },
      'PATCH /me': { ...me, name: 'Asha Kulkarni', city: 'Pune' },
    });
    const user = userEvent.setup();
    const { router } = renderAt(`/login?next=${encodeURIComponent('/app/alerts')}`);
    await askForCode(user);
    await user.keyboard('123456');
    await user.type(await screen.findByRole('textbox', { name: 'Your name' }), 'Asha Kulkarni');
    await user.type(screen.getByRole('textbox', { name: 'Your city' }), 'Pune');
    await user.click(screen.getByRole('button', { name: 'Continue' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app'));
    expect(calls.find((call) => call.method === 'PATCH')?.body).toEqual({ name: 'Asha Kulkarni', city: 'Pune', language: 'en' });
  });

  it('sends someone already signed in straight on', async () => {
    fakeApi(SIGNED_IN);
    const { router } = renderAt('/login');
    await waitFor(() => expect(router.state.location.pathname).toBe('/app'));
  });

  it('keeps the old /signin address working', async () => {
    signedOut();
    const { router } = renderAt(`/signin?next=${encodeURIComponent('/app/family')}`);
    expect(await screen.findByRole('heading', { name: 'Log in to FinSaathi' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(router.state.location.search).toBe(`?next=${encodeURIComponent('/app/family')}`);
  });

  it('rides out a cold start: tries again on a 502 and a busy 503, then asks for the code', async () => {
    let n = 0;
    const calls = signedOut({
      'POST /auth/otp/request': () => (++n === 1 ? unavailable(502) : n === 2 ? unavailable(503, { detail: { code: 'busy' } }) : SENT),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await askForCode(user);
    expect(calls.filter((call) => call.path === '/auth/otp/request')).toHaveLength(3);
    expect(calls.some((call) => call.method === 'GET' && call.path === '/health')).toBe(true);
  });

  it('says the server is starting up, not "something went wrong", when it stays unavailable', async () => {
    const calls = signedOut({ 'POST /auth/otp/request': () => unavailable(503) });
    const user = userEvent.setup();
    renderAt('/login');
    await user.type(await screen.findByRole('textbox', { name: 'Mobile number' }), '0000000301');
    await user.click(screen.getByRole('button', { name: 'Send code' }));
    expect(await screen.findByRole('alert')).toHaveTextContent("Saathi's server is starting up or busy. Wait a minute, then try again.");
    expect(calls.filter((call) => call.path === '/auth/otp/request')).toHaveLength(4);
    expect(screen.getByRole('button', { name: 'Send code' })).toBeEnabled();
  });

  it('says the server is waking up while the first answer is slow', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ['setTimeout', 'clearTimeout'] });
    try {
      let answer: (value: unknown) => void = () => undefined;
      signedOut({ 'POST /auth/otp/request': () => new Promise((resolve) => (answer = resolve)) });
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      renderAt('/login');
      await user.type(await screen.findByRole('textbox', { name: 'Mobile number' }), '0000000301');
      await user.click(screen.getByRole('button', { name: 'Send code' }));
      expect(screen.queryByText(/Waking up Saathi's server/)).not.toBeInTheDocument();
      act(() => vi.advanceTimersByTime(WAKING_HINT_MS));
      expect(await screen.findByText(/Waking up Saathi's server/)).toBeInTheDocument();
      answer(SENT);
      expect(await screen.findByRole('heading', { name: 'Enter the code' })).toBeInTheDocument();
      expect(screen.queryByText(/Waking up Saathi's server/)).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it('holds sign-in while the demo data loads, and says so if it is already loading', async () => {
    let finish: (value: unknown) => void = () => undefined;
    let seeds = 0;
    signedOut({
      'POST /dev/seed/priya': () =>
        ++seeds === 1 ? new Promise((resolve) => (finish = resolve)) : status(409, { detail: { code: 'seed_running', message: 'Loading.' } }),
    });
    const user = userEvent.setup();
    renderAt('/login');
    await user.click(await screen.findByRole('button', { name: 'Load the Priya demo data' }));
    expect(await screen.findByText(/Loading the demo data/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send code' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Load the Priya demo data' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Load the Rahul demo data' })).toBeDisabled();
    finish({});
    expect(await screen.findByText(/Priya's demo data loaded/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send code' })).toBeEnabled();

    // Another tab already started a seed.
    await user.click(screen.getByRole('button', { name: 'Load the Priya demo data' }));
    expect(await screen.findByText('The demo data is already loading. Wait for it to finish, then sign in.')).toBeInTheDocument();
  });

  it('works in Hindi', async () => {
    signedOut();
    renderAt('/login', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'फिर से स्वागत है।' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'उपयोग की शर्तों' })).toBeInTheDocument();
  });
});

describe('safeNext', () => {
  it('only allows pages of the signed-in app', () => {
    expect(safeNext('/app/cases/1?tab=plan')).toBe('/app/cases/1?tab=plan');
    expect(safeNext('/app')).toBe('/app');
    for (const unsafe of [null, '', 'https://evil.example/app', '//evil.example', '/apple', '/privacy', 'javascript:alert(1)']) {
      expect(safeNext(unsafe)).toBe('/app');
    }
  });
});
