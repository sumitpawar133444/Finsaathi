// Shared look for the living profile, the budget and the planner (FinSaathi Coach C6, C7): fact formats, scenario
// descriptions, the "Modelling, not advice" label, what a view still needs, and the goal timeline. Every amount,
// date and change is the server's own (AGENTS rules 1 and 2); here they are only worded and placed on screen.

import { FlaskConical } from 'lucide-react';
import { Link } from 'react-router';

import type { CoachNeed, LocalisedLabel, MoneyFact, PlanGoalResult, ScenarioSpec, ScenarioType, ThirtyDayRun } from '../api/types';
import { StatusPill, cx, dsButton, icSm } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { formatInr, formatMonth, formatPct } from '../lib/format';
import { humanize } from './domain';

export const SCENARIO_TYPES: readonly ScenarioType[] = [
  'category_change',
  'fixed_cost_change',
  'income_change',
  'one_off',
  'contribution_change',
  'pause_subscription',
];

const SPEC_TEXT_KEYS = ['category', 'stream_id', 'goal_id', 'subscription_id', 'label'] as const;
const SPEC_NUMBER_KEYS = ['pct', 'amount', 'delta'] as const;
const SPEC_MONTH_KEYS = ['from_month', 'month'] as const;
const DECIMAL = /^-?\d{1,12}(\.\d{1,2})?$/;
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

/** Only the known fields of a scenario from outside (a link, the chat), each checked; null when it isn't one. */
export function cleanScenario(raw: unknown): ScenarioSpec | null {
  if (typeof raw !== 'object' || raw === null) return null;
  const data = raw as Record<string, unknown>;
  if (!SCENARIO_TYPES.includes(data.type as ScenarioType)) return null;
  const spec: ScenarioSpec = { type: data.type as ScenarioType };
  for (const key of SPEC_TEXT_KEYS) {
    const value = data[key];
    if (typeof value === 'string' && value.trim() && value.length <= 80) spec[key] = value.trim();
  }
  for (const key of SPEC_NUMBER_KEYS) {
    const value = data[key];
    const text = typeof value === 'number' ? String(value) : value;
    if (typeof text === 'string' && DECIMAL.test(text.trim())) spec[key] = text.trim();
  }
  for (const key of SPEC_MONTH_KEYS) {
    const value = data[key];
    if (typeof value === 'string' && MONTH.test(value)) spec[key] = value;
  }
  if (data.direction === 'income' || data.direction === 'expense') spec.direction = data.direction;
  return spec;
}

/** The scenarios in a `?scenarios=` value (JSON), the ones that check out. */
export function scenariosFromQuery(value: string | null): ScenarioSpec[] {
  if (!value) return [];
  try {
    const parsed: unknown = JSON.parse(value);
    return Array.isArray(parsed) ? parsed.map(cleanScenario).filter((spec): spec is ScenarioSpec => spec !== null).slice(0, 20) : [];
  } catch {
    return [];
  }
}

const GOAL_ID = /^[A-Za-z0-9-]{1,64}$/;

/** A goal id from outside (a link, an alert) when it looks like one, else null. */
export function cleanGoalId(raw: unknown): string | null {
  return typeof raw === 'string' && GOAL_ID.test(raw) ? raw : null;
}

/** /app/plan with these scenarios filled in (from the chat's "Open the planner", a nudge or a review). */
export function planHref(scenarios: unknown, allocateTo?: unknown): string {
  const list = Array.isArray(scenarios) ? scenarios.map(cleanScenario).filter((spec): spec is ScenarioSpec => spec !== null) : [];
  if (list.length === 0) return '/app/plan';
  const query = new URLSearchParams({ scenarios: JSON.stringify(list) });
  const goal = cleanGoalId(allocateTo);
  if (goal) query.set('allocate_to', goal);
  return `/app/plan?${query.toString()}`;
}

/** One copy of each fact (a view may list the same figure twice). */
export function uniqueFacts(facts: MoneyFact[]): MoneyFact[] {
  const seen = new Set<string>();
  return facts.filter((fact) => {
    const id = `${fact.key}|${fact.source_ref}`;
    if (seen.has(id)) return false;
    seen.add(id);
    return true;
  });
}

/** "+₹5,000", "-30%": the server's (or the user's) signed text, with "+" written for a rise. */
export function signed(text: string, as: 'inr' | 'pct' | 'plain' = 'inr'): string {
  const shown = as === 'inr' ? formatInr(text) : as === 'pct' ? formatPct(text) : text.replace(/\.0+$/, '');
  return text.startsWith('-') || /^0+(\.0+)?$/.test(text) ? shown : `+${shown}`;
}

/** Whether a 30-day run actually goes short: the server's `short`, else an amount above 0 (never "short by ₹0"). */
export function isShort(shortfall: ThirtyDayRun['shortfall'] | undefined): boolean {
  if (!shortfall) return false;
  if (typeof shortfall.short === 'boolean') return shortfall.short;
  return Number(shortfall.amount) > 0;
}

