// /app/profile-money: the living financial profile (FinSaathi Coach C6, docs/COACH_BUILD_PLAN.md). Income, fixed
// costs, variable spending, the emergency fund, debts, goals and net worth are the server's figures, each with its
// source (AGENTS rules 1 and 2). The user can put in their own income, rent and fund target; the server keeps them
// as their own facts and works everything out again.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useId, useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import type { MoneyProfile, ProfileChange, ProfileHistory, ProfileOverrideKey, ProfilePatch } from '../../api/types';
import { useCategoryName } from '../../components/coachLook';
import { Dialog, useToast } from '../../components/feedback';
import { Kpi, MoneySources, planFactFormat } from '../../components/moneyLook';
import { NeedsList, isNegative, uniqueFacts } from '../../components/planLook';
import { FactList } from '../../components/domain';
import { Button, ErrorState, Field, Input, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { Panel, StatusPill, dsButton } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth, type Locale } from '../../lib/format';

export const PROFILE_KEY = ['profile'] as const;

export function ProfileMoney() {
  const { t } = useI18n();
  useTitle(t('webCoachNavProfile'));
  const profile = useQuery({ queryKey: PROFILE_KEY, queryFn: api.profile });
  const [editing, setEditing] = useState(false);
  return (
    <div>
      <PageHeader
        title={t('webCoachNavProfile')}
        description={t('webCoachProfileIntro')}
        actions={
          <>
            <Link to="/app/budget" className={dsButton('ghost', 'sm')}>
              {t('webCoachNavBudget')}
            </Link>
            {profile.data && (
              <button type="button" className={dsButton('ink', 'sm')} onClick={() => setEditing(true)}>
                {t('webCoachProfileEdit')}
              </button>
            )}
          </>
        }
      />
      {profile.isPending ? (
        <SkeletonCards count={3} />
      ) : profile.isError ? (
        <ErrorState error={profile.error} onRetry={() => void profile.refetch()} />
      ) : (
        <ProfileView data={profile.data} onEdit={() => setEditing(true)} />
      )}
      {editing && profile.data && <OverridesDialog data={profile.data} onClose={() => setEditing(false)} />}
    </div>
  );
}

function SourceMark({ source }: { source: string | null | undefined }) {
  const { t } = useI18n();
  return source === 'user_input' ? (
    <StatusPill tone="amber" className="h-6 px-2 text-[11.5px]">
      {t('webCoachProfileYouEntered')}
    </StatusPill>
  ) : null;
}

