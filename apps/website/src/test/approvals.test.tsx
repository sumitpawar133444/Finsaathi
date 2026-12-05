import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import appeal from '../../../mobile/test/fixtures/api/appeal.json';
import casePlanned from '../../../mobile/test/fixtures/api/case_planned.json';
import fraudSos from '../../../mobile/test/fixtures/api/fraud_sos.json';
import me from '../../../mobile/test/fixtures/api/me.json';
import moneyOwed from '../../../mobile/test/fixtures/api/money_owed.json';
import { setLiveVoiceEnvironment } from '../voice/environment';
import { approvalServer, approvalView, FakePasskeys, READ_BACK, WEB_DEVICE } from './approvalFakes';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';
import { FakeBrowser } from './voiceFakes';

// Strict approvals (G4): a journey answers with an approval, and nothing runs until the user has read the Key Fact
// Statement, said the read-back (checked on the server) and signed with a passkey.

const RAHUL = me.id;
const MY_CASE = { ...casePlanned, raised_by: { ...casePlanned.raised_by, user_id: RAHUL } };
const NO_SCAN = { payments: [], collect_requests: [], flagged_total: '0.00' };

let browser: FakeBrowser;
let passkeys: FakePasskeys;

beforeEach(() => {
  browser = new FakeBrowser();
  setLiveVoiceEnvironment(browser);
  passkeys = new FakePasskeys();
  passkeys.install();
  localStorage.setItem('saathi.liveVoiceConsent', 'yes');
});

afterEach(() => {
  setLiveVoiceEnvironment(null);
  passkeys.uninstall();
});

function caseApi(server: ReturnType<typeof approvalServer>, extra: Record<string, unknown> = {}): Call[] {
  return fakeApi({
    ...SIGNED_IN,
    ...server.routes,
    'GET /cases/:id': MY_CASE,
    'GET /cases/:id/preauth': { found: false },
    'POST /cases/:id/approve': () => ({ ...MY_CASE, approval: server.view }),
    ...extra,
  });
}

async function approvePlan(user: ReturnType<typeof userEvent.setup>) {
  renderAt(`/app/cases/${casePlanned.id}`);
  await user.click((await screen.findAllByRole('button', { name: 'Approve this plan' }))[0]);
  await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Approve' }));
  return screen.findByRole('dialog', { name: 'Check and approve' });
}

const posted = (calls: Call[], suffix: string) => calls.filter((call) => call.method === 'POST' && call.path.endsWith(suffix));

const bytesOf = (value: BufferSource | string) =>
  typeof value === 'string' ? [...value].map((c) => c.charCodeAt(0)) : [...new Uint8Array(value as ArrayBuffer)];

/** Long enough for a poll every 1.5 s. */
const POLLING = 10_000;

