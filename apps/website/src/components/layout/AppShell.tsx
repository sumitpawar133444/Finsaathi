// The signed-in shell (design system §9; docs/Design/saathi-auth-and-onboarding.html, web/shell-first-run):
// night sidebar with Money SOS (a 72px icon rail at ≤1200px, a bottom tab bar with a floating SOS at ≤768px), a top
// bar with the breadcrumb, Ctrl/⌘ K search, acting-for, language, notifications and the profile menu, and sign-out
// after 15 idle minutes.

import { useQuery } from '@tanstack/react-query';
import {
  ArrowLeftRight,
  Bell,
  CalendarCheck,
  Calculator,
  Clock,
  FileUp,
  FolderClock,
  FolderLock,
  Globe,
  HandCoins,
  CircleHelp,
  Hospital,
  House,
  KeyRound,
  Landmark,
  LineChart,
  Link2,
  LogOut,
  MessageCircle,
  PiggyBank,
  RefreshCw,
  Settings,
  ShieldAlert,
  Siren,
  Sparkles,
  Tags,
  Target,
  UserPlus,
  UserRound,
  Users,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router';

import { api } from '../../api/endpoints';
import {
  AlertRow,
  ChipMenu,
  CommandPalette,
  ProfileMenu,
  SideDrawer,
  Sidebar,
  TabBar,
  TopBar,
  ic,
  useCommandShortcut,
  type CommandItem,
  type NavItem,
  type NavSection,
  type ProfileItem,
} from '../../ds';
import { useI18n } from '../../i18n/I18nProvider';
import { config } from '../../lib/config';
import { formatDateTime, formatMonth, type Locale } from '../../lib/format';
import { ActingForProvider, ME, personId, personLabel, useActingFor } from '../../state/actingFor';
import { useIdleSignOut } from '../../state/idle';
import { useMe, useSession } from '../../state/session';
import { alertLook, useAlertText } from '../alertLook';
import { DemoBanner } from './DemoBanner';

const LANGUAGES: Record<Locale, string> = { en: 'English', hi: 'हिंदी', mr: 'मराठी' };

function useUnread() {
  const alerts = useQuery({ queryKey: ['alerts'], queryFn: api.alerts });
  const fresh = (alerts.data ?? []).filter((alert) => alert.status === 'new');
  return { alerts: alerts.data ?? [], fresh };
}

/**
 * §9 sidebar and tab bar: a short primary set, then collapsible sections. Account pages live in the user card's menu
 * (and the profile menu, search and the tab bar's More); vault, hospitals and Scam SOS live under Help and in search.
 */
function useNav() {
  const { t } = useI18n();
  const { fresh } = useUnread();
  const home: NavItem = { to: '/app', label: t('navHome'), icon: House, end: true };
  const assistant: NavItem = { to: '/app/assistant', label: t('webChatTitle'), icon: MessageCircle };
  const alerts: NavItem = { to: '/app/alerts', label: t('navAlerts'), icon: Bell, count: fresh.length };
  const cases: NavItem = { to: '/app/cases', label: t('navCases'), icon: FolderClock };
  const family: NavItem = { to: '/app/family', label: t('navFamily'), icon: Users };
  const sections: NavSection[] = [
    {
      id: 'money',
      label: t('navSectionMoney'),
      defaultOpen: true,
      items: [
        { to: '/app/insights', label: t('webInsightsTitle'), icon: LineChart },
        { to: '/app/transactions', label: t('webCoachNavTransactions'), icon: ArrowLeftRight },
        { to: '/app/subscriptions', label: t('webCoachNavSubscriptions'), icon: RefreshCw },
        { to: '/app/statements', label: t('webCoachNavStatements'), icon: FileUp },
      ],
    },
    {
      id: 'plan',
      label: t('webCoachNavPlanning'),
      items: [
        { to: '/app/goals', label: t('webGoalsTitle'), icon: Target },
        { to: '/app/budget', label: t('webCoachNavBudget'), icon: PiggyBank },
        { to: '/app/plan', label: t('webCoachNavPlan'), icon: Sparkles },
        { to: '/app/profile-money', label: t('webCoachNavProfile'), icon: UserRound },
        { to: '/app/reviews', label: t('webCoachNavReview'), icon: CalendarCheck },
      ],
    },
    {
      id: 'recover',
      label: t('navSectionRecover'),
      items: [
        { to: '/app/loans', label: t('webLoansNav'), icon: Landmark },
        { to: '/app/recover', label: t('shMoneyBack'), icon: HandCoins },
      ],
    },
  ];
  const account: NavSection = {
    id: 'account',
    label: t('shAccount'),
    items: [
      { to: '/app/consents', label: t('shConsents'), icon: KeyRound },
      { to: '/app/settings', label: t('navSettings'), icon: Settings },
      { to: '/app/help', label: t('shHelp'), icon: CircleHelp },
    ],
  };
  return {
    primary: [home, assistant, alerts, cases, family],
    sections,
    tabs: [home, alerts, family],
    // The tab bar's More: what the tabs and the floating SOS don't cover.
    more: [{ id: 'primary', label: '', items: [assistant, cases] }, ...sections, account],
  };
}

/** The Saathi chat moves focus itself (it stays in the composer), so moving between its addresses keeps it there. */
function inAssistant(pathname: string): boolean {
  return /^\/app\/assistant(\/|$)/.test(pathname);
}

function useCrumbs(): Array<{ label: string; to?: string }> {
  const { t, locale } = useI18n();
  const { pathname } = useLocation();
  const caseId = /^\/app\/cases\/([^/]+)/.exec(pathname)?.[1];
  const chatId = /^\/app\/assistant\/([^/]+)/.exec(pathname)?.[1];
  const view = useQuery({ queryKey: ['case', caseId], queryFn: () => api.getCase(caseId!), enabled: !!caseId });
  const chat = useQuery({
    queryKey: ['assistant-conversation', chatId],
    queryFn: () => api.conversation(chatId!),
    enabled: !!chatId,
  });
  const assistant = { label: t('webChatTitle'), to: '/app/assistant' };
  if (chatId) return [assistant, { label: chat.data?.title ?? t('webChatTitle') }];
  if (inAssistant(pathname)) return [{ label: assistant.label }];
  // The hospital Money SOS is reached from the chat.
  if (/^\/app\/sos/.test(pathname)) return [assistant, { label: t('moneySos') }];
  if (/^\/app\/category-rules/.test(pathname)) {
    return [{ label: t('webCoachNavTransactions'), to: '/app/transactions' }, { label: t('webCoachNavRules') }];
  }
  const reviewMonth = /^\/app\/reviews\/(\d{4}-\d{2})/.exec(pathname)?.[1];
  if (reviewMonth) return [{ label: t('webCoachNavReview'), to: '/app/reviews' }, { label: formatMonth(reviewMonth, locale) }];
  const section: Array<[RegExp, string]> = [
    [/^\/app\/?$/, t('navHome')],
    [/^\/app\/alerts/, t('navAlerts')],
    [/^\/app\/cases/, t('navCases')],
    [/^\/app\/family/, t('navFamily')],
    [/^\/app\/recover/, t('shMoneyBack')],
    [/^\/app\/goals/, t('webGoalsTitle')],
    [/^\/app\/loans/, t('webLoansNav')],
    [/^\/app\/afford/, t('webAffordTitle')],
    [/^\/app\/insights/, t('webInsightsTitle')],
    [/^\/app\/transactions/, t('webCoachNavTransactions')],
    [/^\/app\/statements/, t('webCoachNavStatements')],
    [/^\/app\/subscriptions/, t('webCoachNavSubscriptions')],
    [/^\/app\/profile-money/, t('webCoachNavProfile')],
    [/^\/app\/budget/, t('webCoachNavBudget')],
    [/^\/app\/plan/, t('webCoachNavPlan')],
    [/^\/app\/reviews/, t('webCoachNavReview')],
    [/^\/app\/consents/, t('shConsents')],
    [/^\/app\/settings/, t('navSettings')],
    [/^\/app\/help/, t('shHelpSupport')],
    [/^\/app\/scam/, t('scamSos')],
    [/^\/app\/vault/, t('vaultTitle')],
    [/^\/app\/hospitals/, t('cashlessHospitals')],
  ];
  const label = section.find(([pattern]) => pattern.test(pathname))?.[1] ?? t('navHome');
  if (caseId) return [{ label, to: '/app/cases' }, { label: view.data?.summary ?? t('shCase') }];
  return [{ label }];
}

function DemoClock() {
  const { t, locale } = useI18n();
  const clock = useQuery({ queryKey: ['dev-clock'], queryFn: api.devClock, refetchInterval: 30000, retry: false });
  if (!clock.data) return null;
  return (
    <Link
      to="/app/settings#demo"
      className="inline-flex h-10 items-center gap-1.5 rounded-tile bg-amber-wash px-3 text-xs font-semibold whitespace-nowrap text-amber-ink max-tight:hidden"
      title={t('demoClockHint')}
    >
      <Clock size={14} aria-hidden />
      {t('demoTime', { when: formatDateTime(clock.data.now, locale) })}
    </Link>
  );
}

function NotificationsDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { t, locale } = useI18n();
  const { alerts } = useUnread();
  const alertText = useAlertText();
  const shown = [...alerts].sort((a, b) => Number(b.status === 'new') - Number(a.status === 'new')).slice(0, 12);
  return (
    <SideDrawer
      open={open}
      onClose={onClose}
      title={t('dsNotifications')}
      footer={
        <Link to="/app/alerts" onClick={onClose} className="font-semibold text-cyan-ink hover:underline">
          {t('shAllAlerts')}
        </Link>
      }
    >
      {shown.length === 0 ? (
        <p className="px-3 py-10 text-center text-slate">{t('shCaughtUp')}</p>
      ) : (
        <ul className="grid gap-1">
          {shown.map((alert) => {
            const { Icon, tone } = alertLook(alert);
            return (
              <li key={alert.id} onClick={onClose}>
                <AlertRow
                  icon={<Icon {...ic} />}
                  tone={tone}
                  title={
                    <>
                      {alertText(alert).title}
                      {alert.status === 'new' && <span className="sr-only"> ({t('shUnread')})</span>}
                    </>
                  }
                  meta={alert.due_at ? t('dueBy', { date: formatDateTime(alert.due_at, locale) }) : undefined}
                  to={`/app/alerts?id=${alert.id}`}
                />
              </li>
            );
          })}
        </ul>
      )}
    </SideDrawer>
  );
}

