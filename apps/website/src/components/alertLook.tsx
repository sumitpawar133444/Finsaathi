import { Bell, Clock, Receipt, RefreshCw, ShieldAlert, ShieldCheck, TriangleAlert, type LucideIcon } from 'lucide-react';

import type { SaathiAlert } from '../api/types';
import type { TileTone } from '../ds/core';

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
    default:
      return { Icon: Bell, tone: alert.severity === 'high' ? 'red' : alert.severity === 'medium' ? 'amber' : 'cyan' };
  }
}
