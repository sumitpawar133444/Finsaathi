// The landing page's moving parts (design system §6, §7, §10: HeroDemoPhone, ScrollStory, ProofLedger).

import { Check, Mic } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';

import { cx, useReducedMotion } from './core';

// --- phone frame ------------------------------------------------------------------------------------------------

/** The phone mockup: one of the few places with a shadow (§4 elevation). */
export function PhoneFrame({
  children,
  screenClassName,
  className,
  size = 'stage',
}: {
  children: ReactNode;
  screenClassName?: string;
  className?: string;
  /** "stage": 340 × 700, 300 × 620 at ≤900px. "inline": 300 × 600 (story screens on small widths). */
  size?: 'stage' | 'inline';
}) {
  return (
    <div
      className={cx(
        'shrink-0 rounded-[50px] bg-[#0b1220] p-2.5 shadow-phone ring-1 ring-white/5 ring-inset',
        size === 'stage' ? 'h-[700px] w-[340px] max-menu:h-[620px] max-menu:w-[300px]' : 'h-[600px] w-[300px]',
        className,
      )}
    >
      <div className={cx('relative h-full w-full overflow-hidden rounded-[40px]', screenClassName)}>{children}</div>
    </div>
  );
}

// --- HeroDemoPhone ----------------------------------------------------------------------------------------------

export interface HeroScript {
  /** The two people in the acting-for switch; the second is shown as chosen. */
  who: [string, string];
  phrase: string;
  checks: string[];
  title: string;
  lines: Array<{ label: string; value: string; source?: number; covered?: boolean }>;
  /** The real gap counts down from `from` to `to` (display only; both are shown as formatted rupees). */
  total: { label: string; from: number; to: number };
  recommendation: { title: string; body: string };
  approveLabel: string;
  statusTime?: string;
}

const rupees = (n: number) => `₹${Math.round(n).toLocaleString('en-IN')}`;

type Stage = { phase: 'listening' | 'checking' | 'plan'; typed: number; checks: number; lines: number; gap: number; rec: boolean; approve: boolean };

/**
 * HeroDemoPhone (§7, §10): voice → checks → plan, looping. Transcript types at ~38ms a character, 600ms pause,
 * checks appear 420ms apart, the plan sheet slides up (700ms), lines appear 260ms apart, the real gap counts down
 * (900ms, ease-out), then the recommendation and Approve fade in and hold 5.2s. With reduced motion (or
 * loop={false}) it shows the finished plan. The transcript is announced politely, once.
 */
