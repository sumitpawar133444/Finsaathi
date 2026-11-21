// Speak instead of type: records in the browser and sends the audio to POST /speech/transcribe. Shared by Money SOS
// and the Saathi chat. Asks for voice consent first (voiceConsent.ts) and stops at 30 seconds, the speech service's
// limit for one clip.

import { useEffect, useRef, useState } from 'react';

import { api } from '../api/endpoints';
import { useI18n } from '../i18n/I18nProvider';
import { errorMessage } from './ui';
import { useVoiceConsent } from './voiceConsent';

type Recorder = { recorder: MediaRecorder; chunks: Blob[]; stream: MediaStream; timer: number };

export const MAX_RECORDING_MS = 30_000;

export function useVoice(onText: (text: string) => void) {
  const { t, locale } = useI18n();
  const consent = useVoiceConsent();
  const [state, setState] = useState<'idle' | 'listening' | 'transcribing'>('idle');
  const [error, setError] = useState<string | null>(null);
  const active = useRef<Recorder | null>(null);
  const supported = typeof window !== 'undefined' && 'MediaRecorder' in window && !!navigator.mediaDevices?.getUserMedia;

  useEffect(
    () => () => {
      if (!active.current) return;
      window.clearTimeout(active.current.timer);
      active.current.stream.getTracks().forEach((track) => track.stop());
    },
    [],
  );

  async function start() {
    setError(null);
    if (!(await consent.ask())) {
      setError(t('webVoiceConsentDeclined'));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setState('transcribing');
        try {
          const audio = new Blob(chunks, { type: recorder.mimeType || 'audio/webm' });
          const transcript = await api.transcribe(audio, locale, true);
          onText(transcript.text);
        } catch (failure) {
          setError(errorMessage(failure, t('errorGeneric')));
        } finally {
          setState('idle');
        }
      };
      const timer = window.setTimeout(stop, MAX_RECORDING_MS);
      active.current = { recorder, chunks, stream, timer };
      recorder.start();
      setState('listening');
    } catch {
      setError(t('micDenied'));
    }
  }

  function stop() {
    if (!active.current) return;
    window.clearTimeout(active.current.timer);
    active.current.recorder.stop();
    active.current = null;
  }

  return { supported, state, error, start, stop };
}
