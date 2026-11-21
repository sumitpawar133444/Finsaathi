// /app/afford: "Can I afford it?" (M11, docs/V1_TO_V2_PARITY.md §7). The verdict, the scenarios (cash, saving up,
// loans at the lender's highest published rate), the goal impact and the lenders are the API's own
// (core/decision/afford.py), each figure with its source; this page adds nothing up (AGENTS rules 1 and 2). Account
// data is used only under the `affordability` consent (AGENTS rule 4); without it the user types their numbers.
// ?item=car&price=800000&category=car (the chat's "See all options") fills the form and checks straight away.

import { useMutation, useQuery } from '@tanstack/react-query';
import { CircleAlert, CircleCheck, CircleHelp, Landmark } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router';

import { api } from '../../api/endpoints';
import {
  LOAN_CATEGORIES,
  type AffordInput,
  type AffordMoneyKey,
  type AffordResult,
  type AffordScenario,
  type LoanCategory,
} from '../../api/types';
import { FactList } from '../../components/domain';
import {
  AFFORD_TEMPLATE,
  CompactQuoteList,
  Disclaimer,
  GoalImpactLine,
  LenderLink,
  STATUS_TONE,
  hasAffordConsent,
  loanFactFormat,
  loansHref,
  useRange,
  useRateRange,
  useScenarioReason,
  useScenarioTitle,
  waitLimitMonths,
} from '../../components/loanLook';
import { Button, Field, Input, PageHeader, errorMessage, useTitle } from '../../components/ui';
import { StatusPill, cx, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatInr, formatShare } from '../../lib/format';

const AMOUNT = /^\d+(\.\d{1,2})?$/;
const MONEY_KEYS: readonly AffordMoneyKey[] = ['monthly_income', 'monthly_expenses', 'existing_emis', 'savings'];
const AMOUNT_KEYS = ['price', 'down_payment', ...MONEY_KEYS] as const;

type AmountKey = (typeof AMOUNT_KEYS)[number];
type Values = Record<'item' | AmountKey, string>;
type Errors = Partial<Record<keyof Values, string>>;

function isCategory(value: string | null): value is LoanCategory {
  return (LOAN_CATEGORIES as readonly string[]).includes(value ?? '');
}

/** What was typed, without grouping commas, spaces or ₹; the server parses and checks it. */
function amountText(text: string): string {
  return text.replace(/[,\s₹]/g, '');
}

function forInput(amount: string | null): string {
  return (amount ?? '').replace(/\.0+$/, '');
}

function valuesFromParams(params: URLSearchParams): Values {
  return {
    item: (params.get('item') ?? '').slice(0, 60),
    price: forInput(params.get('price')),
    down_payment: forInput(params.get('down_payment')),
    monthly_income: '',
    monthly_expenses: '',
    existing_emis: '',
    savings: '',
  };
}

function bodyOf(values: Values, category: LoanCategory | null): AffordInput {
  const body: AffordInput = { item: values.item.trim(), price: amountText(values.price) };
  if (category) body.category = category;
  for (const key of ['down_payment', ...MONEY_KEYS] as const) {
    const typed = amountText(values[key]);
    if (typed) body[key] = typed;
  }
  return body;
}

