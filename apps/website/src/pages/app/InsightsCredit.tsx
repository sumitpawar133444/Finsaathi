// The Credit tab of /app/insights (M12): Saathi's estimate of a credit score (saathi-credit-v1, 300-900) from a
// credit report, never a bureau score; its factors, the report and what one change would do. The report is fetched
// only after the user agrees, here, to the consent Saathi keeps itself, and is deleted when they withdraw it
// (AGENTS rule 4). Scores, points and changes are the API's (core/decision/credit.py; AGENTS rule 1).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';

import { api, isNeedsConsent } from '../../api/endpoints';
import type { CreditFactor, CreditScenario, CreditSimulation, CreditView, NeedsConsent } from '../../api/types';
import { humanize } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { CreditGauge, MoneySources, NeedsConsentCard, ShareBar, useCreditBand, useOwnWords } from '../../components/moneyLook';
import { Button, ErrorState, SkeletonCards, errorMessage } from '../../components/ui';
import { Panel, StatusPill, cx } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

const CREDIT_KEY = ['credit'] as const;
const FACTOR_TONE: Record<string, 'green' | 'amber' | 'red'> = { good: 'green', fair: 'amber', poor: 'red' };

/** "180.0" -> "180": points as the API sent them, without a trailing ".0". */
function points(value: string): string {
  return value.replace(/\.0+$/, '');
}

function signed(change: number | string): string {
  const text = points(String(change));
  return text.startsWith('-') || /^0+$/.test(text) ? text : `+${text}`;
}

export function useScenarioLabel() {
  const { t } = useI18n();
  return (scenario: CreditScenario | string, label: string) => {
    // The loan amount is the rules' (config/rules/credit.yaml), so it is taken from the API's own label.
    const amount = /₹[\d,]+/.exec(label)?.[0];
    if (scenario === 'take_small_loan') return amount ? t('webCreditSim_take_small_loan', { amount }) : label;
    const key = `webCreditSim_${scenario}`;
    const text = t(key);
    return text === key ? label : text;
  };
}

export function CreditTab() {
  const credit = useQuery({ queryKey: CREDIT_KEY, queryFn: api.credit });
  if (credit.isPending) return <SkeletonCards count={2} />;
  if (credit.isError) return <ErrorState error={credit.error} onRetry={() => void credit.refetch()} />;
  if (isNeedsConsent(credit.data)) return <CreditConsentCard needs={credit.data} />;
  return <CreditReportView view={credit.data} />;
}

function CreditConsentCard({ needs }: { needs: NeedsConsent }) {
  const { t } = useI18n();
  const confirm = useConfirm();
  const client = useQueryClient();
  const notify = useToast();
  const grant = useMutation({
    mutationFn: api.grantCreditConsent,
    onSuccess: (view) => {
      client.setQueryData(CREDIT_KEY, view);
      void client.invalidateQueries({ queryKey: ['net-worth'] });
      notify(t('webCreditGranted'));
    },
  });
  const words = needs.consent?.text;

  async function agree() {
    const ok = await confirm({
      title: t('webCreditConsentConfirmTitle'),
      body: (
        <>
          <p>{t('webCreditConsentConfirmBody')}</p>
          {words && <blockquote className="mt-3 border-l-4 border-mist pl-3 text-sm">{words}</blockquote>}
        </>
      ),
      confirmLabel: t('webCreditConsentAgree'),
    });
    if (ok) grant.mutate();
  }

  return (
    <div className="grid gap-3">
      <NeedsConsentCard
        title={t('webCreditConsentTitle')}
        body={
          <>
            <p>{t('webCreditConsentBody')}</p>
            <p className="mt-2 font-semibold text-ink">{t('webCreditNotBureau')}</p>
            {words && (
              <details className="mt-2">
                <summary className="cursor-pointer font-semibold text-cyan-ink">{t('webCreditConsentWords')}</summary>
                <p className="mt-1">{words}</p>
              </details>
            )}
          </>
        }
        action={
          <Button onClick={() => void agree()} loading={grant.isPending}>
            {t('webCreditConsentGive')}
          </Button>
        }
      />
      {grant.isError && (
        <p role="alert" className="rounded-panel bg-red-wash p-4 text-sm font-medium text-red-ink">
          {errorMessage(grant.error, t('errorGeneric'))}
        </p>
      )}
    </div>
  );
}

function useFactorLabel() {
  const words = useOwnWords();
  return (factor: { id: string; label: string }) => words(`webCreditFactor_${factor.id}`, factor.label);
}

