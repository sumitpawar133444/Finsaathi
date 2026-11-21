// The signature element and its companions (design system §1, §10: SosControl, ListeningOrb, ActingForSwitch).

import { Mic } from 'lucide-react';
import { useRef, type KeyboardEvent, type ReactNode } from 'react';

import { Avatar, cx } from './core';

/** SosControl (§10): the night card with the red mic. Always one action: start Money SOS. */
export function SosControl({
  title,
  body,
  onPress,
  label,
  className,
}: {
  title: ReactNode;
  body: ReactNode;
  onPress: () => void;
  /** Accessible name, e.g. "Start Money SOS". */
  label: string;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={onPress}
      aria-label={label}
      className={cx(
        'relative flex w-full items-center gap-4 overflow-hidden rounded-sos bg-night py-[18px] pr-[18px] pl-4 text-left text-white',
        className,
      )}
    >
      <span
        aria-hidden
        className="pointer-events-none absolute -top-[60px] -right-[60px] size-[200px] rounded-full border border-cyan/20 shadow-[0_0_0_26px_rgb(0_184_240/0.05),0_0_0_56px_rgb(0_184_240/0.035)]"
      />
      <span className="grid size-16 shrink-0 place-items-center rounded-full bg-red shadow-[0_0_0_8px_rgb(229_72_77/0.18)]" aria-hidden>
        <Mic size={28} strokeWidth={1.8} className="text-white" />
      </span>
      <span className="relative">
        <span className="block font-display text-[22px] font-[650] wdth-86">{title}</span>
        <span className="mt-[3px] block text-[13.5px] leading-[1.35] text-[#a9bbd8]">{body}</span>
      </span>
    </button>
  );
}

/** ListeningOrb (§10, §7): two rings breathe (scale 1 → 1.06, 2.4s) while recording; still under reduced motion. */
export function ListeningOrb({ listening, size = 'lg' }: { listening: boolean; size?: 'lg' | 'md' }) {
  const outer = size === 'lg' ? 230 : 190;
  const core = size === 'lg' ? 132 : 112;
  const ring = cx(
    'pointer-events-none absolute rounded-full border motion-reduce:animate-none',
    listening && 'animate-breathe',
  );
  return (
    <div className="relative mx-auto grid place-items-center" style={{ width: outer, height: outer }} aria-hidden>
      <span className={cx(ring, 'inset-0 border-cyan/35')} />
      <span className={cx(ring, '-inset-[26px] border-cyan/15 [animation-delay:0.6s]')} />
      <span
        className="grid place-items-center rounded-full bg-red shadow-[0_0_60px_rgb(229_72_77/0.45)]"
        style={{ width: core, height: core }}
      >
        <Mic size={core * 0.35} strokeWidth={1.6} className="text-white" />
      </span>
    </div>
  );
}

export interface ActingForOption {
  id: string;
  label: string;
  /** Avatar initial and tone; "me" options show no avatar. */
  avatar?: 'baba' | 'aai' | 'ink' | 'cyan';
}

/**
 * ActingForSwitch (§10): whose emergency this is. A radio group: arrow keys move, the chosen person is white.
 * On night screens (SOS) use tone="night"; on day screens tone="day".
 */
export function ActingForSwitch({
  options,
  value,
  onChange,
  label,
  tone = 'night',
}: {
  options: ActingForOption[];
  value: string;
  onChange: (id: string) => void;
  label: string;
  tone?: 'night' | 'day';
}) {
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const index = Math.max(0, options.findIndex((option) => option.id === value));

  function onKey(event: KeyboardEvent) {
    const delta = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0;
    if (!delta) return;
    event.preventDefault();
    const next = (index + delta + options.length) % options.length;
    onChange(options[next].id);
    refs.current[next]?.focus();
  }

  return (
    <div
      role="radiogroup"
      aria-label={label}
      onKeyDown={onKey}
      className={cx('inline-flex gap-1 rounded-full p-1', tone === 'night' ? 'bg-night-2' : 'bg-[#eef2f7]')}
    >
      {options.map((option, i) => {
        const on = option.id === value;
        return (
          <button
            key={option.id}
            ref={(el) => {
              refs.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={on}
            tabIndex={on ? 0 : -1}
            onClick={() => onChange(option.id)}
            className={cx(
              'inline-flex h-9 items-center gap-2 rounded-full text-sm font-semibold transition-colors',
              option.avatar ? 'pr-3.5 pl-1.5' : 'px-3.5',
              on ? 'bg-white text-ink' : tone === 'night' ? 'text-on-night-muted' : 'text-slate',
            )}
          >
            {option.avatar && <Avatar name={option.label} size={28} tone={option.avatar} />}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}

/** The night "Acting for Baba" pill shown on case pages (§9). */
export function ActingForPill({ children }: { children: ReactNode }) {
  return (
    <span className="inline-flex h-7 items-center gap-1.5 rounded-full bg-night px-3 text-[12.5px] font-semibold text-[#9fe3fa]">
      {children}
    </span>
  );
}