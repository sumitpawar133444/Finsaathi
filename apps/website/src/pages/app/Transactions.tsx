// /app/transactions: the user's transactions with their categories (FinSaathi Coach C4, docs/COACH_BUILD_PLAN.md).
// Filters live in the address (?month=YYYY-MM&category=&q=). A table on wide screens, cards at ≤768px. "Fix" changes
// one transaction's category, or every similar one after a preview from the server; the server then remembers it as
// a learned rule (/app/category-rules). Amounts are the server's own, each with its source (AGENTS rules 1 and 2).

import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeftRight, Pencil } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { ApplyTo, CategoryOption, Txn, TxnQuery } from '../../api/types';
import { CategoryChip, TxnAmount, refreshMoneyViews, useCategoryName } from '../../components/coachLook';
import { FactList, useSourceName } from '../../components/domain';
import { Dialog, useToast } from '../../components/feedback';
import { EmptyState, ErrorState, Field, Input, PageHeader, Select, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { DsButton, Panel, cx, dsButton, useMediaQuery } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';

const PAGE_SIZE = 50;
const MONTH = /^(\d{4})-(0[1-9]|1[0-2])$/;

/** "2026-11" -> the first and last calendar day of that month. */
function monthRange(month: string | null): { from: string; to: string } | null {
  const match = MONTH.exec(month ?? '');
  if (!match) return null;
  const last = new Date(Date.UTC(Number(match[1]), Number(match[2]), 0)).getUTCDate();
  return { from: `${month}-01`, to: `${month}-${String(last).padStart(2, '0')}` };
}

function txnName(txn: Txn): string {
  return txn.counterparty || txn.narration || '';
}

export function Transactions() {
  const { t } = useI18n();
  useTitle(t('webCoachNavTransactions'));
  const [params, setParams] = useSearchParams();
  const month = MONTH.test(params.get('month') ?? '') ? params.get('month') : null;
  const category = params.get('category') || null;
  const q = params.get('q') ?? '';
  const [search, setSearch] = useState(q);
  const [page, setPage] = useState(1);
  const [fixing, setFixing] = useState<Txn | null>(null);
  const narrow = useMediaQuery('(max-width: 768px)');

  function setFilter(key: string, value: string | null) {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
    setPage(1);
  }

  useEffect(() => {
    const typed = search.trim();
    if (typed === q) return;
    const timer = setTimeout(() => setFilter('q', typed || null), 300);
    return () => clearTimeout(timer);
  }, [search, q]);

  const range = monthRange(month);
  const query: TxnQuery = { from: range?.from, to: range?.to, category, q: q || null, page, page_size: PAGE_SIZE };
  const list = useQuery({ queryKey: ['transactions', query], queryFn: () => api.transactions(query), placeholderData: keepPreviousData });
  const categories = useQuery({ queryKey: ['categories'], queryFn: api.categories });
  const filtered = Boolean(month || category || q);

  return (
    <div>
      <PageHeader
        title={t('webCoachNavTransactions')}
        description={t('webCoachTxnIntro')}
        actions={
          <>
            <Link to="/app/category-rules" className={dsButton('ghost', 'sm')}>
              {t('webCoachNavRules')}
            </Link>
            <Link to="/app/statements" className={dsButton('ink', 'sm')}>
              {t('webCoachAddStatement')}
            </Link>
          </>
        }
      />
      <form
        role="search"
        aria-label={t('webCoachTxnFilters')}
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          setFilter('q', search.trim() || null);
        }}
        className="mb-5 grid gap-3 sm:grid-cols-[11rem_14rem_minmax(0,1fr)]"
      >
        <Field label={t('webCoachTxnMonth')}>
          {(props) => <Input {...props} type="month" value={month ?? ''} onChange={(event) => setFilter('month', event.target.value || null)} />}
        </Field>
        <Field label={t('webCoachTxnCategory')}>
          {(props) => (
            <Select {...props} value={category ?? ''} onChange={(event) => setFilter('category', event.target.value || null)}>
              <option value="">{t('webCoachTxnAllCategories')}</option>
              <CategoryOptions options={categories.data ?? []} />
            </Select>
          )}
        </Field>
        <Field label={t('webCoachTxnSearch')}>
          {(props) => (
            <Input {...props} type="search" value={search} placeholder={t('webCoachTxnSearchHint')} onChange={(event) => setSearch(event.target.value)} />
          )}
        </Field>
      </form>

      {list.isPending ? (
        <SkeletonCards count={3} />
      ) : list.isError ? (
        <ErrorState error={list.error} onRetry={() => void list.refetch()} />
      ) : list.data.total === 0 ? (
        filtered ? (
          <EmptyState icon={<ArrowLeftRight />} title={t('webCoachTxnNoMatch')}>
            <button
              type="button"
              className="font-semibold text-cyan-ink hover:underline"
              onClick={() => {
                setSearch('');
                setParams(new URLSearchParams(), { replace: true });
                setPage(1);
              }}
            >
              {t('webCoachTxnClearFilters')}
            </button>
          </EmptyState>
        ) : (
          <EmptyState icon={<ArrowLeftRight />} title={t('webCoachTxnEmpty')}>
            <p>{t('webCoachTxnEmptyBody')}</p>
            <Link to="/app/statements" className={dsButton('ink', 'sm', 'mt-3')}>
              {t('webCoachAddStatement')}
            </Link>
          </EmptyState>
        )
      ) : (
        <Panel>
          <p className="mb-2 text-app-label text-slate" aria-live="polite">
            {t('webCoachTxnCount', { count: list.data.total })}
          </p>
          {narrow ? <TxnCards items={list.data.items} onFix={setFixing} /> : <TxnTable items={list.data.items} onFix={setFixing} />}
          {(page > 1 || list.data.has_more) && (
            <nav aria-label={t('webCoachTxnPages')} className="mt-4 flex items-center justify-between gap-3">
              <DsButton variant="ghost" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
                {t('webCoachTxnPrev')}
              </DsButton>
              <span className="tabular text-app-label text-slate">{t('webCoachTxnPage', { page })}</span>
              <DsButton variant="ghost" size="sm" disabled={!list.data.has_more} onClick={() => setPage(page + 1)}>
                {t('webCoachTxnNext')}
              </DsButton>
            </nav>
          )}
          <p className="mt-3 border-t border-mist pt-3 text-app-label text-slate">{t('webCoachTxnSourcesNote')}</p>
        </Panel>
      )}
      {fixing && <FixDialog txn={fixing} categories={categories.data ?? []} onClose={() => setFixing(null)} />}
    </div>
  );
}

