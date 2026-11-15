// /app (design system §9). First run (web/shell-first-run): a welcome, the setup checklist, the readiness empty
// state and "Money SOS works right away". Once accounts are linked and family added — or the checklist is hidden —
// the v1 dashboard (saathi-ui-design.html, web/dashboard). Every figure is the API's own value with its source;
// nothing is added up here (AGENTS rules 1 and 2).

import { useQuery } from '@tanstack/react-query';
import { Check, Mic } from 'lucide-react';
import { useLayoutEffect, useRef, useState, type ReactNode, type RefObject } from 'react';
import { Link } from 'react-router';

import { api } from '../../api/endpoints';
import type { AccountCashflow, CaseView, Consent, FamilyOverview } from '../../api/types';
import { alertLook } from '../../components/alertLook';
import { useLabel } from '../../components/domain';
import { ErrorState, Skeleton, useTitle } from '../../components/ui';
import { Avatar, IconTile, Panel, ReadinessRing, SetupChecklist, StatusPill, cx, dsButton, ic, icSm } from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';
import { firstName, formatDate, formatInr } from '../../lib/format';
import { personLabel } from '../../state/actingFor';
import { useMe } from '../../state/session';

const OPEN_APPEALS = new Set(['draft', 'sent', 'escalation_due']);
const OPEN_OWED = new Set(['open', 'disputed']);
const CLOSED_CASES = new Set(['closed', 'resolved', 'cancelled']);

function hiddenKey(userId: string): string {
  return `saathi.setupHidden.${userId}`;
}

function setupHidden(userId: string): boolean {
  try {
    return localStorage.getItem(hiddenKey(userId)) === '1';
  } catch {
    return false;
  }
}

function hasLinked(consents: Consent[] | undefined): boolean {
  return (consents ?? []).some((consent) => consent.status === 'ACTIVE');
}

function hasFamily(family: FamilyOverview | undefined): boolean {
  if (!family) return false;
  const live = (status: string) => status === 'active' || status === 'invited';
  return (family.my_circle?.members ?? []).some((row) => live(row.status)) || family.member_of.some((row) => live(row.status));
}

function ringTone(score: number): 'red' | 'amber' | 'green' {
  return score < 40 ? 'red' : score < 70 ? 'amber' : 'green';
}

export function Home() {
  const { t } = useI18n();
  const me = useMe();
  useTitle(t('navHome'));
  const consents = useQuery({ queryKey: ['consents'], queryFn: api.consents });
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const [hidden, setHidden] = useState(() => setupHidden(me.id));

  if (consents.isPending || family.isPending) {
    return (
      <div className="grid gap-5" aria-busy="true">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-64" />
      </div>
    );
  }
  const linked = hasLinked(consents.data);
  const setupDone = linked && hasFamily(family.data);
  // A failed check shows the dashboard, whose panels report their own errors.
  const firstRun = !hidden && !setupDone && !consents.isError && !family.isError;

  if (firstRun) {
    return (
      <FirstRun
        linked={linked}
        family={hasFamily(family.data)}
        onHide={() => {
          try {
            localStorage.setItem(hiddenKey(me.id), '1');
          } catch {
            // Hidden for this visit only.
          }
          setHidden(true);
        }}
      />
    );
  }
  return <Dashboard />;
}

// --- first run --------------------------------------------------------------------------------------------------

