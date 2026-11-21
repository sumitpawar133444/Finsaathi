import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import draftTurn from '../../../mobile/test/fixtures/api/assistant_goal_draft.json';
import goalFixture from '../../../mobile/test/fixtures/api/goal.json';
import goalsFixture from '../../../mobile/test/fixtures/api/goals.json';
import type { ChatTurn, Goal } from '../api/types';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const GOALS = goalsFixture as Goal[];
const [FUND, CAR] = GOALS;

/** A goal as the server would send it back, figures included: the page must show these, not work them out. */
function serverGoal(overrides: Partial<Goal>): Goal {
  return { ...structuredClone(goalFixture as Goal), ...overrides };
}

const BIKE = serverGoal({
  id: '6a0a3b4e-0000-4000-8000-00000000b1ce',
  name: 'Bike',
  type: 'vehicle',
  target_amount: '200000.00',
  target_date: '2029-06-30',
  current_savings: '50000.00',
  monthly_contribution: null,
  priority: 'high',
  remaining: '150000.00',
  progress_pct: 25,
  months_left: 30,
  required_monthly: '5000.00',
  expected_completion: null,
  on_track: null,
});

const DONE = serverGoal({
  id: '0d0d0d0d-0000-4000-8000-000000000d0e',
  name: 'Laptop',
  type: 'custom',
  status: 'completed',
  target_amount: '60000.00',
  current_savings: '60000.00',
  remaining: '0.00',
  progress_pct: 100,
});

/** A small in-memory goals server: GET shows whatever the last write left behind. */
function goalsApi(initial: Goal[], created: Goal = BIKE) {
  const rows = new Map(initial.map((goal) => [goal.id, structuredClone(goal)]));
  return {
    'GET /goals': () => [...rows.values()],
    'POST /goals': () => {
      rows.set(created.id, structuredClone(created));
      return created;
    },
    'PATCH /goals/:id': (call: Call, { id }: Record<string, string>) => {
      const row = rows.get(id)!;
      Object.assign(row, call.body);
      return row;
    },
    'DELETE /goals/:id': (_call: Call, { id }: Record<string, string>) => {
      rows.delete(id);
      return undefined;
    },
  };
}

async function card(name: string) {
  return screen.findByRole('listitem', { name });
}

/** The card's figures (the <dl>), apart from the sources list that repeats their labels. */
function figure(goalCard: HTMLElement, label: string) {
  return within(goalCard.querySelector('dl')!).getByText(label).parentElement!;
}

function writes(calls: Call[], method: string) {
  return calls.filter((call) => call.method === method && call.path.startsWith('/goals'));
}

