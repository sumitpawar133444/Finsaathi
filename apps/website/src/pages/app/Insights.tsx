// /app/insights: Insights and the money picture (M12, docs/V1_TO_V2_PARITY.md §7 "Insights and the money picture").
// Four tabs (?tab=spending|net-worth|credit|what-if): the month's spending with tips and the financial health score,
// net worth from AA holdings, Saathi's credit estimate and the salary-late what-if. Every figure is the API's own
// with its source (core/insights, core/credit; AGENTS rules 1 and 2). Each tab reads data only under its own consent
// and says which one it needs when it isn't there (AGENTS rule 4).

import { useQuery } from '@tanstack/react-query';
import { CircleAlert, CircleCheck, Lightbulb, TriangleAlert } from 'lucide-react';
import { useId, useRef, type KeyboardEvent } from 'react';
import { Link, useSearchParams } from 'react-router';

import { api, isNeedsConsent } from '../../api/endpoints';
import type { HealthPart, Insights as InsightsView, NetWorth } from '../../api/types';
import { humanize } from '../../components/domain';
import {
  HealthRing,
  INSIGHTS_TABS,
  Kpi,
  MoneySources,
  NeedsConsentCard,
  ShareBar,
  insightsHref,
  signedInr,
  signedPct,
  useHealthBand,
  useOwnWords,
  useTipText,
  type InsightsTab,
} from '../../components/moneyLook';
import { ErrorState, Field, Input, PageHeader, SkeletonCards, useTitle } from '../../components/ui';
import { IconTile, Panel, StatusPill, cx, dsButton, icSm, type TileTone } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth, formatShare } from '../../lib/format';
import { CreditTab } from './InsightsCredit';
import { WhatIfTab } from './InsightsWhatIf';

const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

function isTab(value: string | null): value is InsightsTab {
  return (INSIGHTS_TABS as readonly string[]).includes(value ?? '');
}

const TAB_KEYS: Record<InsightsTab, string> = {
  spending: 'webInsightsTabSpending',
  'net-worth': 'webInsightsTabNetWorth',
  credit: 'webInsightsTabCredit',
  'what-if': 'webInsightsTabWhatIf',
};

export function useTabLabel() {
  const { t } = useI18n();
  return (tab: InsightsTab) => t(TAB_KEYS[tab]);
}

export function Insights() {
  const { t } = useI18n();
  const tabLabel = useTabLabel();
  const [params, setParams] = useSearchParams();
  const given = params.get('tab');
  const tab: InsightsTab = isTab(given) ? given : 'spending';
  useTitle(`${tabLabel(tab)} · ${t('webInsightsTitle')}`);
  const id = useId();

  function choose(next: InsightsTab) {
    const search = new URLSearchParams(params);
    search.set('tab', next);
    setParams(search);
  }

  return (
    <div>
      <PageHeader title={t('webInsightsTitle')} description={t('webInsightsIntro')} />
      <TabList tab={tab} onChoose={choose} idPrefix={id} />
      <div role="tabpanel" id={`${id}-panel`} aria-labelledby={`${id}-${tab}`} className="mt-6">
        {tab === 'spending' && <SpendingTab />}
        {tab === 'net-worth' && <NetWorthTab />}
        {tab === 'credit' && <CreditTab />}
        {tab === 'what-if' && <WhatIfTab />}
      </div>
    </div>
  );
}

