import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import 'api/models.dart';
import 'features/alerts/alerts_page.dart';
import 'features/consents/consent_webview_page.dart';
import 'features/consents/consents_page.dart';
import 'features/family/family_page.dart';
import 'features/fraud/scam_sos_page.dart';
import 'features/home/home_page.dart';
import 'features/hospitals/hospitals_page.dart';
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
                  GoRoute(path: 'consents', builder: (_, _) => const ConsentsPage()),
                  GoRoute(path: 'vault', builder: (_, _) => const VaultPage()),
                ],
              ),
            ],
          ),
        ],
      ),
      GoRoute(
        path: '/sos',
        builder: (_, state) => SosPage(
          startListening: state.uri.queryParameters['mic'] == '1',
          recording: state.extra is List<int> ? state.extra! as List<int> : null,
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
      GoRoute(
        path: '/consent-approval',
        builder: (_, state) => ConsentWebViewPage(url: state.extra! as String),
      ),
    ],
  );
});
