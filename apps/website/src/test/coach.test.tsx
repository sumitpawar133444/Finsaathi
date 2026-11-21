import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it } from 'vitest';

import investment from '../../../mobile/test/fixtures/api/assistant_investment_advice.json';
import categories from '../../../mobile/test/fixtures/api/categories.json';
import categoryRules from '../../../mobile/test/fixtures/api/category_rules.json';
import importDetail from '../../../mobile/test/fixtures/api/import_detail.json';
import imports from '../../../mobile/test/fixtures/api/imports.json';
import transactionsPage from '../../../mobile/test/fixtures/api/transactions_page.json';
import similar from '../../../mobile/test/fixtures/api/transactions_similar.json';
import type { ChatAction } from '../api/types';
import { actionPath } from '../pages/app/assistantRoutes';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const FRESHMENU = 'UPI/DR/631011113333/BLR FRESHMENU/freshmenu@ybl/Lunch';
const SWIGGY = 'UPI/DR/630498765432/SWIGGY/swiggy@icici/Food order';
const IMPORT_ID = imports.imports[0].id;
const EMPTY_LIST: typeof imports = { ...imports, imports: [] };

/** The page with one learned and one hand-set category, to show both markers. */
function page(): typeof transactionsPage {
  const items = structuredClone(transactionsPage.items);
  items[3].category_source = 'learned';
  items[4].category_source = 'user';
  return { ...transactionsPage, items };
}

const COACH = {
  ...SIGNED_IN,
  'GET /imports': imports,
  'GET /imports/:id': importDetail,
  'GET /transactions': page(),
  'GET /categories': categories,
  'GET /category-rules': categoryRules,
  'GET /transactions/:id/similar': similar,
};

function csv(name = 'sbi_statement.csv') {
  return new File(['Txn Date,Description,Debit,Credit,Balance\n'], name, { type: 'text/csv' });
}

function count(calls: Call[], method: string, path: string): number {
  return calls.filter((call) => call.method === method && call.path === path).length;
}

