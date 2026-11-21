// /app/assistant and /app/assistant/:id: the Saathi chat (M9, docs/V1_TO_V2_PARITY.md §7). Any money worry in,
// Saathi's reply out, with the screen that handles it. Replies, figures and their sources are the API's own
// (core/assistant); this page only shows them (AGENTS rules 1 and 2).

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { GraduationCap, History, Mic, Pencil, Plus, SendHorizontal, ShieldCheck, Square, Trash2 } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode, type RefObject } from 'react';
import { Link, useNavigate, useParams } from 'react-router';

import { api } from '../../api/endpoints';
import type {
  AffordCardData,
  CashflowCardData,
  ChatCard,
  ChatMessage as Message,
  Conversation,
  ConversationSummary,
  CreditCardData,
  GoalDraftCardData,
  InsightsCardData,
  LoanCompareCardData,
  NetWorthCardData,
  ReadinessCardData,
  ScenarioCardData,
  SubscriptionsCardData,
  WhatIfCardData,
} from '../../api/types';
import { FactList, Linkified } from '../../components/domain';
import { useConfirm, useToast } from '../../components/feedback';
import { ListenButton } from '../../components/ListenButton';
import { goalIcon, useGoalTypeLabel } from '../../components/goalLook';
import {
  CompactQuoteList,
  Disclaimer,
  GoalImpactLine,
  STATUS_TONE,
  loanFactFormat,
  useLoanCategoryLabel,
  useRange,
  useScenarioTitle,
} from '../../components/loanLook';
import { CoachDisclosure, ModellingLabel, planHref, useMonthsChange } from '../../components/planLook';
import { SUBSCRIPTION_TONE, useSubscriptionWords } from '../../components/subscriptionLook';
import { ErrorState, Skeleton, errorMessage, useTitle } from '../../components/ui';
import { useVoice } from '../../components/useVoice';
import {
  ChatMessage,
  DsButton,
  Panel,
  ReadinessRing,
  SideDrawer,
  StatusPill,
  cx,
  dsButton,
  icSm,
  useMediaQuery,
  useReducedMotion,
} from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { formatDate, formatInr, formatMonth } from '../../lib/format';
import { actionPath } from './assistantRoutes';

const STARTERS = ['webChatStarterCar', 'webChatStarterSalary', 'webChatStarterHospital', 'webChatStarterScam'];
const LIST_KEY = ['assistant-conversations'] as const;
/** Replies whose facts are rates, shares and rupee amounts (core/loans/service.py). */
const LOAN_INTENTS = new Set(['afford', 'loan']);
const conversationKey = (id: string | undefined) => ['assistant-conversation', id] as const;

const CHIP =
  'inline-flex touch items-center rounded-full border border-mist bg-surface px-4 py-2 text-left text-[14.5px] font-semibold text-ink transition-colors hover:border-cyan-ink hover:bg-cyan-wash disabled:opacity-50';

/** A message waiting for Saathi's reply, or one that failed to send. */
interface Outbox {
  text: string;
  conversationId: string | undefined;
  error?: unknown;
}

