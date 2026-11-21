// Shared pieces of Insights and the money picture (M12): fact formats, the consent prompt, the health ring and the
// credit gauge. Every figure is the API's own string or number (AGENTS rule 1); positions on screen are the only
// thing worked out here.

import { KeyRound } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router';

import type { HealthScore, InsightTip, MoneyFact, RecurringPayment, WhatIfFix } from '../api/types';
import { IconTile, Panel, ReadinessRing, cx, dsButton, icSm } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth, formatPct, formatShare } from '../lib/format';
import { FactList, type FactFormat } from './domain';

export type InsightsTab = 'spending' | 'net-worth' | 'credit' | 'what-if';
export const INSIGHTS_TABS: readonly InsightsTab[] = ['spending', 'net-worth', 'credit', 'what-if'];

/** /app/insights on a tab, with its own params (month, salary_delay_days, skip). */
export function insightsHref(tab: InsightsTab, params: Record<string, string | number | null | undefined> = {}): string {
  const query = new URLSearchParams({ tab });
  for (const [key, value] of Object.entries(params)) {
    if (value !== null && value !== undefined && value !== '') query.set(key, String(value));
  }
  return `/app/insights?${query.toString()}`;
}

/**
 * Facts of the M12 views (core/insights, core/credit): shares are fractions, published rates are % a year, credit
 * points, months and day counts are plain numbers; other decimal strings are rupees.
 */
export const moneyFactFormat: FactFormat = (fact) => {
  const value = fact.value;
  if (typeof value !== 'string') return undefined;
  if (/rate_(min|max)$|rate_pct$/.test(fact.key)) return formatPct(value);
  if (/(savings_rate|spending_change|emi_to_income|utilisation|ratio|tip_min_change)$/.test(fact.key)) return formatShare(value);
  if (/(^|_)factor_|months$|_days$|points$/.test(fact.key)) return value.replace(/\.0+$/, '');
  if (/^-?\d+(\.\d+)?$/.test(value)) return formatInr(value);
  return undefined;
};

/**
 * Facts of the living profile, budget and planner (Coach C6, C7): percents and caps in %, months as plain numbers,
 * other decimal strings as rupees.
 */
export const planFactFormat: FactFormat = (fact) => {
  const value = fact.value;
  if (typeof value !== 'string') return undefined;
  if (/(_pct|_cap)$/.test(fact.key)) return formatPct(value);
  if (/months(_now|_end)?$/.test(fact.key)) return value.replace(/\.0+$/, '');
  return moneyFactFormat(fact);
};

/** A server string the website has its own words for, else the server's (English) text. */
export function useOwnWords() {
  const { t } = useI18n();
  return (key: string, fallback: string) => {
    const text = t(key);
    return text === key ? fallback : text;
  };
}

/** "+14%", "-5%", "0%" from the API's whole-number change. */
export function signedPct(pct: number): string {
  return pct > 0 ? `+${pct}%` : `${pct}%`;
}

/** "+₹12,000", "-₹500" from the API's decimal-string change. */
export function signedInr(amount: string): string {
  return amount.startsWith('-') || /^0+(\.0+)?$/.test(amount) ? formatInr(amount) : `+${formatInr(amount)}`;
}

function text(data: Record<string, unknown> | undefined, key: string): string {
  const value = data?.[key];
  return typeof value === 'string' || typeof value === 'number' ? String(value) : '';
}

/**
 * A "Saathi noticed" tip in the user's language, built from its data (core/signals/insights.py); the API's English
 * title and detail when the data isn't there (the chat card leaves it out).
 */
export function useTipText() {
  const { t, locale } = useI18n();
  return (tip: InsightTip, month?: string): { title: string; detail: string } => {
    const d = tip.data;
    const s = (key: string) => text(d, key);
    if (d) {
      switch (tip.kind) {
        case 'spending_change':
          if (!month) break;
          return {
            title: t(d.direction === 'down' ? 'webInsightsTipSpendingDown' : 'webInsightsTipSpendingUp', {
              pct: s('change_pct'),
              month: formatMonth(month, locale),
            }),
            detail: t('webInsightsTipSpendingDetail', { spending: formatInr(s('spending')), previous: formatInr(s('previous_spending')) }),
          };
        case 'emi_due':
          return {
            title: t('webInsightsTipEmiDue', { amount: formatInr(s('amount')), lender: s('lender'), days: Number(d.days_away) }),
            detail: t('webInsightsTipDueOn', { date: formatDate(s('due_date'), locale) }),
          };
        case 'shortfall':
          return {
            title: t('webInsightsTipShortfall', { amount: formatInr(s('shortfall')), date: formatDate(s('due_date'), locale) }),
            detail: t('webInsightsTipShortfallDetail', { balance: formatInr(s('projected_balance')), emi: formatInr(s('emi_amount')) }),
          };
        case 'emergency_fund': {
          const goal = s('goal_target') ? ` ${t('webInsightsTipFundGoal', { target: formatInr(s('goal_target')), saved: formatInr(s('goal_saved')) })}` : '';
          return {
            title: t('webInsightsTipFund', { months: s('months') }),
            detail:
              t('webInsightsTipFundDetail', {
                min: s('min_months'),
                max: s('guideline_months'),
                liquid: formatInr(s('liquid')),
                average: formatInr(s('average_spending')),
              }) + goal,
          };
        }
        case 'policy_renewal':
          return {
            title: t('webInsightsTipRenewal', { insurer: s('insurer'), days: Number(d.days_away) }),
            detail: t('webInsightsTipRenewalDetail', { date: formatDate(s('renewal_date'), locale) }),
          };
      }
    }
    return { title: tip.title, detail: tip.detail };
  };
}

