import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, Suspense, useState, type ComponentType, type ReactNode } from 'react';
import { createBrowserRouter, Navigate, RouterProvider, useLocation, useRouteError, type RouteObject } from 'react-router';

import { ApiError } from './api/client';
import { ConfirmProvider, ToastProvider } from './components/feedback';
import { LinkButton, Spinner } from './components/ui';
import { I18nProvider, useI18n } from './i18n/I18nProvider';
import type { Locale } from './lib/format';
import { Landing } from './pages/public/Landing';
import { RequireSession, SessionProvider } from './state/session';

/**
 * A page loaded on first visit, so the landing page ships only its own code. Created once, at module load. The
 * landing page itself stays eager: it is prerendered and hydrated (scripts/prerender.mjs).
 */
function lazyPage<K extends string>(load: () => Promise<{ [key in K]: ComponentType }>, name: K): ComponentType {
  const Lazy = lazy(async () => ({ default: (await load())[name] as ComponentType<object> }));
  return function Page() {
    return (
      <Suspense fallback={<Spinner />}>
        <Lazy />
      </Suspense>
    );
  };
}

const site = {
  Layout: lazyPage(() => import('./components/layout/PublicLayout'), 'PublicLayout'),
  Privacy: lazyPage(() => import('./pages/public/Privacy'), 'Privacy'),
  NotFound: lazyPage(() => import('./pages/public/NotFound'), 'NotFound'),
  Login: lazyPage(() => import('./pages/public/Login'), 'Login'),
};

const app = {
  Shell: lazyPage(() => import('./components/layout/AppShell'), 'AppShell'),
  Home: lazyPage(() => import('./pages/app/Home'), 'Home'),
  Assistant: lazyPage(() => import('./pages/app/Assistant'), 'Assistant'),
  Sos: lazyPage(() => import('./pages/app/Sos'), 'Sos'),
  Alerts: lazyPage(() => import('./pages/app/Alerts'), 'Alerts'),
  Cases: lazyPage(() => import('./pages/app/Cases'), 'Cases'),
  CaseDetail: lazyPage(() => import('./pages/app/CaseDetail'), 'CaseDetail'),
  Family: lazyPage(() => import('./pages/app/Family'), 'Family'),
  Consents: lazyPage(() => import('./pages/app/Consents'), 'Consents'),
  Recover: lazyPage(() => import('./pages/app/Recover'), 'Recover'),
  AppealList: lazyPage(() => import('./pages/app/Recover'), 'AppealList'),
  AppealNew: lazyPage(() => import('./pages/app/Recover'), 'AppealNew'),
  AppealDetail: lazyPage(() => import('./pages/app/Recover'), 'AppealDetail'),
  MoneyOwed: lazyPage(() => import('./pages/app/Recover'), 'MoneyOwedList'),
  Goals: lazyPage(() => import('./pages/app/Goals'), 'Goals'),
  Loans: lazyPage(() => import('./pages/app/Loans'), 'Loans'),
  Afford: lazyPage(() => import('./pages/app/Afford'), 'Afford'),
  Insights: lazyPage(() => import('./pages/app/Insights'), 'Insights'),
  Transactions: lazyPage(() => import('./pages/app/Transactions'), 'Transactions'),
  Statements: lazyPage(() => import('./pages/app/Statements'), 'Statements'),
  CategoryRules: lazyPage(() => import('./pages/app/CategoryRules'), 'CategoryRules'),
  Subscriptions: lazyPage(() => import('./pages/app/Subscriptions'), 'Subscriptions'),
  ProfileMoney: lazyPage(() => import('./pages/app/ProfileMoney'), 'ProfileMoney'),
  Budget: lazyPage(() => import('./pages/app/Budget'), 'Budget'),
  Plan: lazyPage(() => import('./pages/app/Plan'), 'Plan'),
  Reviews: lazyPage(() => import('./pages/app/Reviews'), 'Reviews'),
  ReviewMonth: lazyPage(() => import('./pages/app/Reviews'), 'ReviewMonth'),
  Vault: lazyPage(() => import('./pages/app/Vault'), 'Vault'),
  Hospitals: lazyPage(() => import('./pages/app/Hospitals'), 'Hospitals'),
  ScamSos: lazyPage(() => import('./pages/app/ScamSos'), 'ScamSos'),
  ScamResult: lazyPage(() => import('./pages/app/ScamSos'), 'ScamResult'),
  Settings: lazyPage(() => import('./pages/app/Settings'), 'Settings'),
  Help: lazyPage(() => import('./pages/app/Help'), 'Help'),
};

// Written out (not config.demoTools) so production builds drop the gallery chunk entirely.
const galleryEnabled = import.meta.env.DEV || import.meta.env.VITE_SAATHI_DEMO_TOOLS === 'true';
const DesignGallery = galleryEnabled ? lazyPage(() => import('./ds/Gallery'), 'DesignGallery') : null;