export function Assistant() {
  const { t } = useI18n();
  useTitle(t('webChatTitle'));
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const reducedMotion = useReducedMotion();
  const narrow = useMediaQuery('(max-width: 900px)');
  const [panelOpen, setPanelOpen] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [outbox, setOutbox] = useState<Outbox | null>(null);
  const [announcement, setAnnouncement] = useState('');
  const composer = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const panelId = useId();

  const conversation = useQuery({
    queryKey: conversationKey(id),
    queryFn: () => api.conversation(id!),
    enabled: !!id,
  });

  const send = useMutation({
    mutationFn: (item: Outbox) =>
      api.sendMessage(item.conversationId ? { text: item.text, conversation_id: item.conversationId } : { text: item.text }),
    onSuccess: (turn, item) => {
      queryClient.setQueryData<Conversation>(conversationKey(turn.conversation.id), (old) => ({
        ...turn.conversation,
        messages: [...(old?.messages ?? []), turn.user, turn.reply],
      }));
      void queryClient.invalidateQueries({ queryKey: LIST_KEY });
      setAnnouncement(t('webChatLiveReply', { text: turn.reply.text }));
      // A new conversation keeps its first message on screen until the page has moved to it (the effect below).
      if (item.conversationId) setOutbox(null);
      else navigate(`/app/assistant/${turn.conversation.id}`);
    },
    onError: (error, item) => setOutbox({ ...item, error }),
  });

  useEffect(() => {
    if (id) setOutbox((current) => (current && current.conversationId === undefined && current.error === undefined ? null : current));
  }, [id]);

  const messages = id ? (conversation.data?.messages ?? []) : [];
  const queued = outbox && outbox.conversationId === id ? outbox : null;
  const ready = !id || conversation.isSuccess;

  /** Sends `raw` as the next message; false when it can't go yet (nothing typed, or a reply is on its way). */
  function submit(raw: string): boolean {
    const text = raw.trim();
    composer.current?.focus();
    if (!text || send.isPending || !ready) return false;
    const item = { text, conversationId: id };
    setOutbox(item);
    send.mutate(item);
    return true;
  }

  function retry() {
    if (!queued || send.isPending) return;
    const item = { text: queued.text, conversationId: queued.conversationId };
    setOutbox(item);
    send.mutate(item);
    composer.current?.focus();
  }

  function startNew() {
    setDrawerOpen(false);
    if (id) navigate('/app/assistant');
    composer.current?.focus();
  }

  useEffect(() => {
    if (messages.length === 0 && !queued) return;
    end.current?.scrollIntoView?.({ block: 'end', behavior: reducedMotion ? 'auto' : 'smooth' });
  }, [messages.length, queued?.text, queued?.error, send.isPending, reducedMotion]);

  const latestSaathi = messages.length > 0 && messages[messages.length - 1].role === 'saathi' ? messages[messages.length - 1].id : null;
  const showPanel = !narrow && panelOpen;
  const historyOpen = narrow ? drawerOpen : panelOpen;

  return (
    <div>
      <header className="mb-5 flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1 basis-60">
          <h1 className="font-display text-[32px] leading-[1.1] font-[650] wdth-86 max-tabs:text-[26px]">{t('webChatTitle')}</h1>
          <p className="mt-1 text-sm text-slate">{t('webChatIntro')}</p>
        </div>
        <DsButton variant="ghost" size="sm" icon={<Plus {...icSm} />} onClick={startNew}>
          {t('webChatNew')}
        </DsButton>
        <DsButton
          variant="ghost"
          size="sm"
          icon={<History {...icSm} />}
          aria-expanded={historyOpen}
          aria-controls={showPanel ? panelId : undefined}
          onClick={() => (narrow ? setDrawerOpen(true) : setPanelOpen((open) => !open))}
        >
          {narrow ? t('webChatHistory') : panelOpen ? t('webChatHistoryHide') : t('webChatHistoryShow')}
        </DsButton>
      </header>

      <div className={cx('grid items-start gap-6', showPanel && 'grid-cols-[minmax(0,1fr)_280px]')}>
        <div className="min-w-0">
          {!id && !queued ? (
            <Greeting onPick={submit} />
          ) : conversation.isError ? (
            <ErrorState error={conversation.error} onRetry={() => void conversation.refetch()} />
          ) : id && conversation.isPending ? (
            <div className="grid gap-4" aria-busy="true">
              <Skeleton className="ml-auto h-12 w-2/3" />
              <Skeleton className="h-24 w-3/4" />
            </div>
          ) : (
            <ol aria-label={t('webChatThread')} className="grid gap-5">
              {messages.map((message) => (
                <MessageItem key={message.id} message={message} latest={message.id === latestSaathi && !queued} onReply={submit} />
              ))}
              {queued && (
                <li className="flex flex-col items-end gap-1">
                  <span className="sr-only">{t('webChatYouSaid')}: </span>
                  <ChatMessage from="me">
                    <p className="break-words whitespace-pre-wrap">{queued.text}</p>
                  </ChatMessage>
                  {queued.error !== undefined && <span className="text-xs font-semibold text-red-ink">{t('webChatNotSent')}</span>}
                </li>
              )}
            </ol>
          )}

          {send.isPending && queued && <Typing />}
          {queued?.error !== undefined && !send.isPending && (
            <div role="alert" className="mt-4 flex flex-wrap items-center gap-3 rounded-panel bg-red-wash p-4 text-red-ink">
              <p className="min-w-0 flex-1 basis-56 text-sm">
                <b className="block">{t('webChatFailed')}</b>
                {errorMessage(queued.error, t('errorGeneric'))}
              </p>
              <DsButton variant="ghost" size="sm" className="bg-surface" onClick={retry}>
                {t('webChatRetry')}
              </DsButton>
            </div>
          )}
          <div ref={end} />

          <p className="sr-only" aria-live="polite">
            {announcement}
          </p>

          <Composer inputRef={composer} onSend={submit} busy={send.isPending} />
        </div>

        {showPanel && (
          <aside
            id={panelId}
            aria-labelledby={`${panelId}-title`}
            className="sticky top-[92px] max-h-[calc(100dvh-120px)] overflow-y-auto rounded-panel border border-mist bg-surface p-3"
          >
            <h2 id={`${panelId}-title`} className="px-2 pt-1 pb-2 text-panel-title font-[650]">
              {t('webChatHistory')}
            </h2>
            <ConversationList currentId={id} />
          </aside>
        )}
      </div>

      {narrow && (
        <SideDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} title={t('webChatHistory')}>
          <ConversationList currentId={id} onOpen={() => setDrawerOpen(false)} />
        </SideDrawer>
      )}
    </div>
  );
}