/** WAI-ARIA tabs: arrow keys, Home and End move between them and open the one they land on. */
function TabList({ tab, onChoose, idPrefix }: { tab: InsightsTab; onChoose: (tab: InsightsTab) => void; idPrefix: string }) {
  const { t } = useI18n();
  const tabLabel = useTabLabel();
  const refs = useRef<Partial<Record<InsightsTab, HTMLButtonElement | null>>>({});

  function onKey(event: KeyboardEvent) {
    const at = INSIGHTS_TABS.indexOf(tab);
    const last = INSIGHTS_TABS.length - 1;
    const to =
      event.key === 'ArrowRight' ? (at === last ? 0 : at + 1)
      : event.key === 'ArrowLeft' ? (at === 0 ? last : at - 1)
      : event.key === 'Home' ? 0
      : event.key === 'End' ? last
      : null;
    if (to === null) return;
    event.preventDefault();
    const next = INSIGHTS_TABS[to];
    onChoose(next);
    refs.current[next]?.focus();
  }

  return (
    <div role="tablist" aria-label={t('webInsightsTabs')} onKeyDown={onKey} className="inline-flex max-w-full flex-wrap gap-1 rounded-full bg-[#eef2f7] p-1">
      {INSIGHTS_TABS.map((value) => {
        const selected = value === tab;
        return (
          <button
            key={value}
            ref={(element) => {
              refs.current[value] = element;
            }}
            type="button"
            role="tab"
            id={`${idPrefix}-${value}`}
            aria-selected={selected}
            aria-controls={`${idPrefix}-panel`}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChoose(value)}
            className={cx(
              'touch rounded-full px-4 py-2 text-sm font-semibold whitespace-nowrap transition-colors',
              selected ? 'bg-ink text-white' : 'text-slate hover:text-ink',
            )}
          >
            {tabLabel(value)}
          </button>
        );
      })}
    </div>
  );
}

// --- spending -----------------------------------------------------------------------------------------------------

function SpendingTab() {
  const { t } = useI18n();
  const [params, setParams] = useSearchParams();
  const given = params.get('month');
  const month = given && MONTH.test(given) ? given : null;
  const insights = useQuery({ queryKey: ['insights', month], queryFn: () => api.insights(month) });
  const data = insights.data && !isNeedsConsent(insights.data) ? insights.data : null;

  function pick(value: string) {
    if (!MONTH.test(value)) return;
    const search = new URLSearchParams(params);
    search.set('month', value);
    setParams(search, { replace: true });
  }

  if (insights.data && isNeedsConsent(insights.data)) {
    return (
      <NeedsConsentCard title={t('webInsightsConsentTitle')} body={t('webInsightsConsentBody')} template={insights.data.needs_consent} />
    );
  }
  return (
    <div className="grid gap-5">
      <div className="max-w-56">
        <Field label={t('webInsightsMonth')}>
          {(props) => (
            <Input
              {...props}
              type="month"
              name="month"
              value={month ?? data?.month ?? ''}
              min={data?.data_window.from.slice(0, 7)}
              max={data?.as_of.slice(0, 7)}
              onChange={(event) => pick(event.target.value)}
            />
          )}
        </Field>
      </div>
      {insights.isPending ? (
        <SkeletonCards count={3} />
      ) : insights.isError ? (
        <ErrorState error={insights.error} onRetry={() => void insights.refetch()} />
      ) : (
        data && <SpendingView data={data} />
      )}
    </div>
  );
}

function SpendingView({ data }: { data: InsightsView }) {
  const { t, locale } = useI18n();
  const mom = data.month_over_month;
  const previous = mom ? mom.previous_month_label ?? formatMonth(mom.previous_month, locale) : '';
  return (
    <div className="grid gap-5">
      <Panel title={t('webInsightsMonthTitle', { month: formatMonth(data.month, locale) })}>
        {!data.complete && <p className="text-app-label text-slate">{t('webInsightsSoFar', { date: formatDate(data.as_of, locale) })}</p>}
        <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3">
          <Kpi label={t('webInsightsIncome')} value={formatInr(data.income)} />
          <Kpi label={t('webInsightsSpending')} value={formatInr(data.spending)} />
          <Kpi
            label={t('webInsightsSaved')}
            value={formatInr(data.savings)}
            tone={data.savings.startsWith('-') ? 'red' : undefined}
            note={data.savings_rate !== null ? t('webInsightsSavingsRate', { rate: formatShare(data.savings_rate) }) : undefined}
          />
          {mom && mom.change_pct !== null && (
            <Kpi
              label={t('webInsightsChange', { month: previous })}
              value={signedPct(mom.change_pct)}
              tone={mom.change_pct > 0 ? 'red' : mom.change_pct < 0 ? 'green' : undefined}
              note={t('webInsightsChangeNote', { month: previous, amount: formatInr(mom.previous_spending) })}
            />
          )}
          <Kpi
            label={t('webInsightsEmis')}
            value={formatInr(data.debt.monthly_emis)}
            note={data.debt.emi_to_income !== null ? t('webInsightsEmiShare', { share: formatShare(data.debt.emi_to_income) }) : undefined}
          />
        </dl>
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2">
        <CategoriesPanel data={data} />
        <HealthPanel data={data} />
      </div>
      <TipsPanel data={data} />
      <UpcomingPanel data={data} />
      <MoneySources facts={data.facts} />
    </div>
  );
}

