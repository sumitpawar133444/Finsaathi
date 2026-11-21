// /app/subscriptions: the recurring subscription charges Saathi found in the user's consented accounts and uploads
// (FinSaathi Coach C5, docs/COACH_BUILD_PLAN.md). The totals, yearly costs and price changes are the server's own
// figures with their sources (AGENTS rules 1 and 2); bank data can't show usage, so the user answers "still using it?".

import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import type { Subscription, SubscriptionList } from '../../api/types';
import { Kpi, MoneySources, useOwnWords } from '../../components/moneyLook';
import { SUBSCRIPTION_TONE, SubscriptionFeedbackButtons, useSubscriptionWords } from '../../components/subscriptionLook';
import { EmptyState, ErrorState, PageHeader, SkeletonCards, useTitle } from '../../components/ui';
import { IconTile, Panel, StatusPill, dsButton, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

export function Subscriptions() {
  const { t } = useI18n();
  useTitle(t('webCoachNavSubscriptions'));
  const list = useQuery({ queryKey: ['subscriptions'], queryFn: api.subscriptions });
  return (
    <div>
      <PageHeader
        title={t('webCoachNavSubscriptions')}
        description={t('webCoachSubsIntro')}
        actions={
          <Link to="/app/statements" className={dsButton('ghost', 'sm')}>
            {t('webCoachAddStatement')}
          </Link>
        }
      />
      {list.isPending ? (
        <SkeletonCards count={2} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : !list.data.has_data || list.data.subscriptions.length === 0 ? (
        <EmptyState icon={<RefreshCw />} title={t('webCoachSubsEmpty')}>
          {t('webCoachSubsEmptyBody')}
          <span className="mt-4 flex flex-wrap justify-center gap-2">
            <Link to="/app/statements" className={dsButton('ink', 'sm')}>
              {t('webCoachAddStatement')}
            </Link>
            <Link to="/app/consents" className={dsButton('ghost', 'sm')}>
              {t('shLinkAccounts')}
            </Link>
          </span>
        </EmptyState>
      ) : (
        <div className="grid gap-5">
          <Totals data={list.data} />
          {list.data.duplicates.length > 0 && <Duplicates data={list.data} />}
          <Panel title={t('webCoachSubsListTitle')}>
            <ul aria-label={t('webCoachSubsListTitle')} className="mt-2 divide-y divide-mist">
              {list.data.subscriptions.map((sub) => (
                <SubscriptionRow key={sub.id} sub={sub} />
              ))}
            </ul>
          </Panel>
        </div>
      )}
    </div>
  );
}

function useFactLabels() {
  const words = useOwnWords();
  return (facts: Subscription['facts']) => facts.map((fact) => ({ ...fact, label: words(`webCoachSubFact_${fact.key}`, fact.label) }));
}

function Totals({ data }: { data: SubscriptionList }) {
  const { t, locale } = useI18n();
  const labels = useFactLabels();
  return (
    <Panel
      aria-label={t('webCoachSubsTotalsTitle')}
      title={t('webCoachSubsTotalsTitle')}
      subtitle={t('webCoachSubsAsOf', { date: formatDate(data.as_of, locale) })}
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <Kpi label={t('webCoachSubsMonthly')} value={formatInr(data.totals.monthly)} />
        <Kpi label={t('webCoachSubsYearly')} value={formatInr(data.totals.yearly)} />
        <Kpi label={t('webCoachSubsCount')} value={String(data.totals.count)} />
      </dl>
      <p className="mt-3 text-app-label text-slate">{t('webCoachSubsTotalsNote')}</p>
      <div className="mt-3">
        <MoneySources
          facts={labels(data.facts)}
          note={data.rules ? t('webCoachSubsRules', { source: data.rules.source, date: formatDate(data.rules.last_verified, locale) }) : undefined}
        />
      </div>
    </Panel>
  );
}

function Duplicates({ data }: { data: SubscriptionList }) {
  const { t } = useI18n();
  const words = useSubscriptionWords();
  return (
    <Panel title={t('webCoachSubsDuplicatesTitle')}>
      <ul className="mt-2 grid gap-2 text-sm">
        {data.duplicates.map((row) => (
          <li key={row.ids.join('-')} className="rounded-tile bg-amber-wash px-3 py-2 text-amber-ink">
            {t('webCoachSubsDuplicate', {
              count: row.merchants.length,
              kind: words.category(row.kind),
              merchants: row.merchants.join(', '),
              yearly: formatInr(row.yearly),
            })}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function SubscriptionRow({ sub }: { sub: Subscription }) {
  const { t, locale } = useI18n();
  const words = useSubscriptionWords();
  const labels = useFactLabels();
  const cadence = sub.cadence_confirmed ? words.cadence(sub.cadence) : t('webCoachSubsCadenceGuess', { cadence: words.cadence(sub.cadence) });
  const account = sub.account ? [sub.account.bank, sub.account.masked_number].filter(Boolean).join(' ') : null;
  const notes = [
    sub.price_change && t('webCoachSubsPriceChange', { from: formatInr(sub.price_change.from), to: formatInr(sub.price_change.to) }),
    sub.missed_charges > 0 && t('webCoachSubsMissed', { count: sub.missed_charges }),
    sub.check_in && t('webCoachSubsCheckIn'),
    !sub.counted_in_totals && t('webCoachSubsNotCounted'),
    sub.feedback && t(`webCoachSubsYouSaid_${sub.feedback.answer}`),
  ].filter((note): note is string => typeof note === 'string');
  return (
    <li className="grid gap-3 py-4">
      <div className="flex flex-wrap items-start gap-3">
        <IconTile tone="cyan" size={36}>
          <RefreshCw {...icSm} />
        </IconTile>
        <div className="min-w-0 flex-1">
          <h3 className="font-semibold break-words">{sub.merchant}</h3>
          <span className="block text-app-label text-slate">
            {[words.category(sub.category), account].filter(Boolean).join(' · ')}
          </span>
          {sub.next_expected && (
            <span className="block text-app-label text-slate">{t('webCoachSubsNext', { date: formatDate(sub.next_expected, locale) })}</span>
          )}
        </div>
        <div className="flex flex-col items-end gap-1 text-right">
          <span className="tabular font-semibold whitespace-nowrap">{t('webCoachSubsAmount', { amount: formatInr(sub.amount), cadence })}</span>
          {sub.yearly_cost && (
            <span className="tabular text-app-label whitespace-nowrap text-slate">{t('webCoachSubsYearCost', { amount: formatInr(sub.yearly_cost) })}</span>
          )}
          <span className="flex flex-wrap justify-end gap-1">
            {sub.new && <StatusPill tone="cyan">{t('webCoachSubsNew')}</StatusPill>}
            <StatusPill tone={SUBSCRIPTION_TONE[sub.status] ?? 'slate'}>{words.status(sub.status)}</StatusPill>
          </span>
        </div>
      </div>
      {notes.length > 0 && (
        <ul className="grid gap-1 text-sm">
          {notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}
      <SubscriptionFeedbackButtons id={sub.id} merchant={sub.merchant} current={sub.feedback?.answer ?? null} />
      <MoneySources facts={labels(sub.facts)} />
    </li>
  );
}
