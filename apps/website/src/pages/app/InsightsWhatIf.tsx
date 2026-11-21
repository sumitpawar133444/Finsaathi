// The What if tab of /app/insights (M12): the next 30 days if the salary comes late or a bill is skipped, from data
// under the `what_if` consent only (AGENTS rule 4). The projection, the first shortfall, the fixes ranked by cost and
// the cheapest plans are the API's (core/signals/what_if.py); nothing here adds up money (AGENTS rule 1).
// ?salary_delay_days=10&skip=<id>,<id> sets the scenario (the chat's "Open the what-if").

import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { CircleAlert, CircleCheck } from 'lucide-react';
import { useEffect, useId, useState } from 'react';
import { Link, useSearchParams } from 'react-router';

import { api, isNeedsConsent } from '../../api/endpoints';
import type { WhatIf, WhatIfFix, WhatIfPlan } from '../../api/types';
import { BalanceChart, useShortDay, type ChartMarker } from '../../components/BalanceChart';
import { LenderLink, loansHref } from '../../components/loanLook';
import { Kpi, MoneySources, NeedsConsentCard, useCostText, useFixText, useOwnWords } from '../../components/moneyLook';
import { ErrorState, SkeletonCards } from '../../components/ui';
import { Panel, StatusPill, cx } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

export const MAX_DELAY = 20;
/** Wait for the slider to settle before asking the API again. */
const SETTLE_MS = 300;

function delayFrom(params: URLSearchParams): number {
  const value = params.get('salary_delay_days') ?? '';
  return /^\d{1,2}$/.test(value) ? Math.min(MAX_DELAY, Number(value)) : 0;
}

function skipFrom(params: URLSearchParams): string[] {
  return (params.get('skip') ?? '').split(',').filter(Boolean);
}

