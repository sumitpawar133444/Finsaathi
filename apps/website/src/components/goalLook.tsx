// How a savings goal looks wherever it appears (Goals, Home, the Saathi chat). Figures stay the server's own: the
// bar's width is progress_pct as sent (AGENTS rule 1).

import { Armchair, Car, CreditCard, Gem, GraduationCap, House, LifeBuoy, Plane, Target, type LucideIcon } from 'lucide-react';

import type { Goal } from '../api/types';
import { cx } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { useLabel } from './domain';

export const GOALS_KEY = ['goals'] as const;

const ICONS: Record<string, LucideIcon> = {
  emergency_fund: LifeBuoy,
  home: House,
  vehicle: Car,
  education: GraduationCap,
  wedding: Gem,
  travel: Plane,
  retirement: Armchair,
  debt_repayment: CreditCard,
  custom: Target,
};

export function goalIcon(type: string): LucideIcon {
  return ICONS[type] ?? Target;
}

export function useGoalTypeLabel() {
  const label = useLabel();
  return (type: string) => label('webGoalsType_', type);
}

const PRIORITY_RANK: Record<string, number> = { high: 0, medium: 1, low: 2 };

/** Active goals, high priority first; the server's order (oldest first) within a priority. */
export function activeByPriority(goals: Goal[]): Goal[] {
  return goals
    .filter((goal) => goal.status === 'active')
    .map((goal, index) => ({ goal, index }))
    .sort((a, b) => (PRIORITY_RANK[a.goal.priority] ?? 3) - (PRIORITY_RANK[b.goal.priority] ?? 3) || a.index - b.index)
    .map(({ goal }) => goal);
}

export function GoalProgress({ goal, className }: { goal: Goal; className?: string }) {
  const { t } = useI18n();
  const pct = goal.progress_pct;
  return (
    <div
      role="progressbar"
      aria-label={t('webGoalsProgressLabel', { name: goal.name })}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={pct}
      aria-valuetext={t('webGoalsProgress', { pct })}
      className={cx('h-2.5 w-full overflow-hidden rounded-full bg-mist', className)}
    >
      <div
        className={cx('h-full rounded-full', goal.status === 'completed' ? 'bg-green' : goal.status === 'paused' ? 'bg-slate-2' : 'bg-cyan-ink')}
        style={{ width: `${Math.max(0, Math.min(100, pct))}%` }}
      />
    </div>
  );
}
