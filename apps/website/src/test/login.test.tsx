import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import authVerify from '../../../mobile/test/fixtures/api/auth_verify.json';
import me from '../../../mobile/test/fixtures/api/me.json';
import { safeNext } from '../pages/public/Login';
import { fakeApi, renderAt, SIGNED_IN, status } from './harness';

const SENT = { sent_to: '+91 ••••• 0101', expires_at: '2026-12-02T14:05:00Z', resend_after_seconds: 30 };
const VERIFIED = { ...authVerify, refresh_token: null };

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
