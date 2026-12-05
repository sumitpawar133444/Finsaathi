// Strict approvals (G4): a journey that would file, pay, lend or block answers with an approval, and nothing runs
// until the user has read the loan's Key Fact Statement, said the read-back aloud (checked by the server) and signed
// with a passkey on this device. Every figure is the server's string, only regrouped for display (AGENTS rule 1).

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, Fingerprint, Mic, ShieldAlert } from 'lucide-react';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';

import { ApiError } from '../api/client';
import { api } from '../api/endpoints';
import type { ApprovalView, AwaitingApproval, KeyFactStatement, Signed, SpokenCheck, SpokenReason } from '../api/types';
import { EvidenceNote } from '../components/domain';
import { Dialog } from '../components/feedback';
import { Button, ErrorState, Field, Input, Spinner, errorMessage } from '../components/ui';
import { useI18n } from '../i18n/I18nProvider';
import { formatInr, formatPct } from '../lib/format';
import { useMe } from '../state/session';
import { LiveVoicePanel } from '../voice/LiveVoicePanel';
import { useLiveVoice } from '../voice/useLiveVoice';
import { DEVICES_KEY, PASSKEY_PROBLEMS, isThisBrowser, registerPasskey, usePasskeySupport, webDevice } from './devices';
import { getPasskeyAssertion, passkeyProblem } from './webauthn';

const POLL_MS = 1500;

type Stage = 'owner' | 'kfs' | 'spoken' | 'signature' | 'approved' | 'executed' | 'cancelled' | 'expired';

/** `owner`: someone else (the account owner) has to approve this on their own device. */
function stageOf(view: ApprovalView, notMine: boolean): Stage {
  switch (view.status) {
    case 'awaiting_kfs':
      return notMine ? 'owner' : 'kfs';
    case 'awaiting_spoken':
      return notMine ? 'owner' : 'spoken';
    case 'awaiting_signature':
      return notMine ? 'owner' : 'signature';
    default:
      return view.status;
  }
}

const POLLED: Stage[] = ['owner', 'spoken', 'approved'];

const REASONS: Record<SpokenReason, string> = {
  ok: 'webApprovalMatched',
  no_approval_phrase: 'webApprovalReasonPhrase',
  negated: 'webApprovalReasonNegated',
  amount_missing: 'webApprovalReasonMissing',
  amount_extra: 'webApprovalReasonExtra',
};

type Run = (action: () => Promise<void>) => Promise<void>;

