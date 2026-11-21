// Everyday rows and cards (design system §10: AlertRow, ReadinessRing, TimelineStep, ConsentRow, FamilyMemberCard,
// MoneyBackItem).

import { Check, ChevronRight, Clock, Lock } from 'lucide-react';
import type { ReactNode } from 'react';
import { Link } from 'react-router';

import { Avatar, cx, ic, IconTile, StatusPill, type PillTone, type TileTone } from './core';

// --- AlertRow ---------------------------------------------------------------------------------------------------

/** AlertRow (§10): tinted glyph, title, one line of detail, then either a chevron (row links) or an action. */
export function AlertRow({
  icon,
  tone = 'amber',
  title,
  detail,
  meta,
  to,
  action,
  className,
}: {
  icon: ReactNode;
  tone?: TileTone;
  title: ReactNode;
  detail?: ReactNode;
  meta?: ReactNode;
  to?: string;
  action?: ReactNode;
  className?: string;
}) {
  const content = (
    <>
      <IconTile tone={tone}>{icon}</IconTile>
      <span className="min-w-0 flex-1">
        <span className="block text-[14.5px] leading-tight font-[650]">{title}</span>
        {detail && <span className="tabular mt-0.5 block text-[13px] text-slate">{detail}</span>}
      </span>
      {meta && <span className="hidden text-app-label text-slate sm:block">{meta}</span>}
      {action ?? (to && <ChevronRight {...ic} className="text-slate-2" />)}
    </>
  );
  const classes = cx('flex items-center gap-3 rounded-panel border border-mist bg-surface px-3.5 py-3', className);
  return to && !action ? (
    <Link to={to} className={cx(classes, 'transition-colors hover:bg-paper')}>
      {content}
    </Link>
  ) : (
    <div className={classes}>{content}</div>
  );
}

// --- ReadinessRing ----------------------------------------------------------------------------------------------

/** ReadinessRing (§10): amber arc on a light track, score in the display face. `score={null}` is the first-run "—". */
export function ReadinessRing({
  score,
  size = 88,
  tone = 'amber',
  label,
}: {
  score: number | null;
  size?: number;
  tone?: 'amber' | 'green' | 'red';
  /** Accessible description, e.g. "62 out of 100". */
  label: string;
}) {
  const stroke = size >= 110 ? 8 : 9;
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const value = score === null ? 0 : Math.max(0, Math.min(100, score));
  const colour = { amber: 'var(--color-amber)', green: 'var(--color-green)', red: 'var(--color-red)' }[tone];
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }} role="img" aria-label={label}>
      <svg viewBox="0 0 88 88" width={size} height={size} className="-rotate-90" aria-hidden>
        <circle cx="44" cy="44" r={radius} stroke="#eef2f7" strokeWidth={stroke} fill="none" />
        {score !== null && (
          <circle
            cx="44"
            cy="44"
            r={radius}
            stroke={colour}
            strokeWidth={stroke}
            fill="none"
            strokeLinecap="round"
            strokeDasharray={`${(value / 100) * circumference} ${circumference}`}
          />
        )}
      </svg>
      <b
        aria-hidden
        className={cx('tabular absolute inset-0 grid place-items-center font-display font-bold wdth-80', score === null && 'text-slate-2')}
        style={{ fontSize: Math.round(size * 0.34) }}
      >
        {score === null ? '—' : value}
      </b>
    </div>
  );
}

// --- Timeline ---------------------------------------------------------------------------------------------------

export type StepState = 'done' | 'wait' | 'next';

/** TimelineStep (§10): green check when done, amber clock while waiting, an empty bead for what comes next. */
export function TimelineStep({ state, title, detail }: { state: StepState; title: ReactNode; detail?: ReactNode }) {
  return (
    <li className="relative pb-[18px] last:pb-0">
      <span
        aria-hidden
        className={cx(
          'absolute top-0 -left-[30px] grid size-6 place-items-center rounded-full',
          state === 'done' && 'bg-green text-white',
          state === 'wait' && 'border-2 border-amber bg-surface text-amber-ink',
          state === 'next' && 'border-2 border-mist bg-surface',
        )}
      >
        {state === 'done' && <Check size={14} strokeWidth={2.6} />}
        {state === 'wait' && <Clock size={14} strokeWidth={2.2} />}
      </span>
      <div className="text-[15px] font-[650]">{title}</div>
      {detail && <div className="tabular mt-0.5 text-[13px] text-slate">{detail}</div>}
    </li>
  );
}

export function Timeline({ children, label }: { children: ReactNode; label?: string }) {
  return (
    <ol
      aria-label={label}
      className="relative mt-2 pl-[30px] before:absolute before:top-2 before:bottom-[26px] before:left-[11px] before:w-0.5 before:bg-mist"
    >
      {children}
    </ol>
  );
}

// --- ConsentRow -------------------------------------------------------------------------------------------------

/** The day-palette switch: 46 × 28 in the app, 50 × 30 (`size="lg"`) on the website; green when on. */
export function Toggle({
  checked,
  onChange,
  label,
  disabled,
  size = 'md',
}: {
  checked: boolean;
  onChange: (on: boolean) => void;
  label: string;
  disabled?: boolean;
  size?: 'md' | 'lg';
}) {
  const lg = size === 'lg';
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cx(
        'relative shrink-0 transition-colors disabled:opacity-50',
        lg ? 'h-[30px] w-[50px] rounded-[15px]' : 'h-7 w-[46px] rounded-[14px]',
        checked ? 'bg-green' : 'bg-[#cbd4e1]',
      )}
    >
      <span
        aria-hidden
        className={cx(
          'absolute top-[3px] rounded-full bg-white shadow-[0_1px_2px_rgb(0_0_0/0.2)] transition-[left] duration-200',
          lg ? 'size-6' : 'size-[22px]',
          checked ? (lg ? 'left-[23px]' : 'left-[21px]') : 'left-[3px]',
        )}
      />
    </button>
  );
}

