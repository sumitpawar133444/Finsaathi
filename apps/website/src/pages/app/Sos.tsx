import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Camera, Check, Loader2, Mic, Square, X } from 'lucide-react';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { ApiError } from '../../api/client';
import { api } from '../../api/endpoints';
import { Button, Card, Field, PageHeader, Textarea, cn, errorMessage, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { canActFor, ownerLabel } from '../../lib/family';
import { useActingFor } from '../../state/actingFor';

type Recorder = { recorder: MediaRecorder; chunks: Blob[]; stream: MediaStream };

function useVoice(onText: (text: string) => void) {
  const { t, locale } = useI18n();
  const [state, setState] = useState<'idle' | 'listening' | 'transcribing'>('idle');
  const [error, setError] = useState<string | null>(null);
  const active = useRef<Recorder | null>(null);
  const supported = typeof window !== 'undefined' && 'MediaRecorder' in window && !!navigator.mediaDevices?.getUserMedia;

  useEffect(() => () => active.current?.stream.getTracks().forEach((track) => track.stop()), []);

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      recorder.ondataavailable = (event) => event.data.size && chunks.push(event.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setState('transcribing');
        try {
          const transcript = await api.transcribe(new Blob(chunks, { type: recorder.mimeType || 'audio/webm' }), locale);
          onText(transcript.text);
        } catch (failure) {
          setError(errorMessage(failure, t('errorGeneric')));
        } finally {
          setState('idle');
        }
      };
      active.current = { recorder, chunks, stream };
      recorder.start();
      setState('listening');
    } catch {
      setError(t('micDenied'));
    }
  }

  function stop() {
    active.current?.recorder.stop();
    active.current = null;
  }

  return { supported, state, error, start, stop };
}

const STEPS = ['analysingPolicy', 'analysingEstimate', 'analysingCash', 'analysingOptions'];

function Analysing() {
  const { t } = useI18n();
  const [done, setDone] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setDone((value) => Math.min(STEPS.length - 1, value + 1)), 700);
    return () => clearInterval(timer);
  }, []);
  return (
    <Card className="animate-rise">
      <h2 className="text-xl font-bold" role="status">
        {t('analysingTitle')}
      </h2>
      <ol className="mt-5 space-y-3">
        {STEPS.map((step, i) => (
          <li key={step} className={cn('flex items-center gap-3', i > done && 'text-muted')}>
            {i < done ? (
              <Check className="size-5 text-green" aria-hidden />
            ) : i === done ? (
              <Loader2 className="size-5 animate-spin text-cyan-dark" aria-hidden />
            ) : (
              <span className="size-5 rounded-full border-2 border-line" aria-hidden />
            )}
            {t(step)}
          </li>
        ))}
      </ol>
    </Card>
  );
}

