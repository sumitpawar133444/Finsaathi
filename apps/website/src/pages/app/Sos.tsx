import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Camera, Check, Loader2, Mic, X } from 'lucide-react';
import { useEffect, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router';

import { ApiError } from '../../api/client';
import { api } from '../../api/endpoints';
import { Button, Card, Field, PageHeader, Textarea, cn, errorMessage, useTitle } from '../../components/ui';
import { useI18n } from '../../i18n/I18nProvider';
import { canActFor, ownerLabel } from '../../lib/family';
import { useActingFor } from '../../state/actingFor';
import { LiveVoicePanel } from '../../voice/LiveVoicePanel';
import { useLiveVoice } from '../../voice/useLiveVoice';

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
  // The Saathi chat hands over what the user already said (`?text=`).
  const [text, setText] = useState(() => params.get('text') ?? '');
  const [fromVoice, setFromVoice] = useState(false);
  const [photo, setPhoto] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<ApiError | Error | null>(null);
  const voice = useLiveVoice();
  const [voiceOpen, setVoiceOpen] = useState(false);

  function closeVoice() {
    voice.stop();
    setVoiceOpen(false);
  }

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
            {voice.supported && !voiceOpen && (
              <Button
                variant="secondary"
                onClick={() => {
                  setVoiceOpen(true);
                  void voice.start();
                }}
                icon={<Mic className="size-4" aria-hidden />}
              >
                {t('liveVoiceStart')}
              </Button>
            )}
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
          {voiceOpen && (
            <LiveVoicePanel
              voice={voice}
              onClose={closeVoice}
              onUseWords={(words) => {
                setText(words);
                setFromVoice(true);
                closeVoice();
              }}
            />
          )}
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