/** ConsentRow (§10): one thing shared, why and until when, and one switch. */
export function ConsentRow({
  icon,
  title,
  detail,
  checked,
  onChange,
  disabled,
}: {
  icon: ReactNode;
  title: ReactNode;
  detail: ReactNode;
  checked: boolean;
  onChange: (on: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center gap-3 border-b border-mist py-3.5 last:border-b-0">
      <span className={cx('shrink-0', checked ? 'text-cyan-ink' : 'text-slate-2')} aria-hidden>
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <div className={cx('tabular text-[15px] font-[650]', !checked && 'text-slate')}>{title}</div>
        <div className="text-[13px] font-medium text-slate">{detail}</div>
      </div>
      <Toggle checked={checked} onChange={onChange} disabled={disabled} label={typeof title === 'string' ? title : ''} />
    </div>
  );
}

// --- FamilyMemberCard -------------------------------------------------------------------------------------------

/**
 * FamilyMemberCard (§10): who, what you may do for them (green checks) and what you never can (lock) in one card.
 * With no `allowed` list it collapses to a single row (e.g. a pending invite).
 */
export function FamilyMemberCard({
  name,
  meta,
  avatar = 'baba',
  status,
  statusTone = 'green',
  allowed,
  never,
  footnote,
  action,
}: {
  name: string;
  meta?: ReactNode;
  avatar?: 'baba' | 'aai' | 'ink' | 'cyan';
  status?: ReactNode;
  statusTone?: PillTone;
  allowed?: ReactNode[];
  never?: ReactNode;
  footnote?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <article className="rounded-panel border border-mist bg-surface p-4">
      <div className="flex items-center gap-3">
        <Avatar name={name} tone={avatar} />
        <div className="min-w-0">
          <div className="text-base font-[650]">{name}</div>
          {meta && <div className="text-[13px] font-medium text-slate">{meta}</div>}
        </div>
        {status && (
          <StatusPill tone={statusTone} className="ml-auto">
            {status}
          </StatusPill>
        )}
      </div>
      {(allowed?.length || never) && (
        <ul className="mt-3.5 grid gap-[9px] text-sm">
          {allowed?.map((item, i) => (
            <li key={i} className="flex items-center gap-3">
              <Check size={18} strokeWidth={1.8} className="shrink-0 text-green-ink" aria-hidden />
              {item}
            </li>
          ))}
          {never && (
            <li className="flex items-center gap-3 text-slate">
              <Lock size={18} strokeWidth={1.8} className="shrink-0" aria-hidden />
              {never}
            </li>
          )}
        </ul>
      )}
      {footnote && <p className="mt-3 text-[12.5px] font-medium text-slate">{footnote}</p>}
      {action && <div className="mt-3">{action}</div>}
    </article>
  );
}

// --- MoneyBackItem ----------------------------------------------------------------------------------------------

/**
 * MoneyBackItem (§10): an appeal or refund with its amount, the evidence quote, where it goes next (ladder) or how
 * long the bank has left (progress), and the next action.
 */
export function MoneyBackItem({
  title,
  detail,
  amount,
  quote,
  ladder,
  ladderLabel,
  progress,
  action,
}: {
  title: ReactNode;
  detail: ReactNode;
  amount: string;
  quote?: ReactNode;
  ladder?: Array<{ label: string; current?: boolean }>;
  /** Accessible name for the ladder, e.g. "Where this goes". */
  ladderLabel?: string;
  progress?: { value: number; caption: ReactNode; tone?: 'amber' | 'green' | 'red' };
  action?: ReactNode;
}) {
  return (
    <article className="rounded-panel border border-mist bg-surface p-4">
      <div className="flex items-start gap-3">
        <div className="min-w-0">
          <div className="text-[15.5px] font-[650]">{title}</div>
          <div className="text-[13px] font-medium text-slate">{detail}</div>
        </div>
        <div className="tabular ml-auto text-[17px] font-bold">{amount}</div>
      </div>
      {quote && <p className="my-3 rounded-[10px] bg-[#f1f4f8] px-3 py-2.5 text-[13.5px] leading-normal text-[#33445f]">{quote}</p>}
      {ladder && (
        <ol className="mt-3 flex flex-wrap items-center gap-1.5 text-xs font-semibold" aria-label={ladderLabel}>
          {ladder.map((stage, i) => (
            <li key={stage.label} className="flex items-center gap-1.5">
              <StatusPill tone={stage.current ? 'cyan' : 'slate'} className="h-6 px-[9px]">
                {stage.label}
              </StatusPill>
              {i < ladder.length - 1 && <ChevronRight size={14} strokeWidth={1.8} className="text-slate-2" aria-hidden />}
            </li>
          ))}
        </ol>
      )}
      {progress && (
        <>
          <div
            className="mt-3 mb-2 h-2 overflow-hidden rounded-[4px] bg-[#eef2f7]"
            role="progressbar"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={Math.round(progress.value * 100)}
          >
            <i
              className={cx(
                'block h-full rounded-[4px]',
                { amber: 'bg-amber', green: 'bg-green', red: 'bg-red' }[progress.tone ?? 'amber'],
              )}
              style={{ width: `${Math.max(0, Math.min(1, progress.value)) * 100}%` }}
            />
          </div>
          <div className="tabular text-[12.5px] font-medium text-slate">{progress.caption}</div>
        </>
      )}
      {action && <div className="mt-3.5">{action}</div>}
    </article>
  );
}
