import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'api/models.dart';
import 'features/alerts/alerts_page.dart';
import 'features/assistant/assistant_page.dart';
import 'features/coach/budget_page.dart';
import 'features/coach/category_rules_page.dart';
import 'features/coach/money_profile_page.dart';
import 'features/coach/plan_page.dart';
import 'features/coach/review_page.dart';
import 'features/coach/sms_import_page.dart';
import 'features/coach/statements_page.dart';
import 'features/coach/subscriptions_page.dart';
import 'features/coach/transactions_page.dart';
import 'features/consents/consent_webview_page.dart';
import 'features/consents/consents_page.dart';
import 'features/family/family_page.dart';
import 'features/fraud/scam_sos_page.dart';
import 'features/goals/goals_page.dart';
import 'features/home/home_page.dart';
import 'features/hospitals/hospitals_page.dart';
import 'features/insights/insights_page.dart';
import 'features/loans/afford_page.dart';
import 'features/loans/loans_page.dart';
import 'features/more/approval_devices_page.dart';
import 'features/more/more_page.dart';
import 'features/onboarding/onboarding_pages.dart';
import 'features/recover/appeal_pages.dart';
import 'features/recover/recover_page.dart';
import 'features/sos/sos_page.dart';
import 'features/timeline/case_timeline_page.dart';
import 'features/vault/vault_page.dart';
import 'state/session.dart';
import 'state/settings.dart';
import 'widgets/app_shell.dart';

/// Where a home-screen widget tap that started the app should land after sign-in (set in main).
final initialLaunchRouteProvider = Provider<String?>((ref) => null);

const _signedOutRoutes = {'/welcome', '/onboarding/language', '/onboarding/phone', '/onboarding/otp'};

/// A route's parameters: a map passed as `extra`, overridden by the query string.
Map<String, String> _params(GoRouterState state) => {
  if (state.extra case final Map<Object?, Object?> extra)
    for (final MapEntry(:key, :value) in extra.entries)
      if (key is String && value != null) key: '$value',
  ...state.uri.queryParameters,
};