function CategoryOptions({ options }: { options: CategoryOption[] }) {
  const name = useCategoryName();
  return (
    <>
      {options.map((option) => (
        <option key={option.id} value={option.id}>
          {name(option.label, option.id)}
        </option>
      ))}
    </>
  );
}

function TxnSource({ txn }: { txn: Txn }) {
  const sourceName = useSourceName();
  const account = [txn.account.bank, txn.account.masked_number].filter(Boolean).join(' ');
  return (
    <span className="block text-app-label text-slate" title={txn.source_ref}>
      {[account, sourceName(txn.source)].filter(Boolean).join(' · ')}
    </span>
  );
}

function FixButton({ txn, onFix }: { txn: Txn; onFix: (txn: Txn) => void }) {
  const { t } = useI18n();
  return (
    <DsButton
      variant="ghost"
      size="sm"
      className="h-9! px-3!"
      icon={<Pencil size={15} strokeWidth={1.8} aria-hidden />}
      aria-label={t('webCoachFixFor', { name: txnName(txn) })}
      onClick={() => onFix(txn)}
    >
      {t('webCoachFix')}
    </DsButton>
  );
}

function TxnTable({ items, onFix }: { items: Txn[]; onFix: (txn: Txn) => void }) {
  const { t, locale } = useI18n();
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{t('webCoachNavTransactions')}</caption>
        <thead className="text-app-label text-slate">
          <tr className="border-b border-mist">
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('webCoachTxnDate')}
            </th>
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('webCoachTxnDetails')}
            </th>
            <th scope="col" className="py-2 pr-3 font-semibold">
              {t('webCoachTxnCategory')}
            </th>
            <th scope="col" className="py-2 pr-3 text-right font-semibold">
              {t('webCoachTxnAmount')}
            </th>
            <th scope="col" className="py-2">
              <span className="sr-only">{t('webCoachFix')}</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-mist">
          {items.map((txn) => (
            <tr key={txn.id}>
              <td className="tabular py-3 pr-3 align-top whitespace-nowrap">{formatDate(txn.date, locale)}</td>
              <td className="max-w-[26rem] py-3 pr-3 align-top">
                <span className="block font-semibold break-all">{txnName(txn)}</span>
                <TxnSource txn={txn} />
              </td>
              <td className="py-3 pr-3 align-top">
                <CategoryChip txn={txn} />
              </td>
              <td className="py-3 pr-3 text-right align-top">
                <TxnAmount txn={txn} />
              </td>
              <td className="py-2 text-right align-top">
                <FixButton txn={txn} onFix={onFix} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function TxnCards({ items, onFix }: { items: Txn[]; onFix: (txn: Txn) => void }) {
  const { t, locale } = useI18n();
  return (
    <ul aria-label={t('webCoachNavTransactions')} className="divide-y divide-mist">
      {items.map((txn) => (
        <li key={txn.id} className="grid gap-2 py-3">
          <div className="flex items-start gap-3">
            <div className="min-w-0 flex-1">
              <span className="block font-semibold break-all">{txnName(txn)}</span>
              <span className="tabular block text-app-label text-slate">{formatDate(txn.date, locale)}</span>
            </div>
            <TxnAmount txn={txn} />
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CategoryChip txn={txn} />
            <FixButton txn={txn} onFix={onFix} />
          </div>
          <TxnSource txn={txn} />
        </li>
      ))}
    </ul>
  );
}

function FixDialog({ txn, categories, onClose }: { txn: Txn; categories: CategoryOption[]; onClose: () => void }) {
  const { t, locale } = useI18n();
  const notify = useToast();
  const client = useQueryClient();
  const [category, setCategory] = useState(txn.category ?? '');
  const [applyTo, setApplyTo] = useState<ApplyTo>('this');
  const preview = useQuery({
    queryKey: ['transactions-similar', txn.id, category],
    queryFn: () => api.similarTransactions(txn.id, category),
    enabled: applyTo === 'similar' && Boolean(category),
  });
  const apply = useMutation({
    mutationFn: () => api.recategorise(txn.id, category, applyTo),
    onSuccess: (result) => {
      refreshMoneyViews(client);
      notify(applyTo === 'similar' ? t('webCoachFixedSimilar', { count: result.updated }) : t('webCoachFixedOne'));
      onClose();
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const ready = Boolean(category) && (applyTo === 'similar' || category !== txn.category);
  const facts = [
    { key: 'amount', label: t('webCoachTxnAmount'), value: txn.amount, source: txn.source, source_ref: txn.source_ref, observed_at: txn.observed_at },
  ];

  return (
    <Dialog
      open
      wide
      onClose={onClose}
      title={t('webCoachFixTitle')}
      footer={
        <>
          <DsButton variant="ghost" size="sm" onClick={onClose}>
            {t('cancel')}
          </DsButton>
          <DsButton size="sm" disabled={!ready || apply.isPending} aria-busy={apply.isPending || undefined} onClick={() => apply.mutate()}>
            {t('webCoachFixApply')}
          </DsButton>
        </>
      }
    >
      <div className="grid gap-4">
        <div>
          <b className="block break-all">{txnName(txn)}</b>
          <span className="text-sm text-slate">
            {formatDate(txn.date, locale)} · <TxnAmount txn={txn} />
          </span>
          <div className="mt-2">
            <CategoryChip txn={txn} />
          </div>
          <FactList facts={facts} />
        </div>
        <Field label={t('webCoachTxnCategory')}>
          {(props) => (
            <Select {...props} value={category} onChange={(event) => setCategory(event.target.value)}>
              {!category && <option value="">{t('webCoachPickCategory')}</option>}
              <CategoryOptions options={categories} />
            </Select>
          )}
        </Field>
        <fieldset className="grid gap-2">
          <legend className="mb-1.5 text-sm font-semibold">{t('webCoachApplyTo')}</legend>
          {(['this', 'similar'] as const).map((value) => (
            <label
              key={value}
              className={cx(
                'flex cursor-pointer items-start gap-2.5 rounded-tile border p-3 text-sm',
                applyTo === value ? 'border-cyan-ink bg-cyan-wash' : 'border-mist',
              )}
            >
              <input type="radio" name="apply-to" value={value} checked={applyTo === value} onChange={() => setApplyTo(value)} className="mt-0.5" />
              <span>
                <b className="block">{value === 'this' ? t('webCoachApplyThis') : t('webCoachApplySimilar')}</b>
                <span className="text-slate">{value === 'this' ? t('webCoachApplyThisHint') : t('webCoachApplySimilarHint')}</span>
              </span>
            </label>
          ))}
        </fieldset>
        {applyTo === 'similar' && category && (
          <section aria-label={t('webCoachPreview')} className="rounded-tile bg-paper p-4 text-sm">
            {preview.isPending ? (
              <p className="text-slate">{t('webCoachPreviewLoading')}</p>
            ) : preview.isError ? (
              <ErrorState error={preview.error} onRetry={() => void preview.refetch()} />
            ) : (
              <>
                <p className="font-semibold">
                  {t('webCoachPreviewCount', { count: preview.data.would_change, match: preview.data.rule.match_value })}
                </p>
                <p className="mt-1 text-slate">{t('webCoachPreviewFuture', { match: preview.data.rule.match_value })}</p>
                {preview.data.kept_user_fixes > 0 && (
                  <p className="mt-1 text-slate">{t('webCoachPreviewKept', { count: preview.data.kept_user_fixes })}</p>
                )}
                {preview.data.sample.length > 0 && (
                  <ul aria-label={t('webCoachPreviewSamples')} className="mt-3 divide-y divide-mist">
                    {preview.data.sample.map((row) => (
                      <li key={row.id} className="flex items-baseline gap-3 py-2">
                        <span className="tabular shrink-0 text-app-label text-slate">{formatDate(row.date, locale)}</span>
                        <span className="min-w-0 flex-1 break-all">{txnName(row)}</span>
                        <TxnAmount txn={row} />
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </section>
        )}
      </div>
    </Dialog>
  );
}