export function WhatIfTab() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const delay = delayFrom(params);
  const skip = skipFrom(params);
  const [shown, setShown] = useState(delay);
  const sliderId = useId();

  useEffect(() => setShown(delay), [delay]);
  useEffect(() => {
    if (shown === delay) return;
    const timer = setTimeout(() => update({ salary_delay_days: String(shown) }), SETTLE_MS);
    return () => clearTimeout(timer);
  }, [shown]);

  function update(changes: Record<string, string>) {
    setParams(
      (current) => {
        const search = new URLSearchParams(current);
        for (const [key, value] of Object.entries(changes)) {
          if (value) search.set(key, value);
          else search.delete(key);
        }
        return search;
      },
      { replace: true },
    );
  }

  const whatIf = useQuery({
    queryKey: ['what-if', delay, skip.join(',')],
    queryFn: () => api.whatIf({ salary_delay_days: delay, skip }),
    placeholderData: keepPreviousData,
  });

  if (whatIf.data && isNeedsConsent(whatIf.data)) {
    return <NeedsConsentCard title={t('webWhatIfConsentTitle')} body={t('webWhatIfConsentBody')} template={whatIf.data.needs_consent} />;
  }
  const data = whatIf.data && !isNeedsConsent(whatIf.data) ? whatIf.data : null;
  const bills = data ? data.recurring.filter((row) => row.kind !== 'salary' && row.id !== data.salary?.id) : [];

  function toggle(id: string, on: boolean) {
    const next = on ? [...skip, id] : skip.filter((value) => value !== id);
    update({ skip: next.join(',') });
  }

  return (
    <div className="grid gap-5">
      <Panel title={t('webWhatIfTitle')} subtitle={t('webWhatIfIntro')}>
        <div className="mt-4">
          <label htmlFor={sliderId} className="flex items-baseline justify-between gap-3 text-sm font-semibold">
            {t('webWhatIfDelay')}
            <output htmlFor={sliderId} className="tabular text-lg">
              {t('webWhatIfDays', { days: shown })}
            </output>
          </label>
          <input
            id={sliderId}
            type="range"
            min={0}
            max={MAX_DELAY}
            step={1}
            value={shown}
            aria-valuetext={t('webWhatIfDays', { days: shown })}
            onChange={(event) => setShown(Number(event.target.value))}
            className="mt-2 w-full accent-[var(--color-cyan-ink)]"
          />
          <div aria-hidden className="tabular flex justify-between text-app-label text-slate">
            <span>0</span>
            <span>{MAX_DELAY}</span>
          </div>
        </div>
        {bills.length > 0 && (
          <fieldset className="mt-5 border-t border-mist pt-4">
            <legend className="pt-4 text-sm font-semibold">{t('webWhatIfSkip')}</legend>
            <p className="mb-2 text-app-label text-slate">{t('webWhatIfSkipHint')}</p>
            <ul className="grid gap-1 sm:grid-cols-2">
              {bills.map((bill) => (
                <li key={bill.id}>
                  <label className="flex cursor-pointer items-start gap-2.5 rounded-tile px-2 py-2 text-sm hover:bg-paper">
                    <input type="checkbox" className="mt-1 size-4" checked={skip.includes(bill.id)} onChange={(event) => toggle(bill.id, event.target.checked)} />
                    <span className="min-w-0 flex-1">
                      <b className="block break-words">{bill.label}</b>
                      <span className="tabular text-app-label text-slate">
                        {formatInr(bill.amount)} · {t('webWhatIfUsualDay', { day: bill.usual_day })}
                        {bill.flexible && ` · ${t('webWhatIfFlexible')}`}
                      </span>
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          </fieldset>
        )}
      </Panel>

      {whatIf.isPending ? (
        <SkeletonCards count={2} />
      ) : whatIf.isError ? (
        <ErrorState error={whatIf.error} onRetry={() => void whatIf.refetch()} />
      ) : (
        data && <WhatIfResult data={data} busy={whatIf.isFetching} />
      )}
    </div>
  );
}

function isShort(shortfall: WhatIf['shortfall']): shortfall is NonNullable<WhatIf['shortfall']> & { first_date: string } {
  return !!shortfall?.first_date;
}

function WhatIfResult({ data, busy }: { data: WhatIf; busy: boolean }) {
  const { t, locale } = useI18n();
  const day = (date: string | null | undefined) => formatDate(date, locale);
  const short = data.shortfall;
  const before = data.without_what_if;
  return (
    <div aria-busy={busy || undefined} className={cx('grid gap-5 transition-opacity', busy && 'opacity-60')}>
      <section
        aria-live="polite"
        className={cx('flex items-start gap-3 rounded-panel p-5', isShort(short) ? 'bg-amber-wash text-amber-ink' : 'bg-green-wash text-green-ink')}
      >
        {isShort(short) ? <CircleAlert className="mt-1 size-6 shrink-0" aria-hidden /> : <CircleCheck className="mt-1 size-6 shrink-0" aria-hidden />}
        <div className="min-w-0 flex-1 text-ink">
          <h2 className="font-display text-[22px] leading-tight font-[650] wdth-86">
            {isShort(short)
              ? t('webWhatIfShortHeadline', { amount: formatInr(short.first_amount), date: day(short.first_date) })
              : t('webWhatIfOkHeadline', { days: data.horizon_days })}
          </h2>
          {isShort(short) && short.lowest_date && (
            <p className="mt-1">{t('webWhatIfDeepest', { amount: formatInr(short.amount), date: day(short.lowest_date) })}</p>
          )}
          {data.salary && (
            <p className="mt-1 text-sm">
              {data.scenario.salary_delay_days > 0
                ? t('webWhatIfPayday', { date: day(data.salary.expected_date), usual: day(data.salary.usual_date) })
                : t('webWhatIfPaydayOnTime', { date: day(data.salary.expected_date) })}
            </p>
          )}
          {(data.scenario.salary_delay_days > 0 || data.scenario.skip.length > 0) && before && (
            <p className="mt-1 text-sm text-slate">
              {isShort(before) ? t('webWhatIfWithout', { amount: formatInr(before.amount) }) : t('webWhatIfWithoutOk')}
            </p>
          )}
        </div>
      </section>

      <div className="grid gap-5 sm:grid-cols-2">
        <PlanPanel title={t('webWhatIfCheapest')} plan={data.cheapest_plan} data={data} />
        <PlanPanel title={t('webWhatIfCheapestNoLoan')} plan={data.cheapest_plan_without_loan} data={data} />
      </div>

      <Panel title={t('webWhatIfChartTitle', { days: data.horizon_days })}>
        <WhatIfChart data={data} />
      </Panel>

      {data.fixes.length > 0 && <FixesPanel data={data} />}

      <MoneySources facts={data.facts} note={t('webWhatIfMethod')} />
    </div>
  );
}

function PlanPanel({ title, plan, data }: { title: string; plan: WhatIfPlan | null; data: WhatIf }) {
  const { t } = useI18n();
  const cost = useCostText();
  const fixText = useFixText();
  const fixes = plan ? plan.fix_ids.flatMap((id) => data.fixes.filter((fix) => fix.id === id)) : [];
  return (
    <Panel title={title}>
      {!isShort(data.shortfall) ? (
        <p className="mt-2 text-sm text-slate">{t('webWhatIfNothingNeeded')}</p>
      ) : !plan ? (
        <p className="mt-2 text-sm text-slate">{t('webWhatIfNoPlan')}</p>
      ) : (
        <>
          <dl className="mt-3">
            <Kpi label={t('webWhatIfPlanCost')} value={cost(plan.cost, plan.cost_known)} />
          </dl>
          <ul className="mt-3 grid gap-1 text-sm">
            {fixes.map((fix) => (
              <li key={fix.id}>· {fixText(fix, data.recurring).title}</li>
            ))}
          </ul>
          {plan.uses_loan && <p className="mt-2 text-app-label text-amber-ink">{t('webWhatIfUsesLoan')}</p>}
        </>
      )}
    </Panel>
  );
}

function FixesPanel({ data }: { data: WhatIf }) {
  const { t } = useI18n();
  const words = useOwnWords();
  const cost = useCostText();
  const fixText = useFixText();
  const inPlan = new Set(data.cheapest_plan?.fix_ids ?? []);
  return (
    <Panel title={t('webWhatIfFixes')} subtitle={t('webWhatIfFixesSub')}>
      <ol aria-label={t('webWhatIfFixes')} className="mt-2 divide-y divide-mist text-sm">
        {data.fixes.map((fix, i) => {
          const shown = fixText(fix, data.recurring);
          return (
            <li key={fix.id} aria-label={shown.title} className="py-3">
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <span className="tabular text-app-label font-semibold text-slate">{t('webLoansRank', { rank: i + 1 })}</span>
                <b className="min-w-0 flex-1">{shown.title}</b>
                {inPlan.has(fix.id) && <StatusPill tone="green">{t('webWhatIfInPlan')}</StatusPill>}
              </div>
              {shown.detail && <p className="mt-1 text-slate">{shown.detail}</p>}
              <p className="tabular mt-1">
                {cost(fix.cost, fix.cost_known)} · {t('webWhatIfRelief', { amount: formatInr(fix.relief) })}
              </p>
              {fix.kind === 'bridge_loan' && <BridgeLoanLinks fix={fix} />}
            </li>
          );
        })}
      </ol>
      {data.unavailable.length > 0 && (
        <ul className="mt-3 grid gap-1 border-t border-mist pt-3 text-app-label text-slate">
          {data.unavailable.map((row) => (
            <li key={row.kind}>
              {words(`webWhatIfFixKind_${row.kind}`, row.kind)}: {row.reason}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function BridgeLoanLinks({ fix }: { fix: WhatIfFix }) {
  const { t } = useI18n();
  const lender = fix.lender;
  const amount = lender?.principal ?? (typeof fix.data?.amount === 'string' ? fix.data.amount : null);
  return (
    <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
      <Link to={loansHref({ category: 'personal', amount, tenure_months: lender?.tenure_months })} className="font-semibold text-cyan-ink hover:underline">
        {t('webWhatIfCompareLoans')}
      </Link>
      {lender && <LenderLink url={lender.url} name={lender.lender_name} />}
    </p>
  );
}

function WhatIfChart({ data }: { data: WhatIf }) {
  const { t, locale } = useI18n();
  const short = useShortDay();
  const days = data.days;
  const markers: ChartMarker[] = [];
  const firstShort = data.shortfall?.first_date ? days.findIndex((d) => d.date === data.shortfall!.first_date) : -1;
  if (firstShort >= 0 && data.shortfall?.first_amount) {
    markers.push({ index: firstShort, tone: 'red', label: t('webWhatIfChartShort', { amount: formatInr(data.shortfall.first_amount), date: short(days[firstShort].date) }) });
  }
  const payday = data.salary ? days.findIndex((d) => d.date === data.salary!.expected_date) : -1;
  if (payday >= 0) markers.push({ index: payday, tone: 'green', label: t('dashChartSalary', { date: short(days[payday].date) }) });
  const floor = data.facts.find((fact) => fact.key === 'min_balance')?.value;
  const describe = [
    firstShort >= 0 && data.shortfall?.first_amount
      ? t('webWhatIfChartShort', { amount: formatInr(data.shortfall.first_amount), date: short(days[firstShort].date) })
      : t('webWhatIfOkHeadline', { days: data.horizon_days }),
    payday >= 0 && t('dashChartCredit', { date: short(days[payday].date) }),
  ]
    .filter(Boolean)
    .join('. ');
  return (
    <BalanceChart
      days={days}
      title={t('webWhatIfChartTitle', { days: days.length })}
      description={describe}
      line={typeof floor === 'string' ? { value: Number(floor), label: t('webWhatIfChartFloor', { amount: formatInr(floor) }) } : null}
      markers={markers}
      sourcesLabel={t('webWhatIfChartSources')}
      sources={
        <p className="mt-2">
          {data.account && t('webWhatIfChartAccount', { account: data.account.masked_number.slice(-4), balance: formatInr(data.account.balance), date: formatDate(data.account.as_of, locale) })}{' '}
          {t('webWhatIfChartDaily', { amount: formatInr(data.daily_spend) })}
        </p>
      }
    />
  );
}