function useCategoryLabel() {
  const words = useOwnWords();
  return (category: string | null) => (category ? words(`webInsightsCat_${category}`, humanize(category)) : '');
}

function CategoriesPanel({ data }: { data: InsightsView }) {
  const { t } = useI18n();
  const label = useCategoryLabel();
  // Bar lengths only: each category's share of the largest one.
  const largest = Math.max(1, ...data.categories.map((row) => Number(row.amount)));
  return (
    <Panel title={t('webInsightsCategories')}>
      {data.categories.length === 0 ? (
        <p className="mt-2 text-sm text-slate">{t('webInsightsNoSpending')}</p>
      ) : (
        <ul aria-label={t('webInsightsCategories')} className="mt-3 grid gap-3">
          {data.categories.map((row) => (
            <li key={row.category} className="text-sm">
              <div className="flex items-baseline gap-3">
                <span className="min-w-0 flex-1 font-semibold">{label(row.category)}</span>
                <span className="tabular font-semibold">{formatInr(row.amount)}</span>
              </div>
              <ShareBar share={Number(row.amount) / largest} />
              {row.change !== null && !/^-?0+(\.0+)?$/.test(row.change) && (
                <span className={cx('tabular text-app-label', row.change.startsWith('-') ? 'text-green-ink' : 'text-amber-ink')}>
                  {t('webInsightsCatChange', { change: signedInr(row.change) })}
                </span>
              )}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function usePartMeasure() {
  const { t } = useI18n();
  return (part: HealthPart) => {
    const m = (key: string) => String(part.measure[key] ?? '');
    switch (part.key) {
      case 'savings_rate':
        return t('webInsightsMeasureSavings', { rate: formatShare(m('savings_rate')), full: formatShare(m('full_at')) });
      case 'emi_burden':
        return t('webInsightsMeasureEmi', { share: formatShare(m('emi_to_income')), zero: formatShare(m('zero_at')) });
      case 'emergency_fund':
        return t('webInsightsMeasureFund', { months: m('months'), full: m('full_at') });
      case 'cash_before_salary':
        return t('webInsightsMeasureCash', { due: formatInr(m('due_before_salary')), short: formatInr(m('shortfall')) });
      default:
        return null;
    }
  };
}

function HealthPanel({ data }: { data: InsightsView }) {
  const { t } = useI18n();
  const words = useOwnWords();
  const band = useHealthBand();
  const measure = usePartMeasure();
  const health = data.health;
  return (
    <Panel title={t('webInsightsHealthTitle')} action={<StatusPill tone={health.band === 'healthy' ? 'green' : health.band === 'fair' ? 'amber' : 'red'}>{band(health)}</StatusPill>}>
      <div className="mt-3 flex items-start gap-5 max-narrow:flex-col">
        <HealthRing health={health} />
        <ul aria-label={t('webInsightsHealthParts')} className="grid min-w-0 flex-1 gap-3 text-sm">
          {health.parts.map((part) => (
            <li key={part.key}>
              <div className="flex items-baseline gap-3">
                <span className="min-w-0 flex-1 font-semibold">{words(`webInsightsPart_${part.key}`, part.label)}</span>
                <span className="tabular font-semibold">{t('webInsightsPoints', { points: part.points, max: part.max_points })}</span>
              </div>
              <ShareBar share={part.points / Math.max(1, part.max_points)} tone="green" />
              {measure(part) && <span className="tabular text-app-label text-slate">{measure(part)}</span>}
            </li>
          ))}
        </ul>
      </div>
      <p className="mt-4 border-t border-mist pt-3 text-app-label text-slate">
        {t('webInsightsHealthNote')}{' '}
        <Link to="/app" className="font-semibold text-cyan-ink hover:underline">
          {t('webInsightsHealthNoteLink')}
        </Link>
      </p>
    </Panel>
  );
}

const TIP_LOOK: Record<string, { Icon: typeof Lightbulb; tone: TileTone }> = {
  alert: { Icon: CircleAlert, tone: 'red' },
  warn: { Icon: TriangleAlert, tone: 'amber' },
  good: { Icon: CircleCheck, tone: 'green' },
  info: { Icon: Lightbulb, tone: 'cyan' },
};

function TipsPanel({ data }: { data: InsightsView }) {
  const { t } = useI18n();
  const tipText = useTipText();
  return (
    <Panel title={t('webInsightsTips')}>
      {data.tips.length === 0 ? (
        <p className="mt-2 text-sm text-slate">{t('webInsightsNoTips')}</p>
      ) : (
        <ul aria-label={t('webInsightsTips')} className="mt-2">
          {data.tips.map((tip) => {
            const { Icon, tone } = TIP_LOOK[tip.tone] ?? TIP_LOOK.info;
            const shown = tipText(tip, data.month);
            return (
              <li key={tip.id} className="flex items-start gap-3 border-t border-mist py-3 first:border-t-0">
                <IconTile tone={tone} size={36}>
                  <Icon {...icSm} />
                </IconTile>
                <div className="min-w-0 flex-1">
                  <b className="block text-[14.5px]">{shown.title}</b>
                  <span className="text-sm text-slate">{shown.detail}</span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function UpcomingPanel({ data }: { data: InsightsView }) {
  const { t, locale } = useI18n();
  const label = useCategoryLabel();
  const upcoming = data.upcoming;
  return (
    <Panel
      title={t('webInsightsUpcoming', { days: upcoming.days })}
      subtitle={t('webInsightsUpcomingTotal', { total: formatInr(upcoming.total), count: upcoming.count })}
      action={
        <Link to={insightsHref('what-if')} className="text-[13.5px] font-semibold text-cyan-ink hover:underline">
          {t('webInsightsWhatIfLink')}
        </Link>
      }
    >
      {upcoming.items.length > 0 && (
        <ul aria-label={t('webInsightsUpcoming', { days: upcoming.days })} className="mt-2 divide-y divide-mist text-sm">
          {upcoming.items.map((item) => (
            <li key={item.fact_key} className="flex flex-wrap items-baseline gap-x-3 py-2.5">
              <span className="min-w-0 flex-1">
                <b className="block">{item.label}</b>
                <span className="text-app-label text-slate">
                  {label(item.category ?? item.kind)} · {t('webInsightsDue', { date: formatDate(item.due_date, locale) })}
                </span>
              </span>
              <span className="tabular font-semibold">{formatInr(item.amount)}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

// --- net worth ----------------------------------------------------------------------------------------------------

function NetWorthTab() {
  const { t } = useI18n();
  const view = useQuery({ queryKey: ['net-worth'], queryFn: api.netWorth });
  if (view.isPending) return <SkeletonCards count={3} />;
  if (view.isError) return <ErrorState error={view.error} onRetry={() => void view.refetch()} />;
  if (isNeedsConsent(view.data)) {
    return <NeedsConsentCard title={t('webNetWorthConsentTitle')} body={t('webNetWorthConsentBody')} template={view.data.needs_consent} />;
  }
  return <NetWorthView data={view.data} />;
}

function NetWorthView({ data }: { data: NetWorth }) {
  const { t, locale } = useI18n();
  const words = useOwnWords();
  const owes = data.total_liabilities !== null;
  return (
    <div className="grid gap-5">
      <Panel title={t('webNetWorthTitle')} subtitle={t('webNetWorthAsOf', { date: formatDate(data.as_of, locale) })}>
        <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3">
          <Kpi label={t('webNetWorthOwn')} value={formatInr(data.total_assets)} />
          <Kpi label={t('webNetWorthOwe')} value={owes ? formatInr(data.total_liabilities) : '—'} note={owes ? undefined : t('webNetWorthOweMissing')} />
          <Kpi
            label={t('webNetWorthNet')}
            value={data.net_worth !== null ? formatInr(data.net_worth) : '—'}
            tone={data.net_worth?.startsWith('-') ? 'red' : undefined}
            note={data.net_worth === null ? t('webNetWorthNetMissing') : undefined}
          />
          <Kpi label={t('webNetWorthLiquid')} value={formatInr(data.liquid)} note={t('webNetWorthLiquidNote')} />
        </dl>
      </Panel>

      {data.needs.includes('credit_report') && (
        <NeedsConsentCard
          title={t('webNetWorthAddReport')}
          body={t('webNetWorthAddReportBody')}
          action={
            <Link to={insightsHref('credit')} className={dsButton('ink', 'sm')}>
              {t('webNetWorthAddReportAction')}
            </Link>
          }
        />
      )}

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel title={t('webNetWorthAllocation')}>
          <ul aria-label={t('webNetWorthAllocation')} className="mt-3 grid gap-3 text-sm">
            {data.allocation.map((row) => (
              <li key={row.asset_class}>
                <div className="flex items-baseline gap-3">
                  <span className="min-w-0 flex-1 font-semibold">{words(`webNetWorthClass_${row.asset_class}`, row.label)}</span>
                  <span className="tabular text-slate">{formatShare(row.share)}</span>
                  <span className="tabular font-semibold">{formatInr(row.value)}</span>
                </div>
                <ShareBar share={Number(row.share)} />
              </li>
            ))}
          </ul>
        </Panel>

        <Panel title={t('webNetWorthLiabilities')}>
          {data.liabilities === null ? (
            <p className="mt-2 text-sm text-slate">{t('webNetWorthOweMissing')}</p>
          ) : data.liabilities.length === 0 ? (
            <p className="mt-2 text-sm text-slate">{t('webNetWorthNoLiabilities')}</p>
          ) : (
            <ul aria-label={t('webNetWorthLiabilities')} className="mt-2 divide-y divide-mist text-sm">
              {data.liabilities.map((row) => (
                <li key={row.account_id} className="flex flex-wrap items-baseline gap-x-3 py-2.5">
                  <span className="min-w-0 flex-1">
                    <b className="block">{row.lender}</b>
                    <span className="text-app-label text-slate">
                      {words(`webNetWorthKind_${row.kind}`, humanize(row.kind))} · {row.account_id}
                      {row.emi && ` · ${t('webNetWorthEmi', { amount: formatInr(row.emi) })}`}
                    </span>
                  </span>
                  <span className="tabular font-semibold">{formatInr(row.outstanding)}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      </div>

      <Panel title={t('webNetWorthHoldings')}>
        <ul aria-label={t('webNetWorthHoldings')} className="mt-2 divide-y divide-mist text-sm">
          {data.assets.map((asset) => (
            <li key={asset.fact_key} className="flex flex-wrap items-baseline gap-x-3 py-2.5">
              <span className="min-w-0 flex-1">
                <b className="block break-words">{asset.name}</b>
                <span className="text-app-label text-slate">
                  {asset.institution} · {asset.masked_ref}
                  {asset.cost && ` · ${t('webNetWorthInvested', { amount: formatInr(asset.cost) })}`}
                </span>
              </span>
              <span className="tabular font-semibold">{formatInr(asset.value)}</span>
            </li>
          ))}
        </ul>
      </Panel>

      {data.not_covered.length > 0 && (
        <Panel title={t('webNetWorthNotCovered')}>
          <ul className="mt-2 grid gap-2 text-sm">
            {data.not_covered.map((row) => (
              <li key={row.asset_class}>
                <b>{words(`webNetWorthClass_${row.asset_class}`, row.label)}</b>
                <span className="text-slate"> — {words(`webNetWorthWhy_${row.asset_class}`, row.reason)}</span>
              </li>
            ))}
          </ul>
          <p className="mt-3 text-app-label text-slate">{t('webNetWorthNoTrend')}</p>
        </Panel>
      )}

      <MoneySources facts={data.facts} />
    </div>
  );
}
