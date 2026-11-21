// /app/plan: the "What if…" planner (FinSaathi Coach C7, docs/COACH_BUILD_PLAN.md). The user picks changes (cut a
// category, a fixed cost or income change, a one-off, a goal contribution, a paused subscription); the server models
// them against the baseline (core/decision/scenarios.py) and returns free cash, emergency-fund months, each goal's
// finish date and the 30-day balance. The controls only send parameters: every figure is the server's, with its
// source (AGENTS rules 1 and 2), and everything here is labelled modelling, not advice.
// ?scenarios=<JSON list> fills the builder in (the chat's "Open the planner").

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Plus, Trash2, X } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { useSearchParams } from 'react-router';

import { api, isPlanUnavailable } from '../../api/endpoints';
import type {
  Compared,
  LocalisedLabel,
  MoneyFact,
  OnTrackPlan,
  PlanSimulation,
  PlanUnavailable,
  ProfileGoal,
  RulesSource,
  ScenarioSpec,
  ScenarioType,
  ThirtyDayRun,
} from '../../api/types';
import { BalanceChart, useShortDay, type ChartMarker } from '../../components/BalanceChart';
import { FactList } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { planFactFormat } from '../../components/moneyLook';
import {
  GoalTimeline,
  ModellingLabel,
  NeedsList,
  SCENARIO_TYPES,
  cleanGoalId,
  isNegative,
  isShort,
  scenariosFromQuery,
  signed,
  uniqueFacts,
  useCategoryNames,
  useMonthsChange,
  useScenarioText,
} from '../../components/planLook';
import { Button, ErrorState, Field, Input, PageHeader, Select, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { DsButton, Panel, StatusPill, cx } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth } from '../../lib/format';

const AMOUNT = /^\d{1,10}(\.\d{1,2})?$/;
const SIGNED_AMOUNT = /^-?\d{1,10}(\.\d{1,2})?$/;
const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;
const SAVED_KEY = ['plan-scenarios'] as const;

export function Plan() {
  const { t } = useI18n();
  useTitle(t('webCoachNavPlan'));
  const [params] = useSearchParams();
  const query = params.get('scenarios');
  const allocate = cleanGoalId(params.get('allocate_to'));
  return (
    <div>
      <PageHeader title={t('webCoachNavPlan')} description={t('webCoachPlanIntro')} />
      <PlanBody key={`${query ?? ''}|${allocate ?? ''}`} initial={scenariosFromQuery(query)} initialAllocate={allocate} />
    </div>
  );
}

/** Names for categories, goals and subscriptions, from the views the user already has. */
function usePlanNames() {
  const profile = useQuery({ queryKey: ['profile'], queryFn: api.profile });
  const budget = useQuery({ queryKey: ['budget'], queryFn: api.budget });
  const subscriptions = useQuery({ queryKey: ['subscriptions'], queryFn: api.subscriptions });
  const spending: Array<{ category: string; label: LocalisedLabel }> = [
    ...(budget.data?.categories ?? []),
    ...(budget.data?.unplanned ?? []),
    ...(profile.data?.variable_spending.by_category ?? []),
  ];
  const fixed = profile.data?.fixed_costs.by_category ?? [];
  const category = useCategoryNames([...spending, ...fixed]);
  const goals = profile.data?.goals ?? [];
  const subs = (subscriptions.data?.subscriptions ?? []).filter((sub) => sub.counted_in_totals);
  const goal = (id: string | undefined) => goals.find((row) => row.id === id)?.name ?? '';
  const subscription = (id: string | undefined) => subs.find((row) => row.id === id)?.merchant ?? '';
  return {
    category,
    goal,
    subscription,
    goals,
    subs,
    spendingCategories: [...new Set(spending.map((row) => row.category))],
    fixedCategories: fixed.map((row) => row.category),
    describe: useScenarioText({ category, goal, subscription }),
  };
}

type Names = ReturnType<typeof usePlanNames>;