function CreditReportView({ view }: { view: CreditView }) {
  const { t, locale } = useI18n();
  const band = useCreditBand();
  const confirm = useConfirm();
  const notify = useToast();
  const client = useQueryClient();
  const revoke = useMutation({
    mutationFn: api.revokeCreditConsent,
    onSuccess: () => {
      notify(t('webCreditRevoked'));
      void client.invalidateQueries({ queryKey: CREDIT_KEY });
      void client.invalidateQueries({ queryKey: ['net-worth'] });
    },
  });

  async function withdraw() {
    const ok = await confirm({
      title: t('webCreditRevokeTitle'),
      body: t('webCreditRevokeBody'),
      confirmLabel: t('webCreditRevokeConfirm'),
      danger: true,
    });
    if (ok) revoke.mutate();
  }

  const consentPanel = (
    <Panel title={t('webCreditConsentActive')} subtitle={view.consent.granted_at ? t('webCreditConsentSince', { date: formatDate(view.consent.granted_at, locale) }) : undefined}>
      <p className="mt-2 text-sm text-slate">{t('webCreditConsentUse')}</p>
      <Button variant="secondary" size="sm" className="mt-3" onClick={() => void withdraw()} loading={revoke.isPending}>
        {t('webCreditRevoke')}
      </Button>
      {revoke.isError && (
        <p role="alert" className="mt-2 text-sm font-medium text-red-ink">
          {errorMessage(revoke.error, t('errorGeneric'))}
        </p>
      )}
    </Panel>
  );

  if (view.status === 'no_record' || view.score === null) {
    return (
      <div className="grid gap-5">
        <Panel title={t('webCreditNoRecordTitle')}>
          <p className="mt-2 text-sm text-slate">{t('webCreditNoRecord')}</p>
        </Panel>
        {consentPanel}
      </div>
    );
  }

  return (
    <div className="grid gap-5">
      <Panel
        title={t('webCreditEstimateTitle')}
        action={<StatusPill tone="night">{t('webCreditNotBureauShort')}</StatusPill>}
        subtitle={view.report ? t('webCreditFrom', { bureau: view.report.bureau, date: formatDate(view.report.as_of, locale) }) : undefined}
      >
        <div className="mt-4 flex flex-wrap items-center gap-6">
          <CreditGauge score={view.score} band={view.band} bandLabel={view.band_label} scale={view.scale} />
          <div className="min-w-0 flex-1 basis-64 text-sm">
            <p className="font-semibold">{t('webCreditScoreLine', { score: view.score, band: band(view.band, view.band_label), min: view.scale.min, max: view.scale.max })}</p>
            <p className="mt-2 text-slate">{t('webCreditDisclaimer')}</p>
            <p className="mt-1 text-xs text-slate">{view.disclaimer}</p>
          </div>
        </div>
      </Panel>

      <FactorsPanel factors={view.factors} />
      <SimulationsPanel view={view} />
      {view.report && <ReportPanel view={view} />}
      {consentPanel}
      <MoneySources facts={view.facts} />
    </div>
  );
}