export function isNegative(amount: string | null | undefined): boolean {
  return typeof amount === 'string' && amount.startsWith('-') && !/^-0+(\.0+)?$/.test(amount);
}

/** Category names: the server's label in the chosen language, else English, else the id made readable. */
export function useCategoryNames(labels: Array<{ category: string; label: LocalisedLabel }>) {
  const { locale } = useI18n();
  const byId = new Map(labels.map((row) => [row.category, row.label]));
  return (id: string | undefined) => {
    if (!id) return '';
    const label = byId.get(id);
    return label?.[locale] ?? label?.en ?? humanize(id);
  };
}

/** A scenario in words: "Food and dining: -30%", "Rent: +₹5,000 a month from Apr 2027". */
export function useScenarioText(names: {
  category: (id: string | undefined) => string;
  goal?: (id: string | undefined) => string;
  subscription?: (id: string | undefined) => string;
}) {
  const { t, locale } = useI18n();
  return (spec: ScenarioSpec): string => {
    const from = spec.from_month ? ` ${t('webCoachPlanFrom', { month: formatMonth(spec.from_month, locale) })}` : '';
    const change = spec.delta
      ? t('webCoachPlanPerMonth', { amount: signed(spec.delta) })
      : spec.pct
        ? signed(spec.pct, 'pct')
        : spec.amount
          ? t('webCoachPlanBecomes', { amount: formatInr(spec.amount) })
          : '';
    switch (spec.type) {
      case 'category_change':
        return t('webCoachPlanDescCategory', { category: names.category(spec.category), change: signed(spec.pct ?? '0', 'pct') }) + from;
      case 'fixed_cost_change':
        return t('webCoachPlanDescFixed', { category: names.category(spec.category ?? spec.stream_id), change }) + from;
      case 'income_change':
        return t('webCoachPlanDescIncome', { change }) + from;
      case 'one_off':
        return t(spec.direction === 'income' ? 'webCoachPlanDescOneOffIn' : 'webCoachPlanDescOneOff', {
          amount: formatInr(spec.amount ?? ''),
          month: formatMonth(spec.month ?? '', locale),
        }) + (spec.label ? ` (${spec.label})` : '');
      case 'contribution_change':
        return t('webCoachPlanDescContribution', { goal: names.goal?.(spec.goal_id) || t('webCoachPlanAGoal'), amount: formatInr(spec.amount ?? '') });
      case 'pause_subscription':
        return t('webCoachPlanDescPause', { name: names.subscription?.(spec.subscription_id) || t('webCoachPlanASubscription') });
      default:
        return humanize(String(spec.type));
    }
  };
}

/** "3 months sooner", "21 months later", "No change", from the server's whole-month change. */
export function useMonthsChange() {
  const { t } = useI18n();
  return (delta: number | null | undefined) =>
    delta === null || delta === undefined
      ? t('webCoachPlanNoDate')
      : delta === 0
        ? t('webCoachPlanNoChange')
        : delta < 0
          ? t('webCoachPlanSooner', { count: -delta })
          : t('webCoachPlanLater', { count: delta });
}

/** AGENTS: planner output is always labelled as modelling, with the server's own disclosure. */
export function ModellingLabel({ disclosure, className }: { disclosure?: LocalisedLabel; className?: string }) {
  const { t, locale } = useI18n();
  const text = disclosure?.[locale] ?? disclosure?.en;
  return (
    <div role="note" aria-label={t('webCoachPlanModelling')} className={cx('flex flex-wrap items-center gap-2 text-app-label text-slate', className)}>
      <StatusPill tone="night" icon={<FlaskConical {...icSm} size={14} />}>
        {t('webCoachPlanModelling')}
      </StatusPill>
      {text && <span className="min-w-0 flex-1">{text}</span>}
    </div>
  );
}

/** The coach disclosure (Coach C10) as the server wrote it, in the user's language: small and muted. */
export function CoachDisclosure({ disclosure, className }: { disclosure?: LocalisedLabel | null; className?: string }) {
  const { t, locale } = useI18n();
  const text = disclosure?.[locale] ?? disclosure?.en;
  if (!text) return null;
  return (
    <p role="note" aria-label={t('webCoachDisclosure')} className={cx('text-app-label text-slate', className)}>
      {text}
    </p>
  );
}