/** "No extra cost", "Costs ₹1,633" or "Cost not known: ask the lender", from the API's cost. */
export function useCostText() {
  const { t } = useI18n();
  return (cost: string | null, known: boolean) => {
    if (!known || cost === null) return t('webWhatIfCostUnknown');
    return /^0+(\.0+)?$/.test(cost) ? t('webWhatIfFree') : t('webWhatIfCost', { amount: formatInr(cost) });
  };
}

/**
 * A what-if fix in the user's language, from its data (core/signals/what_if.py) and the bill it moves (`recurring`);
 * the API's English text when they aren't there (the chat card carries only the title).
 */
export function useFixText() {
  const { t, locale } = useI18n();
  return (fix: WhatIfFix, recurring: RecurringPayment[] = []): { title: string; detail: string | undefined } => {
    const d = fix.data;
    const s = (key: string) => text(d, key);
    const day = (key: string) => formatDate(s(key), locale);
    const bill = recurring.find((row) => fix.id.startsWith(`${fix.kind}:${row.id}:`));
    switch (fix.kind) {
      case 'use_savings':
        return {
          title: t('webWhatIfFixSavings', { amount: formatInr(fix.relief) }),
          detail: d ? t('webWhatIfFixSavingsDetail', { buffer: formatInr(s('buffer')) }) : undefined,
        };
      case 'shift_emi':
        return {
          title: t('webWhatIfFixShiftEmi', { amount: formatInr(fix.relief) }),
          detail: d ? t('webWhatIfFixShiftEmiDetail', { lender: s('lender'), due: day('due_date'), date: day('moved_to') }) : undefined,
        };
      case 'defer_bill':
        if (!bill) break;
        return {
          title: t('webWhatIfFixDefer', { name: bill.label, amount: formatInr(fix.relief) }),
          detail: d ? t('webWhatIfFixDeferDetail', { due: day('due_date'), date: day('moved_to') }) : undefined,
        };
      case 'bridge_loan':
        if (!fix.lender) break;
        return {
          title: t('webWhatIfFixLoan', { amount: formatInr(fix.lender.principal), lender: fix.lender.lender_name }),
          detail: t('webWhatIfFixLoanDetail', {
            product: fix.lender.product,
            months: fix.lender.tenure_months,
            emi: formatInr(fix.lender.emi_max ?? ''),
          }),
        };
    }
    return { title: fix.title, detail: fix.detail };
  };
}

/** Nothing was read: the feature needs its own consent first (AGENTS rule 4). */
export function NeedsConsentCard({
  title,
  body,
  template,
  action,
}: {
  title: string;
  body: ReactNode;
  /** The AA template to give, opened on /app/consents. */
  template?: string;
  /** Instead of the consents link (the credit report's consent is given here). */
  action?: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <Panel aria-label={title} className="flex items-start gap-4 max-narrow:flex-col">
      <IconTile tone="amber">
        <KeyRound {...icSm} />
      </IconTile>
      <div className="min-w-0 flex-1">
        <h2 className="text-panel-title font-[650]">{title}</h2>
        <div className="mt-1 text-sm text-slate">{body}</div>
        <div className="mt-3">
          {action ??
            (template && (
              <Link to={`/app/consents?template=${template}`} className={dsButton('ink', 'sm')}>
                {t('webInsightsGiveConsent')}
              </Link>
            ))}
        </div>
      </div>
    </Panel>
  );
}

const HEALTH_TONE: Record<string, 'green' | 'amber' | 'red'> = { healthy: 'green', fair: 'amber', needs_attention: 'red' };

export function useHealthBand() {
  const words = useOwnWords();
  return (health: Pick<HealthScore, 'band' | 'label'>) => words(`webInsightsBand_${health.band}`, health.label);
}