export function HeroDemoPhone({ script, loop = true }: { script: HeroScript; loop?: boolean }) {
  const reduced = useReducedMotion();
  const still = reduced || !loop;
  const final: Stage = {
    phase: 'plan',
    typed: script.phrase.length,
    checks: script.checks.length,
    lines: script.lines.length + 1,
    gap: script.total.to,
    rec: true,
    approve: true,
  };
  const [stage, setStage] = useState<Stage>(final);
  const [announced, setAnnounced] = useState(still ? script.phrase : '');

  useEffect(() => {
    // Read the preference directly too: the hook's first value is false until it has measured.
    if (still || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
      setStage(final);
      setAnnounced(script.phrase);
      return;
    }
    let cancelled = false;
    let frame = 0;
    const wait = (ms: number) =>
      new Promise<void>((resolve, reject) => setTimeout(() => (cancelled ? reject(new Error('stopped')) : resolve()), ms));
    const set = (patch: Partial<Stage>) => !cancelled && setStage((current) => ({ ...current, ...patch }));

    (async () => {
      let first = true;
      for (;;) {
        set({ phase: 'listening', typed: 0, checks: 0, lines: 0, gap: script.total.from, rec: false, approve: false });
        for (let i = 1; i <= script.phrase.length; i += 1) {
          set({ typed: i });
          await wait(38);
        }
        if (first) setAnnounced(script.phrase);
        first = false;
        await wait(600);
        set({ phase: 'checking' });
        for (let i = 1; i <= script.checks.length; i += 1) {
          set({ checks: i });
          await wait(420);
        }
        await wait(300);
        set({ phase: 'plan' });
        await wait(500);
        for (let i = 1; i <= script.lines.length; i += 1) {
          set({ lines: i });
          await wait(260);
        }
        set({ lines: script.lines.length + 1 });
        await new Promise<void>((resolve) => {
          const started = performance.now();
          const step = (now: number) => {
            if (cancelled) return resolve();
            const k = Math.min(1, (now - started) / 900);
            set({ gap: script.total.from - (script.total.from - script.total.to) * (1 - Math.pow(1 - k, 3)) });
            if (k < 1) frame = requestAnimationFrame(step);
            else resolve();
          };
          frame = requestAnimationFrame(step);
        });
        set({ rec: true });
        await wait(300);
        set({ approve: true });
        await wait(5200);
      }
    })().catch(() => undefined);

    return () => {
      cancelled = true;
      cancelAnimationFrame(frame);
    };
    // The script is static copy: restarting the loop whenever its object identity changes would only cause flicker.
  }, [still]);

  const plan = stage.phase === 'plan';
  return (
    <div className="relative grid place-items-center pb-2">
      <p className="sr-only" aria-live="polite">
        {announced}
      </p>
      <div aria-hidden>
        <PhoneFrame screenClassName="bg-[#08183a] text-on-night">
          <span className="absolute top-2.5 left-1/2 z-[3] h-[30px] w-[104px] -translate-x-1/2 rounded-[18px] bg-black" />
          <div className="flex justify-between pt-3.5 pr-7 pl-[30px] text-[13.5px] font-semibold">
            <span className="tabular">{script.statusTime ?? '2:12'}</span>
            <span>●●●</span>
          </div>
          <div className="mx-5 mt-[22px] inline-flex gap-1 rounded-full bg-night-2 p-1 text-[13px] font-semibold">
            <span className="rounded-full px-3 py-[7px] text-on-night-muted">{script.who[0]}</span>
            <span className="rounded-full bg-white px-3 py-[7px] text-ink">{script.who[1]}</span>
          </div>
          <div
            className={cx(
              'relative mx-auto mt-[46px] grid size-[190px] place-items-center rounded-full transition-[transform,opacity] duration-[600ms]',
              plan && '-translate-y-[54px] scale-[0.6] opacity-25',
            )}
          >
            <span
              className={cx(
                'absolute inset-0 rounded-full border border-cyan/40',
                stage.phase === 'listening' && !still && 'animate-[breathe_2.2s_ease-in-out_infinite]',
              )}
            />
            <span
              className={cx(
                'absolute -inset-[22px] rounded-full border border-cyan/15',
                stage.phase === 'listening' && !still && 'animate-[breathe_2.2s_ease-in-out_0.5s_infinite]',
              )}
            />
            <span className="grid size-28 place-items-center rounded-full bg-red shadow-[0_0_56px_rgb(229_72_77/0.5)]">
              <Mic size={40} strokeWidth={1.8} className="text-white" />
            </span>
          </div>
          <p className="mx-[22px] mt-[30px] min-h-24 text-center font-display text-[22px] leading-[1.28] font-medium wdth-92">
            {script.phrase.slice(0, stage.typed)}
            {stage.phase === 'listening' && !still && (
              <span className="ml-0.5 inline-block h-[22px] w-0.5 bg-cyan align-[-3px]" />
            )}
          </p>
          <div className="mx-[26px] grid gap-2.5 text-[13.5px] text-on-night-muted">
            {script.checks.map((check, i) => (
              <div
                key={check}
                className={cx(
                  'flex items-center gap-2.5 transition-[opacity,transform] duration-[350ms]',
                  i < stage.checks ? 'opacity-100' : 'translate-y-1.5 opacity-0',
                )}
              >
                <Check size={18} strokeWidth={2.4} className="text-[#4ade80]" />
                {check}
              </div>
            ))}
          </div>
          <div
            className={cx(
              'absolute inset-x-0 bottom-0 h-[72%] rounded-t-sheet bg-white px-5 py-[22px] text-ink transition-transform duration-700 ease-sheet',
              plan ? 'translate-y-0' : 'translate-y-[102%]',
            )}
          >
            <h4 className="mb-3 font-display text-[22px] leading-[1.1] font-[650] wdth-86">{script.title}</h4>
            <div className="tabular text-sm">
              {script.lines.map((line, i) => (
                <div
                  key={line.label}
                  className={cx(
                    'flex justify-between py-2 transition-[opacity,transform] duration-[350ms]',
                    i < stage.lines ? 'opacity-100' : 'translate-y-1.5 opacity-0',
                  )}
                >
                  <span>
                    {line.label}
                    {line.source !== undefined && <sup className="ml-0.5 text-[10px] font-bold text-cyan-ink">{line.source}</sup>}
                  </span>
                  <span className={cx('font-[650]', line.covered && 'text-green-ink')}>{line.value}</span>
                </div>
              ))}
              <div
                className={cx(
                  'mt-1.5 flex items-baseline justify-between border-t-2 border-ink pt-3 transition-opacity duration-[350ms]',
                  stage.lines > script.lines.length ? 'opacity-100' : 'opacity-0',
                )}
              >
                <span className="font-[650]">{script.total.label}</span>
                <span className="font-display text-[38px] leading-none font-bold text-amber-ink wdth-80">{rupees(stage.gap)}</span>
              </div>
            </div>
            <div
              className={cx(
                'mt-3 rounded-[14px] border-[1.5px] border-green bg-[#f6fcf8] px-[13px] py-[11px] transition-opacity duration-[400ms]',
                stage.rec ? 'opacity-100' : 'opacity-0',
              )}
            >
              <b className="text-sm">{script.recommendation.title}</b>
              <p className="mt-[3px] text-[12.5px] text-slate">{script.recommendation.body}</p>
            </div>
            <div
              className={cx(
                'mt-3 flex h-[46px] items-center justify-center gap-2 rounded-[14px] bg-ink text-[14.5px] font-semibold text-white transition-opacity duration-[400ms]',
                stage.approve ? 'opacity-100' : 'opacity-0',
              )}
            >
              {script.approveLabel}
            </div>
          </div>
        </PhoneFrame>
      </div>
    </div>
  );
}

