// Sign-in inputs (design system §8, §10: PhoneField, OtpInput).

import { useEffect, useId, useRef, type ClipboardEvent, type KeyboardEvent } from 'react';

import { useI18n } from '../i18n/I18nProvider';
import { cx } from './core';

/** "+91 98220 41763", "919822041763" or "09822041763" -> "9822041763". */
export function phoneDigits(input: string): string {
  let digits = input.replace(/\D/g, '');
  if (digits.length > 10 && digits.startsWith('91')) digits = digits.slice(2);
  if (digits.length > 10 && digits.startsWith('0')) digits = digits.slice(1);
  return digits.slice(0, 10);
}

/** "9822041763" -> "98220 41763". */
export function formatPhone(digits: string): string {
  return digits.length > 5 ? `${digits.slice(0, 5)} ${digits.slice(5)}` : digits;
}

const FIELD =
  'flex h-14 items-center gap-3 rounded-input border-[1.5px] bg-white px-4 text-[17px] transition-[border-color,box-shadow] focus-within:shadow-[0_0_0_4px_rgb(0_112_192/0.12)]';

/**
 * PhoneField (§10): a fixed +91 prefix, the numeric keypad, and the number shown as "98220 41763". `onChange` gets
 * the 10 digits only.
 */
export function PhoneField({
  value,
  onChange,
  error,
  label,
  autoFocus,
  disabled,
}: {
  value: string;
  onChange: (digits: string) => void;
  error?: string | null;
  label?: string;
  autoFocus?: boolean;
  disabled?: boolean;
}) {
  const { t } = useI18n();
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-app-label font-medium text-slate">
        {label ?? t('dsMobileNumber')}
      </label>
      <div className={cx(FIELD, error ? 'border-red focus-within:border-red' : 'border-mist focus-within:border-cyan-ink')}>
        <span className="border-r border-mist pr-3 font-semibold" aria-hidden>
          +91
        </span>
        <input
          id={id}
          type="tel"
          inputMode="numeric"
          autoComplete="tel-national"
          autoFocus={autoFocus}
          disabled={disabled}
          value={formatPhone(value)}
          maxLength={14}
          onChange={(event) => onChange(phoneDigits(event.target.value))}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className="tabular min-w-0 flex-1 bg-transparent outline-none focus-visible:outline-none"
        />
      </div>
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-2 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
    </div>
  );
}

/**
 * OtpInput (§8, §10): six boxes. Typing moves to the next box, Backspace goes back, pasting (or the browser's SMS
 * autofill) fills them all, and arrow keys move between boxes. `error` turns the boxes red. `onComplete` fires
 * once every box has a digit.
 */
export function OtpInput({
  length = 6,
  value,
  onChange,
  onComplete,
  error,
  autoFocus,
  disabled,
  label,
}: {
  length?: number;
  value: string;
  onChange: (code: string) => void;
  onComplete?: (code: string) => void;
  error?: string | boolean | null;
  autoFocus?: boolean;
  disabled?: boolean;
  label?: string;
}) {
  const { t } = useI18n();
  const boxes = useRef<Array<HTMLInputElement | null>>([]);
  const errorId = useId();
  const digits = value.replace(/\D/g, '').slice(0, length).split('');

  useEffect(() => {
    // Focus once, on mount: re-running on every keystroke would fight the caret.
    if (autoFocus) boxes.current[Math.min(digits.length, length - 1)]?.focus();
  }, []);

  function commit(next: string) {
    const clean = next.replace(/\D/g, '').slice(0, length);
    onChange(clean);
    if (clean.length === length) onComplete?.(clean);
    boxes.current[Math.min(clean.length, length - 1)]?.focus();
  }

  function onInput(index: number, raw: string) {
    const typed = raw.replace(/\D/g, '');
    if (!typed) return;
    // One digit types into this box; several (SMS autofill, some keyboards) fill from here on.
    const next = [...digits];
    typed.split('').forEach((digit, offset) => {
      if (index + offset < length) next[index + offset] = digit;
    });
    commit(next.join(''));
  }

  function onKey(index: number, event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Backspace') {
      event.preventDefault();
      const next = [...digits];
      if (next[index]) {
        next.splice(index, 1);
        onChange(next.join(''));
        boxes.current[index]?.focus();
      } else if (index > 0) {
        next.splice(index - 1, 1);
        onChange(next.join(''));
        boxes.current[index - 1]?.focus();
      }
    } else if (event.key === 'ArrowLeft' && index > 0) {
      event.preventDefault();
      boxes.current[index - 1]?.focus();
    } else if (event.key === 'ArrowRight' && index < length - 1) {
      event.preventDefault();
      boxes.current[index + 1]?.focus();
    }
  }

  function onPaste(event: ClipboardEvent<HTMLInputElement>) {
    const pasted = event.clipboardData.getData('text').replace(/\D/g, '');
    if (!pasted) return;
    event.preventDefault();
    commit(pasted);
  }

  const hasError = !!error;
  return (
    <div>
      <div role="group" aria-label={label ?? t('otpTitle')} className="grid gap-2.5" style={{ gridTemplateColumns: `repeat(${length}, minmax(0, 1fr))` }}>
        {Array.from({ length }, (_, i) => (
          <input
            key={i}
            ref={(el) => {
              boxes.current[i] = el;
            }}
            value={digits[i] ?? ''}
            onChange={(event) => onInput(i, event.target.value)}
            onKeyDown={(event) => onKey(i, event)}
            onPaste={onPaste}
            onFocus={(event) => event.target.select()}
            inputMode="numeric"
            autoComplete={i === 0 ? 'one-time-code' : 'off'}
            maxLength={i === 0 ? length : 1}
            disabled={disabled}
            aria-label={t('dsOtpDigit', { n: i + 1, total: length })}
            aria-invalid={hasError || undefined}
            aria-describedby={typeof error === 'string' ? errorId : undefined}
            className={cx(
              'tabular h-[62px] w-full min-w-0 rounded-input border-[1.5px] bg-white text-center font-display text-[30px] font-bold wdth-80 outline-none transition-[border-color,box-shadow]',
              'focus:shadow-[0_0_0_4px_rgb(0_112_192/0.12)]',
              hasError ? 'border-red focus:border-red' : 'border-mist focus:border-cyan-ink',
            )}
          />
        ))}
      </div>
      {typeof error === 'string' && error && (
        <p id={errorId} role="alert" className="mt-3 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
    </div>
  );
}
