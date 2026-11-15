// Display formatting. Amounts arrive as decimal strings ("160000.00") and are only regrouped, never computed on
// (AGENTS rule 1): the website shows the server's numbers exactly.

export type Locale = 'en' | 'hi' | 'mr';

const INTL_LOCALE: Record<Locale, string> = {
  en: 'en-IN',
  hi: 'hi-IN-u-nu-latn',
  mr: 'mr-IN-u-nu-latn',
};

export const IST = 'Asia/Kolkata';

/** "160000.00" -> "₹1,60,000"; "1234.50" -> "₹1,234.50". Anything that is not a decimal string comes back as is. */
export function formatInr(amount: string | number | null | undefined): string {
  if (amount === null || amount === undefined || amount === '') return '';
  const text = String(amount).trim();
  const match = /^(-)?(\d+)(?:\.(\d+))?$/.exec(text);
  if (!match) return text;
  const [, sign = '', whole, fraction = ''] = match;
  const digits = whole.replace(/^0+(?=\d)/, '');
  const grouped =
    digits.length <= 3
      ? digits
      : `${digits.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ',')},${digits.slice(-3)}`;
  const paise = /^0*$/.test(fraction) ? '' : `.${fraction.padEnd(2, '0').slice(0, 2)}`;
  return `${sign}₹${grouped}${paise}`;
}

function intl(locale: Locale): string {
  return INTL_LOCALE[locale] ?? INTL_LOCALE.en;
}

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

/** "2026-12-14" (a calendar date) or an ISO instant -> "14 Dec 2026" in India time. */
export function formatDate(value: string | null | undefined, locale: Locale = 'en'): string {
  if (!value) return '';
  if (DATE_ONLY.test(value)) {
    return new Intl.DateTimeFormat(intl(locale), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(
      new Date(`${value}T00:00:00Z`),
    );
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(intl(locale), { day: 'numeric', month: 'short', year: 'numeric', timeZone: IST }).format(date);
}

/** An ISO instant -> "9 Dec 2026, 2:10 am" in India time. */
export function formatDateTime(value: string | null | undefined, locale: Locale = 'en'): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(intl(locale), {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: IST,
  }).format(date);
}

export function formatTime(value: string | null | undefined, locale: Locale = 'en'): string {
  if (!value) return '';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(intl(locale), { hour: 'numeric', minute: '2-digit', timeZone: IST }).format(date);
}

export function formatKb(bytes: number | null | undefined): string {
  if (!bytes) return '0';
  return String(Math.max(1, Math.round(bytes / 1024)));
}

/** "Rahul Deshmukh" -> "Rahul". */
export function firstName(name: string | null | undefined): string {
  return (name ?? '').trim().split(/\s+/)[0] ?? '';
}

/** Splits text into plain strings and http(s) links, so server text like "Ready to file on https://..." links up. */
export function linkify(text: string): Array<{ text: string; href?: string }> {
  const parts: Array<{ text: string; href?: string }> = [];
  const pattern = /https?:\/\/[^\s)]+[^\s).,;:]/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    const at = match.index ?? 0;
    if (at > last) parts.push({ text: text.slice(last, at) });
    parts.push({ text: match[0], href: match[0] });
    last = at + match[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last) });
  return parts;
}
