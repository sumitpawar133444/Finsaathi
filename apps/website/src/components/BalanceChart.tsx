// The projected balance as a line, day by day (Home's cash flow and the what-if). Presentation only: the balances
// are the API's own and are turned into positions on screen, never added up (AGENTS rule 1).

import { useId, useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react';

import { useI18n } from '../i18n/I18nProvider';
import { formatDate, formatInr } from '../lib/format';

const H = 150;
const PAD_TOP = 26;
const PAD_BOTTOM = 26;

/** The element's width in CSS pixels, so the chart's 12px labels stay 12px on a phone. */
function useWidth(fallback: number): [RefObject<HTMLElement | null>, number] {
  const ref = useRef<HTMLElement | null>(null);
  const [width, setWidth] = useState(fallback);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

export interface ChartMarker {
  /** The day's position in `days`. */
  index: number;
  /** Red: a low point, its label below the dot; green: money coming in, its label above. */
  tone: 'red' | 'green';
  label: string;
}

/** "14 Dec" for chart labels. */
export function useShortDay() {
  const { locale } = useI18n();
  return (date: string) => formatDate(date, locale).replace(/,? \d{4}$/, '');
}

export function BalanceChart({
  days,
  title,
  description,
  line,
  markers,
  sourcesLabel,
  sources,
}: {
  days: ReadonlyArray<{ date: string; balance: string }>;
  /** The chart's name: the start of its accessible label and the caption of its data table. */
  title: string;
  /** What the chart shows, in a sentence, for screen readers. */
  description: string;
  /** A dashed reference line, e.g. the EMI amount or the lowest balance allowed. */
  line?: { value: number; label: string } | null;
  markers: ChartMarker[];
  sourcesLabel: string;
  sources: ReactNode;
}) {
  const { locale } = useI18n();
  const fill = useId();
  const [box, W] = useWidth(860);
  const values = days.map((day) => Number(day.balance));
  const top = Math.max(...values, line?.value ?? -Infinity);
  const bottom = Math.min(...values, 0, line?.value ?? Infinity);
  const y = (value: number) => PAD_TOP + ((top - value) / Math.max(1, top - bottom)) * (H - PAD_TOP - PAD_BOTTOM);
  const x = (index: number) => (index / Math.max(1, days.length - 1)) * W;
  const path = values.map((value, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)} ${y(value).toFixed(1)}`).join(' ');
  // Labels get a white halo so the line never runs through them.
  const halo = { paintOrder: 'stroke' as const, stroke: 'white', strokeWidth: 4, strokeLinejoin: 'round' as const };

  return (
    <figure ref={box} className="mt-2.5">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" className="tabular h-auto" role="img" aria-label={`${title}. ${description}`}>
        <defs>
          <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--color-cyan-ink)" stopOpacity="0.18" />
            <stop offset="1" stopColor="var(--color-cyan-ink)" stopOpacity="0" />
          </linearGradient>
        </defs>
        {line && (
          <>
            <line x1="0" y1={y(line.value)} x2={W} y2={y(line.value)} stroke="#b26a00" strokeDasharray="6 6" strokeWidth="1.5" />
            <text x="6" y={y(line.value) - 8} {...halo} fontSize="12" fill="var(--color-amber-ink)" fontWeight="600">
              {line.label}
            </text>
          </>
        )}
        <path d={`${path} L${W} ${H} L0 ${H} Z`} fill={`url(#${fill})`} />
        <path d={path} fill="none" stroke="var(--color-cyan-ink)" strokeWidth="2.5" strokeLinejoin="round" />
        {markers.map((marker) => {
          const day = days[marker.index];
          if (!day) return null;
          const cx = x(marker.index);
          const cy = y(Number(day.balance));
          const red = marker.tone === 'red';
          return (
            <g key={`${marker.tone}-${marker.index}`}>
              <circle cx={cx} cy={cy} r="6" fill={red ? 'var(--color-red)' : 'var(--color-green)'} />
              <text
                x={Math.min(cx + 12, W - (red ? 150 : 130))}
                y={red ? Math.min(cy + 20, H - 4) : Math.max(cy - 4, 14)}
                {...halo}
                fontSize="12"
                fill={red ? 'var(--color-red-ink)' : 'var(--color-green-ink)'}
                fontWeight="600"
              >
                {marker.label}
              </text>
            </g>
          );
        })}
      </svg>
      <figcaption>
        <details className="mt-2 text-app-label text-slate">
          <summary className="cursor-pointer font-semibold text-cyan-ink">{sourcesLabel}</summary>
          {sources}
          <table className="sr-only">
            <caption>{title}</caption>
            <tbody>
              {days.map((day) => (
                <tr key={day.date}>
                  <th scope="row">{formatDate(day.date, locale)}</th>
                  <td>{formatInr(day.balance)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </figcaption>
    </figure>
  );
}
