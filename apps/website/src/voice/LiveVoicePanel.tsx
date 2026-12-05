// The live voice conversation on screen: what is happening now, the transcript as it is spoken, push-to-talk for
// noisy places, and "Use what I said" to carry the user's words into the form they came from.

import { Mic, Square } from 'lucide-react';
import { useId, type KeyboardEvent } from 'react';

import { Button, cn } from '../components/ui';
import { useI18n } from '../i18n/I18nProvider';
import type { LiveVoice, VoiceProblem } from './useLiveVoice';

const PROBLEMS: Record<VoiceProblem, string> = {
  unsupported: 'liveVoiceUnavailable',
  consent: 'liveVoiceConsentDeclined',
  microphone: 'micDenied',
  signIn: 'liveVoiceSignIn',
  unavailable: 'liveVoiceUnavailable',
  dropped: 'liveVoiceDropped',
  failed: 'liveVoiceFailed',
};

export function LiveVoicePanel({
  voice,
  onUseWords,
  onClose,
}: {
  voice: LiveVoice;
  onUseWords?: (text: string) => void;
  onClose: () => void;
}) {
  const { t, locale } = useI18n();
  const toggleId = useId();
  const active = voice.status === 'connecting' || voice.status === 'live';

  const statusText =
    voice.status === 'connecting'
      ? t('liveVoiceConnecting')
      : voice.status === 'live'
        ? voice.holding
          ? t('liveVoiceHolding')
          : voice.agentSpeaking
            ? t('liveVoiceSpeaking')
            : voice.pushToTalk
              ? t('liveVoiceHold')
              : t('liveVoiceListening')
        : voice.status === 'ended' && !voice.problem
          ? t('liveVoiceEnded')
          : '';

  function onHoldKey(event: KeyboardEvent<HTMLButtonElement>, down: boolean) {
    if (event.key !== ' ' && event.key !== 'Enter') return;
    event.preventDefault();
    if (down && !event.repeat) voice.holdStart();
    if (!down) voice.holdEnd();
  }

  return (
    <section aria-label={t('liveVoiceStart')} className="mt-4 rounded-card bg-card p-4 ring-1 ring-line">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p role="status" className="flex items-center gap-2 font-semibold">
          {active && (
            <span
              className={cn('size-2.5 rounded-full', voice.hearing || voice.holding ? 'bg-red motion-safe:animate-pulse' : 'bg-green')}
              aria-hidden
            />
          )}
          {statusText}
        </p>
        <div className="flex flex-wrap gap-2">
          {active ? (
            <Button variant="danger" size="sm" onClick={voice.stop} icon={<Square className="size-4" aria-hidden />}>
              {t('liveVoiceEnd')}
            </Button>
          ) : (
            <Button variant="secondary" size="sm" onClick={() => void voice.start()} icon={<Mic className="size-4" aria-hidden />}>
              {t('liveVoiceStart')}
            </Button>
          )}
          <Button variant="ghost" size="sm" onClick={onClose}>
            {t('liveVoiceClose')}
          </Button>
        </div>
      </div>

      <div className="mt-3">
        <label htmlFor={toggleId} className="flex items-center gap-2 text-sm font-semibold">
          <input
            id={toggleId}
            type="checkbox"
            checked={voice.pushToTalk}
            onChange={(event) => voice.setPushToTalk(event.target.checked)}
            className="size-4 accent-cyan-dark"
          />
          {t('liveVoicePushToTalk')}
        </label>
        {active && <p className="mt-1 text-xs text-muted">{t('liveVoicePushToTalkNote')}</p>}
      </div>

      {voice.pushToTalk && voice.status === 'live' && (
        <button
          type="button"
          aria-pressed={voice.holding}
          onPointerDown={(event) => {
            event.currentTarget.setPointerCapture?.(event.pointerId);
            voice.holdStart();
          }}
          onPointerUp={voice.holdEnd}
          onPointerCancel={voice.holdEnd}
          onContextMenu={(event) => event.preventDefault()}
          onKeyDown={(event) => onHoldKey(event, true)}
          onKeyUp={(event) => onHoldKey(event, false)}
          onBlur={voice.holdEnd}
          className={cn(
            'mt-3 flex min-h-16 w-full touch-none items-center justify-center gap-2 rounded-card text-base font-bold select-none',
            voice.holding ? 'bg-red text-white' : 'bg-navy text-white',
          )}
        >
          <Mic className="size-5" aria-hidden />
          {voice.holding ? t('liveVoiceHolding') : t('liveVoiceHold')}
        </button>
      )}

      {voice.latencyMs !== null && (
        <p className="mt-3 inline-flex rounded-full bg-cyan/10 px-3 py-1 text-xs font-semibold text-cyan-ink">
          {t('liveVoiceLatency', { seconds: (voice.latencyMs / 1000).toLocaleString(locale, { maximumFractionDigits: 1 }) })}
        </p>
      )}

      {voice.lines.length > 0 && (
        <ol aria-label={t('liveVoiceStart')} aria-live="polite" className="mt-3 max-h-64 space-y-2 overflow-y-auto">
          {voice.lines.map((line) => (
            <li key={line.id} className={cn('text-sm', !line.final && 'text-muted')}>
              <span className="font-semibold">{line.role === 'user' ? t('liveVoiceYou') : t('liveVoiceSaathi')}: </span>
              {line.text}
              {line.interrupted && <span aria-hidden> …</span>}
            </li>
          ))}
        </ol>
      )}

      {voice.problem && (
        <p role="alert" className="mt-3 text-sm text-red-ink">
          {t(PROBLEMS[voice.problem])}
        </p>
      )}

      {onUseWords && voice.userText && (
        <Button variant="secondary" size="sm" className="mt-3" onClick={() => onUseWords(voice.userText)}>
          {t('liveVoiceUseWords')}
        </Button>
      )}
    </section>
  );
}