describe('Goals page', () => {
  it('shows each goal with the server’s figures, the on-track line and every number’s source', async () => {
    fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    renderAt('/app/goals');
    expect(await screen.findByRole('heading', { level: 1, name: 'Goals' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Goals');

    const fund = await card('Emergency fund');
    expect(within(fund).getByText('Emergency fund · High priority')).toBeInTheDocument();
    expect(within(fund).getByText('Active')).toBeInTheDocument();
    const bar = within(fund).getByRole('progressbar', { name: 'Progress towards Emergency fund' });
    expect(bar).toHaveAttribute('aria-valuenow', '40');
    expect(bar).toHaveAttribute('aria-valuemin', '0');
    expect(bar).toHaveAttribute('aria-valuemax', '100');
    expect(bar).toHaveAttribute('aria-valuetext', '40% saved');
    expect(within(fund).getByText('₹60,000 saved of ₹1,50,000')).toBeInTheDocument();
    expect(figure(fund, 'Still to save')).toHaveTextContent('Still to save₹90,000');
    expect(figure(fund, 'Needed each month')).toHaveTextContent('Needed each month₹7,500to reach it by Dec 2027');
    expect(figure(fund, 'Expected to finish')).toHaveTextContent('Expected to finish2 Dec 2027');
    expect(within(fund).getByText('On track: you put aside ₹8,000 a month and ₹7,500 is needed.')).toBeInTheDocument();

    const sources = within(fund).getByText(`Where these numbers come from (${FUND.facts.length})`).closest('details')!;
    expect(sources).not.toHaveAttribute('open');
    expect(within(sources).getAllByText(/^Source: What you entered/)).toHaveLength(4);
    expect(within(sources).getAllByText(/^Source: Saathi's calculation/)).toHaveLength(6);
    expect(within(sources).getByText('On track').closest('li')).toHaveTextContent('Yes');

    const car = await card('Car');
    expect(within(car).getByRole('progressbar', { name: 'Progress towards Car' })).toHaveAttribute('aria-valuenow', '15');
    expect(figure(car, 'Needed each month')).toHaveTextContent('₹28,400');
    expect(within(car).getByText('Not on track yet: you put aside ₹15,000 a month, but ₹28,400 is needed.')).toBeInTheDocument();
    expect(CAR.on_track).toBe(false);
  });

  it('shows an empty state that opens the add-goal form', async () => {
    fakeApi({ ...SIGNED_IN, ...goalsApi([]) });
    const user = userEvent.setup();
    renderAt('/app/goals');
    expect(await screen.findByText('No goals yet')).toBeInTheDocument();
    const buttons = screen.getAllByRole('button', { name: 'Add a goal' });
    expect(buttons).toHaveLength(2);
    await user.click(buttons[1]);
    expect(screen.getByRole('dialog', { name: 'Add a goal' })).toBeInTheDocument();
  });

  it('keeps completed goals in a collapsed section', async () => {
    fakeApi({ ...SIGNED_IN, ...goalsApi([...GOALS, DONE]) });
    renderAt('/app/goals');
    const current = await screen.findByRole('list', { name: 'Your goals' });
    expect(within(current).getAllByRole('listitem', { name: /./ }).map((item) => item.getAttribute('aria-label'))).toEqual(['Emergency fund', 'Car']);
    const section = screen.getByText('Completed (1)').closest('details')!;
    expect(section).not.toHaveAttribute('open');
    const laptop = within(section).getByRole('listitem', { name: 'Laptop' });
    expect(within(laptop).getByText('Completed', { selector: 'span' })).toBeInTheDocument();
    expect(within(laptop).getByRole('progressbar', { name: 'Progress towards Laptop' })).toHaveAttribute('aria-valuenow', '100');
  });

  it('adds a goal: sends what was typed, then shows the server’s figures', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    const user = userEvent.setup();
    renderAt('/app/goals');
    await card('Car');
    await user.click(screen.getByRole('button', { name: 'Add a goal' }));
    const dialog = screen.getByRole('dialog', { name: 'Add a goal' });

    await user.type(within(dialog).getByLabelText('Goal name'), '  Bike ');
    await user.selectOptions(within(dialog).getByLabelText('Type'), 'Vehicle');
    await user.selectOptions(within(dialog).getByLabelText('Priority'), 'High');
    await user.type(within(dialog).getByLabelText('Target amount (₹)'), '2,00,000');
    await user.type(within(dialog).getByLabelText('Saved so far (₹)'), '50000');
    fireEvent.change(within(dialog).getByLabelText('Target month (optional)'), { target: { value: '2029-06' } });
    await user.click(within(dialog).getByRole('button', { name: 'Save goal' }));

    await waitFor(() => expect(writes(calls, 'POST')).toHaveLength(1));
    expect(writes(calls, 'POST')[0].body).toEqual({
      name: 'Bike',
      type: 'vehicle',
      target_amount: '200000',
      current_savings: '50000',
      target_date: '2029-06-30',
      priority: 'high',
    });
    expect(await screen.findByText('Goal added.')).toBeInTheDocument();
    expect(screen.queryByRole('dialog', { name: 'Add a goal' })).not.toBeInTheDocument();
    const bike = await card('Bike');
    expect(figure(bike, 'Still to save')).toHaveTextContent('₹1,50,000');
    expect(figure(bike, 'Needed each month')).toHaveTextContent('₹5,000to reach it by Jun 2029');
    expect(within(bike).getByText("Add what you put aside each month to see if you're on track.")).toBeInTheDocument();
  });

  it('edits a goal, sending only what changed', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    const user = userEvent.setup();
    renderAt('/app/goals');
    await user.click(within(await card('Emergency fund')).getByRole('button', { name: 'Actions for Emergency fund' }));
    await user.click(screen.getByRole('menuitem', { name: 'Edit' }));
    const dialog = screen.getByRole('dialog', { name: 'Edit goal' });
    expect(within(dialog).getByLabelText('Goal name')).toHaveValue('Emergency fund');
    expect(within(dialog).getByLabelText('Type')).toHaveValue('emergency_fund');
    expect(within(dialog).getByLabelText('Priority')).toHaveValue('high');
    expect(within(dialog).getByLabelText('Target amount (₹)')).toHaveValue('150000');
    expect(within(dialog).getByLabelText('Saved so far (₹)')).toHaveValue('60000');
    expect(within(dialog).getByLabelText('Target month (optional)')).toHaveValue('2027-12');
    const monthly = within(dialog).getByLabelText('You put aside each month (₹, optional)');
    expect(monthly).toHaveValue('8000');

    await user.clear(monthly);
    await user.type(monthly, '9000');
    await user.click(within(dialog).getByRole('button', { name: 'Save goal' }));
    await waitFor(() => expect(writes(calls, 'PATCH')).toHaveLength(1));
    expect(writes(calls, 'PATCH')[0]).toMatchObject({ path: `/goals/${FUND.id}`, body: { monthly_contribution: '9000' } });
    expect(await screen.findByText('Goal updated.')).toBeInTheDocument();
  });

  it('pauses and resumes a goal from its actions menu', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    const user = userEvent.setup();
    renderAt('/app/goals');
    const menu = async () => user.click(within(await card('Car')).getByRole('button', { name: 'Actions for Car' }));
    await menu();
    expect(screen.getAllByRole('menuitem').map((item) => item.textContent)).toEqual(['Edit', 'Pause', 'Mark as complete', 'Delete']);
    await user.click(screen.getByRole('menuitem', { name: 'Pause' }));

    await waitFor(() => expect(writes(calls, 'PATCH')).toHaveLength(1));
    expect(writes(calls, 'PATCH')[0]).toMatchObject({ path: `/goals/${CAR.id}`, body: { status: 'paused' } });
    expect(await screen.findByText('Goal paused.')).toBeInTheDocument();
    expect(await within(await card('Car')).findByText("Paused. Resume it to see when you'll finish.")).toBeInTheDocument();

    await menu();
    await user.click(screen.getByRole('menuitem', { name: 'Resume' }));
    await waitFor(() => expect(writes(calls, 'PATCH')).toHaveLength(2));
    expect(writes(calls, 'PATCH')[1].body).toEqual({ status: 'active' });
    expect(await screen.findByText('Goal resumed.')).toBeInTheDocument();
  });

  it('deletes a goal only after asking', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    const user = userEvent.setup();
    renderAt('/app/goals');
    await user.click(within(await card('Car')).getByRole('button', { name: 'Actions for Car' }));
    await user.click(screen.getByRole('menuitem', { name: 'Delete' }));
    const dialog = await screen.findByRole('dialog', { name: 'Delete this goal?' });
    expect(within(dialog).getByText("“Car” will be deleted. This can't be undone.")).toBeInTheDocument();
    expect(writes(calls, 'DELETE')).toHaveLength(0);
    await user.click(within(dialog).getByRole('button', { name: 'Delete goal' }));

    await waitFor(() => expect(writes(calls, 'DELETE')).toHaveLength(1));
    expect(writes(calls, 'DELETE')[0].path).toBe(`/goals/${CAR.id}`);
    expect(await screen.findByText('Goal deleted.')).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole('listitem', { name: 'Car' })).not.toBeInTheDocument());
    expect(screen.getByRole('listitem', { name: 'Emergency fund' })).toBeInTheDocument();
  });

  it('shows the server’s validation errors next to the field they are about', async () => {
    const replies = [
      status(422, { detail: [{ type: 'greater_than', loc: ['body', 'target_amount'], msg: 'Input should be greater than 0' }] }),
      status(422, { detail: 'Choose a target date after today.' }),
      status(422, { detail: 'You can keep up to 20 goals. Delete one you no longer need first.' }),
    ];
    fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS), 'POST /goals': () => replies.shift() });
    const user = userEvent.setup();
    renderAt('/app/goals');
    await card('Car');
    await user.click(screen.getByRole('button', { name: 'Add a goal' }));
    const dialog = screen.getByRole('dialog', { name: 'Add a goal' });
    const save = within(dialog).getByRole('button', { name: 'Save goal' });

    await user.click(save);
    expect(within(dialog).getByLabelText('Goal name')).toHaveAccessibleDescription('Fill this in to save the goal.');
    expect(within(dialog).getByLabelText('Target amount (₹)')).toHaveAttribute('aria-invalid', 'true');

    await user.type(within(dialog).getByLabelText('Goal name'), 'Trip');
    await user.type(within(dialog).getByLabelText('Target amount (₹)'), '0');
    await user.click(save);
    const target = within(dialog).getByLabelText('Target amount (₹)');
    await waitFor(() => expect(target).toHaveAccessibleDescription('Input should be greater than 0'));
    expect(target).toHaveAttribute('aria-invalid', 'true');
    expect(within(dialog).getByLabelText('Goal name')).not.toHaveAttribute('aria-invalid');

    fireEvent.change(within(dialog).getByLabelText('Target month (optional)'), { target: { value: '2026-01' } });
    await user.click(save);
    await waitFor(() =>
      expect(within(dialog).getByLabelText('Target month (optional)')).toHaveAccessibleDescription('Choose a target date after today.'),
    );
    expect(target).not.toHaveAttribute('aria-invalid');

    await user.click(save);
    expect(await within(dialog).findByRole('alert')).toHaveTextContent('You can keep up to 20 goals. Delete one you no longer need first.');
    expect(screen.getByRole('dialog', { name: 'Add a goal' })).toBeInTheDocument();
  });

  it('speaks Hindi', async () => {
    fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/goals', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'लक्ष्य' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'लक्ष्य जोड़ें' })).toBeInTheDocument();
    const fund = await card('Emergency fund');
    expect(within(fund).getByText('इमरजेंसी फ़ंड · सबसे ज़रूरी')).toBeInTheDocument();
    expect(within(fund).getByText('चालू')).toBeInTheDocument();
    expect(within(fund).getByText('₹1,50,000 में से ₹60,000 जमा')).toBeInTheDocument();
    expect(figure(fund, 'हर महीने चाहिए')).toHaveTextContent('₹7,500');
    expect(within(fund).getByText('सही राह पर: आप हर महीने ₹8,000 अलग रखते हैं और ₹7,500 चाहिए।')).toBeInTheDocument();
    expect(within(fund).getByRole('progressbar', { name: 'Emergency fund की ओर प्रगति' })).toHaveAttribute('aria-valuetext', '40% जमा');
    expect(within(fund).getByText('ये आँकड़े कहाँ से आए (10)')).toBeInTheDocument();
    expect(within(fund).getAllByText(/^स्रोत: आपने जो भरा/).length).toBe(4);
  });
});