export function Afford() {
  const { t } = useI18n();
  useTitle(t('webAffordTitle'));
  const [params] = useSearchParams();
  const formId = useId();
  const consents = useQuery({ queryKey: ['consents'], queryFn: api.consents });
  const [values, setValues] = useState<Values>(() => valuesFromParams(params));
  const [category, setCategory] = useState<LoanCategory | null>(() => {
    const given = params.get('category');
    return isCategory(given) ? given : null;
  });
  const [errors, setErrors] = useState<Errors>({});
  const prefilled = useRef(!!params.get('item') && !!params.get('price'));
  const check = useMutation({ mutationFn: api.afford });

  const result = check.data;
  const needs = new Set(result?.needs ?? []);
  const consented = hasAffordConsent(consents.data);
  const typedMoney = MONEY_KEYS.some((key) => values[key].trim());
  const showMoney = needs.size > 0 || typedMoney || (consents.isSuccess ? !consented : consents.isError);

  function validate(): boolean {
    const found: Errors = {};
    if (!values.item.trim()) found.item = t('webAffordRequired');
    for (const key of AMOUNT_KEYS) {
      const typed = amountText(values[key]);
      if (key === 'price' && !typed) found.price = t('webAffordRequired');
      else if (typed && !AMOUNT.test(typed)) found[key] = t('webAffordNumberError');
    }
    setErrors(found);
    return Object.keys(found).length === 0;
  }

  function submit(event?: FormEvent) {
    event?.preventDefault();
    if (validate()) check.mutate(bodyOf(values, category));
  }

  useEffect(() => {
    if (!prefilled.current) return;
    prefilled.current = false;
    if (validate()) check.mutate(bodyOf(values, category));
  }, []);

  const set = (key: keyof Values) => (value: string) => {
    setValues((current) => ({ ...current, [key]: value }));
    // A category from the chat belongs to the item it came with.
    if (key === 'item') setCategory(null);
  };

  const amountField = (key: AmountKey, label: string) => (
    <Field
      label={label}
      error={errors[key]}
      hint={needs.has(key as AffordMoneyKey) && !values[key].trim() ? <b className="text-amber-ink">{t('webAffordNeeded')}</b> : undefined}
    >
      {(props) => (
        <Input {...props} name={key} inputMode="decimal" autoComplete="off" value={values[key]} onChange={(event) => set(key)(event.target.value)} />
      )}
    </Field>
  );

  return (
    <div>
      <PageHeader title={t('webAffordTitle')} description={t('webAffordIntro')} />

      <form id={formId} noValidate onSubmit={submit} className="rounded-panel border border-mist bg-surface p-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={t('webAffordItem')} hint={t('webAffordItemHint')} error={errors.item}>
            {(props) => (
              <Input {...props} name="item" maxLength={60} autoComplete="off" value={values.item} onChange={(event) => set('item')(event.target.value)} />
            )}
          </Field>
          {amountField('price', t('webAffordPrice'))}
          {amountField('down_payment', t('webAffordDown'))}
        </div>

        {showMoney && (
          <fieldset className="mt-5 border-t border-mist pt-4">
            <legend className="pt-4 text-panel-title font-[650]">{t('webAffordMoneyTitle')}</legend>
            <p className="mb-3 text-sm text-slate">{t('webAffordMoneyBody')}</p>
            <div className="grid gap-4 sm:grid-cols-2">
              {amountField('monthly_income', t('webAffordIncome'))}
              {amountField('monthly_expenses', t('webAffordExpenses'))}
              {amountField('existing_emis', t('webAffordEmis'))}
              {amountField('savings', t('webAffordSavings'))}
            </div>
            {!consented && (
              <p className="mt-4 text-sm text-slate">
                {t('webAffordUseBankBody')}{' '}
                <Link to={`/app/consents?template=${AFFORD_TEMPLATE}`} className="font-semibold text-cyan-ink hover:underline">
                  {t('webAffordUseBank')}
                </Link>
              </p>
            )}
          </fieldset>
        )}

        <div className="mt-5 flex justify-end">
          <Button type="submit" loading={check.isPending}>
            {t('webAffordCheck')}
          </Button>
        </div>
      </form>

      {check.isError && (
        <p role="alert" className="mt-6 rounded-panel bg-red-wash p-4 text-sm font-medium text-red-ink">
          {errorMessage(check.error, t('errorGeneric'))}
        </p>
      )}
      {result && !check.isPending && <ResultView result={result} />}
    </div>
  );
}

// --- the answer -------------------------------------------------------------------------------------------------

function ResultView({ result }: { result: AffordResult }) {
  const { t } = useI18n();
  const recommended = result.scenarios.find((scenario) => scenario.id === result.recommended) ?? null;
  const first = result.quotes[0];
  const waitLimit = waitLimitMonths(result.facts);
  return (
    <div className="mt-8 grid gap-6">
      <VerdictBanner result={result} recommended={recommended} />

      {recommended && (
        <section>
          <h2 className="mb-3 text-lg font-bold">{t('webAffordRecommended')}</h2>
          <ScenarioCard scenario={recommended} waitLimit={waitLimit} as="div" />
        </section>
      )}

      {result.scenarios.length > 0 && (
        <section>
          <h2 className="mb-3 text-lg font-bold">{t('webAffordAll')}</h2>
          <ul aria-label={t('webAffordAll')} className="grid gap-4 lg:grid-cols-2">
            {result.scenarios.map((scenario) => (
              <ScenarioCard key={scenario.id} scenario={scenario} waitLimit={waitLimit} recommended={scenario.id === result.recommended} />
            ))}
          </ul>
        </section>
      )}

      {result.quotes.length > 0 && (
        <section>
          <div className="mb-3 flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="text-lg font-bold">{t('webAffordQuotesTitle')}</h2>
            <Link
              to={loansHref({ category: result.category, amount: first?.principal, tenure_months: first?.tenure_months ?? result.tenure_months })}
              className="text-sm font-semibold text-cyan-ink hover:underline"
            >
              {t('webLoansCompareAll')}
            </Link>
          </div>
          <CompactQuoteList quotes={result.quotes} label={t('webAffordQuotesTitle')} />
        </section>
      )}

      <details className="rounded-panel border border-mist bg-surface px-5 py-3 text-sm">
        <summary className="cursor-pointer py-1 font-semibold text-cyan-ink">{t('webAffordSources', { count: result.facts.length })}</summary>
        <FactList facts={result.facts} format={loanFactFormat} />
      </details>
      <Disclaimer text={result.disclaimer} />
    </div>
  );
}

