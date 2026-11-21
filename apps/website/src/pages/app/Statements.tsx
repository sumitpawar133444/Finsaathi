// /app/statements: add a bank statement (FinSaathi Coach C1, docs/COACH_BUILD_PLAN.md). Nothing is sent until the
// user ticks the server's own consent wording (AGENTS rule 4); each upload is its own consent. The summary shows the
// server's counts with a source for each (AGENTS rules 1 and 2). Deleting an upload deletes its file and every
// transaction read from it.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { FileSpreadsheet, FileUp, Trash2, Upload } from 'lucide-react';
import { useId, useState, type DragEvent, type FormEvent } from 'react';
import { Link } from 'react-router';

import { ApiError } from '../../api/client';
import { api } from '../../api/endpoints';
import type { ImportConsentTerms, StatementImport, StatementImportDetail } from '../../api/types';
import { refreshMoneyViews } from '../../components/coachLook';
import { humanize } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { Kpi, MoneySources, useOwnWords } from '../../components/moneyLook';
import { EmptyState, ErrorState, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { DsButton, IconTile, Panel, StatusPill, cx, dsButton, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';

const ACCEPT = '.csv,text/csv';
const MB = 1024 * 1024;

export function Statements() {
  const { t } = useI18n();
  useTitle(t('webCoachNavStatements'));
  const client = useQueryClient();
  const list = useQuery({ queryKey: ['imports'], queryFn: api.imports });
  const [openId, setOpenId] = useState<string | null>(null);

  function uploaded(detail: StatementImportDetail) {
    client.setQueryData(['import', detail.id], detail);
    setOpenId(detail.id);
  }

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
          <UploadPanel terms={list.data.consent} maxBytes={list.data.limits.max_bytes} onDone={uploaded} />
          {openId && <ImportSummary id={openId} onClose={() => setOpenId(null)} />}
          <ImportsPanel imports={list.data.imports} openId={openId} onOpen={setOpenId} onDeleted={(id) => id === openId && setOpenId(null)} />
        </div>
      )}
    </div>
  );
}

function UploadPanel({
  terms,
  maxBytes,
  onDone,
}: {
  terms: ImportConsentTerms;
  maxBytes: number;
  onDone: (detail: StatementImportDetail) => void;
}) {
  const { t } = useI18n();
  const notify = useToast();
  const client = useQueryClient();
  const id = useId();
  const [file, setFile] = useState<File | null>(null);
  const [agreed, setAgreed] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const mb = Math.round(maxBytes / MB);

  const upload = useMutation({
    mutationFn: (chosen: File) => {
      setProgress(0);
      return api.uploadStatement(chosen, setProgress);
    },
    onSuccess: (detail) => {
      setFile(null);
      setAgreed(false);
      refreshMoneyViews(client);
      notify(t('webCoachStatementAdded'));
      onDone(detail);
    },
    onError: (failure) => {
      if (failure instanceof ApiError && failure.status === 413) setError(t('webCoachStatementTooBig', { mb }));
      else if (failure instanceof ApiError && failure.status === 415) setError(t('webCoachStatementWrongType'));
      else setError(errorMessage(failure, t('errorGeneric')));
    },
    onSettled: () => setProgress(null),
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
    if (!agreed) return setError(t('webCoachStatementAgreeFirst'));
    if (file.size > maxBytes) return setError(t('webCoachStatementTooBig', { mb }));
    setError(null);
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
            accept={ACCEPT}
            aria-label={t('webCoachStatementChoose')}
            className="sr-only"
            onChange={(event) => choose(event.target.files?.[0] ?? null)}
          />
        </label>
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
              onChange={(event) => {
                setAgreed(event.target.checked);
                setError(null);
              }}
              className="mt-0.5 size-4 accent-[var(--color-cyan-ink)]"
            />
            {t('webCoachStatementAgree')}
          </label>
        </div>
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

function ImportSummary({ id, onClose }: { id: string; onClose: () => void }) {
  const { t } = useI18n();
  const words = useOwnWords();
  const line = useImportLine();
  const detail = useQuery({ queryKey: ['import', id], queryFn: () => api.importDetail(id) });
  if (detail.isPending) return <SkeletonCards count={1} />;
  if (detail.isError) return <ErrorState error={detail.error} onRetry={() => void detail.refetch()} />;
  const data = detail.data;
  const facts = data.facts.map((fact) => ({ ...fact, label: words(`webCoachFact_${fact.key}`, fact.label) }));
  return (
    <Panel
      aria-label={t('webCoachSummaryTitle')}
      title={t('webCoachSummaryTitle')}
      subtitle={[data.original_name, line(data)].filter(Boolean).join(' · ')}
      action={
        <button type="button" onClick={onClose} className="text-[13.5px] font-semibold text-cyan-ink hover:underline">
          {t('close')}
        </button>
      }
    >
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
            const name = row.original_name ?? t('webCoachUntitled');
            return (
              <li key={row.id} className="flex flex-wrap items-center gap-3 py-3">
                <IconTile tone="cyan" size={36}>
                  <FileSpreadsheet {...icSm} />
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
