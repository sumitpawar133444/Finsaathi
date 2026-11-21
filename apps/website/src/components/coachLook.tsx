// Shared look for the FinSaathi Coach pages (statements, transactions, learned rules): category names in the
// user's language, the category chip with its "learned" / "you set" marker, and what to refresh after a change.

import type { QueryClient } from '@tanstack/react-query';

import type { LocalisedLabel, Txn } from '../api/types';
import { StatusPill, cx } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { formatInr } from '../lib/format';
import { humanize } from './domain';

/** The server's label in the chosen language, else English, else the id made readable. */
export function useCategoryName() {
  const { locale } = useI18n();
  return (label: LocalisedLabel | null | undefined, id: string | null | undefined) =>
    label?.[locale] ?? label?.en ?? (id ? humanize(id) : '');
}

export function CategoryChip({ txn }: { txn: Pick<Txn, 'category' | 'category_label' | 'category_source'> }) {
  const { t } = useI18n();
  const name = useCategoryName();
  const marker =
    txn.category_source === 'learned' ? t('webCoachMarkLearned') : txn.category_source === 'user' ? t('webCoachMarkYouSet') : null;
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <StatusPill tone="cyan">{name(txn.category_label, txn.category) || t('webCoachUncategorised')}</StatusPill>
      {marker && (
        <StatusPill tone={txn.category_source === 'learned' ? 'green' : 'amber'} className="h-6 px-2 text-[11.5px]">
          {marker}
        </StatusPill>
      )}
    </span>
  );
}

/** The server's amount, with "+" for money in; never computed on (AGENTS rule 1). */
export function TxnAmount({ txn, className }: { txn: Pick<Txn, 'amount' | 'type'>; className?: string }) {
  const credit = txn.type === 'CREDIT';
  return (
    <span className={cx('tabular font-semibold whitespace-nowrap', credit && 'text-green-ink', className)}>
      {credit ? '+' : ''}
      {formatInr(txn.amount)}
    </span>
  );
}

/** Everything that reads transactions, after an upload, a delete or a category fix. */
export function refreshMoneyViews(client: QueryClient): void {
  for (const key of ['imports', 'import', 'transactions', 'transactions-similar', 'categories', 'category-rules', 'insights', 'what-if', 'cashflow', 'subscriptions']) {
    void client.invalidateQueries({ queryKey: [key] });
  }
}