const VERDICT_LOOK = {
  yes: { Icon: CircleCheck, box: 'bg-green-wash text-green-ink' },
  yes_with_plan: { Icon: CircleCheck, box: 'bg-cyan-wash text-cyan-ink' },
  not_now: { Icon: CircleAlert, box: 'bg-amber-wash text-amber-ink' },
} as const;

function VerdictBanner({ result, recommended }: { result: AffordResult; recommended: AffordScenario | null }) {
  const { t } = useI18n();
  const title = useScenarioTitle();
  const headingId = useId();
  const look = result.verdict ? VERDICT_LOOK[result.verdict] : { Icon: CircleHelp, box: 'bg-[#eef2f7] text-ink' };
  const heading = result.verdict ? t(`webAffordVerdict_${result.verdict}`, { item: result.item }) : t('webAffordNeedsTitle');
  const body = !result.verdict
    ? t('webAffordNeedsBody')
    : recommended
      ? t('webAffordRecommendedPlan', { plan: title(recommended) })
      : t('webAffordNoPlan');
  return (
    <section aria-labelledby={headingId} className={cx('flex items-start gap-3 rounded-panel p-5', look.box)}>
      <look.Icon className="mt-1 size-6 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1">
        <h2 id={headingId} className="font-display text-[24px] leading-tight font-[650] wdth-86">
          {heading}
        </h2>
        <p className="mt-1 text-ink">{body}</p>
        {result.goal_impact && <GoalImpactLine impact={result.goal_impact} className="mt-2 text-ink" />}
        {result.data_source && <p className="mt-2 text-sm text-slate">{t(`webAffordData_${result.data_source}`)}</p>}
      </div>
    </section>
  );
}

function ScenarioCard({
  scenario,
  waitLimit,
  recommended = false,
  as: Tag = 'li',
}: {
  scenario: AffordScenario;
  waitLimit: number | null;
  recommended?: boolean;
  as?: 'li' | 'div';
}) {
  const { t } = useI18n();
  const title = useScenarioTitle();
  const reasonOf = useScenarioReason();
  const reason = reasonOf(scenario, waitLimit);
  const range = useRange();
  const rates = useRateRange();
  const tone = STATUS_TONE[scenario.status as keyof typeof STATUS_TONE] ?? 'slate';
  const figures: Array<[string, string, boolean?]> = [];
  if (scenario.kind === 'loan') {
    if (scenario.down_payment !== null) figures.push([t('webAffordDownPayment'), formatInr(scenario.down_payment)]);
    if (scenario.principal !== null) figures.push([t('webAffordPrincipal'), formatInr(scenario.principal)]);
    if (scenario.emi_min !== null) figures.push([t('webAffordEmi'), range(scenario.emi_min, scenario.emi_max)]);
    if (scenario.emi_to_income !== null) figures.push([t('webAffordEmiShare'), formatShare(scenario.emi_to_income)]);
    if (scenario.total_cost_min !== null) figures.push([t('webAffordTotalCost'), range(scenario.total_cost_min, scenario.total_cost_max)]);
  } else if (scenario.kind === 'wait') {
    if (scenario.monthly_saving !== null) figures.push([t('webAffordMonthly'), formatInr(scenario.monthly_saving)]);
    if (scenario.wait_months !== null) figures.push([t('webAffordWaitFor'), t('webAffordMonthsValue', { months: scenario.wait_months })]);
  } else {
    figures.push([t('webAffordUpfront'), formatInr(scenario.upfront)]);
  }
  figures.push([t('webAffordSavingsAfter'), formatInr(scenario.savings_after), scenario.savings_after.startsWith('-')]);
  return (
    <Tag aria-label={title(scenario)} className={cx('rounded-panel border bg-surface p-5', recommended ? 'border-cyan-ink' : 'border-mist')}>
      <div className="flex flex-wrap items-start gap-2">
        <h3 className="min-w-0 flex-1 text-panel-title font-[650]">{title(scenario)}</h3>
        {recommended && <StatusPill tone="night">{t('webAffordRecommended')}</StatusPill>}
        <StatusPill tone={tone}>{t(`webAffordStatus_${scenario.status}`)}</StatusPill>
      </div>
      {reason && <p className="mt-1 text-sm text-slate">{reason}</p>}
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3 text-sm">
        {figures.map(([label, value, negative]) => (
          <div key={label} className="rounded-tile bg-paper p-3">
            <dt className="text-app-label text-slate">{label}</dt>
            <dd className={cx('tabular font-semibold', negative && 'text-red-ink')}>{value}</dd>
          </div>
        ))}
      </dl>
      {scenario.lender && (
        <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm">
          <Landmark {...icSm} size={16} className="shrink-0 text-slate" />
          <span className="min-w-0 flex-1">
            {t('webAffordLender', { name: scenario.lender.lender_name, rate: rates(scenario.lender.rate_min, scenario.lender.rate_max) })}
          </span>
          <LenderLink url={scenario.lender.url} name={scenario.lender.lender_name} />
        </p>
      )}
    </Tag>
  );
}