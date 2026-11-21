import { Check, Copy, ExternalLink, FileText } from 'lucide-react';
import { useState, type ReactNode } from 'react';

import type { AlertFact, CaseFact, Evidence, TimelineEntry } from '../api/types';
import { useI18n } from '../i18n/I18nProvider';
import { formatDate, formatDateTime, formatInr, linkify, type Locale } from '../lib/format';
import { Badge, Button, cn } from './ui';

export function humanize(key: string): string {
  const text = key.replace(/[_.]+/g, ' ').trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** A key from the dictionary if it exists, else a readable version of the raw key. */
export function useLabel() {
  const { t } = useI18n();
  return (prefix: string, key: string) => {
    const full = `${prefix}${key}`;
    const text = t(full);
    return text === full ? humanize(key) : text;
  };
}

const SOURCE_KEYS: Array<[RegExp, string]> = [
  [/^aa:|^mcp:aa$/, 'source_aa'],
  [/^mcp:insurer$/, 'source_insurer'],
  [/^mcp:provider_tpa$/, 'source_hospital'],
  [/^mcp:lender$/, 'source_lender'],
  [/^mcp:payments$/, 'source_payments'],
  [/^mcp:bank_controls$/, 'source_bank'],
  [/^mcp:grievance$/, 'source_grievance'],
  [/^core\.|^saathi_calculation$/, 'source_saathi'],
  [/^saathi_default$/, 'webAffordSourceDefault'],
  [/^user_input$/, 'webGoalsSourceYou'],
  [/^config\/|^saathi_config$/, 'source_rules'],
  [/^user_preference$/, 'source_you'],
  [/^user_message$/, 'webChatSourceYou'],
  [/^vault/, 'source_vault'],
  [/^document:/, 'source_document'],
  [/^statement_/, 'webCoachSourceStatement'],
  [/^sms$/, 'webCoachSourceSms'],
];

export function useSourceName() {
  const { t } = useI18n();
  return (source: string) => {
    const match = SOURCE_KEYS.find(([pattern]) => pattern.test(source));
    return match ? t(match[1]) : source;
  };
}

export function Money({ amount, className }: { amount: string | null | undefined; className?: string }) {
  return <span className={cn('tabular', className)}>{formatInr(amount)}</span>;
}

export function EvidenceNote({ evidence, className }: { evidence: Evidence; className?: string }) {
  const { t, locale } = useI18n();
  const sourceName = useSourceName();
  return (
    <p className={cn('text-xs text-muted', className)}>
      {t('evidenceSource', { source: sourceName(evidence.source) })}
      {evidence.observed_at && (
        <>
          {' · '}
          {t('evidenceSeen', {
            when: /^\d{4}-\d{2}-\d{2}$/.test(evidence.observed_at)
              ? formatDate(evidence.observed_at, locale)
              : formatDateTime(evidence.observed_at, locale),
          })}
        </>
      )}
      <span className="block truncate font-mono text-[0.7rem] opacity-80" title={evidence.source_ref}>
        {evidence.source_ref}
      </span>
    </p>
  );
}

function display(value: unknown, locale: Locale): string {
  if (value === null || value === undefined) return '';
  if (typeof value === 'string') {
    if (/^-?\d+\.\d{2}$/.test(value)) return formatInr(value);
    if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return formatDate(value, locale);
    return value;
  }
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (typeof value === 'object') {
    const object = value as { text?: unknown; amount?: unknown };
    if (typeof object.text === 'string') return object.text;
    if (typeof object.amount === 'string') return formatInr(object.amount);
  }
  return '';
}

/** A view's own way to show some facts (e.g. rates in percent); undefined falls back to the default. */
export type FactFormat = (fact: CaseFact | AlertFact) => string | undefined;

export function FactValue({ fact, format }: { fact: CaseFact | AlertFact; format?: FactFormat }) {
  const { t, locale } = useI18n();
  const text =
    'text' in fact && typeof fact.text === 'string' && fact.text
      ? fact.text
      : (format?.(fact) ??
        (typeof fact.value === 'boolean' ? t(fact.value ? 'webGoalsFactYes' : 'webGoalsFactNo') : display(fact.value, locale)));
  return <span className="tabular font-semibold">{text}</span>;
}

/** Every figure with its source, as AGENTS rule 2 promises the user. */
export function FactList({
  facts,
  numbered,
  format,
}: {
  facts: Array<CaseFact | AlertFact>;
  numbered?: Map<string, number>;
  format?: FactFormat;
}) {
  const label = useLabel();
  if (facts.length === 0) return null;
  return (
    <ul className="@container divide-y divide-line">
      {facts.map((fact) => {
        const n = 'id' in fact ? numbered?.get(fact.id) : undefined;
        return (
          <li key={'id' in fact ? fact.id : fact.key} className="flex flex-col gap-1 py-3 @lg:flex-row @lg:gap-4">
            <div className="min-w-0 flex-1">
              <div className="flex items-baseline gap-2 text-sm text-muted">
                {n !== undefined && (
                  <span className="inline-grid size-5 shrink-0 place-items-center rounded-full bg-cyan/15 text-[0.7rem] font-bold text-cyan-ink">
                    {n}
                  </span>
                )}
                {('label' in fact && fact.label) || label('fact_', fact.key)}
              </div>
              <div className="mt-0.5 break-words">
                <FactValue fact={fact} format={format} />
              </div>
            </div>
            <EvidenceNote evidence={fact} className="@lg:w-64 @lg:shrink-0" />
          </li>
        );
      })}
    </ul>
  );
}

export function Linkified({ text }: { text: string }) {
  return (
    <>
      {linkify(text).map((part, i) =>
        part.href ? (
          <a
            key={i}
            href={part.href}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-0.5 font-medium text-cyan-ink underline underline-offset-2"
          >
            {part.text}
            <ExternalLink className="size-3" aria-hidden />
          </a>
        ) : (
          <span key={i}>{part.text}</span>
        ),
      )}
    </>
  );
}

export function Timeline({ entries }: { entries: TimelineEntry[] }) {
  const { locale } = useI18n();
  return (
    <ol className="relative ml-2 border-l-2 border-line">
      {entries.map((entry, i) => (
        <li key={`${entry.type}-${i}`} className="relative pb-5 pl-6 last:pb-0">
          <span
            aria-hidden
            className={cn(
              'absolute top-1 -left-[0.45rem] size-3 rounded-full ring-4 ring-white',
              i === entries.length - 1 ? 'bg-cyan' : 'bg-navy/70',
            )}
          />
          <p className="font-semibold">{entry.title}</p>
          {entry.detail && (
            <p className="mt-0.5 text-sm break-words text-muted">
              <Linkified text={entry.detail} />
            </p>
          )}
          {entry.at && <p className="mt-0.5 text-xs text-muted">{formatDateTime(entry.at, locale)}</p>}
        </li>
      ))}
    </ol>
  );
}

const STATUS_TONES: Record<string, 'neutral' | 'info' | 'good' | 'warn' | 'bad'> = {
  awaiting_approval: 'warn',
  actions_submitted: 'info',
  steps_pending: 'warn',
  resolved: 'good',
  closed: 'neutral',
  draft: 'warn',
  sent: 'info',
  escalation_due: 'bad',
  open: 'warn',
  disputed: 'info',
  refunded: 'good',
  ACTIVE: 'good',
  PENDING: 'warn',
  PAUSED: 'neutral',
  REVOKED: 'neutral',
  EXPIRED: 'neutral',
  REJECTED: 'neutral',
  new: 'info',
  seen: 'neutral',
  acted: 'good',
  dismissed: 'neutral',
};

export function StatusBadge({ status }: { status: string }) {
  const label = useLabel();
  return <Badge tone={STATUS_TONES[status] ?? 'neutral'}>{label('status_', status)}</Badge>;
}

export function ReadinessRing({ score, size = 132 }: { score: number; size?: number }) {
  const { t } = useI18n();
  const stroke = 12;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, score));
  const colour = clamped >= 70 ? 'var(--color-green)' : clamped >= 45 ? 'var(--color-amber)' : 'var(--color-red)';
  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={t('readinessScore', { score })}>
        <circle cx={size / 2} cy={size / 2} r={radius} fill="none" stroke="var(--color-card)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={colour}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={`${(clamped / 100) * circumference} ${circumference}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
          className="transition-[stroke-dasharray] duration-700"
        />
      </svg>
      <div aria-hidden className="absolute inset-0 grid place-items-center text-center">
        <div>
          <div className="tabular text-3xl font-bold">{clamped}</div>
          <div className="text-xs text-muted">/ 100</div>
        </div>
      </div>
    </div>
  );
}

export function CopyButton({ text }: { text: string }) {
  const { t } = useI18n();
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="secondary"
      size="sm"
      icon={copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 2000);
        } catch {
          setCopied(false);
        }
      }}
    >
      {copied ? t('copied') : t('copy')}
    </Button>
  );
}

export function LetterView({ text, footer }: { text: string; footer?: ReactNode }) {
  return (
    <div className="rounded-xl bg-card p-1">
      <div className="rounded-lg bg-white p-5 shadow-sm ring-1 ring-line sm:p-8">
        <FileText className="mb-3 size-5 text-muted" aria-hidden />
        <div className="font-serif text-[0.95rem] leading-relaxed whitespace-pre-wrap">{text}</div>
      </div>
      {footer && <div className="flex justify-end gap-2 p-3">{footer}</div>}
    </div>
  );
}

export function SectionTitle({ children, action }: { children: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-3 flex items-center justify-between gap-3">
      <h2 className="text-lg font-bold">{children}</h2>
      {action}
    </div>
  );
}
