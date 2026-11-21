// Public website building blocks (design system §5, §6, §10: SiteHeader, MobileMenu, TrustStrip, ChapterCard, FAQ,
// LanguageToggle).

import { ChevronDown, Menu, X, type LucideIcon } from 'lucide-react';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { Link } from 'react-router';

import { useI18n } from '../i18n/I18nProvider';
import type { Locale } from '../lib/format';
import { cx, dsButton, DsLogo, ic, useFocusTrap, useScrollLock } from './core';

export interface SiteLink {
  href: string;
  label: string;
}

/** The logo as a link home: an in-page anchor ("#top") or a route. */
function HomeLink({
  href,
  onClick,
  tone,
}: {
  href: string;
  onClick?: () => void;
  tone: 'onDark' | 'onLight' | 'onSite';
}) {
  const { t } = useI18n();
  return href.startsWith('#') ? (
    <a href={href} onClick={onClick} className="shrink-0">
      <DsLogo tone={tone} />{' '}
      <span className="sr-only">({t('navHome')})</span>
    </a>
  ) : (
    <Link to={href} onClick={onClick} className="shrink-0">
      <DsLogo tone={tone} />{' '}
      <span className="sr-only">({t('navHome')})</span>
    </Link>
  );
}

// --- SiteHeader -------------------------------------------------------------------------------------------------

/**
 * SiteHeader (§5, §10): fixed and 72px tall. Over the night hero it is transparent with white text; after 24px of
 * scroll it turns surface at 88% with a 14px blur and a hairline (250ms). At ≤900px the links collapse into the
 * menu button, which opens MobileMenu.
 */