function RouteError() {
  const error = useRouteError();
  const { t } = useI18n();
  if (import.meta.env.DEV) console.error(error);
  return (
    <div role="alert" className="grid min-h-[60vh] place-items-center px-4 text-center">
      <div>
        <h1 className="text-2xl font-bold">{t('crashTitle')}</h1>
        <p className="mt-2 text-muted">{t('crashBody')}</p>
        <div className="mt-6 flex justify-center gap-2">
          <button type="button" className="font-semibold text-cyan-ink" onClick={() => window.location.reload()}>
            {t('retry')}
          </button>
          <LinkButton to="/">{t('goHome')}</LinkButton>
        </div>
      </div>
    </div>
  );
}

/** The old sign-in address: keep links and bookmarks working, with any ?next=. */
function ToLogin() {
  const { search } = useLocation();
  return <Navigate to={`/login${search}`} replace />;
}

export const routes: RouteObject[] = [
  {
    path: '/',
    errorElement: <RouteError />,
    children: [
      { index: true, element: <Landing /> },
      {
        element: <site.Layout />,
        children: [
          { path: 'privacy', element: <site.Privacy /> },
          { path: '*', element: <site.NotFound /> },
        ],
      },
    ],
  },
  { path: '/login', element: <site.Login />, errorElement: <RouteError /> },
  { path: '/signin', element: <ToLogin /> },
  ...(DesignGallery ? [{ path: '/design', element: <DesignGallery />, errorElement: <RouteError /> }] : []),
  {
    path: '/app',
    element: (
      <RequireSession>
        <app.Shell />
      </RequireSession>
    ),
    errorElement: <RouteError />,
    children: [
      { index: true, element: <app.Home /> },
      // One route for both, so the chat keeps its state when a new conversation gets its address.
      { path: 'assistant/:id?', element: <app.Assistant /> },
      { path: 'sos', element: <app.Sos /> },
      { path: 'alerts', element: <app.Alerts /> },
      { path: 'cases', element: <app.Cases /> },
      { path: 'cases/:id', element: <app.CaseDetail /> },
      {
        path: 'recover',
        element: <app.Recover />,
        children: [
          { index: true, element: <Navigate to="appeals" replace /> },
          { path: 'appeals', element: <app.AppealList /> },
          { path: 'appeals/new', element: <app.AppealNew /> },
          { path: 'appeals/:id', element: <app.AppealDetail /> },
          { path: 'money-owed', element: <app.MoneyOwed /> },
        ],
      },
      { path: 'family', element: <app.Family /> },
      { path: 'goals', element: <app.Goals /> },
      { path: 'loans', element: <app.Loans /> },
      { path: 'afford', element: <app.Afford /> },
      { path: 'insights', element: <app.Insights /> },
      { path: 'transactions', element: <app.Transactions /> },
      { path: 'statements', element: <app.Statements /> },
      { path: 'category-rules', element: <app.CategoryRules /> },
      { path: 'subscriptions', element: <app.Subscriptions /> },
      { path: 'profile-money', element: <app.ProfileMoney /> },
      { path: 'budget', element: <app.Budget /> },
      { path: 'plan', element: <app.Plan /> },
      { path: 'reviews', element: <app.Reviews /> },
      { path: 'reviews/:month', element: <app.ReviewMonth /> },
      { path: 'vault', element: <app.Vault /> },
      { path: 'hospitals', element: <app.Hospitals /> },
      { path: 'scam', element: <app.ScamSos /> },
      { path: 'scam/:id', element: <app.ScamResult /> },
      { path: 'consents', element: <app.Consents /> },
      { path: 'settings', element: <app.Settings /> },
      { path: 'help', element: <app.Help /> },
      { path: '*', element: <site.NotFound /> },
    ],
  },
];

export function makeQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Client errors (4xx) will not fix themselves; only retry network and server failures.
        retry: (count, error) => count < 2 && !(error instanceof ApiError && error.status !== undefined && error.status < 500),
      },
      mutations: { retry: false },
    },
  });
}

export function Providers({
  children,
  client,
  locale,
  startLocale,
}: {
  children: ReactNode;
  client: QueryClient;
  /** Fixes the language (tests). */
  locale?: Locale;
  /** The language of prerendered HTML: the first render matches it, then the visitor's saved choice applies. */
  startLocale?: Locale;
}) {
  return (
    <QueryClientProvider client={client}>
      <I18nProvider locale={locale} startLocale={startLocale}>
        <ToastProvider>
          <ConfirmProvider>
            <SessionProvider>{children}</SessionProvider>
          </ConfirmProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>
  );
}

export function App({ hydrating = false }: { hydrating?: boolean }) {
  const [router] = useState(() => createBrowserRouter(routes));
  const [queryClient] = useState(makeQueryClient);
  return (
    <Providers client={queryClient} startLocale={hydrating ? 'en' : undefined}>
      <RouterProvider router={router} />
    </Providers>
  );
}
