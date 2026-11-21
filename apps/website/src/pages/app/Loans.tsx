// /app/loans: the honest loan comparison (M11, docs/V1_TO_V2_PARITY.md §7 "Loans and Can I afford it?"). Every
// lender's product for a category, quoted at its best and worst published rate and fee by the API
// (core/decision/loans.py) and shown in the API's order: worst-case total cost, never commission (AGENTS rules 1-3).
// ?category=car&amount=640000&tenure_months=60 fills the form and compares straight away (chat, "Can I afford it?").

import { useQuery } from '@tanstack/react-query';
import { Landmark } from 'lucide-react';
import { useId, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router';

import { api } from '../../api/endpoints';
import { LOAN_CATEGORIES, type LoanCategory, type LoanComparison, type LoanQuote } from '../../api/types';
import { Disclaimer, LenderLink, useLoanCategoryLabel, useRange, useRateRange } from '../../components/loanLook';
import { Button, EmptyState, ErrorState, Field, Input, PageHeader, Select, SkeletonCards, useTitle } from '../../components/ui';
import { Panel, cx, useMediaQuery } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatPct } from '../../lib/format';

const AMOUNT = /^\d+(\.\d{1,2})?$/;
const WHOLE = /^\d+$/;

function isCategory(value: string | null): value is LoanCategory {
  return (LOAN_CATEGORIES as readonly string[]).includes(value ?? '');
}

/** What was typed, without grouping commas, spaces or ₹; the server parses and checks it. */
function amountText(text: string): string {
  return text.replace(/[,\s₹]/g, '');
}

/** "640000.00" -> "640000" for the input. */
function forInput(amount: string | null): string {
  return (amount ?? '').replace(/\.0+$/, '');
}

interface Query {
  category: LoanCategory;
  amount: string;
  tenure_months?: number;
}

function queryFromParams(params: URLSearchParams): Query | null {
  const category = params.get('category');
  const amount = amountText(params.get('amount') ?? '');
  if (!isCategory(category) || !AMOUNT.test(amount)) return null;
  const tenure = params.get('tenure_months') ?? '';
  return { category, amount, ...(WHOLE.test(tenure) ? { tenure_months: Number(tenure) } : {}) };
}

export function Loans() {
  const { t } = useI18n();
  useTitle(t('webLoansTitle'));
  const [params, setParams] = useSearchParams();
  const query = queryFromParams(params);
  const comparison = useQuery({
    queryKey: ['loans-compare', query?.category, query?.amount, query?.tenure_months ?? null],
    queryFn: () => api.compareLoans(query!),
    enabled: query !== null,
  });

  function compare(next: Query) {
    const search = new URLSearchParams({ category: next.category, amount: next.amount });
    if (next.tenure_months !== undefined) search.set('tenure_months', String(next.tenure_months));
    setParams(search, { replace: true });
  }

  return (
    <div>
      <PageHeader title={t('webLoansTitle')} description={t('webLoansIntro')} />
      <LoanForm key={params.toString()} params={params} onCompare={compare} />

      <div className="mt-8">
        {query === null ? (
          <EmptyState icon={<Landmark />} title={t('webLoansStartTitle')}>
            {t('webLoansStart')}
          </EmptyState>
        ) : comparison.isPending ? (
          <SkeletonCards count={3} />
        ) : comparison.isError ? (
          <ErrorState error={comparison.error} onRetry={() => void comparison.refetch()} />
        ) : (
          <Results data={comparison.data} />
        )}
      </div>
    </div>
  );
}

// --- the form ---------------------------------------------------------------------------------------------------

type Unit = 'months' | 'years';