export function Sos() {
  const { t } = useI18n();
  useTitle(t('moneySos'));
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [params] = useSearchParams();
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const people = canActFor(family.data?.member_of ?? []);
  const acting = useActingFor();

  const [forWhom, setForWhom] = useState<string>(params.get('for') ?? acting.selected);
  const [text, setText] = useState('');
  const [fromVoice, setFromVoice] = useState(false);
  const [photo, setPhoto] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<ApiError | Error | null>(null);
  const voice = useVoice((heard) => {
    setText(heard);
    setFromVoice(true);
  });

  useEffect(() => {
    setForWhom(params.get('for') ?? acting.selected);
  }, [params, acting.selected]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (text.trim().length < 3) return;
    setBusy(true);
    setProblem(null);
    try {
      const created = await api.openCase(text.trim(), forWhom === 'me' ? null : forWhom);
      if (photo) {
        try {
          await api.addCaseDocument(created.id, photo, 'estimate');
        } catch {
          // The plan stands without the photo; the case page lets the user retry from the vault.
        }
      }
      queryClient.setQueryData(['case', created.id], created);
      void queryClient.invalidateQueries({ queryKey: ['cases'] });
      navigate(`/app/cases/${created.id}`);
    } catch (failure) {
      setProblem(failure instanceof Error ? failure : new Error(String(failure)));
      setBusy(false);
    }
  }

  if (busy) return <Analysing />;

  const code = problem instanceof ApiError ? problem.code : undefined;

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title={t('moneySos')} description={t('sosIntro')} />
      <form onSubmit={submit} className="space-y-6">
        <Card>
          <fieldset>
            <legend className="text-lg font-bold">{t('forWhom')}</legend>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {[{ id: 'me', label: t('forMe'), sub: t('forMeSub') }, ...people.map((row) => ({
                id: row.owner?.user_id ?? row.id,
                label: ownerLabel(row),
                sub: t('relationOf', { relation: row.relation }),
              }))].map((option) => (
                <label
                  key={option.id}
                  className={cn(
                    'flex cursor-pointer items-center gap-3 rounded-xl p-4 ring-1 transition-colors',
                    forWhom === option.id ? 'bg-cyan/10 ring-2 ring-cyan-dark' : 'ring-line hover:bg-card',
                  )}
                >
                  <input
                    type="radio"
                    name="for"
                    value={option.id}
                    checked={forWhom === option.id}
                    onChange={() => setForWhom(option.id)}
                    className="size-4 accent-cyan-dark"
                  />
                  <span>
                    <span className="block font-semibold">{option.label}</span>
                    <span className="text-sm text-muted">{option.sub}</span>
                  </span>
                </label>
              ))}
            </div>
            {people.length === 0 && family.data && (
              <p className="mt-3 text-sm text-muted">
                {t('sosNoFamily')}{' '}
                <Link to="/app/family" className="font-semibold text-cyan-ink">
                  {t('familyTitle')}
                </Link>
              </p>
            )}
          </fieldset>
        </Card>

        <Card>
          <Field label={t('sosPrompt')} hint={fromVoice ? t('transcriptCheck') : t('sosHint')}>
            {(props) => (
              <Textarea
                {...props}
                value={text}
                onChange={(event) => setText(event.target.value)}
                placeholder={t('sosHint')}
                rows={4}
                required
              />
            )}
          </Field>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {voice.supported &&
              (voice.state === 'listening' ? (
                <Button variant="danger" onClick={voice.stop} icon={<Square className="size-4" aria-hidden />}>
                  {t('micStop')}
                </Button>
              ) : (
                <Button
                  variant="secondary"
                  onClick={() => void voice.start()}
                  loading={voice.state === 'transcribing'}
                  icon={<Mic className="size-4" aria-hidden />}
                >
                  {voice.state === 'transcribing' ? t('transcribing') : t('micStart')}
                </Button>
              ))}
            {photo ? (
              <span className="inline-flex items-center gap-2 rounded-full bg-green-soft px-3 py-2 text-sm font-semibold text-green-ink">
                <Check className="size-4" aria-hidden />
                {t('photoAdded')}
                <button type="button" onClick={() => setPhoto(null)} aria-label={t('removePhoto')} className="rounded-full p-0.5 hover:bg-white/60">
                  <X className="size-4" aria-hidden />
                </button>
              </span>
            ) : (
              <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-full px-4 font-semibold ring-1 ring-line hover:bg-card">
                <Camera className="size-4" aria-hidden />
                {t('addPhoto')}
                <input
                  type="file"
                  accept="image/jpeg,image/png,application/pdf"
                  capture="environment"
                  className="sr-only"
                  onChange={(event) => setPhoto(event.target.files?.[0] ?? null)}
                />
              </label>
            )}
          </div>
          {voice.state === 'listening' && (
            <p role="status" className="mt-3 flex items-center gap-2 text-sm font-semibold text-red-ink">
              <span className="size-2.5 animate-pulse rounded-full bg-red" aria-hidden />
              {t('listening')}
            </p>
          )}
          {voice.error && <p className="mt-3 text-sm text-red-ink">{voice.error}</p>}
        </Card>

        {problem && (
          <div role="alert" className="rounded-card bg-red-soft p-5 text-red-ink">
            <p className="font-semibold">{errorMessage(problem, t('errorGeneric'))}</p>
            {code === 'consent_required' && (
              <p className="mt-2 text-sm">
                {t('needsConsent')}{' '}
                <Link to="/app/consents" className="font-semibold underline">
                  {t('linkNow')}
                </Link>
              </p>
            )}
          </div>
        )}

        <Button type="submit" variant="sos" size="lg" className="w-full" disabled={text.trim().length < 3}>
          {t('getPlan')}
        </Button>
      </form>
    </div>
  );
}
