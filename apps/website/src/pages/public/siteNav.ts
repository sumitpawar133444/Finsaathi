// The public site's header links and footer columns (design system §5), shared by the landing page and the other
// public pages. `base` is "" on the landing page (in-page anchors) and "/" elsewhere.

import type { FooterColumn, SiteLink } from '../../ds';

type T = (key: string) => string;

export function siteLinks(t: T, base: '' | '/'): SiteLink[] {
  return [
    { href: `${base}#how`, label: t('lpNavHow') },
    { href: `${base}#family`, label: t('lpNavFamilies') },
    { href: `${base}#security`, label: t('lpNavSecurity') },
    { href: `${base}#business`, label: t('lpNavBusiness') },
    { href: `${base}#faq`, label: t('lpNavFaq') },
  ];
}

export function footerColumns(t: T, base: '' | '/'): FooterColumn[] {
  const at = (anchor: string) => `${base}#${anchor}`;
  return [
    {
      title: t('lpColProduct'),
      links: [
        { href: at('how'), label: t('lpNavHow') },
        { href: at('family'), label: t('lpFFamily') },
        { href: at('security'), label: t('lpNavSecurity') },
        { href: at('get'), label: t('lpFDownload') },
      ],
    },
    {
      title: t('lpColBusiness'),
      links: [
        { href: at('business'), label: t('lpBiz1Title') },
        { href: at('business'), label: t('lpBiz2Title') },
        { href: at('business'), label: t('lpBiz3Title') },
        { href: at('contact'), label: t('lpFSales') },
      ],
    },
    {
      title: t('lpColHelp'),
      links: [
        { href: at('faq'), label: t('lpNavFaq') },
        { href: at('contact'), label: t('lpFPerson') },
        { href: at('contact'), label: t('lpFFraud') },
        { href: at('contact'), label: t('lpFGrievance') },
      ],
    },
    {
      title: t('lpColLegal'),
      links: [
        { href: '/privacy', label: t('lpFPrivacy') },
        { href: at('contact'), label: t('lpFTerms') },
        { href: at('contact'), label: t('lpFConsent') },
        { href: at('contact'), label: t('lpFDisclosure') },
      ],
    },
  ];
}