function PlanBody({ initial, initialAllocate }: { initial: ScenarioSpec[]; initialAllocate: string | null }) {
  const { t } = useI18n();
  const names = usePlanNames();
  const [changes, setChanges] = useState<ScenarioSpec[]>(initial);
  const [allocateTo, setAllocateTo] = useState<string | null>(initial.length > 0 ? initialAllocate : null);
  const simulate = useMutation({
    mutationKey: ['plan-simulate'],
    mutationFn: ({ scenarios, allocate }: { scenarios: ScenarioSpec[]; allocate: string | null }) => api.simulatePlan(scenarios, allocate),
  });

  const prefilled = useRef(false);
  useEffect(() => {
    if (prefilled.current || initial.length === 0) return;
    prefilled.current = true;
    simulate.mutate({ scenarios: initial, allocate: initialAllocate });
  }, []);

  function run(scenarios: ScenarioSpec[], allocate: string | null) {
    setChanges(scenarios);
    setAllocateTo(allocate);
    simulate.mutate({ scenarios, allocate });
  }

  return (
    <div className="grid gap-5">
      <Panel aria-label={t('webCoachPlanBuilder')} title={t('webCoachPlanBuilder')} subtitle={t('webCoachPlanBuilderSub')}>
        {changes.length > 0 ? (
          <ul aria-label={t('webCoachPlanChanges')} className="mt-3 flex flex-wrap gap-2">
            {changes.map((spec, i) => {
              const text = names.describe(spec);
              return (
                <li key={`${i}-${text}`} className="inline-flex items-center gap-1 rounded-full bg-cyan-wash py-1 pr-1 pl-3 text-sm font-semibold text-cyan-ink">
                  {text}
                  <button
                    type="button"
                    aria-label={t('webCoachPlanRemove', { change: text })}
                    className="grid size-7 place-items-center rounded-full hover:bg-white"
                    onClick={() => setChanges((current) => current.filter((_, at) => at !== i))}
                  >
                    <X size={14} aria-hidden />
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-slate">{t('webCoachPlanNoChanges')}</p>
        )}
        <AddChange names={names} onAdd={(spec) => setChanges((current) => [...current, spec].slice(0, 20))} />
        <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-mist pt-4">
          {names.goals.length > 0 && (
            <div className="min-w-[14rem] flex-1">
              <Field label={t('webCoachPlanAllocate')} hint={t('webCoachPlanAllocateHint')}>
                {(props) => (
                  <Select {...props} value={allocateTo ?? ''} onChange={(event) => setAllocateTo(event.target.value || null)}>
                    <option value="">{t('webCoachPlanAllocateDefault')}</option>
                    {names.goals.map((goal) => (
                      <option key={goal.id} value={goal.id}>
                        {goal.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </div>
          )}
          <Button disabled={changes.length === 0} loading={simulate.isPending} onClick={() => simulate.mutate({ scenarios: changes, allocate: allocateTo })}>
            {t('webCoachPlanSimulate')}
          </Button>
        </div>
      </Panel>

      {simulate.isPending ? (
        <SkeletonCards count={2} />
      ) : simulate.isError ? (
        <ErrorState error={simulate.error} />
      ) : simulate.data ? (
        isPlanUnavailable(simulate.data) ? (
          <Unavailable data={simulate.data} />
        ) : (
          <SimulationResult data={simulate.data} names={names} changes={changes} allocateTo={allocateTo} />
        )
      ) : null}

      <SavedScenarios names={names} onLoad={run} />
      <OnTrackPanel goals={names.goals} names={names} onTry={run} />
    </div>
  );
}

function Unavailable({ data }: { data: PlanUnavailable }) {
  return (
    <div className="grid gap-3">
      <p role="alert" className="rounded-panel bg-amber-wash p-4 text-sm text-ink">
        {data.detail}
      </p>
      <NeedsList needs={data.needs} />
    </div>
  );
}

// --- adding a change ----------------------------------------------------------------------------------------------

interface Draft {
  type: ScenarioType;
  category: string;
  pct: string;
  delta: string;
  amount: string;
  month: string;
  from_month: string;
  label: string;
  direction: 'expense' | 'income';
  goal_id: string;
  subscription_id: string;
}

const EMPTY_DRAFT: Draft = {
  type: 'category_change',
  category: '',
  pct: '-10',
  delta: '',
  amount: '',
  month: '',
  from_month: '',
  label: '',
  direction: 'expense',
  goal_id: '',
  subscription_id: '',
};

function clean(value: string): string {
  return value.replace(/[,\s₹]/g, '');
}

function AddChange({ names, onAdd }: { names: Names; onAdd: (spec: ScenarioSpec) => void }) {
  const { t } = useI18n();
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [error, setError] = useState<string | null>(null);
  const sliderId = useId();
  const set = <K extends keyof Draft>(key: K, value: Draft[K]) => setDraft((current) => ({ ...current, [key]: value }));
  const fromMonth = draft.from_month && MONTH.test(draft.from_month) ? { from_month: draft.from_month } : {};

  function build(): ScenarioSpec | string {
    const delta = clean(draft.delta);
    const amount = clean(draft.amount);
    switch (draft.type) {
      case 'category_change':
        if (!draft.category) return t('webCoachPlanPickCategory');
        if (!/^-?\d{1,3}$/.test(draft.pct) || /^-?0$/.test(draft.pct)) return t('webCoachPlanPickPct');
        return { type: 'category_change', category: draft.category, pct: draft.pct, ...fromMonth };
      case 'fixed_cost_change':
        if (!draft.category) return t('webCoachPlanPickCategory');
        if (!SIGNED_AMOUNT.test(delta)) return t('webCoachAmountError');
        return { type: 'fixed_cost_change', category: draft.category, delta, ...fromMonth };
      case 'income_change':
        if (!SIGNED_AMOUNT.test(delta)) return t('webCoachAmountError');
        return { type: 'income_change', delta, ...fromMonth };
      case 'one_off':
        if (!AMOUNT.test(amount)) return t('webCoachAmountError');
        if (!MONTH.test(draft.month)) return t('webCoachPlanPickMonth');
        return { type: 'one_off', amount, month: draft.month, direction: draft.direction, ...(draft.label.trim() ? { label: draft.label.trim().slice(0, 80) } : {}) };
      case 'contribution_change':
        if (!draft.goal_id) return t('webCoachPlanPickGoal');
        if (!AMOUNT.test(amount)) return t('webCoachAmountError');
        return { type: 'contribution_change', goal_id: draft.goal_id, amount };
      case 'pause_subscription':
        if (!draft.subscription_id) return t('webCoachPlanPickSubscription');
        return { type: 'pause_subscription', subscription_id: draft.subscription_id, ...fromMonth };
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const built = build();
    if (typeof built === 'string') {
      setError(built);
      return;
    }
    setError(null);
    onAdd(built);
    setDraft({ ...EMPTY_DRAFT, type: draft.type });
  }

  const categorySelect = (options: string[]) => (
    <Field label={t('webCoachBudgetCategory')}>
      {(props) => (
        <Select {...props} value={draft.category} onChange={(event) => set('category', event.target.value)}>
          <option value="">{t('webCoachPlanChoose')}</option>
          {options.map((id) => (
            <option key={id} value={id}>
              {names.category(id)}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );
  const amountField = (key: 'delta' | 'amount', label: string, hint?: string) => (
    <Field label={label} hint={hint}>
      {(props) => <Input {...props} inputMode="decimal" autoComplete="off" value={draft[key]} onChange={(event) => set(key, event.target.value)} />}
    </Field>
  );
  const monthField = (key: 'month' | 'from_month', label: string, hint?: string) => (
    <Field label={label} hint={hint}>
      {(props) => <Input {...props} type="month" placeholder="2027-04" value={draft[key]} onChange={(event) => set(key, event.target.value)} />}
    </Field>
  );

  const typeOptions = SCENARIO_TYPES.filter(
    (type) => (type !== 'contribution_change' || names.goals.length > 0) && (type !== 'pause_subscription' || names.subs.length > 0),
  );

  return (
    <form noValidate onSubmit={submit} aria-label={t('webCoachPlanAdd')} className="mt-4 grid gap-4 rounded-tile bg-paper p-4">
      {error && (
        <p role="alert" className="rounded-card bg-red-soft p-3 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t('webCoachPlanType')}>
          {(props) => (
            <Select {...props} value={draft.type} onChange={(event) => setDraft({ ...EMPTY_DRAFT, type: event.target.value as ScenarioType })}>
              {typeOptions.map((type) => (
                <option key={type} value={type}>
                  {t(`webCoachPlanType_${type}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {draft.type === 'category_change' && categorySelect(names.spendingCategories)}
        {draft.type === 'fixed_cost_change' && categorySelect(names.fixedCategories)}
        {draft.type === 'contribution_change' && (
          <Field label={t('webCoachPlanGoal')}>
            {(props) => (
              <Select {...props} value={draft.goal_id} onChange={(event) => set('goal_id', event.target.value)}>
                <option value="">{t('webCoachPlanChoose')}</option>
                {names.goals.map((goal) => (
                  <option key={goal.id} value={goal.id}>
                    {goal.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        {draft.type === 'pause_subscription' && (
          <Field label={t('webCoachPlanSubscription')}>
            {(props) => (
              <Select {...props} value={draft.subscription_id} onChange={(event) => set('subscription_id', event.target.value)}>
                <option value="">{t('webCoachPlanChoose')}</option>
                {names.subs.map((sub) => (
                  <option key={sub.id} value={sub.id}>
                    {sub.merchant}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
      </div>
      {draft.type === 'category_change' && (
        <div>
          <label htmlFor={sliderId} className="flex items-baseline justify-between gap-3 text-sm font-semibold">
            {t('webCoachPlanPct')}
            <output htmlFor={sliderId} className="tabular text-lg">
              {signed(draft.pct, 'pct')}
            </output>
          </label>
          <input
            id={sliderId}
            type="range"
            min={-100}
            max={100}
            step={5}
            value={draft.pct}
            aria-valuetext={signed(draft.pct, 'pct')}
            onChange={(event) => set('pct', event.target.value)}
            className="mt-2 w-full accent-[var(--color-cyan-ink)]"
          />
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        {draft.type === 'fixed_cost_change' && amountField('delta', t('webCoachPlanDelta'), t('webCoachPlanDeltaHint'))}
        {draft.type === 'income_change' && amountField('delta', t('webCoachPlanIncomeDelta'), t('webCoachPlanDeltaHint'))}
        {draft.type === 'one_off' && (
          <>
            {amountField('amount', t('webCoachPlanOneOffAmount'))}
            {monthField('month', t('webCoachPlanMonth'))}
            <Field label={t('webCoachPlanDirection')}>
              {(props) => (
                <Select {...props} value={draft.direction} onChange={(event) => set('direction', event.target.value as Draft['direction'])}>
                  <option value="expense">{t('webCoachPlanDirectionExpense')}</option>
                  <option value="income">{t('webCoachPlanDirectionIncome')}</option>
                </Select>
              )}
            </Field>
            <Field label={t('webCoachPlanLabel')}>
              {(props) => <Input {...props} maxLength={80} autoComplete="off" value={draft.label} onChange={(event) => set('label', event.target.value)} />}
            </Field>
          </>
        )}
        {draft.type === 'contribution_change' && amountField('amount', t('webCoachPlanNewContribution'))}
        {['category_change', 'fixed_cost_change', 'income_change', 'pause_subscription'].includes(draft.type) &&
          monthField('from_month', t('webCoachPlanFromMonth'), t('webCoachPlanFromMonthHint'))}
      </div>
      <div>
        <DsButton type="submit" variant="ghost" size="sm" icon={<Plus size={16} aria-hidden />}>
          {t('webCoachPlanAdd')}
        </DsButton>
      </div>
    </form>
  );
}

// --- the result ---------------------------------------------------------------------------------------------------

function Sources({ facts, rules }: { facts: MoneyFact[]; rules: RulesSource }) {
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

function CompareRow({ label, value, as }: { label: string; value: Compared; as: 'inr' | 'plain' }) {
  const show = (text: string) => (as === 'inr' ? formatInr(text) : text.replace(/\.0+$/, ''));
  return (
    <tr>
      <th scope="row" className="py-2 pr-3 font-normal">
        {label}
      </th>
      <td className={cx('tabular py-2 text-right', isNegative(value.baseline) && 'text-red-ink')}>{show(value.baseline)}</td>
      <td className={cx('tabular py-2 text-right font-semibold', isNegative(value.scenario) && 'text-red-ink')}>{show(value.scenario)}</td>
      <td className="tabular py-2 text-right">{signed(value.delta, as)}</td>
    </tr>
  );
}

function Th({ children, right }: { children: ReactNode; right?: boolean }) {
  return (
    <th scope="col" className={cx('py-2 font-semibold', right && 'text-right')}>
      {children}
    </th>
  );
}

function SimulationResult({
  data,
  names,
  changes,
  allocateTo,
}: {
  data: PlanSimulation;
  names: Names;
  changes: ScenarioSpec[];
  allocateTo: string | null;
}) {
  const { t, locale } = useI18n();
  const monthsChange = useMonthsChange();
  const month = (value: string | null | undefined) => formatMonth(value, locale);
  const s = data.summary;
  return (
    <section aria-label={t('webCoachPlanResult')} className="grid gap-5">
      <ModellingLabel disclosure={data.disclosure} className="rounded-panel bg-surface p-4" />
      <Panel aria-label={t('webCoachPlanCompare')} title={t('webCoachPlanCompare')} subtitle={t('webCoachPlanCompareSub', { months: data.horizon_months })}>
        <table className="mt-3 w-full text-left text-sm">
          <caption className="sr-only">{t('webCoachPlanCompare')}</caption>
          <thead className="text-app-label text-slate">
            <tr>
              <Th>{t('webCoachPlanFigure')}</Th>
              <Th right>{t('webCoachPlanBaseline')}</Th>
              <Th right>{t('webCoachPlanScenario')}</Th>
              <Th right>{t('webCoachPlanChange')}</Th>
            </tr>
          </thead>
          <tbody className="divide-y divide-mist">
            <CompareRow label={t('webCoachPlanFreeCashIn', { month: month(s.first_month) })} value={s.free_cash_first_month} as="inr" />
            {s.change_month && s.change_month !== s.first_month && (
              <CompareRow label={t('webCoachPlanFreeCashFrom', { month: month(s.change_month) })} value={s.free_cash_change_month} as="inr" />
            )}
            <CompareRow label={t('webCoachPlanFundNow')} value={s.emergency_months_now} as="plain" />
            <CompareRow label={t('webCoachPlanFundEnd', { month: month(s.last_month) })} value={s.emergency_months_end} as="plain" />
            <CompareRow label={t('webCoachPlanBankEnd', { month: month(s.last_month) })} value={s.liquid_end} as="inr" />
          </tbody>
        </table>
      </Panel>

      {data.goals.length > 0 && (
        <Panel aria-label={t('webCoachPlanGoals')} title={t('webCoachPlanGoals')} subtitle={t('webCoachPlanGoalsSub')}>
          <div className="overflow-x-auto">
            <table className="mt-3 w-full min-w-[36rem] text-left text-sm">
              <caption className="sr-only">{t('webCoachPlanGoals')}</caption>
              <thead className="text-app-label text-slate">
                <tr>
                  <Th>{t('webCoachPlanGoal')}</Th>
                  <Th right>{t('webCoachPlanNeeded')}</Th>
                  <Th right>{t('webCoachPlanToGoal')}</Th>
                  <Th right>{t('webCoachPlanFinishBaseline')}</Th>
                  <Th right>{t('webCoachPlanFinishScenario')}</Th>
                  <Th right>{t('webCoachPlanChange')}</Th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mist">
                {data.goals.map((goal) => (
                  <tr key={goal.goal_id}>
                    <th scope="row" className="py-2 pr-3 font-semibold">
                      {goal.name}
                      {goal.target_date && (
                        <span className="block text-app-label font-normal text-slate">{t('webCoachPlanBy', { date: month(goal.target_date) })}</span>
                      )}
                    </th>
                    <td className="tabular py-2 text-right">{goal.required_monthly ? formatInr(goal.required_monthly) : '—'}</td>
                    <td className="tabular py-2 text-right">
                      {formatInr(goal.baseline.monthly ?? goal.contribution)} → {formatInr(goal.scenario.monthly ?? goal.contribution)}
                      {goal.monthly_month && (
                        <span className="block text-app-label font-normal text-slate">{t('webCoachPlanToGoalIn', { month: month(goal.monthly_month) })}</span>
                      )}
                    </td>
                    <td className="tabular py-2 text-right">{month(goal.baseline.expected_completion) || '—'}</td>
                    <td className="tabular py-2 text-right font-semibold">{month(goal.scenario.expected_completion) || '—'}</td>
                    <td className="py-2 text-right">
                      <StatusPill tone={goal.delta_months === null || goal.delta_months === 0 ? 'slate' : goal.delta_months < 0 ? 'green' : 'amber'}>
                        {monthsChange(goal.delta_months)}
                      </StatusPill>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <GoalTimeline goals={data.goals} today={data.as_of} />
        </Panel>
      )}

      <ThirtyDays data={data} />
      <NeedsList needs={data.needs.filter((need) => need.key !== 'thirty_day' || !data.thirty_day)} />
      <SaveScenario changes={changes} allocateTo={allocateTo} names={names} />
      <Sources facts={data.facts} rules={data.rules} />
    </section>
  );
}

function ThirtyDays({ data }: { data: PlanSimulation }) {
  const { t, locale } = useI18n();
  const short = useShortDay();
  const run = data.thirty_day;
  if (!run) return null;
  const day = (date: string) => formatDate(date, locale);
  const baselineShort = isShort(run.baseline.shortfall);
  const scenarioShort = isShort(run.scenario.shortfall);
  const line = (shortfall: ThirtyDayRun['shortfall']) =>
    shortfall && isShort(shortfall)
      ? shortfall.first_date
        ? t('webCoachPlanShortfall', { amount: formatInr(shortfall.amount), date: day(shortfall.first_date), lowest: day(shortfall.lowest_date) })
        : t('webCoachPlanShortfallLowest', { amount: formatInr(shortfall.amount), lowest: day(shortfall.lowest_date) })
      : t('webCoachPlanThirtyClear');
  const days = run.scenario.days;
  const markers: ChartMarker[] = [];
  const first = scenarioShort ? days.findIndex((d) => d.date === run.scenario.shortfall!.lowest_date) : -1;
  if (first >= 0) markers.push({ index: first, tone: 'red', label: t('webCoachPlanChartLow', { amount: formatInr(run.scenario.shortfall!.lowest_balance), date: short(days[first].date) }) });
  return (
    <Panel aria-label={t('webCoachPlanThirty')} title={t('webCoachPlanThirty')} subtitle={t('webCoachPlanThirtySub', { from: day(run.from), to: day(run.to) })}>
      <dl className="mt-3 grid gap-3 sm:grid-cols-2">
        <div className="rounded-tile bg-paper p-3">
          <dt className="text-app-label text-slate">{t('webCoachPlanBaseline')}</dt>
          <dd className={cx('mt-1 text-sm', baselineShort && 'text-red-ink')}>{line(run.baseline.shortfall)}</dd>
        </div>
        <div className="rounded-tile bg-paper p-3">
          <dt className="text-app-label text-slate">{t('webCoachPlanScenario')}</dt>
          <dd className={cx('mt-1 text-sm font-semibold', scenarioShort && 'text-red-ink')}>{line(run.scenario.shortfall)}</dd>
        </div>
      </dl>
      {days.length > 1 && (
        <BalanceChart
          days={days}
          title={t('webCoachPlanThirty')}
          description={line(run.scenario.shortfall)}
          markers={markers}
          sourcesLabel={t('webWhatIfChartSources')}
          sources={<p className="mt-2">{t('webCoachPlanThirtyAccount', { account: run.account.masked_number.slice(-4), date: day(run.account.as_of) })}</p>}
        />
      )}
    </Panel>
  );
}

// --- saved scenarios ----------------------------------------------------------------------------------------------

function SaveScenario({ changes, allocateTo, names }: { changes: ScenarioSpec[]; allocateTo: string | null; names: Names }) {
  const { t } = useI18n();
  const toast = useToast();
  const client = useQueryClient();
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const save = useMutation({
    mutationFn: () => api.saveScenario({ name: name.trim(), scenarios: changes, allocate_to: allocateTo ?? undefined }),
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: SAVED_KEY });
      toast(t('webCoachPlanSaved', { name: name.trim() }), 'good');
      setName('');
    },
    onError: (failure) => setError(errorMessage(failure, t('errorGeneric'))),
  });
  if (changes.length === 0) return null;
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setError(t('webCoachPlanNameError'));
      return;
    }
    setError(null);
    save.mutate();
  }
  return (
    <Panel aria-label={t('webCoachPlanSaveTitle')} title={t('webCoachPlanSaveTitle')} subtitle={changes.map(names.describe).join(' · ')}>
      <form noValidate onSubmit={submit} className="mt-3 flex flex-wrap items-end gap-3">
        <div className="min-w-[14rem] flex-1">
          <Field label={t('webCoachPlanName')} error={error}>
            {(props) => <Input {...props} maxLength={80} autoComplete="off" value={name} onChange={(event) => setName(event.target.value)} />}
          </Field>
        </div>
        <Button type="submit" variant="secondary" loading={save.isPending}>
          {t('webCoachPlanSave')}
        </Button>
      </form>
    </Panel>
  );
}

function SavedScenarios({ names, onLoad }: { names: Names; onLoad: (scenarios: ScenarioSpec[], allocate: string | null) => void }) {
  const { t, locale } = useI18n();
  const confirm = useConfirm();
  const toast = useToast();
  const client = useQueryClient();
  const saved = useQuery({ queryKey: SAVED_KEY, queryFn: api.savedScenarios });
  const remove = useMutation({
    mutationFn: api.deleteScenario,
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: SAVED_KEY });
      toast(t('webCoachPlanDeleted'), 'good');
    },
    onError: (failure) => toast(errorMessage(failure, t('errorGeneric')), 'bad'),
  });
  const list = saved.data?.scenarios ?? [];
  return (
    <Panel aria-label={t('webCoachPlanSavedTitle')} title={t('webCoachPlanSavedTitle')}>
      {saved.isPending ? (
        <SkeletonCards count={1} />
      ) : saved.isError ? (
        <ErrorState error={saved.error} onRetry={() => void saved.refetch()} />
      ) : list.length === 0 ? (
        <p className="mt-2 text-sm text-slate">{t('webCoachPlanSavedEmpty')}</p>
      ) : (
        <ul aria-label={t('webCoachPlanSavedTitle')} className="mt-2 divide-y divide-mist">
          {list.map((row) => (
            <li key={row.id} className="flex flex-wrap items-center gap-3 py-3">
              <div className="min-w-0 flex-1">
                <h3 className="font-semibold break-words">{row.name}</h3>
                <p className="text-app-label text-slate">
                  {row.scenarios.map(names.describe).join(' · ')} · {formatDate(row.created_at, locale)}
                </p>
              </div>
              <DsButton variant="ghost" size="sm" aria-label={t('webCoachPlanLoad', { name: row.name })} onClick={() => onLoad(row.scenarios, row.allocate_to)}>
                {t('webCoachPlanLoadShort')}
              </DsButton>
              <DsButton
                variant="danger"
                size="sm"
                aria-label={t('webCoachPlanDelete', { name: row.name })}
                icon={<Trash2 size={16} aria-hidden />}
                disabled={remove.isPending}
                onClick={async () => {
                  const ok = await confirm({
                    title: t('webCoachPlanDeleteTitle', { name: row.name }),
                    body: t('webCoachPlanDeleteBody'),
                    confirmLabel: t('webCoachPlanDeleteShort'),
                    danger: true,
                  });
                  if (ok) remove.mutate(row.id);
                }}
              />
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

// --- the goal planner ---------------------------------------------------------------------------------------------

function OnTrackPanel({
  goals,
  names,
  onTry,
}: {
  goals: ProfileGoal[];
  names: Names;
  onTry: (scenarios: ScenarioSpec[], allocate: string | null) => void;
}) {
  const { t } = useI18n();
  const [goalId, setGoalId] = useState<string | null>(null);
  const plan = useMutation({ mutationFn: (id: string) => api.goalOnTrack(id) });
  const dated = goals.filter((goal) => goal.target_date);
  if (dated.length === 0) return null;
  return (
    <Panel aria-label={t('webCoachPlanOnTrackTitle')} title={t('webCoachPlanOnTrackTitle')} subtitle={t('webCoachPlanOnTrackSub')}>
      <ul className="mt-2 divide-y divide-mist">
        {dated.map((goal) => (
          <li key={goal.id} className="py-3">
            <div className="flex flex-wrap items-center gap-3">
              <h3 className="min-w-0 flex-1 font-semibold">{goal.name}</h3>
              {goal.on_track !== null && (
                <StatusPill tone={goal.on_track ? 'green' : 'amber'}>{t(goal.on_track ? 'webCoachPlanOnTrack' : 'webCoachPlanOffTrack')}</StatusPill>
              )}
              <DsButton
                variant="ghost"
                size="sm"
                aria-label={t('webCoachPlanOnTrackFor', { name: goal.name })}
                disabled={plan.isPending && goalId === goal.id}
                onClick={() => {
                  setGoalId(goal.id);
                  plan.mutate(goal.id);
                }}
              >
                {t('webCoachPlanOnTrackButton')}
              </DsButton>
            </div>
            {goalId === goal.id &&
              (plan.isPending ? (
                <SkeletonCards count={1} />
              ) : plan.isError ? (
                <ErrorState error={plan.error} />
              ) : plan.data ? (
                isPlanUnavailable(plan.data) ? (
                  <Unavailable data={plan.data} />
                ) : (
                  <OnTrackResult data={plan.data} names={names} onTry={onTry} />
                )
              ) : null)}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function OnTrackResult({ data, names, onTry }: { data: OnTrackPlan; names: Names; onTry: (scenarios: ScenarioSpec[], allocate: string | null) => void }) {
  const { t, locale } = useI18n();
  const monthsChange = useMonthsChange();
  const label = useCategoryNames(data.cuts);
  const month = (value: string | null | undefined) => formatMonth(value, locale);
  const result = data.goal_result;
  return (
    <div role="region" aria-label={t('webCoachPlanOnTrackResult', { name: data.goal.name })} className="mt-3 grid gap-3 rounded-tile bg-paper p-4 text-sm">
      <ModellingLabel disclosure={data.disclosure} />
      {data.already_on_track ? (
        <p>{t('webCoachPlanAlreadyOnTrack', { amount: formatInr(data.goal.contribution) })}</p>
      ) : (
        <>
          {data.needed_extra && data.goal.target_date && (
            <p>{t('webCoachPlanNeededExtra', { amount: formatInr(data.needed_extra), date: month(data.goal.target_date) })}</p>
          )}
          {data.cuts.length > 0 && (
            <table className="w-full text-left">
              <caption className="sr-only">{t('webCoachPlanCuts')}</caption>
              <thead className="text-app-label text-slate">
                <tr>
                  <Th>{t('webCoachBudgetCategory')}</Th>
                  <Th right>{t('webCoachPlanCut')}</Th>
                  <Th right>{t('webCoachPlanCutFromTo')}</Th>
                  <Th right>{t('webCoachPlanFreesUp')}</Th>
                </tr>
              </thead>
              <tbody className="divide-y divide-mist">
                {data.cuts.map((cut) => (
                  <tr key={cut.category}>
                    <th scope="row" className="py-2 font-semibold">
                      {label(cut.category)}
                    </th>
                    <td className="tabular py-2 text-right">
                      -{cut.pct}%<span className="block text-app-label text-slate">{t('webCoachPlanCap', { pct: cut.cap_pct })}</span>
                    </td>
                    <td className="tabular py-2 text-right">
                      {formatInr(cut.before)} → {formatInr(cut.after)}
                    </td>
                    <td className="tabular py-2 text-right font-semibold">{formatInr(cut.saving)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {data.total_saving && <p className="font-semibold">{t('webCoachPlanTotalSaving', { amount: formatInr(data.total_saving) })}</p>}
          {result?.scenario.expected_completion && (
            <p>
              {t(data.possible ? 'webCoachPlanPossible' : 'webCoachPlanNotPossible', {
                date: month(result.scenario.expected_completion),
                change: monthsChange(result.delta_months),
              })}
            </p>
          )}
          {data.scenarios.length > 0 && (
            <div>
              <DsButton variant="ink" size="sm" onClick={() => onTry(data.scenarios, data.allocate_to)}>
                {t('webCoachPlanTryCuts')}
              </DsButton>
              <p className="mt-1 text-app-label text-slate">{data.scenarios.map(names.describe).join(' · ')}</p>
            </div>
          )}
        </>
      )}
      <Sources facts={data.facts} rules={data.rules} />
    </div>
  );
}
