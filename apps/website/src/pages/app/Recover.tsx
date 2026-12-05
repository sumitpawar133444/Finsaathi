import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, ChevronRight, FilePlus2, FileText, HandCoins, Upload } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { Link, Outlet, useNavigate, useParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { Appeal, MoneyOwed } from '../../api/types';
import { useApproval } from '../../approvals/ApprovalSheet';
import { CopyButton, EvidenceNote, FactList, LetterView, Money, SectionTitle, StatusBadge, Timeline } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LinkButton,
  PageHeader,
  Select,
  SkeletonCards,
  Tabs,
  Textarea,
  cn,
  errorMessage,
  useTitle,
} from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';
import { formatDate, formatInr } from '../../lib/format';
import { canActFor, ownerLabel } from '../../lib/family';
import { useActingFor } from '../../state/actingFor';

export function Recover() {
  const { t } = useI18n();
  useTitle(t('recoverTitle'));
  return (
    <div>
      <PageHeader title={t('recoverTitle')} description={t('recoverIntro')} />
      <Tabs
        tabs={[
          { to: '/app/recover/appeals', label: t('appealsTab') },
          { to: '/app/recover/money-owed', label: t('moneyOwedTab') },
        ]}
      />
      <Outlet />
    </div>
  );
}

// --- appeals ---------------------------------------------------------------------------------------------------

