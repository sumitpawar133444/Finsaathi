// /app/reviews and /app/reviews/:month: the monthly review (FinSaathi Coach C9). Every section is the server's own
// composition (core/review/monthly.py) with the facts behind it; this page only places and words them (AGENTS rules
// 1 and 2). "Print / Save as PDF" fetches the printable page with the token and opens it from a Blob URL.

import { useQuery } from '@tanstack/react-query';
import { CalendarCheck, ChevronRight, Printer } from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Link, useParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { LocalisedLabel, MoneyFact, MonthlyReview } from '../../api/types';
import { FactList, humanize, useSourceName } from '../../components/domain';
import { useToast } from '../../components/feedback';
import { ListenButton } from '../../components/ListenButton';
import { planFactFormat, useOwnWords } from '../../components/moneyLook';
import { CoachDisclosure, NeedsList, planHref, signed, uniqueFacts, useMonthsChange } from '../../components/planLook';
import { EmptyState, ErrorState, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { DsButton, Panel, StatusPill, cx, dsButton, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth } from '../../lib/format';

const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;
const STATUS_TONE: Record<string, 'red' | 'green' | 'slate'> = { over: 'red', under: 'green', on_plan: 'slate' };

/** Which facts back which section, by the server's fact keys. */
const SECTION_FACTS = {
  summary: /^(month|income|spending|savings)$/,
  categories: /^(cat_|planned_|month_net_over$)/,
  changes: /^(previous_month$|change_)/,
  subscriptions: /^sub(scriptions)?_/,
  goals: /^goal_/,
  emergency: /^(liquid$|emergency_)/,
  health: /^health_/,
  wins: /^win_/,
  scenario: /^scenario_/,
} as const;

function useLocalised() {
  const { locale } = useI18n();
  return (label: LocalisedLabel | null | undefined, fallback: string) => label?.[locale] ?? label?.en ?? humanize(fallback);
}

/** The months that can be reviewed, newest first. */
export function Reviews() {
  const { t } = useI18n();
  useTitle(t('webCoachNavReview'));
  const localised = useLocalised();
  const reviews = useQuery({ queryKey: ['reviews'], queryFn: api.reviews });
  return (
    <div>
      <PageHeader title={t('webCoachNavReview')} description={t('webCoachMonthlyIntro')} />
      {reviews.isPending ? (
        <SkeletonCards count={2} />
      ) : reviews.isError ? (
        <ErrorState error={reviews.error} onRetry={() => void reviews.refetch()} />
      ) : reviews.data.months.length === 0 ? (
        <div className="grid gap-3">
          <EmptyState icon={<CalendarCheck />} title={t('webCoachMonthlyNone')}>
            {t('webCoachMonthlyNoneBody')}
          </EmptyState>
          <NeedsList needs={reviews.data.needs} />
        </div>
      ) : (
        <ul aria-label={t('webCoachMonthlyMonths')} className="grid gap-2">
          {reviews.data.months.map((row) => (
            <li key={row.month}>
              <Link
                to={`/app/reviews/${row.month}`}
                className="flex items-center gap-3 rounded-panel border border-mist bg-surface px-5 py-4 font-semibold hover:border-cyan-ink hover:bg-cyan-wash"
              >
                <CalendarCheck {...icSm} className="text-cyan-ink" />
                <span className="min-w-0 flex-1">{localised(row.label, row.month)}</span>
                <ChevronRight {...icSm} className="text-slate" />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** One month's review, in the current language. */
export function ReviewMonth() {
  const { t, locale } = useI18n();
  const { month = '' } = useParams();
  const valid = MONTH.test(month);
  const review = useQuery({ queryKey: ['review', month, locale], queryFn: () => api.review(month, locale), enabled: valid });
  const localised = useLocalised();
  const title = review.data ? t('webCoachMonthlyTitle', { month: localised(review.data.label, month) }) : t('webCoachNavReview');
  useTitle(title);

  if (!valid) {
    return (
      <div>
        <PageHeader title={t('webCoachNavReview')} />
        <EmptyState icon={<CalendarCheck />} title={t('webCoachMonthlyNone')} />
      </div>
    );
  }
  if (review.isPending) {
    return (
      <div>
        <PageHeader title={title} />
        <SkeletonCards count={3} />
      </div>
    );
  }
  if (review.isError) {
    return (
      <div>
        <PageHeader title={title} />
        <ErrorState error={review.error} onRetry={() => void review.refetch()} />
        <Link to="/app/reviews" className="mt-4 inline-block font-semibold text-cyan-ink hover:underline">
          {t('webCoachMonthlyAll')}
        </Link>
      </div>
    );
  }
  return <ReviewBody review={review.data} title={title} />;
}

function ReviewBody({ review, title }: { review: MonthlyReview; title: string }) {
  const { t, locale } = useI18n();
  const source = useSourceName();
  const facts = uniqueFacts(review.facts);
  const factsFor = (pattern: RegExp) => facts.filter((fact) => pattern.test(fact.key));
  const narration = review.narration.texts?.[locale] ?? review.narration.text;
  const sources = [...new Set(review.data_source.sources.map(source))].join(', ');
  return (
    <div>
      <PageHeader
        title={title}
        description={t('webCoachMonthlyPeriod', {
          from: formatDate(review.from, locale),
          to: formatDate(review.to, locale),
          sources: sources || '—',
        })}
        actions={<PrintButton month={review.month} />}
      />
      <div className="grid gap-5">
        <Panel aria-label={t('webCoachMonthlyInShort')} title={t('webCoachMonthlyInShort')} action={<ListenButton text={narration} />}>
          <p className="mt-2 text-app-body leading-[1.6]">{narration}</p>
          <CoachDisclosure disclosure={review.disclosure} className="mt-3" />
        </Panel>

        <Summary review={review} facts={factsFor(SECTION_FACTS.summary)} />
        <Categories review={review} facts={factsFor(SECTION_FACTS.categories)} />
        <Changes review={review} facts={factsFor(SECTION_FACTS.changes)} />
        <Subscriptions review={review} facts={factsFor(SECTION_FACTS.subscriptions)} />
        <Goals review={review} facts={factsFor(SECTION_FACTS.goals)} />
        <div className="grid grid-cols-2 gap-5 max-tabs:grid-cols-1">
          <EmergencyFund review={review} facts={factsFor(SECTION_FACTS.emergency)} />
          <Health review={review} facts={factsFor(SECTION_FACTS.health)} />
        </div>
        <Wins review={review} facts={factsFor(SECTION_FACTS.wins)} />
        <Scenario review={review} facts={factsFor(SECTION_FACTS.scenario)} />

        <footer className="grid gap-1">
          <p className="text-app-label text-slate">
            {t('webCoachRulesNote', { source: review.rules.source, date: formatDate(review.rules.last_verified, locale) })}
          </p>
          <Link to="/app/reviews" className="mt-2 font-semibold text-cyan-ink hover:underline">
            {t('webCoachMonthlyAll')}
          </Link>
        </footer>
      </div>
    </div>
  );
}

/** Opens the printable review (fetched with the bearer token) from a Blob URL in a new window. */
function PrintButton({ month }: { month: string }) {
  const { t, locale } = useI18n();
  const notify = useToast();
  const [busy, setBusy] = useState(false);

  async function print() {
    // Opened before the request, while the click still counts as the user's, so pop-up blockers allow it.
    const win = window.open('', '_blank');
    if (!win) {
      notify(t('webCoachMonthlyPopupBlocked'), 'bad');
      return;
    }
    win.opener = null;
    setBusy(true);
    try {
      const page = await api.reviewPrint(month, locale);
      const html = page.type.includes('html') ? page : new Blob([await page.text()], { type: 'text/html' });
      const url = URL.createObjectURL(html);
      win.location.replace(url);
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (failure) {
      win.close();
      notify(errorMessage(failure, t('errorGeneric')), 'bad');
    } finally {
      setBusy(false);
    }
  }

  return (
    <DsButton variant="ghost" size="sm" icon={<Printer {...icSm} />} disabled={busy} aria-busy={busy} onClick={() => void print()}>
      {t('webCoachMonthlyPrint')}
    </DsButton>
  );
}

// --- sections -----------------------------------------------------------------------------------------------------

function Section({ title, subtitle, facts, children }: { title: string; subtitle?: string; facts: MoneyFact[]; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <Panel aria-label={title} title={title} subtitle={subtitle}>
      <div className="mt-3">{children}</div>
      {facts.length > 0 && (
        <details className="mt-3 border-t border-mist pt-2 text-sm">
          <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webInsightsSources', { count: facts.length })}</summary>
          <FactList facts={facts} format={planFactFormat} />
        </details>
      )}
    </Panel>
  );
}

function Figure({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="min-w-0 rounded-tile bg-paper p-3">
      <dt className="text-app-label text-slate">{label}</dt>
      <dd className="tabular font-display text-[22px] font-bold wdth-80">{value}</dd>
      {note && <dd className="text-app-label text-slate">{note}</dd>}
    </div>
  );
}

function Summary({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const s = review.summary;
  return (
    <Section title={t('webCoachMonthlySummary')} facts={facts}>
      <dl className="grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3">
        <Figure label={t('webCoachMonthlyIncome')} value={formatInr(s.income)} />
        <Figure label={t('webCoachMonthlySpending')} value={formatInr(s.spending)} />
        <Figure label={t('webCoachMonthlyKept')} value={formatInr(s.savings)} note={t('webCoachMonthlyTransactions', { count: s.transactions })} />
      </dl>
    </Section>
  );
}

function Categories({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const localised = useLocalised();
  const words = useOwnWords();
  return (
    <Section title={t('webCoachMonthlyCategories')} subtitle={t('webCoachMonthlyCategoriesSub')} facts={facts}>
      {review.categories.length === 0 ? (
        <p className="text-sm text-slate">{t('webCoachMonthlyNoSpending')}</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <caption className="sr-only">{t('webCoachMonthlyCategories')}</caption>
            <thead className="text-app-label text-slate">
              <tr>
                <th scope="col" className="py-2 font-semibold">{t('webCoachMonthlyCategory')}</th>
                <th scope="col" className="py-2 text-right font-semibold">{t('webCoachMonthlySpent')}</th>
                <th scope="col" className="py-2 text-right font-semibold">{t('webCoachMonthlyPlan')}</th>
                <th scope="col" className="py-2 text-right font-semibold">{t('webCoachMonthlyDifference')}</th>
                <th scope="col" className="py-2 text-right font-semibold">
                  <span className="sr-only">{t('webCoachMonthlyStatus')}</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mist">
              {review.categories.map((row) => (
                <tr key={row.category}>
                  <th scope="row" className="py-2 pr-3 font-semibold">{localised(row.label, row.category)}</th>
                  <td className="tabular py-2 text-right">{formatInr(row.spent)}</td>
                  <td className="tabular py-2 text-right">{row.plan ? formatInr(row.plan) : '—'}</td>
                  <td className={cx('tabular py-2 text-right', row.status === 'over' && 'text-red-ink')}>{row.difference ? signed(row.difference) : '—'}</td>
                  <td className="py-2 text-right">
                    <StatusPill tone={STATUS_TONE[row.status] ?? 'slate'} className="h-6 px-2 text-[11.5px]">
                      {words(`webCoachMonthlyStatus_${row.status}`, humanize(row.status))}
                    </StatusPill>
                  </td>
                </tr>
              ))}
            </tbody>
            <tfoot className="border-t-2 border-mist font-semibold">
              <tr>
                <th scope="row" className="py-2 pr-3">{t('webCoachMonthlyPlannedTotal')}</th>
                <td className="tabular py-2 text-right">{formatInr(review.planned.spent)}</td>
                <td className="tabular py-2 text-right">{formatInr(review.planned.plan)}</td>
                <td colSpan={2} />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </Section>
  );
}

function Changes({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t, locale } = useI18n();
  const localised = useLocalised();
  const { previous_month: previous, items } = review.changes;
  return (
    <Section
      title={t('webCoachMonthlyChanges')}
      subtitle={previous ? t('webCoachMonthlyChangesSub', { month: formatMonth(previous, locale) }) : undefined}
      facts={facts}
    >
      {items.length === 0 ? (
        <p className="text-sm text-slate">{t('webCoachMonthlyNoChanges')}</p>
      ) : (
        <ul className="text-sm">
          {items.map((item) => (
            <li key={item.category} className="flex flex-wrap items-center justify-between gap-2 border-b border-mist py-2 last:border-b-0">
              <span className="min-w-0 flex-1 font-semibold">{localised(item.label, item.category)}</span>
              <span className="tabular whitespace-nowrap text-slate">
                {formatInr(item.then)} → {formatInr(item.now)}
              </span>
              <StatusPill tone={item.direction === 'up' ? 'amber' : 'green'} className="h-6 px-2 text-[11.5px]">
                {signed(item.delta)}
              </StatusPill>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function Subscriptions({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const words = useOwnWords();
  const subs = review.subscriptions;
  const cadence = (value: string) => words(`webCoachCadence_${value}`, humanize(value));
  return (
    <Section title={t('webCoachMonthlySubs')} facts={facts}>
      {!subs.has_data ? (
        <p className="text-sm text-slate">{t('webCoachMonthlySubsNone')}</p>
      ) : (
        <>
          <p className="text-sm">
            {t('webCoachMonthlySubsCounts', { added: subs.added.length, changed: subs.price_changed.length, unused: subs.unused.length })}
          </p>
          <ul className="mt-2 text-sm">
            {subs.added.map((sub) => (
              <li key={`added-${sub.id}`} className="border-b border-mist py-2 last:border-b-0">
                {t('webCoachMonthlySubAdded', { merchant: sub.merchant, amount: t('webCoachSubsAmount', { amount: formatInr(sub.amount), cadence: cadence(sub.cadence) }) })}
              </li>
            ))}
            {subs.price_changed.map((sub) => (
              <li key={`changed-${sub.id}`} className="border-b border-mist py-2 last:border-b-0">
                {sub.price_change
                  ? t('webCoachMonthlySubPrice', {
                      merchant: sub.merchant,
                      from: formatInr(sub.price_change.from),
                      to: formatInr(sub.price_change.to),
                      extra: signed(sub.price_change.extra),
                    })
                  : sub.merchant}
              </li>
            ))}
            {subs.unused.map((sub) => (
              <li key={`unused-${sub.id}`} className="border-b border-mist py-2 last:border-b-0">
                {t('webCoachMonthlySubUnused', { merchant: sub.merchant, yearly: formatInr(sub.yearly_cost ?? sub.amount) })}
              </li>
            ))}
          </ul>
          <Link to="/app/subscriptions" className="mt-2 inline-block text-app-label font-semibold text-cyan-ink hover:underline">
            {t('webCoachSeeSubscriptions')}
          </Link>
        </>
      )}
    </Section>
  );
}

function Goals({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t, locale } = useI18n();
  const monthsChange = useMonthsChange();
  return (
    <Section title={t('webCoachMonthlyGoals')} facts={facts}>
      {review.goals.length === 0 ? (
        <p className="text-sm text-slate">{t('webCoachMonthlyNoGoals')}</p>
      ) : (
        <ul className="text-sm">
          {review.goals.map((goal) => (
            <li key={goal.id} className="grid gap-1 border-b border-mist py-2.5 last:border-b-0">
              <div className="flex flex-wrap items-center gap-2">
                <b className="min-w-0 flex-1">{goal.name}</b>
                <span className="tabular font-semibold">{t('webGoalsProgress', { pct: goal.progress_pct })}</span>
                {goal.on_track !== null && (
                  <StatusPill tone={goal.on_track ? 'green' : 'amber'} className="h-6 px-2 text-[11.5px]">
                    {goal.on_track ? t('webCoachMonthlyOnTrack') : t('webCoachMonthlyBehind')}
                  </StatusPill>
                )}
              </div>
              <span className="text-app-label text-slate">
                {[
                  goal.expected_completion && t('webCoachMonthlyGoalExpected', { date: formatMonth(goal.expected_completion, locale) }),
                  goal.target_date && t('webCoachPlanBy', { date: formatMonth(goal.target_date, locale) }),
                  t('webCoachMonthlyGoalMoved', { change: monthsChange(goal.month_delta_months) }),
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function plain(value: string): string {
  return value.replace(/\.0+$/, '');
}

function EmergencyFund({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const fund = review.emergency_fund;
  return (
    <Section title={t('webCoachMonthlyFund')} facts={facts}>
      {fund?.months ? (
        <>
          <p className="tabular font-display text-[28px] font-bold wdth-80">{t('webCoachMonthlyFundMonths', { months: plain(fund.months) })}</p>
          {fund.target_months && <p className="text-sm text-slate">{t('webCoachMonthlyFundTarget', { months: plain(fund.target_months) })}</p>}
        </>
      ) : (
        <p className="text-sm text-slate">{t('webCoachMonthlyFundNone')}</p>
      )}
    </Section>
  );
}

function Health({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const health = review.health;
  return (
    <Section title={t('webCoachMonthlyHealth')} facts={facts}>
      {health ? (
        <>
          <p className="tabular font-display text-[28px] font-bold wdth-80">{t('webInsightsScoreOf', { score: health.score, max: health.max })}</p>
          {health.change !== null && (
            <p className="text-sm text-slate">
              {health.change === 0 ? t('webCoachMonthlyHealthSame') : t('webCoachMonthlyHealthChange', { change: signed(String(health.change), 'plain') })}
            </p>
          )}
        </>
      ) : (
        <p className="text-sm text-slate">{t('webCoachMonthlyHealthNone')}</p>
      )}
    </Section>
  );
}

function Wins({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t } = useI18n();
  const localised = useLocalised();
  return (
    <Section title={t('webCoachMonthlyWins')} facts={facts}>
      {review.wins.length === 0 ? (
        <p className="text-sm text-slate">{t('webCoachMonthlyNoWins')}</p>
      ) : (
        <ul className="text-sm">
          {review.wins.map((win) => (
            <li key={win.category} className="border-b border-mist py-2 last:border-b-0">
              {t('webCoachMonthlyWin', { category: localised(win.label, win.category), amount: formatInr(win.under) })}
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function Scenario({ review, facts }: { review: MonthlyReview; facts: MoneyFact[] }) {
  const { t, locale } = useI18n();
  const monthsChange = useMonthsChange();
  const scenario = review.suggested_scenario;
  return (
    <Section title={t('webCoachMonthlyScenario')} facts={facts}>
      {!scenario ? (
        <p className="text-sm text-slate">{t('webCoachMonthlyNoScenario')}</p>
      ) : (
        <>
          <p className="font-semibold">{scenario.labels[locale] ?? scenario.label}</p>
          <p className="text-sm text-slate">{t('webCoachMonthlyScenarioSaving', { amount: formatInr(scenario.saving) })}</p>
          {scenario.goals.length > 0 && (
            <ul className="mt-2 text-sm">
              {scenario.goals.map((goal) => (
                <li key={goal.goal_id} className="flex flex-wrap items-center justify-between gap-2 border-b border-mist py-2 last:border-b-0">
                  <span className="min-w-0 flex-1 font-semibold">{goal.name}</span>
                  <span className="tabular whitespace-nowrap text-slate">
                    {formatMonth(goal.baseline_completion, locale) || '—'} → {formatMonth(goal.scenario_completion, locale) || '—'}
                  </span>
                  <StatusPill tone={goal.delta_months === null || goal.delta_months === 0 ? 'slate' : goal.delta_months < 0 ? 'green' : 'amber'} className="h-6 px-2 text-[11.5px]">
                    {monthsChange(goal.delta_months)}
                  </StatusPill>
                </li>
              ))}
            </ul>
          )}
          <Link to={planHref(scenario.params?.scenarios ?? scenario.scenarios, scenario.params?.allocate_to)} className={dsButton('ink', 'sm', 'mt-3')}>
            {t('webCoachNudgeTryIt')}
          </Link>
        </>
      )}
    </Section>
  );
}
