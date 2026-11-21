// /login (design system §8; docs/Design/saathi-auth-and-onboarding.html, web/login and web/otp): phone, then the
// six-digit code. The rules — wrong code, the lockout, resend — are the API's (config/rules/auth.yaml); this page
// only says them. New users add a name and city, then land on /app; returning users go back where they came from.

import { ChevronLeft, Database, Hand, Key, Lock } from 'lucide-react';
import { useEffect, useId, useState, type FormEvent, type ReactNode } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';

import { ApiError, isUnavailable, retryWhileUnavailable, wakeServer } from '../../api/client';
import { api } from '../../api/endpoints';
import { useToast } from '../../components/feedback';
import { useTitle } from '../../components/ui';
import { cx, DsButton, DsLogo, formatPhone, ic, LanguageToggle, OtpInput, PhoneField } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { rich } from '../../i18n/rich';
import { config } from '../../lib/config';
import { useSession } from '../../state/session';

type Step = 'phone' | 'code' | 'profile';
type Busy = 'send' | 'verify' | 'save' | null;

const CODE_LENGTH = 6;
const DEFAULT_RESEND_SECONDS = 30;
const DEFAULT_LOCK_SECONDS = 600;
/** After this long with no answer, say the server may be waking up (the free demo API sleeps when idle). */
export const WAKING_HINT_MS = 6000;

const DEMO_PEOPLE = [
  { name: 'Rahul', phone: '0000000101' },
  { name: 'Baba', phone: '0000000102' },
  { name: 'Priya', phone: '0000000301' },
];

/** Only pages of the signed-in app are allowed after log in, so ?next= can never send someone off-site. */
export function safeNext(next: string | null): string {
  return next && /^\/app(?:[/?#]|$)/.test(next) ? next : '/app';
}

/** "0:24". */
function countdown(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

function secondsUntil(at: number, now: number): number {
  return Math.max(0, Math.ceil((at - now) / 1000));
}

/** Re-renders every second while `active`, so countdowns read the current time. */
function useTick(active: boolean): void {
  const [, setTick] = useState(0);
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => setTick((tick) => tick + 1), 1000);
    return () => clearInterval(timer);
  }, [active]);
}

