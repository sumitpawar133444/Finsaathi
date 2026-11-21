import { Outlet } from 'react-router';

import { SiteFooter, SiteHeader } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { footerColumns, siteLinks } from '../../pages/public/siteNav';

/** Public pages other than the landing page (privacy, not found): the site header, solid, and the site footer. */
export function PublicLayout() {
  const { t } = useI18n();
  return (
    <div className="site-theme flex min-h-screen flex-col bg-site-bg text-site-text">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80] focus:rounded-lg focus:bg-white focus:p-3 focus:text-ink"
      >
        {t('skipToContent')}
      </a>
      <SiteHeader links={siteLinks(t, '/')} ctaHref="/#get" overHero={false} />
      <main id="main" className="flex-1 pt-[calc(72px+env(safe-area-inset-top))]">
        <Outlet />
      </main>
      <SiteFooter description={t('lpFooterDesc')} columns={footerColumns(t, '/')} legal={[t('lpLegal1'), t('lpLegal2')]} />
    </div>
  );
}