final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier<int>(0);
  ref.listen(sessionProvider, (_, _) => refresh.value++);
  ref.onDispose(refresh.dispose);
  var pendingLaunch = ref.read(initialLaunchRouteProvider);

  String? redirect(BuildContext context, GoRouterState state) {
    final session = ref.read(sessionProvider);
    final location = state.matchedLocation;
    switch (session.status) {
      case SessionStatus.loading:
        return location == '/splash' ? null : '/splash';
      case SessionStatus.signedOut:
        if (_signedOutRoutes.contains(location)) return null;
        return ref.read(settingsProvider).languageChosen ? '/onboarding/phone' : '/welcome';
      case SessionStatus.signedIn:
        if (session.needsProfile) return location == '/onboarding/profile' ? null : '/onboarding/profile';
        if (location == '/splash' || _signedOutRoutes.contains(location)) {
          final target = pendingLaunch ?? '/home';
          pendingLaunch = null;
          return target;
        }
        return null;
    }
  }

  return GoRouter(
    initialLocation: '/splash',
    refreshListenable: refresh,
    redirect: redirect,
    routes: [
      GoRoute(path: '/splash', builder: (_, _) => const SplashPage()),
      // First run (design system §8): welcome → language → phone → code → (new users: about you) → link accounts
      // → all set. Returning users go from the code straight to Home.
      GoRoute(path: '/welcome', builder: (_, _) => const WelcomePage()),
      GoRoute(path: '/onboarding/language', builder: (_, _) => const LanguagePage()),
      GoRoute(path: '/onboarding/phone', builder: (_, _) => const PhonePage()),
      GoRoute(
        path: '/onboarding/otp',
        builder: (_, state) => OtpPage(
          phone: state.uri.queryParameters['phone'] ?? '',
          resendAfterSeconds: int.tryParse(state.uri.queryParameters['wait'] ?? '') ?? 30,
        ),
      ),
      GoRoute(path: '/onboarding/profile', builder: (_, _) => const ProfilePage()),
      GoRoute(path: '/onboarding/link', builder: (_, _) => const LinkAccountsPage()),
      GoRoute(path: '/onboarding/all-set', builder: (_, _) => const AllSetPage()),
      StatefulShellRoute.indexedStack(
        builder: (_, _, shell) => AppShell(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [GoRoute(path: '/home', builder: (_, _) => const HomePage())],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/alerts',
                builder: (_, _) => const AlertsPage(),
                routes: [
                  GoRoute(
                    path: ':id',
                    builder: (_, state) => AlertDetailPage(alertId: state.pathParameters['id']!),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/recover',
                builder: (_, _) => const RecoverPage(),
                routes: [
                  GoRoute(path: 'appeals/new', builder: (_, _) => const NewAppealPage()),
                  GoRoute(
                    path: 'appeals/:id',
                    builder: (_, state) => AppealDetailPage(appealId: state.pathParameters['id']!),
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [GoRoute(path: '/family', builder: (_, _) => const FamilyPage())],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/more',
                builder: (_, _) => const MorePage(),
                routes: [
                  // ?template= highlights that purpose, e.g. affordability from "Can I afford it?".
                  GoRoute(
                    path: 'consents',
                    builder: (_, state) => ConsentsPage(highlight: state.uri.queryParameters['template']),
                  ),
                  GoRoute(path: 'vault', builder: (_, _) => const VaultPage()),
                  GoRoute(path: 'approval-devices', builder: (_, _) => const ApprovalDevicesPage()),
                ],
              ),
              // ?add=1 opens the add form, filled in from Saathi's goal draft (name, type, target_amount,
              // target_date) when those are given.
              GoRoute(
                path: '/goals',
                builder: (_, state) => GoalsPage(
                  prefill: state.uri.queryParameters['add'] == '1'
                      ? GoalDraft.fromJson(state.uri.queryParameters)
                      : null,
                ),
              ),
            ],
          ),
        ],
      ),
      // Money SOS on Home opens Saathi chat (?voice=1: holding it starts a live voice conversation); a hospital worry
      // there leads on to /sos with the text filled in.
      GoRoute(
        path: '/assistant',
        builder: (_, state) => AssistantPage(startVoice: state.uri.queryParameters['voice'] == '1'),
      ),
      GoRoute(
        path: '/assistant/:id',
        builder: (_, state) =>
            AssistantPage(key: ValueKey(state.pathParameters['id']), conversationId: state.pathParameters['id']),
      ),
      GoRoute(
        path: '/sos',
        builder: (_, state) => SosPage(
          startListening: state.uri.queryParameters['mic'] == '1',
          initialText: state.uri.queryParameters['text'],
        ),
      ),
      GoRoute(
        path: '/cases/:id',
        builder: (_, state) => CaseTimelinePage(caseId: state.pathParameters['id']!),
      ),
      GoRoute(path: '/scam-sos', builder: (_, _) => const ScamSosPage()),
      GoRoute(
        path: '/scam-sos/:caseId',
        builder: (_, state) => ScamSosResultPage(
          caseId: state.pathParameters['caseId']!,
          initial: state.extra is ScamSosResult ? state.extra! as ScamSosResult : null,
        ),
      ),
      GoRoute(path: '/hospitals', builder: (_, _) => const HospitalsPage()),
      // Loans and "Can I afford it?" (M11), filled in from query parameters or a map in `extra` (chat, Home).
      GoRoute(
        path: '/loans',
        builder: (_, state) {
          final params = _params(state);
          return LoansPage(
            category: params['category'],
            amount: params['amount'],
            tenureMonths: int.tryParse(params['tenure_months'] ?? ''),
          );
        },
      ),
      GoRoute(
        path: '/afford',
        builder: (_, state) {
          final params = _params(state);
          return AffordPage(
            item: params['item'],
            price: params['price'],
            category: params['category'],
            downPayment: params['down_payment'],
          );
        },
      ),
      // Money picture (M12): ?tab=spending|net-worth|credit|what-if, and salary_delay_days for the what-if.
      GoRoute(
        path: '/insights',
        builder: (_, state) => InsightsPage(
          tab: state.uri.queryParameters['tab'],
          salaryDelayDays: int.tryParse(state.uri.queryParameters['salary_delay_days'] ?? ''),
        ),
      ),
      // FinSaathi Coach (C1-C5): statement uploads and pasted bank SMS (?text= fills in shared text), the transaction
      // list with category fixes, learned rules, subscriptions.
      GoRoute(
        path: '/statements',
        builder: (_, _) => const StatementsPage(),
        routes: [
          GoRoute(
            path: 'sms',
            builder: (_, state) => SmsImportPage(initialText: state.uri.queryParameters['text']),
          ),
        ],
      ),
      GoRoute(path: '/transactions', builder: (_, _) => const TransactionsPage()),
      GoRoute(path: '/category-rules', builder: (_, _) => const CategoryRulesPage()),
      GoRoute(path: '/subscriptions', builder: (_, _) => const SubscriptionsPage()),
      // Coach C6-C7: the money profile, the budget plan and the what-if planner. /plan takes ?scenarios= (a JSON
      // list, from chat) and allocate_to to model straight away, or ?goal= to bring that goal back on track.
      GoRoute(path: '/profile-money', builder: (_, _) => const MoneyProfilePage()),
      GoRoute(path: '/budget', builder: (_, _) => const BudgetPage()),
      GoRoute(
        path: '/plan',
        builder: (_, state) {
          final params = _params(state);
          return PlanPage(
            scenarios: planScenariosFromQuery(params['scenarios']),
            allocateTo: params['allocate_to'],
            goalId: params['goal'],
          );
        },
      ),
      // Coach C9: the monthly review, from More, Home's "review is ready" card, the alert and chat.
      GoRoute(
        path: '/reviews',
        builder: (_, _) => const ReviewsPage(),
        routes: [
          GoRoute(
            path: ':month',
            builder: (_, state) => ReviewPage(month: state.pathParameters['month']!),
          ),
        ],
      ),
      GoRoute(
        path: '/consent-approval',
        builder: (_, state) => ConsentWebViewPage(url: state.extra! as String),
      ),
    ],
  );
});
