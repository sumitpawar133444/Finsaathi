import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:url_launcher/url_launcher.dart';

import '../api/case_stream.dart';
import '../api/dio_api.dart';
import '../api/models.dart';
import '../api/saathi_api.dart';
import '../api/voice_auth.dart';
import '../core/approval_keys.dart';
import '../core/biometrics.dart';
import '../core/config.dart';
import '../core/live_voice.dart';
import '../core/local_vault.dart';
import '../core/location.dart';
import '../core/media.dart';
import '../core/offline.dart';
import '../core/secure_store.dart';
import '../core/sms_code.dart';
import 'session.dart';

// --- platform and services (tests override these) ---

final configProvider = Provider<AppConfig>((ref) => AppConfig.fromEnvironment());

final sharedPreferencesProvider = Provider<SharedPreferences>(
  (ref) => throw UnimplementedError('Override with the instance loaded in main()'),
);

final secureStoreProvider = Provider<SecureStore>((ref) => const DeviceSecureStore());

final tokenStoreProvider = Provider<TokenStore>((ref) => TokenStore(ref.watch(secureStoreProvider)));

final apiProvider = Provider<SaathiApi>((ref) {
  return DioSaathiApi.create(
    ref.watch(configProvider),
    ref.watch(tokenStoreProvider),
    onSignedOut: () => ref.read(sessionProvider.notifier).sessionEnded(),
  );
});

final caseStreamClientProvider = Provider<CaseStreamClient>(
  (ref) => WebSocketCaseStream(ref.watch(configProvider), ref.watch(tokenStoreProvider)),
);

final biometricsProvider = Provider<Biometrics>((ref) => DeviceBiometrics());

/// The hardware key that signs approvals (G4). Tests use a software fake.
final approvalKeysProvider = Provider<ApprovalKeys>((ref) => const PlatformApprovalKeys());

/// Which kind of key this phone registers: android or ios.
final approvalPlatformProvider = Provider<String>(
  (ref) => defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android',
);

final smsCodeReaderProvider = Provider<SmsCodeReader>((ref) => PlatformSmsCodeReader());

// Live voice (WS /ws/voice on the voice gateway). A fresh microphone and player for each conversation.
final micStreamProvider = Provider.autoDispose<MicStream>((ref) => DeviceMicStream());

final pcmPlayerProvider = Provider.autoDispose<PcmPlayer>((ref) => DevicePcmPlayer());

final voiceConnectorProvider = Provider<VoiceConnector>((ref) => webSocketVoiceConnector(ref.watch(configProvider)));

final voiceAuthProvider = Provider<VoiceAuth>(
  (ref) => TokenVoiceAuth(ref.watch(tokenStoreProvider), ref.watch(apiProvider)),
);

final audioPlaybackProvider = Provider<AudioPlayback>((ref) => DeviceAudioPlayback());

final photoSourceProvider = Provider<PhotoSource>((ref) => DevicePhotoSource());

final statementPickerProvider = Provider<StatementPicker>((ref) => DeviceStatementPicker());

final localVaultProvider = Provider<EncryptedStore>(
  (ref) => LocalVault(
    keys: ref.watch(secureStoreProvider),
    directory: () async => Directory('${(await getApplicationSupportDirectory()).path}/vault'),
  ),
);

final offlineVaultProvider = Provider<OfflineVault>((ref) => OfflineVault(ref.watch(localVaultProvider)));

final caseCacheProvider = Provider<CaseCache>((ref) => CaseCache(ref.watch(localVaultProvider)));

final locationSourceProvider = Provider<LocationSource>((ref) => const DeviceLocationSource());

/// "Now" for scope expiry checks. Tests pin it.
final clockProvider = Provider<DateTime Function()>((ref) => DateTime.now);

/// Opens a web page (a lender's site) outside the app; false when nothing could open it.
final externalLinkProvider = Provider<Future<bool> Function(Uri uri)>(
  (ref) =>
      (uri) => launchUrl(uri, mode: LaunchMode.externalApplication),
);

// --- server data ---

/// Whether sign-in offers "Try the demo".
final demoAvailableProvider = FutureProvider.autoDispose<bool>((ref) => ref.watch(apiProvider).demoAvailable());

/// The signed-in person's demo family; null for everyone else.
final demoProvider = FutureProvider.autoDispose<DemoView?>((ref) => ref.watch(apiProvider).demo());

