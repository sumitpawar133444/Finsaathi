import { describe, expect, it } from 'vitest';

import { format, hasMessages, loadMessages, translate } from './messages';
import webEn from './web_en.json';
import webHi from './web_hi.json';
import webMr from './web_mr.json';

const WEB_MESSAGES: Record<'en' | 'hi' | 'mr', Record<string, string>> = { en: webEn, hi: webHi, mr: webMr };

function placeholders(template: string): string[] {
  return [...template.matchAll(/\{(\w+)\s*[,}]/g)].map((match) => match[1]).sort();
}

describe('format', () => {
  it('fills placeholders and plurals', () => {
    expect(format('Namaste, {name}', { name: 'Rahul' })).toBe('Namaste, Rahul');
    const records = '{count, plural, =0{No records held} =1{1 record held} other{{count} records held}}';
    expect(format(records, { count: 0 })).toBe('No records held');
    expect(format(records, { count: 1 })).toBe('1 record held');
    expect(format(records, { count: 500 })).toBe('500 records held');
    expect(format('{n, plural, one{# item} other{# items}}', { n: 3 })).toBe('3 items');
  });

  it('falls back to English, then to the key', () => {
    expect(translate('hi', 'noSuchKey')).toBe('noSuchKey');
    expect(translate('mr', 'greeting', { name: 'Rahul' })).toContain('Rahul');
  });

  it('loads Hindi and Marathi on demand', async () => {
    await loadMessages('hi');
    expect(hasMessages('hi')).toBe(true);
    expect(translate('hi', 'lpHeroLine2')).toBe('साथी को बताइए।');
  });
});

describe('dictionaries', () => {
  const english = WEB_MESSAGES.en;

  it.each(['hi', 'mr'] as const)('the website is fully translated into %s, with the same placeholders', (locale) => {
    const other = WEB_MESSAGES[locale];
    expect(Object.keys(other).sort()).toEqual(Object.keys(english).sort());
    for (const [key, text] of Object.entries(english)) {
      expect(placeholders(other[key]), key).toEqual(placeholders(text));
    }
  });

  it('every string the code asks for exists', () => {
    const sources = import.meta.glob('../**/*.tsx', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
    const used = new Set<string>();
    for (const [file, code] of Object.entries(sources)) {
      if (file.includes('.test.')) continue;
      for (const match of code.matchAll(/\bt\(\s*'([A-Za-z0-9_]+)'/g)) used.add(match[1]);
    }
    expect(used.size).toBeGreaterThan(200);
    const missing = [...used].filter((key) => translate('en', key) === key);
    expect(missing).toEqual([]);
  });
});
