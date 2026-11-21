// /app/category-rules: what Saathi learned from "All similar" fixes (FinSaathi Coach C4). Deleting a rule reverts
// only the transactions it set; the server says how many (`transactions_now`) and does the reverting.

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Tags, Trash2 } from 'lucide-react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import type { CategoryRule } from '../../api/types';
import { refreshMoneyViews, useCategoryName } from '../../components/coachLook';
import { humanize } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { useOwnWords } from '../../components/moneyLook';
import { EmptyState, ErrorState, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { DsButton, IconTile, Panel, StatusPill, dsButton, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr } from '../../lib/format';

function changes(rule: CategoryRule): number {
  return rule.transactions_now ?? rule.hits;
}

function useRuleDetail() {
  const { t, locale } = useI18n();
  const words = useOwnWords();
  return (rule: CategoryRule) => {
    const band =
      rule.amount_min && rule.amount_max
        ? t('webCoachRuleBetween', { min: formatInr(rule.amount_min), max: formatInr(rule.amount_max) })
        : rule.amount_min
          ? t('webCoachRuleFrom', { min: formatInr(rule.amount_min) })
          : rule.amount_max
            ? t('webCoachRuleUpTo', { max: formatInr(rule.amount_max) })
            : null;
    return [
      words(`webCoachMatch_${rule.match_kind}`, humanize(rule.match_kind)),
      rule.txn_type ? words(`webCoachType_${rule.txn_type}`, humanize(rule.txn_type)) : null,
      band,
      t('webCoachRuleSince', { date: formatDate(rule.created_at, locale) }),
    ]
      .filter(Boolean)
      .join(' · ');
  };
}

export function CategoryRules() {
  const { t } = useI18n();
  useTitle(t('webCoachNavRules'));
  const name = useCategoryName();
  const detail = useRuleDetail();
  const confirm = useConfirm();
  const notify = useToast();
  const client = useQueryClient();
  const rules = useQuery({ queryKey: ['category-rules'], queryFn: api.categoryRules });
  const remove = useMutation({
    mutationFn: (id: string) => api.deleteCategoryRule(id),
    onSuccess: (result) => {
      refreshMoneyViews(client);
      notify(t('webCoachRuleDeleted', { count: result.reverted }));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  async function askDelete(rule: CategoryRule) {
    const ok = await confirm({
      title: t('webCoachUndoRuleTitle', { count: changes(rule) }),
      body: t('webCoachUndoRuleBody', { match: rule.match_value }),
      confirmLabel: t('webCoachDeleteRule'),
      danger: true,
    });
    if (ok) remove.mutate(rule.id);
  }

  const active = (rules.data ?? []).filter((rule) => !rule.disabled_at);
  return (
    <div>
      <PageHeader
        title={t('webCoachNavRules')}
        description={t('webCoachRulesIntro')}
        actions={
          <Link to="/app/transactions" className={dsButton('ghost', 'sm')}>
            {t('webCoachNavTransactions')}
          </Link>
        }
      />
      {rules.isPending ? (
        <SkeletonCards count={2} />
      ) : rules.isError ? (
        <ErrorState error={rules.error} onRetry={() => void rules.refetch()} />
      ) : active.length === 0 ? (
        <EmptyState icon={<Tags />} title={t('webCoachRulesEmpty')}>
          {t('webCoachRulesEmptyBody')}
        </EmptyState>
      ) : (
        <Panel>
          <ul aria-label={t('webCoachNavRules')} className="divide-y divide-mist">
            {active.map((rule) => (
              <li key={rule.id} className="flex flex-wrap items-center gap-3 py-3">
                <IconTile tone="green" size={36}>
                  <Tags {...icSm} />
                </IconTile>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <b className="break-all">{rule.match_value}</b>
                    <span aria-hidden className="text-slate">
                      →
                    </span>
                    <span className="sr-only">{t('webCoachRuleGoesTo')}</span>
                    <StatusPill tone="cyan">{name(rule.category_label, rule.category)}</StatusPill>
                  </div>
                  <span className="block text-app-label text-slate">{detail(rule)}</span>
                  <span className="tabular block text-app-label text-slate">{t('webCoachRuleChanges', { count: changes(rule) })}</span>
                </div>
                <DsButton
                  variant="danger"
                  size="sm"
                  aria-label={t('webCoachDeleteRuleFor', { match: rule.match_value })}
                  disabled={remove.isPending && remove.variables === rule.id}
                  onClick={() => void askDelete(rule)}
                  icon={<Trash2 {...icSm} />}
                />
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}
