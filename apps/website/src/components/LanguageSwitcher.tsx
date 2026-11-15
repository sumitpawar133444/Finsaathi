import { Languages } from 'lucide-react';

import { useI18n } from '../i18n/I18nProvider';
import type { Locale } from '../lib/format';
import { cn } from './ui';

const NAMES: Record<Locale, string> = { en: 'English', hi: 'हिन्दी', mr: 'मराठी' };

export function LanguageSwitcher({
  className,
  onChange,
  dark,
}: {
  className?: string;
  onChange?: (locale: Locale) => void;
  dark?: boolean;
}) {
  const { locale, setLocale, t } = useI18n();
  return (
    <label className={cn('relative inline-flex items-center', className)}>
      <span className="sr-only">{t('settingsLanguage')}</span>
      <Languages className={cn('pointer-events-none absolute left-2.5 size-4', dark ? 'text-white/80' : 'text-muted')} aria-hidden />
      <select
        value={locale}
        onChange={(event) => {
          const next = event.target.value as Locale;
          setLocale(next);
          onChange?.(next);
        }}
        className={cn(
          'min-h-9 appearance-none rounded-full py-1.5 pr-3 pl-8 text-sm font-semibold focus:outline-none',
          dark ? 'bg-white/10 text-white ring-1 ring-white/20 [&>option]:text-navy' : 'bg-card text-navy',
        )}
      >
        {(Object.keys(NAMES) as Locale[]).map((code) => (
          <option key={code} value={code} lang={code}>
            {NAMES[code]}
          </option>
        ))}
      </select>
    </label>
  );
}
