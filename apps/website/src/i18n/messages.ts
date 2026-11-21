// Strings: the mobile app's ARB files (apps/mobile/lib/l10n) are the shared base, so both apps say the same thing
// in English, Hindi and Marathi; web_*.json adds the website's own strings and rewords phone-only ones.
// English ships with the page; Hindi and Marathi are separate chunks, loaded when chosen (design system §11 budget).

import arbEn from '../../../mobile/lib/l10n/app_en.arb?raw';
import type { Locale } from '../lib/format';
import webEn from './web_en.json';

export type Messages = Record<string, string>;
export type Params = Record<string, string | number>;

export const LOCALES: Locale[] = ['en', 'hi', 'mr'];

function fromArb(raw: string): Messages {
  const parsed = JSON.parse(raw) as Record<string, unknown>;
  const messages: Messages = {};
  for (const [key, value] of Object.entries(parsed)) {
    if (!key.startsWith('@') && typeof value === 'string') messages[key] = value;
  }
  return messages;
}

const MESSAGES: Partial<Record<Locale, Messages>> = { en: { ...fromArb(arbEn), ...webEn } };

const LOADERS: Record<Exclude<Locale, 'en'>, () => Promise<{ arb: string; web: Messages }>> = {
  hi: () => import('./locale_hi'),
  mr: () => import('./locale_mr'),
};

export function hasMessages(locale: Locale): boolean {
  return MESSAGES[locale] !== undefined;
}

/** Fetches a language's strings once; until then `translate` falls back to English. */
export async function loadMessages(locale: Locale): Promise<void> {
  if (locale === 'en' || MESSAGES[locale]) return;
  const { arb, web } = await LOADERS[locale]();
  MESSAGES[locale] = { ...fromArb(arb), ...web };
}

function closingBrace(text: string, open: number): number {
  let depth = 0;
  for (let i = open; i < text.length; i += 1) {
    if (text[i] === '{') depth += 1;
    else if (text[i] === '}') {
      depth -= 1;
      if (depth === 0) return i;
    }
  }
  return text.length - 1;
}

function argument(inner: string, params: Params, locale: Locale): string {
  const first = inner.indexOf(',');
  if (first < 0) {
    const value = params[inner.trim()];
    return value === undefined ? `{${inner}}` : String(value);
  }
  const name = inner.slice(0, first).trim();
  const rest = inner.slice(first + 1);
  const second = rest.indexOf(',');
  const kind = rest.slice(0, second).trim();
  const body = rest.slice(second + 1);
  const options = new Map<string, string>();
  let i = 0;
  while (i < body.length) {
    const open = body.indexOf('{', i);
    if (open < 0) break;
    const close = closingBrace(body, open);
    options.set(body.slice(i, open).trim(), body.slice(open + 1, close));
    i = close + 1;
  }
  const value = params[name];
  let chosen: string | undefined;
  if (kind === 'plural') {
    const count = Number(value);
    chosen =
      options.get(`=${count}`) ?? options.get(new Intl.PluralRules(locale).select(count)) ?? options.get('other');
    chosen = chosen?.replace(/#/g, String(count));
  } else {
    chosen = options.get(String(value)) ?? options.get('other');
  }
  return format(chosen ?? '', params, locale);
}

/** A small ICU MessageFormat subset: `{name}`, `{n, plural, =0{…} one{…} other{…}}` and `{x, select, …}`. */
export function format(template: string, params: Params = {}, locale: Locale = 'en'): string {
  let out = '';
  let i = 0;
  while (i < template.length) {
    if (template[i] === '{') {
      const close = closingBrace(template, i);
      out += argument(template.slice(i + 1, close), params, locale);
      i = close + 1;
    } else {
      out += template[i];
      i += 1;
    }
  }
  return out;
}

export function translate(locale: Locale, key: string, params?: Params): string {
  const template = MESSAGES[locale]?.[key] ?? MESSAGES.en?.[key];
  if (template === undefined) {
    if (import.meta.env.DEV) console.warn(`Missing string: ${key}`);
    return key;
  }
  return format(template, params, locale);
}
