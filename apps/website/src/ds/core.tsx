// Design system v2 primitives (docs/Design/SAATHI_DESIGN_SYSTEM.md §4, §10 "Buttons", "StatusPill", "Panel").

import { clsx } from 'clsx';
import {
  forwardRef,
  useEffect,
  useState,
  type AnchorHTMLAttributes,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type ReactNode,
  type RefObject,
} from 'react';

import logoNavy from '../assets/brand/finsaathi-logo.svg';
import logoWhite from '../assets/brand/finsaathi-logo-white.svg';
import markNavy from '../assets/brand/finsaathi-mark.svg';
import markWhite from '../assets/brand/finsaathi-mark-white.svg';

export const cx = clsx;

/** §4 icons: Lucide, 1.8px stroke, 20px by default. Spread onto any lucide-react icon. */
export const ic = { size: 20, strokeWidth: 1.8, 'aria-hidden': true } as const;
export const icSm = { size: 18, strokeWidth: 1.8, 'aria-hidden': true } as const;

// --- hooks ------------------------------------------------------------------------------------------------------

/** Starts false and updates after mount, so prerendered HTML and the first client render agree. */
export function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(false);
  useEffect(() => {
    const list = window.matchMedia?.(query);
    if (!list) return;
    const update = () => setMatches(list.matches);
    update();
    list.addEventListener?.('change', update);
    return () => list.removeEventListener?.('change', update);
  }, [query]);
  return matches;
}

/** §7: no entrance animation, loops or count-ups when the user asks for reduced motion. */
export function useReducedMotion(): boolean {
  return useMediaQuery('(prefers-reduced-motion: reduce)');
}

const FOCUSABLE =
  'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/** Keeps Tab and Shift+Tab inside `ref` while active, and returns focus to where it was on release. */
export function useFocusTrap(ref: RefObject<HTMLElement | null>, active: boolean): void {
  useEffect(() => {
    if (!active || !ref.current) return;
    const container = ref.current;
    const previous = document.activeElement as HTMLElement | null;
    const items = () => [...container.querySelectorAll<HTMLElement>(FOCUSABLE)].filter((el) => !el.hasAttribute('inert'));
    if (!container.contains(document.activeElement)) {
      (container.querySelector<HTMLElement>('[data-autofocus]') ?? items()[0] ?? container).focus();
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Tab') return;
      const list = items();
      if (list.length === 0) return;
      const first = list[0];
      const last = list[list.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    container.addEventListener('keydown', onKey);
    return () => {
      container.removeEventListener('keydown', onKey);
      previous?.focus?.();
    };
  }, [ref, active]);
}

/** Stops the page behind a full-screen sheet from scrolling. */
export function useScrollLock(active: boolean): void {
  useEffect(() => {
    if (!active) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = previous;
    };
  }, [active]);
}

// --- buttons ----------------------------------------------------------------------------------------------------

export type DsButtonVariant = 'ink' | 'cyan' | 'cyanInk' | 'ghost' | 'ghostNight' | 'sos' | 'danger';
export type DsButtonSize = 'md' | 'sm' | 'app';

const VARIANTS: Record<DsButtonVariant, string> = {
  ink: 'bg-ink text-white hover:bg-night-2',
  cyan: 'bg-cyan text-night hover:bg-[#33c6f3]',
  cyanInk: 'bg-cyan-ink text-white hover:bg-[#005fa3]',
  ghost: 'bg-transparent text-ink shadow-[inset_0_0_0_1px_var(--color-mist)] hover:bg-paper',
  ghostNight: 'bg-transparent text-white shadow-[inset_0_0_0_1px_rgb(255_255_255/0.28)] hover:shadow-[inset_0_0_0_1px_rgb(255_255_255/0.6)]',
  sos: 'bg-red text-white hover:bg-red-ink',
  danger: 'bg-red-wash text-red-ink hover:bg-[#fbdcdc]',
};

const SIZES: Record<DsButtonSize, string> = {
  md: 'h-13 px-6 rounded-btn text-base',
  sm: 'h-[42px] px-[18px] rounded-tile text-[14.5px]',
  app: 'h-[54px] px-6 rounded-btn-app text-base',
};

/** Buttons (§10). One primary (ink or cyan) per view. */
export function dsButton(variant: DsButtonVariant = 'ink', size: DsButtonSize = 'md', extra?: string): string {
  return cx(
    'inline-flex touch items-center justify-center gap-2.5 font-semibold whitespace-nowrap transition-colors duration-150',
    'disabled:cursor-not-allowed disabled:opacity-50',
    VARIANTS[variant],
    SIZES[size],
    extra,
  );
}

interface DsButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: DsButtonVariant;
  size?: DsButtonSize;
  icon?: ReactNode;
  full?: boolean;
}

export const DsButton = forwardRef<HTMLButtonElement, DsButtonProps>(function DsButton(
  { variant = 'ink', size = 'md', icon, full, className, children, type = 'button', ...rest },
  ref,
) {
  return (
    <button ref={ref} type={type} className={dsButton(variant, size, cx(full && 'w-full', className))} {...rest}>
      {icon}
      {children}
    </button>
  );
});

export function DsButtonLink({
  variant = 'ink',
  size = 'md',
  icon,
  full,
  className,
  children,
  ...rest
}: AnchorHTMLAttributes<HTMLAnchorElement> & { variant?: DsButtonVariant; size?: DsButtonSize; icon?: ReactNode; full?: boolean }) {
  return (
    <a className={dsButton(variant, size, cx(full && 'w-full', className))} {...rest}>
      {icon}
      {children}
    </a>
  );
}