// --- the thread -------------------------------------------------------------------------------------------------

function SaathiMark() {
  return (
    <span className="mt-0.5 grid size-8 shrink-0 place-items-center rounded-full bg-cyan text-night" aria-hidden>
      <ShieldCheck size={16} strokeWidth={2} />
    </span>
  );
}

function Greeting({ onPick }: { onPick: (text: string) => boolean }) {
  const { t } = useI18n();
  return (
    <section className="flex items-start gap-3 rounded-panel border border-mist bg-surface p-5 max-narrow:p-4">
      <SaathiMark />
      <div className="min-w-0 flex-1">
        <h2 className="font-display text-[22px] font-[650] wdth-86">{t('webChatGreetingTitle')}</h2>
        <p className="mt-1 text-app-body text-slate">{t('webChatGreetingBody')}</p>
        <div role="group" aria-label={t('webChatStarters')} className="mt-4 flex flex-wrap gap-2">
          {STARTERS.map((key) => (
            <button key={key} type="button" className={CHIP} onClick={() => onPick(t(key))}>
              {t(key)}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

function MessageItem({ message, latest, onReply }: { message: Message; latest: boolean; onReply: (text: string) => boolean }) {
  const { t } = useI18n();
  if (message.role === 'user') {
    return (
      <li className="flex flex-col items-end">
        <span className="sr-only">{t('webChatYouSaid')}: </span>
        <ChatMessage from="me">
          <p className="break-words whitespace-pre-wrap">{message.text}</p>
        </ChatMessage>
      </li>
    );
  }
  const opens = message.actions.flatMap((action) => {
    const to = actionPath(action);
    return to ? [{ action, to }] : [];
  });
  const replies = message.actions.filter((action) => action.kind === 'reply' && action.reply);
  return (
    <li className="flex items-start gap-2.5">
      <SaathiMark />
      <div className="flex min-w-0 flex-1 flex-col items-start gap-3">
        <span className="sr-only">{t('webChatSaathiSaid')}: </span>
        <ChatMessage from="saathi">
          <p className="break-words whitespace-pre-wrap">
            <Linkified text={message.text} />
          </p>
        </ChatMessage>
        <ListenButton text={message.text} />
        {message.intent === 'investment_advice' && (
          <p className="flex max-w-[560px] items-start gap-2 rounded-tile bg-paper px-3 py-2 text-app-label text-slate">
            <GraduationCap {...icSm} className="mt-px shrink-0 text-cyan-ink" />
            {t('webCoachEducationNote')}
          </p>
        )}
        {message.card && <ChatCardView card={message.card} />}
        {/* The scenario card already carries the same disclosure next to its "Modelling, not advice" label. */}
        {message.card?.type !== 'scenario' && <CoachDisclosure disclosure={message.disclosure} className="max-w-[560px]" />}
        {opens.length > 0 && (
          <div className="flex flex-wrap gap-2">
            {opens.map(({ action, to }, i) => (
              <Link
                key={`${action.route}-${i}`}
                to={to}
                className={dsButton(action.route === 'sos' ? 'sos' : i === 0 ? 'ink' : 'ghost', 'sm', 'h-auto! min-h-11 py-2 whitespace-normal')}
              >
                {action.label}
              </Link>
            ))}
          </div>
        )}
        {latest && replies.length > 0 && (
          <div role="group" aria-label={t('webChatQuickReplies')} className="flex flex-wrap gap-2">
            {replies.map((action, i) => (
              <button key={i} type="button" className={CHIP} onClick={() => onReply(action.reply!)}>
                {action.label}
              </button>
            ))}
          </div>
        )}
        {message.facts.length > 0 && (
          <details className="w-full max-w-[560px] rounded-panel border border-mist bg-surface px-4 py-2 text-sm">
            <summary className="cursor-pointer py-1.5 font-semibold text-cyan-ink">{t('webChatSources', { count: message.facts.length })}</summary>
            <FactList facts={message.facts} format={LOAN_INTENTS.has(message.intent ?? '') ? loanFactFormat : undefined} />
          </details>
        )}
      </div>
    </li>
  );
}

function Typing() {
  const { t } = useI18n();
  return (
    <div role="status" className="mt-5 flex items-center gap-2.5">
      <SaathiMark />
      <span className="inline-flex items-center gap-1.5 rounded-2xl rounded-bl-[4px] border border-mist bg-surface px-4 py-3.5">
        {[0, 1, 2].map((i) => (
          <span key={i} aria-hidden className="size-1.5 rounded-full bg-slate-2 motion-safe:animate-pulse" style={{ animationDelay: `${i * 160}ms` }} />
        ))}
        <span className="sr-only">{t('webChatTyping')}</span>
      </span>
    </div>
  );
}

// --- cards ------------------------------------------------------------------------------------------------------

function ChatCardView({ card }: { card: ChatCard }) {
  switch (card.type) {
    case 'readiness':
      return <ReadinessCard data={card.data} />;
    case 'cashflow':
      return <CashflowCard data={card.data} />;
    case 'goal_draft':
      return <GoalDraftCard data={card.data} />;
    case 'afford':
      return <AffordCard data={card.data} />;
    case 'loan_compare':
      return <LoanCompareCard data={card.data} />;
    case 'insights':
      return <InsightsCard data={card.data} />;
    case 'net_worth':
      return <NetWorthCard data={card.data} />;
    case 'credit':
      return <CreditCard data={card.data} />;
    case 'what_if':
      return <WhatIfCard data={card.data} />;
    case 'subscriptions':
      return <SubscriptionsCard data={card.data} />;
    case 'scenario':
      return <ScenarioCard data={card.data} />;
    default:
      return null;
  }
}

function ringTone(score: number): 'red' | 'amber' | 'green' {
  return score < 40 ? 'red' : score < 70 ? 'amber' : 'green';
}

function ReadinessCard({ data }: { data: ReadinessCardData }) {
  const { t, locale } = useI18n();
  return (
    <Panel
      title={t('webChatReadinessTitle')}
      subtitle={t('dashReadinessSub', { date: formatDate(data.computed_at, locale) })}
      className="w-full max-w-[560px]"
    >
      <div className="mt-3 flex items-center gap-5 max-narrow:flex-col max-narrow:items-start">
        <ReadinessRing score={data.score} size={88} tone={ringTone(data.score)} label={t('dashScoreOf', { score: data.score })} />
        {data.fixes.length > 0 && (
          <div className="min-w-0 flex-1 self-stretch">
            <h4 className="text-app-label font-semibold text-slate">{t('webChatReadinessFixes')}</h4>
            <ul className="mt-1 text-sm">
              {data.fixes.map((fix) => (
                <li key={fix.key} className="flex items-baseline justify-between gap-3 border-b border-mist py-2 last:border-b-0">
                  <span className="min-w-0 first-letter:uppercase">{fix.text}</span>
                  <em className="tabular shrink-0 font-semibold text-green-ink not-italic">
                    {t('webChatGain', { points: Math.round(Number(fix.estimated_gain)) })}
                  </em>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </Panel>
  );
}

function Figure({ label, amount, note, tone }: { label: string; amount: string; note?: string; tone?: 'red' }) {
  return (
    <div className="min-w-0 rounded-tile bg-paper p-3">
      <dt className="text-app-label text-slate">{label}</dt>
      <dd className={cx('tabular font-display text-[22px] font-bold wdth-80', tone === 'red' && 'text-red-ink')}>{formatInr(amount)}</dd>
      {note && <dd className="text-app-label break-words text-slate">{note}</dd>}
    </div>
  );
}

function CashflowCard({ data }: { data: CashflowCardData }) {
  const { t, locale } = useI18n();
  const day = (date: string) => formatDate(date, locale);
  const account = t(data.account_label === 'salary account' ? 'dashSalaryAccount' : 'dashSavingsAccount');
  return (
    <Panel
      title={t('webChatCashflowTitle')}
      action={
        <span className="text-app-label whitespace-nowrap text-slate">
          {account} ••{data.masked_number.slice(-4)}
        </span>
      }
      className="w-full max-w-[560px]"
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">
        <Figure label={t('webChatBalance')} amount={data.balance} note={t('webChatOnDate', { date: day(data.as_of) })} />
        <Figure label={t('webChatLowest')} amount={data.lowest.balance} note={t('webChatOnDate', { date: day(data.lowest.date) })} />
        {data.next_emi && (
          <Figure
            label={t('webChatNextEmi')}
            amount={data.next_emi.amount}
            note={[t('webChatDueOn', { date: day(data.next_emi.date) }), data.next_emi.lender].filter(Boolean).join(' · ')}
          />
        )}
        {data.shortfall && (
          <Figure label={t('webChatShortfall')} amount={data.shortfall.amount} note={t('webChatOnDate', { date: day(data.shortfall.date) })} tone="red" />
        )}
      </dl>
    </Panel>
  );
}

function GoalDraftCard({ data }: { data: GoalDraftCardData }) {
  const { t, locale } = useI18n();
  const typeLabel = useGoalTypeLabel();
  const Icon = goalIcon(data.type);
  return (
    <Panel
      title={t('webGoalsDraftTitle', { name: data.name })}
      action={
        <span className="flex items-center gap-1.5 text-app-label whitespace-nowrap text-slate">
          <Icon {...icSm} size={16} />
          {typeLabel(data.type)}
        </span>
      }
      className="w-full max-w-[560px]"
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">
        <Figure label={t('webGoalsDraftTarget')} amount={data.target_amount} />
        {data.target_date && (
          <div className="min-w-0 rounded-tile bg-paper p-3">
            <dt className="text-app-label text-slate">{t('webGoalsDraftBy')}</dt>
            <dd className="font-display text-[22px] font-bold wdth-80">{formatMonth(data.target_date, locale)}</dd>
          </div>
        )}
        {data.required_monthly !== null && <Figure label={t('webGoalsDraftMonthly')} amount={data.required_monthly} />}
      </dl>
    </Panel>
  );
}

const VERDICT_TONE = { yes: 'green', yes_with_plan: 'cyan', not_now: 'amber' } as const;

function AffordCard({ data }: { data: AffordCardData }) {
  const { t } = useI18n();
  const title = useScenarioTitle();
  const range = useRange();
  const plan = data.recommended;
  return (
    <Panel
      title={t('webAffordCardTitle', { item: data.item })}
      action={
        data.verdict && <StatusPill tone={VERDICT_TONE[data.verdict]}>{t(`webAffordVerdict_${data.verdict}`, { item: data.item })}</StatusPill>
      }
      className="w-full max-w-[560px]"
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">
        <Figure label={t('webAffordCardPrice')} amount={data.price} />
        {plan?.kind === 'loan' && plan.emi_min !== null && (
          <div className="min-w-0 rounded-tile bg-paper p-3">
            <dt className="text-app-label text-slate">{t('webAffordEmi')}</dt>
            <dd className="tabular font-display text-[22px] font-bold wdth-80">{range(plan.emi_min, plan.emi_max)}</dd>
          </div>
        )}
      </dl>
      {plan ? (
        <p className="mt-3 flex flex-wrap items-center gap-2 text-sm">
          <span className="min-w-0 flex-1">{t('webAffordRecommendedPlan', { plan: title(plan) })}</span>
          <StatusPill tone={STATUS_TONE[plan.status as keyof typeof STATUS_TONE] ?? 'slate'}>{t(`webAffordStatus_${plan.status}`)}</StatusPill>
        </p>
      ) : (
        data.verdict === 'not_now' && <p className="mt-3 text-sm">{t('webAffordNoPlan')}</p>
      )}
      {data.goal_impact && <GoalImpactLine impact={data.goal_impact} className="mt-2" />}
      {data.data_source && <p className="mt-2 text-app-label text-slate">{t(`webAffordData_${data.data_source}`)}</p>}
      {data.quotes.length > 0 && (
        <div className="mt-3">
          <h4 className="mb-2 text-app-label font-semibold text-slate">{t('webAffordQuotesTitle')}</h4>
          <CompactQuoteList quotes={data.quotes} label={t('webAffordQuotesTitle')} />
        </div>
      )}
      <Disclaimer text={data.disclaimer} className="mt-3" />
    </Panel>
  );
}

function LoanCompareCard({ data }: { data: LoanCompareCardData }) {
  const { t } = useI18n();
  const categoryLabel = useLoanCategoryLabel();
  const title = t('webLoansCardTitle', { category: categoryLabel(data.category) });
  return (
    <Panel
      title={title}
      subtitle={t('webLoansCardSub', { amount: formatInr(data.amount), months: data.tenure_months })}
      className="w-full max-w-[560px]"
    >
      <div className="mt-3">
        <CompactQuoteList quotes={data.quotes} label={title} />
      </div>
      <Disclaimer text={data.disclaimer} className="mt-3" />
    </Panel>
  );
}

/** The M12 cards: a title, the key figures as the API wrote them, and a link to the full Insights tab. */
function MoneyCard({ title, tab, children }: { title: string; tab: string; children: ReactNode }) {
  const { t } = useI18n();
  return (
    <Panel
      title={title}
      action={
        <Link to={`/app/insights?tab=${tab}`} className="text-app-label font-semibold whitespace-nowrap text-cyan-ink hover:underline">
          {t('webInsightsOpen')}
        </Link>
      }
      className="w-full max-w-[560px]"
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">{children}</dl>
    </Panel>
  );
}

function TextFigure({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-tile bg-paper p-3">
      <dt className="text-app-label text-slate">{label}</dt>
      <dd className="tabular font-display text-[22px] font-bold wdth-80">{value}</dd>
    </div>
  );
}

function InsightsCard({ data }: { data: InsightsCardData }) {
  const { t } = useI18n();
  return (
    <MoneyCard title={t('webInsightsCardSpending', { month: data.month_label })} tab="spending">
      <Figure label={t('webInsightsIncome')} amount={data.income} />
      <Figure label={t('webInsightsSpending')} amount={data.spending} />
      <TextFigure label={t('webInsightsHealth')} value={t('webInsightsScoreOf', { score: data.health.score, max: data.health.max })} />
    </MoneyCard>
  );
}

function NetWorthCard({ data }: { data: NetWorthCardData }) {
  const { t } = useI18n();
  return (
    <MoneyCard title={t('webInsightsTabNetWorth')} tab="net-worth">
      <Figure label={t('webInsightsAssets')} amount={data.total_assets} />
      {data.net_worth !== null && <Figure label={t('webInsightsNetWorth')} amount={data.net_worth} />}
      <Figure label={t('webInsightsLiquid')} amount={data.liquid} />
    </MoneyCard>
  );
}

function CreditCard({ data }: { data: CreditCardData }) {
  const { t } = useI18n();
  return (
    <MoneyCard title={t('webInsightsTabCredit')} tab="credit">
      {data.score !== null && <TextFigure label={data.label} value={String(data.score)} />}
      {data.band_label && <TextFigure label={t('webInsightsBand')} value={data.band_label} />}
    </MoneyCard>
  );
}

function WhatIfCard({ data }: { data: WhatIfCardData }) {
  const { t } = useI18n();
  return (
    <MoneyCard title={t('webInsightsCardWhatIf', { days: data.salary_delay_days })} tab="what-if">
      {data.shortfall ? (
        <Figure label={t('webInsightsShortfall')} amount={data.shortfall.amount} tone="red" />
      ) : (
        <TextFigure label={t('webInsightsShortfall')} value={t('webInsightsNoShortfall')} />
      )}
      {data.cheapest_plan?.cost != null && <Figure label={t('webInsightsPlanCost')} amount={data.cheapest_plan.cost} />}
    </MoneyCard>
  );
}

/** Coach C5 in the chat: the server's totals and each subscription's price and status. */
function SubscriptionsCard({ data }: { data: SubscriptionsCardData }) {
  const { t } = useI18n();
  const words = useSubscriptionWords();
  return (
    <Panel
      aria-label={t('webCoachSubsCardTitle')}
      title={t('webCoachSubsCardTitle')}
      action={
        <Link to="/app/subscriptions" className="text-app-label font-semibold whitespace-nowrap text-cyan-ink hover:underline">
          {t('webCoachSubsOpen')}
        </Link>
      }
      className="w-full max-w-[560px]"
    >
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">
        <Figure label={t('webCoachSubsMonthly')} amount={data.totals.monthly} />
        <Figure label={t('webCoachSubsYearly')} amount={data.totals.yearly} />
        <TextFigure label={t('webCoachSubsCount')} value={String(data.totals.count)} />
      </dl>
      {data.subscriptions.length > 0 && (
        <ul aria-label={t('webCoachSubsListTitle')} className="mt-3 text-sm">
          {data.subscriptions.map((sub) => (
            <li key={sub.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-mist py-2 last:border-b-0">
              <span className="min-w-0 flex-1 font-semibold break-words">{sub.merchant}</span>
              <span className="tabular whitespace-nowrap">
                {t('webCoachSubsAmount', { amount: formatInr(sub.amount), cadence: words.cadence(sub.cadence) })}
              </span>
              <StatusPill tone={SUBSCRIPTION_TONE[sub.status] ?? 'slate'} className="h-6 px-2 text-[11.5px]">
                {sub.new ? t('webCoachSubsNew') : words.status(sub.status)}
              </StatusPill>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

/** Coach C7 in the chat: the server's baseline against the scenario, labelled modelling, not advice. */
function ScenarioCard({ data }: { data: ScenarioCardData }) {
  const { t, locale } = useI18n();
  const monthsChange = useMonthsChange();
  const free = data.summary.free_cash_first_month;
  return (
    <Panel
      aria-label={t('webCoachPlanCardTitle')}
      title={t('webCoachPlanCardTitle')}
      action={
        <Link to={planHref(data.scenarios)} className="text-app-label font-semibold whitespace-nowrap text-cyan-ink hover:underline">
          {t('webCoachPlanOpen')}
        </Link>
      }
      className="w-full max-w-[560px]"
    >
      <ModellingLabel disclosure={data.disclosure} className="mt-2" />
      <dl className="mt-3 grid grid-cols-[repeat(auto-fit,minmax(9.5rem,1fr))] gap-3">
        <TextFigure label={t('webCoachPlanCardNow', { month: formatMonth(data.summary.first_month, locale) })} value={formatInr(free.baseline)} />
        <TextFigure label={t('webCoachPlanCardWith', { month: formatMonth(data.summary.first_month, locale) })} value={formatInr(free.scenario)} />
      </dl>
      {data.goals.length > 0 && (
        <ul aria-label={t('webCoachPlanGoals')} className="mt-3 text-sm">
          {data.goals.map((goal) => (
            <li key={goal.goal_id} className="flex flex-wrap items-center justify-between gap-2 border-b border-mist py-2 last:border-b-0">
              <span className="min-w-0 flex-1 font-semibold break-words">{goal.name}</span>
              <span className="tabular whitespace-nowrap">
                {formatMonth(goal.baseline_completion, locale) || '—'} → {formatMonth(goal.scenario_completion, locale) || '—'}
              </span>
              <StatusPill
                tone={goal.delta_months === null || goal.delta_months === 0 ? 'slate' : goal.delta_months < 0 ? 'green' : 'amber'}
                className="h-6 px-2 text-[11.5px]"
              >
                {monthsChange(goal.delta_months)}
              </StatusPill>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

// --- the composer -----------------------------------------------------------------------------------------------

function Composer({
  inputRef,
  onSend,
  busy,
}: {
  inputRef: RefObject<HTMLTextAreaElement | null>;
  onSend: (text: string) => boolean;
  busy: boolean;
}) {
  const { t } = useI18n();
  const [text, setText] = useState('');
  const inputId = useId();
  const voice = useVoice((heard) => {
    setText(heard);
    inputRef.current?.focus();
  });

  function go() {
    if (onSend(text)) setText('');
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      go();
    }
  }

  return (
    <form
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        go();
      }}
      className="sticky bottom-0 z-10 mt-6 bg-paper pt-2 pb-4 max-tabs:bottom-[calc(108px+env(safe-area-inset-bottom))] [@media(max-height:520px)]:static"
    >
      <label htmlFor={inputId} className="sr-only">
        {t('webChatInputLabel')}
      </label>
      <div className="flex items-end gap-2 rounded-panel border border-mist bg-surface p-2 focus-within:border-cyan-ink">
        <textarea
          ref={inputRef}
          id={inputId}
          rows={1}
          maxLength={2000}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder={t('webChatInputPlaceholder')}
          aria-describedby={`${inputId}-hint`}
          className="field-sizing-content max-h-40 min-h-11 min-w-0 flex-1 resize-none bg-transparent px-2 py-2.5 text-app-body text-ink outline-none placeholder:text-slate-2 focus-visible:outline-none"
        />
        {voice.supported &&
          (voice.state === 'listening' ? (
            <DsButton variant="danger" size="sm" className="px-3!" aria-label={t('webChatMicStop')} title={t('webChatMicStop')} onClick={voice.stop}>
              <Square {...icSm} />
            </DsButton>
          ) : (
            <DsButton
              variant="ghost"
              size="sm"
              className="px-3!"
              aria-label={t('webChatMic')}
              title={t('webChatMic')}
              disabled={voice.state === 'transcribing'}
              onClick={() => void voice.start()}
            >
              <Mic {...icSm} />
            </DsButton>
          ))}
        <DsButton
          type="submit"
          variant="ink"
          size="sm"
          className="px-3!"
          aria-label={t('webChatSend')}
          title={t('webChatSend')}
          disabled={busy || !text.trim()}
        >
          <SendHorizontal {...icSm} />
        </DsButton>
      </div>
      <p id={`${inputId}-hint`} className="mt-1.5 px-1 text-xs text-slate max-tabs:sr-only">
        {t('webChatInputHint')}
      </p>
      {voice.state === 'listening' && (
        <p role="status" className="mt-1.5 flex items-center gap-2 px-1 text-sm font-semibold text-red-ink">
          <span className="size-2.5 rounded-full bg-red motion-safe:animate-pulse" aria-hidden />
          {t('webChatListening')}
        </p>
      )}
      {voice.state === 'transcribing' && (
        <p role="status" className="mt-1.5 px-1 text-sm text-slate">
          {t('webChatTranscribing')}
        </p>
      )}
      {voice.error && <p className="mt-1.5 px-1 text-sm text-red-ink">{voice.error}</p>}
    </form>
  );
}

// --- conversation history ---------------------------------------------------------------------------------------

function ConversationList({ currentId, onOpen }: { currentId: string | undefined; onOpen?: () => void }) {
  const { t } = useI18n();
  const list = useQuery({ queryKey: LIST_KEY, queryFn: api.conversations });
  const [editing, setEditing] = useState<string | null>(null);

  if (list.isPending) {
    return (
      <div className="grid gap-2 p-2" aria-busy="true">
        <Skeleton className="h-14" />
        <Skeleton className="h-14" />
      </div>
    );
  }
  if (list.isError) return <ErrorState error={list.error} onRetry={() => void list.refetch()} />;
  if (list.data.length === 0) return <p className="px-2 py-6 text-sm text-slate">{t('webChatHistoryEmpty')}</p>;
  return (
    <ul className="grid gap-1">
      {list.data.map((item) => (
        <ConversationRow
          key={item.id}
          item={item}
          current={item.id === currentId}
          editing={editing === item.id}
          onEdit={(on) => setEditing(on ? item.id : null)}
          onOpen={onOpen}
        />
      ))}
    </ul>
  );
}

function ConversationRow({
  item,
  current,
  editing,
  onEdit,
  onOpen,
}: {
  item: ConversationSummary;
  current: boolean;
  editing: boolean;
  onEdit: (on: boolean) => void;
  onOpen?: () => void;
}) {
  const { t, locale } = useI18n();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const confirm = useConfirm();
  const notify = useToast();
  const renameButton = useRef<HTMLButtonElement>(null);

  const rename = useMutation({
    mutationFn: (title: string) => api.renameConversation(item.id, title),
    onSuccess: (renamed) => {
      queryClient.setQueryData<ConversationSummary[]>(LIST_KEY, (old) => old?.map((row) => (row.id === renamed.id ? renamed : row)));
      queryClient.setQueryData<Conversation>(conversationKey(renamed.id), (old) => (old ? { ...old, title: renamed.title } : old));
      onEdit(false);
      notify(t('webChatRenamed'));
      requestAnimationFrame(() => renameButton.current?.focus());
    },
    onError: (failure) => notify(errorMessage(failure, t('errorGeneric')), 'bad'),
  });

  const remove = useMutation({
    mutationFn: () => api.deleteConversation(item.id),
    onSuccess: () => {
      queryClient.setQueryData<ConversationSummary[]>(LIST_KEY, (old) => old?.filter((row) => row.id !== item.id));
      queryClient.removeQueries({ queryKey: conversationKey(item.id) });
      notify(t('webChatDeleted'));
      if (current) navigate('/app/assistant');
    },
    onError: (failure) => notify(errorMessage(failure, t('errorGeneric')), 'bad'),
  });

  async function askDelete() {
    const ok = await confirm({
      title: t('webChatDeleteTitle'),
      body: t('webChatDeleteBody', { title: item.title }),
      confirmLabel: t('webChatDeleteConfirm'),
      danger: true,
    });
    if (ok) remove.mutate();
  }

  if (editing) {
    return (
      <li className="rounded-tile bg-paper p-2">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            const title = String(new FormData(event.currentTarget).get('title') ?? '').trim();
            if (!title) return;
            if (title === item.title) onEdit(false);
            else rename.mutate(title);
          }}
          onKeyDown={(event) => {
            if (event.key === 'Escape') {
              event.preventDefault();
              onEdit(false);
              requestAnimationFrame(() => renameButton.current?.focus());
            }
          }}
        >
          <input
            name="title"
            defaultValue={item.title}
            maxLength={60}
            required
            autoFocus
            aria-label={t('webChatRenameLabel')}
            className="h-11 w-full rounded-tile border border-mist bg-surface px-3 text-sm text-ink focus:border-cyan-ink"
          />
          <div className="mt-2 flex gap-2">
            <DsButton type="submit" size="sm" disabled={rename.isPending} className="h-10! px-3!">
              {t('webChatRenameSave')}
            </DsButton>
            <DsButton variant="ghost" size="sm" className="h-10! bg-surface px-3!" onClick={() => onEdit(false)}>
              {t('webChatRenameCancel')}
            </DsButton>
          </div>
        </form>
      </li>
    );
  }

  return (
    <li className={cx('flex items-start gap-0.5 rounded-tile', current && 'bg-cyan-wash')}>
      <Link
        to={`/app/assistant/${item.id}`}
        aria-current={current ? 'page' : undefined}
        onClick={onOpen}
        className="min-w-0 flex-1 rounded-tile px-2.5 py-2 hover:bg-paper"
      >
        <b className="block truncate text-[14.5px]">{item.title}</b>
        {item.last_message && <span className="line-clamp-1 text-app-label text-slate">{item.last_message}</span>}
        <time dateTime={item.updated_at} className="text-xs text-slate">
          {formatDate(item.updated_at, locale)}
        </time>
      </Link>
      <button
        ref={renameButton}
        type="button"
        aria-label={t('webChatRename', { title: item.title })}
        title={t('webChatRename', { title: item.title })}
        onClick={() => onEdit(true)}
        className="grid size-11 shrink-0 place-items-center rounded-tile text-slate hover:bg-paper hover:text-ink"
      >
        <Pencil size={16} strokeWidth={1.8} aria-hidden />
      </button>
      <button
        type="button"
        aria-label={t('webChatDelete', { title: item.title })}
        title={t('webChatDelete', { title: item.title })}
        disabled={remove.isPending}
        onClick={() => void askDelete()}
        className="grid size-11 shrink-0 place-items-center rounded-tile text-slate hover:bg-red-wash hover:text-red-ink disabled:opacity-50"
      >
        <Trash2 size={16} strokeWidth={1.8} aria-hidden />
      </button>
    </li>
  );
}
