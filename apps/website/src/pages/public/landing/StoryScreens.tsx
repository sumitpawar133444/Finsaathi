// The four phone screens of the "How it works" story (docs/Design/saathi-landing.html, `#appScr .view`).
// Illustrations with the scenario's figures; the phone is always on the day palette.

import { Mic } from 'lucide-react';
import type { ReactNode } from 'react';

import { cx } from '../../../ds';
import { useI18n } from '../../../i18n/I18nProvider';

function Screen({ children, night }: { children: ReactNode; night?: boolean }) {
  return (
    <div className={cx('absolute inset-0 px-[18px] pt-[54px] pb-[18px]', night ? 'bg-night text-on-night' : 'bg-paper text-ink')}>
      {children}
    </div>
  );
}

function Title({ children }: { children: ReactNode }) {
  return <h5 className="mt-2 mb-1.5 font-display text-[25px] leading-[1.05] font-[650] wdth-86">{children}</h5>;
}

/** A card on the phone. `surface` replaces the white card's background and border (classes don't override each
 * other by order in Tailwind, so they must not both be present). */
function Card({
  children,
  className,
  surface = 'border border-mist bg-white',
}: {
  children: ReactNode;
  className?: string;
  surface?: string;
}) {
  return <div className={cx('mt-3 rounded-2xl p-[13px]', surface, className)}>{children}</div>;
}

function Pill({ tone, children }: { tone: 'amber' | 'cyan' | 'slate' | 'night'; children: ReactNode }) {
  const tones = {
    amber: 'bg-amber-wash text-amber-ink',
    cyan: 'bg-cyan-wash text-cyan-ink',
    slate: 'bg-[#eef2f7] text-slate',
    night: 'bg-[#12305f] text-[#9fe3fa]',
  };
  return <span className={cx('inline-flex h-6 items-center rounded-full px-2.5 text-[11.5px] font-semibold', tones[tone])}>{children}</span>;
}

function MiniButton({ children, light }: { children: ReactNode; light?: boolean }) {
  return (
    <div
      className={cx(
        'mt-3 grid h-11 place-items-center rounded-[13px] text-sm font-semibold',
        light ? 'bg-white text-ink' : 'bg-ink text-white',
      )}
    >
      {children}
    </div>
  );
}

export function ReadinessScreen() {
  const { t } = useI18n();
  return (
    <Screen>
      <div className="text-[12.5px] text-slate">{t('lpS0Greeting')}</div>
      <Title>{t('lpS0Title')}</Title>
      <Card className="flex items-center gap-3.5">
        <svg viewBox="0 0 88 88" width="78" height="78" className="shrink-0 -rotate-90" aria-hidden>
          <circle cx="44" cy="44" r="36" stroke="#EEF2F7" strokeWidth="9" fill="none" />
          <circle cx="44" cy="44" r="36" stroke="#F59E0B" strokeWidth="9" fill="none" strokeLinecap="round" strokeDasharray="140.2 226.2" />
        </svg>
        <div className="flex-1 text-[13px]">
          <b className="text-sm">{t('lpS0Fixes')}</b>
          <div className="mt-1.5 flex justify-between">
            {t('lpS0Fix1')}
            <b className="tabular text-green-ink">+12</b>
          </div>
          <div className="mt-1 flex justify-between">
            {t('lpS0Fix2')}
            <b className="tabular text-green-ink">+8</b>
          </div>
        </div>
      </Card>
      <Card surface="bg-night" className="flex items-center gap-3 text-white">
        <span className="grid size-[52px] shrink-0 place-items-center rounded-full bg-red">
          <Mic size={20} strokeWidth={1.8} aria-hidden />
        </span>
        <div>
          <b className="font-display text-[19px] wdth-86">{t('moneySos')}</b>
          <div className="text-xs text-[#a9bbd8]">{t('lpS0SosBody')}</div>
        </div>
      </Card>
      <Card className="flex items-center gap-2.5">
        <Pill tone="cyan">{t('lpS0GapPill')}</Pill>
        <span className="text-[13px]">{t('lpS0GapText')}</span>
      </Card>
    </Screen>
  );
}

