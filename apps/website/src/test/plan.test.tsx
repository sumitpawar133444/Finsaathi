import { act, fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import assistantScenario from '../../../mobile/test/fixtures/api/assistant_scenario.json';
import budget from '../../../mobile/test/fixtures/api/budget.json';
import onTrack from '../../../mobile/test/fixtures/api/plan_on_track.json';
import savedScenarios from '../../../mobile/test/fixtures/api/plan_scenarios.json';
import simulateDining from '../../../mobile/test/fixtures/api/plan_simulate_dining.json';
import simulateRent from '../../../mobile/test/fixtures/api/plan_simulate_rent.json';
import profile from '../../../mobile/test/fixtures/api/profile.json';
import history from '../../../mobile/test/fixtures/api/profile_history.json';
import subscriptions from '../../../mobile/test/fixtures/api/subscriptions.json';
import type { ChatAction } from '../api/types';
import { planHref } from '../components/planLook';
import { actionPath } from '../pages/app/assistantRoutes';
import { fakeApi, renderAt, SIGNED_IN, type Call } from './harness';

const COACH = {
  ...SIGNED_IN,
  'GET /profile': profile,
  'GET /profile/history': history,
  'GET /budget': budget,
  'GET /subscriptions': subscriptions,
  'GET /plan/scenarios': savedScenarios,
};
const DINING = [{ type: 'category_change', category: 'food', pct: '-30' }];
const CAR = profile.goals.find((goal) => goal.name === 'Car')!;
const SAVED = savedScenarios.scenarios[0];

function sent(calls: Call[], method: string, path: string): Call[] {
  return calls.filter((call) => call.method === method && call.path === path);
}

function goalRow(name: string): HTMLElement {
  const table = screen.getByRole('table', { name: 'Goal dates' });
  return within(table).getByRole('rowheader', { name: new RegExp(`^${name}`) }).closest('tr')!;
}

async function addDiningCut(user: ReturnType<typeof userEvent.setup>) {
  const form = await screen.findByRole('form', { name: 'Add change' });
  await waitFor(() => expect(within(form).getByRole('option', { name: 'Food and dining' })).toBeInTheDocument());
  await user.selectOptions(within(form).getByLabelText('Category'), 'Food and dining');
  fireEvent.change(within(form).getByRole('slider'), { target: { value: '-30' } });
  await user.click(within(form).getByRole('button', { name: 'Add change' }));
}

describe('money profile', () => {
  it('shows the server figures with their sources and saves the user’s own rent', async () => {
    const calls = fakeApi({ ...COACH, 'PATCH /profile': profile });
    const user = userEvent.setup();
    renderAt('/app/profile-money');
    expect(await screen.findByRole('heading', { level: 1, name: 'Money profile' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Money profile');

    const month = await screen.findByRole('region', { name: 'Each month' });
    expect(within(month).getByText('Income').nextElementSibling).toHaveTextContent('₹92,000');
    expect(within(month).getByText('Fixed costs').nextElementSibling).toHaveTextContent('₹49,098');
    expect(within(month).getByText('Variable spending').nextElementSibling).toHaveTextContent('₹44,066');
    expect(within(month).getByText('Left each month').nextElementSibling).toHaveTextContent('-₹1,164');
    expect(within(month).getByText(/^Averaged over 3 months, 1 Sep\w* 2026 to 30 Nov 2026$/)).toBeInTheDocument();

    const fixed = screen.getByRole('region', { name: 'Fixed costs' });
    expect(within(fixed).getByText('Rent').closest('li')).toHaveTextContent('You entered₹23,400');
    const fund = screen.getByRole('region', { name: 'Emergency fund' });
    expect(within(fund).getByText(/covers 1.23 months of essential spending. Your target: 6 months/)).toBeInTheDocument();
    expect(within(fund).getByText('Still to build').nextElementSibling).toHaveTextContent('₹2,75,392');
    expect(within(screen.getByRole('region', { name: 'Debts' })).getByText('Outstanding').nextElementSibling).toHaveTextContent('₹4,28,300');
    const goals = screen.getByRole('list', { name: 'Goals' });
    const car = within(goals).getByRole('heading', { name: 'Car' }).closest('li')!;
    expect(within(car).getByText('Behind')).toBeInTheDocument();
    expect(car).toHaveTextContent('Needs ₹28,400 a month · Expected to finish Oct 2030');
    expect(within(screen.getByRole('region', { name: 'Net worth' })).getByText('₹74,450')).toBeInTheDocument();
    expect(screen.getByText(`Where these numbers come from (${profile.facts.length})`)).toBeInTheDocument();
    expect(screen.getByText(/^Rules: config\/rules\/profile\.yaml, last checked 21 Nov 2026/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Edit your figures' }));
    const dialog = screen.getByRole('dialog', { name: 'Your own figures' });
    const rent = within(dialog).getByLabelText('Monthly rent (₹)');
    expect(rent).toHaveValue('23400');
    expect(within(dialog).getByLabelText('Monthly income (₹)')).toHaveAttribute('placeholder', '₹92,000');
    await user.clear(rent);
    await user.type(rent, 'abc');
    await user.click(within(dialog).getByRole('button', { name: 'Save' }));
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Enter an amount in rupees, like 25000.');
    expect(sent(calls, 'PATCH', '/profile')).toHaveLength(0);

    await user.clear(rent);
    await user.type(rent, '25,000');
    await user.clear(within(dialog).getByLabelText('Emergency fund target (months)'));
    await user.click(within(dialog).getByRole('button', { name: 'Save' }));
    expect(await screen.findByText('Your figures are saved. Saathi worked everything out again.')).toBeInTheDocument();
    expect(sent(calls, 'PATCH', '/profile')[0].body).toEqual({ rent: '25000', emergency_fund_target_months: null });
    await waitFor(() => expect(sent(calls, 'GET', '/profile/history').length).toBeGreaterThan(1));
  });

  it('shows what changed since the last snapshot, and what is still needed', async () => {
    fakeApi({
      ...COACH,
      'GET /profile': { ...profile, needs: [{ key: 'goals', reason: 'Add a goal with a target date to plan for it.' }] },
    });
    renderAt('/app/profile-money');
    const changes = await screen.findByRole('list', { name: 'Changes' });
    expect(within(changes).getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'Fixed costs up ₹2,400 since November 2026 (rent)',
      'Variable spending up ₹4,532 since November 2026 (credit card)',
    ]);
    const panel = screen.getByRole('region', { name: 'What changed' });
    const snapshots = within(panel).getByRole('table', { name: 'Snapshots' });
    expect(within(snapshots).getAllByRole('row')).toHaveLength(history.snapshots.length + 1);
    expect(within(snapshots).getAllByRole('row')[3]).toHaveTextContent('Dec 2026Your edit₹49,098₹44,066');
    expect(within(panel).getByText(`Where these numbers come from (${history.facts.length})`)).toBeInTheDocument();

    const needs = screen.getByRole('list', { name: 'What Saathi still needs' });
    expect(within(needs).getByText('Add a goal with a target date to plan for it.')).toBeInTheDocument();
    expect(within(needs).getByRole('link', { name: 'Add a goal' })).toHaveAttribute('href', '/app/goals?new=1');
  });
});

describe('budget', () => {
  it('shows the plan with the server warning, and saves edited amounts', async () => {
    const fits = { ...budget, warnings: [], check: { ...budget.check, left_over: '500.00', fits: true } };
    const calls = fakeApi({ ...COACH, 'PUT /budget': fits });
    const user = userEvent.setup();
    renderAt('/app/budget');
    expect(await screen.findByRole('heading', { level: 1, name: 'Budget' })).toBeInTheDocument();
    expect(await screen.findByRole('alert')).toHaveTextContent(
      'Your plan and goal contributions are ₹24,098 a month more than your income after fixed costs.',
    );
    const check = screen.getByRole('region', { name: 'Does the plan fit?' });
    expect(within(check).getByText('Left over').nextElementSibling).toHaveTextContent('-₹24,098');

    const table = screen.getByRole('table', { name: 'Plan by category' });
    expect(within(table).getAllByRole('row')).toHaveLength(budget.categories.length + 1);
    expect(within(table).getByRole('rowheader', { name: 'Food and dining' }).closest('tr')).toHaveTextContent('₹3,883');
    const food = within(table).getByLabelText('Plan for Food and dining');
    expect(food).toHaveValue('4000');
    await user.clear(food);
    await user.type(food, '3500');
    await user.click(screen.getByRole('button', { name: 'Save budget' }));

    expect(await screen.findByText('Budget saved')).toBeInTheDocument();
    const body = sent(calls, 'PUT', '/budget')[0].body as { categories: Array<{ category: string; amount: string }> };
    expect(body.categories).toHaveLength(budget.categories.length);
    expect(body.categories).toContainEqual({ category: 'food', amount: '3500' });
    expect(body.categories).toContainEqual({ category: 'credit_card', amount: '29000' });
    await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
    expect(within(screen.getByRole('region', { name: 'Does the plan fit?' })).getByText('Left over').nextElementSibling).toHaveTextContent('₹500');
  });
});

describe('what if', () => {
  it('models a 30% dining cut: baseline against the scenario, goal dates moving sooner, with sources', async () => {
    const calls = fakeApi({ ...COACH, 'POST /plan/simulate': simulateDining });
    const user = userEvent.setup();
    renderAt('/app/plan');
    expect(await screen.findByRole('heading', { level: 1, name: 'What if' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Simulate' })).toBeDisabled();
    await addDiningCut(user);
    const chips = screen.getByRole('list', { name: 'Changes to model' });
    expect(within(chips).getByText('Food and dining: -30%')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Simulate' }));

    const result = await screen.findByRole('region', { name: 'What this changes' });
    expect(sent(calls, 'POST', '/plan/simulate')[0].body).toEqual({ scenarios: DINING });
    expect(within(result).getByRole('note', { name: 'Modelling, not advice' })).toHaveTextContent('Not investment advice');
    const compare = within(result).getByRole('table', { name: 'Now and with your changes' });
    expect(within(compare).getByRole('rowheader', { name: 'Left after spending, Jan 2027' }).closest('tr')).toHaveTextContent('-₹1,098₹102+₹1,200');
    expect(within(compare).getByRole('rowheader', { name: 'Emergency fund, months (next month)' }).closest('tr')).toHaveTextContent('0.950.97+0.02');

    // The money going to each goal in the month the change reaches it (the emergency fund first, then the car).
    expect(goalRow('Car')).toHaveTextContent('₹28,400₹15,000 → ₹16,200in Oct 2027Oct 2030Jul 20303 months sooner');
    expect(goalRow('Emergency fund')).toHaveTextContent('₹8,000 → ₹9,200in Jan 2027');
    expect(goalRow('Emergency fund')).toHaveTextContent('Dec 2027Oct 20272 months sooner');
    expect(within(result).getByRole('figure', { name: 'Goal timeline' })).toHaveTextContent('As now Oct 2030 · with changes Jul 2030 · target Dec 2028');

    const thirty = within(result).getByRole('region', { name: 'The next 30 days' });
    expect(thirty).toHaveTextContent('Short by up to ₹4,800, from 5 Dec 2026 (lowest on 6 Dec 2026)');
    expect(thirty).toHaveTextContent('Short by up to ₹4,640, from 5 Dec 2026');
    expect(within(result).getByText(/^Where these numbers come from \(\d+\)$/)).toBeInTheDocument();
    expect(within(result).getByText(/^Rules: config\/rules\/plan\.yaml/)).toBeInTheDocument();
  });

  it('says calmly when the next 30 days have no shortfall, and never shows a funded goal as ₹0 a month', async () => {
    const clear = { short: false, amount: '0', first_date: null, lowest_date: '2026-12-03', lowest_balance: '12500.00' };
    const run = simulateDining.thirty_day!;
    const calm = {
      ...simulateDining,
      thirty_day: { ...run, baseline: { ...run.baseline, shortfall: clear }, scenario: { ...run.scenario, shortfall: clear } },
      goals: simulateDining.goals.map((goal) =>
        goal.name === 'Car'
          ? { ...goal, baseline: { ...goal.baseline, monthly_at_end: '0.00' }, scenario: { ...goal.scenario, monthly_at_end: '0.00' } }
          : goal,
      ),
    };
    fakeApi({ ...COACH, 'POST /plan/simulate': calm });
    renderAt(`/app/plan?scenarios=${encodeURIComponent(JSON.stringify(DINING))}`);
    const result = await screen.findByRole('region', { name: 'What this changes' });
    const thirty = within(result).getByRole('region', { name: 'The next 30 days' });
    expect(within(thirty).getAllByText('No shortfall in the next 30 days')).toHaveLength(2);
    expect(thirty).not.toHaveTextContent('Short by');
    expect(thirty).not.toHaveTextContent('₹0');
    expect(thirty.querySelector('.text-red-ink')).toBeNull();
    expect(goalRow('Car')).toHaveTextContent('₹15,000 → ₹16,200');
  });

  it('models rent going up by ₹5,000 from April: the car goal moves 21 months later', async () => {
    const calls = fakeApi({ ...COACH, 'POST /plan/simulate': simulateRent });
    const user = userEvent.setup();
    renderAt('/app/plan');
    const form = await screen.findByRole('form', { name: 'Add change' });
    await user.selectOptions(within(form).getByLabelText('Kind of change'), 'A fixed cost changes (like rent)');
    await waitFor(() => expect(within(form).getByRole('option', { name: 'Rent' })).toBeInTheDocument());
    await user.selectOptions(within(form).getByLabelText('Category'), 'Rent');
    await user.type(within(form).getByLabelText('Change a month (₹)'), '5000');
    fireEvent.change(within(form).getByLabelText('From (optional)'), { target: { value: '2027-04' } });
    await user.click(within(form).getByRole('button', { name: 'Add change' }));
    expect(screen.getByText('Rent: +₹5,000 a month from Apr 2027')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Simulate' }));

    const result = await screen.findByRole('region', { name: 'What this changes' });
    expect(sent(calls, 'POST', '/plan/simulate')[0].body).toEqual({
      scenarios: [{ type: 'fixed_cost_change', category: 'rent', delta: '5000', from_month: '2027-04' }],
    });
    const compare = within(result).getByRole('table', { name: 'Now and with your changes' });
    expect(within(compare).getByRole('rowheader', { name: 'Left after spending from Apr 2027' }).closest('tr')).toHaveTextContent('-₹1,098-₹6,098-₹5,000');
    expect(goalRow('Car')).toHaveTextContent('Oct 2030Jul 203221 months later');
    expect(goalRow('Emergency fund')).toHaveTextContent('Dec 2027Dec 2027No change');
  });

  it('saves, loads and deletes scenarios', async () => {
    const calls = fakeApi({
      ...COACH,
      'POST /plan/simulate': simulateDining,
      'POST /plan/scenarios': (call: Call) => ({ ...SAVED, id: 'new-id', ...(call.body as object) }),
      'DELETE /plan/scenarios/:id': undefined,
    });
    const user = userEvent.setup();
    renderAt('/app/plan');
    await addDiningCut(user);
    await user.click(screen.getByRole('button', { name: 'Simulate' }));
    const save = await screen.findByRole('region', { name: 'Keep this scenario' });
    await user.click(within(save).getByRole('button', { name: 'Save scenario' }));
    expect(within(save).getByText('Give it a name.')).toBeInTheDocument();
    await user.type(within(save).getByLabelText('Name'), 'Dining down');
    await user.click(within(save).getByRole('button', { name: 'Save scenario' }));
    expect(await screen.findByText('Saved “Dining down”')).toBeInTheDocument();
    expect(sent(calls, 'POST', '/plan/scenarios')[0].body).toEqual({ name: 'Dining down', scenarios: DINING });
    await waitFor(() => expect(sent(calls, 'GET', '/plan/scenarios').length).toBeGreaterThan(1));

    const saved = screen.getByRole('list', { name: 'Saved scenarios' });
    expect(within(saved).getByRole('heading', { name: SAVED.name }).closest('li')).toHaveTextContent(
      'Food and dining: -30% · Rent: +₹5,000 a month from Apr 2027',
    );
    await user.click(within(saved).getByRole('button', { name: `Load ${SAVED.name}` }));
    await waitFor(() => expect(sent(calls, 'POST', '/plan/simulate')).toHaveLength(2));
    expect(sent(calls, 'POST', '/plan/simulate')[1].body).toEqual({ scenarios: SAVED.scenarios });
    expect(within(screen.getByRole('list', { name: 'Changes to model' })).getAllByRole('listitem')).toHaveLength(2);

    await user.click(within(saved).getByRole('button', { name: `Delete ${SAVED.name}` }));
    const confirm = screen.getByRole('dialog', { name: `Delete “${SAVED.name}”?` });
    await user.click(within(confirm).getByRole('button', { name: 'Delete' }));
    expect(await screen.findByText('Scenario deleted')).toBeInTheDocument();
    expect(sent(calls, 'DELETE', `/plan/scenarios/${SAVED.id}`)).toHaveLength(1);
  });

  it('finds the cuts that bring a goal back on track, labelled modelling, and tries them', async () => {
    const calls = fakeApi({ ...COACH, 'POST /plan/goals/:id/on-track': onTrack, 'POST /plan/simulate': simulateDining });
    const user = userEvent.setup();
    renderAt('/app/plan');
    const panel = await screen.findByRole('region', { name: 'Get back on track' });
    await user.click(within(panel).getByRole('button', { name: 'Get back on track: Car' }));
    const result = await within(panel).findByRole('region', { name: 'Back on track: Car' });
    expect(sent(calls, 'POST', `/plan/goals/${CAR.id}/on-track`)).toHaveLength(1);
    expect(within(result).getByRole('note', { name: 'Modelling, not advice' })).toBeInTheDocument();
    expect(result).toHaveTextContent('Needs ₹13,400 more a month to finish by Dec 2028.');
    const cuts = within(result).getByRole('table', { name: 'Cuts' });
    expect(within(cuts).getByRole('rowheader', { name: 'Credit card' }).closest('tr')).toHaveTextContent('-20%limit 20%₹29,000 → ₹23,200₹5,800');
    expect(result).toHaveTextContent('Together these free up ₹8,600 a month.');
    expect(result).toHaveTextContent("Even the largest cuts allowed aren't enough to finish on time. With them it would finish around May 2029 (17 months sooner).");

    await user.click(within(result).getByRole('button', { name: 'Try these cuts in What if' }));
    await waitFor(() => expect(sent(calls, 'POST', '/plan/simulate')).toHaveLength(1));
    expect(sent(calls, 'POST', '/plan/simulate')[0].body).toEqual({ scenarios: onTrack.scenarios, allocate_to: onTrack.allocate_to });
    expect(within(screen.getByRole('list', { name: 'Changes to model' })).getAllByRole('listitem')).toHaveLength(3);
  });

  it('fills the builder in from the chat’s link and models it straight away', async () => {
    const calls = fakeApi({ ...COACH, 'POST /plan/simulate': simulateDining });
    renderAt(planHref(DINING));
    expect(await screen.findByRole('region', { name: 'What this changes' })).toBeInTheDocument();
    expect(sent(calls, 'POST', '/plan/simulate')[0].body).toEqual({ scenarios: DINING });
    expect(within(screen.getByRole('list', { name: 'Changes to model' })).getByText('Food and dining: -30%')).toBeInTheDocument();
  });

  it('search and the sidebar lead to the planning pages', async () => {
    fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    await user.click(within(sidebar).getByRole('button', { name: 'Planning' }));
    expect(within(sidebar).getByRole('link', { name: 'What if' })).toHaveAttribute('href', '/app/plan');
    await user.keyboard('{Control>}k{/Control}');
    const pages = within(screen.getByRole('dialog', { name: 'Search or jump to…' })).getByRole('group', { name: 'Pages' });
    expect(within(pages).getByRole('option', { name: 'Money profile' })).toBeInTheDocument();
    await user.click(within(pages).getByRole('option', { name: 'Budget' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/budget'));
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Budget');
  });

  it('speaks Hindi', async () => {
    fakeApi({ ...COACH, 'POST /plan/simulate': simulateDining });
    localStorage.setItem('saathi.locale', 'hi');
    renderAt(planHref(DINING), 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'अगर ऐसा हो तो' })).toBeInTheDocument();
    const result = await screen.findByRole('region', { name: 'इससे क्या बदलता है' });
    expect(within(result).getByRole('note', { name: 'अनुमान है, सलाह नहीं' })).toHaveTextContent('यह निवेश सलाह नहीं है');
    expect(within(result).getAllByText('3 महीने पहले').length).toBeGreaterThan(0);
    expect(within(result).getAllByText('2 महीने पहले').length).toBeGreaterThan(0);
  });
});

describe('Saathi and the planner', () => {
  it('shows the scenario card, labelled modelling, and opens the planner with the scenario', async () => {
    const turn = assistantScenario;
    fakeApi({
      ...COACH,
      'GET /assistant/conversations': [turn.conversation],
      'GET /assistant/conversations/:id': { ...turn.conversation, messages: [turn.user, turn.reply] },
      'POST /plan/simulate': simulateDining,
    });
    const { router } = renderAt(`/app/assistant/${turn.conversation.id}`);
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    const card = await within(thread).findByRole('region', { name: 'What if: modelled' });
    expect(within(card).getByRole('note', { name: 'Modelling, not advice' })).toBeInTheDocument();
    expect(within(card).getByText('Left in Jan 2027, as now').nextElementSibling).toHaveTextContent('-₹1,098');
    expect(within(card).getByText('Left in Jan 2027, with the change').nextElementSibling).toHaveTextContent('₹102');
    const goals = within(card).getByRole('list', { name: 'Goal dates' });
    expect(within(goals).getByText('Car').closest('li')).toHaveTextContent('Oct 2030 → Jul 20303 months sooner');
    expect(within(thread).getByText(`Where these numbers come from (${turn.reply.facts.length})`)).toBeInTheDocument();

    const href = planHref(DINING);
    expect(within(card).getByRole('link', { name: 'Open in What if' })).toHaveAttribute('href', href);
    const open = within(thread).getByRole('link', { name: 'Open the planner' });
    expect(open).toHaveAttribute('href', href);
    const action: ChatAction = { kind: 'open', label: 'Open', route: 'plan', params: { scenarios: DINING }, reply: null };
    expect(actionPath(action)).toBe(href);
    expect(actionPath({ ...action, params: null })).toBe('/app/plan');

    await act(() => router.navigate(href));
    expect(await screen.findByRole('region', { name: 'What this changes' })).toBeInTheDocument();
  });
});