// --- ScrollStory ------------------------------------------------------------------------------------------------

export interface StoryStep {
  kicker: string;
  title: ReactNode;
  body: ReactNode;
  bullets: ReactNode[];
  screen: ReactNode;
}

/**
 * ScrollStory (§6, §7, §10): steps on the left, a sticky phone on the right. When a step crosses the middle band of
 * the viewport it becomes fully opaque (others 35%) and the phone cross-fades to its screen (450ms). At ≤900px
 * there is no sticky phone: each step shows its own screen inline. The layout switch is CSS, and steps dim only
 * once the observer runs, so the story reads fully before (or without) JavaScript.
 */
export function ScrollStory({ steps }: { steps: StoryStep[] }) {
  const [active, setActive] = useState(0);
  const [observing, setObserving] = useState(false);
  const refs = useRef<Array<HTMLLIElement | null>>([]);

  useEffect(() => {
    if (typeof IntersectionObserver === 'undefined') return;
    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) setActive(Number((entry.target as HTMLElement).dataset.index));
        }
      },
      { rootMargin: '-45% 0px -45% 0px' },
    );
    refs.current.forEach((el) => el && observer.observe(el));
    setObserving(true);
    return () => observer.disconnect();
  }, [steps.length]);

  return (
    <div className="mt-10 grid grid-cols-[1fr_400px] gap-20 max-tight:grid-cols-[1fr_360px] max-tight:gap-12 max-menu:grid-cols-1">
      <ol>
        {steps.map((step, i) => (
          <li
            key={step.kicker}
            ref={(el) => {
              refs.current[i] = el;
            }}
            data-index={i}
            aria-current={observing && i === active ? 'step' : undefined}
            className={cx(
              'flex flex-col justify-center py-10 transition-opacity duration-[400ms] menu:min-h-[78vh] max-menu:py-9 max-menu:opacity-100',
              observing && i !== active ? 'opacity-35' : 'opacity-100',
            )}
          >
            <span className="inline-flex items-center gap-2.5 text-[15px] font-semibold text-cyan-ink">
              <i className="grid size-[30px] place-items-center rounded-full bg-site-wash text-[13.5px] not-italic">{i + 1}</i>
              {step.kicker}
            </span>
            <h3 className="my-4 font-display text-step font-bold wdth-84">{step.title}</h3>
            <p className="mb-[18px] max-w-[46ch] text-lg leading-[1.6] text-site-muted">{step.body}</p>
            <ul className="grid gap-2.5">
              {step.bullets.map((bullet, j) => (
                <li key={j} className="flex gap-2.5 text-[15.5px]">
                  <Check size={18} strokeWidth={2.4} className="mt-0.5 shrink-0 text-green" aria-hidden />
                  {bullet}
                </li>
              ))}
            </ul>
            <div className="mt-[26px] hidden place-items-center max-menu:grid" aria-hidden data-story-inline>
              <PhoneFrame size="inline" screenClassName="bg-paper text-ink">
                <div className="absolute inset-0">{step.screen}</div>
              </PhoneFrame>
            </div>
          </li>
        ))}
      </ol>
      <div className="sticky top-[112px] grid h-[calc(100vh-152px)] max-h-[760px] place-items-center max-menu:hidden" aria-hidden>
        <PhoneFrame screenClassName="bg-paper text-ink">
          {steps.map((step, i) => (
            <div
              key={step.kicker}
              className={cx('absolute inset-0 transition-opacity duration-[450ms]', i === active ? 'opacity-100' : 'opacity-0')}
            >
              {step.screen}
            </div>
          ))}
        </PhoneFrame>
      </div>
    </div>
  );
}

