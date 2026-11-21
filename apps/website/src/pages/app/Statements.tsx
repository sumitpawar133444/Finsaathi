// /app/statements: add a bank statement (FinSaathi Coach C1-C3, docs/COACH_BUILD_PLAN.md) as a CSV or PDF file, or
// paste bank SMS. Nothing is sent until the user ticks the server's own consent wording (AGENTS rule 4); each upload
// is its own consent. A protected PDF's password is asked for, sent once with that upload and never kept. The summary
// shows the server's counts with a source for each (AGENTS rules 1 and 2), and why an upload needs review. Deleting
// an upload deletes its file and every transaction read from it.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileSpreadsheet, FileText, FileUp, MessageSquareText, Trash2, Upload } from 'lucide-react';
import { useId, useRef, useState, type DragEvent, type FormEvent, type ReactNode } from 'react';
import { Link } from 'react-router';

import { ApiError } from '../../api/client';
import { api } from '../../api/endpoints';
import type { ImportConsentTerms, ImportList, ImportReview, StatementImport, StatementImportDetail } from '../../api/types';
import { refreshMoneyViews } from '../../components/coachLook';
import { humanize } from '../../components/domain';
import { Dialog, useConfirm, useToast } from '../../components/feedback';
import { Kpi, MoneySources, useOwnWords } from '../../components/moneyLook';
import { EmptyState, ErrorState, Field, Input, PageHeader, SkeletonCards, Textarea, errorMessage, useTitle } from '../../components/ui';
import { DsButton, IconTile, Panel, StatusPill, cx, dsButton, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

const MB = 1024 * 1024;
const MIME: Record<string, string> = { csv: 'text/csv', pdf: 'application/pdf' };
/** Used when the user leaves the sender out: the server then reads the SMS with its generic bank templates. */
const PASTED_SENDER = 'PASTED';
const DEFAULT_SMS_LIMITS = { max_messages: 500, max_body_chars: 2000 };

type Source = 'file' | 'sms';

/** The reason a refusal carries, e.g. `pdf_password_required` (sent next to `detail`, or inside it). */
function failureCode(failure: unknown): string | undefined {
  if (!(failure instanceof ApiError)) return undefined;
  const body = failure.body as { code?: unknown } | null | undefined;
  return failure.code ?? (typeof body?.code === 'string' ? body.code : undefined);
}

function fileKind(file: File): string {
  const extension = /\.([a-z0-9]+)$/i.exec(file.name)?.[1]?.toLowerCase();
  if (extension) return extension;
  return Object.entries(MIME).find(([, mime]) => mime === file.type)?.[0] ?? '';
}

export function Statements() {
  const { t } = useI18n();
  useTitle(t('webCoachNavStatements'));
  const client = useQueryClient();
  const list = useQuery({ queryKey: ['imports'], queryFn: api.imports });
  const [openId, setOpenId] = useState<string | null>(null);
  const [source, setSource] = useState<Source>('file');
  const tabsId = useId();

  function uploaded(detail: StatementImportDetail) {
    client.setQueryData(['import', detail.id], detail);
    setOpenId(detail.id);
  }

  const tabs: Array<[Source, string, ReactNode]> = [
    ['file', t('webCoachTabFile'), <FileUp key="file" {...icSm} />],
    ['sms', t('webCoachTabSms'), <MessageSquareText key="sms" {...icSm} />],
  ];

  return (
    <div>
      <PageHeader
        title={t('webCoachNavStatements')}
        description={t('webCoachStatementsIntro')}
        actions={
          <Link to="/app/transactions" className={dsButton('ghost', 'sm')}>
            {t('webCoachSeeTransactions')}
          </Link>
        }
      />
      {list.isPending ? (
        <SkeletonCards count={2} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : (
        <div className="grid gap-5">
          <div role="tablist" aria-label={t('webCoachAddHow')} className="flex gap-1 justify-self-start rounded-full bg-card p-1">
            {tabs.map(([value, label, icon]) => (
              <button
                key={value}
                type="button"
                role="tab"
                id={`${tabsId}-${value}`}
                aria-selected={source === value}
                aria-controls={`${tabsId}-panel`}
                onClick={() => setSource(value)}
                className={cx(
                  'inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold whitespace-nowrap transition-colors',
                  source === value ? 'bg-white text-navy shadow-sm' : 'text-muted hover:text-navy',
                )}
              >
                {icon}
                {label}
              </button>
            ))}
          </div>
          <div role="tabpanel" id={`${tabsId}-panel`} aria-labelledby={`${tabsId}-${source}`}>
            {source === 'file' ? (
              <UploadPanel terms={list.data.consent} limits={list.data.limits} onDone={uploaded} />
            ) : (
              <SmsPanel terms={list.data.consent} limits={list.data.sms ?? DEFAULT_SMS_LIMITS} onDone={uploaded} />
            )}
          </div>
          {openId && <ImportSummary id={openId} onClose={() => setOpenId(null)} />}
          <ImportsPanel imports={list.data.imports} openId={openId} onOpen={setOpenId} onDeleted={(id) => id === openId && setOpenId(null)} />
        </div>
      )}
    </div>
  );
}

/** The server's consent wording and the box to tick; nothing is sent before it is ticked. */
function ConsentBox({
  terms,
  agreed,
  onChange,
  label,
}: {
  terms: ImportConsentTerms;
  agreed: boolean;
  onChange: (agreed: boolean) => void;
  label: string;
}) {
  const id = useId();
  return (
    <div className="rounded-tile border border-mist bg-paper p-4 text-sm">
      <b className="block">{terms.title}</b>
      <p id={`${id}-terms`} className="mt-1 text-slate">
        {terms.text}
      </p>
      <label className="mt-3 flex items-start gap-2.5 font-semibold">
        <input
          type="checkbox"
          checked={agreed}
          aria-describedby={`${id}-terms`}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-0.5 size-4 accent-[var(--color-cyan-ink)]"
        />
        {label}
      </label>
    </div>
  );
}

function UploadPanel({
  terms,
  limits,
  onDone,
}: {
  terms: ImportConsentTerms;
  limits: ImportList['limits'];
  onDone: (detail: StatementImportDetail) => void;
}) {
  const { t } = useI18n();
  const notify = useToast();
  const client = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [asking, setAsking] = useState<{ wrong: boolean } | null>(null);
  // Held only between "Open file" and the request going out; never in state or the query cache.
  const password = useRef('');
  const sentPassword = useRef(false);
  const maxBytes = limits.max_bytes;
  const mb = Math.round(maxBytes / MB);
  const kinds = limits.kinds.length > 0 ? limits.kinds : ['csv'];
  const accept = kinds.flatMap((kind) => [`.${kind}`, ...(MIME[kind] ? [MIME[kind]] : [])]).join(',');

  const upload = useMutation({
    mutationFn: (chosen: File) => {
      const typed = password.current;
      password.current = '';
      sentPassword.current = typed !== '';
      setProgress(0);
      return api.uploadStatement(chosen, setProgress, typed || undefined);
    },
    onSuccess: (detail) => {
      setFile(null);
      setAgreed(false);
      setAsking(null);
      refreshMoneyViews(client);
      if (detail.status === 'needs_review') notify(t('webCoachStatementAddedReview'), 'info');
      else notify(t('webCoachStatementAdded'));
      onDone(detail);
    },
    onError: (failure) => {
      if (failureCode(failure) === 'pdf_password_required') {
        setAsking({ wrong: sentPassword.current });
        return;
      }
      setAsking(null);
      if (failure instanceof ApiError && failure.status === 413) setError(t('webCoachStatementTooBig', { mb }));
      else if (failure instanceof ApiError && failure.status === 415) setError(t('webCoachStatementWrongType'));
      else setError(errorMessage(failure, t('errorGeneric')));
    },
    onSettled: () => {
      password.current = '';
      sentPassword.current = false;
      setProgress(null);
    },
  });

  function choose(chosen: File | null) {
    setFile(chosen);
    setError(null);
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    choose(event.dataTransfer.files?.[0] ?? null);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) return setError(t('webCoachStatementPickFile'));
    if (!kinds.includes(fileKind(file))) return setError(t('webCoachStatementWrongTypeAny'));
    if (!agreed) return setError(t('webCoachStatementAgreeFirst'));
    if (file.size > maxBytes) return setError(t('webCoachStatementTooBig', { mb }));
    setError(null);
    upload.mutate(file);
  }

  function openWithPassword(typed: string) {
    if (!file) return;
    password.current = typed;
    setAsking(null);
    upload.mutate(file);
  }

  const percent = progress === null ? null : Math.round(progress * 100);
  return (
    <Panel title={t('webCoachStatementAddTitle')}>
      <form onSubmit={submit} noValidate className="mt-3 grid gap-4">
        <ol className="grid gap-1.5 text-sm text-slate">
          <li>1. {t('webCoachStatementStep1')}</li>
          <li>2. {t('webCoachStatementStep2')}</li>
          <li>3. {t('webCoachStatementStep3')}</li>
        </ol>
        <label
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={drop}
          className={cx(
            'flex cursor-pointer flex-col items-center justify-center gap-2 rounded-tile border-2 border-dashed px-4 py-8 text-center transition-colors',
            dragging ? 'border-cyan-ink bg-cyan-wash' : 'border-mist hover:bg-paper',
          )}
        >
          <Upload className="size-6 text-cyan-ink" aria-hidden />
          <span className="font-semibold break-all">{file ? file.name : t('webCoachStatementDrop')}</span>
          <span className="text-app-label text-slate">{t('webCoachStatementFileTypes', { mb })}</span>
          <input
            type="file"
            accept={accept}
            aria-label={t('webCoachStatementChoose')}
            className="sr-only"
            onChange={(event) => choose(event.target.files?.[0] ?? null)}
          />
        </label>
        <ConsentBox
          terms={terms}
          agreed={agreed}
          label={t('webCoachStatementAgree')}
          onChange={(next) => {
            setAgreed(next);
            setError(null);
          }}
        />
        {error && (
          <p role="alert" className="text-sm font-medium text-red-ink">
            {error}
          </p>
        )}
        {percent !== null && (
          <div className="grid gap-1.5">
            <div
              role="progressbar"
              aria-label={t('webCoachStatementUploading')}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              className="h-2 overflow-hidden rounded-full bg-[#eef2f7]"
            >
              <span className="block h-full rounded-full bg-cyan-ink transition-[width]" style={{ width: `${percent}%` }} />
            </div>
            <span className="text-app-label text-slate" aria-live="polite">
              {percent < 100 ? t('webCoachStatementUploadingPct', { percent }) : t('webCoachStatementReading')}
            </span>
          </div>
        )}
        <DsButton type="submit" size="sm" icon={<FileUp {...icSm} />} disabled={upload.isPending} aria-busy={upload.isPending || undefined}>
          {t('webCoachStatementUpload')}
        </DsButton>
      </form>
      <PasswordDialog
        open={asking !== null}
        wrong={asking?.wrong ?? false}
        name={file?.name ?? ''}
        onCancel={() => setAsking(null)}
        onSubmit={openWithPassword}
      />
    </Panel>
  );
}

/** Asks for a protected PDF's password. The typed text lives only in this dialog while it is open. */
function PasswordDialog({
  open,
  wrong,
  name,
  onCancel,
  onSubmit,
}: {
  open: boolean;
  wrong: boolean;
  name: string;
  onCancel: () => void;
  onSubmit: (password: string) => void;
}) {
  const { t } = useI18n();
  const [typed, setTyped] = useState('');
  const [empty, setEmpty] = useState(false);

  function close() {
    setTyped('');
    setEmpty(false);
    onCancel();
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!typed) return setEmpty(true);
    const value = typed;
    setTyped('');
    setEmpty(false);
    onSubmit(value);
  }

  return (
    <Dialog open={open} onClose={close} title={t('webCoachPdfPasswordTitle')}>
      <form onSubmit={submit} noValidate className="grid gap-3">
        <p className="text-sm text-slate">{t('webCoachPdfPasswordBody', { name })}</p>
        <Field
          label={t('webCoachPdfPasswordLabel')}
          hint={t('webCoachPdfPasswordHint')}
          error={empty ? t('webCoachPdfPasswordEmpty') : wrong ? t('webCoachPdfPasswordWrong') : null}
        >
          {(props) => (
            <Input
              {...props}
              type="password"
              autoComplete="off"
              autoFocus
              value={typed}
              onChange={(event) => {
                setTyped(event.target.value);
                setEmpty(false);
              }}
            />
          )}
        </Field>
        <div className="flex flex-wrap justify-end gap-2 pt-1">
          <DsButton variant="ghost" size="sm" onClick={close}>
            {t('cancel')}
          </DsButton>
          <DsButton type="submit" size="sm">
            {t('webCoachPdfPasswordOpen')}
          </DsButton>
        </div>
      </form>
    </Dialog>
  );
}

