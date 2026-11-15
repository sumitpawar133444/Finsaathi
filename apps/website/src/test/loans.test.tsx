import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import affordCar from '../../../mobile/test/fixtures/api/afford_car.json';
import affordNeedsInput from '../../../mobile/test/fixtures/api/afford_needs_input.json';
import consents from '../../../mobile/test/fixtures/api/consents.json';
import lenders from '../../../mobile/test/fixtures/api/lenders.json';
import compareCar from '../../../mobile/test/fixtures/api/loans_compare_car.json';
import { fakeApi, renderAt, SIGNED_IN, type Call } from './harness';

const LOANS = { ...SIGNED_IN, 'GET /lenders': lenders, 'GET /loans/compare': compareCar };
const ELIGIBLE = ['State Bank of India', 'Punjab National Bank', 'Bank of Baroda', 'Axis Bank', 'HDFC Bank', 'ICICI Bank', 'Tata Capital'];
const RANKING = 'Ranked by the most each loan could cost you in total';
/** Rahul without the affordability consent: only cash-flow alerts. */
const NO_AFFORD_CONSENT = consents.filter((consent) => consent.template !== 'affordability');

function compareCalls(calls: Call[]) {
  return calls.filter((call) => call.path === '/loans/compare').map((call) => call.query);
}

function affordPosts(calls: Call[]) {
  return calls.filter((call) => call.method === 'POST' && call.path === '/afford').map((call) => call.body);
}

/** The first visit loads the page's code, which can take a moment in a cold test run. */
const FIRST_LOAD = { timeout: 5000 };

function resultsTable() {
  return screen.findByRole('table', { name: 'Lenders, lowest worst-case cost first' }, FIRST_LOAD);
}

/** Lender names of the table's rows, top to bottom. */
function rowLenders(table: HTMLElement): string[] {
  return within(table)
    .getAllByRole('row')
    .slice(1)
    .map((row) => row.querySelector('th b')?.textContent ?? '');
}

const realMatchMedia = window.matchMedia;
afterEach(() => {
  window.matchMedia = realMatchMedia;
});

