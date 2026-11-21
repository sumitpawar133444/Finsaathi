// Shared pieces of the honest loan comparison and "Can I afford it?" (M11): labels, ranges, the lender link and the
// compact quote list. Every figure is the API's own string (AGENTS rule 1); quotes stay in the server's order, which
// ranks by worst-case total cost and never by commission (AGENTS rule 3).

import { ExternalLink, Target } from 'lucide-react';

import type { AffordGoalImpact, AffordScenario, CompactQuote, Consent } from '../api/types';
import { cx, icSm } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth, formatPct, formatShare } from '../lib/format';
import { useLabel, type FactFormat } from './domain';

/** The consent template for affordability checks (config/rules/aa_consents.yaml). */
export const AFFORD_TEMPLATE = 'affordability';
const AFFORD_PURPOSE = 'affordability_check';

/** An active consent whose purpose covers affordability checks; no other consent lets Saathi read accounts for it. */
export function hasAffordConsent(consents: Consent[] | undefined): boolean {
  return (consents ?? []).some(
    (consent) => consent.status === 'ACTIVE' && (consent.template === AFFORD_TEMPLATE || consent.used_by.includes(AFFORD_PURPOSE)),
  );
}

/** What the plan does to the user's top goal; the delay and the new finish are the API's. */
export function GoalImpactLine({ impact, className }: { impact: AffordGoalImpact; className?: string }) {
  const { t, locale } = useI18n();
  const text = !impact.affected
    ? t('webAffordGoalSafe', { goal: impact.goal_name })
    : impact.finish_after
      ? t('webAffordGoalDelay', { goal: impact.goal_name, months: impact.delay_months, date: formatMonth(impact.finish_after, locale) })
      : t('webAffordGoalDelayShort', { goal: impact.goal_name, months: impact.delay_months });
  return (
    <p className={cx('flex items-start gap-2 text-sm', className)}>
      <Target {...icSm} size={16} className="mt-0.5 shrink-0" />
      {text}
    </p>
  );
}

/**
 * Facts of "Can I afford it?" and the loan comparison (core/loans/service.py): published rates are % a year, the
 * EMI-to-income share is a fraction and other decimal strings are rupees. Counts (months) arrive as numbers.
 */
export const loanFactFormat: FactFormat = (fact) => {
  const value = fact.value;
  if (typeof value !== 'string') return undefined;
  if (/rate_(min|max)$/.test(fact.key)) return formatPct(value);
  if (/emi_to_income$/.test(fact.key)) return formatShare(value);
  if (/^-?\d+(\.\d+)?$/.test(value)) return formatInr(value);
  return undefined;
};

/** "Car", "Two-wheeler"…; an unknown category reads as its key. */
export function useLoanCategoryLabel() {
  const label = useLabel();
  return (category: string) => label('webLoansCategory_', category);
}

/** "₹13,146 – ₹13,441", one figure when both ends match, or "from ₹13,100" without a published highest. */
export function useRange() {
  const { t } = useI18n();
  return (min: string | null | undefined, max: string | null | undefined, show: (value: string) => string = formatInr) => {
    if (min === null || min === undefined) return '';
    if (max === null || max === undefined) return t('webLoansFrom', { min: show(min) });
    if (min === max) return show(min);
    return t('webLoansRange', { min: show(min), max: show(max) });
  };
}

export function useRateRange() {
  const range = useRange();
  return (min: string, max: string | null) => range(min, max, formatPct);
}

/** /app/loans with the comparison filled in. */
export function loansHref(params: { category?: string | null; amount?: string | null; tenure_months?: number | string | null }): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== '') query.set(key, String(value));
  }
  const text = query.toString();
  return text ? `/app/loans?${text}` : '/app/loans';
}

/** The lender's own page, in a new tab with no handle back to Saathi. */
export function LenderLink({ url, name, className }: { url: string; name: string; className?: string }) {
  const { t } = useI18n();
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className={cx('inline-flex items-center gap-1 font-semibold whitespace-nowrap text-cyan-ink hover:underline', className)}
    >
      {t('webLoansVisit')}{' '}
      <span className="sr-only">({t('webLoansOpensSite', { name })})</span>
      <ExternalLink className="size-3.5" aria-hidden />
    </a>
  );
}