describe('approving a Money SOS plan', () => {
  it('reads the KFS, hears the read-back by live voice, makes a passkey, signs, then shows the result', async () => {
    const server = approvalServer(approvalView(), { ...MY_CASE, status: 'actions_submitted' });
    const calls = caseApi(server);
    const user = userEvent.setup();
    const sheet = await approvePlan(user);

    expect(posted(calls, '/approve')[0].body).toEqual({ option_id: casePlanned.plan.recommended_option_id });
    expect(within(sheet).getByText('Step 1 of 3')).toBeInTheDocument();
    expect(within(sheet).getByText(READ_BACK)).toBeInTheDocument();
    const rows = within(within(sheet).getByRole('table')).getAllByRole('row');
    expect(rows.map((row) => [...row.children].map((cell) => cell.textContent))).toEqual([
      ['Loan', 'Exact-gap plan'],
      ['Amount borrowed', '₹30,000'],
      ['Interest rate (yearly)', '14%'],
      ['Tenure', '3 months'],
      ['Monthly EMI', '₹10,234'],
      ['Total interest', '₹702'],
      ['Processing fee', '₹300'],
      ['Total extra cost', '₹1,002'],
      ['Paid to', 'hospital'],
      ['Offer reference', 'SYN-GAP-3M'],
    ]);
    expect(within(sheet).getByText('lender.get_offers#SYN-GAP-3M')).toBeInTheDocument();

    await user.click(within(sheet).getByRole('button', { name: 'I have read the Key Fact Statement' }));
    expect(await within(sheet).findByText('Say “haan, approve” and the amounts: ₹20,000, ₹30,000, ₹1,60,000')).toBeInTheDocument();
    expect(within(sheet).getByText('Step 2 of 3')).toBeInTheDocument();
    expect(within(sheet).getByText('3 tries left')).toBeInTheDocument();
    expect(posted(calls, '/kfs')).toHaveLength(1);

    await user.click(within(sheet).getByRole('button', { name: 'Say it now' }));
    await waitFor(() => expect(browser.sockets).toHaveLength(1));
    const socket = browser.socket;
    socket.accept();
    // Another approval's answer on the same socket changes nothing here.
    socket.json({ type: 'approval', approval_id: 'someone-else', matched: false, reason: 'negated', status: 'cancelled', heard: [], missing: [], extra: [] });
    expect(within(sheet).queryByRole('alert')).not.toBeInTheDocument();
    server.set({ status: 'awaiting_signature', spoken_attempts: 1 });
    socket.json({
      type: 'approval',
      approval_id: 'apv-1',
      matched: true,
      reason: 'ok',
      status: 'awaiting_signature',
      heard: ['20000.00', '30000.00', '160000.00'],
      missing: [],
      extra: [],
    });

    expect(await within(sheet).findByText(/This device has no passkey for Saathi yet/)).toBeInTheDocument();
    expect(within(sheet).getByText('Step 3 of 3')).toBeInTheDocument();
    expect(socket.closedWith).toBe(1000);
    expect(within(sheet).queryByRole('button', { name: 'Approve with passkey' })).not.toBeInTheDocument();

    await user.click(within(sheet).getByRole('button', { name: 'Create a passkey on this device' }));
    const sign = await within(sheet).findByRole('button', { name: 'Approve with passkey' });
    expect(bytesOf(passkeys.created[0].challenge)).toEqual(bytesOf('reg'));
    expect(posted(calls, '/approvals/devices')[0].body).toEqual({
      platform: 'web',
      challenge: 'reg-challenge',
      label: expect.stringMatching(/^Web · /),
      credential: {
        id: 'AQID',
        rawId: 'AQID',
        type: 'public-key',
        response: { clientDataJSON: 'e30', attestationObject: 'of_-', transports: ['internal'] },
        clientExtensionResults: {},
        authenticatorAttachment: 'platform',
      },
    });
    expect(posted(calls, '/signature')).toHaveLength(0);

    await user.click(sign);
    expect(await screen.findByText('Approved. Saathi is carrying out the plan.')).toBeInTheDocument();
    expect(screen.queryByRole('dialog', { name: 'Check and approve' })).not.toBeInTheDocument();
    expect(posted(calls, '/approvals/apv-1/challenge')[0].body).toEqual({ device_id: 'dev-web-1' });
    expect(passkeys.requested[0].userVerification).toBe('required');
    expect(bytesOf(passkeys.requested[0].challenge)).toEqual(bytesOf('sign'));
    expect(posted(calls, '/signature')[0].body).toEqual({
      device_id: 'dev-web-1',
      challenge: 'sign-challenge',
      credential: {
        id: 'AQID',
        rawId: 'AQID',
        type: 'public-key',
        response: { clientDataJSON: 'e30', authenticatorData: 'SZY', signature: 'MEX7', userHandle: 'dQ' },
        clientExtensionResults: {},
      },
    });
    // The gateway checked the words itself; the page never sends them too.
    expect(posted(calls, '/spoken')).toHaveLength(0);
  });

  it('also moves on by polling when the voice message does not arrive', async () => {
    browser.available = false;
    const server = approvalServer(approvalView({ status: 'awaiting_spoken', needs_kfs: false, kfs: null }), MY_CASE);
    caseApi(server);
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    expect(within(sheet).getByText('Step 1 of 2')).toBeInTheDocument();
    expect(within(sheet).getByText(/Live voice isn't available in this browser/)).toBeInTheDocument();
    server.set({ status: 'awaiting_signature' });
    expect(await within(sheet).findByRole('heading', { name: 'Confirm with your passkey' }, { timeout: 4000 })).toBeInTheDocument();
  }, POLLING);

  it('shows what was heard against what is needed, and can start again once the tries run out', async () => {
    browser.available = false;
    const server = approvalServer(
      approvalView({ status: 'awaiting_spoken', needs_kfs: false, kfs: null, max_spoken_attempts: 2 }),
      MY_CASE,
    );
    const replies = [
      () => ({
        matched: false,
        reason: 'amount_missing',
        heard: ['20000.00'],
        missing: ['30000.00', '160000.00'],
        extra: [],
        approval: server.set({ spoken_attempts: 1 }),
      }),
      () => ({ matched: false, reason: 'negated', heard: [], missing: [], extra: [], approval: server.set({ spoken_attempts: 2, status: 'cancelled' }) }),
    ];
    const calls = caseApi(server, { 'POST /approvals/:id/spoken': () => replies.shift()!() });
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    expect(within(sheet).getByText('2 tries left')).toBeInTheDocument();

    // The typed check is a local-testing aid only (import.meta.env.DEV).
    const typed = within(sheet).getByRole('textbox', { name: 'Type what you would say (local testing only)' });
    await user.type(typed, 'haan approve twenty thousand');
    await user.click(within(sheet).getByRole('button', { name: 'Check' }));
    const mismatch = await within(sheet).findByRole('alert');
    expect(mismatch).toHaveTextContent('Some amounts were missing. Say every amount.');
    expect(mismatch).toHaveTextContent('Saathi heard: ₹20,000');
    expect(mismatch).toHaveTextContent('Still needed: ₹30,000, ₹1,60,000');
    expect(within(sheet).getByText('1 try left')).toBeInTheDocument();
    expect(posted(calls, '/spoken')[0].body).toEqual({ transcript: 'haan approve twenty thousand' });

    await user.type(typed, 'nahi');
    await user.click(within(sheet).getByRole('button', { name: 'Check' }));
    expect(await within(sheet).findByText('This approval was cancelled. Nothing was done.')).toBeInTheDocument();
    expect(posted(calls, '/signature')).toHaveLength(0);

    server.set({ id: 'apv-2', status: 'awaiting_spoken', spoken_attempts: 0 });
    await user.click(within(sheet).getByRole('button', { name: 'Start again' }));
    await waitFor(() => expect(posted(calls, '/approve')).toHaveLength(2));
    const again = await screen.findByRole('dialog', { name: 'Check and approve' });
    expect(await within(again).findByText('2 tries left')).toBeInTheDocument();
  });

  it('says the account owner must approve on their own device when the API refuses this user', async () => {
    const server = approvalServer(approvalView(), MY_CASE);
    caseApi(server, {
      'POST /approvals/:id/kfs': status(403, {
        detail: { code: 'approver_mismatch', message: 'This must be approved by the account owner on their own device.' },
      }),
    });
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    await user.click(within(sheet).getByRole('button', { name: 'I have read the Key Fact Statement' }));
    expect(await within(sheet).findByText(/Only the account owner can approve this, on their own phone or browser/)).toBeInTheDocument();
    expect(within(sheet).queryByRole('button', { name: 'I have read the Key Fact Statement' })).not.toBeInTheDocument();
  });

  it('waits for the owner when someone else must approve, and shows when they have', async () => {
    const server = approvalServer(approvalView({ required_approver_user_id: 'baba' }), MY_CASE);
    const calls = caseApi(server);
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    expect(within(sheet).getByText(/Only the account owner can approve this/)).toBeInTheDocument();
    expect(within(sheet).queryByRole('table')).not.toBeInTheDocument();
    server.set({ status: 'executed' });
    expect(await within(sheet).findByText('Approved and done.', undefined, { timeout: 4000 })).toBeInTheDocument();
    await user.click(within(sheet).getByRole('button', { name: 'OK' }));
    expect(screen.queryByRole('dialog', { name: 'Check and approve' })).not.toBeInTheDocument();
    expect(posted(calls, '/kfs')).toHaveLength(0);
  }, POLLING);

  it('explains that a passkey-capable browser is needed, with no other way to approve', async () => {
    passkeys.platform = false;
    const server = approvalServer(approvalView({ status: 'awaiting_signature' }), MY_CASE);
    const calls = caseApi(server);
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    expect(await within(sheet).findByRole('alert')).toHaveTextContent("This browser can't use passkeys");
    expect(within(sheet).queryByRole('button', { name: /passkey/ })).not.toBeInTheDocument();
    expect(posted(calls, '/challenge')).toHaveLength(0);
  });

  it('shows the API refusing a signature without signing the user out', async () => {
    const server = approvalServer(approvalView({ status: 'awaiting_signature' }), MY_CASE);
    server.devices.push(WEB_DEVICE);
    const calls = caseApi(server, {
      'POST /approvals/:id/signature': status(401, { detail: { code: 'signature', message: 'The passkey signature did not check out.' } }),
    });
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    await user.click(await within(sheet).findByRole('button', { name: 'Approve with passkey' }));
    expect(await within(sheet).findByRole('alert')).toHaveTextContent('The passkey signature did not check out.');
    expect(posted(calls, '/signature')).toHaveLength(1);
    expect(calls.filter((call) => call.path === '/auth/refresh')).toHaveLength(1);
  });

  it('offers a new passkey when this device has none for the registered one', async () => {
    const server = approvalServer(approvalView({ status: 'awaiting_signature' }), MY_CASE);
    server.devices.push(WEB_DEVICE);
    localStorage.setItem('saathi.approvalDevice', WEB_DEVICE.id);
    caseApi(server);
    const user = userEvent.setup();
    const sheet = await approvePlan(user);
    expect(within(sheet).queryByRole('button', { name: 'Create a passkey on this device' })).not.toBeInTheDocument();
    passkeys.refuse = new DOMException('The operation either timed out or was not allowed.', 'NotAllowedError');
    await user.click(await within(sheet).findByRole('button', { name: 'Approve with passkey' }));
    expect(await within(sheet).findByRole('alert')).toHaveTextContent("The passkey wasn't used, so nothing was approved.");
    expect(within(sheet).getByRole('button', { name: 'Create a passkey on this device' })).toBeInTheDocument();
  });
});

describe('the other journeys', () => {
  it('Scam SOS blocks only after the passkey, then opens the result', async () => {
    const server = approvalServer(
      approvalView({ kind: 'scam_sos', status: 'awaiting_signature', needs_kfs: false, kfs: null, read_back: 'Block UPI on XXXXXXXX4521.' }),
      fraudSos,
    );
    server.devices.push(WEB_DEVICE);
    localStorage.setItem('saathi.approvalDevice', WEB_DEVICE.id);
    const calls = fakeApi({
      ...SIGNED_IN,
      ...server.routes,
      'GET /fraud/suspicious': NO_SCAN,
      'POST /fraud/sos': () => ({ ...fraudSos, approval: server.view }),
      'GET /fraud/sos/:id': fraudSos,
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/scam');
    await user.click(await screen.findByRole('button', { name: 'Block and report' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Block and report' }));
    const sheet = await screen.findByRole('dialog', { name: 'Check and approve' });
    expect(posted(calls, '/fraud/sos')[0].body).toEqual({});
    expect(within(sheet).getByText('Block UPI on XXXXXXXX4521.')).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/app/scam');

    await user.click(await within(sheet).findByRole('button', { name: 'Approve with passkey' }));
    await waitFor(() => expect(router.state.location.pathname).toBe(`/app/scam/${fraudSos.case.id}`));
    expect(await screen.findByText('UPI on XXXXXXXX4521 is NOT blocked. Saathi cannot block it for you.')).toBeInTheDocument();
  });

  it('Scam SOS with nothing to approve shows the result at once', async () => {
    fakeApi({
      ...SIGNED_IN,
      'GET /fraud/suspicious': NO_SCAN,
      'POST /fraud/sos': { ...fraudSos, approval: null },
      'GET /fraud/sos/:id': fraudSos,
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/scam');
    await user.click(await screen.findByRole('button', { name: 'Block and report' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Block and report' }));
    await waitFor(() => expect(router.state.location.pathname).toBe(`/app/scam/${fraudSos.case.id}`));
  });

  it('an appeal is sent only after the passkey, then shows its reference', async () => {
    const server = approvalServer(
      approvalView({ kind: 'appeal', status: 'awaiting_signature', needs_kfs: false, kfs: null }),
      { ...appeal, status: 'sent', grievance_ref: 'SYN-GRV-1' },
    );
    server.devices.push(WEB_DEVICE);
    const calls = fakeApi({
      ...SIGNED_IN,
      ...server.routes,
      'GET /appeals/:id': appeal,
      'GET /cases/:id': { ...casePlanned, id: appeal.case_id, timeline: [] },
      'POST /appeals/:id/approve-send': () => ({ ...appeal, approval: server.view }),
    });
    const user = userEvent.setup();
    renderAt(`/app/recover/appeals/${appeal.id}`);
    await user.click(await screen.findByRole('button', { name: 'Approve and send to insurer' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Approve' }));
    const sheet = await screen.findByRole('dialog', { name: 'Check and approve' });
    expect(posted(calls, '/approve-send')[0].body).toEqual({});
    await user.click(await within(sheet).findByRole('button', { name: 'Approve with passkey' }));
    expect(await screen.findAllByText('Sent · reference SYN-GRV-1')).not.toHaveLength(0);
    expect(screen.queryByRole('dialog', { name: 'Check and approve' })).not.toBeInTheDocument();
  });

  it('a money-owed dispute is raised only after approval', async () => {
    const overdue = moneyOwed.find((item) => item.overdue && item.status === 'open')!;
    const server = approvalServer(
      approvalView({ kind: 'money_owed', status: 'awaiting_spoken', needs_kfs: false, kfs: null, amounts: [overdue.amount] }),
      { ...overdue, status: 'disputed' },
    );
    const calls = fakeApi({
      ...SIGNED_IN,
      ...server.routes,
      'GET /money-owed': moneyOwed,
      'POST /money-owed/:id/raise': () => ({ ...overdue, approval: server.view }),
    });
    const user = userEvent.setup();
    renderAt('/app/recover/money-owed');
    await user.click(await screen.findByRole('button', { name: 'Raise dispute' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Raise dispute' }));
    const sheet = await screen.findByRole('dialog', { name: 'Check and approve' });
    expect(posted(calls, '/raise')[0].body).toEqual({});
    expect(within(sheet).getByText('Say “haan, approve” and the amounts: ₹20,000')).toBeInTheDocument();
    expect(screen.queryByText('Dispute raised')).not.toBeInTheDocument();
  });
});

describe('approval devices in Settings', () => {
  it('lists the passkeys, makes one in this browser and removes one', async () => {
    const server = approvalServer(approvalView(), null);
    server.devices.push({ ...WEB_DEVICE, id: 'dev-phone', platform: 'android', label: 'Pixel 8', last_used_at: '2026-12-02T10:00:00Z' });
    const calls = fakeApi({ ...SIGNED_IN, ...server.routes });
    const user = userEvent.setup();
    renderAt('/app/settings');

    const card = (await screen.findByRole('heading', { name: 'Approval devices' })).closest('section')!;
    expect(await within(card).findByText('Pixel 8')).toBeInTheDocument();
    expect(within(card).getByText(/Android phone · Added 2 Dec 2026 · last used 2 Dec 2026/)).toBeInTheDocument();

    await user.click(within(card).getByRole('button', { name: 'Create a passkey on this device' }));
    expect(await screen.findByText('Passkey created.')).toBeInTheDocument();
    expect(await within(card).findByText('This browser')).toBeInTheDocument();
    expect(posted(calls, '/approvals/devices')).toHaveLength(1);

    await user.click(within(card).getAllByRole('button', { name: 'Remove' })[0]);
    await user.click(within(await screen.findByRole('dialog', { name: 'Remove this passkey?' })).getByRole('button', { name: 'Remove' }));
    expect(await screen.findByText('Passkey removed.')).toBeInTheDocument();
    expect(calls.some((call) => call.method === 'DELETE' && call.path === '/approvals/devices/dev-phone')).toBe(true);
    expect(await within(card).findByText('Removed')).toBeInTheDocument();
  });
});