describe('compare loans', () => {
  it('fills the form from the address and shows every lender in the API order, with the ranking note and disclaimer', async () => {
    const calls = fakeApi(LOANS);
    renderAt('/app/loans?category=car&amount=640000.00&tenure_months=60');
    const table = await resultsTable();

    expect(screen.getByRole('radio', { name: 'Car' })).toBeChecked();
    expect(screen.getByRole('textbox', { name: 'Amount to borrow (₹)' })).toHaveValue('640000');
    expect(screen.getByRole('textbox', { name: 'Loan length (optional)' })).toHaveValue('60');
    expect(compareCalls(calls)).toEqual([{ category: 'car', amount: '640000.00', tenure_months: '60' }]);

    expect(screen.getByRole('heading', { name: 'Car loan of ₹6,40,000 over 60 months' })).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`^${RANKING}.*FinSaathi earns nothing from lenders`))).toBeInTheDocument();
    expect(screen.getByText(compareCar.disclaimer)).toBeInTheDocument();
    expect(screen.getByText(compareCar.ranking_rationale)).toBeInTheDocument();
    expect(screen.getByText("Rates checked on each lender's website on 15 Nov 2026")).toBeInTheDocument();

    // PNB and HDFC have lower best-case costs than SBI; the API's worst-case order stands.
    expect(rowLenders(table)).toEqual(ELIGIBLE);
    const [sbi] = within(table).getAllByRole('row').slice(1);
    const cells = within(sbi).getAllByRole('cell').map((cell) => cell.textContent);
    expect(cells.slice(0, 7)).toEqual(['#1', '8.55% – 9.50%', '₹13,146 – ₹13,441', '₹1,49,940 – ₹1,67,935', '₹1,180 – ₹1,475incl. GST', '9.60%', '15 Nov 2026']);
    const icici = within(table).getAllByRole('row')[6];
    expect(within(icici).getByText('from 8.40%')).toBeInTheDocument();
    expect(within(icici).getByText('Not published')).toBeInTheDocument();
    const hdfc = within(table).getAllByRole('row')[5];
    expect(within(hdfc).getByText('Range the lender says it charged last quarter')).toBeInTheDocument();
  });

  it('opens each lender in a new tab with no handle back, and lists where the row came from', async () => {
    fakeApi(LOANS);
    renderAt('/app/loans?category=car&amount=640000');
    const sbi = within(await resultsTable()).getAllByRole('row')[1];
    const visit = within(sbi).getByRole('link', { name: "Visit lender (State Bank of India, opens the lender's site in a new tab)" });
    expect(visit).toHaveAttribute('href', compareCar.quotes[0].url);
    expect(visit).toHaveAttribute('target', '_blank');
    expect(visit).toHaveAttribute('rel', 'noopener noreferrer');

    const sources = within(sbi).getByText('Sources').closest('details')!;
    expect(within(sources).getByText(/^Rates and fees from the lender's website, checked on 15 Nov 2026/)).toBeInTheDocument();
    for (const url of [compareCar.quotes[0].url, ...compareCar.quotes[0].also_from]) {
      expect(within(sources).getByRole('link', { name: url })).toHaveAttribute('rel', 'noopener noreferrer');
    }
    expect(within(sources).getByText(compareCar.quotes[0].rate_note!)).toBeInTheDocument();
    expect(within(sources).getByText(/^EMI, interest, total cost and APR: Saathi's calculation/)).toBeInTheDocument();
    expect(within(sources).getByText(compareCar.quotes[0].source_ref)).toBeInTheDocument();
  });

  it('never re-sorts: quotes show in exactly the order the API sent them', async () => {
    const shuffled = [...compareCar.quotes.filter((quote) => quote.eligible)].reverse();
    fakeApi({ ...LOANS, 'GET /loans/compare': { ...compareCar, quotes: shuffled } });
    renderAt('/app/loans?category=car&amount=640000');
    expect(rowLenders(await resultsTable())).toEqual([...ELIGIBLE].reverse());
  });

  it('keeps lenders that cannot lend this out of the ranking, folded away with the reason', async () => {
    fakeApi(LOANS);
    const user = userEvent.setup();
    renderAt('/app/loans?category=car&amount=640000');
    const table = await resultsTable();
    expect(within(table).queryByText('New Car Loan (36 months or less)')).not.toBeInTheDocument();

    const folded = screen.getByText("Can't lend this amount or length (1)").closest('details')!;
    expect(folded).not.toHaveAttribute('open');
    await user.click(screen.getByText("Can't lend this amount or length (1)"));
    const list = within(folded).getByRole('list', { name: "Lenders that can't lend this" });
    const [row] = within(list).getAllByRole('listitem');
    expect(row).toHaveTextContent('ICICI Bank · New Car Loan (36 months or less)');
    expect(row).toHaveTextContent('This loan runs for 12 to 36 months.');
    expect(within(row).getByRole('link', { name: /^Visit lender/ })).toHaveAttribute('target', '_blank');
  });

  it('compares what the user picks: category, amount and a length in years, sent as months', async () => {
    const calls = fakeApi(LOANS);
    const user = userEvent.setup();
    const { router } = renderAt('/app/loans');
    expect(await screen.findByText('Pick a kind of loan and enter the amount to see what each lender could cost you.', {}, FIRST_LOAD)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Compare' }));
    expect(screen.getByText('Enter the amount you want to borrow.')).toBeInTheDocument();
    expect(compareCalls(calls)).toEqual([]);

    await user.click(screen.getByRole('radio', { name: 'Two-wheeler' }));
    expect(await screen.findByText('Leave blank for the usual 36 months.')).toBeInTheDocument();
    await user.type(screen.getByRole('textbox', { name: 'Amount to borrow (₹)' }), '1,20,000');
    await user.type(screen.getByRole('textbox', { name: 'Loan length (optional)' }), '3');
    await user.selectOptions(screen.getByRole('combobox', { name: 'Months or years' }), 'Years');
    await user.click(screen.getByRole('button', { name: 'Compare' }));

    await waitFor(() => expect(compareCalls(calls)).toEqual([{ category: 'two_wheeler', amount: '120000', tenure_months: '36' }]));
    expect(router.state.location.search).toBe('?category=two_wheeler&amount=120000&tenure_months=36');
    expect(screen.getByRole('navigation', { name: 'Breadcrumb' })).toHaveTextContent('Compare loans');
  });

  it('gives the loan length a usable width next to a fixed-width unit picker', async () => {
    fakeApi(LOANS);
    renderAt('/app/loans');
    const length = await screen.findByRole('textbox', { name: 'Loan length (optional)' }, FIRST_LOAD);
    const unit = screen.getByRole('combobox', { name: 'Months or years' });
    // The controls' base class has w-full and cn() does not merge classes: a width on the select itself would lose.
    expect(length.className).toMatch(/(^|\s)flex-1(\s|$)/);
    expect(length.className).toMatch(/(^|\s)min-w-24(\s|$)/);
    expect(length.className).not.toMatch(/(^|\s)min-w-0(\s|$)/);
    expect(unit.className).not.toMatch(/(^|\s)w-auto(\s|$)/);
    expect(unit.parentElement!.className.split(/\s+/)).toEqual(expect.arrayContaining(['w-32', 'shrink-0']));
    expect(unit.parentElement!.parentElement).toBe(length.parentElement);
    expect(length.parentElement!.className.split(/\s+/)).toContain('flex');
  });

  it('shows cards instead of the table on a phone, still in the API order', async () => {
    window.matchMedia = ((query: string) =>
      ({ matches: query === '(max-width: 767px)', media: query, addEventListener() {}, removeEventListener() {} }) as unknown as MediaQueryList) as typeof window.matchMedia;
    fakeApi(LOANS);
    renderAt('/app/loans?category=car&amount=640000');
    const list = await screen.findByRole('list', { name: 'Lenders, lowest worst-case cost first' }, FIRST_LOAD);
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    expect(within(list).getAllByRole('heading', { level: 3 }).map((heading) => heading.textContent)).toEqual(ELIGIBLE);
    const [sbi] = within(list).getAllByRole('listitem');
    expect(within(sbi).getByText('Interest and fees').closest('div')).toHaveTextContent('₹1,49,940 – ₹1,67,935');
    expect(within(sbi).getByRole('link', { name: /^Visit lender/ })).toHaveAttribute('rel', 'noopener noreferrer');
  });

  it('speaks Hindi', async () => {
    fakeApi(LOANS);
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/loans?category=car&amount=640000', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'लोन की तुलना करें' }, FIRST_LOAD)).toBeInTheDocument();
    const table = await screen.findByRole('table', { name: 'लेंडर, सबसे कम अधिकतम खर्च वाले पहले' });
    expect(within(table).getByRole('columnheader', { name: 'सालाना दर' })).toBeInTheDocument();
    expect(within(table).getAllByRole('link', { name: /^लेंडर की साइट देखें/ })).toHaveLength(ELIGIBLE.length);
    expect(screen.getByRole('heading', { name: 'कार लोन: ₹6,40,000, 60 महीने के लिए' })).toBeInTheDocument();
    const [sidebar] = screen.getAllByRole('navigation', { name: 'मुख्य' });
    expect(within(sidebar).getByRole('link', { name: 'लोन की तुलना' })).toHaveAttribute('href', '/app/loans');
  });
});

describe('can I afford it?', () => {
  it('with the affordability consent, uses bank data and says "Not now", with every option and its source', async () => {
    const calls = fakeApi({ ...SIGNED_IN, 'POST /afford': affordCar });
    const user = userEvent.setup();
    renderAt('/app/afford');
    expect(await screen.findByRole('heading', { level: 1, name: 'Can I afford it?' }, FIRST_LOAD)).toBeInTheDocument();
    await waitFor(() => expect(calls.some((call) => call.path === '/aa/consents')).toBe(true));
    expect(screen.queryByRole('textbox', { name: 'Monthly income (₹)' })).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Use my bank data instead' })).not.toBeInTheDocument();

    await user.type(screen.getByRole('textbox', { name: 'What do you want to buy?' }), 'car');
    await user.type(screen.getByRole('textbox', { name: 'Price (₹)' }), '8,00,000');
    await user.click(screen.getByRole('button', { name: 'Check' }));

    const verdict = (await screen.findByRole('heading', { level: 2, name: 'Not now' })).closest('section')!;
    expect(affordPosts(calls)).toEqual([{ item: 'car', price: '800000' }]);
    expect(verdict).toHaveTextContent('No option passes the safety checks today.');
    expect(verdict).toHaveTextContent('Based on your bank data, shared through the Account Aggregator.');
    expect(screen.queryByRole('heading', { name: 'Recommended' })).not.toBeInTheDocument();

    const options = screen.getByRole('list', { name: 'All the options' });
    const items = within(options).getAllByRole('listitem');
    expect(items.map((item) => item.getAttribute('aria-label'))).toEqual([
      'Pay in full from savings',
      'Loan with 20% down',
      'Loan with 10% down',
      'Loan with 0% down',
      'Save up first',
    ]);
    expect(items[0]).toHaveTextContent('Not possible');
    expect(within(items[0]).getByText('Savings left after').closest('div')).toHaveTextContent('-₹7,29,000');
    expect(items[3]).toHaveTextContent('High stress');
    expect(items[3]).toHaveTextContent('At the highest rate, the EMI is too high for your income.');
    expect(within(items[3]).getByText('EMI a month').closest('div')).toHaveTextContent('₹16,433 – ₹16,801');
    expect(within(items[3]).getByText('All EMIs vs income').closest('div')).toHaveTextContent('33.7%');
    expect(items[3]).toHaveTextContent('Lowest worst-case cost: State Bank of India, 8.55% – 9.50% a year');
    expect(within(items[4]).getByText('Save each month').closest('div')).toHaveTextContent('₹618');
    // Too long to save: the limit from the wait_long_months fact (36 months), never the 1,295 months it would take.
    expect(items[4]).toHaveTextContent('Not possible');
    expect(items[4]).toHaveTextContent('Saving up would take more than 3 years at your current free cash.');
    expect(within(items[4]).queryByText('Time to save')).not.toBeInTheDocument();
    expect(screen.queryByText(/1295|1,295/)).not.toBeInTheDocument();

    const quotes = screen.getByRole('list', { name: 'Lenders for this loan' });
    expect(within(quotes).getAllByRole('listitem').map((item) => item.querySelector('b')?.textContent)).toEqual([
      'State Bank of India',
      'Punjab National Bank',
      'Bank of Baroda',
    ]);
    expect(screen.getByRole('link', { name: 'Compare all lenders' })).toHaveAttribute('href', '/app/loans?category=car&amount=640000&tenure_months=60');

    const sources = screen.getByText(`Where these numbers come from (${affordCar.facts.length})`).closest('details')!;
    const income = within(sources).getByText('Monthly income').closest('li')!;
    expect(income).toHaveTextContent('₹92,000');
    expect(income).toHaveTextContent('Source: Your bank via the Account Aggregator');
    const rate = within(sources).getAllByText('State Bank of India: highest published rate (% a year)')[0].closest('li')!;
    expect(rate).toHaveTextContent('9.50%');
    expect(rate).toHaveTextContent('Checked 15 Nov 2026');
    expect(rate).not.toHaveTextContent('5:30');
    expect(within(sources).getByText('loan_0_down: all EMIs as a share of income (worst case)').closest('li')).toHaveTextContent('33.7%');
    const limit = within(sources).getByText('Longest wait Saathi plans for (months)').closest('li')!;
    expect(limit).toHaveTextContent('36');
    expect(limit).toHaveTextContent("Source: Saathi's published rules");
    expect(screen.getByText(affordCar.disclaimer)).toBeInTheDocument();
  });

  it('says the wait limit in months when it is not whole years, and plainly when the limit is missing', async () => {
    const withLimit = (value: number | null) => ({
      ...affordCar,
      facts: affordCar.facts.flatMap((fact) => (fact.key !== 'wait_long_months' ? [fact] : value === null ? [] : [{ ...fact, value }])),
    });
    fakeApi({ ...SIGNED_IN, 'POST /afford': withLimit(30) });
    const { unmount } = renderAt('/app/afford?item=car&price=800000');
    const wait = await screen.findByRole('listitem', { name: 'Save up first' }, FIRST_LOAD);
    expect(wait).toHaveTextContent('Saving up would take more than 30 months at your current free cash.');
    unmount();

    fakeApi({ ...SIGNED_IN, 'POST /afford': withLimit(null) });
    renderAt('/app/afford?item=car&price=800000');
    expect(await screen.findByRole('listitem', { name: 'Save up first' }, FIRST_LOAD)).toHaveTextContent(
      'Saving up would take too long at your current free cash.',
    );
  });

  it('without that consent, asks for income and spending, then gives a verdict from what was typed', async () => {
    let answer: unknown = affordNeedsInput;
    const calls = fakeApi({ ...SIGNED_IN, 'GET /aa/consents': NO_AFFORD_CONSENT, 'POST /afford': () => answer });
    const user = userEvent.setup();
    const { router } = renderAt('/app/afford');
    const income = await screen.findByRole('textbox', { name: 'Monthly income (₹)' }, FIRST_LOAD);
    const bank = screen.getByRole('link', { name: 'Use my bank data instead' });
    expect(bank).toHaveAttribute('href', '/app/consents?template=affordability');

    await user.type(screen.getByRole('textbox', { name: 'What do you want to buy?' }), 'car');
    await user.type(screen.getByRole('textbox', { name: 'Price (₹)' }), '800000');
    await user.click(screen.getByRole('button', { name: 'Check' }));
    const needs = (await screen.findByRole('heading', { level: 2, name: 'Saathi needs a little more' })).closest('section')!;
    expect(needs).toHaveTextContent('Add your monthly income and spending to get a verdict.');
    expect(screen.getAllByText('Needed for a verdict')).toHaveLength(2);
    expect(within(screen.getByRole('list', { name: 'Lenders for this loan' })).getAllByRole('listitem')).toHaveLength(3);
    expect(screen.queryByRole('list', { name: 'All the options' })).not.toBeInTheDocument();

    answer = { ...affordCar, data_source: 'you_entered' };
    await user.type(income, '92000');
    await user.type(screen.getByRole('textbox', { name: 'Monthly spending, without EMIs (₹)' }), '76,565');
    await user.click(screen.getByRole('button', { name: 'Check' }));
    const verdict = (await screen.findByRole('heading', { level: 2, name: 'Not now' })).closest('section')!;
    expect(verdict).toHaveTextContent('Based on the numbers you entered.');
    expect(affordPosts(calls)).toEqual([
      { item: 'car', price: '800000' },
      { item: 'car', price: '800000', monthly_income: '92000', monthly_expenses: '76565' },
    ]);

    await user.click(screen.getByRole('link', { name: 'Use my bank data instead' }));
    await waitFor(() => expect(router.state.location.pathname).toBe('/app/consents'));
    const card = await screen.findByRole('listitem', { name: 'Check what you can afford' });
    expect(within(card).getByText('Saathi suggested this')).toBeInTheDocument();
    expect(within(card).getByRole('button', { name: /Approve on/ })).toBeInTheDocument();
  });

  it('a plan from the chat: filled in from the address, checked at once, with the goal it delays', async () => {
    const plan = {
      ...affordCar,
      verdict: 'yes_with_plan',
      recommended: 'loan_20_down',
      scenarios: affordCar.scenarios.map((scenario) =>
        scenario.id === 'loan_20_down' ? { ...scenario, status: 'manageable', reason: null } : scenario,
      ),
      goal_impact: {
        goal_id: 'goal-1',
        goal_name: 'Home down payment',
        contribution: '10000',
        monthly_room: '4000',
        reduced_contribution: '4000',
        affected: true,
        commitment_months: 60,
        months_before: 20,
        months_after: 25,
        delay_months: 5,
        finish_before: '2028-08-02',
        finish_after: '2029-01-02',
      },
    };
    const calls = fakeApi({ ...SIGNED_IN, 'POST /afford': plan });
    renderAt('/app/afford?item=car&price=800000.00&category=car');
    const verdict = (await screen.findByRole('heading', { level: 2, name: 'Yes, with a plan' }, FIRST_LOAD)).closest('section')!;
    expect(affordPosts(calls)).toEqual([{ item: 'car', price: '800000', category: 'car' }]);
    expect(screen.getByRole('textbox', { name: 'What do you want to buy?' })).toHaveValue('car');
    expect(verdict).toHaveTextContent('Saathi suggests: Loan with 20% down.');
    expect(verdict).toHaveTextContent('This plan pushes your goal “Home down payment” back by 5 months, to Jan 2029.');

    const recommended = screen.getByRole('heading', { level: 2, name: 'Recommended' }).closest('section')!;
    expect(within(recommended).getByRole('heading', { name: 'Loan with 20% down' })).toBeInTheDocument();
    expect(recommended).toHaveTextContent('Manageable');
    const options = within(screen.getByRole('list', { name: 'All the options' })).getAllByRole('listitem');
    expect(within(options[1]).getByText('Recommended')).toBeInTheDocument();
    expect(within(options[2]).queryByText('Recommended')).not.toBeInTheDocument();
  });

  it('a goal the plan does not touch stays on track', async () => {
    const impact = { goal_id: 'goal-1', goal_name: 'Goa trip', contribution: '2000', monthly_room: '9000', reduced_contribution: '2000', affected: false, commitment_months: 4, months_before: 6, months_after: 6, delay_months: 0, finish_before: '2027-06-02', finish_after: '2027-06-02' };
    fakeApi({ ...SIGNED_IN, 'POST /afford': { ...affordCar, verdict: 'yes', recommended: 'cash', goal_impact: impact } });
    renderAt('/app/afford?item=phone&price=60000');
    expect(await screen.findByRole('heading', { level: 2, name: 'Yes, you can afford the car' }, FIRST_LOAD)).toBeInTheDocument();
    expect(screen.getByText('Your goal “Goa trip” stays on track with this plan.')).toBeInTheDocument();
  });

  it('speaks Hindi', async () => {
    fakeApi({ ...SIGNED_IN, 'POST /afford': affordCar });
    localStorage.setItem('saathi.locale', 'hi');
    renderAt('/app/afford?item=car&price=800000', 'hi');
    expect(await screen.findByRole('heading', { level: 1, name: 'क्या यह मेरे बजट में है?' }, FIRST_LOAD)).toBeInTheDocument();
    expect(await screen.findByRole('heading', { level: 2, name: 'अभी नहीं' })).toBeInTheDocument();
    expect(screen.getByRole('listitem', { name: 'पहले बचत करें' })).toHaveTextContent(
      'हर महीने अभी जितना पैसा बचता है, उससे बचत करने में 3 साल से ज़्यादा लगेंगे।',
    );
    expect(screen.getAllByText('बहुत दबाव').length).toBeGreaterThan(0);
  });
});

describe('consents asked for by a feature', () => {
  it('highlights and scrolls to the template named in the address', async () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    fakeApi({ ...SIGNED_IN, 'GET /aa/consents': NO_AFFORD_CONSENT });
    renderAt('/app/consents?template=affordability');
    const card = await screen.findByRole('listitem', { name: 'Check what you can afford' }, FIRST_LOAD);
    expect(within(card).getByText('Saathi suggested this')).toBeInTheDocument();
    expect(card.className).toContain('ring-cyan-ink');
    await waitFor(() => expect(scroll).toHaveBeenCalled());
    expect(scroll.mock.contexts[0]).toBe(card);
    expect(screen.getByRole('listitem', { name: 'Crisis readiness check' })).not.toHaveTextContent('Saathi suggested this');
    delete (Element.prototype as { scrollIntoView?: unknown }).scrollIntoView;
  });
});
