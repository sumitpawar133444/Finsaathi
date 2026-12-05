import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/models.dart';
import 'providers.dart';
import 'session.dart';

const supportedLanguages = ['en', 'hi', 'mr'];

class AppSettings {
  const AppSettings({
    required this.locale,
    required this.languageChosen,
    required this.biometricLock,
    this.voiceConsent = false,
    this.liveVoiceConsent = false,
  });

  /// en, hi or mr. Hinglish speakers use the English screens; Saathi still speaks Hinglish on calls.
  final String locale;
  final bool languageChosen;
  final bool biometricLock;

  /// The user agreed that recordings and read-aloud text go to Sarvam AI for processing (M15). Sent with every
  /// voice request; Settings withdraws it.
  final bool voiceConsent;

  /// The user agreed that live conversations stream their voice to Google's Gemini on Google Cloud, which may process
  /// it outside India. Separate from [voiceConsent], which covers another provider; Settings withdraws it.
  final bool liveVoiceConsent;

  AppSettings copyWith({
    String? locale,
    bool? languageChosen,
    bool? biometricLock,
    bool? voiceConsent,
    bool? liveVoiceConsent,
  }) => AppSettings(
    locale: locale ?? this.locale,
    languageChosen: languageChosen ?? this.languageChosen,
    biometricLock: biometricLock ?? this.biometricLock,
    voiceConsent: voiceConsent ?? this.voiceConsent,
    liveVoiceConsent: liveVoiceConsent ?? this.liveVoiceConsent,
  );
}

final settingsProvider = NotifierProvider<SettingsController, AppSettings>(SettingsController.new);

class SettingsController extends Notifier<AppSettings> {
  static const _locale = 'settings.locale';
  static const _lock = 'settings.biometric_lock';
  static const _voice = 'settings.voice_consent';
  static const _liveVoice = 'settings.live_voice_consent';

  @override
  AppSettings build() {
    final prefs = ref.watch(sharedPreferencesProvider);
    final stored = prefs.getString(_locale);
    return AppSettings(
      locale: supportedLanguages.contains(stored) ? stored! : 'en',
      languageChosen: stored != null,
      biometricLock: prefs.getBool(_lock) ?? true,
      voiceConsent: prefs.getBool(_voice) ?? false,
      liveVoiceConsent: prefs.getBool(_liveVoice) ?? false,
    );
  }

  Future<void> setLocale(String locale) async {
    if (!supportedLanguages.contains(locale)) return;
    await ref.read(sharedPreferencesProvider).setString(_locale, locale);
    state = state.copyWith(locale: locale, languageChosen: true);
    if (ref.read(sessionProvider).signedIn) {
      try {
        await ref.read(apiProvider).updateMe(language: locale);
      } on ApiException {
        // The screens already switched; the server copy updates next time.
      }
    }
  }

  Future<void> setBiometricLock(bool enabled) async {
    await ref.read(sharedPreferencesProvider).setBool(_lock, enabled);
    state = state.copyWith(biometricLock: enabled);
  }

  Future<void> setVoiceConsent(bool allowed) async {
    await ref.read(sharedPreferencesProvider).setBool(_voice, allowed);
    state = state.copyWith(voiceConsent: allowed);
  }

  Future<void> setLiveVoiceConsent(bool allowed) async {
    await ref.read(sharedPreferencesProvider).setBool(_liveVoice, allowed);
    state = state.copyWith(liveVoiceConsent: allowed);
  }
}