function Shell() {
  const { t, locale, setLocale } = useI18n();
  const me = useMe();
  const { signOut, setUser } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const acting = useActingFor();
  const nav = useNav();
  const crumbs = useCrumbs();
  const { fresh } = useUnread();
  const cases = useQuery({ queryKey: ['cases'], queryFn: api.cases });
  const [palette, setPalette] = useState(false);
  const [drawer, setDrawer] = useState(false);

  const openPalette = useCallback(() => setPalette(true), []);
  useCommandShortcut(openPalette);
  const signOutIdle = useCallback(() => void signOut('idle'), [signOut]);
  useIdleSignOut(config.idleMinutes, signOutIdle);

  // On first load the browser's own focus order (skip link first) is left alone.
  const firstPath = useRef(location.pathname);
  const lastPath = useRef(location.pathname);
  useEffect(() => {
    setDrawer(false);
    const from = lastPath.current;
    lastPath.current = location.pathname;
    if (firstPath.current === location.pathname) return;
    firstPath.current = '';
    if (inAssistant(from) && inAssistant(location.pathname)) return;
    document.getElementById('main')?.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }, [location.pathname]);

  const logOut = useCallback(async () => {
    // Leave the signed-in pages first, or the session guard sends the now signed-out visitor to /login.
    navigate('/', { replace: true });
    await signOut();
  }, [signOut, navigate]);

  function chooseLanguage(next: Locale) {
    setLocale(next);
    api.updateMe({ language: next }).then(setUser, () => undefined);
  }

  const commands = useMemo<CommandItem[]>(() => {
    const go = (to: string) => () => navigate(to);
    const pages: Array<[string, string, CommandItem['icon']]> = [
      ['/app', t('navHome'), House],
      ['/app/assistant', t('webChatTitle'), MessageCircle],
      ['/app/cases', t('navCases'), FolderClock],
      ['/app/alerts', t('navAlerts'), Bell],
      ['/app/family', t('navFamily'), Users],
      ['/app/recover', t('shMoneyBack'), HandCoins],
      ['/app/goals', t('webGoalsTitle'), Target],
      ['/app/loans', t('webLoansNav'), Landmark],
      ['/app/afford', t('webAffordTitle'), Calculator],
      ['/app/insights', t('webInsightsTitle'), LineChart],
      ['/app/transactions', t('webCoachNavTransactions'), ArrowLeftRight],
      ['/app/statements', t('webCoachNavStatements'), FileUp],
      ['/app/subscriptions', t('webCoachNavSubscriptions'), RefreshCw],
      ['/app/profile-money', t('webCoachNavProfile'), UserRound],
      ['/app/budget', t('webCoachNavBudget'), PiggyBank],
      ['/app/plan', t('webCoachNavPlan'), Sparkles],
      ['/app/reviews', t('webCoachNavReview'), CalendarCheck],
      ['/app/category-rules', t('webCoachNavRules'), Tags],
      ['/app/consents', t('shConsents'), KeyRound],
      ['/app/vault', t('vaultTitle'), FolderLock],
      ['/app/hospitals', t('cashlessHospitals'), Hospital],
      ['/app/settings', t('navSettings'), Settings],
      ['/app/help', t('shHelpSupport'), CircleHelp],
    ];
    return [
      ...pages.map(([to, label, icon]) => ({ id: `page:${to}`, group: 'pages' as const, label, icon, onSelect: go(to) })),
      ...(cases.data ?? []).slice(0, 8).map((item) => ({
        id: `case:${item.id}`,
        group: 'cases' as const,
        label: item.summary ?? t('shCase'),
        hint: item.acting_for ? t('planFor', { name: item.acting_for.label }) : undefined,
        icon: FolderClock,
        onSelect: go(`/app/cases/${item.id}`),
      })),
      { id: 'act:sos', group: 'actions', label: t('startSos'), icon: Siren, onSelect: go('/app/assistant') },
      { id: 'act:scam', group: 'actions', label: t('shReportScam'), icon: ShieldAlert, onSelect: go('/app/scam') },
      { id: 'act:link', group: 'actions', label: t('shLinkAccounts'), icon: Link2, onSelect: go('/app/consents') },
      { id: 'act:family', group: 'actions', label: t('shAddFamily'), icon: UserPlus, onSelect: go('/app/family') },
      { id: 'act:logout', group: 'actions', label: t('dsLogOut'), icon: LogOut, onSelect: () => void logOut() },
    ];
  }, [t, cases.data, navigate, logOut]);

  const user = { name: me.name || t('newUser'), detail: me.city ?? me.phone, phone: me.phone };
  // Money SOS starts in the Saathi chat, which hands hospital emergencies over to /app/sos.
  const sos = { to: '/app/assistant', label: t('moneySos') };
  const actingName = acting.person ? personLabel(acting.person) : t('shYou');
  const accountItems: ProfileItem[] = [
    { label: t('navSettings'), icon: Settings, onSelect: () => navigate('/app/settings') },
    { label: t('shConsents'), icon: KeyRound, onSelect: () => navigate('/app/consents') },
    { label: t('settingsLanguage'), icon: Globe, onSelect: () => navigate('/app/settings#language') },
    { label: t('shHelpSupport'), icon: CircleHelp, onSelect: () => navigate('/app/help') },
  ];
  const accountMenu = { label: t('navAccountMenu', { name: user.name }), items: accountItems, onLogout: () => void logOut() };

  return (
    <div className="grid min-h-dvh grid-cols-[248px_minmax(0,1fr)] bg-paper text-ink max-rail:grid-cols-[72px_minmax(0,1fr)] max-tabs:grid-cols-1">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-[80] focus:rounded-lg focus:bg-white focus:p-3"
      >
        {t('skipToContent')}
      </a>

      {/* Sidebar: full at >1200px, the icon rail at ≤1200px, gone at ≤768px (the tab bar takes over). */}
      <div className="sticky top-0 z-40 h-dvh max-rail:hidden">
        <Sidebar items={nav.primary} sections={nav.sections} sos={sos} user={user} menu={accountMenu} label={t('navMain')} />
      </div>
      <div className="sticky top-0 z-40 hidden h-dvh max-rail:block max-tabs:hidden">
        <Sidebar items={nav.primary} sections={nav.sections} sos={sos} user={user} menu={accountMenu} label={t('navMain')} collapsed />
      </div>

      <div className="flex min-w-0 flex-col">
        <div className="sticky top-0 z-30 pt-[env(safe-area-inset-top)]">
          <TopBar
            crumbs={crumbs}
            onSearch={openPalette}
            actingFor={
              <span className="flex items-center gap-2.5 max-tabs:hidden">
                {config.demoTools && <DemoClock />}
                <ChipMenu
                  label={t('shActingFor', { name: actingName })}
                  icon={<Users size={16} strokeWidth={1.8} aria-hidden />}
                  value={acting.selected}
                  menuLabel={t('shActingForMenu')}
                  choices={[{ id: ME, label: t('shYou') }, ...acting.people.map((row) => ({ id: personId(row), label: personLabel(row) }))]}
                  onChange={acting.select}
                />
              </span>
            }
            language={
              <span className="max-tight:hidden">
                <ChipMenu
                  label={LANGUAGES[locale]}
                  icon={<Globe size={18} strokeWidth={1.8} aria-hidden />}
                  value={locale}
                  menuLabel={t('settingsLanguage')}
                  choices={(Object.keys(LANGUAGES) as Locale[]).map((code) => ({
                    id: code,
                    label: <span lang={code}>{LANGUAGES[code]}</span>,
                  }))}
                  onChange={(id) => chooseLanguage(id as Locale)}
                />
              </span>
            }
            unread={fresh.length}
            onBell={() => setDrawer(true)}
            profile={
              <ProfileMenu user={{ name: user.name, phone: me.phone }} items={accountItems} onLogout={() => void logOut()} />
            }
          />
        </div>

        <DemoBanner />

        {acting.person && (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 bg-night px-7 py-2.5 text-sm text-on-night max-tabs:px-4">
            <span className="font-semibold text-[#9fe3fa]">{t('actingForName', { name: actingName })}</span>
            <span className="text-on-night-body">{t('shActingForNote', { name: actingName })}</span>
            <button type="button" onClick={() => acting.select(ME)} className="ml-auto font-semibold text-white underline-offset-4 hover:underline">
              {t('shBackToYou')}
            </button>
          </div>
        )}

        <main
          id="main"
          tabIndex={-1}
          className="mx-auto w-full max-w-[1240px] flex-1 px-8 pt-[30px] pb-16 outline-none max-tight:px-6 max-tabs:px-4 max-tabs:pt-5 max-tabs:pb-[calc(110px+env(safe-area-inset-bottom))]"
        >
          <Outlet />
        </main>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-30 hidden pb-[env(safe-area-inset-bottom)] max-tabs:block">
        <TabBar items={nav.tabs} sos={sos} label={t('navMain')} more={{ label: t('navMore'), sections: nav.more }} />
      </div>

      <CommandPalette open={palette} onClose={() => setPalette(false)} items={commands} />
      <NotificationsDrawer open={drawer} onClose={() => setDrawer(false)} />
    </div>
  );
}

export function AppShell() {
  return (
    <ActingForProvider>
      <Shell />
    </ActingForProvider>
  );
}