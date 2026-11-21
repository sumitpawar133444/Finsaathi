import 'package:flutter/foundation.dart';

/// Build-time settings, passed with `--dart-define`:
///
/// * `SAATHI_API_URL`: the 2.0 API. Defaults to the host machine as seen from the Android emulator.
/// * `SAATHI_CERT_PINS`: comma-separated base64 SHA-256 digests of the API's TLS certificate (DER). When set, the
///   app talks only to a server presenting one of these certificates. Required for production builds.
/// * `SAATHI_HELPLINE`: the Human Saathi phone number. Empty hides the call button.
/// * `SAATHI_DEMO_TOOLS`: show seed and time-travel controls in a release build (they always show in debug).
class AppConfig {
  const AppConfig({required this.apiBaseUrl, this.certPins = const [], this.helpline = '', this.demoTools = false});

  factory AppConfig.fromEnvironment() {
    const url = String.fromEnvironment('SAATHI_API_URL', defaultValue: 'http://10.0.2.2:8200');
    const pins = String.fromEnvironment('SAATHI_CERT_PINS');
    const helpline = String.fromEnvironment('SAATHI_HELPLINE');
    return AppConfig(
      apiBaseUrl: url,
      certPins: pins.split(',').map((pin) => pin.trim()).where((pin) => pin.isNotEmpty).toList(),
      helpline: helpline,
      demoTools: !kReleaseMode || const bool.fromEnvironment('SAATHI_DEMO_TOOLS'),
    );
  }

  final String apiBaseUrl;
  final List<String> certPins;
  final String helpline;
  final bool demoTools;

  Uri webSocketUri(String path) {
    final base = Uri.parse(apiBaseUrl);
    return base.replace(scheme: base.scheme == 'https' ? 'wss' : 'ws', path: path);
  }
}