export function SiteHeader({
  links,
  onLogin,
  loginHref = '/login',
  ctaHref,
  ctaLabel,
  overHero = true,
  homeHref = '/',
}: {
  links: SiteLink[];
  onLogin?: () => void;
  loginHref?: string;
  ctaHref: string;
  ctaLabel?: string;
  /** False on pages without a night hero: the header starts solid. */
  overHero?: boolean;
  /** Where the logo goes: "#top" on the landing page itself, "/" elsewhere. */
  homeHref?: string;
}) {
  const { t } = useI18n();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const menuButton = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const solid = scrolled || !overHero;
  const cta = ctaLabel ?? t('dsGetTheApp');
  const login = onLogin ? (
    <button type="button" onClick={onLogin} className="touch text-[15px] font-semibold">
      {t('dsLogIn')}
    </button>
  ) : (
    <Link to={loginHref} className="touch inline-flex items-center text-[15px] font-semibold">
      {t('dsLogIn')}
    </Link>
  );

  return (
    <>
      <header
        className={cx(
          'fixed inset-x-0 top-0 z-50 pt-[env(safe-area-inset-top)] transition-[background-color,color,box-shadow] duration-[250ms]',
          solid
            ? 'bg-site-surface/88 text-site-text shadow-[0_1px_0_var(--color-site-line)] backdrop-blur-[14px]'
            : 'bg-transparent text-white',
        )}
      >
        <div className="site-container flex h-[72px] items-center gap-9 max-tight:gap-6">
          <HomeLink href={homeHref} tone={solid ? 'onSite' : 'onDark'} />
          
          <nav aria-label={t('navMain')} className="flex gap-7 text-nav font-[550] max-tight:gap-5 max-tight:text-[14.5px] max-menu:hidden">
            {links.map((link) => (
              <a key={link.href} href={link.href} className="opacity-85 hover:opacity-100">
                {link.label}
              </a>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-3.5 max-menu:hidden">
            {login}
            <a href={ctaHref} className={dsButton('cyan', 'sm')}>
              {cta}
            </a>
          </div>
          <button
            ref={menuButton}
            type="button"
            className="ml-auto hidden size-11 place-items-center rounded-tile max-menu:grid"
            aria-label={t('dsOpenMenu')}
            aria-expanded={open}
            aria-controls="site-menu"
            onClick={() => setOpen(true)}
          >
            <Menu {...ic} size={24} />
          </button>
        </div>
      </header>
      <MobileMenu
        open={open}
        onClose={() => setOpen(false)}
        homeHref={homeHref}
        links={links}
        primary={{ href: ctaHref, label: cta }}
        secondary={onLogin ? { onClick: onLogin, label: t('dsLogIn') } : { href: loginHref, label: t('dsLogIn') }}
      />
    </>
  );
}

// --- MobileMenu -------------------------------------------------------------------------------------------------

/**
 * MobileMenu (§5, §10): a full-screen night sheet with large display-font links and two buttons at the bottom. It
 * traps focus, closes on Esc, on a link tap and with the close button, and locks page scroll while open.
 */
export function MobileMenu({
  open,
  onClose,
  links,
  primary,
  secondary,
  homeHref = '/',
}: {
  open: boolean;
  onClose: () => void;
  links: SiteLink[];
  primary?: { href: string; label: string };
  secondary?: { href?: string; onClick?: () => void; label: string };
  homeHref?: string;
}) {
  const { t } = useI18n();
  const sheet = useRef<HTMLDivElement>(null);
  useFocusTrap(sheet, open);
  useScrollLock(open);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && onClose();
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div
      ref={sheet}
      id="site-menu"
      role="dialog"
      aria-modal="true"
      aria-label={t('menu')}
      className="fixed inset-0 z-[60] flex flex-col bg-night px-6 pt-[calc(env(safe-area-inset-top)+16px)] pb-[calc(env(safe-area-inset-bottom)+24px)] text-white"
    >
      <div className="flex h-14 items-center justify-between">
        <HomeLink href={homeHref} onClick={onClose} tone="onDark" />
        <button
          type="button"
          data-autofocus
          onClick={onClose}
          className="grid size-11 place-items-center rounded-tile"
          aria-label={t('close')}
        >
          <X {...ic} size={24} />
        </button>
      </div>
      <nav aria-label={t('navMain')} className="mt-7 flex flex-col">
        {links.map((link) => (
          <a
            key={link.href}
            href={link.href}
            onClick={onClose}
            className="border-b border-[#16294f] py-3 font-display text-[34px] font-[650] wdth-86"
          >
            {link.label}
          </a>
        ))}
      </nav>
      <div className="mt-auto grid gap-3">
        {primary && (
          <a href={primary.href} onClick={onClose} className={dsButton('cyan', 'md', 'w-full')}>
            {primary.label}
          </a>
        )}
        {secondary &&
          (secondary.href ? (
            <Link to={secondary.href} onClick={onClose} className={dsButton('ghostNight', 'md', 'w-full')}>
              {secondary.label}
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => {
                onClose();
                secondary.onClick?.();
              }}
              className={dsButton('ghostNight', 'md', 'w-full')}
            >
              {secondary.label}
            </button>
          ))}
      </div>
    </div>
  );
}

// --- TrustStrip -------------------------------------------------------------------------------------------------

/** TrustStrip (§6, §10): four short promises with cyan icons, on night. 4 columns → 2 (≤900) → 1 (≤560). */
export function TrustStrip({ items }: { items: Array<{ icon: LucideIcon; text: ReactNode }> }) {
  return (
    <div className="border-t border-[#142a55]">
      <ul className="site-container grid grid-cols-4 max-menu:grid-cols-2 max-narrow:grid-cols-1">
        {items.map(({ icon: Icon, text }, i) => (
          <li
            key={i}
            className="flex items-start gap-3 pt-[26px] pr-[22px] pb-[30px] text-[14.5px] leading-[1.45] text-on-night-body max-narrow:border-b max-narrow:border-[#142a55] max-narrow:py-[18px]"
          >
            <Icon {...ic} className="mt-px shrink-0 text-cyan" />
            <span>{text}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

// --- ChapterCard ------------------------------------------------------------------------------------------------

export interface Fact {
  value: string;
  label: ReactNode;
  source: ReactNode;
}

/** FactCard: the big number, what it means, and its source underneath (every statistic shows its source). */
export function FactCard({ fact }: { fact: Fact }) {
  return (
    <div className="rounded-2xl border border-site-line bg-site-surface p-[18px]">
      <b className="tabular mb-1.5 block font-display text-[44px] leading-none font-bold wdth-80">{fact.value}</b>
      <span className="text-[14.5px] leading-[1.45]">{fact.label}</span>
      <small className="mt-2 block text-xs text-site-muted">{fact.source}</small>
    </div>
  );
}

/** ChapterCard (§6, §10): "1. Before" + title + paragraph + FactCard. Place inside <Chapters>. */
export function ChapterCard({
  index,
  kicker,
  title,
  body,
  fact,
}: {
  index: number;
  kicker?: ReactNode;
  title: ReactNode;
  body: ReactNode;
  fact: Fact;
}) {
  return (
    <li className="pt-7 pr-7 [&+&]:border-l [&+&]:border-site-line [&+&]:pl-7 max-menu:border-t max-menu:border-site-line max-menu:px-0 max-menu:pt-[26px] max-menu:pb-[30px] max-menu:[&+&]:border-l-0 max-menu:[&+&]:pl-0 max-menu:first:border-t-0">
      <span className="font-display text-xl font-bold text-site-muted wdth-80">
        {index}.{kicker && <> {kicker}</>}
      </span>
      <h3 className="mt-1.5 mb-2.5 font-display text-[30px] leading-[1.05] font-[650] wdth-86">{title}</h3>
      <p className="mb-[22px] text-base leading-[1.55] text-site-muted">{body}</p>
      <FactCard fact={fact} />
    </li>
  );
}

/** The three chapters under a 2px rule; numbered because they are a sequence. */
export function Chapters({ children }: { children: ReactNode }) {
  return <ol className="mt-16 grid grid-cols-3 border-t-2 border-site-text max-menu:grid-cols-1">{children}</ol>;
}

// --- FAQ --------------------------------------------------------------------------------------------------------

/** FAQ (§6, §10): native disclosure elements, the first one open, a chevron that turns when open. */
export function FAQ({ items }: { items: Array<{ question: ReactNode; answer: ReactNode }> }) {
  return (
    <div className="mt-12 max-w-[860px]">
      {items.map((item, i) => (
        <details key={i} open={i === 0} className="group border-t border-site-line last:border-b">
          <summary className="flex cursor-pointer list-none items-center justify-between gap-4 py-6 text-[19px] font-semibold max-narrow:text-[17px] [&::-webkit-details-marker]:hidden">
            {item.question}
            <ChevronDown {...ic} className="shrink-0 transition-transform duration-[250ms] group-open:rotate-180" />
          </summary>
          <p className="mb-6 max-w-[70ch] text-[16.5px] leading-[1.65] text-site-muted">{item.answer}</p>
        </details>
      ))}
    </div>
  );
}

// --- SiteFooter -------------------------------------------------------------------------------------------------

export interface FooterColumn {
  title: string;
  links: Array<{ href: string; label: string }>;
}

/**
 * The site footer (§5): logo, one-line description, the language toggle, four link columns and the legal line.
 * Route links ("/privacy") stay in the app; anchors ("#faq", "/#faq") and mailto are plain links, so the browser
 * scrolls to the section.
 */
export function SiteFooter({
  id,
  description,
  columns,
  legal,
  homeHref = '/',
}: {
  id?: string;
  description: ReactNode;
  columns: FooterColumn[];
  legal: ReactNode[];
  homeHref?: string;
}) {
  const { locale, setLocale } = useI18n();
  return (
    <footer id={id} className="border-t border-site-line bg-site-surface pt-16 pb-10 text-[14.5px] text-site-text">
      <div className="site-container">
        <div className="grid grid-cols-[1.4fr_repeat(4,1fr)] gap-8 max-menu:grid-cols-2">
          <div className="max-menu:col-span-full">
            <HomeLink href={homeHref} tone="onSite" />
            <p className="mt-4 max-w-[32ch] leading-[1.55] text-site-muted">{description}</p>
            <div className="mt-[18px]">
              <LanguageToggle value={locale} onChange={setLocale} />
            </div>
          </div>
          {columns.map((column) => (
            <nav key={column.title} aria-label={column.title}>
              <h2 className="mb-3.5 text-sm font-bold">{column.title}</h2>
              <ul className="grid gap-2.5">
                {column.links.map((link) => (
                  <li key={link.label}>
                    {link.href.startsWith('/') && !link.href.includes('#') ? (
                      <Link to={link.href} className="text-site-muted hover:text-site-text">
                        {link.label}
                      </Link>
                    ) : (
                      <a href={link.href} className="text-site-muted hover:text-site-text">
                        {link.label}
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>
        <div className="mt-12 flex flex-wrap justify-between gap-5 border-t border-site-line pt-[22px] text-[13.5px] text-site-muted">
          {legal.map((line, i) => (
            <span key={i}>{line}</span>
          ))}
        </div>
      </div>
    </footer>
  );
}

// --- LanguageToggle ---------------------------------------------------------------------------------------------

const LANGUAGES: Array<{ code: Locale; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिंदी' },
  { code: 'mr', label: 'मराठी' },
];

/** LanguageToggle (§5, §10): a pill group with aria-pressed and native-script labels in their own `lang`. */
export function LanguageToggle({ value, onChange }: { value: Locale; onChange: (locale: Locale) => void }) {
  const { t, locale } = useI18n();
  return (
    <div role="group" aria-label={t('settingsLanguage')} className="inline-flex gap-1 rounded-full bg-site-soft p-1">
      {LANGUAGES.map((language) => (
        <button
          key={language.code}
          type="button"
          lang={language.code}
          aria-pressed={value === language.code}
          onClick={() => onChange(language.code)}
          className={cx(
            'rounded-full px-3 py-[7px] text-[13px] font-semibold',
            // On an English page, two words of Devanagari don't justify the 430 kB Devanagari font: use the phone's.
            locale === 'en' && language.code !== 'en' && 'font-[system-ui,sans-serif]',
            value === language.code ? 'bg-site-surface text-site-text shadow-[0_1px_2px_rgb(0_0_0/0.08)]' : 'text-site-muted',
          )}
        >
          {language.label}
        </button>
      ))}
    </div>
  );
}