function KfsStep({ kfs, busy, onRead }: { kfs: KeyFactStatement | null; busy: boolean; onRead: () => void }) {
  const { t } = useI18n();
  const rows: Array<[string, string]> = kfs
    ? [
        [t('webKfsProduct'), kfs.product],
        [t('webKfsPrincipal'), formatInr(kfs.principal)],
        [t('webKfsRate'), formatPct(kfs.annual_rate_pct)],
        [t('webKfsTenure'), t('webKfsMonths', { months: kfs.months })],
        [t('webKfsEmi'), formatInr(kfs.emi)],
        [t('webKfsInterest'), formatInr(kfs.total_interest)],
        [t('webKfsFee'), formatInr(kfs.processing_fee)],
        [t('webKfsExtraCost'), formatInr(kfs.extra_cost)],
        [t('webKfsPaidTo'), kfs.disburse_to],
        [t('webKfsOffer'), kfs.offer_id],
      ]
    : [];
  return (
    <section aria-labelledby="kfs-title">
      <h3 id="kfs-title" className="text-lg font-bold">
        {t('webApprovalKfsTitle')}
      </h3>
      <p className="mt-1 text-sm text-muted">{t('webApprovalKfsIntro')}</p>
      {rows.length > 0 && (
        <table className="mt-3 w-full text-sm">
          <tbody className="divide-y divide-line">
            {rows.map(([label, value]) => (
              <tr key={label}>
                <th scope="row" className="py-2 pr-4 text-left font-normal text-muted">
                  {label}
                </th>
                <td className="tabular py-2 text-right font-semibold">{value}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {kfs?.offer_evidence && <EvidenceNote evidence={kfs.offer_evidence} className="mt-2" />}
      <Button className="mt-4 w-full" loading={busy} onClick={onRead}>
        {t('webApprovalKfsRead')}
      </Button>
    </section>
  );
}

function Said({ label, items }: { label: string; items: string[] }) {
  const { t } = useI18n();
  return (
    <div className="flex flex-wrap gap-x-2">
      <dt className="font-semibold">{label}: </dt>
      <dd>{items.length > 0 ? items.map((item) => formatInr(item)).join(', ') : t('webApprovalNothingHeard')}</dd>
    </div>
  );
}

function SpokenStep({
  view,
  busy,
  run,
  onChecked,
}: {
  view: ApprovalView;
  busy: boolean;
  run: Run;
  onChecked: (next?: ApprovalView) => void;
}) {
  const { t } = useI18n();
  const [check, setCheck] = useState<SpokenCheck | null>(null);
  const [voiceOpen, setVoiceOpen] = useState(false);
  const [typed, setTyped] = useState('');
  const voice = useLiveVoice({
    onApproval: (message) => {
      if (message.approval_id !== view.id) return;
      setCheck(message);
      onChecked();
    },
  });
  const amounts = view.amounts.map((amount) => formatInr(amount)).join(', ');
  const left = view.max_spoken_attempts - view.spoken_attempts;

  function closeVoice() {
    voice.stop();
    setVoiceOpen(false);
  }

  function submitTyped(event: FormEvent) {
    event.preventDefault();
    if (!typed.trim()) return;
    void run(async () => {
      const result = await api.sayApproval(view.id, typed.trim());
      setCheck(result);
      setTyped('');
      onChecked(result.approval);
    });
  }

  return (
    <section aria-labelledby="spoken-title">
      <h3 id="spoken-title" className="text-lg font-bold">
        {t('webApprovalSpokenTitle')}
      </h3>
      <p className="mt-1 text-sm text-muted">{t('webApprovalSpokenIntro')}</p>
      <p className="mt-3 rounded-xl bg-cyan/10 p-4 text-lg font-bold text-cyan-ink">
        {amounts ? t('webApprovalSay', { amounts }) : t('webApprovalSayPhrase')}
      </p>
      <p className="mt-2 text-sm text-muted">{t('webApprovalAttemptsLeft', { count: left })}</p>

      {check && !check.matched && (
        <div role="alert" className="mt-3 rounded-xl bg-amber-soft p-4 text-sm text-amber-ink">
          <p className="font-semibold">{t(REASONS[check.reason])}</p>
          <dl className="mt-2 space-y-1">
            <Said label={t('webApprovalHeard')} items={check.heard} />
            {check.missing.length > 0 && <Said label={t('webApprovalMissing')} items={check.missing} />}
            {check.extra.length > 0 && <Said label={t('webApprovalExtra')} items={check.extra} />}
          </dl>
        </div>
      )}

      {!voice.supported ? (
        <p className="mt-3 text-sm text-muted">{t('webApprovalVoiceUnavailable')}</p>
      ) : voiceOpen ? (
        <LiveVoicePanel voice={voice} onClose={closeVoice} />
      ) : (
        <Button
          className="mt-4 w-full"
          icon={<Mic className="size-4" aria-hidden />}
          onClick={() => {
            setVoiceOpen(true);
            void voice.start();
          }}
        >
          {t('webApprovalTalk')}
        </Button>
      )}

      {import.meta.env.DEV && (
        <form onSubmit={submitTyped} className="mt-4 space-y-2 rounded-xl border border-dashed border-line p-3">
          <Field label={t('webApprovalTypeLabel')}>
            {(props) => <Input {...props} value={typed} onChange={(event) => setTyped(event.target.value)} />}
          </Field>
          <Button type="submit" variant="secondary" size="sm" loading={busy} disabled={!typed.trim()}>
            {t('webApprovalTypeCheck')}
          </Button>
        </form>
      )}
    </section>
  );
}

function SignStep<T>({
  approvalId,
  busy,
  run,
  onSigned,
}: {
  approvalId: string;
  busy: boolean;
  run: Run;
  onSigned: (signed: Signed<T>) => void;
}) {
  const { t } = useI18n();
  const queryClient = useQueryClient();
  const supported = usePasskeySupport();
  const devices = useQuery({ queryKey: DEVICES_KEY, queryFn: api.approvalDevices, enabled: supported === true });
  const [offerNew, setOfferNew] = useState(false);

  if (supported === false) {
    return (
      <p role="alert" className="rounded-xl bg-red-soft p-4 text-sm font-semibold text-red-ink">
        {t('webApprovalPasskeyUnsupported')}
      </p>
    );
  }
  if (supported === null || devices.isPending) return <Spinner />;
  if (devices.isError) return <ErrorState error={devices.error} onRetry={() => void devices.refetch()} />;
  const device = webDevice(devices.data);

  const create = () =>
    run(async () => {
      await registerPasskey();
      await queryClient.invalidateQueries({ queryKey: DEVICES_KEY });
      setOfferNew(false);
    });

  const sign = (deviceId: string) =>
    run(async () => {
      const challenge = await api.approvalChallenge(approvalId, deviceId);
      if (!challenge.webauthn) throw new DOMException('This key is not a passkey.', 'NotSupportedError');
      try {
        const credential = await getPasskeyAssertion(challenge.webauthn);
        onSigned(await api.signApproval<T>(approvalId, deviceId, challenge.challenge, credential));
      } catch (error) {
        if (passkeyProblem(error)) setOfferNew(true);
        throw error;
      }
    });

  return (
    <section aria-labelledby="passkey-title">
      <h3 id="passkey-title" className="text-lg font-bold">
        {t('webApprovalPasskeyTitle')}
      </h3>
      <p className="mt-1 text-sm text-muted">{device ? t('webApprovalPasskeyIntro') : t('webApprovalPasskeyNone')}</p>
      <div className="mt-4 flex flex-col gap-2">
        {device && (
          <Button size="lg" loading={busy} icon={<Fingerprint className="size-5" aria-hidden />} onClick={() => void sign(device.id)}>
            {t('webApprovalPasskeySign')}
          </Button>
        )}
        {(!device || offerNew || !isThisBrowser(device)) && (
          <Button variant={device ? 'secondary' : 'primary'} size={device ? 'md' : 'lg'} loading={busy} onClick={() => void create()}>
            {t('webApprovalPasskeyCreate')}
          </Button>
        )}
      </div>
    </section>
  );
}

export function ApprovalSheet<T>({
  approval,
  onDone,
  onClose,
  onRestart,
}: {
  approval: ApprovalView;
  /** The journey's result once carried out; null when it was approved elsewhere (fetch the page again). */
  onDone: (result: T | null) => void;
  onClose: () => void;
  /** Asks the journey for a new approval after this one was cancelled or expired. */
  onRestart?: () => void;
}) {
  const { t } = useI18n();
  const me = useMe();
  const [view, setView] = useState(approval);
  const [notMine, setNotMine] = useState(approval.required_approver_user_id !== me.id);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ stage: Stage; text: string } | null>(null);
  const latest = useRef(0);
  const stage = stageOf(view, notMine);

  /** Keeps only the newest answer, so a slow poll cannot undo a later step. */
  const track = useCallback(async (next: ApprovalView | Promise<ApprovalView>) => {
    const n = (latest.current += 1);
    const value = await next;
    if (n === latest.current) setView(value);
  }, []);
  const refresh = useCallback(() => track(api.approval(approval.id)).catch(() => undefined), [approval.id, track]);

  const polling = POLLED.includes(stage);
  useEffect(() => {
    if (!polling) return;
    const timer = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(timer);
  }, [polling, refresh]);

  function fail(error: unknown) {
    if (error instanceof ApiError && error.code === 'approver_mismatch') {
      setNotMine(true);
      return;
    }
    if (error instanceof ApiError && (error.code === 'approval_state' || error.code === 'kfs_required')) void refresh();
    const kind = passkeyProblem(error);
    setProblem({ stage, text: kind ? t(PASSKEY_PROBLEMS[kind]) : errorMessage(error, t('errorGeneric')) });
  }

  const run: Run = async (action) => {
    setBusy(true);
    setProblem(null);
    try {
      await action();
    } catch (error) {
      fail(error);
    } finally {
      setBusy(false);
    }
  };

  const steps: Stage[] = view.needs_kfs ? ['kfs', 'spoken', 'signature'] : ['spoken', 'signature'];
  const step = steps.indexOf(stage) + 1;

  return (
    <Dialog open onClose={stage === 'executed' ? () => onDone(null) : onClose} title={t('webApprovalTitle')} wide>
      <div className="space-y-4">
        {step > 0 && <p className="text-xs font-semibold tracking-wide text-muted uppercase">{t('webApprovalStep', { step, steps: steps.length })}</p>}
        {(step > 0 || stage === 'owner') && (
          <div>
            <h3 className="text-sm font-semibold text-muted">{t('webApprovalReadBack')}</h3>
            <p className="mt-1 rounded-xl bg-card p-4 text-navy">{view.read_back}</p>
          </div>
        )}

        {stage === 'kfs' && <KfsStep kfs={view.kfs} busy={busy} onRead={() => void run(() => track(api.acknowledgeKfs(view.id)))} />}
        {stage === 'spoken' && (
          <SpokenStep view={view} busy={busy} run={run} onChecked={(next) => void (next ? track(next) : refresh())} />
        )}
        {stage === 'signature' && (
          <SignStep<T> approvalId={view.id} busy={busy} run={run} onSigned={(signed) => onDone(signed.result)} />
        )}

        {stage === 'owner' && (
          <p role="status" className="flex items-start gap-3 rounded-xl bg-amber-soft p-4 font-semibold text-amber-ink">
            <ShieldAlert className="mt-0.5 size-5 shrink-0" aria-hidden />
            {t('webApprovalOtherApprover')}
          </p>
        )}
        {stage === 'approved' && (
          <p role="status" className="font-semibold">
            {t('webApprovalApproving')}
          </p>
        )}
        {stage === 'executed' && (
          <>
            <p role="status" className="flex items-center gap-2 font-semibold text-green-ink">
              <CheckCircle2 className="size-5" aria-hidden />
              {t('webApprovalDone')}
            </p>
            <Button onClick={() => onDone(null)}>{t('webApprovalOk')}</Button>
          </>
        )}
        {(stage === 'cancelled' || stage === 'expired') && (
          <>
            <p role="alert" className="rounded-xl bg-red-soft p-4 font-semibold text-red-ink">
              {stage === 'cancelled' ? t('webApprovalCancelled') : t('webApprovalExpired')}
            </p>
            {onRestart && <Button onClick={onRestart}>{t('webApprovalStartAgain')}</Button>}
          </>
        )}

        {problem?.stage === stage && (
          <p role="alert" className="text-sm font-semibold text-red-ink">
            {problem.text}
          </p>
        )}
      </div>
    </Dialog>
  );
}

/**
 * Takes a journey's answer: shows its result when nothing needed approving, otherwise opens the approval sheet and
 * shows the result once the approval has run. Render `sheet` in the page.
 */
export function useApproval<T>(onResult: (result: T) => void, onRestart?: () => void) {
  const queryClient = useQueryClient();
  const [pending, setPending] = useState<ApprovalView | null>(null);
  return {
    take(response: AwaitingApproval<T>) {
      if (response.approval) setPending(response.approval);
      else onResult(response);
    },
    sheet: pending && (
      <ApprovalSheet<T>
        key={pending.id}
        approval={pending}
        onClose={() => setPending(null)}
        onDone={(result) => {
          setPending(null);
          if (result === null) void queryClient.invalidateQueries();
          else onResult(result);
        }}
        onRestart={
          onRestart &&
          (() => {
            setPending(null);
            onRestart();
          })
        }
      />
    ),
  };
}