export function Disclaimer({ text, className }: { text: string; className?: string }) {
  return <p className={cx('text-xs leading-relaxed text-slate', className)}>{text}</p>;
}

/** The plan's name: "Pay in full from savings", "Save for 4 months first", "Loan with 20% down"… */
export function useScenarioTitle() {
  const { t } = useI18n();
  return (scenario: AffordScenario) => {
    if (scenario.kind === 'cash') return t('webAffordScenario_cash');
    if (scenario.kind === 'wait') {
      return scenario.wait_months !== null ? t('webAffordScenario_waitMonths', { months: scenario.wait_months }) : t('webAffordScenario_wait');
    }
    const share = /^loan_(\d+)_down$/.exec(scenario.id)?.[1];
    if (share !== undefined) return t('webAffordScenario_loanPct', { pct: share });
    if (scenario.id === 'loan_min_down_payment') return t('webAffordScenario_loan_min_down_payment');
    if (scenario.id === 'loan_your_down_payment') return t('webAffordScenario_loan_your_down_payment');
    return t('webAffordScenario_loan');
  };
}

/** The longest wait Saathi plans for, in months: the `wait_long_months` fact (config/rules/affordability.yaml). */
export function waitLimitMonths(facts: ReadonlyArray<{ key: string; value: unknown }>): number | null {
  const value = facts.find((fact) => fact.key === 'wait_long_months')?.value;
  const months = typeof value === 'number' ? value : typeof value === 'string' ? Number(value) : NaN;
  return Number.isInteger(months) && months > 0 ? months : null;
}

/**
 * Why a plan is not comfortable. For wait_too_long the API leaves out the months it would take and sends its limit
 * as a fact; that limit reads in whole years when it is a whole number of years.
 */
export function useScenarioReason() {
  const { t } = useI18n();
  return (scenario: AffordScenario, waitLimit: number | null) => {
    if (!scenario.reason) return null;
    if (scenario.reason === 'wait_too_long' && waitLimit !== null) {
      return waitLimit % 12 === 0
        ? t('webAffordReasonWaitTooLongYears', { years: waitLimit / 12 })
        : t('webAffordReasonWaitTooLongMonths', { months: waitLimit });
    }
    return t(`webAffordReason_${scenario.reason}`);
  };
}

export const STATUS_TONE = { comfortable: 'green', manageable: 'cyan', high_stress: 'amber', not_possible: 'red' } as const;

/** The top lenders, as the API ranked them: name, rate range, EMI and total-cost range, the page and its date. */
export function CompactQuoteList({ quotes, label }: { quotes: CompactQuote[]; label: string }) {
  const { t, locale } = useI18n();
  const range = useRange();
  const rates = useRateRange();
  if (quotes.length === 0) return null;
  return (
    <ol aria-label={label} className="grid gap-2">
      {quotes.map((quote) => (
        <li key={`${quote.lender_id}-${quote.product}`} className="rounded-tile bg-paper p-3 text-sm">
          <div className="flex flex-wrap items-baseline gap-x-2">
            <span className="tabular text-app-label font-semibold text-slate">{t('webLoansRank', { rank: quote.rank })}</span>
            <b className="min-w-0 flex-1 break-words">{quote.lender_name}</b>
            <LenderLink url={quote.url} name={quote.lender_name} className="text-[13.5px]" />
          </div>
          <p className="text-app-label text-slate">{quote.product}</p>
          <p className="tabular mt-1">
            {rates(quote.rate_min, quote.rate_max)} · {t('webLoansEmiMonth', { range: range(quote.emi_min, quote.emi_max) })}
          </p>
          <p className="tabular text-app-label text-slate">
            {t('webLoansTotalCost', { range: range(quote.total_cost_min, quote.total_cost_max) })} ·{' '}
            {t('webLoansChecked', { date: formatDate(quote.last_verified, locale) })}
          </p>
        </li>
      ))}
    </ol>
  );
}