function ProfileView({ data, onEdit }: { data: MoneyProfile; onEdit: () => void }) {
  const { t, locale } = useI18n();
  const name = useCategoryName();
  const fund = data.emergency_fund;
  return (
    <div className="grid gap-5">
      <NeedsList needs={data.needs} onEnterIncome={onEdit} />

      <Panel
        aria-label={t('webCoachProfileSummary')}
        title={t('webCoachProfileSummary')}
        subtitle={
          data.window
            ? t('webCoachProfileWindow', {
                months: data.window.months,
                from: formatDate(data.window.from, locale),
                to: formatDate(data.window.to, locale),
              })
            : t('webCoachProfileAsOf', { date: formatDate(data.as_of, locale) })
        }
      >
        <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(10rem,1fr))] gap-3">
          <Kpi
            label={t('webCoachProfileIncome')}
            value={data.income.monthly ? formatInr(data.income.monthly) : t('webCoachProfileUnknown')}
            note={<SourceMark source={data.income.source} />}
          />
          <Kpi label={t('webCoachProfileFixed')} value={formatInr(data.fixed_costs.monthly_total)} />
          <Kpi label={t('webCoachProfileVariable')} value={formatInr(data.variable_spending.monthly_total)} />
          <Kpi
            label={t('webCoachProfileFreeCash')}
            value={data.free_cash ? formatInr(data.free_cash) : t('webCoachProfileUnknown')}
            tone={isNegative(data.free_cash) ? 'red' : undefined}
          />
        </dl>
        {data.income.salary_streams.length > 0 && (
          <ul className="mt-3 grid gap-1 text-sm">
            {data.income.salary_streams.map((stream) => (
              <li key={stream.id}>
                {t('webCoachProfileSalary', { name: stream.label, amount: formatInr(stream.amount) })}
                {stream.usual_day !== null && ` · ${t('webWhatIfUsualDay', { day: stream.usual_day })}`}
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <div className="grid gap-5 lg:grid-cols-2">
        <Panel aria-label={t('webCoachProfileFixedTitle')} title={t('webCoachProfileFixedTitle')} subtitle={t('webCoachProfileFixedSub')}>
          {data.fixed_costs.by_category.length === 0 ? (
            <p className="mt-2 text-sm text-slate">{t('webCoachProfileNone')}</p>
          ) : (
            <ul className="mt-2 divide-y divide-mist text-sm">
              {data.fixed_costs.by_category.map((row) => (
                <li key={row.category} className="py-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <b className="min-w-0 flex-1">{name(row.label, row.category)}</b>
                    <SourceMark source={row.source} />
                    <span className="tabular font-semibold">{formatInr(row.amount)}</span>
                  </div>
                  {row.items.length > 0 && row.source !== 'user_input' && (
                    <ul className="mt-1 grid gap-0.5 text-app-label text-slate">
                      {row.items.map((item) => (
                        <li key={item.id} className="flex justify-between gap-3">
                          <span className="min-w-0 break-words">{item.label}</span>
                          <span className="tabular">{formatInr(item.amount)}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel aria-label={t('webCoachProfileVariableTitle')} title={t('webCoachProfileVariableTitle')} subtitle={t('webCoachProfileVariableSub')}>
          {data.variable_spending.by_category.length === 0 ? (
            <p className="mt-2 text-sm text-slate">{t('webCoachProfileNone')}</p>
          ) : (
            <ul className="mt-2 divide-y divide-mist text-sm">
              {data.variable_spending.by_category.map((row) => (
                <li key={row.category} className="flex flex-wrap items-baseline gap-2 py-2.5">
                  <b className="min-w-0 flex-1">{name(row.label, row.category)}</b>
                  <span className="text-app-label text-slate">{t('webCoachProfileTxns', { count: row.transactions })}</span>
                  <span className="tabular font-semibold">{formatInr(row.amount)}</span>
                </li>
              ))}
            </ul>
          )}
        </Panel>

        <Panel aria-label={t('webCoachProfileFundTitle')} title={t('webCoachProfileFundTitle')}>
          <p className="mt-2 text-sm">
            {fund.months
              ? t('webCoachProfileFundMonths', { months: fund.months, target: fund.target_months.replace(/\.0+$/, '') })
              : t('webCoachProfileFundUnknown', { target: fund.target_months.replace(/\.0+$/, '') })}{' '}
            <SourceMark source={fund.target_source} />
          </p>
          <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
            {fund.liquid && <Kpi label={t('webCoachProfileLiquid')} value={formatInr(fund.liquid)} />}
            <Kpi label={t('webCoachProfileEssential')} value={formatInr(fund.essential_monthly)} />
            <Kpi label={t('webCoachProfileFundTarget')} value={formatInr(fund.target_amount)} />
            {fund.gap && <Kpi label={t('webCoachProfileFundGap')} value={formatInr(fund.gap)} />}
          </dl>
        </Panel>

        <Panel aria-label={t('webCoachProfileDebtsTitle')} title={t('webCoachProfileDebtsTitle')}>
          <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
            {data.debts.monthly_emis && <Kpi label={t('webCoachProfileEmis')} value={formatInr(data.debts.monthly_emis)} />}
            {data.debts.total_outstanding && <Kpi label={t('webCoachProfileOutstanding')} value={formatInr(data.debts.total_outstanding)} />}
          </dl>
          {data.debts.liabilities && data.debts.liabilities.length > 0 ? (
            <ul className="mt-3 divide-y divide-mist text-sm">
              {data.debts.liabilities.map((line) => (
                <li key={line.account_id} className="flex flex-wrap items-baseline gap-2 py-2">
                  <span className="min-w-0 flex-1 break-words">
                    {line.lender} <span className="text-app-label text-slate">{line.account_id}</span>
                  </span>
                  <span className="tabular font-semibold">{t('webCoachProfileOwed', { amount: formatInr(line.outstanding) })}</span>
                </li>
              ))}
            </ul>
          ) : (
            data.debts.emis.length > 0 && (
              <ul className="mt-3 grid gap-1 text-sm">
                {data.debts.emis.map((emi) => (
                  <li key={emi.id}>{t('webCoachProfileEmiLine', { lender: emi.lender ?? t('webCoachProfileEmiNoLender'), amount: formatInr(emi.amount) })}</li>
                ))}
              </ul>
            )
          )}
        </Panel>
      </div>

      <Panel
        aria-label={t('webCoachProfileGoalsTitle')}
        title={t('webCoachProfileGoalsTitle')}
        action={
          <Link to="/app/plan" className="text-app-label font-semibold whitespace-nowrap text-cyan-ink hover:underline">
            {t('webCoachProfileTryWhatIf')}
          </Link>
        }
      >
        {data.goals.length === 0 ? (
          <p className="mt-2 text-sm text-slate">
            {t('webCoachProfileNoGoals')}{' '}
            <Link to="/app/goals?new=1" className="font-semibold text-cyan-ink hover:underline">
              {t('webCoachNeedAddGoal')}
            </Link>
          </p>
        ) : (
          <ul aria-label={t('webCoachProfileGoalsTitle')} className="mt-2 divide-y divide-mist text-sm">
            {data.goals.map((goal) => (
              <li key={goal.id} className="grid gap-1 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <h3 className="min-w-0 flex-1 font-semibold">{goal.name}</h3>
                  {goal.on_track !== null && (
                    <StatusPill tone={goal.on_track ? 'green' : 'amber'}>{t(goal.on_track ? 'webCoachPlanOnTrack' : 'webCoachPlanOffTrack')}</StatusPill>
                  )}
                </div>
                <p className="text-slate">
                  {t('webCoachProfileGoalLine', {
                    target: formatInr(goal.target_amount),
                    date: goal.target_date ? formatMonth(goal.target_date, locale) : t('webCoachProfileNoDate'),
                    saved: formatInr(goal.current_savings),
                    monthly: formatInr(goal.monthly_contribution),
                  })}
                </p>
                {(goal.required_monthly || goal.expected_completion) && (
                  <p>
                    {[
                      goal.required_monthly && t('webCoachProfileGoalNeeded', { amount: formatInr(goal.required_monthly) }),
                      goal.expected_completion && t('webCoachProfileGoalFinish', { date: formatMonth(goal.expected_completion, locale) }),
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                )}
              </li>
            ))}
          </ul>
        )}
      </Panel>

      {data.net_worth && (
        <Panel aria-label={t('webInsightsTabNetWorth')} title={t('webInsightsTabNetWorth')} subtitle={t('webCoachProfileAsOf', { date: formatDate(data.net_worth.as_of, locale) })}>
          <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
            <Kpi label={t('webInsightsAssets')} value={formatInr(data.net_worth.total_assets)} />
            <Kpi label={t('webCoachProfileOwe')} value={formatInr(data.net_worth.total_liabilities)} />
            {data.net_worth.net_worth && (
              <Kpi label={t('webInsightsNetWorth')} value={formatInr(data.net_worth.net_worth)} tone={isNegative(data.net_worth.net_worth) ? 'red' : undefined} />
            )}
          </dl>
        </Panel>
      )}

      <HistoryPanel />

      <ProfileSources facts={data.facts} rules={data.rules} />
    </div>
  );
}

function ProfileSources({ facts, rules }: { facts: MoneyProfile['facts']; rules: MoneyProfile['rules'] }) {
  const { t, locale } = useI18n();
  const shown = uniqueFacts(facts);
  return (
    <details className="rounded-panel border border-mist bg-surface px-5 py-3 text-sm">
      <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webInsightsSources', { count: shown.length })}</summary>
      <p className="mt-1 text-slate">{t('webCoachRulesNote', { source: rules.source, date: formatDate(rules.last_verified, locale) })}</p>
      <FactList facts={shown} format={planFactFormat} />
    </details>
  );
}

function changeText(change: ProfileChange, locale: Locale): string {
  return change.texts?.[locale] ?? change.text;
}

function HistoryPanel() {
  const { t } = useI18n();
  const history = useQuery({ queryKey: ['profile-history'], queryFn: api.profileHistory });
  return (
    <Panel aria-label={t('webCoachHistoryTitle')} title={t('webCoachHistoryTitle')} subtitle={t('webCoachHistorySub')}>
      {history.isPending ? (
        <SkeletonCards count={1} />
      ) : history.isError ? (
        <ErrorState error={history.error} onRetry={() => void history.refetch()} />
      ) : history.data.snapshots.length < 2 && history.data.since.length === 0 ? (
        <p className="mt-2 text-sm text-slate">{t('webCoachHistoryEmpty')}</p>
      ) : (
        <HistoryView data={history.data} />
      )}
    </Panel>
  );
}

function HistoryView({ data }: { data: ProfileHistory }) {
  const { t, locale } = useI18n();
  const reasonWord = (reason: string) => (t(`webCoachHistoryReason_${reason}`) === `webCoachHistoryReason_${reason}` ? reason : t(`webCoachHistoryReason_${reason}`));
  return (
    <div className="mt-3 grid gap-4">
      {data.since.length > 0 ? (
        <ul aria-label={t('webCoachHistoryChanges')} className="grid gap-2 text-sm">
          {data.since.map((change) => (
            <li
              key={`${change.figure}-${change.from_month}-${change.to_month}`}
              className="rounded-tile bg-paper px-3 py-2 font-semibold"
            >
              {changeText(change, locale)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-slate">{t('webCoachHistoryNoChange')}</p>
      )}
      {data.snapshots.length > 0 && (
        <table className="w-full text-left text-sm">
          <caption className="sr-only">{t('webCoachHistorySnapshots')}</caption>
          <thead className="text-app-label text-slate">
            <tr>
              <th scope="col" className="py-1 font-semibold">{t('webCoachHistoryMonth')}</th>
              <th scope="col" className="py-1 font-semibold">{t('webCoachHistoryWhy')}</th>
              <th scope="col" className="py-1 text-right font-semibold">{t('webCoachProfileFixed')}</th>
              <th scope="col" className="py-1 text-right font-semibold">{t('webCoachProfileVariable')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mist">
            {data.snapshots.map((snap) => (
              <tr key={snap.id}>
                <th scope="row" className="py-1.5 font-normal">{formatMonth(snap.month, locale)}</th>
                <td className="py-1.5">{reasonWord(snap.reason)}</td>
                <td className="tabular py-1.5 text-right">{formatInr(snap.fixed_costs)}</td>
                <td className="tabular py-1.5 text-right">{formatInr(snap.variable_spending)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      <MoneySources facts={uniqueFacts(data.facts)} />
    </div>
  );
}

const OVERRIDE_KEYS: readonly ProfileOverrideKey[] = ['income', 'rent', 'emergency_fund_target_months'];
const NUMBER = /^\d{1,10}(\.\d{1,2})?$/;

function OverridesDialog({ data, onClose }: { data: MoneyProfile; onClose: () => void }) {
  const { t } = useI18n();
  const toast = useToast();
  const client = useQueryClient();
  const formId = useId();
  const initial = Object.fromEntries(OVERRIDE_KEYS.map((key) => [key, data.overrides[key]?.value.replace(/\.0+$/, '') ?? ''])) as Record<
    ProfileOverrideKey,
    string
  >;
  const [values, setValues] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const rent = data.fixed_costs.by_category.find((row) => row.category === 'rent' && row.source !== 'user_input');
  const computed: Record<ProfileOverrideKey, string> = {
    income: formatInr(data.income.average_credits),
    rent: formatInr(rent?.amount),
    emergency_fund_target_months: data.overrides.emergency_fund_target_months ? '' : data.emergency_fund.target_months.replace(/\.0+$/, ''),
  };

  const save = useMutation({
    mutationFn: (patch: ProfilePatch) => api.updateProfile(patch),
    onSuccess: (profile) => {
      client.setQueryData(PROFILE_KEY, profile);
      for (const key of ['profile-history', 'budget', 'plan-simulate']) void client.invalidateQueries({ queryKey: [key] });
      toast(t('webCoachProfileSaved'), 'good');
      onClose();
    },
    onError: (failure) => setError(errorMessage(failure, t('errorGeneric'))),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const patch: ProfilePatch = {};
    for (const key of OVERRIDE_KEYS) {
      const value = values[key].replace(/[,\s₹]/g, '');
      if (value === initial[key]) continue;
      if (value && !NUMBER.test(value)) {
        setError(t('webCoachAmountError'));
        return;
      }
      patch[key] = value || null;
    }
    setError(null);
    if (Object.keys(patch).length === 0) onClose();
    else save.mutate(patch);
  }

  const field = (key: ProfileOverrideKey, label: string, hint: string) => (
    <Field label={label} hint={hint}>
      {(props) => (
        <Input
          {...props}
          name={key}
          inputMode="decimal"
          autoComplete="off"
          value={values[key]}
          placeholder={computed[key]}
          onChange={(event) => setValues((current) => ({ ...current, [key]: event.target.value }))}
        />
      )}
    </Field>
  );

  return (
    <Dialog
      open
      onClose={onClose}
      title={t('webCoachProfileEditTitle')}
      footer={
        <>
          <Button variant="secondary" onClick={onClose}>
            {t('cancel')}
          </Button>
          <Button type="submit" form={formId} loading={save.isPending}>
            {t('save')}
          </Button>
        </>
      }
    >
      <p className="mb-4 text-sm text-slate">{t('webCoachProfileEditIntro')}</p>
      {error && (
        <p role="alert" className="mb-4 rounded-card bg-red-soft p-3 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
      <form id={formId} noValidate onSubmit={submit} className="grid gap-4">
        {field('income', t('webCoachProfileFieldIncome'), t('webCoachProfileFieldHint'))}
        {field('rent', t('webCoachProfileFieldRent'), t('webCoachProfileFieldHint'))}
        {field('emergency_fund_target_months', t('webCoachProfileFieldTarget'), t('webCoachProfileFieldTargetHint'))}
      </form>
    </Dialog>
  );
}