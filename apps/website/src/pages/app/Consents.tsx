import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ExternalLink, Plus, ShieldCheck, ToggleRight } from 'lucide-react';
import { useEffect } from 'react';
import { useSearchParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { Consent, ConsentRevoked } from '../../api/types';
import { SectionTitle, StatusBadge, useLabel } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { Badge, Button, Card, EmptyState, ErrorState, PageHeader, SkeletonCards, errorMessage, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';

const LIVE = ['ACTIVE', 'PENDING', 'PAUSED'];

function held(consent: Consent): number {
  return Object.values(consent.data_held).reduce((sum, count) => sum + count, 0);
}

export function Consents() {
  const { t, locale } = useI18n();
  const label = useLabel();
  const confirm = useConfirm();
  const notify = useToast();
  const queryClient = useQueryClient();
  const [params, setParams] = useSearchParams();
  useTitle(t('consentsTitle'));

  const consents = useQuery({
    queryKey: ['consents'],
    queryFn: api.consents,
    refetchInterval: (query) => ((query.state.data ?? []).some((item) => item.status === 'PENDING') ? 2000 : false),
  });
  const templates = useQuery({ queryKey: ['templates'], queryFn: api.consentTemplates });
  // ?template=affordability (from "Can I afford it?"): the consent a feature asked for, highlighted and scrolled to.
  const wanted = params.get('template');
  const ready = consents.isSuccess && templates.isSuccess;

  useEffect(() => {
    if (!wanted || !ready) return;
    document.getElementById(`consent-${wanted}`)?.scrollIntoView?.({ block: 'center' });
  }, [wanted, ready]);

  useEffect(() => {
    if (params.get('returned')) {
      notify(t('consentReturned'), 'info');
      void queryClient.invalidateQueries({ queryKey: ['consents'] });
      setParams((current) => {
        current.delete('returned');
        return current;
      }, { replace: true });
    }
  }, [params, setParams, notify, t, queryClient]);

  const refreshAll = () => {
    for (const key of ['consents', 'alerts', 'readiness']) void queryClient.invalidateQueries({ queryKey: [key] });
  };

  const revoke = useMutation({
    mutationFn: (id: string) => api.revokeConsent(id),
    onSuccess: (result: ConsentRevoked) => {
      refreshAll();
      notify(t('consentRevokedToast', { count: held({ ...result.consent, data_held: result.deleted }) }));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const revokeAll = useMutation({
    mutationFn: api.revokeAllConsents,
    onSuccess: () => {
      refreshAll();
      notify(t('allRevokedToast'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const create = useMutation({
    mutationFn: ({ template }: { template: string; tab: Window | null }) =>
      api.createConsent(template, `${window.location.origin}/app/consents?returned=1`),
    onSuccess: (created, { tab }) => {
      void queryClient.invalidateQueries({ queryKey: ['consents'] });
      if (tab) tab.location.href = created.redirect_url;
      else window.location.assign(created.redirect_url);
      notify(t('consentOpened'), 'info');
    },
    onError: (error, { tab }) => {
      tab?.close();
      notify(errorMessage(error, t('errorGeneric')), 'bad');
    },
  });

  const all = consents.data ?? [];
  const live = all.filter((item) => LIVE.includes(item.status));
  const past = all.filter((item) => !LIVE.includes(item.status));
  const liveTemplates = new Set(live.map((item) => item.template));
  const available = (templates.data ?? []).filter((template) => !liveTemplates.has(template.name));

  return (
    <div>
      <PageHeader
        title={t('consentsTitle')}
        description={t('consentsIntro')}
        actions={
          live.length > 0 ? (
            <Button
              variant="danger"
              loading={revokeAll.isPending}
              onClick={async () => {
                if (await confirm({ title: t('revokeAll'), body: t('revokeAllConfirm'), confirmLabel: t('revokeAll'), danger: true })) {
                  revokeAll.mutate();
                }
              }}
            >
              {t('revokeAll')}
            </Button>
          ) : undefined
        }
      />
      <p className="mb-6 flex items-start gap-3 rounded-card bg-cyan/10 p-4 text-sm text-navy">
        <ShieldCheck className="mt-0.5 size-5 shrink-0 text-cyan-ink" aria-hidden />
        {t('consentsAaNote')}
      </p>

      {consents.isPending ? (
        <SkeletonCards count={2} />
      ) : consents.isError ? (
        <ErrorState error={consents.error} onRetry={() => void consents.refetch()} />
      ) : (
        <div className="space-y-8">
          <section>
            <SectionTitle>{t('consentsOn')}</SectionTitle>
            {live.length === 0 ? (
              <EmptyState icon={<ToggleRight />} title={t('noConsents')}>
                {t('noConsentsBody')}
              </EmptyState>
            ) : (
              <ul className="grid gap-4 lg:grid-cols-2">
                {live.map((consent) => (
                  <Card
                    as="li"
                    key={consent.id}
                    id={consent.template ? `consent-${consent.template}` : undefined}
                    className={consent.template === wanted ? 'ring-2! ring-cyan-ink!' : undefined}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <h3 className="text-lg font-bold">{consent.title ?? consent.template}</h3>
                      <StatusBadge status={consent.status} />
                    </div>
                    {consent.purpose_text && <p className="mt-2 text-muted">{consent.purpose_text}</p>}
                    <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
                      <div className="rounded-xl bg-card p-3">
                        <dt className="text-muted">{t('dataHeldLabel')}</dt>
                        <dd className="tabular font-semibold">{t('recordsHeld', { count: held(consent) })}</dd>
                      </div>
                      <div className="rounded-xl bg-card p-3">
                        <dt className="text-muted">{t('validTill')}</dt>
                        <dd className="font-semibold">{consent.expires_at ? formatDate(consent.expires_at, locale) : '—'}</dd>
                      </div>
                    </dl>
                    {consent.used_by.length > 0 && (
                      <div className="mt-3 flex flex-wrap gap-1.5">
                        {consent.used_by.map((use) => (
                          <Badge key={use}>{label('use_', use)}</Badge>
                        ))}
                      </div>
                    )}
                    {consent.status === 'PENDING' && (
                      <p className="mt-3 text-sm font-semibold text-amber-ink" role="status">
                        {t('consentPending')}
                      </p>
                    )}
                    <div className="mt-4 flex justify-end">
                      <Button
                        variant="danger"
                        size="sm"
                        loading={revoke.isPending && revoke.variables === consent.id}
                        onClick={async () => {
                          const ok = await confirm({
                            title: t('turnOff'),
                            body: t('revokeConfirm', { title: consent.title ?? '' }),
                            confirmLabel: t('turnOff'),
                            danger: true,
                          });
                          if (ok) revoke.mutate(consent.id);
                        }}
                      >
                        {t('turnOff')}
                      </Button>
                    </div>
                  </Card>
                ))}
              </ul>
            )}
          </section>

          {available.length > 0 && (
            <section>
              <SectionTitle>{t('consentsAvailable')}</SectionTitle>
              <ul className="grid gap-4 lg:grid-cols-2">
                {available.map((template) => (
                  <Card
                    as="li"
                    key={template.name}
                    id={`consent-${template.name}`}
                    aria-label={template.title}
                    className={template.name === wanted ? 'flex flex-col ring-2! ring-cyan-ink!' : 'flex flex-col'}
                  >
                    {template.name === wanted && <Badge tone="info" className="mb-2 self-start">{t('webAffordConsentHighlight')}</Badge>}
                    <h3 className="text-lg font-bold">{template.title}</h3>
                    <p className="mt-2 flex-1 text-muted">{template.purpose_text}</p>
                    <p className="mt-3 text-xs text-muted">
                      {t('consentTerms', {
                        months: template.data_range_months,
                        types: template.fi_types.map((type) => label('fi_', type)).join(', '),
                      })}
                    </p>
                    <div className="mt-4">
                      <Button
                        icon={<Plus className="size-4" aria-hidden />}
                        loading={create.isPending && create.variables?.template === template.name}
                        onClick={() => {
                          // Opened now, inside the click, so pop-up blockers allow it; the AA page gets no handle
                          // back to Saathi.
                          const tab = window.open('', '_blank');
                          if (tab) tab.opener = null;
                          create.mutate({ template: template.name, tab });
                        }}
                      >
                        {t('approveOnAa')}
                        <ExternalLink className="size-3.5" aria-hidden />
                      </Button>
                    </div>
                  </Card>
                ))}
              </ul>
            </section>
          )}

          {past.length > 0 && (
            <details className="rounded-card bg-white p-5 ring-1 ring-line">
              <summary className="cursor-pointer font-semibold">{t('consentsPast', { count: past.length })}</summary>
              <ul className="mt-3 divide-y divide-line">
                {past.map((consent) => (
                  <li key={consent.id} className="flex items-center justify-between gap-3 py-3 text-sm">
                    <span>
                      {consent.title ?? consent.template}
                      {consent.created_at && <span className="text-muted"> · {formatDate(consent.created_at, locale)}</span>}
                    </span>
                    <StatusBadge status={consent.status} />
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
