import { Bell, Clock, Receipt, RefreshCw, ShieldAlert, ShieldCheck, TriangleAlert, type LucideIcon } from 'lucide-react';

import type { SaathiAlert } from '../api/types';
import type { TileTone } from '../ds/core';
import { useI18n } from '../i18n/I18nProvider';
import { useLabel } from './domain';
import { useOwnWords } from './moneyLook';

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
    default:
      return { Icon: Bell, tone: alert.severity === 'high' ? 'red' : alert.severity === 'medium' ? 'amber' : 'cyan' };
  }
}

/** The subscription alerts of Coach C5; they lead to /app/subscriptions. */
export function isSubscriptionAlert(alert: Pick<SaathiAlert, 'type'>): boolean {
  return alert.type.startsWith('subscription_');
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
