import { Bell, CalendarCheck, Clock, Gauge, Receipt, RefreshCw, ShieldAlert, ShieldCheck, Target, TriangleAlert, type LucideIcon } from 'lucide-react';

import type { AlertSuggestion, SaathiAlert } from '../api/types';
import type { TileTone } from '../ds/core';
import { useI18n } from '../i18n/I18nProvider';
import { useLabel } from './domain';
import { useOwnWords } from './moneyLook';
import { planHref } from './planLook';

/** The glyph and tint for an alert (v1 web/dashboard "Needs your attention"; the notifications drawer). */
export function alertLook(alert: Pick<SaathiAlert, 'type' | 'severity'>): { Icon: LucideIcon; tone: TileTone } {
  switch (alert.type) {
    case 'emi_bounce':
      return { Icon: TriangleAlert, tone: 'amber' };
    case 'fraud':
      return { Icon: ShieldAlert, tone: 'red' };
    case 'coverage_gap':
      return { Icon: ShieldCheck, tone: 'cyan' };
    case 'renewal':
      return { Icon: Clock, tone: 'slate' };
    case 'bill_shock':
      return { Icon: Receipt, tone: 'amber' };
    case 'new_subscription':
      return { Icon: RefreshCw, tone: 'slate' };
    case 'subscription_price_change':
    case 'subscription_cancel_reminder':
    case 'subscription_duplicate':
      return { Icon: RefreshCw, tone: 'amber' };
    case 'subscription_new':
    case 'subscription_check_in':
      return { Icon: RefreshCw, tone: 'cyan' };
    case 'subscription_missed':
    case 'subscription_stopped':
      return { Icon: RefreshCw, tone: 'slate' };
    case 'budget_drift':
      return { Icon: Gauge, tone: 'amber' };
    case 'goal_slip':
      return { Icon: Target, tone: 'amber' };
    case 'monthly_review_ready':
      return { Icon: CalendarCheck, tone: 'cyan' };
    default:
      return { Icon: Bell, tone: alert.severity === 'high' ? 'red' : alert.severity === 'medium' ? 'amber' : 'cyan' };
  }
}

/** The subscription alerts of Coach C5; they lead to /app/subscriptions. */
export function isSubscriptionAlert(alert: Pick<SaathiAlert, 'type'>): boolean {
  return alert.type.startsWith('subscription_');
}

/** The off-plan nudges of Coach C8; their option opens What if, filled in. */
export function isNudgeAlert(alert: Pick<SaathiAlert, 'type'>): boolean {
  return alert.type === 'budget_drift' || alert.type === 'goal_slip';
}

const MONTH = /^\d{4}-(0[1-9]|1[0-2])$/;

/** The month of a "Your <month> review is ready" alert (Coach C9), or null for any other alert. */
export function reviewMonth(alert: Pick<SaathiAlert, 'type' | 'data'>): string | null {
  if (alert.type !== 'monthly_review_ready') return null;
  const params = alert.data.params as { month?: unknown } | null | undefined;
  const month = typeof alert.data.month === 'string' ? alert.data.month : params?.month;
  return typeof month === 'string' && MONTH.test(month) ? month : null;
}

/** Statuses after which an alert no longer asks for anything. */
const DONE = new Set(['acted', 'dismissed', 'resolved', 'expired']);

export function isActiveAlert(alert: Pick<SaathiAlert, 'status'>): boolean {
  return !DONE.has(alert.status);
}

/** Where an `open` suggestion leads on the website, or null when it has no screen here. */
export function suggestionPath(suggestion: AlertSuggestion): string | null {
  if (suggestion.kind !== 'open') return null;
  if (suggestion.route === 'plan') return planHref(suggestion.params?.scenarios, suggestion.params?.allocate_to);
  if (suggestion.route === 'reviews') {
    const month = suggestion.params?.month;
    return typeof month === 'string' && MONTH.test(month) ? `/app/reviews/${month}` : '/app/reviews';
  }
  return null;
}

/** The alert's title and body in the user's language when the server sent them (`data.text`), else as sent. */
export function useAlertText() {
  const { locale } = useI18n();
  return (alert: SaathiAlert): { title: string; body: string } => {
    const own = alert.data.text?.[locale];
    return { title: own?.title || alert.title, body: own?.body || alert.body };
  };
}

/** The kind of alert, e.g. "Bill shock" or "Price change". */
export function useAlertKind() {
  const label = useLabel();
  const words = useOwnWords();
  return (type: string) => words(`webCoachAlert_${type}`, label('alert_', type));
}
