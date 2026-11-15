import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/models.dart';
import 'providers.dart';
import 'session.dart';

const supportedLanguages = ['en', 'hi', 'mr'];

class AppSettings {
  const AppSettings({required this.locale, required this.languageChosen, required this.biometricLock});

  /// en, hi or mr. Hinglish speakers use the English screens; Saathi still speaks Hinglish on calls.
  final String locale;
  final bool languageChosen;
  final bool biometricLock;
}

final settingsProvider = NotifierProvider<SettingsController, AppSettings>(SettingsController.new);

class SettingsController extends Notifier<AppSettings> {
  static const _locale = 'settings.locale';
  static const _lock = 'settings.biometric_lock';

  @override
  AppSettings build() {
    final prefs = ref.watch(sharedPreferencesProvider);
    final stored = prefs.getString(_locale);
    return AppSettings(
      locale: supportedLanguages.contains(stored) ? stored! : 'en',
      languageChosen: stored != null,
      biometricLock: prefs.getBool(_lock) ?? true,
    );
  }

  Future<void> setLocale(String locale) async {
    if (!supportedLanguages.contains(locale)) return;
    await ref.read(sharedPreferencesProvider).setString(_locale, locale);
    state = AppSettings(locale: locale, languageChosen: true, biometricLock: state.biometricLock);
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
    state = AppSettings(locale: state.locale, languageChosen: state.languageChosen, biometricLock: enabled);
  }
}
