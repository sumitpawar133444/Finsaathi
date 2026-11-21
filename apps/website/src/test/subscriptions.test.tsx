import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';

import alerts from '../../../mobile/test/fixtures/api/alerts.json';
import assistantSubscriptions from '../../../mobile/test/fixtures/api/assistant_subscriptions.json';
import importPdf from '../../../mobile/test/fixtures/api/import_detail_pdf.json';
import needsReview from '../../../mobile/test/fixtures/api/import_needs_review.json';
import importSms from '../../../mobile/test/fixtures/api/import_sms.json';
import imports from '../../../mobile/test/fixtures/api/imports.json';
import subscriptions from '../../../mobile/test/fixtures/api/subscriptions.json';
import type { ChatAction } from '../api/types';
import { actionPath } from '../pages/app/assistantRoutes';
import { fakeApi, renderAt, SIGNED_IN, status, type Call } from './harness';

const EMPTY_LIST = { ...imports, imports: [] };
const COACH = {
  ...SIGNED_IN,
  'GET /imports': EMPTY_LIST,
  'GET /subscriptions': subscriptions,
};
const SUBSCRIPTION_ALERTS = alerts.filter((alert) => alert.type.startsWith('subscription_'));
const PRICE_CHANGE = alerts.find((alert) => alert.type === 'subscription_price_change')!;
const GOOGLE_ONE = subscriptions.subscriptions.find((sub) => sub.merchant === 'Google One')!;

function pdf(name = 'hdfc_statement.pdf') {
  return new File(['%PDF-1.4 synthetic'], name, { type: 'application/pdf' });
}

function posts(calls: Call[], path: string): Call[] {
  return calls.filter((call) => call.method === 'POST' && call.path === path);
}

