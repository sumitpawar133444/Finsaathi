import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import affordCar from '../../../mobile/test/fixtures/api/afford_car.json';
import assistantAfford from '../../../mobile/test/fixtures/api/assistant_afford.json';
import carAsk from '../../../mobile/test/fixtures/api/assistant_car_1.json';
import carVerdict from '../../../mobile/test/fixtures/api/assistant_car_2.json';
import assistantLoan from '../../../mobile/test/fixtures/api/assistant_loan.json';
import lenders from '../../../mobile/test/fixtures/api/lenders.json';
import compareCar from '../../../mobile/test/fixtures/api/loans_compare_car.json';
import type { ChatAction, ChatMessage, Conversation, ConversationSummary } from '../api/types';
import { actionPath, ROUTES_NOT_BUILT_YET } from '../pages/app/assistantRoutes';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

// Synthetic replies shaped like POST /assistant/messages (services/saathi_api/routers/assistant.py).
const NOW = '2026-12-02T14:00:00Z';
type Answer = Partial<ChatMessage> & { text: string };

let seq = 0;
function message(role: ChatMessage['role'], text: string, extra: Partial<ChatMessage> = {}): ChatMessage {
  seq += 1;
  return { id: `m-${seq}`, role, text, intent: null, created_at: NOW, facts: [], actions: [], card: null, ...extra };
}

function open(label: string, route: ChatAction['route'], params: Record<string, unknown> | null = null): ChatAction {
  return { kind: 'open', label, route, params, reply: null };
}

function fact(key: string, label: string, value: unknown, source = 'core.signals.cashflow_forecast') {
  return { key, label, value, source, source_ref: `${source} ${key}`, observed_at: NOW };
}

const SCAM: Answer = {
  intent: 'scam',
  text: 'Act fast, every minute counts. Open Scam SOS: it helps you block your payment channels.',
  actions: [open('Open Scam SOS', 'scam_sos')],
};
// Real replies (apps/mobile/test/fixtures/api, exported from the API).
const CAR_ASK = carAsk.reply as unknown as Answer;
const CAR_READY = carVerdict.reply as unknown as Answer;
const AFFORD = assistantAfford.reply as unknown as Answer;
const LOAN = assistantLoan.reply as unknown as Answer;
const EMI: Answer = {
  intent: 'emi',
  text: 'Heads up: your ₹14,200 EMI is due on 5 December, but your balance is expected to be ₹9,800 that day, so you may be ₹4,400 short.',
  facts: [fact('emi_amount', 'EMI', '14200.00', 'aa:mock'), fact('projected_balance', 'Expected balance', '9800.00'), fact('shortfall', 'Short by', '4400.00')],
  actions: [open('See ways to cover it', 'alerts')],
  card: {
    type: 'cashflow',
    data: {
      account_label: 'salary account',
      masked_number: 'XXXXXXXX4821',
      as_of: '2026-12-02',
      balance: '11000.00',
      daily_spend: '400.00',
      lowest: { date: '2026-12-05', balance: '9800.00' },
      next_emi: { date: '2026-12-05', amount: '14200.00', lender: 'Demo Home Finance' },
      shortfall: { date: '2026-12-05', amount: '4400.00' },
      days: [],
      source: 'core.signals.cashflow_forecast',
    },
  },
};
const HOSPITAL_TEXT = 'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.';
const HOSPITAL: Answer = {
  intent: 'hospital',
  text: "I'm sorry you're going through this. Let's start a Money SOS.",
  actions: [open('Start Money SOS', 'sos', { text: HOSPITAL_TEXT })],
};
const GOAL: Answer = {
  intent: 'goal',
  text: 'Goal noted. Open Goals to turn it into a monthly plan.',
  actions: [open('Plan this goal', 'goals', { amount: '200000.00' }), open('Get help', 'help')],
};

