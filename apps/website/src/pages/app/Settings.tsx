import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Clock, Database, Download, Fingerprint, KeyRound, LogOut, Mic, Phone, PlayCircle, Trash2 } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router';

import { api } from '../../api/endpoints';
import type { ApprovalDevice } from '../../api/types';
import { DEVICES_KEY, PASSKEY_PROBLEMS, isThisBrowser, registerPasskey, usePasskeySupport } from '../../approvals/devices';
import { passkeyProblem } from '../../approvals/webauthn';
import { SectionTitle } from '../../components/domain';
import { Dialog, useConfirm, useToast } from '../../components/feedback';
import { LanguageSwitcher } from '../../components/LanguageSwitcher';
import { Badge, Button, Card, ErrorState, Field, Input, PageHeader, errorMessage, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';
import { formatDate, formatDateTime } from '../../lib/format';
import { useMe, useSession } from '../../state/session';
import { useLiveVoiceConsent } from '../../voice/liveVoiceConsent';

const DEMO_MOMENTS: Array<[string, string]> = [
  ['2 Dec, 7:30 PM', '2026-12-02T19:30'],
  ['9 Dec, 2:10 AM', '2026-12-09T02:10'],
  ['15 Dec', '2026-12-15T10:00'],
  ['23 Dec', '2026-12-23T10:00'],
  ['26 Dec, 1:30 AM', '2026-12-26T01:30'],
];

function Profile() {
  const { t } = useI18n();
  const me = useMe();
  const { setUser } = useSession();
  const notify = useToast();
  const [name, setName] = useState(me.name);
  const [city, setCity] = useState(me.city ?? '');
  const [cap, setCap] = useState(me.pay_now_cap ? String(Number(me.pay_now_cap)) : '');
  const save = useMutation({
    mutationFn: () =>
      api.updateMe({ name: name.trim(), city: city.trim(), pay_now_cap: cap.trim() === '' ? null : cap.trim() }),
    onSuccess: (updated) => {
      setUser(updated);
      notify(t('saved'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <Card>
      <SectionTitle>{t('profileTitle')}</SectionTitle>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t('nameLabel')}>
            {(props) => <Input {...props} value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" />}
          </Field>
          <Field label={t('cityLabel')}>
            {(props) => <Input {...props} value={city} onChange={(event) => setCity(event.target.value)} autoComplete="address-level2" />}
          </Field>
        </div>
        <Field label={t('payNowCapLabel')} hint={t('payNowCapHint')}>
          {(props) => (
            <div className="flex rounded-xl ring-1 ring-line focus-within:ring-2 focus-within:ring-cyan-dark">
              <span className="flex items-center border-r border-line px-3 font-semibold text-muted">₹</span>
              <Input
                {...props}
                className="ring-0 focus:ring-0 focus-visible:outline-none"
                inputMode="numeric"
                value={cap}
                onChange={(event) => setCap(event.target.value.replace(/[^\d]/g, ''))}
              />
            </div>
          )}
        </Field>
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-muted">{me.phone}</p>
          <Button type="submit" loading={save.isPending}>
            {t('save')}
          </Button>
        </div>
      </form>
    </Card>
  );
}

function LiveVoice() {
  const { t } = useI18n();
  const consent = useLiveVoiceConsent();
  const notify = useToast();
  return (
    <Card id="live-voice" className="scroll-mt-24">
      <SectionTitle>{t('liveVoiceSettingTitle')}</SectionTitle>
      <p className="text-muted">{t('liveVoiceConsentBody')}</p>
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <p role="status" className="flex items-center gap-2 font-semibold">
          <Mic className="size-4" aria-hidden />
          {consent.allowed ? t('webLiveVoiceSettingsOn') : t('webLiveVoiceSettingsOff')}
        </p>
        {consent.allowed ? (
          <Button
            variant="secondary"
            onClick={() => {
              consent.revoke();
              notify(t('webLiveVoiceSettingsRevoked'));
            }}
          >
            {t('webLiveVoiceSettingsRevoke')}
          </Button>
        ) : (
          <Button variant="secondary" onClick={() => void consent.ask()}>
            {t('webLiveVoiceSettingsAllow')}
          </Button>
        )}
      </div>
    </Card>
  );
}

const PLATFORMS: Record<ApprovalDevice['platform'], string> = {
  web: 'webApprovalPlatformWeb',
  android: 'webApprovalPlatformAndroid',
  ios: 'webApprovalPlatformIos',
};

function ApprovalDevices() {
  const { t, locale } = useI18n();
  const notify = useToast();
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const supported = usePasskeySupport();
  const devices = useQuery({ queryKey: DEVICES_KEY, queryFn: api.approvalDevices });
  const create = useMutation({
    mutationFn: registerPasskey,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: DEVICES_KEY });
      notify(t('webApprovalDeviceCreated'));
    },
    onError: (error) => {
      const kind = passkeyProblem(error);
      notify(kind ? t(PASSKEY_PROBLEMS[kind]) : errorMessage(error, t('errorGeneric')), 'bad');
    },
  });
  const revoke = useMutation({
    mutationFn: api.revokeApprovalDevice,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: DEVICES_KEY });
      notify(t('webApprovalDeviceRevoked'));
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });

  return (
    <Card id="approval-devices" className="scroll-mt-24">
      <SectionTitle>{t('webApprovalDevicesTitle')}</SectionTitle>
      <p className="text-muted">{t('webApprovalDevicesBody')}</p>
      {devices.isError ? (
        <div className="mt-4">
          <ErrorState error={devices.error} onRetry={() => void devices.refetch()} />
        </div>
      ) : devices.data && devices.data.length > 0 ? (
        <ul className="mt-4 divide-y divide-line">
          {devices.data.map((device) => (
            <li key={device.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
              <div className="min-w-0">
                <p className="flex flex-wrap items-center gap-2 font-semibold">
                  <KeyRound className="size-4" aria-hidden />
                  {device.label}
                  {device.status === 'active' && isThisBrowser(device) && <Badge tone="info">{t('webApprovalDeviceThis')}</Badge>}
                  {device.status === 'revoked' && <Badge>{t('webApprovalDeviceRemoved')}</Badge>}
                </p>
                <p className="text-sm text-muted">
                  {t(PLATFORMS[device.platform])} · {t('webApprovalDeviceAdded', { date: formatDate(device.created_at, locale) })}
                  {device.last_used_at && ` · ${t('webApprovalDeviceUsed', { date: formatDateTime(device.last_used_at, locale) })}`}
                </p>
              </div>
              {device.status === 'active' && (
                <Button
                  variant="danger"
                  size="sm"
                  loading={revoke.isPending && revoke.variables === device.id}
                  onClick={async () => {
                    const ok = await confirm({
                      title: t('webApprovalDeviceRevokeTitle'),
                      body: t('webApprovalDeviceRevokeBody'),
                      confirmLabel: t('webApprovalDeviceRevoke'),
                      danger: true,
                    });
                    if (ok) revoke.mutate(device.id);
                  }}
                >
                  {t('webApprovalDeviceRevoke')}
                </Button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        devices.data && <p className="mt-4 text-sm text-muted">{t('webApprovalDevicesNone')}</p>
      )}
      <div className="mt-4">
        {supported === false ? (
          <p className="text-sm text-muted">{t('webApprovalPasskeyUnsupported')}</p>
        ) : (
          <Button
            variant="secondary"
            loading={create.isPending}
            disabled={supported === null}
            icon={<Fingerprint className="size-4" aria-hidden />}
            onClick={() => create.mutate()}
          >
            {t('webApprovalPasskeyCreate')}
          </Button>
        )}
      </div>
    </Card>
  );
}

function YourData() {
  const { t } = useI18n();
  const notify = useToast();
  const navigate = useNavigate();
  const { signOut } = useSession();
  const [deleting, setDeleting] = useState(false);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [code, setCode] = useState('');
  const exportData = useMutation({
    mutationFn: api.exportMyData,
    onSuccess: (blob) => {
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'saathi-my-data.json';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    },
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const askCode = useMutation({
    mutationFn: api.requestDeleteCode,
    onSuccess: (result) => setSentTo(result.sent_to),
    onError: (error) => notify(errorMessage(error, t('errorGeneric')), 'bad'),
  });
  const remove = useMutation({
    mutationFn: () => api.deleteAccount(code),
    onSuccess: async () => {
      setDeleting(false);
      await signOut().catch(() => undefined);
      navigate('/', { replace: true });
      notify(t('accountDeleted'));
    },
  });

  return (
    <Card>
      <SectionTitle>{t('yourDataTitle')}</SectionTitle>
      <p className="text-muted">{t('yourDataBody')}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="secondary" loading={exportData.isPending} onClick={() => exportData.mutate()} icon={<Download className="size-4" aria-hidden />}>
          {t('exportData')}
        </Button>
        <Button variant="danger" onClick={() => setDeleting(true)} icon={<Trash2 className="size-4" aria-hidden />}>
          {t('deleteAccount')}
        </Button>
      </div>
      <Dialog
        open={deleting}
        onClose={() => setDeleting(false)}
        title={t('deleteAccount')}
        footer={
          sentTo ? (
            <>
              <Button variant="secondary" onClick={() => setDeleting(false)}>
                {t('cancel')}
              </Button>
              <Button variant="sos" loading={remove.isPending} disabled={code.length !== 6} onClick={() => remove.mutate()}>
                {t('deleteForever')}
              </Button>
            </>
          ) : (
            <>
              <Button variant="secondary" onClick={() => setDeleting(false)}>
                {t('cancel')}
              </Button>
              <Button variant="sos" loading={askCode.isPending} onClick={() => askCode.mutate()}>
                {t('sendCode')}
              </Button>
            </>
          )
        }
      >
        <p>{t('deleteAccountBody')}</p>
        {sentTo && (
          <div className="mt-4">
            <Field
              label={t('otpSentTo', { phone: sentTo })}
              hint={config.demoTools ? t('otpDemoHint') : undefined}
              error={remove.isError ? errorMessage(remove.error, t('errorGeneric')) : null}
            >
              {(props) => (
                <Input
                  {...props}
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  className="tabular text-center text-xl tracking-[0.4em]"
                  value={code}
                  onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))}
                />
              )}
            </Field>
          </div>
        )}
      </Dialog>
    </Card>
  );
}

function DemoTools() {
  const { t, locale } = useI18n();
  const notify = useToast();
  const queryClient = useQueryClient();
  const { signOut } = useSession();
  const navigate = useNavigate();
  const clock = useQuery({ queryKey: ['dev-clock'], queryFn: api.devClock, retry: false });
  const [busy, setBusy] = useState<string | null>(null);

  useEffect(() => {
    if (window.location.hash === '#demo') document.getElementById('demo')?.scrollIntoView();
  }, []);

  async function run(key: string, action: () => Promise<unknown>, after?: () => Promise<void> | void) {
    setBusy(key);
    try {
      await action();
      await queryClient.invalidateQueries();
      await after?.();
      notify(t('demoDone'));
    } catch (error) {
      notify(errorMessage(error, t('errorGeneric')), 'bad');
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card id="demo" className="ring-2 ring-amber/40">
      <SectionTitle>{t('demoTools')}</SectionTitle>
      {clock.data && (
        <p className="mb-4 flex items-center gap-2 text-sm">
          <Clock className="size-4 text-amber-ink" aria-hidden />
          {t('demoTime', { when: formatDateTime(clock.data.now, locale) })}
        </p>
      )}
      <div className="grid gap-2 sm:grid-cols-2">
        {DEMO_MOMENTS.map(([label, target]) => (
          <Button
            key={target}
            variant="secondary"
            loading={busy === target}
            icon={<Clock className="size-4" aria-hidden />}
            onClick={() => void run(target, async () => {
              await api.timeTravel(target);
              await api.runSignals();
            })}
          >
            {t('jumpTo', { label })}
          </Button>
        ))}
        <Button variant="secondary" loading={busy === 'signals'} icon={<PlayCircle className="size-4" aria-hidden />} onClick={() => void run('signals', api.runSignals)}>
          {t('runSignals')}
        </Button>
        <Button
          variant="danger"
          loading={busy === 'seed'}
          icon={<Database className="size-4" aria-hidden />}
          onClick={() =>
            void run('seed', api.seedDemo, async () => {
              await signOut().catch(() => undefined);
              navigate('/login');
            })
          }
        >
          {t('seedRahul')}
        </Button>
      </div>
      <p className="mt-3 text-xs text-muted">{t('demoSeedNote')}</p>
    </Card>
  );
}

export function Settings() {
  const { t } = useI18n();
  const { setUser, signOut } = useSession();
  const notify = useToast();
  useTitle(t('navSettings'));

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t('navSettings')} />
      <Profile />
      <Card id="language" className="scroll-mt-24">
        <SectionTitle>{t('settingsLanguage')}</SectionTitle>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-muted">{t('languageBody')}</p>
          <LanguageSwitcher
            onChange={(next) => {
              api
                .updateMe({ language: next })
                .then(setUser)
                .catch(() => notify(t('errorGeneric'), 'bad'));
            }}
          />
        </div>
      </Card>
      <Card>
        <SectionTitle>{t('humanSaathi')}</SectionTitle>
        {config.helpline ? (
          <a href={`tel:${config.helpline}`} className="inline-flex items-center gap-2 font-semibold text-cyan-ink">
            <Phone className="size-4" aria-hidden />
            {t('callNow')} {config.helpline}
          </a>
        ) : (
          <p className="text-muted">{t('humanSaathiNotSet')}</p>
        )}
      </Card>
      <LiveVoice />
      <ApprovalDevices />
      <YourData />
      {config.demoTools && <DemoTools />}
      <Button variant="secondary" className="w-full" icon={<LogOut className="size-4" aria-hidden />} onClick={() => void signOut()}>
        {t('signOut')}
      </Button>
    </div>
  );
}