final readinessProvider = FutureProvider.autoDispose<Readiness>((ref) => ref.watch(apiProvider).readiness());

final alertsProvider = FutureProvider.autoDispose<List<SaathiAlert>>((ref) => ref.watch(apiProvider).alerts());

final consentTemplatesProvider = FutureProvider.autoDispose<List<ConsentTemplate>>(
  (ref) => ref.watch(apiProvider).consentTemplates(),
);

final consentsProvider = FutureProvider.autoDispose<List<Consent>>((ref) => ref.watch(apiProvider).consents());

final familyProvider = FutureProvider.autoDispose<FamilyOverview>((ref) => ref.watch(apiProvider).family());

final appealsProvider = FutureProvider.autoDispose<List<Appeal>>((ref) => ref.watch(apiProvider).appeals());

final appealProvider = FutureProvider.autoDispose.family<Appeal, String>(
  (ref, id) => ref.watch(apiProvider).appeal(id),
);

final moneyOwedProvider = FutureProvider.autoDispose<List<MoneyOwed>>((ref) => ref.watch(apiProvider).moneyOwed());

final approvalDevicesProvider = FutureProvider.autoDispose<List<ApprovalDevice>>(
  (ref) => ref.watch(apiProvider).approvalDevices(),
);

final suspiciousProvider = FutureProvider.autoDispose<FraudScanResult>(
  (ref) => ref.watch(apiProvider).suspiciousActivity(),
);

final scamSosProvider = FutureProvider.autoDispose.family<ScamSosResult, String>(
  (ref, caseId) => ref.watch(apiProvider).scamSos(caseId),
);

final policiesProvider = FutureProvider.autoDispose<List<PolicySummary>>((ref) => ref.watch(apiProvider).policies());

final preauthProvider = FutureProvider.autoDispose.family<PreauthStatus, String>(
  (ref, caseId) => ref.watch(apiProvider).preauthStatus(caseId),
);

final goalsProvider = FutureProvider.autoDispose<List<Goal>>((ref) => ref.watch(apiProvider).listGoals());

final lendersProvider = FutureProvider.autoDispose<LenderCatalogue>((ref) => ref.watch(apiProvider).lenders());

final insightsProvider = FutureProvider.autoDispose<InsightsReport>((ref) => ref.watch(apiProvider).insights());

final netWorthProvider = FutureProvider.autoDispose<NetWorth>((ref) => ref.watch(apiProvider).netWorth());

final creditProvider = FutureProvider.autoDispose<CreditHealth>((ref) => ref.watch(apiProvider).credit());

final conversationsProvider = FutureProvider.autoDispose<List<ConversationSummary>>(
  (ref) => ref.watch(apiProvider).conversations(),
);

final importsProvider = FutureProvider.autoDispose<ImportList>((ref) => ref.watch(apiProvider).imports());

final subscriptionsProvider = FutureProvider.autoDispose<SubscriptionRegister>(
  (ref) => ref.watch(apiProvider).subscriptions(),
);

final categoriesProvider = FutureProvider.autoDispose<List<TxnCategory>>((ref) => ref.watch(apiProvider).categories());

final categoryRulesProvider = FutureProvider.autoDispose<List<CategoryRule>>(
  (ref) => ref.watch(apiProvider).categoryRules(),
);

final moneyProfileProvider = FutureProvider.autoDispose<MoneyProfile>((ref) => ref.watch(apiProvider).moneyProfile());

final profileHistoryProvider = FutureProvider.autoDispose<ProfileHistory>(
  (ref) => ref.watch(apiProvider).profileHistory(),
);

final budgetProvider = FutureProvider.autoDispose<BudgetPlan>((ref) => ref.watch(apiProvider).budget());

final savedScenariosProvider = FutureProvider.autoDispose<List<SavedScenario>>(
  (ref) => ref.watch(apiProvider).savedScenarios(),
);

final reviewsProvider = FutureProvider.autoDispose<ReviewList>((ref) => ref.watch(apiProvider).reviews());

/// One month's review, keyed by (YYYY-MM, language).
final reviewProvider = FutureProvider.autoDispose.family<MonthlyReview, (String, String)>(
  (ref, key) => ref.watch(apiProvider).review(key.$1, language: key.$2),
);
