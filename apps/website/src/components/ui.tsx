import { clsx } from 'clsx';
import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react';
import {
  forwardRef,
  useEffect,
  useId,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from 'react';
import { Link, NavLink, type LinkProps } from 'react-router';

import { ApiError } from '../api/client';
import { useI18n } from '../i18n/I18nProvider';

export const cn = clsx;

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'sos';
type Size = 'sm' | 'md' | 'lg';

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-navy text-white hover:bg-navy-soft shadow-sm',
  secondary: 'bg-white text-navy ring-1 ring-inset ring-line hover:bg-card',
  ghost: 'text-cyan-ink hover:bg-card',
  danger: 'bg-white text-red-ink ring-1 ring-inset ring-red/40 hover:bg-red-soft',
  sos: 'bg-red text-white hover:bg-red-ink shadow-[0_8px_24px_rgb(217_58_63/0.35)]',
};

const SIZES: Record<Size, string> = {
  sm: 'min-h-9 px-3 text-sm gap-1.5',
  md: 'min-h-11 px-4 text-[0.95rem] gap-2',
  lg: 'min-h-13 px-6 text-base gap-2.5',
};

export function buttonClass(variant: Variant = 'primary', size: Size = 'md', extra?: string): string {
  return cn(
    'inline-flex items-center justify-center rounded-full font-semibold transition-colors duration-150',
    'disabled:cursor-not-allowed disabled:opacity-50 select-none whitespace-nowrap',
    VARIANTS[variant],
    SIZES[size],
    extra,
  );
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
  icon?: ReactNode;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = 'primary', size = 'md', loading = false, icon, className, children, disabled, type = 'button', ...rest },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={buttonClass(variant, size, className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 animate-spin" aria-hidden /> : icon}
      {children}
    </button>
  );
});

export function LinkButton({
  variant = 'primary',
  size = 'md',
  icon,
  className,
  children,
  ...rest
}: LinkProps & { variant?: Variant; size?: Size; icon?: ReactNode }) {
  return (
    <Link className={buttonClass(variant, size, className)} {...rest}>
      {icon}
      {children}
    </Link>
  );
}

export function Card({
  as: Tag = 'section',
  className,
  children,
  ...rest
}: { as?: 'section' | 'div' | 'article' | 'li'; className?: string; children: ReactNode } & Record<string, unknown>) {
  return (
    <Tag className={cn('rounded-card bg-white p-5 shadow-card ring-1 ring-line/60 sm:p-6', className)} {...rest}>
      {children}
    </Tag>
  );
}

type Tone = 'neutral' | 'info' | 'good' | 'warn' | 'bad';

const TONES: Record<Tone, string> = {
  neutral: 'bg-card text-muted',
  info: 'bg-cyan/10 text-cyan-ink',
  good: 'bg-green-soft text-green-ink',
  warn: 'bg-amber-soft text-amber-ink',
  bad: 'bg-red-soft text-red-ink',
};

export function Badge({ tone = 'neutral', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return (
    <span
      className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold', TONES[tone], className)}
    >
      {children}
    </span>
  );
}

export function severityTone(severity: string): Tone {
  return severity === 'high' ? 'bad' : severity === 'medium' ? 'warn' : 'info';
}

export function Spinner({ label }: { label?: string }) {
  const { t } = useI18n();
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-10 text-muted">
      <Loader2 className="size-5 animate-spin" aria-hidden />
      <span>{label ?? t('loading')}</span>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn('animate-pulse rounded-lg bg-line/60', className)} />;
}

