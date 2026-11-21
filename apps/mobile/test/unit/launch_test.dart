import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/core/config.dart';
import 'package:saathi/core/launch.dart';

void main() {
  test('the home-screen widget opens SOS with the microphone on', () {
    expect(routeForLaunchUri(Uri.parse(sosWidgetUri)), '/sos?mic=1');
    expect(routeForLaunchUri(Uri.parse('saathi://sos')), '/sos');
    expect(routeForLaunchUri(Uri.parse('https://evil.example/sos')), isNull);
    expect(routeForLaunchUri(Uri.parse('saathi://transfer')), isNull);
    expect(routeForLaunchUri(null), isNull);
  });

  test('the live timeline uses ws for http and wss for https', () {
    expect(
      const AppConfig(apiBaseUrl: 'http://10.0.2.2:8200').webSocketUri('/ws/cases/1').toString(),
      'ws://10.0.2.2:8200/ws/cases/1',
    );
    expect(
      const AppConfig(apiBaseUrl: 'https://api.saathi.example').webSocketUri('/ws/cases/1').toString(),
      'wss://api.saathi.example/ws/cases/1',
    );
  });
}