/** A small in-memory chat server for the fake API. */
function chatApi(answers: Record<string, Answer | (() => Answer | Response)>, initial: Conversation[] = []) {
  const conversations = new Map(initial.map((item) => [item.id, structuredClone(item)]));
  const summary = ({ messages: _messages, ...rest }: Conversation): ConversationSummary => rest;
  return {
    'GET /assistant/conversations': () => [...conversations.values()].map(summary),
    'GET /assistant/conversations/:id': (_call: Call, { id }: Record<string, string>) =>
      conversations.get(id) ?? status(404, { detail: 'Conversation not found.' }),
    'PATCH /assistant/conversations/:id': (call: Call, { id }: Record<string, string>) => {
      const row = conversations.get(id)!;
      row.title = (call.body as { title: string }).title;
      return summary(row);
    },
    'DELETE /assistant/conversations/:id': (_call: Call, { id }: Record<string, string>) => {
      conversations.delete(id);
      return undefined;
    },
    'POST /assistant/messages': (call: Call) => {
      const body = call.body as { text: string; conversation_id?: string };
      const found = answers[body.text];
      const answer = typeof found === 'function' ? found() : found;
      if (answer instanceof Response) return answer;
      if (!answer) return status(599, { detail: `No answer for ${body.text}` });
      const id = body.conversation_id ?? `c${conversations.size + 1}`;
      const row = conversations.get(id) ?? {
        id,
        title: body.text,
        intent: 'general',
        created_at: NOW,
        updated_at: NOW,
        last_message: null,
        messages: [],
      };
      const user = message('user', body.text, { intent: answer.intent ?? null });
      const reply = message('saathi', answer.text, answer);
      row.messages.push(user, reply);
      row.last_message = reply.text;
      row.intent = answer.intent ?? 'general';
      conversations.set(id, row);
      return { conversation: summary(row), user, reply };
    },
  };
}

function composer() {
  return screen.getByRole('textbox', { name: 'Message Saathi' });
}

function thread() {
  return screen.getByRole('list', { name: 'Conversation with Saathi' });
}

function posts(calls: Call[]) {
  return calls.filter((call) => call.method === 'POST' && call.path === '/assistant/messages').map((call) => call.body);
}