/** The financial health score out of 100, coloured by the API's band. */
export function HealthRing({ health, size = 110 }: { health: HealthScore; size?: number }) {
  const { t } = useI18n();
  const band = useHealthBand();
  return (
    <ReadinessRing
      score={health.score}
      size={size}
      tone={HEALTH_TONE[health.band] ?? 'amber'}
      label={t('webInsightsHealthScoreOf', { score: health.score, max: health.max, band: band(health) })}
    />
  );
}

const CREDIT_COLOUR: Record<string, string> = {
  excellent: 'var(--color-green)',
  good: 'var(--color-green)',
  fair: 'var(--color-amber)',
  needs_work: 'var(--color-amber)',
  poor: 'var(--color-red)',
};

export function useCreditBand() {
  const words = useOwnWords();
  return (band: string | null, label: string | null) => (band ? words(`webCreditBand_${band}`, label ?? band) : '');
}

/** Saathi's estimate on its 300-900 scale, as a half-circle meter. */
export function CreditGauge({
  score,
  band,
  bandLabel,
  scale,
  size = 220,
}: {
  score: number;
  band: string | null;
  bandLabel: string | null;
  scale: { min: number; max: number };
  size?: number;
}) {
  const { t } = useI18n();
  const bandName = useCreditBand();
  const named = bandName(band, bandLabel);
  const share = Math.max(0, Math.min(1, (score - scale.min) / Math.max(1, scale.max - scale.min)));
  const r = 80;
  const arc = Math.PI * r;
  return (
    <div
      role="meter"
      aria-valuemin={scale.min}
      aria-valuemax={scale.max}
      aria-valuenow={score}
      aria-valuetext={t('webCreditGaugeText', { score, min: scale.min, max: scale.max, band: named })}
      aria-label={t('webCreditGaugeLabel')}
      className="relative shrink-0"
      style={{ width: size }}
    >
      <svg viewBox="0 0 200 112" width={size} aria-hidden>
        <path d="M20 100 A80 80 0 0 1 180 100" fill="none" stroke="#eef2f7" strokeWidth="14" strokeLinecap="round" />
        <path
          d="M20 100 A80 80 0 0 1 180 100"
          fill="none"
          stroke={CREDIT_COLOUR[band ?? ''] ?? 'var(--color-cyan-ink)'}
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={`${share * arc} ${arc}`}
        />
        <text x="20" y="111" fontSize="10" textAnchor="middle" fill="var(--color-slate)">
          {scale.min}
        </text>
        <text x="180" y="111" fontSize="10" textAnchor="middle" fill="var(--color-slate)">
          {scale.max}
        </text>
      </svg>
      <div aria-hidden className="absolute inset-x-0 bottom-1 text-center">
        <b className={cx('tabular block font-display leading-none font-bold wdth-80')} style={{ fontSize: Math.round(size * 0.2) }}>
          {score}
        </b>
        <span className="text-app-label font-semibold text-slate">{named}</span>
      </div>
    </div>
  );
}

/** One headline figure: a label, the API's value already formatted, and an optional note under it. */
export function Kpi({ label, value, note, tone }: { label: string; value: string; note?: ReactNode; tone?: 'red' | 'green' }) {
  return (
    <div className="min-w-0 rounded-tile bg-paper p-3">
      <dt className="text-app-label text-slate">{label}</dt>
      <dd className={cx('tabular font-display text-[22px] font-bold wdth-80', tone === 'red' && 'text-red-ink', tone === 'green' && 'text-green-ink')}>
        {value}
      </dd>
      {note && <dd className="text-app-label break-words text-slate">{note}</dd>}
    </div>
  );
}

/** Every figure of a view with its source (AGENTS rule 2), folded away under the view. */
export function MoneySources({ facts, note }: { facts: MoneyFact[]; note?: ReactNode }) {
  const { t } = useI18n();
  if (facts.length === 0 && !note) return null;
  return (
    <details className="rounded-panel border border-mist bg-surface px-5 py-3 text-sm">
      <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webInsightsSources', { count: facts.length })}</summary>
      {note && <p className="mt-1 text-slate">{note}</p>}
      <FactList facts={facts} format={moneyFactFormat} />
    </details>
  );
}

/** A thin bar for a share of the largest figure; decorative, the figure is written next to it. */
export function ShareBar({ share, tone = 'cyan' }: { share: number; tone?: 'cyan' | 'amber' | 'green' }) {
  const colour = { cyan: 'bg-cyan-ink', amber: 'bg-amber', green: 'bg-green' }[tone];
  return (
    <span aria-hidden className="block h-2 overflow-hidden rounded-full bg-[#eef2f7]">
      <span className={cx('block h-full rounded-full', colour)} style={{ width: `${Math.max(2, Math.min(100, share * 100))}%` }} />
    </span>
  );
}