describe('PDF statements', () => {
  it('asks for a protected PDF password, retries with it and never keeps it', async () => {
    const calls = fakeApi({
      ...COACH,
      'POST /imports': (call: Call) =>
        (call.body as FormData).get('password') === 'dob-1990'
          ? importPdf
          : status(422, { detail: "This PDF is password-protected. Type the statement's password.", code: 'pdf_password_required' }),
    });
    const user = userEvent.setup();
    renderAt('/app/statements');
    expect(await screen.findByText('CSV or PDF, up to 10 MB')).toBeInTheDocument();
    await user.upload(screen.getByLabelText('Choose a statement file'), pdf());
    await user.click(screen.getByRole('checkbox', { name: "I've read this and agree" }));
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));

    let dialog = await screen.findByRole('dialog', { name: 'This PDF is locked' });
    expect(within(dialog).getByText(/hdfc_statement\.pdf needs a password to open/)).toBeInTheDocument();
    expect(within(dialog).getByText("Used once to open this file. Saathi doesn't keep it.")).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Open file' }));
    expect(within(dialog).getByText('Type the password first.')).toBeInTheDocument();
    expect(posts(calls, '/imports')).toHaveLength(1);
    expect((posts(calls, '/imports')[0].body as FormData).has('password')).toBe(false);

    await user.type(within(dialog).getByLabelText('PDF password'), 'wrong');
    await user.click(within(dialog).getByRole('button', { name: 'Open file' }));
    dialog = await screen.findByRole('dialog', { name: 'This PDF is locked' });
    expect(await within(dialog).findByText("That password didn't open the file. Try again.")).toBeInTheDocument();
    const field = within(dialog).getByLabelText('PDF password');
    expect(field).toHaveAttribute('type', 'password');
    expect(field).toHaveValue('');

    await user.type(field, 'dob-1990');
    await user.click(within(dialog).getByRole('button', { name: 'Open file' }));
    const summary = await screen.findByRole('region', { name: 'What Saathi read' });
    expect(within(summary).getByText(/hdfc_statement\.pdf · HDFC Bank XXXX6630/)).toBeInTheDocument();
    expect(within(summary).getByText('Transactions read').nextElementSibling).toHaveTextContent('10');
    expect(await screen.findByText('Statement added')).toBeInTheDocument();
    expect(screen.queryByRole('dialog', { name: 'This PDF is locked' })).not.toBeInTheDocument();

    const sent = posts(calls, '/imports');
    expect(sent).toHaveLength(3);
    expect((sent[1].body as FormData).get('password')).toBe('wrong');
    expect((sent[2].body as FormData).get('password')).toBe('dob-1990');
    expect((sent[2].body as FormData).get('agree')).toBe('true');
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain('dob-1990');
  });

  it('refuses other file types before sending anything', async () => {
    const calls = fakeApi(COACH);
    const user = userEvent.setup({ applyAccept: false });
    renderAt('/app/statements');
    await user.upload(await screen.findByLabelText('Choose a statement file'), new File(['x'], 'statement.xlsx', { type: 'application/vnd.ms-excel' }));
    await user.click(screen.getByRole('checkbox', { name: "I've read this and agree" }));
    await user.click(screen.getByRole('button', { name: 'Upload statement' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Only CSV and PDF statements can be read.');
    expect(posts(calls, '/imports')).toHaveLength(0);
  });

  it('shows why an upload needs review, with the figures and their sources', async () => {
    fakeApi({ ...COACH, 'GET /imports': { ...imports, imports: [needsReview] }, 'GET /imports/:id': needsReview });
    const user = userEvent.setup();
    renderAt('/app/statements');
    const listed = await screen.findByRole('list', { name: 'Your statements' });
    expect(within(listed).getByText('Needs review')).toBeInTheDocument();
    await user.click(within(listed).getByRole('button', { name: 'Summary of hdfc_mismatch.pdf' }));
    const summary = await screen.findByRole('region', { name: 'What Saathi read' });
    const note = within(summary).getByRole('note', { name: 'Please check this statement' });
    expect(note).toHaveTextContent("The transactions read don't add up to the closing balance printed on the statement.");
    expect(within(note).getByText('Closing balance on the statement').nextElementSibling).toHaveTextContent('₹1,76,866.50');
    expect(within(note).getByText('Closing balance from the transactions').nextElementSibling).toHaveTextContent('₹1,79,365.50');
    expect(within(note).getByText('Difference').nextElementSibling).toHaveTextContent('-₹2,499');
    expect(within(summary).getByText('Where these numbers come from (11)')).toBeInTheDocument();
    expect(within(summary).getByText('Opening balance printed on the statement')).toBeInTheDocument();
    expect(within(summary).getAllByText(/Your statement upload/).length).toBeGreaterThan(0);
  });
});

describe('pasted bank SMS', () => {
  it('sends the pasted messages only after consent and shows what was read', async () => {
    const calls = fakeApi({ ...COACH, 'POST /imports/sms': importSms });
    const user = userEvent.setup();
    renderAt('/app/statements');
    await user.click(await screen.findByRole('tab', { name: 'Paste bank SMS' }));
    expect(screen.getByText(/only possible in the Android app, with your permission/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Read SMS' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Paste at least one bank SMS.');
    await user.click(screen.getByLabelText('Bank SMS'));
    await user.paste('Rs.649.00 debited from a/c XX7788 on 20-12-26 to NETFLIX. Ref 123.\n\nINR 99.00 spent on\nHDFC card XX7788 at JIOSAAVN on 05-12-26.\n');
    expect(screen.getByText('2 messages')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Sender (optional)'), 'VM-HDFCBK');
    await user.click(screen.getByRole('button', { name: 'Read SMS' }));
    expect(screen.getByRole('alert')).toHaveTextContent('Tick the box to agree before sending.');
    expect(posts(calls, '/imports/sms')).toHaveLength(0);

    await user.click(screen.getByRole('checkbox', { name: 'I agree to Saathi reading these messages' }));
    await user.click(screen.getByRole('button', { name: 'Read SMS' }));
    const summary = await screen.findByRole('region', { name: 'What Saathi read' });
    const body = posts(calls, '/imports/sms')[0].body as { agree: boolean; messages: Array<{ sender: string; body: string; received_at: string }> };
    expect(body.agree).toBe(true);
    expect(body.messages.map((m) => [m.sender, m.body])).toEqual([
      ['VM-HDFCBK', 'Rs.649.00 debited from a/c XX7788 on 20-12-26 to NETFLIX. Ref 123.'],
      ['VM-HDFCBK', 'INR 99.00 spent on HDFC card XX7788 at JIOSAAVN on 05-12-26.'],
    ]);
    expect(body.messages[0].received_at).toMatch(/^\d{4}-\d{2}-\d{2}T/);
    expect(within(summary).getByText(/^Bank SMS · XXXX7788/)).toBeInTheDocument();
    expect(within(summary).getByText('Transactions read').nextElementSibling).toHaveTextContent('72');
    expect(within(summary).getByText('Duplicates skipped').nextElementSibling).toHaveTextContent('6');
    expect(within(summary).getAllByText(/Your bank SMS/).length).toBeGreaterThan(0);
    expect(await screen.findByText('SMS read')).toBeInTheDocument();
  });
});

describe('subscriptions', () => {
  it('shows the server totals, each subscription with its status, and records "still using it?"', async () => {
    const calls = fakeApi({
      ...COACH,
      'PATCH /subscriptions/:id': (call: Call, params: Record<string, string>) => ({
        ...subscriptions.subscriptions.find((sub) => sub.id === params.id),
        feedback: { answer: (call.body as { feedback: string }).feedback, answered_at: '2026-12-26T10:00:00+00:00' },
      }),
    });
    const user = userEvent.setup();
    renderAt('/app/subscriptions');
    expect(await screen.findByRole('heading', { level: 1, name: 'Subscriptions' })).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Subscriptions');

    const totals = await screen.findByRole('region', { name: 'What subscriptions cost you' });
    expect(within(totals).getByText('A month').nextElementSibling).toHaveTextContent('₹1,815');
    expect(within(totals).getByText('A year').nextElementSibling).toHaveTextContent('₹21,780');
    expect(within(totals).getByText('Where these numbers come from (3)')).toBeInTheDocument();
    expect(within(totals).getByText(/config\/rules\/subscriptions\.yaml/)).toBeInTheDocument();
    expect(screen.getByText('You pay for 2 Music subscriptions: Spotify, JioSaavn. Together ₹2,856 a year.')).toBeInTheDocument();

    const list = screen.getByRole('list', { name: 'Your subscriptions' });
    const row = (merchant: string) => within(list).getByRole('heading', { name: merchant }).closest('li')!;
    expect(within(list).getAllByRole('heading')).toHaveLength(subscriptions.subscriptions.length);
    expect(within(row('Spotify')).getByText('₹139 · Monthly')).toBeInTheDocument();
    expect(within(row('Spotify')).getByText('Price changed')).toBeInTheDocument();
    expect(within(row('Spotify')).getByText('Price went from ₹119 to ₹139.')).toBeInTheDocument();
    expect(within(row('Audible')).getByText('New')).toBeInTheDocument();
    expect(within(row('Audible')).getByText('₹199 · Monthly (to be confirmed)')).toBeInTheDocument();
    expect(within(row('cult.fit')).getByText('Stopped')).toBeInTheDocument();
    expect(within(row('cult.fit')).getByText('Not counted in your totals.')).toBeInTheDocument();
    expect(within(row('Netflix')).getByRole('button', { name: 'Not using' })).toHaveAttribute('aria-pressed', 'true');
    expect(within(row('Google One')).getByText('Next charge expected 24 Jan 2027')).toBeInTheDocument();
    expect(within(row('Google One')).getByText('Where these numbers come from (5)')).toBeInTheDocument();

    const before = calls.filter((call) => call.path === '/subscriptions' && call.method === 'GET').length;
    const ask = within(row('Google One')).getByRole('group', { name: 'Still using Google One?' });
    await user.click(within(ask).getByRole('button', { name: 'Not using' }));
    expect(await screen.findByText('Noted. Saathi will remind you to cancel Google One.')).toBeInTheDocument();
    const patch = calls.find((call) => call.method === 'PATCH')!;
    expect(patch.path).toBe(`/subscriptions/${GOOGLE_ONE.id}`);
    expect(patch.body).toEqual({ feedback: 'not_using' });
    await waitFor(() => expect(calls.filter((call) => call.path === '/subscriptions' && call.method === 'GET').length).toBeGreaterThan(before));
  });

  it('search and the sidebar lead to Subscriptions', async () => {
    fakeApi(COACH);
    const user = userEvent.setup();
    const { router } = renderAt('/app');
    const [sidebar] = await screen.findAllByRole('navigation', { name: 'Main' });
    expect(within(sidebar).getByRole('link', { name: 'Subscriptions' })).toHaveAttribute('href', '/app/subscriptions');
    await user.keyboard('{Control>}k{/Control}');
    const pages = within(screen.getByRole('dialog', { name: 'Search or jump to…' })).getByRole('group', { name: 'Pages' });
    await user.click(within(pages).getByRole('option', { name: 'Subscriptions' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/subscriptions'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Subscriptions' })).toBeInTheDocument();
  });

  it('speaks Hindi', async () => {
    fakeApi(COACH);
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/subscriptions', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'सब्सक्रिप्शन' })).toBeInTheDocument();
    const list = await screen.findByRole('list', { name: 'आपके सब्सक्रिप्शन' });
    const spotify = within(list).getByRole('heading', { name: 'Spotify' }).closest('li')!;
    expect(within(spotify).getByText('₹139 · हर महीने')).toBeInTheDocument();
    expect(within(spotify).getByText('क़ीमत बदली')).toBeInTheDocument();
    expect(within(spotify).getByRole('button', { name: 'इस्तेमाल नहीं करता' })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: 'सब्सक्रिप्शन पर आपका ख़र्च' })).toHaveTextContent('₹21,780');
  });
});

describe('subscription alerts', () => {
  it('lists the seven new kinds and answers from an alert', async () => {
    const calls = fakeApi({
      ...COACH,
      'PATCH /subscriptions/:id': (call: Call) => ({ ...subscriptions.subscriptions[0], feedback: { answer: (call.body as { feedback: string }).feedback } }),
    });
    const user = userEvent.setup();
    renderAt(`/app/alerts?id=${PRICE_CHANGE.id}`);
    const detail = await screen.findByRole('article');
    for (const alert of SUBSCRIPTION_ALERTS) expect(screen.getAllByText(alert.title).length).toBeGreaterThan(0);
    expect(SUBSCRIPTION_ALERTS).toHaveLength(7);

    expect(within(detail).getByRole('heading', { name: 'Spotify went up from ₹119 to ₹139' })).toBeInTheDocument();
    expect(within(detail).getByText('Price change')).toBeInTheDocument();
    expect(within(detail).getByText('Price rise')).toBeInTheDocument();
    expect(within(detail).getByRole('link', { name: 'See your subscriptions' })).toHaveAttribute('href', '/app/subscriptions');
    const ask = within(detail).getByRole('group', { name: 'Still using Spotify?' });
    expect(within(ask).getAllByRole('button').map((button) => button.textContent)).toEqual([
      'I still use it',
      "I don't use it: remind me to cancel",
      'Stop alerts about it',
    ]);
    await user.click(within(ask).getByRole('button', { name: "I don't use it: remind me to cancel" }));
    expect(await screen.findByText('Noted. Saathi will remind you to cancel Spotify.')).toBeInTheDocument();
    const patch = calls.find((call) => call.method === 'PATCH')!;
    expect(patch.path).toBe(`/subscriptions/${PRICE_CHANGE.data.subscription_id}`);
    expect(patch.body).toEqual({ feedback: 'not_using' });

    const cancel = SUBSCRIPTION_ALERTS.find((alert) => alert.type === 'subscription_cancel_reminder')!;
    await user.click(screen.getByRole('button', { name: cancel.title }));
    const next = await screen.findByRole('heading', { name: cancel.title });
    expect(next.closest('article')).toHaveTextContent("Cancel it in the merchant's app, or stop the mandate with your bank");
  });

  it('Home shows subscription alerts with their suggestions and leads to Subscriptions', async () => {
    fakeApi({ ...COACH, 'GET /alerts': SUBSCRIPTION_ALERTS });
    renderAt('/app');
    expect(await screen.findByText('Cancel Netflix to save ₹7,788 a year')).toBeInTheDocument();
    expect(screen.getByText("Cancel it in the merchant's app, or stop the mandate with your bank")).toBeInTheDocument();
    expect(screen.getByRole('group', { name: 'Still using Google One?' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Review in Subscriptions: Still using Google One?' })).toHaveAttribute('href', '/app/subscriptions');
    expect(screen.getByRole('link', { name: 'Review in Subscriptions: You pay for 2 music subscriptions' })).toHaveAttribute('href', '/app/subscriptions');
  });

  it('speaks Hindi, from the alert’s own translations', async () => {
    fakeApi(COACH);
    localStorage.setItem('saathi.locale', 'hi');
    renderAt(`/app/alerts?id=${PRICE_CHANGE.id}`, 'hi');
    const detail = await screen.findByRole('article');
    expect(within(detail).getByRole('heading', { name: 'Spotify की क़ीमत ₹119 से बढ़कर ₹139 हो गई' })).toBeInTheDocument();
    expect(within(detail).getByText('क़ीमत में बदलाव')).toBeInTheDocument();
    expect(within(detail).getByRole('button', { name: 'हाँ, मैं इसे इस्तेमाल करता हूँ' })).toBeInTheDocument();
    expect(within(detail).getByRole('link', { name: 'अपने सब्सक्रिप्शन देखें' })).toHaveAttribute('href', '/app/subscriptions');
  });
});

describe('Saathi and subscriptions', () => {
  it('shows the subscriptions card and opens the page', async () => {
    const turn = assistantSubscriptions;
    fakeApi({
      ...COACH,
      'GET /assistant/conversations': [turn.conversation],
      'GET /assistant/conversations/:id': { ...turn.conversation, messages: [turn.user, turn.reply] },
    });
    const { router } = renderAt(`/app/assistant/${turn.conversation.id}`);
    const thread = await screen.findByRole('list', { name: 'Conversation with Saathi' });
    const card = await within(thread).findByRole('region', { name: 'Subscriptions found' });
    expect(within(card).getByText('A month').nextElementSibling).toHaveTextContent('₹1,815');
    expect(within(card).getByText('A year').nextElementSibling).toHaveTextContent('₹21,780');
    const rows = within(card).getByRole('list', { name: 'Your subscriptions' });
    expect(within(rows).getAllByRole('listitem')).toHaveLength(8);
    expect(within(rows).getByText('Spotify').closest('li')).toHaveTextContent('₹139 · MonthlyPrice changed');
    expect(within(rows).getByText('Audible').closest('li')).toHaveTextContent('New');
    expect(within(thread).getByText('Where these numbers come from (4)')).toBeInTheDocument();
    expect(within(card).getByRole('link', { name: 'See all' })).toHaveAttribute('href', '/app/subscriptions');
    const open = within(thread).getByRole('link', { name: 'See my subscriptions' });
    expect(open).toHaveAttribute('href', '/app/subscriptions');

    const action: ChatAction = { kind: 'open', label: 'Open', route: 'subscriptions', params: null, reply: null };
    expect(actionPath(action)).toBe('/app/subscriptions');
    await act(() => router.navigate('/app/subscriptions'));
    expect(await screen.findByRole('heading', { level: 1, name: 'Subscriptions' })).toBeInTheDocument();
  });
});