function FirstRun({ linked, family, onHide }: { linked: boolean; family: boolean; onHide: () => void }) {
  const { t, locale } = useI18n();
  const me = useMe();
  const readiness = useQuery({ queryKey: ['readiness'], queryFn: api.readiness, enabled: linked });
  const score = linked ? (readiness.data?.score ?? null) : null;
  return (
    <div>
      <h1 className="font-display text-[36px] leading-[1.1] font-[650] wdth-86 max-tabs:text-[30px]">
        {t('frWelcome', { name: firstName(me.name) || t('newUser') })}
      </h1>
      <p className="mt-1.5 text-[15px] font-medium text-slate">{t('frIntro')}</p>

      <div className="mt-6 grid grid-cols-[1.5fr_1fr] gap-5 max-tight:grid-cols-1">
        <div>
          <SetupChecklist
            title={t('frSetupTitle')}
            tasks={[
              { id: 'verify', title: t('frTaskVerify'), body: t('frTaskVerifyDone'), done: true },
              {
                id: 'link',
                title: t('frTaskLink'),
                body: t('frTaskLinkBody'),
                done: linked,
                action: linked ? undefined : (
                  <Link to="/app/consents" className={dsButton('ink', 'sm')}>
                    {t('shLinkAccounts')}
                  </Link>
                ),
              },
              {
                id: 'family',
                title: t('frTaskFamily'),
                body: t('frTaskFamilyBody'),
                done: family,
                action: family ? undefined : (
                  <Link to="/app/family" className={dsButton('ghost', 'sm', 'bg-white!')}>
                    {t('frAddFamily')}
                  </Link>
                ),
              },
            ]}
          />
          <button type="button" onClick={onHide} className="mt-3 text-sm font-semibold text-slate underline-offset-4 hover:text-ink hover:underline">
            {t('frHide')}
          </button>
        </div>

        <section className="flex flex-col rounded-panel border border-mist bg-surface p-[22px]">
          <b className="text-[17px]">{t('dashReadiness')}</b>
          <p className="mt-1 text-app-label font-medium text-slate">
            {linked && readiness.data?.computed_at
              ? t('dashReadinessSub', { date: formatDate(readiness.data.computed_at, locale) })
              : t('frLinkToSee')}
          </p>
          <div className="mx-auto mt-[22px] mb-2.5">
            <ReadinessRing
              score={score}
              size={150}
              tone={score === null ? 'amber' : ringTone(score)}
              label={score === null ? t('frLinkToSee') : t('dashScoreOf', { score })}
            />
          </div>
          <p className="text-center text-app-label leading-[1.5] text-slate">{t('frScoreExplain')}</p>
        </section>
      </div>

      <SosBanner />
    </div>
  );
}

function SosBanner() {
  const { t } = useI18n();
  return (
    <section className="mt-5 flex items-center gap-[18px] rounded-panel bg-night p-[22px] text-white max-narrow:flex-col max-narrow:items-start">
      <span className="grid size-14 shrink-0 place-items-center rounded-full bg-red" aria-hidden>
        <Mic size={26} strokeWidth={1.8} />
      </span>
      <div>
        <h2 className="font-display text-[22px] font-[650] wdth-86">{t('frSosTitle')}</h2>
        <p className="mt-0.5 text-sm text-[#a9bbd8]">{t('frSosBody')}</p>
      </div>
      <Link to="/app/sos" className={dsButton('cyan', 'sm', 'ml-auto max-narrow:ml-0')}>
        {t('startSos')}
      </Link>
    </section>
  );
}

// --- returning: the v1 dashboard --------------------------------------------------------------------------------

function greetingKey(hour: number): string {
  return hour < 12 ? 'dashMorning' : hour < 17 ? 'dashAfternoon' : 'dashEvening';
}

function Dashboard() {
  const { t } = useI18n();
  const me = useMe();
  const cases = useQuery({ queryKey: ['cases'], queryFn: api.cases });
  const live = (cases.data ?? []).find((item) => !CLOSED_CASES.has(item.status)) ?? null;
  return (
    <div>
      <div className="flex flex-wrap items-center gap-4">
        <h1 className="font-display text-[36px] leading-[1.1] font-[650] wdth-86 max-tabs:text-[30px]">
          {t(greetingKey(new Date().getHours()), { name: firstName(me.name) || t('newUser') })}
        </h1>
        <Link to="/app/sos" className={dsButton('sos', 'sm', 'ml-auto max-tabs:hidden')}>
          <Mic size={18} strokeWidth={1.8} aria-hidden />
          {t('startSos')}
        </Link>
      </div>

      <div className="mt-6 grid grid-cols-[1.05fr_1.35fr_1fr] gap-[18px] max-tight:grid-cols-2 max-tabs:grid-cols-1">
        <ReadinessPanel />
        <LiveCasePanel live={live} loading={cases.isPending} />
        <MoneyBackPanel />
      </div>

      <div className="mt-[18px] grid grid-cols-[2.4fr_1fr] gap-[18px] max-tight:grid-cols-1">
        <div className="grid min-w-0 content-start gap-[18px]">
          <AttentionPanel />
          <CashflowPanel />
        </div>
        <SidePanel live={live} />
      </div>
    </div>
  );
}