afterEach(() => {
  window.matchMedia = ((query: string) =>
    ({ matches: false, media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList) as typeof window.matchMedia;
});

describe('statements', () => {
  it('uploads a CSV only after the consent is ticked, then shows the summary with sources', async () => {
    let list = EMPTY_LIST;
    const calls = fakeApi({
      ...COACH,
      'GET /imports': () => list,
      'POST /imports': () => {
        list = imports;
        return importDetail;
      },
    });
    const user = userEvent.setup();
    renderAt('/app/statements');
    expect(await screen.findByRole('heading', { level: 1, name: 'Statements' })).toBeInTheDocument();
    expect(await screen.findByText(imports.consent.text)).toBeInTheDocument();
    expect(screen.getByText('No statements yet')).toBeInTheDocument();

    await user.upload(screen.getByLabelText('Choose a statement file'), csv());
    expect(screen.getByText('sbi_statement.csv')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Tick the box to agree before uploading.');
    expect(count(calls, 'POST', '/imports')).toBe(0);

    await user.click(screen.getByRole('checkbox', { name: "I've read this and agree" }));
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));
    const summary = await screen.findByRole('region', { name: 'What Saathi read' });
    const sent = calls.find((call) => call.method === 'POST' && call.path === '/imports')!;
    expect((sent.body as FormData).get('agree')).toBe('true');
    expect(((sent.body as FormData).get('file') as File).name).toBe('sbi_statement.csv');
    expect(sent.headers['X-Saathi-Client']).toBe('web');

    expect(within(summary).getByText('Transactions read').nextElementSibling).toHaveTextContent('19');
    expect(within(summary).getByText('Rows that couldn\'t be read', { selector: 'dt' }).nextElementSibling).toHaveTextContent('2');
    const table = within(summary).getByRole('table', { name: "Rows Saathi couldn't read" });
    expect(within(table).getAllByRole('row')).toHaveLength(3);
    expect(within(table).getByRole('row', { name: /30 no amount/ })).toBeInTheDocument();
    expect(within(summary).getByText('Where these numbers come from (7)')).toBeInTheDocument();
    expect(within(summary).getByText('₹1,30,486.50')).toBeInTheDocument();
    expect(within(summary).getAllByText(/Your statement upload/).length).toBeGreaterThan(0);

    expect(await screen.findByText('Statement added')).toBeInTheDocument();
    expect(screen.getByRole('checkbox', { name: "I've read this and agree" })).not.toBeChecked();
    const listed = await screen.findByRole('list', { name: 'Your statements' });
    expect(within(listed).getByText('19 added · 0 duplicates skipped · 2 unreadable')).toBeInTheDocument();
  });

  it('explains files that are too big or not CSV', async () => {
    let reply = status(415, { detail: "PDF statements aren't supported yet. Download the statement as CSV." });
    fakeApi({ ...COACH, 'POST /imports': () => reply });
    const user = userEvent.setup();
    renderAt('/app/statements');
    await user.upload(await screen.findByLabelText('Choose a statement file'), csv('statement.csv'));
    await user.click(screen.getByRole('checkbox', { name: "I've read this and agree" }));
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Only CSV statements can be read for now.');

    reply = status(413, { detail: 'The file is larger than 10 MB.' });
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('This file is larger than 10 MB.'));
  });

  it('deletes an upload after confirming, and opens a past summary', async () => {
    let list = imports;
    const calls = fakeApi({
      ...COACH,
      'GET /imports': () => list,
      'DELETE /imports/:id': () => {
        list = EMPTY_LIST;
        return { id: IMPORT_ID, deleted: { transactions: 19, file: true, account: true } };
      },
    });
    const user = userEvent.setup();
    renderAt('/app/statements');
    await user.click(await screen.findByRole('button', { name: 'Summary of sbi_statement.csv' }));
    expect(await screen.findByRole('region', { name: 'What Saathi read' })).toHaveTextContent('State Bank of India XXXX4521');

    await user.click(screen.getByRole('button', { name: 'Delete sbi_statement.csv' }));
    const dialog = screen.getByRole('dialog', { name: 'Delete this statement?' });
    expect(dialog).toHaveTextContent('This deletes the file and the 19 transactions read from it.');
    await user.click(within(dialog).getByRole('button', { name: 'Delete statement' }));
    expect(await screen.findByText('Statement deleted, with the 19 transactions read from it.')).toBeInTheDocument();
    expect(count(calls, 'DELETE', `/imports/${IMPORT_ID}`)).toBe(1);
    expect(await screen.findByText('No statements yet')).toBeInTheDocument();
    expect(screen.queryByRole('region', { name: 'What Saathi read' })).not.toBeInTheDocument();
  });
});