export function Login() {
  const { t, locale, setLocale } = useI18n();
  const session = useSession();
  const navigate = useNavigate();
  const notify = useToast();
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  useTitle(t('loginPageTitle'));

  const [step, setStep] = useState<Step>('phone');
  const [phone, setPhone] = useState('');
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [city, setCity] = useState('');
  const [busy, setBusy] = useState<Busy>(null);
  const [error, setError] = useState<string | null>(null);
  const [codeError, setCodeError] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [resendAt, setResendAt] = useState(0);
  const [lock, setLock] = useState<{ phone: string; until: number } | null>(null);
  const [waking, setWaking] = useState(false);
  const [seeding, setSeeding] = useState(false);

  useEffect(() => wakeServer(), []);
  useTick(step === 'code' || lock !== null);
  const now = Date.now();
  const resendIn = secondsUntil(resendAt, now);
  const lockedFor = lock && lock.phone === phone ? secondsUntil(lock.until, now) : 0;
  const lockMessage = lockedFor > 0 ? t('loginLocked', { minutes: Math.ceil(lockedFor / 60) }) : null;

  if (session.status === 'signedIn' && step !== 'profile') return <Navigate to={next} replace />;

  /** A call to the API that rides out a cold start or a busy moment, saying so while it waits. */
  async function patiently<T>(call: () => Promise<T>): Promise<T> {
    const hint = setTimeout(() => setWaking(true), WAKING_HINT_MS);
    try {
      return await retryWhileUnavailable(call, { onRetry: () => setWaking(true) });
    } finally {
      clearTimeout(hint);
      setWaking(false);
    }
  }

  /** Words for a failed call; the API's codes are in services/saathi_api/routers/auth.py. */
  function failureText(failure: unknown, during: 'send' | 'verify'): string {
    if (!(failure instanceof ApiError)) return t('errorGeneric');
    if (failure.offline) return t('loginOffline');
    if (isUnavailable(failure)) return t('loginServerBusy');
    switch (failure.code) {
      case 'otp_wrong':
        return t('loginCodeWrong');
      case 'otp_expired':
        return t('loginCodeExpired');
      case 'otp_missing':
        return t('loginCodeMissing');
      case 'otp_unavailable':
        return t('loginUnavailable');
    }
    if (failure.status === 429) {
      const minutes = Math.max(1, Math.ceil((failure.retryAfter ?? 60) / 60));
      return t(during === 'send' ? 'loginTooManyCodes' : 'loginLocked', { minutes });
    }
    if (failure.status === 422) return t('phoneInvalid');
    return failure.status !== undefined && failure.status >= 500 ? t('errorGeneric') : failure.message;
  }

  function lockFrom(failure: unknown): boolean {
    if (!(failure instanceof ApiError) || failure.code !== 'otp_locked') return false;
    setLock({ phone, until: Date.now() + (failure.retryAfter ?? DEFAULT_LOCK_SECONDS) * 1000 });
    setCode('');
    setError(null);
    setCodeError(false);
    return true;
  }

  async function sendCode(event?: FormEvent) {
    event?.preventDefault();
    if (busy || lockedFor > 0) return;
    if (phone.length !== 10) {
      setError(t('phoneInvalid'));
      return;
    }
    setBusy('send');
    setError(null);
    setNotice(null);
    try {
      const sent = await patiently(() => api.requestOtp(`+91${phone}`, locale));
      setResendAt(Date.now() + (sent.resend_after_seconds ?? DEFAULT_RESEND_SECONDS) * 1000);
      setCode('');
      setCodeError(false);
      if (step === 'code') setNotice(t('loginResent'));
      setStep('code');
    } catch (failure) {
      if (!lockFrom(failure)) setError(failureText(failure, 'send'));
    } finally {
      setBusy(null);
    }
  }

  async function verify(value: string) {
    if (busy || lockedFor > 0) return;
    if (value.length !== CODE_LENGTH) {
      setError(t('loginCodeIncomplete'));
      setCodeError(true);
      return;
    }
    setBusy('verify');
    setError(null);
    setNotice(null);
    try {
      const result = await patiently(() => api.verifyOtp(`+91${phone}`, value));
      session.signedIn(result);
      if (result.needs_profile) {
        setName(result.user.name);
        setCity(result.user.city ?? '');
        setStep('profile');
      } else {
        navigate(next, { replace: true });
      }
    } catch (failure) {
      if (lockFrom(failure)) return;
      setError(failureText(failure, 'verify'));
      const kind = failure instanceof ApiError ? failure.code : undefined;
      setCodeError(kind === 'otp_wrong');
      // A dead code can't be retried: offer a new one straight away.
      if (kind === 'otp_expired' || kind === 'otp_missing') setResendAt(0);
    } finally {
      setBusy(null);
    }
  }

  async function saveProfile(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (name.trim().length < 1 || city.trim().length < 2) {
      setError(t('fieldRequired'));
      return;
    }
    setBusy('save');
    setError(null);
    try {
      session.setUser(await patiently(() => api.updateMe({ name: name.trim(), city: city.trim(), language: locale })));
      // §8: a new user starts on the first-run home, whatever page sent them here.
      navigate('/app', { replace: true });
    } catch (failure) {
      setError(failureText(failure, 'verify'));
    } finally {
      setBusy(null);
    }
  }

  /** Loading demo data takes up to a minute on the free server; sign-in waits for it rather than racing it. */
  async function loadDemo(call: () => Promise<unknown>, done: string) {
    if (seeding) return;
    setSeeding(true);
    try {
      await patiently(call);
      notify(done);
    } catch (failure) {
      const running = failure instanceof ApiError && failure.code === 'seed_running';
      notify(running ? t('demoSeedRunning') : failureText(failure, 'send'), 'bad');
    } finally {
      setSeeding(false);
    }
  }

  function changeNumber() {
    setStep('phone');
    setCode('');
    setError(null);
    setCodeError(false);
    setNotice(null);
  }

  const shownError = lockMessage ?? error;

  return (
    <div className="grid min-h-dvh grid-cols-2 bg-paper text-ink max-menu:grid-cols-1 max-menu:grid-rows-[auto_1fr]">
      <a
        href="#login-form"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80] focus:rounded-lg focus:bg-white focus:p-3 focus:text-ink"
      >
        {t('skipToContent')}
      </a>

      {/* Left: the night brand panel. ≤900px: a 200px header with the logo and "Welcome back." */}
      <aside className="relative isolate flex flex-col overflow-hidden bg-night px-14 py-11 text-white max-menu:h-[calc(200px+env(safe-area-inset-top))] max-menu:px-6 max-menu:pt-[calc(env(safe-area-inset-top)+20px)] max-menu:pb-7">
        <div
          aria-hidden
          className="pointer-events-none absolute -right-[300px] -bottom-[260px] -z-10 size-[700px] rounded-full bg-[radial-gradient(closest-side,rgb(0_184_240/0.18),rgb(0_184_240/0))]"
        />
        <Link to="/" className="self-start">
          <DsLogo tone="onDark" />{' '}
          <span className="sr-only">({t('navHome')})</span>
        </Link>
        <h1 className="mt-auto mb-[22px] font-display text-[76px] leading-[0.95] font-bold max-menu:mb-0 max-menu:text-[44px]">
          {t('loginWelcome')}
        </h1>
        <p className="mb-9 max-w-[38ch] text-lg leading-[1.55] text-on-night-body max-menu:hidden">{t('loginLead')}</p>
        <ul className="mb-auto grid gap-3.5 max-menu:hidden">
          {[
            { icon: Key, text: t('loginPromise1') },
            { icon: Hand, text: t('loginPromise2') },
            { icon: Lock, text: t('loginPromise3') },
          ].map(({ icon: Icon, text }) => (
            <li key={text} className="flex gap-3 text-[15.5px] text-[#cfe0f5]">
              <Icon {...ic} className="shrink-0 text-cyan" />
              {text}
            </li>
          ))}
        </ul>
      </aside>

      {/* Right: one focused task, 420px wide; it fills the screen below 900px. */}
      <main id="login-form" className="grid place-items-center p-10 max-menu:block max-menu:px-5 max-menu:pt-7 max-menu:pb-[calc(env(safe-area-inset-bottom)+28px)]">
        <div className="w-[420px] max-w-full max-menu:mx-auto max-menu:w-full max-menu:max-w-[480px]">
          {step === 'phone' && (
            <form onSubmit={sendCode} noValidate>
              <Heading title={t('loginTitle')} sub={t('loginSub')} />
              {session.expired && <Note>{t('loginSignedOut')}</Note>}
              <PhoneField
                value={phone}
                onChange={(digits) => {
                  setPhone(digits);
                  setError(null);
                }}
                error={shownError}
                autoFocus
              />
              <DsButton type="submit" full className="mt-4" disabled={busy !== null || seeding || lockedFor > 0} aria-busy={busy === 'send'}>
                {busy === 'send' ? t('loginSending') : t('sendCode')}
              </DsButton>
              {(waking || seeding) && <Note className="mt-4">{seeding ? t('demoSeeding') : t('loginWaking')}</Note>}
              <p className="mt-[22px] text-[13px] leading-[1.55] text-slate">
                {rich(t('loginTerms'), {
                  terms: <InlineLink to="/#contact">{t('loginTermsLink')}</InlineLink>,
                  privacy: <InlineLink to="/privacy">{t('loginPrivacyLink')}</InlineLink>,
                })}
              </p>
            </form>
          )}

          {step === 'code' && (
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void verify(code);
              }}
              noValidate
            >
              <DsButton variant="ghost" className="mb-[22px] h-10! bg-white! px-3! text-sm!" onClick={changeNumber} icon={<ChevronLeft size={18} strokeWidth={1.8} aria-hidden />}>
                {t('changeNumber')}
              </DsButton>
              <Heading
                title={t('otpTitle')}
                sub={rich(t('loginSentTo'), { phone: <b className="tabular font-semibold text-ink">+91 {formatPhone(phone)}</b> })}
              />
              <OtpInput
                key={resendAt}
                length={CODE_LENGTH}
                value={code}
                onChange={(value) => {
                  setCode(value);
                  if (codeError || error) {
                    setError(null);
                    setCodeError(false);
                  }
                }}
                onComplete={(value) => void verify(value)}
                error={lockMessage ? true : codeError ? (error ?? true) : null}
                autoFocus
                disabled={lockedFor > 0}
              />
              {shownError && !codeError && (
                <p role="alert" className="mt-3 text-sm font-medium text-red-ink">
                  {shownError}
                </p>
              )}
              <div className="mt-[14px] min-h-6 text-app-label font-medium text-slate">
                {lockedFor > 0 ? null : resendIn > 0 ? (
                  <span className="tabular">{t('loginResendIn', { time: countdown(resendIn) })}</span>
                ) : (
                  <button type="button" onClick={() => void sendCode()} disabled={busy !== null} className="font-semibold text-cyan-ink underline-offset-4 hover:underline disabled:opacity-50">
                    {t('loginResend')}
                  </button>
                )}
              </div>
              <p aria-live="polite" className="text-sm text-green-ink empty:hidden">
                {notice}
              </p>
              {waking && <Note className="mt-3">{t('loginWaking')}</Note>}
              <DsButton type="submit" full className="mt-[22px]" disabled={busy !== null || lockedFor > 0} aria-busy={busy === 'verify'}>
                {busy === 'verify' ? t('loginVerifying') : t('loginVerify')}
              </DsButton>
              <p className="mt-[22px] text-[13px] leading-[1.55] text-slate">{t('loginNeverShare')}</p>
              {config.demoTools && <p className="mt-3 text-[13px] text-amber-ink">{t('otpDemoHint')}</p>}
            </form>
          )}

          {step === 'profile' && (
            <form onSubmit={saveProfile} noValidate>
              <Heading title={t('profileTitle')} sub={t('profileIntro')} />
              <div className="grid gap-5">
                <TextField label={t('nameLabel')} value={name} onChange={setName} autoComplete="name" autoFocus />
                <TextField label={t('cityLabel')} value={city} onChange={setCity} autoComplete="address-level2" error={error} />
                <DsButton type="submit" full disabled={busy !== null} aria-busy={busy === 'save'}>
                  {busy === 'save' ? t('loginSaving') : t('continueLabel')}
                </DsButton>
                {waking && <Note className="">{t('loginWaking')}</Note>}
              </div>
            </form>
          )}

          {config.demoTools && step === 'phone' && (
            <div className="mt-10 rounded-panel bg-amber-wash p-4 text-sm text-amber-ink">
              <p className="font-semibold">{t('demoTools')}</p>
              <p className="mt-1">{t('demoSignInHint')}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <DsButton
                  size="sm"
                  variant="ghost"
                  className="bg-white!"
                  icon={<Database size={16} aria-hidden />}
                  disabled={seeding}
                  onClick={() => void loadDemo(() => api.seedDemo(), t('demoSeeded'))}
                >
                  {t('seedRahul')}
                </DsButton>
                <DsButton
                  size="sm"
                  variant="ghost"
                  className="bg-white!"
                  icon={<Database size={16} aria-hidden />}
                  disabled={seeding}
                  onClick={() => void loadDemo(() => api.seedPriya('mid_month'), t('webCoachDemoPriyaSeeded'))}
                >
                  {t('webCoachDemoSeedPriya')}
                </DsButton>
                {DEMO_PEOPLE.map((person) => (
                  <DsButton key={person.phone} size="sm" variant="ghost" className="bg-white!" onClick={() => setPhone(person.phone)}>
                    {person.name}
                  </DsButton>
                ))}
              </div>
            </div>
          )}

          <div className="mt-10 flex justify-center">
            <LanguageToggle value={locale} onChange={setLocale} />
          </div>
        </div>
      </main>
    </div>
  );
}

