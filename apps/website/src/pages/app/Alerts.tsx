import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Bell, CheckCircle2, ChevronRight, Lightbulb, ShieldAlert } from 'lucide-react';
import { useEffect } from 'react';
import { Link, useSearchParams } from 'react-router';

import { api } from '../../api/endpoints';
import type { SaathiAlert, SubscriptionFeedback } from '../../api/types';
import { isNudgeAlert, isSubscriptionAlert, reviewMonth, suggestionPath, useAlertKind, useAlertText } from '../../components/alertLook';
import { FactList, Linkified, SectionTitle, StatusBadge, useLabel } from '../../components/domain';
import { useToast } from '../../components/feedback';
import { moneyFactFormat, planFactFormat } from '../../components/moneyLook';
import { SubscriptionFeedbackButtons } from '../../components/subscriptionLook';
import { Badge, Button, Card, EmptyState, ErrorState, LinkButton, PageHeader, SkeletonCards, cn, errorMessage, severityTone, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate } from '../../lib/format';

function AlertDetail({ alert, onBack }: { alert: SaathiAlert; onBack: () => void }) {
  const { t, locale } = useI18n();
  const label = useLabel();
  const kind = useAlertKind();
  const text = useAlertText()(alert);
  const notify = useToast();
  const queryClient = useQueryClient();
  const update = (next: SaathiAlert) =>
    queryClient.setQueryData<SaathiAlert[]>(['alerts'], (current) => current?.map((item) => (item.id === next.id ? next : item)));
  const act = useMutation({
    mutationFn: () => api.actOnAlert(alert.id),
    onSuccess: (next) => {
      update(next);
      notify(t('markedDone'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const dismiss = useMutation({
    mutationFn: () => api.dismissAlert(alert.id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ['alerts'] });
      notify(t('dismissed'));
      onBack();
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const subscription = isSubscriptionAlert(alert);
  const month = reviewMonth(alert);
  const all = alert.data.suggestions ?? [];
  const answers = subscription ? all.filter((suggestion) => suggestion.kind === 'feedback' && suggestion.answer) : [];
  // The review alert's one suggestion is its own title; the button below opens the review.
  const suggestions = all.filter((suggestion) => !answers.includes(suggestion) && !(month && suggestion.route === 'reviews'));
  const subscriptionId = typeof alert.data.subscription_id === 'string' ? alert.data.subscription_id : null;
  const merchant = typeof alert.data.merchant === 'string' ? alert.data.merchant : text.title;
  const answerLabels = Object.fromEntries(
    answers.map((suggestion) => [suggestion.answer, suggestion.texts?.[locale] ?? suggestion.text]),
  ) as Partial<Record<SubscriptionFeedback, string>>;
  const facts = alert.data.facts ?? [];

  return (
    <Card as="article" className="animate-fade-in">
      <button type="button" onClick={onBack} className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-cyan-ink lg:hidden">
        <ArrowLeft className="size-4" aria-hidden />
        {t('alertsTitle')}
      </button>
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={severityTone(alert.severity)}>{label('severity_', alert.severity)}</Badge>
        <span className="text-sm text-muted">{kind(alert.type)}</span>
        <StatusBadge status={alert.status} />
      </div>
      <h2 className="mt-3 text-2xl font-bold">{text.title}</h2>
      <p className="mt-2 text-muted">{text.body}</p>
      {alert.due_at && <p className="mt-2 text-sm font-semibold">{t('dueBy', { date: formatDate(alert.due_at, locale) })}</p>}

      {(suggestions.length > 0 || alert.data.portal || answers.length > 0) && (
        <div className="mt-6">
          <SectionTitle>{t('whatYouCanDo')}</SectionTitle>
          {answers.length > 0 && subscriptionId && (
            <SubscriptionFeedbackButtons id={subscriptionId} merchant={merchant} labels={answerLabels} className="mb-3 flex flex-wrap gap-2" />
          )}
          <ul className="space-y-2">
            {suggestions.map((suggestion, i) => (
              <li key={i} className="flex items-start gap-3 rounded-xl bg-card p-3">
                {suggestion.kind === 'scam_sos' ? (
                  <ShieldAlert className="mt-0.5 size-5 shrink-0 text-red" aria-hidden />
                ) : (
                  <Lightbulb className="mt-0.5 size-5 shrink-0 text-amber" aria-hidden />
                )}
                <span className="flex-1">{suggestion.texts?.[locale] ?? suggestion.text}</span>
                {suggestion.kind === 'scam_sos' && (
                  <LinkButton to="/app/scam" size="sm" variant="sos">
                    {t('scamSos')}
                  </LinkButton>
                )}
                {suggestion.route === 'plan' && suggestionPath(suggestion) && (
                  <LinkButton to={suggestionPath(suggestion)!} size="sm" variant="secondary">
                    {t('webCoachNudgeTryIt')}
                  </LinkButton>
                )}
              </li>
            ))}
            {alert.data.portal && (
              <li className="rounded-xl bg-card p-3">
                <Linkified text={alert.data.portal} />
              </li>
            )}
          </ul>
        </div>
      )}

      {alert.type === 'appeal' && (
        <LinkButton to="/app/recover/appeals" variant="secondary" className="mt-4">
          {t('appealsTab')}
        </LinkButton>
      )}
      {alert.type === 'money_owed' && (
        <LinkButton to="/app/recover/money-owed" variant="secondary" className="mt-4">
          {t('moneyOwedTab')}
        </LinkButton>
      )}
      {subscription && (
        <LinkButton to="/app/subscriptions" variant="secondary" className="mt-4">
          {t('webCoachSeeSubscriptions')}
        </LinkButton>
      )}
      {month && (
        <LinkButton to={`/app/reviews/${month}`} variant="secondary" className="mt-4">
          {t('webCoachMonthlyOpen')}
        </LinkButton>
      )}

      {facts.length > 0 && (
        <div className="mt-6">
          <SectionTitle>{t('evidence')}</SectionTitle>
          <FactList
            facts={facts}
            format={isNudgeAlert(alert) || month ? planFactFormat : subscription ? moneyFactFormat : undefined}
          />
        </div>
      )}

      {alert.status !== 'dismissed' && (
        <div className="mt-6 flex flex-wrap gap-2 border-t border-line pt-4">
          {alert.status !== 'acted' && (
            <Button onClick={() => act.mutate()} loading={act.isPending} icon={<CheckCircle2 className="size-4" aria-hidden />}>
              {t('markDone')}
            </Button>
          )}
          <Button variant="secondary" onClick={() => dismiss.mutate()} loading={dismiss.isPending}>
            {t('dismiss')}
          </Button>
        </div>
      )}
    </Card>
  );
}

export function Alerts() {
  const { t, locale } = useI18n();
  useTitle(t('alertsTitle'));
  const alertText = useAlertText();
  const [params, setParams] = useSearchParams();
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: api.alerts });
  const filter = params.get('filter') ?? 'all';
  const selectedId = params.get('id');
  const list = (alerts.data ?? []).filter((alert) => filter === 'all' || alert.severity === filter);
  const selected = alerts.data?.find((alert) => alert.id === selectedId) ?? null;

  useEffect(() => {
    if (!selectedId && list.length > 0 && window.matchMedia?.('(min-width: 1024px)').matches) {
      setParams((current) => {
        current.set('id', list[0].id);
        return current;
      }, { replace: true });
    }
  }, [selectedId, list, setParams]);

  const select = (id: string | null) =>
    setParams((current) => {
      if (id) current.set('id', id);
      else current.delete('id');
      return current;
    });

  return (
    <div>
      <PageHeader title={t('alertsTitle')} description={t('alertsIntro')} />
      {alerts.isPending ? (
        <SkeletonCards />
      ) : alerts.isError ? (
        <ErrorState error={alerts.error} onRetry={() => void alerts.refetch()} />
      ) : alerts.data.length === 0 ? (
        <EmptyState icon={<Bell />} title={t('noAlerts')}>
          {t('noAlertsBody')}
        </EmptyState>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[22rem_1fr]">
          <div className={cn(selected && 'hidden lg:block')}>
            <div className="mb-3 flex gap-2" role="group" aria-label={t('filter')}>
              {['all', 'high', 'medium'].map((value) => (
                <button
                  key={value}
                  type="button"
                  aria-pressed={filter === value}
                  onClick={() =>
                    setParams((current) => {
                      current.set('filter', value);
                      return current;
                    })
                  }
                  className={cn(
                    'rounded-full px-3 py-1.5 text-sm font-semibold',
                    filter === value ? 'bg-navy text-white' : 'bg-white text-muted ring-1 ring-line',
                  )}
                >
                  {t(`filter_${value}`)}
                </button>
              ))}
            </div>
            <ul className="space-y-2">
              {list.map((alert) => (
                <li key={alert.id}>
                  <button
                    type="button"
                    onClick={() => select(alert.id)}
                    aria-current={alert.id === selectedId ? 'true' : undefined}
                    className={cn(
                      'flex w-full items-start gap-3 rounded-xl bg-white p-4 text-left ring-1 transition-colors',
                      alert.id === selectedId ? 'ring-2 ring-cyan-dark' : 'ring-line hover:bg-card',
                    )}
                  >
                    <span
                      aria-hidden
                      className={cn(
                        'mt-1.5 size-2.5 shrink-0 rounded-full',
                        alert.severity === 'high' ? 'bg-red' : alert.severity === 'medium' ? 'bg-amber' : 'bg-cyan',
                      )}
                    />
                    <span className="min-w-0 flex-1">
                      <span className={cn('block', alert.status === 'new' ? 'font-bold' : 'font-semibold')}>{alertText(alert).title}</span>
                      {alert.due_at && <span className="text-xs text-muted">{t('dueBy', { date: formatDate(alert.due_at, locale) })}</span>}
                    </span>
                    <ChevronRight className="mt-1 size-4 shrink-0 text-muted lg:hidden" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
            <p className="mt-4 text-sm text-muted">
              <Link to="/app/consents" className="font-semibold text-cyan-ink">
                {t('alertsWhy')}
              </Link>
            </p>
          </div>
          <div className={cn(!selected && 'hidden lg:block')}>
            {selected ? (
              <AlertDetail alert={selected} onBack={() => select(null)} />
            ) : (
              <EmptyState icon={<Bell />} title={t('pickAlert')} />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
