// The demo banner: a slim strip under the top bar while signed in to the public demo (GET /demo). It says the family
// is synthetic and when it ends, who you are, lets you switch to another person in it (POST /demo/switch), and
// explains bank linking there (the Setu AA sandbox's own test login, or synthetic data). Hidden for the rest of the
// tab once dismissed.

import { useMutation } from '@tanstack/react-query';
import { ChevronDown, FlaskConical, X } from 'lucide-react';
import { useId, useState } from 'react';

import { api } from '../../api/endpoints';
import type { DemoPerson, DemoView } from '../../api/types';
import { cx } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDateTime } from '../../lib/format';
import { ME, useActingFor } from '../../state/actingFor';
import { demoFailureText, useDemo, useDemoSignIn } from '../demo';
import { useToast } from '../feedback';

const DISMISSED_KEY = 'saathi.demoBanner.dismissed';

function dismissedFor(): string | null {
  try {
    return sessionStorage.getItem(DISMISSED_KEY);
  } catch {
    return null;
  }
}

function you(demo: DemoView): DemoPerson | undefined {
  return demo.people.find((person) => person.is_you) ?? demo.people.find((person) => person.key === demo.you);
}

export function DemoBanner() {
  const demo = useDemo();
  const [dismissed, setDismissed] = useState(dismissedFor);
  if (!demo || dismissed === demo.workspace) return null;
  return (
    <Banner
      demo={demo}
      onDismiss={() => {
        setDismissed(demo.workspace);
        try {
          sessionStorage.setItem(DISMISSED_KEY, demo.workspace);
        } catch {
          // Hidden on this page only.
        }
      }}
    />
  );
}

function Banner({ demo, onDismiss }: { demo: DemoView; onDismiss: () => void }) {
  const { t, locale } = useI18n();
  const notify = useToast();
  const acting = useActingFor();
  const signIn = useDemoSignIn();
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const me = you(demo);
  const others = demo.people.filter((person) => person !== me);

  const switching = useMutation({
    mutationFn: (person: DemoPerson) => api.switchDemo(person.key),
    onSuccess(result, person) {
      acting.select(ME);
      signIn(result);
      notify(t('webDemoSwitched', { name: you(result.demo)?.name ?? person.name }));
    },
    onError: (failure) => notify(demoFailureText(failure, t), 'bad'),
  });

  return (
    <section aria-label={t('webDemoBannerLabel')} className="bg-amber-wash px-7 py-2 text-sm text-amber-ink max-tabs:px-4">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <span className="flex items-center gap-2 font-semibold" title={demo.workspace}>
          <FlaskConical size={16} strokeWidth={1.8} aria-hidden className="shrink-0" />
          {t('webDemoBannerTitle', { time: formatDateTime(demo.expires_at, locale) })}
        </span>
        {me && <span className="text-ink">{t('webDemoYouAre', { name: me.name })}</span>}
        {others.length > 0 && (
          <span className="flex flex-wrap gap-2">
            {others.map((person) => {
              const busy = switching.isPending && switching.variables?.key === person.key;
              return (
                <button
                  key={person.key}
                  type="button"
                  title={person.role}
                  onClick={() => switching.mutate(person)}
                  disabled={switching.isPending}
                  aria-busy={busy}
                  className="touch inline-flex h-8 items-center rounded-full bg-white px-3 text-[13px] font-semibold text-ink shadow-[inset_0_0_0_1px_var(--color-mist)] transition-colors hover:bg-paper disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {busy ? t('webDemoSwitching') : t('webDemoActAs', { name: person.name })}
                </button>
              );
            })}
          </span>
        )}
        <span className="ml-auto flex items-center gap-1">
          <button
            type="button"
            aria-expanded={open}
            aria-controls={panelId}
            onClick={() => setOpen((value) => !value)}
            className="touch inline-flex h-8 items-center gap-1 rounded-full px-2.5 font-semibold underline-offset-4 hover:underline"
          >
            {t('webDemoBankTitle')}
            <ChevronDown size={16} strokeWidth={1.8} aria-hidden className={cx('transition-transform', open && 'rotate-180')} />
          </button>
          <button
            type="button"
            aria-label={t('webDemoDismiss')}
            title={t('webDemoDismiss')}
            onClick={onDismiss}
            className="touch grid size-8 place-items-center rounded-full hover:bg-white/70"
          >
            <X size={16} strokeWidth={1.8} aria-hidden />
          </button>
        </span>
      </div>
      <div id={panelId} hidden={!open} className="mt-2 mb-1 max-w-[72ch] rounded-tile bg-white px-4 py-3 text-ink">
        <BankLinking demo={demo} person={me} />
      </div>
    </section>
  );
}

function BankLinking({ demo, person }: { demo: DemoView; person: DemoPerson | undefined }) {
  const { t } = useI18n();
  if (demo.aa_mode !== 'sandbox') return <p>{t('webDemoBankSynthetic', { label: demo.aa_label })}</p>;
  const login = person?.aa_sandbox;
  if (!login) return <p>{t('webDemoBankSandboxLabel', { label: demo.aa_label })}</p>;
  return (
    <p>
      {t('webDemoBankSandbox', { provider: login.provider, fip: login.fip, otp: login.otp, mobile: login.mobile })}
    </p>
  );
}