function Heading({ title, sub }: { title: string; sub: ReactNode }) {
  return (
    <>
      <h2 className="mb-2 font-display text-[38px] leading-[1.1] font-bold wdth-86 max-narrow:text-[32px]">{title}</h2>
      <p className="mb-[30px] text-base leading-[1.5] text-slate">{sub}</p>
    </>
  );
}

function Note({ children, className = 'mb-5' }: { children: ReactNode; className?: string }) {
  return (
    <p role="status" className={cx('rounded-tile bg-cyan-wash px-4 py-3 text-sm text-cyan-ink', className)}>
      {children}
    </p>
  );
}

function InlineLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="font-semibold text-cyan-ink no-underline hover:underline">
      {children}
    </Link>
  );
}

function TextField({
  label,
  value,
  onChange,
  autoComplete,
  autoFocus,
  error,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  autoComplete: string;
  autoFocus?: boolean;
  error?: string | null;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-app-label font-medium text-slate">
        {label}
      </label>
      <input
        id={id}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        autoComplete={autoComplete}
        autoFocus={autoFocus}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-error` : undefined}
        className={cx(
          'h-14 w-full rounded-input border-[1.5px] bg-white px-4 text-[17px] outline-none transition-[border-color,box-shadow] focus:shadow-[0_0_0_4px_rgb(0_112_192/0.12)]',
          error ? 'border-red focus:border-red' : 'border-mist focus:border-cyan-ink',
        )}
      />
      {error && (
        <p id={`${id}-error`} role="alert" className="mt-2 text-sm font-medium text-red-ink">
          {error}
        </p>
      )}
    </div>
  );
}
