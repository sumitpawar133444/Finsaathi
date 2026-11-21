// /app/budget: the monthly plan per category (FinSaathi Coach C6). It starts from the 3-month averages rounded by
// config/rules/budget.yaml; the user changes the amounts and the server checks the plan against income, fixed costs
// and goal contributions. Totals, the check and its warning are the server's own (AGENTS rules 1 and 2).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CircleAlert, PiggyBank } from 'lucide-react';
import { useId, useState, type FormEvent } from 'react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import type { Budget as BudgetView } from '../../api/types';
import { useCategoryName } from '../../components/coachLook';
import { FactList } from '../../components/domain';
import { useToast } from '../../components/feedback';
import { Kpi, planFactFormat } from '../../components/moneyLook';
import { NeedsList, isNegative, uniqueFacts } from '../../components/planLook';
import { Button, EmptyState, ErrorState, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { Panel, StatusPill, dsButton } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

const BUDGET_KEY = ['budget'] as const;
const AMOUNT = /^\d{1,10}(\.\d{1,2})?$/;

export function Budget() {
  const { t } = useI18n();
  useTitle(t('webCoachNavBudget'));
  const budget = useQuery({ queryKey: BUDGET_KEY, queryFn: api.budget });
  return (
    <div>
      <PageHeader
        title={t('webCoachNavBudget')}
        description={t('webCoachBudgetIntro')}
        actions={
          <Link to="/app/profile-money" className={dsButton('ghost', 'sm')}>
            {t('webCoachNavProfile')}
          </Link>
        }
      />
      {budget.isPending ? (
        <SkeletonCards count={2} />
      ) : budget.isError ? (
        <ErrorState error={budget.error} onRetry={() => void budget.refetch()} />
      ) : (
        <BudgetBody data={budget.data} />
      )}
    </div>
  );
}

function BudgetBody({ data }: { data: BudgetView }) {
  const { t, locale } = useI18n();
  const shown = uniqueFacts(data.facts);
  /** The warning in the user's language when its figure is a fact we can name; else the server's text. */
  const warningText = (warning: BudgetView['warnings'][number]) => {
    const amount = data.facts.find((fact) => fact.key === warning.fact_key)?.value;
    return warning.code === 'plan_over_income' && typeof amount === 'string'
      ? t('webCoachBudgetWarnOver', { amount: formatInr(amount) })
      : warning.text;
  };
  return (
    <div className="grid gap-5">
      <NeedsList needs={data.needs} />
      {data.warnings.length > 0 && (
        <div role="alert" className="flex items-start gap-3 rounded-panel bg-amber-wash p-4 text-amber-ink">
          <CircleAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
          <ul className="grid gap-1 text-ink">
            {data.warnings.map((warning) => (
              <li key={warning.code}>{warningText(warning)}</li>
            ))}
          </ul>
        </div>
      )}
      {data.check && (
        <Panel aria-label={t('webCoachBudgetCheck')} title={t('webCoachBudgetCheck')} subtitle={t('webCoachBudgetCheckSub')}>
          <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
            <Kpi label={t('webCoachProfileIncome')} value={formatInr(data.check.income)} />
            <Kpi label={t('webCoachProfileFixed')} value={formatInr(data.check.fixed)} />
            <Kpi label={t('webCoachBudgetTotal')} value={formatInr(data.check.plan)} />
            <Kpi label={t('webCoachBudgetGoals')} value={formatInr(data.check.goal_contributions)} />
            <Kpi
              label={t('webCoachBudgetLeftOver')}
              value={formatInr(data.check.left_over)}
              tone={isNegative(data.check.left_over) ? 'red' : 'green'}
            />
          </dl>
        </Panel>
      )}
      {data.categories.length === 0 && data.unplanned.length === 0 ? (
        <EmptyState icon={<PiggyBank />} title={t('webCoachBudgetEmpty')}>
          {t('webCoachBudgetEmptyBody')}
        </EmptyState>
      ) : (
        <PlanTable key={data.categories.map((row) => `${row.category}:${row.amount}`).join('|')} data={data} />
      )}
      <details className="rounded-panel border border-mist bg-surface px-5 py-3 text-sm">
        <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webInsightsSources', { count: shown.length })}</summary>
        <p className="mt-1 text-slate">{t('webCoachRulesNote', { source: data.rules.source, date: formatDate(data.rules.last_verified, locale) })}</p>
        <FactList facts={shown} format={planFactFormat} />
      </details>
    </div>
  );
}

function plain(amount: string): string {
  return amount.replace(/\.0+$/, '');
}

function PlanTable({ data }: { data: BudgetView }) {
  const { t } = useI18n();
  const toast = useToast();
  const client = useQueryClient();
  const name = useCategoryName();
  const formId = useId();
  const rows = [
    ...data.categories.map((row) => ({ category: row.category, label: row.label, average: row.average, source: row.source, planned: true })),
    ...data.unplanned.map((row) => ({ category: row.category, label: row.label, average: row.average, source: null, planned: false })),
  ];
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(data.categories.map((row) => [row.category, plain(row.amount)])),
  );
  const [error, setError] = useState<string | null>(null);

  const save = useMutation({
    mutationFn: api.saveBudget,
    onSuccess: (saved) => {
      client.setQueryData(BUDGET_KEY, saved);
      void client.invalidateQueries({ queryKey: ['plan-simulate'] });
      toast(t('webCoachBudgetSaved'), 'good');
    },
    onError: (failure) => setError(errorMessage(failure, t('errorGeneric'))),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const lines: Array<{ category: string; amount: string }> = [];
    for (const row of rows) {
      const value = (values[row.category] ?? '').replace(/[,\s₹]/g, '');
      if (!value) continue;
      if (!AMOUNT.test(value)) {
        setError(t('webCoachBudgetAmountError', { category: name(row.label, row.category) }));
        return;
      }
      lines.push({ category: row.category, amount: value });
    }
    setError(null);
    save.mutate(lines);
  }

  return (
    <Panel aria-label={t('webCoachBudgetPlanTitle')} title={t('webCoachBudgetPlanTitle')} subtitle={t('webCoachBudgetPlanSub')}>
      {error && (
        <p role="alert" className="mt-3 rounded-card bg-red-soft p-3 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
      <form id={formId} noValidate onSubmit={submit}>
        <table className="mt-3 w-full text-left text-sm">
          <caption className="sr-only">{t('webCoachBudgetPlanTitle')}</caption>
          <thead className="text-app-label text-slate">
            <tr>
              <th scope="col" className="py-2 font-semibold">{t('webCoachBudgetCategory')}</th>
              <th scope="col" className="py-2 text-right font-semibold">{t('webCoachBudgetAverage')}</th>
              <th scope="col" className="w-40 py-2 pl-3 font-semibold">{t('webCoachBudgetPlan')}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mist">
            {rows.map((row) => {
              const label = name(row.label, row.category);
              return (
                <tr key={row.category}>
                  <th scope="row" className="py-2 font-semibold">
                    <span className="flex flex-wrap items-center gap-2">
                      {label}
                      {row.source === 'default' && (
                        <StatusPill tone="slate" className="h-6 px-2 text-[11.5px]">
                          {t('webCoachBudgetSuggested')}
                        </StatusPill>
                      )}
                      {!row.planned && (
                        <StatusPill tone="slate" className="h-6 px-2 text-[11.5px]">
                          {t('webCoachBudgetNotPlanned')}
                        </StatusPill>
                      )}
                    </span>
                  </th>
                  <td className="tabular py-2 text-right text-slate">{row.average ? formatInr(row.average) : '—'}</td>
                  <td className="py-2 pl-3">
                    <input
                      aria-label={t('webCoachBudgetPlanFor', { category: label })}
                      inputMode="decimal"
                      autoComplete="off"
                      className="tabular block w-full rounded-tile border-0 bg-white px-3 py-2 text-right ring-1 ring-mist ring-inset focus:ring-2 focus:ring-cyan-ink focus:outline-none"
                      value={values[row.category] ?? ''}
                      placeholder={row.planned ? '' : t('webCoachBudgetAddPlaceholder')}
                      onChange={(event) => setValues((current) => ({ ...current, [row.category]: event.target.value }))}
                    />
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm">
            {t('webCoachBudgetSavedTotal', { amount: formatInr(data.total) })}
            <span className="block text-app-label text-slate">{t('webCoachBudgetTotalNote')}</span>
          </p>
          <Button type="submit" loading={save.isPending}>
            {t('webCoachBudgetSave')}
          </Button>
        </div>
      </form>
    </Panel>
  );
}