/** Where each `needs` entry leads: a consent, an upload, a goal, or the user's own figure. */
export function NeedsList({ needs, onEnterIncome }: { needs: CoachNeed[]; onEnterIncome?: () => void }) {
  const { t } = useI18n();
  if (needs.length === 0) return null;
  const link = (to: string, label: string) => (
    <Link to={to} className={dsButton('ghost', 'sm')}>
      {label}
    </Link>
  );
  return (
    <ul aria-label={t('webCoachNeedsTitle')} className="grid gap-2">
      {needs.map((need) => (
        <li key={need.key} className="flex flex-wrap items-center gap-3 rounded-panel bg-amber-wash px-4 py-3 text-sm text-amber-ink">
          <span className="min-w-0 flex-1 text-ink">{t(`webCoachNeed_${need.key}`) === `webCoachNeed_${need.key}` ? need.reason : t(`webCoachNeed_${need.key}`)}</span>
          <span className="flex flex-wrap gap-2">
            {need.key === 'account_data' && (
              <>
                {link(`/app/consents${need.needs_consent ? `?template=${need.needs_consent}` : ''}`, t('shLinkAccounts'))}
                {link('/app/statements', t('webCoachAddStatement'))}
              </>
            )}
            {need.key === 'income' &&
              (onEnterIncome ? (
                <button type="button" className={dsButton('ghost', 'sm')} onClick={onEnterIncome}>
                  {t('webCoachProfileEnterIncome')}
                </button>
              ) : (
                link('/app/profile-money', t('webCoachProfileEnterIncome'))
              ))}
            {need.key === 'net_worth' && link(`/app/consents?template=${need.needs_consent ?? 'net_worth'}`, t('webInsightsGiveConsent'))}
            {need.key === 'liabilities' && link('/app/insights?tab=credit', t('webCoachNeedCredit'))}
            {need.key === 'goals' && link('/app/goals?new=1', t('webCoachNeedAddGoal'))}
            {need.key === 'thirty_day' && need.needs_consent && link(`/app/consents?template=${need.needs_consent}`, t('webInsightsGiveConsent'))}
          </span>
        </li>
      ))}
    </ul>
  );
}

function monthNumber(date: string): number {
  const match = /^(\d{4})-(\d{2})/.exec(date);
  return match ? Number(match[1]) * 12 + Number(match[2]) - 1 : NaN;
}

/**
 * Each goal's finish date, baseline against the scenario, on one month axis with its target date. Positions only:
 * the dates are the server's, placed between today and the latest of them.
 */
export function GoalTimeline({ goals, today }: { goals: PlanGoalResult[]; today: string }) {
  const { t, locale } = useI18n();
  const dated = goals.filter((goal) => goal.baseline.expected_completion || goal.scenario.expected_completion);
  if (dated.length === 0) return null;
  const start = monthNumber(today);
  const all = dated.flatMap((goal) => [goal.baseline.expected_completion, goal.scenario.expected_completion, goal.target_date]);
  const end = Math.max(start + 1, ...all.filter((d): d is string => !!d).map(monthNumber).filter((n) => !Number.isNaN(n)));
  const at = (date: string | null) => (date ? `${Math.max(0, Math.min(100, ((monthNumber(date) - start) / (end - start)) * 100))}%` : null);
  return (
    <figure aria-label={t('webCoachPlanTimeline')} className="mt-3">
      <ul className="grid gap-4">
        {dated.map((goal) => {
          const base = at(goal.baseline.expected_completion);
          const next = at(goal.scenario.expected_completion);
          const target = at(goal.target_date);
          return (
            <li key={goal.goal_id} className="grid gap-1">
              <span className="text-sm font-semibold">{goal.name}</span>
              <span aria-hidden className="relative block h-3 rounded-full bg-[#eef2f7]">
                {target && <span className="absolute -top-1 h-5 w-0.5 bg-amber" style={{ left: target }} />}
                {base && <span className="absolute top-0 size-3 -translate-x-1/2 rounded-full border-2 border-slate bg-white" style={{ left: base }} />}
                {next && <span className="absolute top-0 size-3 -translate-x-1/2 rounded-full bg-cyan-ink" style={{ left: next }} />}
              </span>
              <span className="text-app-label text-slate">
                {t('webCoachPlanTimelineRow', {
                  baseline: formatMonth(goal.baseline.expected_completion, locale) || '—',
                  scenario: formatMonth(goal.scenario.expected_completion, locale) || '—',
                  target: formatMonth(goal.target_date, locale) || '—',
                })}
              </span>
            </li>
          );
        })}
      </ul>
      <figcaption className="mt-2 flex flex-wrap gap-4 text-app-label text-slate">
        <span className="flex items-center gap-1.5">
          <span aria-hidden className="size-3 rounded-full border-2 border-slate bg-white" />
          {t('webCoachPlanBaseline')}
        </span>
        <span className="flex items-center gap-1.5">
          <span aria-hidden className="size-3 rounded-full bg-cyan-ink" />
          {t('webCoachPlanScenario')}
        </span>
        <span className="flex items-center gap-1.5">
          <span aria-hidden className="h-3 w-0.5 bg-amber" />
          {t('webCoachPlanTarget')}
        </span>
      </figcaption>
    </figure>
  );
}