export function AppealList() {
  const { t, locale } = useI18n();
  const appeals = useQuery({ queryKey: ['appeals'], queryFn: api.appeals });
  return (
    <div>
      <div className="mb-4 flex justify-end">
        <LinkButton to="/app/recover/appeals/new" icon={<FilePlus2 className="size-4" aria-hidden />}>
          {t('newAppeal')}
        </LinkButton>
      </div>
      {appeals.isPending ? (
        <SkeletonCards count={2} />
      ) : appeals.isError ? (
        <ErrorState error={appeals.error} onRetry={() => void appeals.refetch()} />
      ) : appeals.data.length === 0 ? (
        <EmptyState icon={<FileText />} title={t('noAppeals')}>
          {t('noAppealsBody')}
        </EmptyState>
      ) : (
        <ul className="grid gap-3">
          {appeals.data.map((appeal) => (
            <li key={appeal.id}>
              <Link
                to={`/app/recover/appeals/${appeal.id}`}
                className="flex items-center gap-4 rounded-card bg-white p-5 shadow-card ring-1 ring-line/60 hover:shadow-lift"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-lg font-bold">{t('deducted', { amount: formatInr(appeal.deducted_amount) })}</p>
                  <p className="mt-1 text-sm text-muted">
                    {appeal.stage_title}
                    {appeal.next_action_at && ` · ${t('nextStepBy', { date: formatDate(appeal.next_action_at, locale) })}`}
                  </p>
                </div>
                <StatusBadge status={appeal.status} />
                <ChevronRight className="size-5 text-muted" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function AppealNew() {
  const { t } = useI18n();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const people = canActFor(family.data?.member_of ?? []);
  const acting = useActingFor();
  const [forWhom, setForWhom] = useState(acting.selected);
  useEffect(() => setForWhom(acting.selected), [acting.selected]);
  const [letter, setLetter] = useState('');
  const open = useMutation({
    mutationFn: () => api.openAppeal(letter.trim(), forWhom === 'me' ? null : forWhom),
    onSuccess: (appeal) => {
      queryClient.setQueryData(['appeal', appeal.id], appeal);
      void queryClient.invalidateQueries({ queryKey: ['appeals'] });
      navigate(`/app/recover/appeals/${appeal.id}`, { replace: true });
    },
  });

  async function readFile(file: File | undefined) {
    if (!file) return;
    setLetter(await file.text());
  }

  async function loadSample() {
    const sample = await import('../../../../../data/samples/settlement_letter_baba.txt?raw');
    setLetter(sample.default);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (letter.trim().length >= 50) open.mutate();
  }

  return (
    <Card className="mx-auto max-w-3xl">
      <form onSubmit={submit} className="space-y-5">
        <div>
          <h2 className="text-xl font-bold">{t('newAppeal')}</h2>
          <p className="mt-1 text-muted">{t('newAppealIntro')}</p>
        </div>
        <Field label={t('forWhom')}>
          {(props) => (
            <Select {...props} value={forWhom} onChange={(event) => setForWhom(event.target.value)}>
              <option value="me">{t('forMe')}</option>
              {people.map((row) => (
                <option key={row.id} value={row.owner?.user_id}>
                  {ownerLabel(row)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t('pasteLetter')} hint={t('pasteLetterHint')} error={open.isError ? errorMessage(open.error, t('errorGeneric')) : null}>
          {(props) => (
            <Textarea {...props} rows={12} value={letter} onChange={(event) => setLetter(event.target.value)} className="font-mono text-sm" />
          )}
        </Field>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full px-4 font-semibold ring-1 ring-line hover:bg-card">
              <Upload className="size-4" aria-hidden />
              {t('uploadTextFile')}
              <input type="file" accept=".txt,text/plain" className="sr-only" onChange={(event) => void readFile(event.target.files?.[0])} />
            </label>
            {config.demoTools && (
              <Button variant="ghost" onClick={() => void loadSample()}>
                {t('useSampleLetter')}
              </Button>
            )}
          </div>
          <Button type="submit" size="lg" loading={open.isPending} disabled={letter.trim().length < 50}>
            {t('draftAppeal')}
          </Button>
        </div>
      </form>
    </Card>
  );
}

const LADDER = ['insurer', 'bima_bharosa', 'ombudsman'];

function Ladder({ appeal }: { appeal: Appeal }) {
  const { t } = useI18n();
  const current = LADDER.indexOf(appeal.stage);
  return (
    <ol className="space-y-3">
      {LADDER.map((stage, i) => (
        <li key={stage} className="flex items-center gap-3">
          <span
            className={cn(
              'grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold',
              i < current ? 'bg-green text-white' : i === current ? 'bg-navy text-white' : 'bg-card text-muted',
            )}
          >
            {i < current ? <CheckCircle2 className="size-4" aria-hidden /> : i + 1}
          </span>
          <span className={cn(i === current ? 'font-bold' : 'text-muted')}>{t(`stage_${stage}`)}</span>
        </li>
      ))}
    </ol>
  );
}

export function AppealDetail() {
  const { id = '' } = useParams();
  const { t, locale } = useI18n();
  const confirm = useConfirm();
  const notify = useToast();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ['appeal', id], queryFn: () => api.appeal(id) });
  const caseQuery = useQuery({
    queryKey: ['case', query.data?.case_id],
    queryFn: () => api.getCase(query.data!.case_id),
    enabled: !!query.data,
  });
  const approval = useApproval<Appeal>(
    (appeal) => {
      queryClient.setQueryData(['appeal', id], appeal);
      void queryClient.invalidateQueries({ queryKey: ['appeals'] });
      void queryClient.invalidateQueries({ queryKey: ['case', appeal.case_id] });
      notify(appeal.grievance_ref ? t('sentRef', { ref: appeal.grievance_ref }) : t('appealReady'));
    },
    () => send.mutate(),
  );
  const send = useMutation({
    mutationFn: () => api.approveSendAppeal(id),
    onSuccess: approval.take,
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  if (query.isPending) return <SkeletonCards count={2} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const appeal = query.data;
  const numbered = new Map(appeal.citations.map((citation) => [citation.fact_id, citation.n]));
  const cited = appeal.citations
    .map((citation) => appeal.facts.find((item) => item.id === citation.fact_id))
    .filter((item): item is NonNullable<typeof item> => !!item);
  const canSend = appeal.status === 'draft' || appeal.status === 'escalation_due';

  return (
    <div className="space-y-6">
      <Card>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-sm text-muted">{appeal.stage_title}</p>
            <h2 className="mt-1 text-2xl font-bold">{t('deducted', { amount: formatInr(appeal.deducted_amount) })}</h2>
            {appeal.next_action_at && <p className="mt-1 text-sm">{t('nextStepBy', { date: formatDate(appeal.next_action_at, locale) })}</p>}
            {appeal.grievance_ref && <Badge tone="info" className="mt-2">{t('sentRef', { ref: appeal.grievance_ref })}</Badge>}
          </div>
          <StatusBadge status={appeal.status} />
        </div>
        {appeal.grounds.length > 0 && (
          <div className="mt-5">
            <h3 className="text-sm font-semibold text-muted">{t('whyAppeal')}</h3>
            <ul className="mt-2 space-y-2">
              {appeal.grounds.map((ground) => (
                <li key={ground.key} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-green" aria-hidden />
                  <span className="font-semibold">{ground.title}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <section className="space-y-3">
          <SectionTitle>{t('yourLetter')}</SectionTitle>
          {appeal.draft_rendered && <LetterView text={appeal.draft_rendered} footer={<CopyButton text={appeal.draft_rendered} />} />}
          {canSend && (
            <div className="rounded-card bg-white p-4 shadow-card ring-1 ring-line">
              <p className="text-sm text-muted">{t('appealApproveHint')}</p>
              <Button
                size="lg"
                className="mt-3 w-full"
                loading={send.isPending}
                onClick={async () => {
                  const ok = await confirm({
                    title: t('approvalConfirmTitle'),
                    body: appeal.stage === 'insurer' ? t('appealSendConfirm') : t('appealPortalConfirm'),
                    confirmLabel: t('approve'),
                  });
                  if (ok) send.mutate();
                }}
              >
                {appeal.stage === 'insurer' ? t('approveAndSend') : t('openPortal')}
              </Button>
            </div>
          )}
        </section>
        <div className="space-y-6">
          <Card>
            <SectionTitle>{t('ladderTitle')}</SectionTitle>
            <Ladder appeal={appeal} />
          </Card>
          <Card>
            <SectionTitle>{t('sources')}</SectionTitle>
            <FactList facts={cited} numbered={numbered} />
          </Card>
          {caseQuery.data && (
            <Card>
              <SectionTitle>{t('timelineTitle')}</SectionTitle>
              <Timeline entries={caseQuery.data.timeline} />
            </Card>
          )}
        </div>
      </div>
      {approval.sheet}
    </div>
  );
}

// --- money owed ------------------------------------------------------------------------------------------------

function OwedCard({ item }: { item: MoneyOwed }) {
  const { t, locale } = useI18n();
  const confirm = useConfirm();
  const notify = useToast();
  const queryClient = useQueryClient();
  const approval = useApproval<MoneyOwed>(
    () => {
      void queryClient.invalidateQueries({ queryKey: ['money-owed'] });
      notify(t('disputeRaised'));
    },
    () => raise.mutate(),
  );
  const raise = useMutation({
    mutationFn: () => api.raiseDispute(item.id),
    onSuccess: approval.take,
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const canRaise = item.overdue && item.status === 'open';
  return (
    <Card as="li">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-xl font-bold">
            {t('paymentTo', { amount: formatInr(item.amount), payee: item.payee ?? '' })}
          </p>
          <p className="mt-1 text-sm text-muted">
            {formatDate(item.txn_date, locale)} · <span className="font-mono">{item.txn_ref}</span>
          </p>
        </div>
        <StatusBadge status={item.status === 'resolved' ? 'refunded' : item.status} />
      </div>
      <dl className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl bg-card p-3">
          <dt className="text-sm text-muted">{t('refundDeadline')}</dt>
          <dd className="font-semibold">{formatDate(item.tat_deadline, locale)}</dd>
        </div>
        <div className={cn('rounded-xl p-3', item.overdue ? 'bg-red-soft text-red-ink' : 'bg-green-soft text-green-ink')}>
          <dt className="text-sm opacity-80">{t('compensationLabel')}</dt>
          <dd className="font-semibold">
            {item.overdue ? <Money amount={item.compensation_due} /> : t('owedWithinTime')}
          </dd>
        </div>
      </dl>
      {item.rule && (
        <p className="mt-3 text-sm text-muted">
          {t('owedRule', { days: item.rule.tat_days, amount: formatInr(item.rule.compensation_per_day) })}
        </p>
      )}
      <EvidenceNote evidence={item.evidence} className="mt-3" />
      <div className="mt-4 flex flex-wrap justify-end gap-2">
        {item.case_id && (
          <LinkButton to={`/app/cases/${item.case_id}`} variant="secondary" size="sm">
            {t('trackCase')}
          </LinkButton>
        )}
        {canRaise && (
          <Button
            loading={raise.isPending}
            onClick={async () => {
              const ok = await confirm({
                title: t('raiseDispute'),
                body: t('disputeConfirm', { amount: formatInr(item.amount), compensation: formatInr(item.compensation_due) }),
                confirmLabel: t('raiseDispute'),
              });
              if (ok) raise.mutate();
            }}
          >
            {t('raiseDispute')}
          </Button>
        )}
      </div>
      {approval.sheet}
    </Card>
  );
}

export function MoneyOwedList() {
  const { t } = useI18n();
  const owed = useQuery({ queryKey: ['money-owed'], queryFn: api.moneyOwed });
  if (owed.isPending) return <SkeletonCards count={2} />;
  if (owed.isError) return <ErrorState error={owed.error} onRetry={() => void owed.refetch()} />;
  if (owed.data.length === 0) {
    return (
      <EmptyState icon={<HandCoins />} title={t('noMoneyOwed')}>
        {t('noMoneyOwedBody')}
      </EmptyState>
    );
  }
  return (
    <ul className="grid gap-4 lg:grid-cols-2">
      {owed.data.map((item) => (
        <OwedCard key={item.id} item={item} />
      ))}
    </ul>
  );
}