export function SkeletonCards({ count = 3 }: { count?: number }) {
  const { t } = useI18n();
  return (
    <div role="status" aria-label={t('loading')} className="grid gap-4">
      {Array.from({ length: count }, (_, i) => (
        <div key={i} className="rounded-card bg-white p-6 shadow-card ring-1 ring-line/60">
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="mt-4 h-3 w-full" />
          <Skeleton className="mt-2 h-3 w-2/3" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center rounded-card border border-dashed border-line bg-white/60 px-6 py-12 text-center">
      {icon && <div className="mb-3 text-cyan-dark [&_svg]:size-8">{icon}</div>}
      <p className="font-semibold">{title}</p>
      {children && <div className="mt-2 max-w-md text-sm text-muted">{children}</div>}
    </div>
  );
}

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { t } = useI18n();
  return (
    <div role="alert" className="flex flex-col items-start gap-3 rounded-card bg-red-soft p-5 text-red-ink">
      <p className="flex items-center gap-2 font-semibold">
        <AlertTriangle className="size-5" aria-hidden />
        {errorMessage(error, t('errorGeneric'))}
      </p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} icon={<RefreshCw className="size-4" aria-hidden />}>
          {t('retry')}
        </Button>
      )}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  eyebrow?: ReactNode;
}) {
  return (
    <header className="mb-6 flex flex-col gap-4 sm:mb-8 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <div className="mb-1 text-sm font-semibold text-cyan-ink">{eyebrow}</div>}
        <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-muted">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

const control =
  'block w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-navy ring-1 ring-inset ring-line placeholder:text-muted/70 focus:ring-2 focus:ring-cyan-dark focus:outline-none disabled:bg-card';

export function Field({
  label,
  hint,
  error,
  children,
  id,
}: {
  label: string;
  hint?: ReactNode;
  error?: string | null;
  children: (props: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }) => ReactNode;
  id?: string;
}) {
  const generated = useId();
  const fieldId = id ?? generated;
  const describedBy = [hint ? `${fieldId}-hint` : null, error ? `${fieldId}-error` : null].filter(Boolean).join(' ');
  return (
    <div>
      <label htmlFor={fieldId} className="mb-1.5 block text-sm font-semibold">
        {label}
      </label>
      {children({ id: fieldId, 'aria-describedby': describedBy || undefined, 'aria-invalid': error ? true : undefined })}
      {hint && !error && (
        <p id={`${fieldId}-hint`} className="mt-1.5 text-sm text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p id={`${fieldId}-error`} className="mt-1.5 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...rest },
  ref,
) {
  return <input ref={ref} className={cn(control, className)} {...rest} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, ...rest },
  ref,
) {
  return <textarea ref={ref} className={cn(control, 'min-h-28 resize-y', className)} {...rest} />;
});

export function Select({ className, ...rest }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(control, 'pr-9', className)} {...rest} />;
}

export function Switch({
  checked,
  onChange,
  label,
  description,
  disabled,
}: {
  checked: boolean;
  onChange: (on: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
}) {
  const id = useId();
  return (
    <div className="flex items-center justify-between gap-4 py-2">
      <div className="min-w-0">
        <span id={`${id}-label`} className="block font-medium">
          {label}
        </span>
        {description && <span className="block text-sm text-muted">{description}</span>}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-labelledby={`${id}-label`}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          'relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors disabled:opacity-50',
          checked ? 'bg-green' : 'bg-line',
        )}
      >
        <span
          aria-hidden
          className={cn(
            'inline-block size-5 rounded-full bg-white shadow transition-transform',
            checked ? 'translate-x-6' : 'translate-x-1',
          )}
        />
      </button>
    </div>
  );
}

export function Tabs({ tabs }: { tabs: Array<{ to: string; label: string; end?: boolean }> }) {
  return (
    <nav className="mb-6 flex gap-1 overflow-x-auto rounded-full bg-card p-1" aria-label="Sections">
      {tabs.map((tab) => (
        <NavLink
          key={tab.to}
          to={tab.to}
          end={tab.end}
          className={({ isActive }) =>
            cn(
              'rounded-full px-4 py-2 text-sm font-semibold whitespace-nowrap transition-colors',
              isActive ? 'bg-white text-navy shadow-sm' : 'text-muted hover:text-navy',
            )
          }
        >
          {tab.label}
        </NavLink>
      ))}
    </nav>
  );
}

export function Stat({ label, value, tone, children }: { label: string; value: ReactNode; tone?: Tone; children?: ReactNode }) {
  return (
    <div className={cn('rounded-xl p-4', tone ? TONES[tone] : 'bg-card')}>
      <div className="text-sm font-medium opacity-80">{label}</div>
      <div className="tabular mt-1 text-xl font-bold sm:text-2xl">{value}</div>
      {children}
    </div>
  );
}

/** Sets the page title as "<title> · FinSaathi", or exactly `title` with { exact: true }. */
export function useTitle(title: string, options: { exact?: boolean } = {}): void {
  const exact = options.exact ?? false;
  useEffect(() => {
    document.title = exact ? title : title ? `${title} · FinSaathi` : 'FinSaathi';
  }, [title, exact]);
}