function ReadinessPanel() {
  const { t, locale } = useI18n();
  const readiness = useQuery({ queryKey: ['readiness'], queryFn: api.readiness });
  return (
    <Panel
      title={t('dashReadiness')}
      subtitle={readiness.data?.computed_at ? t('dashReadinessSub', { date: formatDate(readiness.data.computed_at, locale) }) : undefined}
    >
      {readiness.isPending ? (
        <Skeleton className="mt-4 h-28" />
      ) : readiness.isError ? (
        <ErrorState error={readiness.error} onRetry={() => void readiness.refetch()} />
      ) : (
        <div className="mt-4 flex items-center gap-5">
          <ReadinessRing score={readiness.data.score} size={110} tone={ringTone(readiness.data.score)} label={t('dashScoreOf', { score: readiness.data.score })} />
          <ul className="min-w-0 flex-1 text-sm">
            {readiness.data.fixes.slice(0, 3).map((fix) => (
              <li key={fix.key} className="flex items-baseline justify-between gap-3 border-b border-mist py-2 last:border-b-0">
                <span className="first-letter:uppercase">{fix.text}</span>
                <em className="tabular font-semibold text-green-ink not-italic">+{Math.round(Number(fix.estimated_gain))}</em>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Panel>
  );
}

function Figure({ label, value, className }: { label: string; value: string | null | undefined; className?: string }) {
  if (!value) return null;
  return (
    <div>
      <div className="text-app-label text-slate">{label}</div>
      <div className={cx('tabular text-[22px] font-bold max-narrow:text-[17px]', className)}>{formatInr(value)}</div>
    </div>
  );
}

function LiveCasePanel({ live, loading }: { live: CaseView | null; loading: boolean }) {
  const { t, locale } = useI18n();
  const label = useLabel();
  const me = useMe();
  if (loading) return <Skeleton className="h-52 rounded-panel" />;
  if (!live) {
    return (
      <Panel title={t('dashNoCase')} subtitle={t('dashNoCaseBody')}>
        <Link to="/app/sos" className={dsButton('ghost', 'sm', 'mt-4 bg-white!')}>
          {t('startSos')}
        </Link>
      </Panel>
    );
  }
  const date = formatDate(live.timeline[0]?.at, locale);
  const mine = !live.raised_by || live.raised_by.user_id === me.id;
  const opened = mine ? t('dashOpenedByYou', { date }) : t('dashOpenedBy', { date, name: firstName(live.raised_by?.name) });
  const latest = live.timeline[live.timeline.length - 1];
  return (
    <Panel
      title={live.summary ?? label('playbook_', live.playbook)}
      action={<StatusPill tone="amber">{label('status_', live.status)}</StatusPill>}
      subtitle={live.acting_for ? `${opened} ${t('planFor', { name: live.acting_for.label })}.` : opened}
    >
      <div className="mt-4 grid grid-cols-3 gap-3">
        <Figure label={t('dashCovered')} value={live.plan.cashless_approved} className="text-green-ink" />
        <Figure label={t('dashPaidNow')} value={live.plan.pay_now} />
        <Figure label={t('dashPlan')} value={live.plan.gap} className="text-amber-ink" />
      </div>
      <div className="mt-4 flex items-center gap-3 border-t border-mist pt-3 text-[13.5px]">
        {latest && <span className="min-w-0 truncate text-slate">{t('dashLatest', { step: latest.title })}</span>}
        <Link to={`/app/cases/${live.id}`} className="ml-auto shrink-0 font-semibold text-cyan-ink hover:underline">
          {t('dashOpenCase')}
        </Link>
      </div>
    </Panel>
  );
}

function MoneyBackPanel() {
  const { t, locale } = useI18n();
  const appeals = useQuery({ queryKey: ['appeals'], queryFn: api.appeals });
  const owed = useQuery({ queryKey: ['money-owed'], queryFn: api.moneyOwed });
  const lines: Array<{ id: string; text: string }> = [
    ...(appeals.data ?? [])
      .filter((appeal) => OPEN_APPEALS.has(appeal.status))
      .map((appeal) => ({
        id: appeal.id,
        text: t(appeal.status === 'draft' ? 'dashAppealReady' : 'dashAppealSent', { amount: formatInr(appeal.deducted_amount) }),
      })),
    ...(owed.data ?? [])
      .filter((item) => OPEN_OWED.has(item.status))
      .map((item) => ({
        id: item.id,
        text: item.overdue
          ? t('dashOwedOverdue', { amount: formatInr(item.amount) })
          : t('dashOwedDue', { amount: formatInr(item.amount), date: formatDate(item.tat_deadline, locale) }),
      })),
  ];
  return (
    <Panel tone="ink" title={t('shMoneyBack')} subtitle={t('dashMoneyBackSub')} className="max-tight:col-span-2 max-tabs:col-span-1">
      {appeals.isPending || owed.isPending ? (
        <Skeleton className="mt-3 h-20 bg-white/10" />
      ) : lines.length === 0 ? (
        <p className="mt-3 text-sm text-[#c9d6ea]">{t('dashNothingOwed')}</p>
      ) : (
        <>
          <p className="my-2 font-display text-[40px] leading-none font-bold wdth-80">{t('dashRecoveries', { count: lines.length })}</p>
          <ul className="tabular text-[13.5px] leading-[1.7] text-[#c9d6ea]">
            {lines.map((line) => (
              <li key={line.id}>{line.text}</li>
            ))}
          </ul>
        </>
      )}
      <Link to="/app/recover" className="mt-3 inline-block text-[13.5px] font-semibold text-cyan hover:underline">
        {t('dashOpenMoneyBack')}
      </Link>
    </Panel>
  );
}

/** Now — or, in a demo build, the API's fixture clock, so "3 days ahead" matches the seeded scenario. */
function useNow(): number {
  const clock = useQuery({ queryKey: ['dev-clock'], queryFn: api.devClock, enabled: config.demoTools, retry: false });
  return clock.data ? new Date(clock.data.now).getTime() : Date.now();
}

function AttentionPanel() {
  const { t } = useI18n();
  const label = useLabel();
  const now = useNow();
  const daysUntil = (when: string) => Math.ceil((new Date(when).getTime() - now) / 86_400_000);
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: api.alerts });
  const top = (alerts.data ?? []).filter((alert) => alert.status === 'new').slice(0, 3);
  return (
    <Panel
      title={t('dashAttention')}
      action={
        <Link to="/app/alerts" className="text-[13.5px] font-semibold text-cyan-ink hover:underline">
          {t('shAllAlerts')}
        </Link>
      }
    >
      {alerts.isPending ? (
        <Skeleton className="mt-3 h-32" />
      ) : alerts.isError ? (
        <ErrorState error={alerts.error} onRetry={() => void alerts.refetch()} />
      ) : top.length === 0 ? (
        <p className="mt-3 text-sm text-slate">{t('noAlerts')}</p>
      ) : (
        <ul className="mt-2">
          {top.map((alert, index) => {
            const { Icon, tone } = alertLook(alert);
            const ahead = alert.due_at ? daysUntil(alert.due_at) : null;
            return (
              <li key={alert.id} className="flex items-center gap-3.5 border-t border-mist py-3 first:border-t-0 max-tabs:flex-wrap">
                <IconTile tone={tone} size={36}>
                  <Icon {...icSm} />
                </IconTile>
                <div className="min-w-0 flex-1 max-tabs:basis-[calc(100%-52px)]">
                  <b className="block text-[14.5px]">{alert.title}</b>
                  <span className="line-clamp-1 text-app-label text-slate">{alert.body}</span>
                </div>
                <span className="w-28 shrink-0 text-sm text-slate max-tabs:hidden">
                  {ahead !== null && ahead > 0 ? t('dashDaysAhead', { count: ahead }) : label('alert_', alert.type)}
                </span>
                <Link
                  to={`/app/alerts?id=${alert.id}`}
                  className={dsButton(
                    // The most urgent item gets the one primary button (v1 web/dashboard).
                    index === 0 ? 'ink' : 'ghost',
                    'sm',
                    cx('h-[38px]! px-4! text-[13.5px]! max-tabs:ml-[50px]', index > 0 && 'bg-white!'),
                  )}
                >
                  {t('dashReview')}
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Panel>
  );
}

function CashflowPanel() {
  const { t } = useI18n();
  const cashflow = useQuery({ queryKey: ['cashflow'], queryFn: api.cashflow });
  const account = cashflow.data?.accounts[0];
  return (
    <Panel
      title={t('dashCashflow', { days: cashflow.data?.horizon_days ?? 14 })}
      action={
        account && (
          <span className="text-app-label text-slate">
            {t(account.account_label === 'salary account' ? 'dashSalaryAccount' : 'dashSavingsAccount')} ••{account.masked_number.slice(-4)}
          </span>
        )
      }
    >
      {cashflow.isPending ? (
        <Skeleton className="mt-3 h-36" />
      ) : cashflow.isError ? (
        <ErrorState error={cashflow.error} onRetry={() => void cashflow.refetch()} />
      ) : !account ? (
        <p className="mt-3 text-sm text-slate">
          {t('dashCashflowEmpty')}{' '}
          <Link to="/app/consents" className="font-semibold text-cyan-ink hover:underline">
            {t('shLinkAccounts')}
          </Link>
        </p>
      ) : (
        <CashflowChart account={account} />
      )}
    </Panel>
  );
}

const H = 150;
const PAD_TOP = 26;
const PAD_BOTTOM = 26;

/** The element's width in CSS pixels, so the chart's 12px labels stay 12px on a phone. */
function useWidth(fallback: number): [RefObject<HTMLElement | null>, number] {
  const ref = useRef<HTMLElement | null>(null);
  const [width, setWidth] = useState(fallback);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.max(260, Math.round(entry.contentRect.width))));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

/** The projected balance as a line (presentation only: positions on screen, no money maths). */
function CashflowChart({ account }: { account: AccountCashflow }) {
  const { t, locale } = useI18n();
  const [box, W] = useWidth(860);
  const days = account.days;
  const values = days.map((day) => Number(day.balance));
  const emiDay = days.find((day) => day.emis.length > 0);
  const creditDay = days.find((day) => day.credits.length > 0);
  const emi = emiDay ? Number(emiDay.emis[0].amount) : null;
  const top = Math.max(...values, emi ?? -Infinity);
  const bottom = Math.min(...values, 0);
  const y = (value: number) => PAD_TOP + ((top - value) / Math.max(1, top - bottom)) * (H - PAD_TOP - PAD_BOTTOM);
  const x = (index: number) => (index / Math.max(1, days.length - 1)) * W;
  const line = values.map((value, i) => `${i === 0 ? 'M' : 'L'}${x(i).toFixed(1)} ${y(value).toFixed(1)}`).join(' ');
  // Labels get a white halo so the line never runs through them.
  const halo = { paintOrder: 'stroke' as const, stroke: 'white', strokeWidth: 4, strokeLinejoin: 'round' as const };
  const short = (date: string) => formatDate(date, locale).replace(/,? \d{4}$/, '');
  const at = (day: (typeof days)[number]) => days.indexOf(day);
  const describe = [
    emiDay && t('dashChartEmi', { amount: formatInr(emiDay.emis[0].amount), date: short(emiDay.date), balance: formatInr(emiDay.balance) }),
    creditDay && t('dashChartCredit', { date: short(creditDay.date) }),
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <figure ref={box} className="mt-2.5">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" className="tabular h-auto" role="img" aria-label={`${t('dashCashflow', { days: days.length })}. ${describe}`}>
        <defs>
          <linearGradient id="cashflow-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--color-cyan-ink)" stopOpacity="0.18" />
            <stop offset="1" stopColor="var(--color-cyan-ink)" stopOpacity="0" />
          </linearGradient>
        </defs>
        {emi !== null && emiDay && (
          <>
            <line x1="0" y1={y(emi)} x2={W} y2={y(emi)} stroke="#b26a00" strokeDasharray="6 6" strokeWidth="1.5" />
            <text x="6" y={y(emi) - 8} {...halo} fontSize="12" fill="var(--color-amber-ink)" fontWeight="600">
              {t('dashChartEmiLine', { amount: formatInr(emiDay.emis[0].amount), date: short(emiDay.date) })}
            </text>
          </>
        )}
        <path d={`${line} L${W} ${H} L0 ${H} Z`} fill="url(#cashflow-fill)" />
        <path d={line} fill="none" stroke="var(--color-cyan-ink)" strokeWidth="2.5" strokeLinejoin="round" />
        {emiDay && (
          <>
            <circle cx={x(at(emiDay))} cy={y(Number(emiDay.balance))} r="6" fill="var(--color-red)" />
            <text
              x={Math.min(x(at(emiDay)) + 12, W - 150)}
              y={Math.min(y(Number(emiDay.balance)) + 20, H - 4)}
              {...halo}
              fontSize="12"
              fill="var(--color-red-ink)"
              fontWeight="600"
            >
              {t('dashChartLow', { amount: formatInr(emiDay.balance), date: short(emiDay.date) })}
            </text>
          </>
        )}
        {creditDay && (
          <>
            <circle cx={x(at(creditDay))} cy={y(Number(creditDay.balance))} r="6" fill="var(--color-green)" />
            <text x={Math.min(x(at(creditDay)) + 12, W - 130)} y={Math.max(y(Number(creditDay.balance)) - 4, 14)} {...halo} fontSize="12" fill="var(--color-green-ink)" fontWeight="600">
              {creditDay.credits[0].category === 'salary'
                ? t('dashChartSalary', { date: short(creditDay.date) })
                : t('dashChartCreditShort', { name: creditDay.credits[0].label, date: short(creditDay.date) })}
            </text>
          </>
        )}
      </svg>
      <figcaption>
        <details className="mt-2 text-app-label text-slate">
          <summary className="cursor-pointer font-semibold text-cyan-ink">{t('dashChartSources')}</summary>
          <ul className="mt-2 grid gap-1">
            {account.facts.map((fact) => (
              <li key={fact.key}>
                <b className="text-ink">{fact.label}</b>
                {fact.value !== null && fact.value !== undefined && <span className="tabular"> {formatInr(String(fact.value))}</span>}
                <span> — {fact.source_ref}</span>
              </li>
            ))}
          </ul>
          <table className="sr-only">
            <caption>{t('dashCashflow', { days: days.length })}</caption>
            <tbody>
              {days.map((day) => (
                <tr key={day.date}>
                  <th scope="row">{formatDate(day.date, locale)}</th>
                  <td>{formatInr(day.balance)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      </figcaption>
    </figure>
  );
}

function SideSection({ title, sub, children }: { title: string; sub?: string; children?: ReactNode }) {
  return (
    <div className="border-t border-mist pt-3.5 first:border-t-0 first:pt-0 [&+&]:mt-[18px]">
      <h3 className="text-panel-title font-[650]">{title}</h3>
      {sub && <p className="text-app-label text-slate">{sub}</p>}
      {children}
    </div>
  );
}

function SidePanel({ live }: { live: CaseView | null }) {
  const { t } = useI18n();
  const label = useLabel();
  const family = useQuery({ queryKey: ['family'], queryFn: api.family });
  const consents = useQuery({ queryKey: ['consents'], queryFn: api.consents });
  const circles = (family.data?.member_of ?? []).filter((row) => row.status !== 'revoked');
  const canAct = circles.filter((row) => row.status === 'active').length;
  const active = (consents.data ?? []).filter((consent) => consent.status === 'ACTIVE').length;
  const paused = (consents.data ?? []).filter((consent) => consent.status === 'PAUSED').length;
  const activity = (live?.timeline ?? []).slice(-3).reverse();
  return (
    <section className="rounded-panel border border-mist bg-surface p-5">
      <SideSection title={t('navFamily')} sub={t('dashCanActFor', { count: canAct })}>
        <ul className="mt-3.5 grid gap-3.5">
          {circles.map((row, i) => (
            <li key={row.id} className="flex items-center gap-3">
              <Avatar name={personLabel(row)} size={36} tone={i % 2 ? 'aai' : 'baba'} />
              <div className="min-w-0 flex-1">
                <b className="block text-[14.5px]">{personLabel(row)}</b>
                <span className="text-app-label text-slate">
                  {row.status === 'active' ? row.scopes.map((grant) => label('scope_', grant.scope)).join(', ') : t('dashInvitePending')}
                </span>
              </div>
              <StatusPill tone={row.status === 'active' ? 'green' : 'slate'}>
                {row.status === 'active' ? t('dashActive') : t('dashPending')}
              </StatusPill>
            </li>
          ))}
        </ul>
        {circles.length === 0 && (
          <Link to="/app/family" className="mt-2 inline-block text-[13.5px] font-semibold text-cyan-ink hover:underline">
            {t('frAddFamily')}
          </Link>
        )}
      </SideSection>
      <SideSection title={t('dashSharing')} sub={t('dashSharingSub', { active, paused })}>
        <Link to="/app/consents" className="mt-2.5 inline-block text-[13.5px] font-semibold text-cyan-ink hover:underline">
          {t('dashManageConsents')}
        </Link>
      </SideSection>
      {activity.length > 0 && (
        <SideSection title={t('dashActivity')}>
          <ul className="mt-2 grid gap-2">
            {activity.map((entry, i) => (
              <li key={i} className="flex items-start gap-2 text-[13.5px]">
                <Check {...ic} size={16} className="mt-0.5 shrink-0 text-green" />
                {entry.title}
              </li>
            ))}
          </ul>
        </SideSection>
      )}
    </section>
  );
}