function FactorsPanel({ factors }: { factors: CreditFactor[] }) {
  const { t } = useI18n();
  const label = useFactorLabel();
  const words = useOwnWords();
  return (
    <Panel title={t('webCreditFactors')}>
      <ul aria-label={t('webCreditFactors')} className="mt-2 divide-y divide-mist text-sm">
        {factors.map((factor) => (
          <li key={factor.id} className="py-3">
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <b className="min-w-0 flex-1">{label(factor)}</b>
              <StatusPill tone={FACTOR_TONE[factor.status] ?? 'slate'}>{words(`webCreditStatus_${factor.status}`, humanize(factor.status))}</StatusPill>
              <span className="tabular font-semibold">{t('webCreditPoints', { points: points(factor.points), max: factor.max_points })}</span>
            </div>
            <ShareBar share={Number(factor.points) / Math.max(1, factor.max_points)} tone="green" />
            <p className="mt-1 text-slate">
              {factor.value}
              {factor.detail && ` · ${factor.detail}`}
            </p>
            {factor.tip && <p className="mt-0.5 text-app-label text-slate">{words(`webCreditTip_${factor.id}`, factor.tip)}</p>}
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function SimulationsPanel({ view }: { view: CreditView }) {
  const { t } = useI18n();
  const scenarioLabel = useScenarioLabel();
  const [results, setResults] = useState<Partial<Record<CreditScenario, CreditSimulation>>>({});
  const simulate = useMutation({
    mutationFn: api.simulateCredit,
    onSuccess: (result, scenario) => {
      if (!isNeedsConsent(result)) setResults((current) => ({ ...current, [scenario]: result }));
    },
  });
  return (
    <Panel title={t('webCreditSimTitle')} subtitle={t('webCreditSimSub')}>
      <ul aria-label={t('webCreditSimTitle')} className="mt-3 grid gap-3 sm:grid-cols-2">
        {view.simulations.map(({ scenario, label }) => {
          const name = scenarioLabel(scenario, label);
          const result = results[scenario];
          const running = simulate.isPending && simulate.variables === scenario;
          return (
            <li key={scenario} aria-label={name} className="rounded-tile bg-paper p-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <b className="min-w-0 flex-1">{name}</b>
                {result ? (
                  <StatusPill tone={result.change > 0 ? 'green' : result.change < 0 ? 'red' : 'slate'}>{t('webCreditSimDelta', { change: signed(result.change) })}</StatusPill>
                ) : (
                  <Button size="sm" variant="secondary" loading={running} onClick={() => simulate.mutate(scenario)} aria-label={t('webCreditSimRunFor', { name })}>
                    {t('webCreditSimRun')}
                  </Button>
                )}
              </div>
              {result && <SimulationResult result={result} />}
            </li>
          );
        })}
      </ul>
      {simulate.isError && (
        <p role="alert" className="mt-2 text-sm font-medium text-red-ink">
          {errorMessage(simulate.error, t('errorGeneric'))}
        </p>
      )}
    </Panel>
  );
}

function SimulationResult({ result }: { result: CreditSimulation }) {
  const { t } = useI18n();
  const band = useCreditBand();
  const label = useFactorLabel();
  return (
    <div className="mt-2">
      <p className="tabular">
        {t('webCreditSimResult', {
          before: result.before.score,
          after: result.after.score,
          band: band(result.after.band, result.after.band_label),
        })}
      </p>
      {result.changed_factors.length > 0 && (
        <ul className="tabular mt-1 text-app-label text-slate">
          {result.changed_factors.map((factor) => (
            <li key={factor.id}>
              {t('webCreditSimFactor', { name: label(factor), before: points(factor.before), after: points(factor.after), change: signed(factor.change) })}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ReportPanel({ view }: { view: CreditView }) {
  const { t, locale } = useI18n();
  const words = useOwnWords();
  const report = view.report!;
  return (
    <Panel
      title={t('webCreditReport')}
      action={report.synthetic ? <StatusPill tone="amber">{t('webCreditSynthetic')}</StatusPill> : undefined}
      subtitle={t('webCreditReportSub', { bureau: report.bureau, id: report.report_id, date: formatDate(report.as_of, locale) })}
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3 text-sm">
        <div className="rounded-tile bg-paper p-3">
          <dt className="text-app-label text-slate">{t('webCreditOnTime')}</dt>
          <dd className="tabular font-semibold">{report.payment_history.on_time_payments}</dd>
        </div>
        <div className="rounded-tile bg-paper p-3">
          <dt className="text-app-label text-slate">{t('webCreditLate')}</dt>
          <dd className="tabular font-semibold">{report.payment_history.late_payments.length}</dd>
        </div>
        <div className="rounded-tile bg-paper p-3">
          <dt className="text-app-label text-slate">{t('webCreditEnquiries')}</dt>
          <dd className="tabular font-semibold">{report.enquiries_6m}</dd>
        </div>
      </dl>
      <ul aria-label={t('webCreditAccounts')} className="mt-3 divide-y divide-mist text-sm">
        {report.accounts.map((account) => (
          <li key={account.account_id} className="flex flex-wrap items-baseline gap-x-3 py-2.5">
            <span className="min-w-0 flex-1">
              <b className="block">{account.lender}</b>
              <span className="text-app-label text-slate">
                {words(`webNetWorthKind_${account.type}`, humanize(account.type))} · {account.account_id} ·{' '}
                {words(`webCreditAccount_${account.status}`, humanize(account.status))}
                {account.limit && ` · ${t('webCreditLimit', { amount: formatInr(account.limit) })}`}
              </span>
            </span>
            <span className={cx('tabular font-semibold', account.status === 'closed' && 'text-slate')}>{formatInr(account.outstanding)}</span>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
