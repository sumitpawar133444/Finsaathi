import 'package:flutter/foundation.dart';

/// Build-time settings, passed with `--dart-define`:
///
/// * `SAATHI_API_URL`: the 2.0 API. Defaults to the host machine as seen from the Android emulator.
/// * `SAATHI_CERT_PINS`: comma-separated base64 SHA-256 digests of the API's TLS certificate (DER). When set, the
///   app talks only to a server presenting one of these certificates. Required for production builds.
/// * `SAATHI_VOICE_URL`: the voice gateway (live voice, `WS /ws/voice`). Defaults to the host machine as seen from the
///   Android emulator.
/// * `SAATHI_VOICE_CERT_PINS`: the same as `SAATHI_CERT_PINS`, for the voice gateway's certificate.
/// * `SAATHI_HELPLINE`: the Human Saathi phone number. Empty hides the call button.
/// * `SAATHI_DEMO_TOOLS`: show seed and time-travel controls in a release build (they always show in debug).
class AppConfig {
  const AppConfig({
    required this.apiBaseUrl,
    this.certPins = const [],
    this.voiceBaseUrl = _emulatorVoiceUrl,
    this.voiceCertPins = const [],
    this.helpline = '',
    this.demoTools = false,
  });

  factory AppConfig.fromEnvironment() {
    const url = String.fromEnvironment('SAATHI_API_URL', defaultValue: 'http://10.0.2.2:8200');
    const pins = String.fromEnvironment('SAATHI_CERT_PINS');
    const voiceUrl = String.fromEnvironment('SAATHI_VOICE_URL');
    const voicePins = String.fromEnvironment('SAATHI_VOICE_CERT_PINS');
    const helpline = String.fromEnvironment('SAATHI_HELPLINE');
    return AppConfig(
      apiBaseUrl: url,
      certPins: _pins(pins),
      // Empty when a build passes the define without a value.
      voiceBaseUrl: voiceUrl.isEmpty ? _emulatorVoiceUrl : voiceUrl,
      voiceCertPins: _pins(voicePins),
      helpline: helpline,
      demoTools: !kReleaseMode || const bool.fromEnvironment('SAATHI_DEMO_TOOLS'),
    );
  }

  static const _emulatorVoiceUrl = 'http://10.0.2.2:8400';

  static List<String> _pins(String value) =>
      value.split(',').map((pin) => pin.trim()).where((pin) => pin.isNotEmpty).toList();

  final String apiBaseUrl;
  final List<String> certPins;
  final String voiceBaseUrl;
  final List<String> voiceCertPins;
  final String helpline;
  final bool demoTools;

  Uri webSocketUri(String path) {
    final base = Uri.parse(apiBaseUrl);
    return base.replace(scheme: base.scheme == 'https' ? 'wss' : 'ws', path: path);
  }

  /// `WS /ws/voice` on the voice gateway; push-to-talk connects with `vad=manual`.
  Uri voiceUri({required bool pushToTalk}) {
    final base = Uri.parse(voiceBaseUrl);
    return base.replace(
      scheme: base.scheme == 'https' ? 'wss' : 'ws',
      path: '/ws/voice',
      queryParameters: pushToTalk ? const {'vad': 'manual'} : null,
    );
  }
}