describe('goals from the Saathi chat', () => {
  const turn = draftTurn as unknown as ChatTurn;

  it('shows the goal draft card, and "Create this goal" opens the form filled in', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      ...goalsApi(GOALS, serverGoal({ id: 'c0ffee00-0000-4000-8000-0000000000ca', name: 'Car', type: 'vehicle', priority: 'medium' })),
      'GET /assistant/conversations': [],
      'GET /assistant/conversations/:id': { ...turn.conversation, messages: [turn.user, turn.reply] },
      'POST /assistant/messages': turn,
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), `${turn.user.text}{Enter}`);

    const draft = (await screen.findByRole('heading', { name: 'New goal: Car' })).closest('section')!;
    expect(within(draft).getByText('Vehicle')).toBeInTheDocument();
    expect(within(draft).getByText('Target').closest('div')).toHaveTextContent('Target₹10,00,000');
    expect(within(draft).getByText('By').closest('div')).toHaveTextContent('ByDec 2028');
    expect(within(draft).getByText('Needed each month').closest('div')).toHaveTextContent('Needed each month₹41,700');

    const thread = screen.getByRole('list', { name: 'Conversation with Saathi' });
    const sources = within(thread).getByText(`Where these numbers come from (${turn.reply.facts.length})`).closest('details')!;
    expect(within(sources).getByText('Needed each month (rounded up to the next ₹100)').closest('li')).toHaveTextContent('₹41,700');
    expect(within(sources).getByText('Amount to save').closest('li')).toHaveTextContent('Source: What you told Saathi');

    const create = within(thread).getByRole('link', { name: 'Create this goal' });
    expect(create).toHaveAttribute('href', '/app/goals?new=1&name=Car&type=vehicle&target_amount=1000000.00&target_date=2028-12-31');
    await user.click(create);

    const dialog = await screen.findByRole('dialog', { name: 'Add a goal' });
    expect(router.state.location.pathname).toBe('/app/goals');
    await waitFor(() => expect(router.state.location.search).toBe(''));
    expect(within(dialog).getByText('Filled in from your chat with Saathi. Check it, then save.')).toBeInTheDocument();
    expect(within(dialog).getByLabelText('Goal name')).toHaveValue('Car');
    expect(within(dialog).getByLabelText('Type')).toHaveValue('vehicle');
    expect(within(dialog).getByLabelText('Target amount (₹)')).toHaveValue('1000000');
    expect(within(dialog).getByLabelText('Target month (optional)')).toHaveValue('2028-12');
    expect(within(dialog).getByLabelText('Saved so far (₹)')).toHaveValue('');

    await user.click(within(dialog).getByRole('button', { name: 'Save goal' }));
    await waitFor(() => expect(writes(calls, 'POST')).toHaveLength(1));
    expect(writes(calls, 'POST')[0].body).toEqual({
      name: 'Car',
      type: 'vehicle',
      target_amount: '1000000',
      target_date: '2028-12-31',
      priority: 'medium',
    });
    expect(await screen.findByText('Goal added.')).toBeInTheDocument();
  });
});

