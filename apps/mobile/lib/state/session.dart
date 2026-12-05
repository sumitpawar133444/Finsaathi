import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderOrFamily;

import '../api/models.dart';
import 'providers.dart';
import 'settings.dart';

enum SessionStatus { loading, signedOut, signedIn }

class SessionState {
  const SessionState(this.status, {this.me, this.needsProfile = false});

  const SessionState.loading() : this(SessionStatus.loading);
  const SessionState.signedOut() : this(SessionStatus.signedOut);

  final SessionStatus status;
  final Me? me;
  final bool needsProfile;

  bool get signedIn => status == SessionStatus.signedIn;
}

final sessionProvider = NotifierProvider<SessionController, SessionState>(SessionController.new);

/// Who is signed in. Restores the session at start (from the keystore), signs in with phone OTP, signs out.
class SessionController extends Notifier<SessionState> {
  static const _cachedMe = 'session.me';

  @override
  SessionState build() {
    unawaited(Future.microtask(_restore));
    return const SessionState.loading();
  }

  Future<void> _restore() async {
    if (await ref.read(tokenStoreProvider).refreshToken() == null) {
      state = const SessionState.signedOut();
      return;
    }
    try {
      _signedIn(await ref.read(apiProvider).me());
    } on ApiException catch (error) {
      final cached = error.offline ? await _loadCachedMe() : null;
      state = cached != null ? SessionState(SessionStatus.signedIn, me: cached) : const SessionState.signedOut();
    }
  }

  void _signedIn(Me me, {bool? needsProfile}) {
    state = SessionState(
      SessionStatus.signedIn,
      me: me,
      needsProfile: needsProfile ?? (me.name.isEmpty || (me.city ?? '').isEmpty),
    );
    unawaited(ref.read(secureStoreProvider).write(_cachedMe, jsonEncode(me.toJson())));
  }

  Future<Me?> _loadCachedMe() async {
    final raw = await ref.read(secureStoreProvider).read(_cachedMe);
    return raw == null ? null : Me.fromJson(jsonDecode(raw) as Json);
  }

  /// Sends a sign-in code to +91 [tenDigits].
  Future<OtpSent> requestOtp(String tenDigits) =>
      ref.read(apiProvider).requestOtp('+91$tenDigits', language: ref.read(settingsProvider).locale);

  Future<void> verifyOtp(String tenDigits, String code) async {
    final result = await ref
        .read(apiProvider)
        .verifyOtp('+91$tenDigits', code, device: 'Saathi app · ${Platform.operatingSystem}');
    _signedIn(result.user, needsProfile: result.needsProfile);
  }

  /// Try the demo: signs in as a fresh synthetic family's first person, in the app's language. The router then
  /// opens Home (demo people already have a name and city).
  Future<DemoSession> startDemo() async {
    final result = await ref.read(apiProvider).startDemo(language: ref.read(settingsProvider).locale);
    _signedIn(result.auth.user, needsProfile: false);
    return result;
  }

  /// Signs in as [person] of the same demo family; everything shown for the previous person is fetched again.
  Future<DemoSession> switchDemoPerson(String person) async {
    final result = await ref.read(apiProvider).switchDemoPerson(person);
    _signedIn(result.auth.user, needsProfile: false);
    for (final provider in <ProviderOrFamily>[
      demoProvider,
      readinessProvider,
      alertsProvider,
      consentsProvider,
      familyProvider,
      appealsProvider,
      appealProvider,
      moneyOwedProvider,
      approvalDevicesProvider,
      suspiciousProvider,
      scamSosProvider,
      policiesProvider,
      preauthProvider,
      goalsProvider,
      insightsProvider,
      netWorthProvider,
      creditProvider,
      conversationsProvider,
      importsProvider,
      subscriptionsProvider,
      categoryRulesProvider,
      moneyProfileProvider,
      profileHistoryProvider,
      budgetProvider,
      savedScenariosProvider,
      reviewsProvider,
      reviewProvider,
    ]) {
      ref.invalidate(provider);
    }
    return result;
  }

  Future<void> saveProfile({required String name, required String city}) async {
    _signedIn(await ref.read(apiProvider).updateMe(name: name.trim(), city: city.trim()), needsProfile: false);
  }

  Future<void> signOut() async {
    await ref.read(apiProvider).logout();
    await ref.read(secureStoreProvider).write(_cachedMe, null);
    state = const SessionState.signedOut();
  }

  /// Deletes the account on the server, then everything this phone kept for it.
  Future<void> deleteAccount(String code) async {
    await ref.read(apiProvider).deleteAccount(code);
    await ref.read(localVaultProvider).wipe();
    await signOut();
  }

  /// The server refused to refresh the session (expired, or used elsewhere).
  void sessionEnded() {
    state = const SessionState.signedOut();
  }
}