// --- status pill ------------------------------------------------------------------------------------------------

export type PillTone = 'amber' | 'green' | 'cyan' | 'slate' | 'red' | 'night';

const PILL: Record<PillTone, string> = {
  amber: 'bg-amber-wash text-amber-ink',
  green: 'bg-green-wash text-green-ink',
  cyan: 'bg-cyan-wash text-cyan-ink',
  slate: 'bg-[#eef2f7] text-slate',
  red: 'bg-red-wash text-red-ink',
  night: 'bg-night text-[#9fe3fa]',
};

/** StatusPill (§10): sentence case, fully rounded, never all caps. */
export function StatusPill({
  tone = 'slate',
  icon,
  children,
  className,
}: {
  tone?: PillTone;
  icon?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        'inline-flex h-7 items-center gap-1.5 rounded-full px-3 text-[12.5px] font-semibold whitespace-nowrap',
        PILL[tone],
        className,
      )}
    >
      {icon}
      {children}
    </span>
  );
}

// --- panel, tile, avatar ----------------------------------------------------------------------------------------

/** Panel (§10): surface, 1px mist border, radius 18, no shadow (§4 elevation). `tone="ink"` is the dark summary card. */
export function Panel({
  title,
  subtitle,
  action,
  tone = 'surface',
  className,
  children,
  ...rest
}: Omit<HTMLAttributes<HTMLElement>, 'title'> & {
  title?: ReactNode;
  subtitle?: ReactNode;
  action?: ReactNode;
  tone?: 'surface' | 'ink' | 'night';
}) {
  const dark = tone !== 'surface';
  return (
    <section
      className={cx(
        'rounded-panel p-5',
        tone === 'surface' && 'border border-mist bg-surface text-ink',
        tone === 'ink' && 'bg-ink text-white',
        tone === 'night' && 'bg-night text-on-night',
        className,
      )}
      {...rest}
    >
      {(title || action) && (
        <header className="mb-1 flex items-center gap-3">
          {title && <h3 className="text-panel-title font-[650]">{title}</h3>}
          {action && <div className="ml-auto">{action}</div>}
        </header>
      )}
      {subtitle && <p className={cx('text-app-label', dark ? 'text-on-night-muted' : 'text-slate')}>{subtitle}</p>}
      {children}
    </section>
  );
}

export type TileTone = 'amber' | 'cyan' | 'green' | 'red' | 'slate';

const TILE: Record<TileTone, string> = {
  amber: 'bg-amber-wash text-amber-ink',
  cyan: 'bg-cyan-wash text-cyan-ink',
  green: 'bg-green-wash text-green-ink',
  red: 'bg-red-wash text-red-ink',
  slate: 'bg-[#eef2f7] text-slate',
};

/** Icon tile: radius 12, tinted by meaning. */
export function IconTile({ tone = 'cyan', size = 40, children }: { tone?: TileTone; size?: number; children: ReactNode }) {
  return (
    <span
      className={cx('grid shrink-0 place-items-center rounded-tile', TILE[tone])}
      style={{ width: size, height: size }}
      aria-hidden
    >
      {children}
    </span>
  );
}

const AVATAR_TONES = {
  ink: 'bg-ink text-white',
  cyan: 'bg-cyan text-night',
  baba: 'bg-[#c9d9ee] text-ink',
  aai: 'bg-[#f6dfc6] text-[#6b3d12]',
} as const;

export function Avatar({
  name,
  size = 40,
  tone = 'ink',
  className,
}: {
  name: string;
  size?: number;
  tone?: keyof typeof AVATAR_TONES;
  className?: string;
}) {
  return (
    <span
      className={cx('grid shrink-0 place-items-center rounded-full font-bold', AVATAR_TONES[tone], className)}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.38) }}
      aria-hidden
    >
      {name.trim().charAt(0).toUpperCase() || '·'}
    </span>
  );
}

/**
 * Logo: the official FinSaathi logo, the companion S and the wordmark (docs/Design/finsaathi-logo.svg; the brand
 * sheet reverses its navy to white on dark surfaces, cyan stays). Both colourings are rendered and cross-faded, so a
 * surface that changes (the site header on scroll) can switch tone with the same 250ms transition.
 */
export function DsLogo({
  className,
  compact = false,
  tone = 'onLight',
}: {
  className?: string;
  /** Just the S (collapsed sidebar). */
  compact?: boolean;
  /**
   * Reversed (white) on night surfaces, navy on light ones. `onSite` sits on the public site's surface, which follows
   * the site theme (`--site-dark` in tokens.css), so it is navy in light mode and white in dark mode.
   */
  tone?: 'onDark' | 'onLight' | 'onSite';
}) {
  const layer = (src: string, visibility: string | false) => (
    <img
      src={src}
      alt=""
      draggable={false}
      className={cx(
        'col-start-1 row-start-1 w-auto max-w-none transition-opacity duration-[250ms]',
        compact ? 'h-9' : 'h-8',
        visibility,
      )}
    />
  );
  const white = tone === 'onDark' ? false : tone === 'onSite' ? 'opacity-[var(--site-dark,0)]' : 'opacity-0';
  const navy = tone === 'onLight' ? false : tone === 'onSite' ? 'opacity-[calc(1_-_var(--site-dark,0))]' : 'opacity-0';
  return (
    <span className={cx('inline-grid shrink-0 align-middle', className)} role="img" aria-label="FinSaathi">
      {layer(compact ? markWhite : logoWhite, white)}
      {layer(compact ? markNavy : logoNavy, navy)}
    </span>
  );
}
