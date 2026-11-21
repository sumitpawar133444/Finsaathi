// Plans are ledgers with numbered sources, never chat bubbles (design system §1, §10: Ledger, SourceNote,
// OptionCard, ClauseExcerpt). Amounts arrive formatted by the caller from the server's decimal strings.

import { ChevronRight } from 'lucide-react';
import { useEffect, useState, type ReactNode } from 'react';

import { useI18n } from '../i18n/I18nProvider';
import { formatInr } from '../lib/format';
import { cx, ic, StatusPill, useReducedMotion } from './core';

export interface LedgerLine {
  id?: string;
  label: ReactNode;
  /** Already formatted for display, e.g. "₹1,60,000" or "− ₹1,10,000". */
  value: string;
  /** Number of the source this figure comes from (shown as a superscript). */
  source?: number;
  tone?: 'default' | 'covered';
}

/**
 * Ledger (§10): lines, a 2px rule, and the real gap in the display face (amber).
 * `reveal` staggers the lines in (120ms) and counts the total up once (§7 "Plan ready"); reduced motion skips it.
 * `totalAmount` is the server's decimal string for that count-up; the finished value is always `total.value`.
 */
export function Ledger({
  lines,
  total,
  size = 'sheet',
  reveal = false,
  totalAmount,
  className,
}: {
  lines: LedgerLine[];
  total: { label: ReactNode; value: string };
  size?: 'sheet' | 'panel';
  reveal?: boolean;
  totalAmount?: string;
  className?: string;
}) {
  const reduced = useReducedMotion();
  const animate = reveal && !reduced;
  const [shown, setShown] = useState(animate ? 0 : lines.length + 1);
  const [counted, setCounted] = useState<string | null>(null);

  useEffect(() => {
    if (!animate) return;
    const timers = Array.from({ length: lines.length + 1 }, (_, i) => setTimeout(() => setShown(i + 1), 120 * (i + 1)));
    return () => timers.forEach(clearTimeout);
  }, [animate, lines.length]);

  useEffect(() => {
    if (!animate || shown <= lines.length || !totalAmount || !/^\d+(\.\d+)?$/.test(totalAmount)) return;
    // Display-only animation towards the server's figure; the final text is the exact formatted value.
    const target = Math.round(Number(totalAmount));
    const started = performance.now();
    let frame = 0;
    const step = (now: number) => {
      const k = Math.min(1, (now - started) / 900);
      if (k < 1) {
        setCounted(formatInr(String(Math.round(target * (1 - Math.pow(1 - k, 3))))));
        frame = requestAnimationFrame(step);
      } else setCounted(null);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [animate, shown, lines.length, totalAmount]);

  const big = size === 'panel';
  return (
    <div className={cx('tabular', className)}>
      {lines.map((line, i) => (
        <div
          key={line.id ?? i}
          className={cx(
            'flex items-baseline justify-between gap-4 py-[9px] text-[15px] transition-[opacity,transform] duration-300',
            i < shown ? 'opacity-100' : 'translate-y-1.5 opacity-0',
          )}
        >
          <span>
            {line.label}
            {line.source !== undefined && <sup className="ml-[3px] text-[10.5px] font-bold text-cyan-ink">{line.source}</sup>}
          </span>
          <span className={cx('shrink-0 text-base font-[650] whitespace-nowrap', line.tone === 'covered' && 'text-green-ink')}>{line.value}</span>
        </div>
      ))}
      <div
        className={cx(
          'mt-1.5 flex items-baseline justify-between gap-4 border-t-2 border-ink pt-3 transition-opacity duration-300',
          shown > lines.length ? 'opacity-100' : 'opacity-0',
        )}
      >
        <span className={cx('font-[650]', big && 'text-[17px]')}>{total.label}</span>
        <span
          className={cx('font-display leading-none font-bold text-amber-ink wdth-80', big ? 'text-ledger-total' : 'text-[40px]')}
          aria-live="off"
        >
          {counted ?? total.value}
        </span>
      </div>
    </div>
  );
}

/** SourceNote (§10): the numbered chip under a ledger that says where a figure came from. */
export function SourceNote({ n, children }: { n: number; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1 rounded-lg bg-[#f1f4f8] px-2 py-1 text-[11.5px] text-slate">
      <b className="text-cyan-ink">{n}</b>
      {children}
    </span>
  );
}

export function SourceNotes({ children }: { children: ReactNode }) {
  return <div className="mt-2.5 flex flex-wrap gap-1.5">{children}</div>;
}

/** ClauseExcerpt (§10): a quoted policy clause with the words that matter highlighted (`highlight` substrings). */
export function ClauseExcerpt({ text, highlight = [], className }: { text: string; highlight?: string[]; className?: string }) {
  const parts: Array<{ text: string; mark: boolean }> = [];
  const wanted = highlight.filter(Boolean);
  let rest = text;
  while (rest) {
    const hits = wanted.map((h) => ({ h, at: rest.indexOf(h) })).filter((hit) => hit.at >= 0);
    if (hits.length === 0) {
      parts.push({ text: rest, mark: false });
      break;
    }
    const first = hits.reduce((a, b) => (b.at < a.at ? b : a));
    if (first.at > 0) parts.push({ text: rest.slice(0, first.at), mark: false });
    parts.push({ text: first.h, mark: true });
    rest = rest.slice(first.at + first.h.length);
  }
  return (
    <blockquote
      className={cx(
        'm-0 rounded-r-[10px] border-l-[3px] border-amber bg-[#fffbef] px-3.5 py-3 text-[13.5px] leading-normal text-[#3a3a2e]',
        className,
      )}
    >
      {parts.map((part, i) =>
        part.mark ? (
          <mark key={i} className="rounded-[3px] bg-[#fce7b2] px-0.5 text-inherit">
            {part.text}
          </mark>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </blockquote>
  );
}

/**
 * OptionCard (§10): one way to pay. `best` gets the green border and wash plus a pill; the rest can open details.
 * Commission never decides `best` (AGENTS rule 3); the caller passes the server's recommendation.
 */
export function OptionCard({
  title,
  summary,
  best,
  pill,
  onSelect,
  selected,
  className,
}: {
  title: ReactNode;
  summary?: ReactNode;
  best?: boolean;
  pill?: ReactNode;
  onSelect?: () => void;
  selected?: boolean;
  className?: string;
}) {
  const { t } = useI18n();
  const body = (
    <>
      <span className="min-w-0 flex-1 text-left">
        <span className="block text-[15px] font-[650]">{title}</span>
        {summary && <span className="mt-0.5 block text-[13px] text-slate">{summary}</span>}
      </span>
      {best ? (
        <StatusPill tone="green">{pill ?? t('dsBestForYou')}</StatusPill>
      ) : (
        pill ?? (onSelect && <ChevronRight {...ic} className="text-slate-2" />)
      )}
    </>
  );
  const classes = cx(
    'flex w-full items-center gap-3 rounded-btn-app border-[1.5px] px-3.5 py-3',
    best ? 'border-green bg-[#f6fcf8]' : 'border-mist bg-surface',
    selected && 'ring-2 ring-cyan-ink',
    className,
  );
  return onSelect ? (
    <button type="button" onClick={onSelect} aria-pressed={selected} className={cx(classes, 'touch text-ink')}>
      {body}
    </button>
  ) : (
    <div className={classes}>{body}</div>
  );
}
