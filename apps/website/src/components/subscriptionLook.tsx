// Shared look for subscriptions (FinSaathi Coach C5): status and cadence words in the user's language, and the
// "still using it?" answers, used by /app/subscriptions, the alerts and Home. Every amount is the server's.

import { useMutation, useQueryClient } from '@tanstack/react-query';

import { api } from '../api/endpoints';
import type { SubscriptionFeedback, SubscriptionStatus } from '../api/types';
import { DsButton, type PillTone } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { humanize } from './domain';
import { useToast } from './feedback';
import { useOwnWords } from './moneyLook';
import { errorMessage } from './ui';

export const FEEDBACK_ANSWERS: readonly SubscriptionFeedback[] = ['using', 'not_using', 'ignore'];

export const SUBSCRIPTION_TONE: Record<string, PillTone> = {
  active: 'green',
  price_changed: 'amber',
  missed: 'amber',
  stopped: 'slate',
  paused_by_user: 'slate',
  marked_unused: 'red',
};

export function useSubscriptionWords() {
  const words = useOwnWords();
  return {
    status: (status: SubscriptionStatus) => words(`webCoachSubStatus_${status}`, humanize(status)),
    cadence: (cadence: string) => words(`webCoachCadence_${cadence}`, humanize(cadence)),
    category: (category: string) => words(`webCoachSubKind_${category}`, humanize(category)),
  };
}

/**
 * "Still using" / "Not using" / "Ignore" for one subscription: PATCH /subscriptions/{id}. The server records the
 * answer, raises a cancel reminder for "not using" and stops asking; the register and alerts are fetched again.
 */
export function SubscriptionFeedbackButtons({
  id,
  merchant,
  current,
  labels,
  className,
}: {
  id: string;
  merchant: string;
  current?: SubscriptionFeedback | null;
  /** The alert's own words for each answer, in the user's language. */
  labels?: Partial<Record<SubscriptionFeedback, string>>;
  className?: string;
}) {
  const { t } = useI18n();
  const notify = useToast();
  const client = useQueryClient();
  const answer = useMutation({
    mutationFn: (feedback: SubscriptionFeedback) => api.subscriptionFeedback(id, feedback),
    onSuccess: (_, feedback) => {
      void client.invalidateQueries({ queryKey: ['subscriptions'] });
      void client.invalidateQueries({ queryKey: ['alerts'] });
      notify(t(`webCoachSubAnswered_${feedback}`, { merchant }));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const shown = labels ? FEEDBACK_ANSWERS.filter((value) => labels[value]) : FEEDBACK_ANSWERS;
  return (
    <div role="group" aria-label={t('webCoachSubAskFor', { merchant })} className={className ?? 'flex flex-wrap gap-2'}>
      {shown.map((value) => (
        <DsButton
          key={value}
          variant={value === 'not_using' ? 'ink' : 'ghost'}
          size="sm"
          aria-pressed={current ? current === value : undefined}
          disabled={answer.isPending}
          aria-busy={(answer.isPending && answer.variables === value) || undefined}
          onClick={() => answer.mutate(value)}
          className="h-auto! min-h-10 py-2 whitespace-normal"
        >
          {labels?.[value] ?? t(`webCoachSubAnswer_${value}`)}
        </DsButton>
      ))}
    </div>
  );
}