// --- ProofLedger ------------------------------------------------------------------------------------------------

export interface ProofLine {
  id: string;
  label: ReactNode;
  value: string;
  /** Id of the source card this line comes from. */
  source?: string;
  covered?: boolean;
}

export interface ProofSource {
  id: string;
  n: number;
  title: ReactNode;
  body: ReactNode;
  /** Shown instead of the number (the marker in the ledger still carries it). */
  icon?: ReactNode;
}

/**
 * ProofLedger (§6, §10): a large ledger whose numbered markers are linked to source cards. Hovering or focusing a
 * line, its marker or its card highlights the pair: the line gets a wash, the card lifts 2px with a cyan border.
 */
export function ProofLedger({
  lines,
  total,
  sources,
  markerLabel,
}: {
  lines: ProofLine[];
  total: { label: ReactNode; value: string };
  sources: ProofSource[];
  /** Accessible name for a marker, e.g. (n) => `Source ${n}`. */
  markerLabel: (n: number) => string;
}) {
  const [lit, setLit] = useState<string | null>(null);
  const byId = new Map(sources.map((source) => [source.id, source]));
  const handlers = (id?: string) =>
    id
      ? {
          onMouseEnter: () => setLit(id),
          onMouseLeave: () => setLit(null),
          onFocus: () => setLit(id),
          onBlur: () => setLit(null),
        }
      : {};

  return (
    <div>
      <div className="tabular rounded-showcase border border-site-line bg-site-surface px-8 py-[30px] max-narrow:p-[22px]">
        {lines.map((line) => {
          const source = line.source ? byId.get(line.source) : undefined;
          return (
            <div
              key={line.id}
              {...handlers(line.source)}
              className={cx(
                'flex items-baseline justify-between gap-4 rounded-[10px] py-3.5 text-lg transition-[background-color,box-shadow] duration-200 max-narrow:text-base',
                source && lit === line.source && 'bg-site-wash shadow-[-12px_0_0_var(--color-site-wash),12px_0_0_var(--color-site-wash)]',
              )}
            >
              <span>
                {line.label}
                {source && (
                  <button
                    type="button"
                    {...handlers(line.source)}
                    aria-label={markerLabel(source.n)}
                    aria-describedby={`proof-source-${source.id}`}
                    className="ml-2 inline-grid size-[22px] place-items-center rounded-full bg-site-wash align-[2px] text-xs font-bold text-cyan-ink"
                  >
                    {source.n}
                  </button>
                )}
              </span>
              <span className={cx('text-xl font-[650]', line.covered && 'text-green-ink')}>{line.value}</span>
            </div>
          );
        })}
        <div className="mt-2 flex items-baseline justify-between gap-4 border-t-2 border-site-text pt-[18px]">
          <span className="text-lg font-[650]">{total.label}</span>
          <span className="font-display text-[64px] leading-none font-bold text-site-gap wdth-80 max-narrow:text-[48px]">
            {total.value}
          </span>
        </div>
      </div>
      <ul className="mt-4 grid grid-cols-3 gap-3 max-menu:grid-cols-1">
        {sources.map((source) => (
          <li
            key={source.id}
            id={`proof-source-${source.id}`}
            tabIndex={0}
            {...handlers(source.id)}
            className={cx(
              'rounded-2xl border bg-site-surface p-3.5 text-sm leading-[1.45] transition-[border-color,transform] duration-200',
              lit === source.id ? '-translate-y-0.5 border-cyan-ink' : 'border-site-line',
            )}
          >
            <b className="mb-1 flex items-center gap-2">
              {source.icon ?? (
                <span className="grid size-[22px] place-items-center rounded-full bg-site-wash text-xs text-cyan-ink">{source.n}</span>
              )}
              {source.title}
            </b>
            <em className="text-[13px] text-site-muted not-italic">{source.body}</em>
          </li>
        ))}
      </ul>
    </div>
  );
}
