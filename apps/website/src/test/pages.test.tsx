import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import appeal from '../../../mobile/test/fixtures/api/appeal.json';
import casePlanned from '../../../mobile/test/fixtures/api/case_planned.json';
import consents from '../../../mobile/test/fixtures/api/consents.json';
import fraudSos from '../../../mobile/test/fixtures/api/fraud_sos.json';
import me from '../../../mobile/test/fixtures/api/me.json';
import moneyOwed from '../../../mobile/test/fixtures/api/money_owed.json';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const RAHUL = me.id;

describe('public site', () => {
  it('shows the landing page in Hindi', async () => {
    fakeApi({ 'POST /auth/refresh': status(401) });
    renderAt('/', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: /मुसीबत आई\?\s*साथी को बताइए।/ })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'देखें कैसे काम करता है' })).toHaveAttribute('href', '#how');
    expect(document.title).toBe('FinSaathi — मुसीबत आई? साथी को बताइए।');
  });

  it('a first-time visitor makes no session call (nothing to refresh, no 401 in the console)', async () => {
    document.cookie = 'saathi_session=; max-age=0; path=/';
    const calls = fakeApi({ 'POST /auth/refresh': status(401) });
    const { router } = renderAt('/app');
    expect(await screen.findByRole('heading', { name: 'Log in to FinSaathi' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(calls.some((call) => call.path === '/auth/refresh')).toBe(false);
  });

  it('sends signed-out visitors to log in, remembering where they were going', async () => {
    fakeApi({ 'POST /auth/refresh': status(401, { detail: 'Sign in first.' }) });
    const { router } = renderAt('/app/alerts');
    expect(await screen.findByRole('heading', { name: 'Log in to FinSaathi' })).toBeInTheDocument();
    expect(router.state.location.pathname).toBe('/login');
    expect(router.state.location.search).toBe(`?next=${encodeURIComponent('/app/alerts')}`);
  });
});

describe('signed in', () => {
  it('a returning user sees the dashboard: readiness, what needs attention, cash flow and family', async () => {
    fakeApi(SIGNED_IN);
    renderAt('/app');
    expect(await screen.findByRole('heading', { level: 1, name: /^Good (morning|afternoon|evening), Rahul$/ })).toBeInTheDocument();
    expect(await screen.findByRole('img', { name: '62 out of 100' })).toBeInTheDocument();
    expect(screen.getByText('add a health top-up')).toBeInTheDocument();
    const attention = screen.getByRole('heading', { name: 'Needs your attention' }).closest('section')!;
    expect(await within(attention).findByText('EMI on 5th may bounce — move ₹4,400 from savings?')).toBeInTheDocument();
    expect(await screen.findByText('EMI ₹14,200 on 5 Dec')).toBeInTheDocument();
    expect(screen.getByText('₹9,800 on 5 Dec')).toBeInTheDocument();
    expect(screen.getByText('Salary on 10 Dec')).toBeInTheDocument();
    expect(screen.getByText('Salary account ••4821')).toBeInTheDocument();
    expect(screen.getByText('You can act for 1 person')).toBeInTheDocument();
    // Cash-flow alerts, affordability, insights, what-ifs and net worth.
    expect(screen.getByText(`${consents.length} active, 0 paused`)).toBeInTheDocument();
    expect(screen.getAllByRole('link', { name: /Money SOS|Start Money SOS/ }).length).toBeGreaterThan(0);
  });

  it('a plan shows every figure with its source, and approving asks first', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      'GET /cases/:id': { ...casePlanned, raised_by: { ...casePlanned.raised_by, user_id: RAHUL } },
      'GET /cases/:id/preauth': { found: false },
      'POST /cases/:id/approve': (_call: Call, params: Record<string, string>) => ({
        ...casePlanned,
        id: params.id,
        status: 'actions_submitted',
        approval: null,
      }),
    });
    const user = userEvent.setup();
    renderAt(`/app/cases/${casePlanned.id}`);

    const plan = (await screen.findByRole('heading', { name: 'Your plan' })).closest('section')!;
    for (const amount of ['₹1,60,000', '₹1,10,000', '₹20,000', '₹30,000']) {
      expect(within(plan).getAllByText(amount, { exact: false }).length).toBeGreaterThan(0);
    }
    const evidence = screen.getByRole('complementary', { name: 'Where these numbers come from' });
    expect(within(evidence).getAllByText('Source: Insurer · Checked 9 Dec 2026, 2:10 am', { exact: false }).length).toBeGreaterThan(0);
    expect(screen.getByText('Options are ranked only on cost, risk, time and effort. Commission never affects the ranking.')).toBeInTheDocument();

    // The header button (wide screens) and the bar under the options (narrow screens) do the same thing.
    expect(screen.getAllByRole('button', { name: 'Approve this plan' })).toHaveLength(2);
    await user.click(screen.getAllByRole('button', { name: 'Approve this plan' })[0]);
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('Send the cashless request to the insurer')).toBeInTheDocument();
    expect(calls.some((call) => call.path.endsWith('/approve'))).toBe(false);
    await user.click(within(dialog).getByRole('button', { name: 'Approve' }));

    await waitFor(() => expect(calls.some((call) => call.path.endsWith('/approve'))).toBe(true));
    const approve = calls.find((call) => call.path.endsWith('/approve'))!;
    expect(approve.body).toEqual({ option_id: casePlanned.plan.recommended_option_id });
    expect(await screen.findByText('Approved. Saathi is carrying out the plan.')).toBeInTheDocument();
  });

  it('someone who did not raise the case cannot approve it', async () => {
    const raisedByBaba = { ...casePlanned, raised_by: { user_id: 'baba', name: 'Vasant Deshmukh' } };
    fakeApi({ ...SIGNED_IN, 'GET /cases/:id': raisedByBaba, 'GET /cases/:id/preauth': { found: false } });
    renderAt(`/app/cases/${casePlanned.id}`);
    await screen.findByRole('heading', { name: 'Your plan' });
    expect(screen.queryByRole('button', { name: 'Approve this plan' })).not.toBeInTheDocument();
  });

  it('options a re-plan superseded are not shown again', async () => {
    const old = { ...casePlanned.options[0], id: 'old-option', label: 'Earlier claim plan', feasible: false, recommended: false, flags: ['superseded'] };
    fakeApi({
      ...SIGNED_IN,
      'GET /cases/:id': { ...casePlanned, options: [...casePlanned.options, old] },
      'GET /cases/:id/preauth': { found: false },
    });
    renderAt(`/app/cases/${casePlanned.id}`);
    await screen.findByRole('heading', { name: 'Your plan' });
    expect(screen.getByText(casePlanned.options[0].label, { selector: 'h3' })).toBeInTheDocument();
    expect(screen.queryByText('Earlier claim plan')).not.toBeInTheDocument();
  });

  it('Scam SOS says NOT blocked unless the bank confirmed it with a reference', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /fraud/sos/:id': fraudSos });
    renderAt(`/app/scam/${fraudSos.case.id}`);
    expect(await screen.findByText('Only what is marked blocked is blocked. Do the steps for the rest now.')).toBeInTheDocument();
    expect(screen.getByText('UPI on XXXXXXXX4521 is NOT blocked. Saathi cannot block it for you.')).toBeInTheDocument();
    expect(screen.getByText(/UPI blocked on XXXXXXXX7710, confirmed by Demo Savings Bank/)).toBeInTheDocument();
    expect(screen.getAllByText(/^Bank reference SYN-BLK-/).length).toBe(2);
    expect(screen.getByRole('link', { name: 'Call 1930' })).toHaveAttribute('href', 'tel:1930');
  });

  it('turning off a consent asks first, then deletes', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      'POST /aa/consents/:id/revoke': {
        consent: { ...consents[0], status: 'REVOKED' },
        deleted: { snapshots: 2, accounts: 2, transactions: 500, policies: 0 },
        provider_notified: true,
        provider_error: null,
      },
    });
    const user = userEvent.setup();
    renderAt('/app/consents');
    await screen.findByRole('heading', { name: 'Cash-flow alerts' });
    await user.click(screen.getAllByRole('button', { name: 'Turn off' })[0]);
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText(/Saathi will delete the data it holds under it/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Turn off' }));
    await waitFor(() => expect(calls.some((call) => call.path === `/aa/consents/${consents[0].id}/revoke`)).toBe(true));
    expect(await screen.findByText('Turned off. 504 records deleted.')).toBeInTheDocument();
  });

  it('an appeal shows its numbered sources and is sent only after approval', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      'GET /appeals/:id': appeal,
      'GET /cases/:id': { ...casePlanned, id: appeal.case_id, timeline: [] },
      'POST /appeals/:id/approve-send': { ...appeal, status: 'sent', grievance_ref: 'SYN-GRV-1', approval: null },
    });
    const user = userEvent.setup();
    renderAt(`/app/recover/appeals/${appeal.id}`);
    expect(await screen.findByRole('heading', { name: '₹18,000 deducted' })).toBeInTheDocument();
    expect(screen.getByText("The higher room was not the patient's choice")).toBeInTheDocument();
    expect(screen.getByText('Policy clause 4.2')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Approve and send to insurer' }));
    await user.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Approve' }));
    await waitFor(() => expect(calls.some((call) => call.path.endsWith('/approve-send'))).toBe(true));
    expect(calls.find((call) => call.path.endsWith('/approve-send'))!.body).toEqual({});
  });

  it('money owed shows the RBI deadline and compensation', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /money-owed': moneyOwed });
    renderAt('/app/recover/money-owed');
    expect(await screen.findByText('₹20,000 to Demo Multispeciality Hospital, Pune (synthetic)')).toBeInTheDocument();
    expect(screen.getByText('RBI rule: refund within 5 days, then ₹100 for each day late')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Raise dispute' })).toBeInTheDocument();
  });
});