describe('transactions', () => {
  it('lists transactions with category chips and markers, and filters by category, month and search', async () => {
    const calls = fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app/transactions');
    const table = await screen.findByRole('table', { name: 'Transactions' });
    expect(screen.getByText('19 transactions')).toBeInTheDocument();
    const swiggy = within(table).getByRole('row', { name: new RegExp(SWIGGY.replace(/[/]/g, '\\/')) });
    expect(within(swiggy).getByText('Food and dining')).toBeInTheDocument();
    expect(within(swiggy).getByText('learned')).toBeInTheDocument();
    expect(within(swiggy).getByText('₹385')).toBeInTheDocument();
    expect(within(swiggy).getByText(/State Bank of India XXXX4521 · Your statement upload/)).toBeInTheDocument();
    expect(within(table).getByRole('row', { name: /RAMESH KUMAR/ })).toHaveTextContent('you set');
    expect(within(table).getByRole('row', { name: /AMAZON PAY/ })).toHaveTextContent('+₹1,299');

    await user.selectOptions(screen.getByLabelText('Category'), 'Food and dining');
    await waitFor(() => expect(calls.at(-1)?.query).toMatchObject({ category: 'food', page: '1', page_size: '50' }));
    expect(router.state.location.search).toBe('?category=food');

    await user.type(screen.getByLabelText('Month'), '2026-11');
    await waitFor(() => expect(calls.at(-1)?.query).toMatchObject({ from: '2026-11-01', to: '2026-11-30', category: 'food' }));

    await user.type(screen.getByLabelText('Search'), 'swiggy');
    await waitFor(() => expect(calls.at(-1)?.query).toMatchObject({ q: 'swiggy' }));
  });

  it('fixes just this one transaction', async () => {
    const calls = fakeApi({
      ...COACH,
      'PATCH /transactions/:id': (call: Call) => ({
        rule: null,
        updated: 0,
        updated_all_copies: 0,
        transaction: { ...transactionsPage.items[1], ...(call.body as object), category_source: 'user' },
      }),
    });
    const user = userEvent.setup();
    renderAt('/app/transactions');
    await user.click(await screen.findByRole('button', { name: `Fix category: ${FRESHMENU}` }));
    const dialog = screen.getByRole('dialog', { name: 'Fix the category' });
    expect(within(dialog).getByText('Amount')).toBeInTheDocument();
    expect(within(dialog).getByText(/imports\/3d30d41c-8743-4d01-9fbe-c0f0e6e3afc0#row=27/)).toBeInTheDocument();
    expect(within(dialog).getByRole('radio', { name: /Just this one/ })).toBeChecked();
    expect(within(dialog).getByRole('button', { name: 'Apply' })).toBeDisabled();

    await user.selectOptions(within(dialog).getByLabelText('Category'), 'Dining');
    const before = count(calls, 'GET', '/transactions');
    await user.click(within(dialog).getByRole('button', { name: 'Apply' }));
    expect(await screen.findByText('Category changed for this transaction.')).toBeInTheDocument();
    const patch = calls.find((call) => call.method === 'PATCH')!;
    expect(patch.path).toBe(`/transactions/${transactionsPage.items[1].id}`);
    expect(patch.body).toEqual({ category: 'dining', apply_to: 'this' });
    expect(count(calls, 'GET', `/transactions/${transactionsPage.items[1].id}/similar`)).toBe(0);
    await waitFor(() => expect(count(calls, 'GET', '/transactions')).toBeGreaterThan(before));
    expect(screen.queryByRole('dialog', { name: 'Fix the category' })).not.toBeInTheDocument();
  });

  it('fixes all similar transactions after a preview with the count and examples', async () => {
    const calls = fakeApi({
      ...COACH,
      'PATCH /transactions/:id': () => ({
        rule: categoryRules[0],
        updated: 2,
        updated_all_copies: 2,
        transaction: { ...transactionsPage.items[1], category: 'dining', category_source: 'user' },
      }),
    });
    const user = userEvent.setup();
    renderAt('/app/transactions');
    await user.click(await screen.findByRole('button', { name: `Fix category: ${FRESHMENU}` }));
    const dialog = screen.getByRole('dialog', { name: 'Fix the category' });
    await user.selectOptions(within(dialog).getByLabelText('Category'), 'Dining');
    await user.click(within(dialog).getByRole('radio', { name: /All similar/ }));

    const preview = await within(dialog).findByRole('region', { name: 'Preview' });
    expect(await within(preview).findByText('2 other transactions from freshmenu@ybl will change.')).toBeInTheDocument();
    expect(within(preview).getByText('New transactions from freshmenu@ybl will get this category too.')).toBeInTheDocument();
    const samples = within(preview).getByRole('list', { name: 'Examples' });
    expect(within(samples).getAllByRole('listitem')).toHaveLength(2);
    expect(within(samples).getByText('₹540')).toBeInTheDocument();
    const asked = calls.find((call) => call.path.endsWith('/similar'))!;
    expect(asked.query).toEqual({ category: 'dining' });

    await user.click(within(dialog).getByRole('button', { name: 'Apply' }));
    expect(await screen.findByText('Category changed here and on 2 similar transactions. Saathi will remember it.')).toBeInTheDocument();
    expect(calls.find((call) => call.method === 'PATCH')!.body).toEqual({ category: 'dining', apply_to: 'similar' });
  });

  it('shows cards under 768px', async () => {
    window.matchMedia = ((query: string) =>
      ({ matches: query === '(max-width: 768px)', media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList) as typeof window.matchMedia;
    fakeApi(COACH);
    renderAt('/app/transactions');
    const cards = await screen.findByRole('list', { name: 'Transactions' });
    expect(within(cards).getAllByRole('listitem')).toHaveLength(transactionsPage.items.length);
    expect(screen.queryByRole('table', { name: 'Transactions' })).not.toBeInTheDocument();
  });

  it('speaks Hindi', async () => {
    fakeApi(COACH);
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/transactions', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'लेन-देन' })).toBeInTheDocument();
    const table = await screen.findByRole('table', { name: 'लेन-देन' });
    expect(within(table).getByRole('columnheader', { name: 'श्रेणी' })).toBeInTheDocument();
    expect(within(table).getAllByText('खाना और रेस्टोरेंट').length).toBeGreaterThan(0);
    expect(within(table).getByText('सीखा हुआ')).toBeInTheDocument();
    expect(screen.getByText('19 लेन-देन')).toBeInTheDocument();
  });
});

describe('learned rules', () => {
  it('deletes a rule after asking to undo its changes', async () => {
    let rules: unknown[] = categoryRules;
    const calls = fakeApi({
      ...COACH,
      'GET /category-rules': () => rules,
      'DELETE /category-rules/:id': () => {
        rules = [];
        return { deleted: true, reverted: 2, rule: { ...categoryRules[0], disabled_at: '2026-12-26T10:00:00+00:00' } };
      },
    });
    const user = userEvent.setup();
    renderAt('/app/category-rules');
    const list = await screen.findByRole('list', { name: 'Learned rules' });
    expect(within(list).getByText('freshmenu@ybl')).toBeInTheDocument();
    expect(within(list).getByText('Dining')).toBeInTheDocument();
    expect(within(list).getByText(/UPI ID · Money out · Learned/)).toBeInTheDocument();
    expect(within(list).getByText('Sets 2 transactions now')).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Transactions/Learned rules');

    await user.click(within(list).getByRole('button', { name: 'Delete the rule for freshmenu@ybl' }));
    const dialog = screen.getByRole('dialog', { name: 'Undo the 2 changes this rule made?' });
    await user.click(within(dialog).getByRole('button', { name: 'Delete rule' }));
    expect(await screen.findByText('Rule deleted. 2 transactions went back to their old category.')).toBeInTheDocument();
    expect(count(calls, 'DELETE', `/category-rules/${categoryRules[0].id}`)).toBe(1);
    expect(await screen.findByText('No learned rules yet')).toBeInTheDocument();
  });
});

describe('coach navigation and Saathi', () => {
  it('search jumps to the three coach pages', async () => {
    fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    await screen.findAllByRole('navigation', { name: 'Main' });
    await user.keyboard('{Control>}k{/Control}');
    const pages = within(screen.getByRole('dialog', { name: 'Search or jump to…' })).getByRole('group', { name: 'Pages' });
    expect(within(pages).getByRole('option', { name: 'Transactions' })).toBeInTheDocument();
    expect(within(pages).getByRole('option', { name: 'Statements' })).toBeInTheDocument();
    await user.click(within(pages).getByRole('option', { name: 'Learned rules' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/category-rules'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Learned rules' })).toBeInTheDocument();

    await act(() => router.navigate('/app/statements'));
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Statements');
  });

  it('shows the investment education reply with its note and the goal what-if', async () => {
    const turn = investment;
    const conversation = { ...turn.conversation, messages: [turn.user, turn.reply] };
    fakeApi({
      ...COACH,
      'GET /assistant/conversations': [turn.conversation],
      'GET /assistant/conversations/:id': conversation,
    });
    renderAt(`/app/assistant/${turn.conversation.id}`);
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    expect(await within(thread).findByText(/I don't name funds, shares or schemes/)).toBeInTheDocument();
    expect(within(thread).getByText(/Education only: Saathi explains how kinds of investment differ/)).toBeInTheDocument();
    expect(within(thread).getByRole('link', { name: 'Try a what-if for a goal' })).toHaveAttribute('href', '/app/goals?new=1');

    const open = (route: ChatAction['route'], params: Record<string, unknown> | null = null): ChatAction => ({
      kind: 'open',
      label: 'Open',
      route,
      params,
      reply: null,
    });
    expect(actionPath(open('transactions', { category: 'food', month: '2026-11' }))).toBe('/app/transactions?month=2026-11&category=food');
    expect(actionPath(open('statements'))).toBe('/app/statements');
    expect(actionPath(open('category_rules'))).toBe('/app/category-rules');
  });
});