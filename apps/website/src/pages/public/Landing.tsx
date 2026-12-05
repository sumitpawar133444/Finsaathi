// The public landing page (docs/Design/saathi-landing.html; design system §5–§7). Copy is final and lives in the
// dictionaries (lp* keys) in English, Hindi and Marathi.

import {
  Building,
  Check,
  FileText,
  Hand,
  Heart,
  Key,
  Landmark,
  Lock,
  Play,
  Receipt,
  Scale,
  Smartphone,
  Stethoscope,
  TrendingUp,
  Users,
  type LucideIcon,
} from 'lucide-react';
import { useState, type ReactNode } from 'react';
import { Link } from 'react-router';

import { retryWhileUnavailable } from '../../api/client';
import { api } from '../../api/endpoints';
import { demoFailureText, useDemoAvailable, useDemoSignIn } from '../../components/demo';
import {
  ChapterCard,
  Chapters,
  cx,
  DsButton,
  dsButton,
  FAQ,
  HeroDemoPhone,
  ic,
  ProofLedger,
  ScrollStory,
  SiteFooter,
  SiteHeader,
  Toggle,
  TrustStrip,
  type HeroScript,
} from '../../ds';
import { useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';
import { EmiScreen, MoneyBackScreen, PlanScreen, ReadinessScreen } from './landing/StoryScreens';
import { footerColumns, siteLinks } from './siteNav';

const rise = 'motion-safe:animate-hero-rise';

function SectionHead({ id, title, intro, light }: { id: string; title: ReactNode; intro: ReactNode; light?: boolean }) {
  return (
    <div className="max-w-[760px]">
      <h2 id={id} className="mb-5 font-display text-section font-bold">
        {title}
      </h2>
      <p className={cx('m-0 max-w-[58ch] text-intro', light ? 'text-on-night-body' : 'text-site-muted')}>{intro}</p>
    </div>
  );
}

function PointList({ items, tile }: { items: Array<{ icon: LucideIcon; title: string; body: string }>; tile: string }) {
  return (
    <ul className="mt-7 grid gap-[18px]">
      {items.map(({ icon: Icon, title, body }) => (
        <li key={title} className="grid grid-cols-[40px_1fr] gap-3.5 text-[16.5px] leading-[1.5]">
          <span className={cx('grid size-10 place-items-center rounded-tile text-cyan-ink', tile)} aria-hidden>
            <Icon {...ic} />
          </span>
          <div>
            <b className="mb-0.5 block text-[17px]">{title}</b>
            <span className="text-site-muted">{body}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}

/** "Try the demo": signs in to a fresh synthetic family (POST /demo/start) and opens the web app. */
function TryDemo() {
  const { t, locale } = useI18n();
  const signIn = useDemoSignIn();
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    if (starting) return;
    setStarting(true);
    setError(null);
    try {
      signIn(await retryWhileUnavailable(() => api.startDemo(locale)));
    } catch (failure) {
      setError(demoFailureText(failure, t));
      setStarting(false);
    }
  }

  return (
    <div className={cx('mb-7', rise)}>
      <DsButton
        variant="cyan"
        icon={<Play {...ic} />}
        className="max-menu:w-full"
        onClick={() => void start()}
        disabled={starting}
        aria-busy={starting}
        aria-describedby="try-demo-note"
      >
        {starting ? t('webDemoStarting') : t('webDemoTry')}
      </DsButton>
      <p id="try-demo-note" className="mt-2.5 max-w-[46ch] text-sm text-on-night-body">
        {t('webDemoTryNote')}
      </p>
      {error && (
        <p role="alert" className="mt-3 max-w-[46ch] rounded-tile bg-red-wash px-4 py-3 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
    </div>
  );
}

export function Landing() {
  const { t } = useI18n();
  useTitle(t('lpPageTitle'), { exact: true });
  const [consents, setConsents] = useState({ savings: true, policy: true, funds: false });
  const demoOn = useDemoAvailable();

  const links = siteLinks(t, '');

  const script: HeroScript = {
    who: [t('lpDemoMe'), t('lpDemoForBaba')],
    phrase: t('lpDemoPhrase'),
    checks: [t('lpDemoCheck1'), t('lpDemoCheck2'), t('lpDemoCheck3')],
    title: t('lpDemoTitle'),
    lines: [
      { label: t('lpLineEstimate'), value: '₹1,60,000', source: 1 },
      { label: t('lpLineCashless'), value: '− ₹1,10,000', source: 2, covered: true },
      { label: t('lpLinePayNow'), value: '− ₹20,000', source: 3 },
    ],
    total: { label: t('lpRealGap'), from: 160000, to: 30000 },
    recommendation: { title: t('lpRecTitle'), body: t('lpRecBody') },
    approveLabel: t('lpApprovePlan'),
  };

  const sourceIcon = (Icon: LucideIcon) => <Icon {...ic} className="shrink-0 text-cyan-ink" />;

  return (
    <div id="top" className="site-theme bg-site-bg text-site-text">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80] focus:rounded-lg focus:bg-white focus:p-3 focus:text-ink"
      >
        {t('skipToContent')}
      </a>
      <SiteHeader links={links} ctaHref="#get" homeHref="#top" />

      <main id="main">
        {/* 1. Hero */}
        <section
          aria-labelledby="hero-h"
          className="relative overflow-hidden bg-night pt-[calc(72px+env(safe-area-inset-top)+56px)] text-white max-menu:pt-[calc(72px+env(safe-area-inset-top)+28px)]"
        >
          <div
            aria-hidden
            className="pointer-events-none absolute -top-[180px] -right-[260px] size-[900px] rounded-full bg-[radial-gradient(closest-side,rgb(0_184_240/0.16),rgb(0_184_240/0))]"
          />
          <div className="site-container relative grid grid-cols-[1.08fr_0.92fr] items-center gap-10 max-menu:grid-cols-1 max-menu:gap-12">
            <div>
              <h1 id="hero-h" className="mb-[26px] font-display text-hero font-bold">
                <span className={cx('block', rise, 'motion-safe:[animation-delay:120ms]')}>{t('lpHeroLine1')}</span>
                <span className={cx('block', rise, 'motion-safe:[animation-delay:220ms]')}>{t('lpHeroLine2')}</span>
              </h1>
              <p
                className={cx(
                  'mb-[34px] max-w-[34ch] text-[clamp(18px,1.6vw,21px)] leading-[1.5] text-on-night-body',
                  rise,
                  'motion-safe:[animation-delay:340ms]',
                )}
              >
                <strong className="font-semibold text-white">{t('lpLeadStrong')}</strong> {t('lpLead')}
              </p>
              {demoOn && <TryDemo />}
              <div className={cx('flex flex-wrap gap-3.5', rise, 'motion-safe:[animation-delay:440ms]')}>
                {/* One primary per view (§10): with the demo on, "Try the demo" is it. */}
                <a href="#get" className={dsButton(demoOn ? 'ghostNight' : 'cyan', 'md', 'max-menu:flex-[1_1_200px]')}>
                  <Smartphone {...ic} />
                  {t('dsGetTheApp')}
                </a>
                <a href="#how" className={dsButton('ghostNight', 'md', 'max-menu:flex-[1_1_200px]')}>
                  {t('lpSeeHow')}
                </a>
              </div>
              <p className={cx('mt-[18px] text-sm text-[#7f95ba]', rise, 'motion-safe:[animation-delay:500ms]')}>{t('lpMeta')}</p>
            </div>
            <HeroDemoPhone script={script} />
          </div>

          {/* 2. Trust strip */}
          <div className="relative mt-16">
            <TrustStrip
              items={[
                { icon: Key, text: t('lpTrust1') },
                { icon: Hand, text: t('lpTrust2') },
                { icon: Receipt, text: t('lpTrust3') },
                { icon: Scale, text: t('lpTrust4') },
              ]}
            />
          </div>
        </section>

        {/* 3. Problem */}
        <section aria-labelledby="p-h" className="site-section">
          <div className="site-container">
            <SectionHead id="p-h" title={t('lpProblemTitle')} intro={t('lpProblemIntro')} />
            <Chapters>
              {[1, 2, 3].map((n) => (
                <ChapterCard
                  key={n}
                  index={n}
                  kicker={t(`lpCh${n}Kicker`)}
                  title={t(`lpCh${n}Title`)}
                  body={t(`lpCh${n}Body`)}
                  fact={{ value: ['~4%', '~39%', '71%'][n - 1], label: t(`lpCh${n}Fact`), source: t(`lpCh${n}Source`) }}
                />
              ))}
            </Chapters>
          </div>
        </section>

        {/* 4. How it works */}
        <section id="how" aria-labelledby="how-h" className="site-section pt-10!">
          <div className="site-container">
            <SectionHead id="how-h" title={t('lpHowTitle')} intro={t('lpHowIntro')} />
            <ScrollStory
              steps={[1, 2, 3, 4].map((n, i) => ({
                kicker: t(`lpStep${n}Kicker`),
                title: t(`lpStep${n}Title`),
                body: t(`lpStep${n}Body`),
                bullets: [t(`lpStep${n}Point1`), t(`lpStep${n}Point2`)],
                screen: [<ReadinessScreen key="0" />, <EmiScreen key="1" />, <PlanScreen key="2" />, <MoneyBackScreen key="3" />][i],
              }))}
            />
          </div>
        </section>

        {/* 5. Proof */}
        <section id="proof" aria-labelledby="pr-h" className="site-section border-y border-site-line bg-site-surface">
          <div className="site-container grid grid-cols-[0.9fr_1.1fr] items-center gap-[72px] max-menu:grid-cols-1 max-menu:gap-10">
            <SectionHead id="pr-h" title={t('lpProofTitle')} intro={t('lpProofIntro')} />
            <ProofLedger
              markerLabel={(n) => t('lpSourceN', { n })}
              lines={[
                { id: 'estimate', label: t('lpLineEstimate'), value: '₹1,60,000', source: 's1' },
                { id: 'cashless', label: t('lpLineCashless'), value: '− ₹1,10,000', source: 's2', covered: true },
                { id: 'pay-now', label: t('lpLinePayNow'), value: '− ₹20,000', source: 's3' },
              ]}
              total={{ label: t('lpRealGap'), value: '₹30,000' }}
              sources={[
                { id: 's1', n: 1, title: t('lpSrc1Title'), body: t('lpSrc1Body'), icon: sourceIcon(FileText) },
                { id: 's2', n: 2, title: t('lpSrc2Title'), body: t('lpSrc2Body'), icon: sourceIcon(Heart) },
                { id: 's3', n: 3, title: t('lpSrc3Title'), body: t('lpSrc3Body'), icon: sourceIcon(Landmark) },
              ]}
            />
          </div>
        </section>

        {/* 6. Families */}
        <section id="family" aria-labelledby="f-h" className="site-section bg-site-wash">
          <div className="site-container grid grid-cols-2 items-center gap-[72px] max-menu:grid-cols-1 max-menu:gap-10">
            <div>
              <SectionHead id="f-h" title={t('lpFamilyTitle')} intro={t('lpFamilyIntro')} />
              <PointList
                tile="bg-site-surface"
                items={[
                  { icon: Users, title: t('lpFam1Title'), body: t('lpFam1Body') },
                  { icon: Key, title: t('lpFam2Title'), body: t('lpFam2Body') },
                  { icon: Lock, title: t('lpFam3Title'), body: t('lpFam3Body') },
                ]}
              />
            </div>
            <div className="ml-auto max-w-[460px] rounded-showcase bg-site-surface p-[26px] shadow-showcase max-menu:ml-0">
              <div className="flex items-center gap-3.5">
                <span className="grid size-[52px] shrink-0 place-items-center rounded-full bg-[#c9d9ee] text-[19px] font-bold text-ink" aria-hidden>
                  B
                </span>
                <div>
                  <b className="text-[19px]">{t('lpBaba')}</b>
                  <div className="text-sm text-site-muted">{t('lpBabaMeta')}</div>
                </div>
                <span className="ml-auto inline-flex h-7 items-center rounded-full bg-green-wash px-3 text-[13px] font-semibold text-green-ink">
                  {t('lpActive')}
                </span>
              </div>
              <ul className="my-5 grid gap-3 text-base">
                <li className="flex items-center gap-3">
                  <Check {...ic} className="shrink-0 text-green" />
                  {t('lpCan1')}
                </li>
                <li className="flex items-center gap-3">
                  <Check {...ic} className="shrink-0 text-green" />
                  {t('lpCan2')}
                </li>
                <li className="flex items-center gap-3 text-site-muted">
                  <Lock {...ic} className="shrink-0" />
                  {t('lpNever')}
                </li>
              </ul>
              <p className="border-t border-site-line pt-3.5 text-sm text-site-muted">{t('lpFamFoot')}</p>
            </div>
          </div>
        </section>

        {/* 7. Security */}
        <section id="security" aria-labelledby="s-h" className="site-section">
          <div className="site-container grid grid-cols-2 items-center gap-[72px] max-menu:grid-cols-1 max-menu:gap-10">
            <div
              role="group"
              aria-label={t('lpConsentExample')}
              className="rounded-showcase border border-site-line bg-site-surface px-[22px] py-2 max-menu:order-2"
            >
              {(
                [
                  ['savings', Landmark, 'lpC1'],
                  ['policy', Heart, 'lpC2'],
                  ['funds', TrendingUp, 'lpC3'],
                ] as const
              ).map(([key, Icon, prefix]) => (
                <div key={key} className="flex items-center gap-3.5 border-b border-site-line py-[18px] last:border-b-0">
                  <Icon {...ic} className="shrink-0 text-cyan-ink" />
                  <div className="min-w-0">
                    <b className="tabular block text-base">{t(`${prefix}Title`)}</b>
                    <span className="text-sm text-site-muted">{t(`${prefix}Body`)}</span>
                  </div>
                  <span className="ml-auto">
                    <Toggle
                      size="lg"
                      checked={consents[key]}
                      onChange={(on) => setConsents((current) => ({ ...current, [key]: on }))}
                      label={t(`${prefix}Aria`)}
                    />
                  </span>
                </div>
              ))}
            </div>
            <div>
              <SectionHead id="s-h" title={t('lpSecTitle')} intro={t('lpSecIntro')} />
              <PointList
                tile="bg-site-wash"
                items={[
                  { icon: Key, title: t('lpSec1Title'), body: t('lpSec1Body') },
                  { icon: Lock, title: t('lpSec2Title'), body: t('lpSec2Body') },
                  { icon: Scale, title: t('lpSec3Title'), body: t('lpSec3Body') },
                ]}
              />
            </div>
          </div>
        </section>

        {/* 8. For business */}
        <section id="business" aria-labelledby="b-h" className="site-section bg-ink text-white">
          <div className="site-container">
            <SectionHead id="b-h" title={t('lpBizTitle')} intro={t('lpBizIntro')} light />
            <ul className="mt-14 grid grid-cols-4 border-t border-[#22396a] max-menu:grid-cols-2 max-narrow:grid-cols-1">
              {(
                [
                  [Heart, 1],
                  [Landmark, 2],
                  [Building, 3],
                  [Stethoscope, 4],
                ] as const
              ).map(([Icon, n]) => (
                <li
                  key={n}
                  className={cx(
                    'pt-7 pr-6 pb-2',
                    n > 1 && 'border-l border-[#22396a] pl-6',
                    'max-menu:[&:nth-child(3)]:border-l-0 max-menu:[&:nth-child(3)]:pl-0 max-menu:[&:nth-child(n+3)]:border-t max-menu:[&:nth-child(n+3)]:border-[#22396a]',
                    'max-narrow:border-l-0 max-narrow:pl-0 max-narrow:[&:nth-child(n+2)]:border-t',
                  )}
                >
                  <Icon size={26} strokeWidth={1.8} className="text-cyan" aria-hidden />
                  <h3 className="mt-3.5 mb-2 font-display text-[26px] font-[650] wdth-86">{t(`lpBiz${n}Title`)}</h3>
                  <p className="m-0 text-[15.5px] leading-[1.55] text-on-night-body">{t(`lpBiz${n}Body`)}</p>
                </li>
              ))}
            </ul>
            <a href="#contact" className={dsButton('cyan', 'md', 'mt-11')}>
              {t('lpBizCta')}
            </a>
          </div>
        </section>

        {/* 9. FAQ */}
        <section id="faq" aria-labelledby="q-h" className="site-section">
          <div className="site-container">
            <h2 id="q-h" className="font-display text-section font-bold">
              {t('lpFaqTitle')}
            </h2>
            <FAQ items={[1, 2, 3, 4, 5, 6].map((n) => ({ question: t(`lpFaq${n}Q`), answer: t(`lpFaq${n}A`) }))} />
          </div>
        </section>

        {/* 10. Final call to action */}
        <section id="get" aria-labelledby="g-h" className="overflow-hidden bg-night py-[130px] text-center text-white">
          <div className="site-container">
            <h2 id="g-h" className="mx-auto mb-[26px] max-w-[14ch] font-display text-[clamp(42px,6vw,84px)] leading-[0.95] font-bold">
              {t('lpFinalTitle')}
            </h2>
            <p className="mb-9 text-[19px] text-on-night-body">{t('lpFinalBody')}</p>
            <div className="flex flex-wrap justify-center gap-3.5">
              <a href={config.androidUrl} className={dsButton('cyan')}>
                <Smartphone {...ic} />
                {t('lpAndroid')}
              </a>
              <a href={config.iosUrl} className={dsButton('ghostNight')}>
                <Smartphone {...ic} />
                {t('lpIphone')}
              </a>
              <Link to="/login" className={dsButton('ghostNight')}>
                {t('lpWeb')}
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* 11. Footer */}
      <SiteFooter
        id="contact"
        homeHref="#top"
        description={t('lpFooterDesc')}
        columns={footerColumns(t, '')}
        legal={[t('lpLegal1'), t('lpLegal2')]}
      />
    </div>
  );
}
