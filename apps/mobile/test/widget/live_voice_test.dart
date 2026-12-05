import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/state/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));

/// Opens Money SOS and starts talking to Saathi.
Future<Harness> talkFromSos(WidgetTester tester, {bool liveVoiceConsent = true, String locale = 'en'}) async {
  useSmallPhone(tester);
  final harness = Harness();
  await harness.pump(tester, session: signedInAs('me'), liveVoiceConsent: liveVoiceConsent, locale: locale);
  await harness.go(tester, '/sos');
  await tester.tap(find.text(lookupAppLocalizations(Locale(locale)).liveVoiceStart));
  await tester.pumpAndSettle();
  return harness;
}

void main() {
  testWidgets('the first live conversation asks, naming Google Gemini; "Not now" connects nothing', (tester) async {
    final harness = await talkFromSos(tester, liveVoiceConsent: false, locale: 'hi');
    expect(find.text(hi.liveVoiceConsentTitle), findsOneWidget);
    expect(find.text(hi.liveVoiceConsentBody), findsOneWidget);
    expect(en.liveVoiceConsentBody, contains('outside India'));
    await tester.tap(find.text(hi.liveVoiceConsentDecline));
    await tester.pumpAndSettle();
    expect(find.text(hi.liveVoiceConsentDeclined), findsOneWidget);
    expect(harness.voice.connections, isEmpty);
    expect(harness.mic.on, isFalse);
  });

  testWidgets('"Allow" is remembered and the conversation starts', (tester) async {
    final harness = await talkFromSos(tester, liveVoiceConsent: false);
    await tester.tap(find.text(en.liveVoiceConsentAllow));
    await tester.pumpAndSettle();
    expect(harness.container.read(settingsProvider).liveVoiceConsent, isTrue);
    expect((await SharedPreferences.getInstance()).getBool('settings.live_voice_consent'), isTrue);
    expect(harness.voice.connections, hasLength(1));
    expect(harness.voice.last.uri.toString(), 'ws://10.0.2.2:8400/ws/voice');
    expect(harness.voice.last.token, 'test-access');
  });

  testWidgets('shows the conversation as it happens: transcript, Saathi speaking, interruptions, reply time', (
    tester,
  ) async {
    final harness = await talkFromSos(tester);
    final socket = harness.voice.last;
    expect(find.text(en.liveVoiceConnecting), findsOneWidget);
    socket.accept();
    await tester.pumpAndSettle();
    expect(find.text(en.liveVoiceListening), findsOneWidget);

    harness.mic.speak();
    await tester.pump();
    expect(socket.frames, [3200]);

    socket
      ..json({'type': 'transcript', 'role': 'user', 'text': 'Aai ko surgery chahiye', 'final': true})
      ..json({'type': 'transcript', 'role': 'agent', 'text': 'Aai ke liye, ', 'final': false})
      ..audio(48000);
    await tester.pump();
    await tester.pump();
    expect(find.text(en.liveVoiceSpeaking), findsOneWidget);
    expect(harness.pcm.played, [48000]);

    socket
      ..json({'type': 'vad', 'state': 'speech_start'})
      ..json({'type': 'interrupted'});
    await tester.pump();
    await tester.pump();
    expect(harness.pcm.flushes, 1);
    expect(find.text(en.liveVoiceListening), findsOneWidget);
    expect(find.textContaining('Aai ke liye,  …'), findsOneWidget);

    socket.json({
      'type': 'turn_complete',
      'timing': {'turn': 1, 'speech_end_to_first_audio_ms': 632, 'speech_end_source': 'server_vad'},
    });
    await tester.pumpAndSettle();
    expect(find.text(en.liveVoiceLatency('0.6')), findsOneWidget);
    expect(find.textContaining('Aai ko surgery chahiye'), findsOneWidget);

    await tester.tap(find.text(en.liveVoiceEnd));
    await tester.pumpAndSettle();
    expect(socket.closed, isTrue);
    expect(find.text(en.liveVoiceEnded), findsOneWidget);
    expect(find.text(en.liveVoiceStart), findsWidgets);
  });

  testWidgets('push-to-talk for noisy places: reconnects, and only audio said while holding goes out', (tester) async {
    final harness = await talkFromSos(tester);
    harness.voice.last.accept();
    await tester.pumpAndSettle();

    await tester.tap(find.text(en.liveVoicePushToTalk));
    await tester.pumpAndSettle();
    expect(harness.voice.connections, hasLength(2));
    expect(harness.voice.connections.first.closed, isTrue);
    final socket = harness.voice.last;
    expect(socket.uri.queryParameters, {'vad': 'manual'});
    expect(find.text(en.liveVoicePushToTalkNote), findsOneWidget);
    socket.accept();
    await tester.pumpAndSettle();

    harness.mic.speak();
    await tester.pump();
    expect(socket.frames, isEmpty);

    final hold = await tester.startGesture(tester.getCenter(find.text(en.liveVoiceHold).last));
    await tester.pump();
    expect(find.text(en.liveVoiceHolding), findsWidgets);
    harness.mic.speak();
    await tester.pump();
    await hold.up();
    await tester.pump();
    harness.mic.speak();
    await tester.pump();

    expect(socket.controls, [
      {'type': 'activity_start'},
      {'type': 'activity_end'},
    ]);
    expect(socket.frames, [3200]);
  });

  testWidgets('when the gateway has no voice set up, it says so', (tester) async {
    final harness = await talkFromSos(tester);
    harness.voice.last.hangUp(1013);
    await tester.pumpAndSettle();
    expect(find.text(en.liveVoiceUnavailable), findsOneWidget);
  });

  testWidgets('Settings shows the live voice consent and withdraws it', (tester) async {
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');
    final live = find.widgetWithText(SwitchListTile, en.liveVoiceSettingTitle);
    await scrollTo(tester, live);
    await tester.ensureVisible(live);
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(live).value, isTrue);
    await tester.tap(live);
    await tester.pumpAndSettle();
    expect(harness.container.read(settingsProvider).liveVoiceConsent, isFalse);
    expect(harness.container.read(settingsProvider).voiceConsent, isTrue, reason: 'read-aloud consent is separate');

    await tester.tap(live);
    await tester.pumpAndSettle();
    expect(find.text(en.liveVoiceConsentTitle), findsOneWidget);
    await tester.tap(find.text(en.liveVoiceConsentAllow));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(live).value, isTrue);
  });
}
