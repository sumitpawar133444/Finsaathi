import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ChevronDown, Fingerprint, Headset, Info, Radio, ShieldCheck, XCircle } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { CaseOption, CaseView } from '../../api/types';
import { useCaseStream } from '../../api/useCaseStream';
import { useApproval } from '../../approvals/ApprovalSheet';
import { EvidenceNote, FactList, SectionTitle, StatusBadge, Timeline, useLabel } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { Badge, Button, Card, ErrorState, SkeletonCards, cn, errorMessage, useTitle } from '../../components/ui';
import { dsButton } from '../../ds/core';
import { Ledger } from '../../ds/money';
import { ActingForPill } from '../../ds/sos';
import { useI18n } from '../../i18n/I18nProvider';
import { formatInr } from '../../lib/format';
import { useMe } from '../../state/session';

function ScoreBars({ option }: { option: CaseOption }) {
  const { t } = useI18n();
  const names: Record<string, string> = { cost: t('scoreCost'), risk: t('scoreRisk'), time: t('scoreTime'), effort: t('scoreEffort') };
  return (
    <div>
      <h4 className="text-sm font-semibold">{t('scoreParts')}</h4>
      <dl className="mt-2 grid gap-2 sm:grid-cols-2">
        {Object.entries(option.scores).map(([key, value]) => (
          <div key={key}>
            <dt className="flex justify-between text-sm">
              <span>{names[key] ?? key}</span>
              <span className="tabular text-muted">{Math.round(Number(value))}/100</span>
            </dt>
            <dd className="mt-1 h-1.5 rounded-full bg-card" aria-hidden>
              <div className="h-1.5 rounded-full bg-cyan-dark" style={{ width: `${Math.max(0, Math.min(100, Number(value)))}%` }} />
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function OptionCard({
  option,
  view,
  selected,
  onSelect,
  selectable,
}: {
  option: CaseOption;
  view: CaseView;
  selected: boolean;
  onSelect: () => void;
  selectable: boolean;
}) {
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  const evidence = view.facts.filter((item) => option.evidence_refs.includes(item.id));
  return (
    <li
      className={cn(
        'rounded-card bg-white p-5 ring-1 transition-shadow',
        selected ? 'shadow-card ring-2 ring-cyan-dark' : 'ring-line',
        !option.feasible && 'bg-card/60',
      )}
    >
      <div className="flex items-start gap-3">
        {selectable && option.feasible && (
          <input
            type="radio"
            name="option"
            checked={selected}
            onChange={onSelect}
            aria-label={option.label}
            className="mt-1.5 size-4 accent-cyan-dark"
          />
        )}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-lg font-bold">{option.label}</h3>
            {option.recommended && <Badge tone="good">{t('recommended')}</Badge>}
            {!option.feasible && <Badge tone="neutral">{t('notPossible')}</Badge>}
          </div>
          {option.summary && <p className="mt-1 text-muted">{option.summary}</p>}
          {option.metrics?.extra_cost !== undefined && option.feasible && (
            <p className="mt-2 text-sm font-semibold">
              {Number(option.metrics.extra_cost) > 0 ? t('extraCost', { amount: formatInr(option.metrics.extra_cost) }) : t('noExtraCost')}
            </p>
          )}
          {option.guardrails.length > 0 && (
            <ul className="mt-3 space-y-1">
              {option.guardrails.map((guardrail) => (
                <li key={guardrail.rule} className="flex items-start gap-2 text-sm">
                  {guardrail.passed ? (
                    <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-green" aria-hidden />
                  ) : guardrail.blocking === false ? (
                    <Info className="mt-0.5 size-4 shrink-0 text-amber" aria-hidden />
                  ) : (
                    <XCircle className="mt-0.5 size-4 shrink-0 text-red" aria-hidden />
                  )}
                  <span className={guardrail.passed ? 'text-muted' : guardrail.blocking === false ? 'text-amber-ink' : 'text-red-ink'}>
                    {guardrail.detail}
                  </span>
                </li>
              ))}
            </ul>
          )}
          {option.feasible && (
            <button
              type="button"
              onClick={() => setOpen((value) => !value)}
              aria-expanded={open}
              className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-cyan-ink"
            >
              {t('whyThis')}
              <ChevronDown className={cn('size-4 transition-transform', open && 'rotate-180')} aria-hidden />
            </button>
          )}
          {open && option.feasible && (
            <div className="mt-3 space-y-4 rounded-xl bg-card p-4">
              <ScoreBars option={option} />
              {evidence.length > 0 && (
                <div>
                  <h4 className="text-sm font-semibold">{t('evidenceTitle')}</h4>
                  <FactList facts={evidence} />
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </li>
  );
}

function Preauth({ caseId }: { caseId: string }) {
  const { t } = useI18n();
  const preauth = useQuery({ queryKey: ['preauth', caseId], queryFn: () => api.preauth(caseId) });
  if (!preauth.data?.found) return null;
  const status = preauth.data;
  const text =
    status.status === 'settled'
      ? t('preauth_settled', { amount: formatInr(status.approved_amount), deducted: formatInr(status.deducted_amount) })
      : status.status === 'final_bill_submitted'
        ? t('preauth_final_bill_submitted', { amount: formatInr(status.final_bill) })
        : t('preauth_approved', { amount: formatInr(status.approved_amount) });
  return (
    <Card>
      <SectionTitle
        action={
          <Button variant="ghost" size="sm" onClick={() => void preauth.refetch()} loading={preauth.isFetching}>
            {t('refresh')}
          </Button>
        }
      >
        {t('preauthTitle')}
      </SectionTitle>
      <p className="text-lg font-semibold">{text}</p>
      {status.evidence && <EvidenceNote evidence={status.evidence} className="mt-2" />}
    </Card>
  );
}

export function CaseDetail() {
  const { id = '' } = useParams();
  const { t } = useI18n();
  const label = useLabel();
  const me = useMe();
  const confirm = useConfirm();
  const notify = useToast();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ['case', id], queryFn: () => api.getCase(id) });
  const stream = useCaseStream(query.data ? id : undefined);
  const [chosen, setChosen] = useState<string | null>(null);
  useTitle(query.data?.summary ?? t('timelineTitle'));

  const approval = useApproval<CaseView>(
    (view) => {
      queryClient.setQueryData(['case', id], view);
      void queryClient.invalidateQueries({ queryKey: ['cases'] });
      notify(t('approvedToast'));
    },
    () => {
      if (approve.variables) approve.mutate(approve.variables);
    },
  );
  const approve = useMutation({
    mutationFn: (optionId: string) => api.approveCase(id, optionId),
    onSuccess: approval.take,
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  if (query.isPending) return <SkeletonCards count={3} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const view = query.data;
  const plan = view.plan;
  const isSos = view.playbook !== 'fraud_sos';
  const canApprove = view.status === 'awaiting_approval' && view.raised_by?.user_id === me.id;
  const options = view.options.filter((option) => !option.flags?.includes('superseded'));
  const selectedId = chosen ?? plan.recommended_option_id ?? options.find((option) => option.feasible)?.id ?? null;
  const selected = options.find((option) => option.id === selectedId);
  const ordered = [...options].sort(
    (a, b) => Number(b.recommended) - Number(a.recommended) || Number(b.feasible) - Number(a.feasible) || Number(b.score) - Number(a.score),
  );
  const planKeys = ['estimate', 'cashless_approved', 'pay_now'];
  const planFacts = planKeys.flatMap((key) => view.facts.filter((fact) => fact.key === key).slice(0, 1));
  const numbered = new Map(planFacts.map((fact, i) => [fact.id, i + 1]));
  const sourceOf = (key: string) => numbered.get(planFacts.find((fact) => fact.key === key)?.id ?? '');
  const facts = [...planFacts, ...view.facts.filter((fact) => !numbered.has(fact.id))];

  async function onApprove() {
    if (!selected) return;
    const steps = (selected.writes ?? []).map((tool) => label('write_', tool));
    const ok = await confirm({
      title: t('approvalConfirmTitle'),
      confirmLabel: t('approve'),
      body: (
        <div className="space-y-3">
          <p className="font-semibold text-navy">{selected.label}</p>
          {steps.length > 0 && (
            <>
              <p>{t('approveWillDo')}</p>
              <ul className="list-disc space-y-1 pl-5">
                {steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ul>
            </>
          )}
          <p>{t('approvalConfirmBodyWeb')}</p>
        </div>
      ),
    });
    if (ok) approve.mutate(selected.id);
    else notify(t('approvalCancelled'), 'info');
  }

  const column = 'min-w-0 rail:px-5 rail:first:pl-0 rail:last:pr-0';
  const columnTitle = 'mb-3 text-app-label font-semibold text-slate';
  return (
    <div>
      {/* v1 web/case: the case, who it is for, and the two actions always in reach. */}
      <header className="mb-6 flex flex-wrap items-end gap-4">
        <div className="min-w-0 flex-[1_1_20rem]">
          <Link to="/app/cases" className="text-app-label text-slate hover:underline">
            {t('navCases')}
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-display text-[28px] leading-tight font-[650] wdth-86">
              {view.summary ?? label('playbook_', view.playbook)}
            </h1>
            {view.acting_for && <ActingForPill>{t('actingForName', { name: view.acting_for.label })}</ActingForPill>}
            <StatusBadge status={view.status} />
            <span
              className={cn(
                'inline-flex items-center gap-1 text-xs font-semibold',
                stream === 'live' ? 'text-green-ink' : 'text-muted',
              )}
            >
              <Radio className={cn('size-3.5', stream === 'live' && 'animate-pulse')} aria-hidden />
              {stream === 'live' ? t('live') : stream === 'reconnecting' ? t('reconnecting') : ''}
            </span>
          </div>
          {view.reference && (
            <p className="mt-1 text-sm text-muted">
              {t('caseReference')} <span className="font-mono font-semibold text-ink select-all">{view.reference}</span>
            </p>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {view.playbook === 'fraud_sos' ? (
            <Link to={`/app/scam/${view.id}`} className={dsButton('ink', 'sm')}>
              {t('openScamSteps')}
            </Link>
          ) : (
            <>
              <Link to="/app/help" className={dsButton('ghost', 'sm', 'bg-white!')}>
                <Headset size={18} strokeWidth={1.8} aria-hidden />
                {t('humanSaathi')}
              </Link>
              {canApprove && (
                <button
                  type="button"
                  onClick={() => void onApprove()}
                  disabled={!selected || approve.isPending}
                  className={dsButton('ink', 'sm', 'max-rail:hidden')}
                >
                  <Fingerprint size={18} strokeWidth={1.8} aria-hidden />
                  {t('approvePlan')}
                </button>
              )}
            </>
          )}
        </div>
      </header>

      <div className="grid gap-6 rail:grid-cols-[1fr_1.35fr_1fr] rail:gap-0 rail:divide-x rail:divide-mist">
        {/* The plan and the ways to pay come first on smaller screens. */}
        <div className={cn(column, 'rail:order-2')}>
      {isSos && plan.estimate && (
        <section aria-labelledby="plan-title" className="mb-6">
          <h2 id="plan-title" className={columnTitle}>
            {t('planTitle')}
          </h2>
          <Ledger
            size="panel"
            lines={[
              { id: 'estimate', label: t('planEstimate'), value: formatInr(plan.estimate), source: sourceOf('estimate') },
              ...(plan.cashless_approved
                ? [
                    {
                      id: 'cover',
                      label: t('planCover'),
                      value: `− ${formatInr(plan.cashless_approved)}`,
                      source: sourceOf('cashless_approved'),
                      tone: 'covered' as const,
                    },
                  ]
                : []),
              ...(plan.pay_now ? [{ id: 'pay', label: t('planPayNow'), value: `− ${formatInr(plan.pay_now)}`, source: sourceOf('pay_now') }] : []),
            ]}
            total={{ label: t('planGap'), value: formatInr(plan.gap ?? '0') }}
          />
          {plan.recommended && (
            <p className="mt-3 rounded-tile bg-green-wash p-3 text-sm text-green-ink">
              <span className="font-semibold">
                {t('recommended')}: {plan.recommended}
              </span>
              {plan.less_borrowed && <span className="block">{plan.less_borrowed}</span>}
            </p>
          )}
        </section>
      )}

      {options.length > 0 && (
        <section aria-labelledby="options-title">
          <h2 id="options-title" className={columnTitle}>
            {t('optionsTitle')}
          </h2>
          <ul className="space-y-3">
            {ordered.map((option) => (
              <OptionCard
                key={option.id}
                option={option}
                view={view}
                selected={option.id === selectedId}
                onSelect={() => setChosen(option.id)}
                selectable={canApprove}
              />
            ))}
          </ul>
          <p className="mt-3 flex items-start gap-2 text-sm text-muted">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-green" aria-hidden />
            {t('noCommissionNote')}
          </p>
          {canApprove && (
            <div className="sticky bottom-24 z-10 mt-4 rounded-panel border border-mist bg-surface/95 p-4 shadow-float backdrop-blur rail:hidden">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-sm text-slate">{t('approveHint')}</p>
                <Button size="lg" onClick={() => void onApprove()} loading={approve.isPending} disabled={!selected}>
                  {t('approvePlan')}
                </Button>
              </div>
            </div>
          )}
        </section>
      )}
        </div>

        <aside aria-labelledby="timeline-title" className={cn(column, 'rail:order-1')}>
          <h2 id="timeline-title" className={columnTitle}>
            {t('timelineTitle')}
          </h2>
          <Timeline entries={view.timeline} />
          {isSos && (
            <div className="mt-6">
              <Preauth caseId={view.id} />
            </div>
          )}
        </aside>

        <aside aria-labelledby="evidence-title" className={cn(column, 'rail:order-3')}>
          <h2 id="evidence-title" className={columnTitle}>
            {t('evidenceTitle')}
          </h2>
          <FactList facts={facts} numbered={numbered} />
        </aside>
      </div>
      {approval.sheet}
    </div>
  );
}