describe('Saathi chat', () => {
  it('a starter chip sends its text, shows Saathi typing, then the reply and where to go next', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...chatApi({ 'I was scammed': SCAM }) });
    let release: () => void = () => {};
    const gate = new Promise<void>((resolve) => (release = resolve));
    const inner = globalThis.fetch;
    vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input).endsWith('/assistant/messages')) await gate;
      return inner(input, init);
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant');

    expect(await screen.findByRole('heading', { name: "Hi, I'm Saathi" })).toBeInTheDocument();
    const starters = screen.getByRole('group', { name: 'Ways to start' });
    expect(within(starters).getAllByRole('button').map((button) => button.textContent)).toEqual([
      'I want to buy a car',
      'My salary is late',
      'Hospital emergency',
      'I was scammed',
    ]);
    await user.click(within(starters).getByRole('button', { name: 'I was scammed' }));

    expect(await screen.findByText('Saathi is typing…')).toBeInTheDocument();
    expect(within(thread()).getByText('I was scammed')).toBeInTheDocument();
    release();

    expect(await within(thread()).findByText(SCAM.text)).toBeInTheDocument();
    expect(posts(calls)).toEqual([{ text: 'I was scammed' }]);
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/assistant/c1'));
    expect(within(thread()).getByRole('link', { name: 'Open Scam SOS' })).toHaveAttribute('href', '/app/scam');
    expect(screen.queryByText('Saathi is typing…')).not.toBeInTheDocument();
    expect(screen.getByText(`Saathi: ${SCAM.text}`)).toHaveAttribute('aria-live', 'polite');
    expect(composer()).toHaveFocus();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Ask Saathi/I was scammed');
  });

  it('asks the price of a car, then takes the answer in the same conversation', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...chatApi({ 'I want to buy a car': CAR_ASK, '8 lakh': CAR_READY }) });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await user.click(await screen.findByRole('button', { name: 'I want to buy a car' }));
    expect(await within(thread()).findByText(CAR_ASK.text)).toBeInTheDocument();

    await user.type(composer(), '8 lakh{Enter}');
    expect(await within(thread()).findByText(CAR_READY.text)).toBeInTheDocument();
    expect(posts(calls)).toEqual([{ text: 'I want to buy a car' }, { text: '8 lakh', conversation_id: 'c1' }]);
    expect(composer()).toHaveValue('');
    expect(composer()).toHaveFocus();

    // The price is shown with its source: what the user said.
    const sources = within(thread()).getByText(`Where these numbers come from (${CAR_READY.facts!.length})`).closest('details')!;
    const price = within(sources).getByText('Price').closest('li')!;
    expect(price).toHaveTextContent('₹8,00,000');
    expect(price).toHaveTextContent('Source: What you told Saathi');
    expect(within(thread()).getByRole('heading', { name: 'Can you afford the car?' })).toBeInTheDocument();
  });

  it('a purchase question gets the verdict card with the top lenders, and every number has its source', async () => {
    const question = 'Can I afford a car for 8 lakh?';
    fakeApi({ ...SIGNED_IN, ...chatApi({ [question]: AFFORD }) });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), `${question}{Enter}`);

    const card = (await screen.findByRole('heading', { name: 'Can you afford the car?' })).closest('section')!;
    expect(within(card).getByText('Not now')).toBeInTheDocument();
    expect(within(card).getByText('Price').closest('div')).toHaveTextContent('₹8,00,000');
    expect(card).toHaveTextContent('No option passes the safety checks today.');
    expect(card).toHaveTextContent('Based on your bank data, shared through the Account Aggregator.');
    const quotes = within(card).getByRole('list', { name: 'Lenders for this loan' });
    const rows = within(quotes).getAllByRole('listitem');
    expect(rows.map((row) => row.querySelector('b')?.textContent)).toEqual(['State Bank of India', 'Punjab National Bank', 'Bank of Baroda']);
    expect(rows[0]).toHaveTextContent('8.55% – 9.50% · EMI ₹13,146 – ₹13,441 a month');
    expect(rows[0]).toHaveTextContent('Interest and fees: ₹1,49,940 – ₹1,67,935 · Checked on 15 Nov 2026');
    const visit = within(rows[0]).getByRole('link', { name: /^Visit lender/ });
    expect(visit).toHaveAttribute('target', '_blank');
    expect(visit).toHaveAttribute('rel', 'noopener noreferrer');
    expect(within(card).getByText(assistantAfford.reply.card.data.disclaimer)).toBeInTheDocument();

    // Published rates read as percentages, not rupees.
    const sources = within(thread()).getByText(`Where these numbers come from (${AFFORD.facts!.length})`).closest('details')!;
    expect(within(sources).queryByText('₹8.55')).not.toBeInTheDocument();
    expect(within(sources).getAllByText('8.55%').length).toBeGreaterThan(0);
    expect(within(thread()).getByRole('link', { name: 'See all options' })).toHaveAttribute('href', '/app/afford?item=car&price=800000.00&category=car');
  });

  it('a loan question gets the cheapest lenders, and "Compare loans" opens the full comparison filled in', async () => {
    const question = 'I need a car loan of 6.4 lakh';
    const calls = fakeApi({ ...SIGNED_IN, ...chatApi({ [question]: LOAN }), 'GET /lenders': lenders, 'GET /loans/compare': compareCar });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), `${question}{Enter}`);

    const card = (await screen.findByRole('heading', { name: 'Car loan: lowest worst-case cost' })).closest('section')!;
    expect(card).toHaveTextContent('₹6,40,000 over 60 months, each lender at its highest published rate');
    const rows = within(within(card).getByRole('list')).getAllByRole('listitem');
    expect(rows.map((row) => row.querySelector('b')?.textContent)).toEqual(['State Bank of India', 'Punjab National Bank', 'Bank of Baroda']);
    expect(within(card).getAllByRole('link', { name: /^Visit lender/ }).map((link) => link.getAttribute('href'))).toEqual(
      assistantLoan.reply.card.data.quotes.map((quote) => quote.url),
    );
    const sources = within(thread()).getByText(`Where these numbers come from (${LOAN.facts!.length})`).closest('details')!;
    expect(within(sources).getByText('State Bank of India: lowest published rate (% a year)').closest('li')).toHaveTextContent('8.55%');
    expect(within(sources).getByText('Amount to borrow').closest('li')).toHaveTextContent('₹6,40,000');

    const compare = within(thread()).getByRole('link', { name: 'Compare loans' });
    expect(compare).toHaveAttribute('href', '/app/loans?category=car&amount=640000.00&tenure_months=60');
    await user.click(compare);
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/loans'));
    expect(await screen.findByRole('table', { name: 'Lenders, lowest worst-case cost first' })).toBeInTheDocument();
    expect(calls.filter((call) => call.path === '/loans/compare').map((call) => call.query)).toEqual([
      { category: 'car', amount: '640000.00', tenure_months: '60' },
    ]);
  });

  it('Enter sends, Shift+Enter adds a line, and an empty message is not sent', async () => {
    const calls = fakeApi({ ...SIGNED_IN, ...chatApi({ 'line one\nline two': CAR_ASK }) });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await screen.findByRole('heading', { name: "Hi, I'm Saathi" });
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
    await user.type(composer(), '   {Enter}');
    expect(posts(calls)).toEqual([]);
    await user.clear(composer());
    await user.type(composer(), 'line one{Shift>}{Enter}{/Shift}line two');
    expect(composer()).toHaveValue('line one\nline two');
    expect(posts(calls)).toEqual([]);
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await within(thread()).findByText(CAR_ASK.text)).toBeInTheDocument();
    expect(posts(calls)).toEqual([{ text: 'line one\nline two' }]);
  });

  it('an EMI question shows the cash-flow card, and every number has its source', async () => {
    const question = 'Mera EMI Friday ko hai';
    fakeApi({ ...SIGNED_IN, ...chatApi({ [question]: EMI }) });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), `${question}{Enter}`);

    const card = (await screen.findByRole('heading', { name: 'Your cash flow' })).closest('section')!;
    expect(within(card).getByText('Salary account ••4821')).toBeInTheDocument();
    expect(within(card).getByText('Balance').closest('div')).toHaveTextContent('₹11,000on 2 Dec 2026');
    expect(within(card).getByText('Lowest expected').closest('div')).toHaveTextContent('₹9,800on 5 Dec 2026');
    expect(within(card).getByText('Next EMI').closest('div')).toHaveTextContent('₹14,200due 5 Dec 2026 · Demo Home Finance');
    expect(within(card).getByText('May be short by').closest('div')).toHaveTextContent('₹4,400on 5 Dec 2026');

    const sources = within(thread()).getByText('Where these numbers come from (3)').closest('details')!;
    expect(within(sources).getAllByRole('listitem')).toHaveLength(3);
    expect(within(sources).getByText('Short by')).toBeInTheDocument();
    expect(within(sources).getByText(/^Source: Your bank via the Account Aggregator/)).toBeInTheDocument();
    expect(within(sources).getAllByText(/^Source: Saathi's calculation/)).toHaveLength(2);
    expect(within(thread()).getByRole('link', { name: 'See ways to cover it' })).toHaveAttribute('href', '/app/alerts');
  });

  it('a hospital worry opens the hospital Money SOS with what the user said already filled in', async () => {
    fakeApi({ ...SIGNED_IN, ...chatApi({ [HOSPITAL_TEXT]: HOSPITAL }) });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), `${HOSPITAL_TEXT}{Enter}`);
    const start = await within(thread()).findByRole('link', { name: 'Start Money SOS' });
    expect(start).toHaveAttribute('href', `/app/sos?${new URLSearchParams({ text: HOSPITAL_TEXT })}`);

    await user.click(start);
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/sos'));
    expect(await screen.findByDisplayValue(HOSPITAL_TEXT)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Get my plan' })).toBeEnabled();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Ask Saathi/Money SOS');
  });

  it('"See all options" opens Can I afford it? filled in and checked; loan, consent and goal actions carry their params', async () => {
    const calls = fakeApi({
      ...SIGNED_IN,
      ...chatApi({ 'save for a bike': GOAL, 'I want to buy a car': CAR_ASK, '8 lakh': CAR_READY }),
      'POST /afford': affordCar,
    });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant');
    await user.type(await screen.findByRole('textbox', { name: 'Message Saathi' }), 'save for a bike{Enter}');
    expect(await within(thread()).findByText(GOAL.text)).toBeInTheDocument();
    expect(within(thread()).getByRole('link', { name: 'Get help' })).toHaveAttribute('href', '/app/help');
    expect(within(thread()).getByRole('link', { name: 'Plan this goal' })).toHaveAttribute('href', '/app/goals?new=1');

    await user.type(composer(), 'I want to buy a car{Enter}');
    await user.type(composer(), '8 lakh{Enter}');
    expect(await within(thread()).findByText(CAR_READY.text)).toBeInTheDocument();
    expect(within(thread()).getByRole('link', { name: 'Compare loans' })).toHaveAttribute('href', '/app/loans?category=car&amount=800000.00');

    expect(ROUTES_NOT_BUILT_YET.size).toBe(0);
    expect(actionPath(open('See all options', 'afford', { item: 'car', price: '800000.00', category: 'car', note: 'x' }))).toBe(
      '/app/afford?item=car&price=800000.00&category=car',
    );
    expect(actionPath(open('Compare loans', 'loans', { category: 'home', tenure_months: 240, amount: '4000000.00' }))).toBe(
      '/app/loans?category=home&amount=4000000.00&tenure_months=240',
    );
    expect(actionPath(open('Use my bank data', 'consents', { template: 'affordability' }))).toBe('/app/consents?template=affordability');
    expect(actionPath(open('Manage consents', 'consents'))).toBe('/app/consents');
    expect(actionPath(open('Plan this goal', 'goals', { name: 'Bike', type: 'vehicle', target_amount: '200000.00', note: 1 }))).toBe(
      '/app/goals?new=1&name=Bike&type=vehicle&target_amount=200000.00',
    );
    expect(actionPath({ kind: 'reply', label: 'Hi', reply: 'Hi' })).toBeNull();
    expect(actionPath(open('Start an appeal', 'appeal_new'))).toBe('/app/recover/appeals/new');
    expect(actionPath(open('Open Money owed', 'money_owed'))).toBe('/app/recover/money-owed');
    expect(actionPath(open('See my readiness', 'readiness'))).toBe('/app');
    expect(actionPath(open('Money SOS', 'sos'))).toBe('/app/sos');

    await user.click(within(thread()).getByRole('link', { name: 'See all options' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/afford'));
    expect(await screen.findByRole('heading', { level: 2, name: 'Not now' })).toBeInTheDocument();
    expect(calls.filter((call) => call.path === '/afford').map((call) => call.body)).toEqual([{ item: 'car', price: '800000', category: 'car' }]);
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Can I afford it?');
  });

  it('lists past conversations, renames one inline and deletes the open one after asking', async () => {
    const car: Conversation = {
      id: 'c1',
      title: 'I want to buy a car',
      intent: 'afford',
      created_at: '2026-11-30T10:00:00Z',
      updated_at: '2026-11-30T10:01:00Z',
      last_message: CAR_ASK.text,
      messages: [message('user', 'I want to buy a car'), message('saathi', CAR_ASK.text)],
    };
    const human: Conversation = {
      id: 'c2',
      title: 'Talk to a human',
      intent: 'specialist',
      created_at: '2026-11-28T10:00:00Z',
      updated_at: '2026-11-28T10:01:00Z',
      last_message: 'You can talk to a Human Saathi.',
      messages: [message('user', 'Talk to a human'), message('saathi', 'You can talk to a Human Saathi.')],
    };
    const calls = fakeApi({ ...SIGNED_IN, ...chatApi({}, [car, human]) });
    const user = userEvent.setup();
    const { router } = renderAt('/app/assistant/c1');

    expect(await within(await screen.findByRole('list', { name: 'Conversation with Saathi' })).findByText(CAR_ASK.text)).toBeInTheDocument();
    const history = screen.getByRole('complementary', { name: 'Conversations' });
    const current = await within(history).findByRole('link', { name: /^I want to buy a car/ });
    expect(current).toHaveAttribute('aria-current', 'page');
    expect(current).toHaveTextContent('30 Nov 2026');
    expect(within(history).getByRole('link', { name: /^Talk to a human/ })).toHaveTextContent('You can talk to a Human Saathi.');

    await user.click(within(history).getByRole('button', { name: 'Rename “Talk to a human”' }));
    const name = within(history).getByRole('textbox', { name: 'Conversation name' });
    expect(name).toHaveFocus();
    await user.clear(name);
    await user.type(name, 'Helpline{Enter}');
    await waitFor(() => expect(calls.some((call) => call.method === 'PATCH')).toBe(true));
    expect(calls.find((call) => call.method === 'PATCH')).toMatchObject({ path: '/assistant/conversations/c2', body: { title: 'Helpline' } });
    expect(await within(history).findByRole('link', { name: /^Helpline/ })).toBeInTheDocument();
    expect(screen.getByText('Conversation renamed.')).toBeInTheDocument();

    await user.click(within(history).getByRole('button', { name: 'Delete “I want to buy a car”' }));
    const dialog = await screen.findByRole('dialog');
    expect(within(dialog).getByText('“I want to buy a car” and all its messages will be deleted. This can\'t be undone.')).toBeInTheDocument();
    expect(calls.some((call) => call.method === 'DELETE')).toBe(false);
    await user.click(within(dialog).getByRole('button', { name: 'Delete' }));
    await waitFor(() => expect(calls.some((call) => call.method === 'DELETE' && call.path === '/assistant/conversations/c1')).toBe(true));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/assistant'));
    expect(await screen.findByRole('heading', { name: "Hi, I'm Saathi" })).toBeInTheDocument();
    expect(within(history).queryByRole('link', { name: /^I want to buy a car/ })).not.toBeInTheDocument();
    expect(within(history).getByRole('link', { name: /^Helpline/ })).toBeInTheDocument();
  });

  it('the history panel can be hidden and shown again', async () => {
    fakeApi({ ...SIGNED_IN, ...chatApi({}) });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    expect(await screen.findByText('Your conversations with Saathi will show here.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Hide conversations' }));
    expect(screen.queryByRole('complementary', { name: 'Conversations' })).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Show conversations' }));
    expect(screen.getByRole('complementary', { name: 'Conversations' })).toBeInTheDocument();
  });

  it('speaks Hindi: the greeting, the starters and Saathi’s reply', async () => {
    const scamHi = 'मेरे साथ धोखा हुआ';
    const replyHi = 'जल्दी कीजिए, हर मिनट कीमती है। Scam SOS खोलिए।';
    const calls = fakeApi({
      ...SIGNED_IN,
      ...chatApi({ [scamHi]: { intent: 'scam', text: replyHi, actions: [open('Scam SOS खोलें', 'scam_sos')] } }),
    });
    const user = userEvent.setup();
    // Chosen on this browser, so signing in doesn't switch to the profile's language.
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/assistant', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'साथी से पूछें' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'नमस्ते, मैं साथी हूँ' })).toBeInTheDocument();
    const starters = screen.getByRole('group', { name: 'शुरू करने के तरीके' });
    expect(within(starters).getAllByRole('button').map((button) => button.textContent)).toEqual([
      'मुझे कार खरीदनी है',
      'मेरी सैलरी लेट है',
      'अस्पताल में इमरजेंसी है',
      scamHi,
    ]);
    await user.click(within(starters).getByRole('button', { name: scamHi }));
    const conversation = await screen.findByRole('list', { name: 'साथी के साथ बातचीत' });
    expect(await within(conversation).findByText(replyHi)).toBeInTheDocument();
    expect(within(conversation).getByRole('link', { name: 'Scam SOS खोलें' })).toHaveAttribute('href', '/app/scam');
    expect(screen.getByRole('textbox', { name: 'साथी को संदेश लिखें' })).toBeInTheDocument();
    expect(posts(calls)).toEqual([{ text: scamHi }]);
  });

  it('when a reply fails, keeps the message and sends it again on retry', async () => {
    let tries = 0;
    const salary: Answer = { intent: 'emi', text: "I don't see an EMI due in the coming days in the accounts you've linked." };
    const calls = fakeApi({
      ...SIGNED_IN,
      ...chatApi({
        'My salary is late': () => (++tries === 1 ? status(500, { detail: 'Saathi is busy. Please try again.' }) : salary),
      }),
    });
    const user = userEvent.setup();
    renderAt('/app/assistant');
    await user.click(await screen.findByRole('button', { name: 'My salary is late' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent("Saathi couldn't reply.");
    expect(alert).toHaveTextContent('Saathi is busy. Please try again.');
    expect(within(thread()).getByText('My salary is late')).toBeInTheDocument();
    expect(within(thread()).getByText('Not sent')).toBeInTheDocument();

    await user.click(within(alert).getByRole('button', { name: 'Try again' }));
    expect(await within(thread()).findByText(salary.text)).toBeInTheDocument();
    expect(screen.queryByText("Saathi couldn't reply.")).not.toBeInTheDocument();
    expect(within(thread()).getAllByText('My salary is late')).toHaveLength(1);
    expect(posts(calls)).toEqual([{ text: 'My salary is late' }, { text: 'My salary is late' }]);
  });
});

describe('Money SOS starts in the chat', () => {
  it('the sidebar, tab bar and Home buttons lead to the assistant', async () => {
    fakeApi({ ...SIGNED_IN, ...chatApi({}) });
    renderAt('/app');
    await screen.findByRole('heading', { level: 1, name: /^Good (morning|afternoon|evening), Rahul$/ });
    const sos = screen.getAllByRole('link', { name: 'Money SOS' });
    // The full sidebar, the icon rail and the tab bar's floating button.
    expect(sos).toHaveLength(3);
    for (const link of sos) expect(link).toHaveAttribute('href', '/app/assistant');
    const starts = screen.getAllByRole('link', { name: 'Start Money SOS' });
    expect(starts.length).toBeGreaterThan(0);
    for (const link of starts) expect(link).toHaveAttribute('href', '/app/assistant');
  });

  it('search lists "Ask Saathi" under pages, and "Start Money SOS" opens the chat', async () => {
    fakeApi({ ...SIGNED_IN, ...chatApi({}) });
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await user.keyboard('{Control>}k{/Control}');
    const palette = screen.getByRole('dialog', { name: 'Search or jump to…' });
    expect(within(within(palette).getByRole('group', { name: 'Pages' })).getByRole('option', { name: 'Ask Saathi' })).toBeInTheDocument();
    await user.click(within(within(palette).getByRole('group', { name: 'Actions' })).getByRole('option', { name: 'Start Money SOS' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/assistant'));
    expect(await screen.findByRole('heading', { name: "Hi, I'm Saathi" })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Ask Saathi');
  });
});