describe('Home and navigation', () => {
  it('Home shows the top two active goals by priority, with progress and the monthly need', async () => {
    const holiday = serverGoal({ id: '70110000-0000-4000-8000-000000000001', name: 'Holiday', type: 'travel', priority: 'high', progress_pct: 10, required_monthly: null });
    fakeApi({ ...SIGNED_IN, 'GET /goals': [...GOALS, holiday, DONE] });
    renderAt('/app');
    const panel = (await screen.findByRole('heading', { name: 'Your goals' })).closest('section')!;
    expect(await within(panel).findAllByRole('progressbar')).toHaveLength(2);
    expect(within(panel).getAllByRole('progressbar').map((bar) => bar.getAttribute('aria-label'))).toEqual([
      'Progress towards Emergency fund',
      'Progress towards Holiday',
    ]);
    expect(within(panel).getByText('Needed: ₹7,500 a month')).toBeInTheDocument();
    expect(within(panel).queryByText('Car')).not.toBeInTheDocument();
    expect(within(panel).getByRole('link', { name: 'See all' })).toHaveAttribute('href', '/app/goals');
  });

  it('Home offers to set a goal when there are none', async () => {
    fakeApi({ ...SIGNED_IN, 'GET /goals': [] });
    renderAt('/app');
    const panel = (await screen.findByRole('heading', { name: 'Your goals' })).closest('section')!;
    expect(await within(panel).findByRole('link', { name: 'Set a goal' })).toHaveAttribute('href', '/app/goals?new=1');
    expect(within(panel).queryByRole('link', { name: 'See all' })).not.toBeInTheDocument();
  });

  it('search jumps to Goals', async () => {
    fakeApi({ ...SIGNED_IN, ...goalsApi(GOALS) });
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await user.keyboard('{Control>}k{/Control}');
    const palette = screen.getByRole('dialog', { name: 'Search or jump to…' });
    await user.type(within(palette).getByRole('combobox'), 'goals');
    await user.click(within(within(palette).getByRole('group', { name: 'Pages' })).getByRole('option', { name: 'Goals' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/goals'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Goals' })).toBeInTheDocument();
  });
});
