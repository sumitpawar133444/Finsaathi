import { act, cleanup, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import alertsCoach from '../../../mobile/test/fixtures/api/alerts_coach.json';
import investment from '../../../mobile/test/fixtures/api/assistant_investment_disclosure.json';
import budget from '../../../mobile/test/fixtures/api/budget.json';
import profile from '../../../mobile/test/fixtures/api/profile.json';
import simulateDining from '../../../mobile/test/fixtures/api/plan_simulate_dining.json';
import savedScenarios from '../../../mobile/test/fixtures/api/plan_scenarios.json';
import reviewMonth from '../../../mobile/test/fixtures/api/review_month.json';
import reviews from '../../../mobile/test/fixtures/api/reviews.json';
import subscriptions from '../../../mobile/test/fixtures/api/subscriptions.json';
import { planHref } from '../components/planLook';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const DRIFT = alertsCoach.find((alert) => alert.type === 'budget_drift')!;
const READY = alertsCoach.find((alert) => alert.type === 'monthly_review_ready')!;
const GOA = DRIFT.data.goal_effect!.goal_id;
const SHOPPING_CUT = [{ type: 'category_change', category: 'shopping', pct: '-20' }];
/** The nudge's What if: this month's projected overspend (a one-off next month) and the cut, as the nudge models it. */
const NUDGE_WHAT_IF = DRIFT.data.option!.params.scenarios;
const NARRATION_EN = reviewMonth.narration.texts.en;
const DISCLOSURE_EN = reviewMonth.disclosure.en;

const COACH = {
  ...SIGNED_IN,
  'GET /alerts': alertsCoach,
  'GET /reviews': reviews,
  'GET /reviews/:month': reviewMonth,
};

function sent(calls: Call[], method: string, path: string): Call[] {
  return calls.filter((call) => call.method === method && call.path === path);
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

describe('off-plan nudges and the review alert', () => {
  it('the budget drift alert explains itself with sources and opens What if filled in for the goal', async () => {
    fakeApi(COACH);
    renderAt(`/app/alerts?id=${DRIFT.id}`);
    const detail = (await screen.findByRole('heading', { level: 2, name: DRIFT.title })).closest('article')!;
    expect(within(detail).getByText('Off plan')).toBeInTheDocument();
    expect(within(detail).getByText(DRIFT.body)).toBeInTheDocument();
    const tryIt = within(detail).getByRole('link', { name: 'Try it in What if' });
    expect(NUDGE_WHAT_IF).toEqual([
      { type: 'one_off', amount: '2001.00', month: '2026-12', label: "This month's overspend", direction: 'expense' },
      ...SHOPPING_CUT,
    ]);
    expect(tryIt).toHaveAttribute('href', planHref(NUDGE_WHAT_IF, GOA));
    expect(tryIt.getAttribute('href')).toContain(`allocate_to=${GOA}`);
    expect(within(detail).getByText('Normal by now for shopping')).toBeInTheDocument();
    expect(within(detail).getByText('core.signals.drift:pace (plan x day / days in month)')).toBeInTheDocument();
    expect(within(detail).getByText('120%')).toBeInTheDocument();
  });

  it('the review alert opens the review', async () => {
    fakeApi(COACH);
    renderAt(`/app/alerts?id=${READY.id}`);
    const detail = (await screen.findByRole('heading', { level: 2, name: READY.title })).closest('article')!;
    expect(within(detail).getByText('Monthly review')).toBeInTheDocument();
    expect(within(detail).getByRole('link', { name: 'Open the review' })).toHaveAttribute('href', '/app/reviews/2026-11');
  });

  it('Home lists both, with the nudge option and the review-ready card', async () => {
    fakeApi(COACH);
    renderAt('/app');
    const attention = (await screen.findByRole('heading', { name: 'Needs your attention' })).closest('section')!;
    await within(attention).findByText(DRIFT.title);
    expect(within(attention).getByRole('link', { name: 'Try Shopping −20% in What if' })).toHaveAttribute('href', planHref(NUDGE_WHAT_IF, GOA));
    expect(within(attention).getByRole('link', { name: `Open the review: ${READY.title}` })).toHaveAttribute('href', '/app/reviews/2026-11');

    const card = screen.getByRole('region', { name: READY.title });
    expect(within(card).getByText(READY.body)).toBeInTheDocument();
    expect(within(card).getByRole('link', { name: 'Open the review' })).toHaveAttribute('href', '/app/reviews/2026-11');
  });

  it('Home shows no review card once that alert is dismissed', async () => {
    fakeApi({ ...COACH, 'GET /alerts': alertsCoach.map((alert) => (alert.id === READY.id ? { ...alert, status: 'dismissed' } : alert)) });
    renderAt('/app');
    const attention = (await screen.findByRole('heading', { name: 'Needs your attention' })).closest('section')!;
    await within(attention).findByText(DRIFT.title);
    expect(screen.queryByRole('region', { name: READY.title })).not.toBeInTheDocument();
  });

  it('What if opens with the nudge option and the goal it helps', async () => {
    const calls = fakeApi({
      ...COACH,
      'GET /profile': profile,
      'GET /budget': budget,
      'GET /subscriptions': subscriptions,
      'GET /plan/scenarios': savedScenarios,
      'POST /plan/simulate': simulateDining,
    });
    renderAt(planHref(NUDGE_WHAT_IF, GOA));
    expect(await screen.findByRole('region', { name: 'What this changes' })).toBeInTheDocument();
    expect(sent(calls, 'POST', '/plan/simulate')[0].body).toEqual({ scenarios: NUDGE_WHAT_IF, allocate_to: GOA });
  });
});

describe('monthly review', () => {
  it('the sidebar, search and breadcrumb lead to the reviews', async () => {
    fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    const planning = within(sidebar).getByRole('group', { name: 'Planning' });
    await user.click(within(planning).getByRole('button', { name: 'Planning' }));
    expect(within(planning).getByRole('link', { name: 'Monthly review' })).toHaveAttribute('href', '/app/reviews');

    await user.keyboard('{Control>}k{/Control}');
    const pages = within(screen.getByRole('dialog', { name: 'Search or jump to…' })).getByRole('group', { name: 'Pages' });
    await user.click(within(pages).getByRole('option', { name: 'Monthly review' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/reviews'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Monthly review' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Monthly review');

    await act(() => router.navigate('/app/reviews/2026-11'));
    const crumbs = screen.getByRole('navigation', { name: 'Breadcrumb' });
    expect(within(crumbs).getByRole('link', { name: 'Monthly review' })).toHaveAttribute('href', '/app/reviews');
    expect(crumbs).toHaveTextContent('Nov 2026');
  });

  it('lists the months and opens one', async () => {
    fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app/reviews');
    const months = await screen.findByRole('list', { name: 'Months you can review' });
    expect(within(months).getAllByRole('link')).toHaveLength(reviews.months.length);
    await user.click(within(months).getByRole('link', { name: 'November 2026' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/reviews/2026-11'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Your November 2026 review' })).toBeInTheDocument();
  });

  it('says what a review needs when there is no month yet', async () => {
    fakeApi({ ...COACH, 'GET /reviews': { as_of: '2026-11-21', months: [], needs: [{ key: 'account_data', reason: 'No finished month of account data yet.' }] } });
    renderAt('/app/reviews');
    expect(await screen.findByText('No review yet')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Link accounts' })).toBeInTheDocument();
  });

  it('shows every section with its sources, the narration and the disclosure', async () => {
    const calls = fakeApi(COACH);
    renderAt('/app/reviews/2026-11');
    expect(await screen.findByRole('heading', { level: 1, name: 'Your November 2026 review' })).toBeInTheDocument();
    expect(sent(calls, 'GET', '/reviews/2026-11')[0].query).toEqual({ lang: 'en' });

    const short = screen.getByRole('region', { name: 'The month in short' });
    expect(within(short).getByText(NARRATION_EN)).toBeInTheDocument();
    expect(within(short).getByRole('note', { name: 'Not investment advice' })).toHaveTextContent(DISCLOSURE_EN);

    const money = screen.getByRole('region', { name: 'Money in and out' });
    const figure = (label: string) => within(money).getByText(label, { selector: 'dt' }).parentElement!;
    expect(figure('Money in')).toHaveTextContent('₹1,10,000');
    expect(figure('Spending')).toHaveTextContent('₹68,552');
    expect(figure('Kept')).toHaveTextContent('₹41,448');
    expect(within(money).getByText('From 39 transactions')).toBeInTheDocument();
    expect(within(money).getByText('Where these numbers come from (4)')).toBeInTheDocument();

    const plan = screen.getByRole('region', { name: 'Spending against your plan' });
    const shopping = within(plan).getByRole('rowheader', { name: 'Shopping' }).closest('tr')!;
    expect(within(shopping).getByText('₹6,532')).toBeInTheDocument();
    expect(within(shopping).getByText('₹5,000')).toBeInTheDocument();
    expect(within(shopping).getByText('+₹1,532')).toBeInTheDocument();
    expect(within(shopping).getByText('Over plan')).toBeInTheDocument();
    expect(within(plan).getByText('Budget plan for shopping')).toBeInTheDocument();
    expect(within(plan).getAllByText('budget_plans/shopping').length).toBeGreaterThan(0);

    const changes = screen.getByRole('region', { name: 'Biggest changes' });
    expect(within(changes).getByText('Compared with Oct 2026')).toBeInTheDocument();
    const food = within(changes).getByText('Food and dining').closest('li')!;
    expect(food).toHaveTextContent('₹4,000 → ₹2,450');
    expect(food).toHaveTextContent('-₹1,550');

    const subs = screen.getByRole('region', { name: 'Subscriptions' });
    expect(within(subs).getByText('Spotify: ₹119 → ₹139 (+₹20)')).toBeInTheDocument();
    expect(within(subs).getByText('Price rise')).toBeInTheDocument();

    const goals = screen.getByRole('region', { name: 'Goals' });
    expect(within(goals).getByText('Goa trip')).toBeInTheDocument();
    expect(within(goals).getByText('Expected Apr 2027 · Target Mar 2027 · This month: No change')).toBeInTheDocument();

    const fund = screen.getByRole('region', { name: 'Emergency fund' });
    expect(within(fund).getByText('1.61 months')).toBeInTheDocument();
    expect(within(fund).getByText('Months of essential spending your bank balance covers')).toBeInTheDocument();

    const health = screen.getByRole('region', { name: 'Financial health score' });
    expect(within(health).getByText('74 out of 100')).toBeInTheDocument();
    expect(within(health).getByText('The same as last month')).toBeInTheDocument();

    const wins = screen.getByRole('region', { name: 'What went well' });
    expect(within(wins).getByText('Food and dining: ₹1,550 under plan')).toBeInTheDocument();

    const scenario = screen.getByRole('region', { name: 'One scenario to try next month' });
    expect(within(scenario).getByText('Shopping −20%')).toBeInTheDocument();
    expect(within(scenario).getByText('2 months sooner')).toBeInTheDocument();
    expect(within(scenario).getByRole('link', { name: 'Try it in What if' })).toHaveAttribute('href', planHref(SHOPPING_CUT));
    expect(within(scenario).getByText('Freed a month by the cut')).toBeInTheDocument();
  });

  it('Print / Save as PDF fetches the page with the token and opens it from a Blob URL', async () => {
    const calls = fakeApi({
      ...COACH,
      'GET /reviews/:month/print': () =>
        new Response('<!doctype html><title>Review</title>', { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } }),
    });
    const win = { opener: {} as unknown, location: { replace: vi.fn() }, close: vi.fn() };
    const open = vi.spyOn(window, 'open').mockImplementation(() => win as unknown as Window);
    URL.createObjectURL = vi.fn(() => 'blob:review');
    URL.revokeObjectURL = vi.fn();
    const user = userEvent.setup();
    renderAt('/app/reviews/2026-11');
    await user.click(await screen.findByRole('button', { name: 'Print / Save as PDF' }));

    expect(open).toHaveBeenCalledWith('', '_blank');
    await waitFor(() => expect(win.location.replace).toHaveBeenCalledWith('blob:review'));
    expect(win.opener).toBeNull();
    const print = sent(calls, 'GET', '/reviews/2026-11/print')[0];
    expect(print.query).toEqual({ lang: 'en' });
    expect(print.headers.Authorization).toBe('Bearer test-access');
    const blob = vi.mocked(URL.createObjectURL).mock.calls[0][0] as Blob;
    expect(blob.type).toContain('text/html');
  });

  it('says so when the browser blocks the print window, and closes it when the page fails', async () => {
    const calls = fakeApi({ ...COACH, 'GET /reviews/:month/print': status(404, { detail: 'No review for that month yet.' }) });
    const open = vi.spyOn(window, 'open').mockImplementation(() => null);
    const user = userEvent.setup();
    renderAt('/app/reviews/2026-11');
    await user.click(await screen.findByRole('button', { name: 'Print / Save as PDF' }));
    expect(await screen.findByText(/Allow pop-ups for this site/)).toBeInTheDocument();
    expect(sent(calls, 'GET', '/reviews/2026-11/print')).toHaveLength(0);

    const win = { opener: null, location: { replace: vi.fn() }, close: vi.fn() };
    open.mockImplementation(() => win as unknown as Window);
    await user.click(screen.getByRole('button', { name: 'Print / Save as PDF' }));
    await waitFor(() => expect(win.close).toHaveBeenCalled());
    expect(await screen.findByText('No review for that month yet.')).toBeInTheDocument();
    expect(win.location.replace).not.toHaveBeenCalled();
  });

  it('reads the narration aloud', async () => {
    localStorage.setItem('saathi.voiceConsent', 'yes');
    vi.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(() => Promise.resolve());
    vi.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(() => undefined);
    URL.createObjectURL = vi.fn(() => 'blob:clip');
    URL.revokeObjectURL = vi.fn();
    const calls = fakeApi({
      ...COACH,
      'POST /speech/speak': () => new Response(new Blob([new Uint8Array([0x52, 0x49, 0x46, 0x46])], { type: 'audio/wav' }), { status: 200, headers: { 'content-type': 'audio/wav' } }),
    });
    const user = userEvent.setup();
    renderAt('/app/reviews/2026-11');
    const short = await screen.findByRole('region', { name: 'The month in short' });
    await user.click(within(short).getByRole('button', { name: 'Listen' }));
    expect(await within(short).findByRole('button', { name: 'Stop' })).toBeInTheDocument();
    expect(sent(calls, 'POST', '/speech/speak')[0].body).toEqual({ text: NARRATION_EN.slice(0, 1500), language: 'en', consent_to_process_voice: true });
  });

  it('speaks Hindi: asks for the Hindi review and shows its narration and disclosure', async () => {
    const calls = fakeApi(COACH);
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/reviews/2026-11', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'आपकी नवंबर 2026 की समीक्षा' })).toBeInTheDocument();
    expect(sent(calls, 'GET', '/reviews/2026-11')[0].query).toEqual({ lang: 'hi' });
    expect(screen.getByText(reviewMonth.narration.texts.hi)).toBeInTheDocument();
    expect(screen.getByText(reviewMonth.disclosure.hi)).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'प्लान के मुक़ाबले ख़र्च' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'प्रिंट / PDF के रूप में सेव करें' })).toBeInTheDocument();
  });
});

describe('the coach disclosure in the chat', () => {
  it('shows the server disclosure under an investment answer', async () => {
    const conversation = { ...investment.conversation, messages: [investment.user, investment.reply] };
    fakeApi({
      ...SIGNED_IN,
      'GET /assistant/conversations': [investment.conversation],
      'GET /assistant/conversations/:id': conversation,
    });
    renderAt(`/app/assistant/${investment.conversation.id}`);
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    await within(thread).findByText(/I don't name funds, shares or schemes/);
    expect(within(thread).getAllByRole('note', { name: 'Not investment advice' })).toHaveLength(1);
    expect(within(thread).getByRole('note', { name: 'Not investment advice' })).toHaveTextContent(investment.reply.disclosure.en);
  });
});

describe('Priya demo tools', () => {
  it('loads the Priya data mid-month and fills in her number', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      'POST /auth/refresh': status(401),
      'POST /dev/seed/priya': { phone: '+910000000301', stage: 'mid_month' },
      'POST /auth/otp/request': { sent_to: '+91 ••••• 0301', expires_at: '2026-12-02T14:05:00Z', resend_after_seconds: 30 },
    });
    const user = userEvent.setup();
    renderAt('/login');
    await user.click(await screen.findByRole('button', { name: 'Load the Priya demo data' }));
    expect(await screen.findByText(/Priya's demo data loaded/)).toBeInTheDocument();
    expect(sent(calls, 'POST', '/dev/seed/priya')[0].query).toEqual({ stage: 'mid_month' });

    expect(screen.getByRole('button', { name: 'Rahul' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Baba' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Priya' }));
    await user.click(screen.getByRole('button', { name: 'Send code' }));
    await screen.findByRole('heading', { name: 'Enter the code' });
    expect(sent(calls, 'POST', '/auth/otp/request')[0].body).toMatchObject({ phone: '+910000000301' });
  });
});