/** Messages separated by a blank line; lines inside one message are joined as the phone shows them. */
function splitMessages(text: string): string[] {
  return text
    .split(/\r?\n\s*\r?\n/)
    .map((part) => part.replace(/\s*\r?\n\s*/g, ' ').trim())
    .filter(Boolean);
}

function SmsPanel({
  terms,
  limits,
  onDone,
}: {
  terms: ImportConsentTerms;
  limits: { max_messages: number; max_body_chars: number };
  onDone: (detail: StatementImportDetail) => void;
}) {
  const { t } = useI18n();
  const notify = useToast();
  const client = useQueryClient();
  const [text, setText] = useState('');
  const [sender, setSender] = useState('');
  const [agreed, setAgreed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const count = splitMessages(text).length;

  const send = useMutation({
    mutationFn: (bodies: string[]) => {
      const received = new Date().toISOString();
      const from = sender.trim() || PASTED_SENDER;
      return api.importSms(bodies.map((body) => ({ sender: from, body, received_at: received })));
    },
    onSuccess: (detail) => {
      setText('');
      setAgreed(false);
      refreshMoneyViews(client);
      notify(t('webCoachSmsAdded'));
      onDone(detail);
    },
    onError: (failure) => setError(errorMessage(failure, t('errorGeneric'))),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    const bodies = splitMessages(text);
    if (bodies.length === 0) return setError(t('webCoachSmsEmpty'));
    if (bodies.length > limits.max_messages) return setError(t('webCoachSmsTooMany', { max: limits.max_messages }));
    const long = bodies.findIndex((body) => body.length > limits.max_body_chars);
    if (long >= 0) return setError(t('webCoachSmsTooLong', { number: long + 1, max: limits.max_body_chars }));
    if (!agreed) return setError(t('webCoachSmsAgreeFirst'));
    setError(null);
    send.mutate(bodies);
  }

  return (
    <Panel title={t('webCoachSmsTitle')}>
      <form onSubmit={submit} noValidate className="mt-3 grid gap-4">
        <p className="text-sm text-slate">{t('webCoachSmsIntro')}</p>
        <p className="rounded-tile bg-paper px-3 py-2 text-app-label text-slate">{t('webCoachSmsAndroidNote')}</p>
        <Field label={t('webCoachSmsLabel')} hint={t('webCoachSmsHint')}>
          {(props) => (
            <Textarea
              {...props}
              rows={8}
              value={text}
              onChange={(event) => {
                setText(event.target.value);
                setError(null);
              }}
              className="font-mono text-[13px]"
            />
          )}
        </Field>
        <span className="text-app-label text-slate" aria-live="polite">
          {t('webCoachSmsCount', { count })}
        </span>
        <Field label={t('webCoachSmsSender')} hint={t('webCoachSmsSenderHint')}>
          {(props) => <Input {...props} value={sender} maxLength={40} autoComplete="off" onChange={(event) => setSender(event.target.value)} />}
        </Field>
        <ConsentBox
          terms={terms}
          agreed={agreed}
          label={t('webCoachSmsAgree')}
          onChange={(next) => {
            setAgreed(next);
            setError(null);
          }}
        />
        {error && (
          <p role="alert" className="text-sm font-medium text-red-ink">
            {error}
          </p>
        )}
        <DsButton
          type="submit"
          size="sm"
          icon={<MessageSquareText {...icSm} />}
          disabled={send.isPending}
          aria-busy={send.isPending || undefined}
          className="justify-self-start"
        >
          {t('webCoachSmsSubmit')}
        </DsButton>
      </form>
    </Panel>
  );
}

function useImportLine() {
  const { t, locale } = useI18n();
  return (row: StatementImport) =>
    [
      [row.bank, row.masked_account].filter(Boolean).join(' '),
      row.period?.from && row.period.to
        ? t('webCoachStatementPeriod', { from: formatDate(row.period.from, locale), to: formatDate(row.period.to, locale) })
        : null,
    ]
      .filter(Boolean)
      .join(' · ');
}

function useImportName() {
  const { t } = useI18n();
  return (row: StatementImport) => row.original_name ?? (row.kind === 'sms' ? t('webCoachSmsUntitled') : t('webCoachUntitled'));
}

function text(item: ImportReview, key: string): string | null {
  const value = item[key];
  return typeof value === 'string' && value ? value : null;
}

/** Why the server wants the user to check this upload, in its words or ours, with the figures it found. */
function ReviewNote({ review }: { review: ImportReview[] }) {
  const { t } = useI18n();
  const words = useOwnWords();
  return (
    <div role="note" aria-label={t('webCoachReviewTitle')} className="mt-3 rounded-tile border border-amber/40 bg-amber-wash p-4 text-sm">
      <b className="block text-amber-ink">{t('webCoachReviewTitle')}</b>
      <p className="mt-1">{t('webCoachReviewBody')}</p>
      {review.length > 0 && (
        <ul className="mt-2 grid gap-3">
          {review.map((item, i) => {
            const stated = text(item, 'stated_closing');
            const computed = text(item, 'computed_closing');
            const gap = text(item, 'gap');
            return (
              <li key={`${item.code}-${i}`}>
                <span className="block font-semibold">{words(`webCoachReview_${item.code}`, item.detail)}</span>
                {stated && computed && (
                  <dl className="mt-2 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
                    <Kpi label={t('webCoachReviewStated')} value={formatInr(stated)} />
                    <Kpi label={t('webCoachReviewComputed')} value={formatInr(computed)} />
                    {gap && <Kpi label={t('webCoachReviewGap')} value={formatInr(gap)} tone="red" />}
                  </dl>
                )}
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

function ImportSummary({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useI18n();
  const words = useOwnWords();
  const line = useImportLine();
  const name = useImportName();
  const detail = useQuery({ queryKey: ['import', id], queryFn: () => api.importDetail(id) });
  if (detail.isPending) return <SkeletonCards count={1} />;
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />;
  const data = detail.data;
  const facts = data.facts.map((fact) => ({ ...fact, label: words(`webCoachFact_${fact.key}`, fact.label) }));
  return (
    <Panel
      aria-label={t('webCoachSummaryTitle')}
      title={t('webCoachSummaryTitle')}
      subtitle={[name(data), line(data)].filter(Boolean).join(' · ')}
      action={
        <button type="button" onClick={onClose} className="text-[13.5px] font-semibold text-cyan-ink hover:underline">
          {t('close')}
        </button>
      }
    >
      {data.status === 'needs_review' && <ReviewNote review={data.review ?? []} />}
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9rem,1fr))] gap-3">
        <Kpi label={t('webCoachRowsParsed')} value={String(data.rows.parsed)} />
        <Kpi label={t('webCoachRowsAdded')} value={String(data.rows.added)} tone="green" />
        <Kpi label={t('webCoachRowsDuplicate')} value={String(data.rows.duplicate)} />
        <Kpi label={t('webCoachRowsUnreadable')} value={String(data.rows.unreadable)} tone={data.rows.unreadable > 0 ? 'red' : undefined} />
      </dl>
      {data.unreadable_rows.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[32rem] text-left text-sm">
            <caption className="mb-2 text-left font-semibold">{t('webCoachUnreadableTitle')}</caption>
            <thead className="text-app-label text-slate">
              <tr>
                <th scope="col" className="py-2 pr-3 font-semibold">
                  {t('webCoachUnreadableRow')}
                </th>
                <th scope="col" className="py-2 pr-3 font-semibold">
                  {t('webCoachUnreadableReason')}
                </th>
                <th scope="col" className="py-2 font-semibold">
                  {t('webCoachUnreadableText')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-mist">
              {data.unreadable_rows.map((row, i) => (
                <tr key={`${row.row ?? 'x'}-${i}`}>
                  <td className="tabular py-2 pr-3 align-top">{row.row ?? '—'}</td>
                  <td className="py-2 pr-3 align-top">{row.reason}</td>
                  <td className="py-2 align-top font-mono text-[12px] break-all text-slate">{row.text ?? ''}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="mt-4 grid gap-3">
        <MoneySources facts={facts} />
        <Link to={`/app/transactions`} className={dsButton('ink', 'sm', 'justify-self-start')}>
          {t('webCoachSeeTransactions')}
        </Link>
      </div>
    </Panel>
  );
}

function ImportsPanel({
  imports,
  openId,
  onOpen,
  onDeleted,
}: {
  imports: StatementImport[];
  openId: string | null;
  onOpen: (id: string) => void;
  onDeleted: (id: string) => void;
}) {
  const { t, locale } = useI18n();
  const words = useOwnWords();
  const line = useImportLine();
  const importName = useImportName();
  const confirm = useConfirm();
  const notify = useToast();
  const client = useQueryClient();
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteImport(id),
    onSuccess: (result, id) => {
      onDeleted(id);
      client.removeQueries({ queryKey: ['import', id] });
      refreshMoneyViews(client);
      notify(t('webCoachImportDeleted', { count: result.deleted.transactions }));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  async function askDelete(row: StatementImport) {
    const ok = await confirm({
      title: t('webCoachDeleteImportTitle'),
      body: t('webCoachDeleteImportBody', { count: row.rows.added }),
      confirmLabel: t('webCoachDeleteImport'),
      danger: true,
    });
    if (ok) remove.mutate(row.id);
  }

  return (
    <Panel title={t('webCoachImportsTitle')}>
      {imports.length === 0 ? (
        <div className="mt-3">
          <EmptyState icon={<FileSpreadsheet />} title={t('webCoachImportsEmpty')}>
            {t('webCoachImportsEmptyBody')}
          </EmptyState>
        </div>
      ) : (
        <ul aria-label={t('webCoachImportsTitle')} className="mt-2 divide-y divide-mist">
          {imports.map((row) => {
            const name = importName(row);
            const Icon = row.kind === 'sms' ? MessageSquareText : row.kind === 'pdf' ? FileText : FileSpreadsheet;
            return (
              <li key={row.id} className="flex flex-wrap items-center gap-3 py-3">
                <IconTile tone="cyan" size={36}>
                  <Icon {...icSm} />
                </IconTile>
                <div className="min-w-0 flex-1">
                  <b className="block break-all">{name}</b>
                  <span className="block text-app-label text-slate">
                    {[line(row), t('webCoachImportedOn', { date: formatDate(row.imported_at, locale) })].filter(Boolean).join(' · ')}
                  </span>
                  <span className="tabular block text-app-label text-slate">
                    {t('webCoachImportCounts', { added: row.rows.added, duplicate: row.rows.duplicate, unreadable: row.rows.unreadable })}
                  </span>
                </div>
                {row.status !== 'completed' && (
                  <StatusPill tone={row.status === 'failed' ? 'red' : 'amber'}>
                    {words(`webCoachStatus_${row.status}`, humanize(row.status))}
                  </StatusPill>
                )}
                <div className="flex items-center gap-1">
                  <DsButton
                    variant="ghost"
                    size="sm"
                    aria-pressed={openId === row.id}
                    aria-label={t('webCoachViewSummaryFor', { name })}
                    onClick={() => onOpen(row.id)}
                  >
                    {t('webCoachViewSummary')}
                  </DsButton>
                  <DsButton
                    variant="danger"
                    size="sm"
                    aria-label={t('webCoachDeleteImportFor', { name })}
                    disabled={remove.isPending && remove.variables === row.id}
                    onClick={() => void askDelete(row)}
                    icon={<Trash2 {...icSm} />}
                  />
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}