function LoanForm({ params, onCompare }: { params: URLSearchParams; onCompare: (query: Query) => void }) {
  const { t } = useI18n();
  const categoryLabel = useLoanCategoryLabel();
  const groupId = useId();
  const startCategory = params.get('category');
  const [category, setCategory] = useState<LoanCategory>(isCategory(startCategory) ? startCategory : 'personal');
  const [amount, setAmount] = useState(forInput(params.get('amount')));
  const [tenure, setTenure] = useState(params.get('tenure_months') ?? '');
  const [unit, setUnit] = useState<Unit>('months');
  const [errors, setErrors] = useState<{ amount?: string; tenure?: string }>({});
  const catalogue = useQuery({ queryKey: ['lenders'], queryFn: api.lenders, staleTime: Infinity });
  const usual = catalogue.data?.default_tenure_months[category];

  function submit(event: FormEvent) {
    event.preventDefault();
    const typed = amountText(amount);
    const length = tenure.trim();
    const found: typeof errors = {};
    if (!typed) found.amount = t('webLoansAmountError');
    else if (!AMOUNT.test(typed)) found.amount = t('webLoansNumberError');
    if (length && !WHOLE.test(length)) found.tenure = t('webLoansTenureError');
    setErrors(found);
    if (Object.keys(found).length > 0) return;
    // The API takes the length in months.
    const months = length ? Number(length) * (unit === 'years' ? 12 : 1) : undefined;
    onCompare({ category, amount: typed, ...(months !== undefined ? { tenure_months: months } : {}) });
  }

  return (
    <form noValidate onSubmit={submit} className="rounded-panel border border-mist bg-surface p-5">
      <fieldset>
        <legend id={groupId} className="mb-1.5 text-sm font-semibold">
          {t('webLoansCategory')}
        </legend>
        <div className="inline-flex flex-wrap gap-1 rounded-full bg-paper p-1">
          {LOAN_CATEGORIES.map((value) => (
            <label
              key={value}
              className={cx(
                'cursor-pointer rounded-full px-4 py-2 text-sm font-semibold transition-colors has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-cyan-ink',
                category === value ? 'bg-ink text-white' : 'text-slate hover:text-ink',
              )}
            >
              <input
                type="radio"
                name="category"
                value={value}
                checked={category === value}
                onChange={() => setCategory(value)}
                className="sr-only"
              />
              {categoryLabel(value)}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="mt-4 grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto]">
        <Field label={t('webLoansAmount')} error={errors.amount}>
          {(props) => (
            <Input {...props} name="amount" inputMode="decimal" autoComplete="off" value={amount} onChange={(event) => setAmount(event.target.value)} />
          )}
        </Field>
        <Field
          label={t('webLoansTenure')}
          error={errors.tenure}
          hint={usual !== undefined ? t('webLoansTenureHint', { months: usual }) : undefined}
        >
          {(props) => (
            // The controls carry `w-full` and cn() does not merge classes, so the unit select gets its width from a
            // fixed wrapper and the number takes the rest, never less than min-w-24.
            <div className="flex gap-2">
              <Input
                {...props}
                name="tenure"
                inputMode="numeric"
                autoComplete="off"
                value={tenure}
                onChange={(event) => setTenure(event.target.value)}
                className="min-w-24 flex-1"
              />
              <div className="w-32 shrink-0">
                <Select aria-label={t('webLoansUnit')} value={unit} onChange={(event) => setUnit(event.target.value as Unit)}>
                  <option value="months">{t('webLoansMonths')}</option>
                  <option value="years">{t('webLoansYears')}</option>
                </Select>
              </div>
            </div>
          )}
        </Field>
        <Button type="submit" className="sm:col-span-2 sm:justify-self-end lg:col-span-1 lg:mt-7">
          {t('webLoansCompare')}
        </Button>
      </div>
    </form>
  );
}

// --- the results ------------------------------------------------------------------------------------------------

function Results({ data }: { data: LoanComparison }) {
  const { t, locale } = useI18n();
  const categoryLabel = useLoanCategoryLabel();
  const narrow = useMediaQuery('(max-width: 767px)');
  // Filtering keeps the API's order; nothing here sorts.
  const eligible = data.quotes.filter((quote) => quote.eligible);
  const ineligible = data.quotes.filter((quote) => !quote.eligible);
  return (
    <div className="grid gap-5">
      <Panel>
        <h2 className="font-display text-[22px] font-[650] wdth-86">
          {t('webLoansSummary', { category: categoryLabel(data.category), amount: formatInr(data.amount), months: data.tenure_months })}
        </h2>
        <p className="mt-2 text-sm">{t('webLoansRankingNote')}</p>
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webLoansWhyOrder')}</summary>
          <p className="mt-1 text-slate">{data.ranking_rationale}</p>
        </details>
        <Disclaimer text={data.disclaimer} className="mt-2" />
        <p className="mt-1 text-xs text-slate">{t('webLoansCatalogueChecked', { date: formatDate(data.catalogue_last_verified, locale) })}</p>
      </Panel>

      {eligible.length === 0 ? (
        <p className="rounded-panel border border-mist bg-surface p-5 text-sm text-slate">{t('webLoansNone')}</p>
      ) : narrow ? (
        <ol aria-label={t('webLoansResults')} className="grid gap-3">
          {eligible.map((quote) => (
            <QuoteCard key={quoteKey(quote)} quote={quote} />
          ))}
        </ol>
      ) : (
        <QuoteTable quotes={eligible} />
      )}

      {ineligible.length > 0 && (
        <details className="rounded-panel border border-mist bg-surface p-5">
          <summary className="cursor-pointer font-semibold">{t('webLoansIneligible', { count: ineligible.length })}</summary>
          <ul aria-label={t('webLoansIneligibleList')} className="mt-3 divide-y divide-mist">
            {ineligible.map((quote) => (
              <li key={quoteKey(quote)} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-3 text-sm">
                <span className="min-w-0 flex-1">
                  <b>{quote.lender_name}</b> · {quote.product}
                  {quote.ineligible_reason && <span className="block text-slate">{quote.ineligible_reason}</span>}
                </span>
                <LenderLink url={quote.url} name={quote.lender_name} />
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

function quoteKey(quote: LoanQuote): string {
  return `${quote.lender_id}-${quote.product}`;
}

/** The figures of one quote, as text; shared by the table and the cards. */
function useQuoteCells() {
  const { t, locale } = useI18n();
  const range = useRange();
  const rates = useRateRange();
  return (quote: LoanQuote) => ({
    rate: rates(quote.rate_min, quote.rate_max),
    emi: range(quote.emi_min, quote.emi_max),
    total: range(quote.total_cost_min, quote.total_cost_max),
    fee: range(quote.fee_min, quote.fee_max),
    apr: quote.apr_max !== null ? formatPct(quote.apr_max) : t('webLoansNoMax'),
    checked: formatDate(quote.last_verified, locale),
  });
}

function QuoteTable({ quotes }: { quotes: LoanQuote[] }) {
  const { t } = useI18n();
  const cells = useQuoteCells();
  const head = 'px-3 py-2.5 text-left text-app-label font-semibold text-slate';
  const cell = 'tabular px-3 py-3 align-top';
  return (
    <div className="overflow-x-auto rounded-panel border border-mist bg-surface">
      <table className="w-full min-w-[920px] text-sm">
        <caption className="sr-only">{t('webLoansResults')}</caption>
        <thead className="border-b border-mist">
          <tr>
            <th scope="col" className={head}>
              {t('webLoansColRank')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColLender')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColRate')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColEmi')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColTotal')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColFee')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColApr')}
            </th>
            <th scope="col" className={head}>
              {t('webLoansColChecked')}
            </th>
            <th scope="col" className={head}>
              <span className="sr-only">{t('webLoansColApply')}</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-mist">
          {quotes.map((quote) => {
            const shown = cells(quote);
            return (
              <tr key={quoteKey(quote)}>
                <td className={cx(cell, 'font-semibold text-slate')}>{t('webLoansRank', { rank: quote.rank })}</td>
                <th scope="row" className="max-w-[240px] px-3 py-3 text-left align-top font-normal">
                  <b className="block">{quote.lender_name}</b>
                  <span className="text-app-label text-slate">{quote.product}</span>
                  <QuoteSources quote={quote} />
                </th>
                <td className={cell}>
                  {shown.rate}
                  {quote.rate_basis === 'disclosed_range' && <span className="block text-xs text-slate">{t('webLoansDisclosed')}</span>}
                </td>
                <td className={cell}>{shown.emi}</td>
                <td className={cx(cell, 'font-semibold')}>{shown.total}</td>
                <td className={cell}>
                  {shown.fee}
                  {quote.fee_plus_gst && <span className="block text-xs text-slate">{t('webLoansFeeGst')}</span>}
                </td>
                <td className={cell}>{shown.apr}</td>
                <td className={cx(cell, 'whitespace-nowrap')}>{shown.checked}</td>
                <td className={cell}>
                  <LenderLink url={quote.url} name={quote.lender_name} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function QuoteCard({ quote }: { quote: LoanQuote }) {
  const { t } = useI18n();
  const shown = useQuoteCells()(quote);
  const rows: Array<[string, string, string | null]> = [
    [t('webLoansColRate'), shown.rate, quote.rate_basis === 'disclosed_range' ? t('webLoansDisclosed') : null],
    [t('webLoansColEmi'), shown.emi, null],
    [t('webLoansColTotal'), shown.total, null],
    [t('webLoansColFee'), shown.fee, quote.fee_plus_gst ? t('webLoansFeeGst') : null],
    [t('webLoansColApr'), shown.apr, null],
    [t('webLoansColChecked'), shown.checked, null],
  ];
  return (
    <li className="rounded-panel border border-mist bg-surface p-4">
      <div className="flex items-baseline gap-2">
        <span className="tabular text-app-label font-semibold text-slate">{t('webLoansRank', { rank: quote.rank })}</span>
        <h3 className="min-w-0 flex-1 font-bold break-words">{quote.lender_name}</h3>
      </div>
      <p className="text-app-label text-slate">{quote.product}</p>
      <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2 text-sm">
        {rows.map(([label, value, note]) => (
          <div key={label}>
            <dt className="text-app-label text-slate">{label}</dt>
            <dd className="tabular font-semibold">{value}</dd>
            {note && <dd className="text-xs text-slate">{note}</dd>}
          </div>
        ))}
      </dl>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
        <QuoteSources quote={quote} />
        <LenderLink url={quote.url} name={quote.lender_name} />
      </div>
    </li>
  );
}

/** Where a row's figures come from: the lender's pages and the day they were read; the rest is Saathi's maths. */
function QuoteSources({ quote }: { quote: LoanQuote }) {
  const { t, locale } = useI18n();
  return (
    <details className="mt-1 text-xs">
      <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">
        {t('webLoansSources')}
        <span className="sr-only">: {quote.lender_name}</span>
      </summary>
      <div className="grid gap-1 pt-1 text-slate">
        <p>
          {t('webLoansSourceRates', { date: formatDate(quote.last_verified, locale) })}:{' '}
          <a href={quote.url} target="_blank" rel="noopener noreferrer" className="break-all text-cyan-ink underline">
            {quote.url}
          </a>
        </p>
        {quote.also_from.length > 0 && (
          <p>
            {t('webLoansSourceMore')}:{' '}
            {quote.also_from.map((url, i) => (
              <span key={url}>
                {i > 0 && ', '}
                <a href={url} target="_blank" rel="noopener noreferrer" className="break-all text-cyan-ink underline">
                  {url}
                </a>
              </span>
            ))}
          </p>
        )}
        {quote.rate_note && <p>{quote.rate_note}</p>}
        <p>{t('webLoansSourceCalc')}</p>
        <p className="font-mono text-[0.7rem] break-all opacity-80">{quote.source_ref}</p>
      </div>
    </details>
  );
}
