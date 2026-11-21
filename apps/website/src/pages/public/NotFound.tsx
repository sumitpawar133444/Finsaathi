import { Compass } from 'lucide-react';

import { LinkButton, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';

export function NotFound() {
  const { t } = useI18n();
  useTitle(t('notFoundTitle'));
  return (
    <div className="grid min-h-[60vh] place-items-center px-4 text-center">
      <div>
        <Compass className="mx-auto size-10 text-cyan-dark" aria-hidden />
        <h1 className="mt-4 text-2xl font-bold">{t('notFoundTitle')}</h1>
        <p className="mt-2 text-muted">{t('notFoundBody')}</p>
        <LinkButton to="/" className="mt-6">
          {t('goHome')}
        </LinkButton>
      </div>
    </div>
  );
}
