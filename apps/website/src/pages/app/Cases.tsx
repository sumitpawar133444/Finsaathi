import { useQuery } from '@tanstack/react-query';
import { ChevronRight, FolderClock, Siren } from 'lucide-react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import { StatusBadge, useLabel } from '../../components/domain';
import { EmptyState, ErrorState, LinkButton, PageHeader, SkeletonCards, useTitle } from '../../components/ui';
import { ActingForPill } from '../../ds/sos';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDateTime } from '../../lib/format';
import { personLabel, useActingFor } from '../../state/actingFor';

export function Cases() {
  const { t, locale } = useI18n();
  const label = useLabel();
  const acting = useActingFor();
  useTitle(t('navCases'));
  const cases = useQuery({ queryKey: ['cases'], queryFn: api.cases });
  // Acting for someone (§9) narrows the list to the cases opened for them.
  const shown = (cases.data ?? []).filter((item) => !acting.person || item.acting_for?.user_id === acting.selected);

  return (
    <div>
      <PageHeader
        title={t('navCases')}
        description={
          acting.person ? (
            <span className="flex flex-wrap items-center gap-2">
              <ActingForPill>{t('actingForName', { name: personLabel(acting.person) })}</ActingForPill>
              {t('casesForPerson', { name: personLabel(acting.person) })}
            </span>
          ) : (
            t('casesIntro')
          )
        }
        actions={
          <LinkButton to="/app/assistant" variant="sos" icon={<Siren className="size-4" aria-hidden />}>
            {t('startSos')}
          </LinkButton>
        }
      />
      {cases.isPending ? (
        <SkeletonCards />
      ) : cases.isError ? (
        <ErrorState error={cases.error} onRetry={() => void cases.refetch()} />
      ) : shown.length === 0 ? (
        <EmptyState icon={<FolderClock />} title={t('noCases')}>
          {t('noCasesBody')}
        </EmptyState>
      ) : (
        <ul className="grid gap-3">
          {shown.map((item) => (
            <li key={item.id}>
              <Link
                to={`/app/cases/${item.id}`}
                className="flex items-center gap-4 rounded-card bg-white p-5 shadow-card ring-1 ring-line/60 transition-shadow hover:shadow-lift"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-lg font-bold">{item.summary ?? label('playbook_', item.playbook)}</p>
                  <p className="mt-1 text-sm text-muted">
                    {[
                      item.acting_for ? t('planFor', { name: item.acting_for.label }) : null,
                      item.raised_by ? t('raisedBy', { name: item.raised_by.name }) : null,
                      item.timeline[0]?.at ? formatDateTime(item.timeline[0].at, locale) : null,
                    ]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                </div>
                <StatusBadge status={item.status} />
                <ChevronRight className="size-5 text-muted" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