export function EmiScreen() {
  const { t } = useI18n();
  return (
    <Screen>
      <Pill tone="amber">{t('lpS1Pill')}</Pill>
      <Title>{t('lpS1Title')}</Title>
      <div className="tabular text-[12.5px] text-slate">{t('lpS1Label')}</div>
      <Card>
        <svg viewBox="0 0 280 130" width="100%" aria-hidden>
          <line x1="0" y1="62" x2="280" y2="62" stroke="#B26A00" strokeDasharray="5 5" />
          <rect x="4" y="28" width="28" height="92" rx="5" fill="#0070C0" />
          <rect x="44" y="42" width="28" height="78" rx="5" fill="#0070C0" />
          <rect x="84" y="56" width="28" height="64" rx="5" fill="#0070C0" />
          <rect x="124" y="70" width="28" height="50" rx="5" fill="#0070C0" />
          <rect x="164" y="96" width="28" height="24" rx="5" fill="#E5484D" />
          <rect x="204" y="96" width="28" height="24" rx="5" fill="#8FC3E6" />
          <rect x="244" y="4" width="28" height="116" rx="5" fill="#12A150" />
        </svg>
      </Card>
      <Card surface="border-[1.5px] border-green bg-[#f6fcf8]">
        <b className="tabular text-sm">{t('lpS1Fix')}</b>
        <div className="tabular text-[12.5px] text-slate">{t('lpS1After')}</div>
      </Card>
      <MiniButton>{t('lpS1Button')}</MiniButton>
    </Screen>
  );
}

export function PlanScreen() {
  const { t } = useI18n();
  const row = 'flex justify-between py-[5px]';
  return (
    <Screen night>
      <Pill tone="night">{t('lpS2Pill')}</Pill>
      <Title>{t('lpDemoTitle')}</Title>
      <Card className="tabular text-[13.5px] text-ink">
        <div className={row}>
          {t('lpLineEstimate')}
          <b>₹1,60,000</b>
        </div>
        <div className={row}>
          {t('lpLineCashless')}
          <b className="text-green-ink">− ₹1,10,000</b>
        </div>
        <div className={row}>
          {t('lpLinePayNow')}
          <b>− ₹20,000</b>
        </div>
        <div className="mt-1.5 flex items-baseline justify-between border-t-2 border-ink pt-2.5">
          <b>{t('lpRealGap')}</b>
          <b className="font-display text-[32px] text-amber-ink wdth-80">₹30,000</b>
        </div>
      </Card>
      <MiniButton light>{t('lpApprovePlan')}</MiniButton>
    </Screen>
  );
}

export function MoneyBackScreen() {
  const { t } = useI18n();
  return (
    <Screen>
      <Title>{t('lpS3Title')}</Title>
      <Card surface="bg-ink" className="text-white">
        <div className="text-xs text-on-night-muted">{t('lpS3Recovered')}</div>
        <div className="tabular font-display text-[38px] font-bold wdth-80">₹38,000</div>
      </Card>
      <Card>
        <div className="flex items-center justify-between">
          <b className="text-sm">{t('lpS3Claim')}</b>
          <b className="tabular">₹18,000</b>
        </div>
        <div className="mt-1 text-[12.5px] text-slate">{t('lpS3ClaimLabel')}</div>
        <div className="mt-2.5 flex flex-wrap gap-1">
          <Pill tone="cyan">{t('lpS3Insurer')}</Pill>
          <Pill tone="slate">{t('lpS3Bima')}</Pill>
          <Pill tone="slate">{t('lpS3Ombudsman')}</Pill>
        </div>
      </Card>
      <Card>
        <div className="flex items-center justify-between">
          <b className="text-sm">{t('lpS3Upi')}</b>
          <b className="tabular">₹20,000</b>
        </div>
        <div className="mt-2.5 mb-1.5 h-[7px] rounded-[4px] bg-[#eef2f7]">
          <div className="h-full w-3/5 rounded-[4px] bg-amber" />
        </div>
        <div className="tabular text-[12.5px] text-slate">{t('lpS3UpiLabel')}</div>
      </Card>
    </Screen>
  );
}
