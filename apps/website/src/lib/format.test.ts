import { describe, expect, it } from 'vitest';

import { firstName, formatDate, formatDateTime, formatInr, formatPct, formatShare, linkify } from './format';

describe('formatInr', () => {
  it('groups the Indian way without touching the value', () => {
    expect(formatInr('160000.00')).toBe('₹1,60,000');
    expect(formatInr('4400.00')).toBe('₹4,400');
    expect(formatInr('24997.00')).toBe('₹24,997');
    expect(formatInr('12345678.50')).toBe('₹1,23,45,678.50');
    expect(formatInr('999')).toBe('₹999');
    expect(formatInr('0')).toBe('₹0');
    expect(formatInr('-1500.5')).toBe('-₹1,500.50');
  });

  it('leaves anything that is not a decimal string alone', () => {
    expect(formatInr('₹1.3 lakh')).toBe('₹1.3 lakh');
    expect(formatInr(null)).toBe('');
    expect(formatInr(undefined)).toBe('');
  });
});

describe('percentages', () => {
  it('adds a sign to rates already in percent', () => {
    expect(formatPct('8.55')).toBe('8.55%');
    expect(formatPct(null)).toBe('');
  });

  it('shows a fraction in percent by moving the decimal point in the text', () => {
    expect(formatShare('0.337')).toBe('33.7%');
    expect(formatShare('0.300')).toBe('30%');
    expect(formatShare('0.05')).toBe('5%');
    expect(formatShare('0.001')).toBe('0.1%');
    expect(formatShare('1')).toBe('100%');
    expect(formatShare('1.25')).toBe('125%');
    expect(formatShare('-0.0799')).toBe('-7.99%');
    expect(formatShare('-0.00')).toBe('0%');
    expect(formatShare('n/a')).toBe('n/a');
  });
});

describe('dates', () => {
  it('shows calendar dates without a timezone shift', () => {
    expect(formatDate('2026-12-14')).toBe('14 Dec 2026');
  });

  it('shows instants in India time', () => {
    // 20:40 UTC on 8 Dec is 2:10 AM on 9 Dec in India.
    expect(formatDate('2026-12-08T20:40:00Z')).toBe('9 Dec 2026');
    expect(formatDateTime('2026-12-08T20:40:00Z')).toMatch(/9 Dec 2026.*2:10/);
  });

  it('keeps Latin digits in Hindi and Marathi, like the amounts', () => {
    expect(formatDate('2026-12-14', 'mr')).toMatch(/14/);
    expect(formatDate('2026-12-14', 'hi')).toMatch(/2026/);
  });
});

describe('text helpers', () => {
  it('finds links in server text', () => {
    const parts = linkify('Ready to file on https://bimabharosa.irdai.gov.in/: you submit it there.');
    expect(parts.map((part) => part.href).filter(Boolean)).toEqual(['https://bimabharosa.irdai.gov.in/']);
    expect(parts.map((part) => part.text).join('')).toBe('Ready to file on https://bimabharosa.irdai.gov.in/: you submit it there.');
  });

  it('takes a first name', () => {
    expect(firstName('Rahul Deshmukh')).toBe('Rahul');
    expect(firstName('')).toBe('');
  });
});
