// "Listen" (M15): reads Saathi's text aloud through POST /speech/speak and plays the returned audio from an object URL.
// One clip plays at a time on the page; pressing again stops it. Asks for voice consent first (voiceConsent.ts).

import { LoaderCircle, Square, Volume2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

import { api } from '../api/endpoints';
import { DsButton, icSm } from '../ds';
import { useI18n } from '../i18n/I18nProvider';
import { useToast } from './feedback';
import { errorMessage } from './ui';
import { useVoiceConsent } from './voiceConsent';

/** The longest text POST /speech/speak takes. */
export const MAX_SPOKEN_CHARS = 1500;

let playing: { stop: () => void } | null = null;

export function ListenButton({ text }: { text: string }) {
  const { t, locale } = useI18n();
  const consent = useVoiceConsent();
  const notify = useToast();
  const [state, setState] = useState<'idle' | 'loading' | 'playing'>('idle');
  const clip = useRef<{ stop: () => void } | null>(null);

  useEffect(() => () => clip.current?.stop(), []);

  async function toggle() {
    if (state === 'playing') {
      clip.current?.stop();
      return;
    }
    if (state === 'loading' || !(await consent.ask())) return;
    setState('loading');
    try {
      const blob = await api.speak(text.slice(0, MAX_SPOKEN_CHARS), locale, true);
      playing?.stop();
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      const handle = {
        stop() {
          audio.pause();
          audio.onended = null;
          audio.onerror = null;
          URL.revokeObjectURL(url);
          if (playing === handle) playing = null;
          if (clip.current === handle) {
            clip.current = null;
            setState('idle');
          }
        },
      };
      audio.onended = () => handle.stop();
      audio.onerror = () => handle.stop();
      playing = clip.current = handle;
      setState('playing');
      await audio.play();
    } catch (failure) {
      clip.current?.stop();
      setState('idle');
      notify(errorMessage(failure, t('errorGeneric')), 'bad');
    }
  }

  const label = state === 'playing' ? t('webVoiceStop') : t('webVoiceListen');
  return (
    <DsButton
      variant="ghost"
      size="sm"
      className="px-3!"
      aria-pressed={state === 'playing'}
      aria-busy={state === 'loading'}
      title={state === 'playing' ? t('webVoiceStopHint') : t('webVoiceListenHint')}
      disabled={state === 'loading'}
      onClick={() => void toggle()}
      icon={
        state === 'loading' ? (
          <LoaderCircle {...icSm} className="motion-safe:animate-spin" />
        ) : state === 'playing' ? (
          <Square {...icSm} />
        ) : (
          <Volume2 {...icSm} />
        )
      }
    >
      {label}
    </DsButton>
  );
}
