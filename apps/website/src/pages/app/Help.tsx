// Help and support (design system §9: the sidebar's "Help" and the profile menu's "Help and support"). It is also
// where the tools that aren't in the sidebar live: Scam SOS, cashless hospitals and the emergency vault.

import { ChevronRight, FolderLock, Hospital, KeyRound, Mail, Phone, ShieldAlert, ShieldCheck, type LucideIcon } from 'lucide-react';
import { Link } from 'react-router';

import { useTitle } from '../../components/ui';
import { IconTile, Panel, ic, type TileTone } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';

function Tool({ to, icon: Icon, tone, title, body }: { to: string; icon: LucideIcon; tone: TileTone; title: string; body: string }) {
  return (
    <li>
      <Link to={to} className="flex items-center gap-3.5 rounded-panel border border-mist bg-surface p-4 transition-shadow hover:shadow-float">
        <IconTile tone={tone}>
          <Icon {...ic} />
        </IconTile>
        <span className="min-w-0 flex-1">
          <b className="block">{title}</b>
          <span className="text-sm text-slate">{body}</span>
        </span>
        <ChevronRight {...ic} className="text-slate-2" />
      </Link>
    </li>
  );
}

export function Help() {
  const { t } = useI18n();
  useTitle(t('shHelpSupport'));
  return (
    <div className="mx-auto max-w-3xl">
      <h1 className="font-display text-[36px] font-[650] wdth-86 max-tabs:text-[30px]">{t('shHelpSupport')}</h1>
      <p className="mt-1.5 text-slate">{t('helpIntro')}</p>

      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        <Panel title={t('humanSaathi')}>
          {config.helpline ? (
            <a href={`tel:${config.helpline}`} className="inline-flex items-center gap-2 font-semibold text-cyan-ink">
              <Phone size={18} strokeWidth={1.8} aria-hidden />
              {t('callNow')} {config.helpline}
            </a>
          ) : (
            <p className="text-sm text-slate">{t('humanSaathiNotSet')}</p>
          )}
        </Panel>
        <Panel title={t('grievanceOfficer')}>
          {config.grievanceEmail ? (
            <a href={`mailto:${config.grievanceEmail}`} className="inline-flex items-center gap-2 font-semibold break-all text-cyan-ink">
              <Mail size={18} strokeWidth={1.8} aria-hidden />
              {config.grievanceEmail}
            </a>
          ) : (
            <p className="text-sm text-slate">{t('helpGrievanceNotSet')}</p>
          )}
        </Panel>
      </div>

      <h2 className="mt-9 mb-3 text-lg font-bold">{t('helpTools')}</h2>
      <ul className="grid gap-3">
        <Tool to="/app/scam" icon={ShieldAlert} tone="red" title={t('shReportScam')} body={t('helpScamBody')} />
        <Tool to="/app/hospitals" icon={Hospital} tone="cyan" title={t('cashlessHospitals')} body={t('helpHospitalsBody')} />
        <Tool to="/app/vault" icon={FolderLock} tone="slate" title={t('vaultTitle')} body={t('helpVaultBody')} />
        <Tool to="/app/consents" icon={KeyRound} tone="cyan" title={t('shConsents')} body={t('helpConsentsBody')} />
        <Tool to="/privacy" icon={ShieldCheck} tone="green" title={t('privacyTitle')} body={t('helpPrivacyBody')} />
      </ul>
    </div>
  );
}
