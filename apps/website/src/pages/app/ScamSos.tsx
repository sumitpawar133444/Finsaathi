import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, Ban, CheckCircle2, ExternalLink, Phone, ShieldAlert, XCircle } from 'lucide-react';
import { Link, useNavigate, useParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { BankBlock, BlockOutcome, ScamSosResult } from '../../api/types';
import { useApproval } from '../../approvals/ApprovalSheet';
import { CopyButton, LetterView, SectionTitle } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { Button, Card, ErrorState, PageHeader, SkeletonCards, cn, errorMessage, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatInr, formatTime } from '../../lib/format';

function isBlocked(outcome: BlockOutcome): boolean {
  return outcome.state === 'blocked' && !!outcome.reference;
}

function Outcome({ block, outcome }: { block: BankBlock; outcome: BlockOutcome }) {
  const { t } = useI18n();
  const channel = outcome.channel === 'upi' ? t('channelUpi') : outcome.channel === 'card' ? t('channelCard') : outcome.channel;
  const blocked = isBlocked(outcome);
  const text = blocked
    ? t('outcomeBlocked', { channel, account: block.masked_number, bank: block.fip_name })
    : outcome.state === 'requested'
      ? t('outcomeRequested', { channel, account: block.masked_number, bank: block.fip_name })
      : t('outcomeNotBlocked', { channel, account: block.masked_number });
  return (
    <li className={cn('rounded-xl p-4', blocked ? 'bg-green-soft text-green-ink' : 'bg-red-soft text-red-ink')}>
      <p className="flex items-start gap-2 font-semibold">
        {blocked ? <CheckCircle2 className="mt-0.5 size-5 shrink-0" aria-hidden /> : <XCircle className="mt-0.5 size-5 shrink-0" aria-hidden />}
        {text}
      </p>
      {blocked && outcome.reference && <p className="mt-1 pl-7 text-sm">{t('bankReference', { ref: outcome.reference })}</p>}
      {!blocked && outcome.steps.length > 0 && (
        <ol className="mt-2 list-decimal space-y-1 pl-12 text-sm text-navy">
          {outcome.steps.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
      )}
    </li>
  );
}

export function ScamResultView({ result }: { result: ScamSosResult }) {
  const { t } = useI18n();
  const everything = result.blocks.flatMap((block) => block.outcomes);
  const all = everything.length > 0 && everything.every(isBlocked);
  return (
    <div className="space-y-6">
      <div
        role="status"
        className={cn(
          'flex items-start gap-3 rounded-card p-5 font-semibold',
          all ? 'bg-green-soft text-green-ink' : 'bg-amber-soft text-amber-ink',
        )}
      >
        <AlertTriangle className="mt-0.5 size-5 shrink-0" aria-hidden />
        {all ? t('allBlocked') : result.blocked_anything ? t('partlyBlocked') : t('nothingBlocked')}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <SectionTitle>{t('blockingTitle')}</SectionTitle>
          <div className="space-y-5">
            {result.blocks.map((block) => (
              <div key={block.masked_number}>
                <p className="mb-2 text-sm font-semibold text-muted">
                  {block.fip_name} · {block.masked_number}
                </p>
                <ul className="space-y-2">
                  {block.outcomes.map((outcome) => (
                    <Outcome key={outcome.channel} block={block} outcome={outcome} />
                  ))}
                </ul>
              </div>
            ))}
          </div>
          {result.general_steps.length > 0 && (
            <div className="mt-6">
              <h3 className="font-bold">{t('doTheseSteps')}</h3>
              <ol className="mt-2 list-decimal space-y-1 pl-5 text-muted">
                {result.general_steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            </div>
          )}
        </Card>

        <Card>
          <SectionTitle>{t('reportTitle')}</SectionTitle>
          <div className="flex flex-wrap gap-2">
            <a
              href={`tel:${result.helpline.number}`}
              className="inline-flex min-h-11 items-center gap-2 rounded-full bg-red px-5 font-bold text-white hover:bg-red-ink"
            >
              <Phone className="size-4" aria-hidden />
              {t('callNumber', { number: result.helpline.number })}
            </a>
            <a
              href={result.helpline.portal}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-2 rounded-full px-5 font-semibold ring-1 ring-line hover:bg-card"
            >
              {t('openReportPortal')}
              <ExternalLink className="size-4" aria-hidden />
            </a>
          </div>
          <p className="mt-3 text-sm text-muted">
            {t('fileWithin', { portal: result.helpline.portal.replace(/^https?:\/\//, ''), hours: result.helpline.file_within_hours })}
          </p>
          <h3 className="mt-6 font-bold">{t('whatToTell')}</h3>
          <div className="mt-2">
            <LetterView text={result.report_summary} footer={<CopyButton text={result.report_summary} />} />
          </div>
        </Card>
      </div>

      {result.dispute?.text && (
        <section>
          <SectionTitle>{t('bankComplaint')}</SectionTitle>
          <LetterView text={result.dispute.text} footer={<CopyButton text={result.dispute.text} />} />
        </section>
      )}
      <Link to={`/app/cases/${result.case.id}`} className="inline-block font-semibold text-cyan-ink">
        {t('trackCase')} →
      </Link>
    </div>
  );
}

export function ScamSos() {
  const { t, locale } = useI18n();
  useTitle(t('scamSos'));
  const confirm = useConfirm();
  const notify = useToast();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const scan = useQuery({ queryKey: ['fraud'], queryFn: api.suspicious });
  const approval = useApproval<ScamSosResult>(
    (result) => {
      queryClient.setQueryData(['scam', result.case.id], result);
      void queryClient.invalidateQueries({ queryKey: ['cases'] });
      navigate(`/app/scam/${result.case.id}`);
    },
    () => raise.mutate(),
  );
  const raise = useMutation({
    mutationFn: () => api.raiseScamSos(),
    onSuccess: approval.take,
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  return (
    <div>
      <PageHeader title={t('scamSos')} description={t('scamSosIntro')} />
      <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
        <section>
          <SectionTitle>{t('suspiciousPayments')}</SectionTitle>
          {scan.isPending ? (
            <SkeletonCards count={2} />
          ) : scan.isError ? (
            <ErrorState error={scan.error} onRetry={() => void scan.refetch()} />
          ) : scan.data.payments.length === 0 && scan.data.collect_requests.length === 0 ? (
            <p className="rounded-card bg-white p-5 text-muted ring-1 ring-line">{t('noSuspicious')}</p>
          ) : (
            <ul className="space-y-3">
              {scan.data.collect_requests.map((request) => (
                <Card as="li" key={request.request_ref} className="ring-2 ring-red/40">
                  <p className="flex items-center gap-2 font-bold text-red-ink">
                    <Ban className="size-5" aria-hidden />
                    {t('dontApprove')}
                  </p>
                  <p className="mt-1 text-lg font-semibold">
                    {t('collectRequestFrom', { amount: formatInr(request.amount), handle: request.from_handle })}
                  </p>
                  {request.note && <p className="text-sm text-muted">“{request.note}”</p>}
                  <ul className="mt-2 list-disc pl-5 text-sm text-muted">
                    {request.flags.map((flag) => (
                      <li key={flag.code}>{flag.text}</li>
                    ))}
                  </ul>
                </Card>
              ))}
              {scan.data.payments.map((payment) => (
                <Card as="li" key={payment.txn_ref}>
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="text-lg font-bold">{t('paymentTo', { amount: formatInr(payment.amount), payee: payment.payee })}</p>
                    {payment.at && <span className="text-sm text-muted">{formatTime(payment.at, locale)}</span>}
                  </div>
                  {payment.from_account && <p className="text-sm text-muted">{payment.from_account}</p>}
                  <ul className="mt-2 list-disc pl-5 text-sm text-muted">
                    {payment.flags.map((flag) => (
                      <li key={flag.code}>{flag.text}</li>
                    ))}
                  </ul>
                </Card>
              ))}
            </ul>
          )}
        </section>
        <aside>
          <div className="sticky top-24 rounded-card bg-gradient-to-br from-red to-red-ink p-6 text-white shadow-lift">
            <ShieldAlert className="size-8" aria-hidden />
            <h2 className="mt-3 text-xl font-bold">{t('blockAndReport')}</h2>
            <p className="mt-2 text-sm text-white/85">{t('blockAndReportBody')}</p>
            {scan.data && Number(scan.data.flagged_total) > 0 && (
              <p className="mt-3 text-sm font-semibold">{t('flaggedTotal', { amount: formatInr(scan.data.flagged_total) })}</p>
            )}
            <Button
              variant="secondary"
              size="lg"
              className="mt-5 w-full"
              loading={raise.isPending}
              onClick={async () => {
                const ok = await confirm({
                  title: t('blockAndReport'),
                  body: t('scamConfirm'),
                  confirmLabel: t('blockAndReport'),
                  danger: true,
                });
                if (ok) raise.mutate();
              }}
            >
              {t('blockAndReport')}
            </Button>
          </div>
        </aside>
      </div>
      {approval.sheet}
    </div>
  );
}

export function ScamResult() {
  const { id = '' } = useParams();
  const { t } = useI18n();
  useTitle(t('scamSos'));
  const result = useQuery({ queryKey: ['scam', id], queryFn: () => api.scamSos(id) });
  return (
    <div>
      <PageHeader title={t('scamSos')} eyebrow={<Link to="/app/scam">{t('scamSos')}</Link>} />
      {result.isPending ? (
        <SkeletonCards count={2} />
      ) : result.isError ? (
        <ErrorState error={result.error} onRetry={() => void result.refetch()} />
      ) : (
        <ScamResultView result={result.data} />
      )}
    </div>
  );
}
