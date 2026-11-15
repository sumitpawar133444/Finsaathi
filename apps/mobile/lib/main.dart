import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'api/models.dart';
import 'app.dart';
import 'core/launch.dart';
import 'router.dart';
import 'state/providers.dart';

/// The bundled fonts are under the SIL Open Font License, which travels with them.
void _registerFontLicenses() {
  const fonts = {'Anek Latin': 'AnekLatin', 'Anek Devanagari': 'AnekDevanagari', 'Inter': 'Inter'};
  LicenseRegistry.addLicense(() async* {
    for (final entry in fonts.entries) {
      yield LicenseEntryWithLineBreaks([entry.key], await rootBundle.loadString('assets/fonts/OFL-${entry.value}.txt'));
    }
  });
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  _registerFontLicenses();
  final prefs = await SharedPreferences.getInstance();
  final launchRoute = await WidgetLaunch.initialRoute();
  final container = ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(prefs),
      initialLaunchRouteProvider.overrideWithValue(launchRoute),
    ],
    // Retry only when the network dropped; a refusal from the server will not change by asking again.
    retry: (count, error) => error is ApiException && error.offline && count < 2 ? Duration(seconds: 2 << count) : null,
  );
  // Widget taps while Saathi is open go straight to the SOS screen.
  StreamSubscription<String>? taps;
  taps = WidgetLaunch.taps().listen(
    (route) => container.read(routerProvider).go(route),
    onError: (_) => taps?.cancel(),
  );
  runApp(UncontrolledProviderScope(container: container, child: const SaathiApp()));
}
