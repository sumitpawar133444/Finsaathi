// Where Saathi's "open" actions lead on the website (docs/V1_TO_V2_PARITY.md §7: `route`).

import type { AssistantRoute, ChatAction } from '../../api/types';
import { planHref } from '../../components/planLook';

/**
 * Routes whose screens aren't built yet. Their buttons are hidden until then; give them a path below and remove them
 * from this set when the screens ship.
 */
export const ROUTES_NOT_BUILT_YET: ReadonlySet<AssistantRoute> = new Set<AssistantRoute>();

type Params = Record<string, unknown> | null | undefined;

/** The goal fields a "goals" action may carry, passed on to the add-goal form. */
const GOAL_PREFILL = ['name', 'type', 'target_amount', 'target_date', 'current_savings', 'monthly_contribution'];
const AFFORD_PREFILL = ['item', 'price', 'category', 'down_payment'];
const LOANS_PREFILL = ['category', 'amount', 'tenure_months'];

/** `base` with the named params that are text or numbers as its query; anything else is left out. */
function withQuery(base: string, params: Params, keys: readonly string[], start: Record<string, string> = {}): string {
  const query = new URLSearchParams(start);
  for (const key of keys) {
    const value = params?.[key];
    if ((typeof value === 'string' && value) || typeof value === 'number') query.set(key, String(value));
  }
  const text = query.toString();
  return text ? `${base}?${text}` : base;
}

const PATHS: Partial<Record<AssistantRoute, (params: Params) => string>> = {
  sos: (params) => withQuery('/app/sos', params, ['text']),
  scam_sos: () => '/app/scam',
  money_owed: () => '/app/recover/money-owed',
  appeal_new: () => '/app/recover/appeals/new',
  hospitals: () => '/app/hospitals',
  consents: (params) => withQuery('/app/consents', params, ['template']),
  alerts: () => '/app/alerts',
  readiness: () => '/app',
  help: () => '/app/help',
  goals: (params) => withQuery('/app/goals', params, GOAL_PREFILL, { new: '1' }),
  afford: (params) => withQuery('/app/afford', params, AFFORD_PREFILL),
  loans: (params) => withQuery('/app/loans', params, LOANS_PREFILL),
  insights: (params) => withQuery('/app/insights', params, ['month'], { tab: 'spending' }),
  net_worth: () => '/app/insights?tab=net-worth',
  credit: () => '/app/insights?tab=credit',
  what_if: (params) => withQuery('/app/insights', params, ['salary_delay_days'], { tab: 'what-if' }),
  transactions: (params) => withQuery('/app/transactions', params, ['month', 'category', 'q']),
  statements: () => '/app/statements',
  category_rules: () => '/app/category-rules',
  subscriptions: () => '/app/subscriptions',
  plan: (params) => planHref(params?.scenarios, params?.allocate_to),
  reviews: (params) => {
    const month = params?.month;
    return typeof month === 'string' && /^\d{4}-(0[1-9]|1[0-2])$/.test(month) ? `/app/reviews/${month}` : '/app/reviews';
  },
};

/** The page an "open" action goes to, or null when the website has no screen for it (the button is not shown). */
export function actionPath(action: ChatAction): string | null {
  if (action.kind !== 'open' || !action.route || ROUTES_NOT_BUILT_YET.has(action.route)) return null;
  return PATHS[action.route]?.(action.params) ?? null;
}
