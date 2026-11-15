import 'package:flutter/services.dart';
import 'package:home_widget/home_widget.dart';

/// The Android home-screen widget opens `saathi://sos?mic=1` (see SosWidgetProvider.kt).
const sosWidgetUri = 'saathi://sos?mic=1';

/// Where a home-screen widget tap should take the user inside the app, if anywhere.
String? routeForLaunchUri(Uri? uri) {
  if (uri == null || uri.scheme != 'saathi') return null;
  if (uri.host == 'sos') return uri.queryParameters['mic'] == '1' ? '/sos?mic=1' : '/sos';
  return null;
}

abstract final class WidgetLaunch {
  /// The widget tap that started the app, if it was started that way.
  static Future<String?> initialRoute() async {
    try {
      return routeForLaunchUri(await HomeWidget.initiallyLaunchedFromHomeWidget());
    } on MissingPluginException {
      return null;
    } on PlatformException {
      return null;
    }
  }

  /// Widget taps while the app is already running.
  static Stream<String> taps() =>
      HomeWidget.widgetClicked.map(routeForLaunchUri).where((route) => route != null).cast<String>();
}
