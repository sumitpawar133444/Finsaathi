import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/state/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final greeting = fixtureMap('assistant_greeting')['reply']['text'] as String;

Future<Harness> chatWithReply(WidgetTester tester, {bool voiceConsent = true, String locale = 'en'}) async {
  useSmallPhone(tester);
  final harness = Harness();
  await harness.pump(tester, session: signedInAs('me'), voiceConsent: voiceConsent, locale: locale);
  await harness.go(tester, '/assistant');
  await tester.enterText(find.byType(TextField), 'Hello');
  await tester.tap(find.byTooltip(lookupAppLocalizations(Locale(locale)).chatSend));
  await tester.pumpAndSettle();
  return harness;
}

void main() {
  testWidgets("Listen reads Saathi's reply aloud in the app's language; a second tap stops it", (tester) async {
    final harness = await chatWithReply(tester);
    await tester.tap(find.text(en.voiceListen));
    await tester.pumpAndSettle();
    expect(harness.api.spoken, [(greeting, 'en', true)]);
    expect(harness.playback.played, [(4, 'audio/wav')]);
    expect(harness.playback.playing, isTrue);
    expect(find.text(en.voiceStop), findsOneWidget);

    await tester.tap(find.text(en.voiceStop));
    await tester.pumpAndSettle();
    expect(harness.playback.playing, isFalse);
    expect(find.text(en.voiceListen), findsOneWidget);

    // The clip ending on its own resets the button too.
    await tester.tap(find.text(en.voiceListen));
    await tester.pumpAndSettle();
    harness.playback.finish();
    await tester.pumpAndSettle();
    expect(find.text(en.voiceListen), findsOneWidget);
  });

  testWidgets('a read-aloud failure shows the server message', (tester) async {
    final harness = await chatWithReply(tester);
    harness.api.speakError = const ApiException('Voice is not available right now. Please type instead.', status: 503);
    await tester.tap(find.text(en.voiceListen));
    await tester.pumpAndSettle();
    expect(find.text('Voice is not available right now. Please type instead.'), findsOneWidget);
    expect(harness.playback.played, isEmpty);
  });

  testWidgets('the first voice use asks; "Not now" sends nothing, "Allow" is remembered', (tester) async {
    final harness = await chatWithReply(tester, voiceConsent: false, locale: 'hi');
    await tester.tap(find.text(hi.voiceListen));
    await tester.pumpAndSettle();
    expect(find.text(hi.voiceConsentTitle), findsOneWidget);
    expect(find.text(hi.voiceConsentBody), findsOneWidget);
    await tester.tap(find.text(hi.voiceConsentDecline));
    await tester.pumpAndSettle();
    expect(find.text(hi.voiceConsentDeclined), findsOneWidget);
    expect(harness.api.spoken, isEmpty);
    // Let the message go, so it does not cover the microphone below.
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpAndSettle();

    await tester.tap(find.text(hi.voiceListen));
    await tester.pumpAndSettle();
    await tester.tap(find.text(hi.voiceConsentAllow));
    await tester.pumpAndSettle();
    expect(harness.api.spoken.single.$2, 'hi');
    expect(harness.api.spoken.single.$3, isTrue);
    expect(harness.container.read(settingsProvider).voiceConsent, isTrue);
    expect((await SharedPreferences.getInstance()).getBool('settings.voice_consent'), isTrue);

    // Asked once: the microphone goes straight to recording now, and the upload carries the consent.
    // Not pumpAndSettle while listening: the indicator animates until the recording stops.
    await tester.tap(find.byIcon(Icons.mic));
    await tester.pump();
    await tester.pump();
    expect(find.text(hi.voiceConsentTitle), findsNothing);
    expect(harness.recorder.recording, isTrue);
    await tester.tap(find.byIcon(Icons.stop_circle));
    await tester.pumpAndSettle();
    expect(harness.api.transcribeConsents, [true]);
  });

  testWidgets('declining before the microphone records nothing', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'), voiceConsent: false);
    await harness.go(tester, '/assistant');
    await tester.tap(find.byIcon(Icons.mic));
    await tester.pumpAndSettle();
    expect(find.text(en.voiceConsentTitle), findsOneWidget);
    await tester.tap(find.text(en.voiceConsentDecline));
    await tester.pumpAndSettle();
    expect(harness.recorder.recording, isFalse);
    expect(harness.api.calls.containsKey('transcribe'), isFalse);
  });

  testWidgets('Settings shows the voice consent and withdraws it', (tester) async {
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');
    final voice = find.widgetWithText(SwitchListTile, en.voiceSettingTitle);
    await scrollTo(tester, voice);
    expect(tester.widget<SwitchListTile>(voice).value, isTrue);
    await tester.tap(voice);
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(voice).value, isFalse);
    expect(harness.container.read(settingsProvider).voiceConsent, isFalse);

    await tester.tap(voice);
    await tester.pumpAndSettle();
    expect(find.text(en.voiceConsentTitle), findsOneWidget);
    await tester.tap(find.text(en.voiceConsentAllow));
    await tester.pumpAndSettle();
    expect(tester.widget<SwitchListTile>(voice).value, isTrue);
  });

  testWidgets('the SOS plan can be read aloud with its figures', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/sos');
    await tester.enterText(find.byType(TextField), 'Baba ko hospital le gaye, surgery hai.');
    await scrollTo(tester, find.text('Get my plan'));
    await tester.tap(find.text('Get my plan'));
    await tester.pumpAndSettle();
    await tester.tap(find.text(en.voiceListen));
    await tester.pumpAndSettle();
    final (text, language, consent) = harness.api.spoken.single;
    expect((language, consent), ('en', true));
    expect(text, startsWith(en.planTitle));
    for (final figure in ['₹1,60,000', '₹1,10,000', '₹20,000', '₹30,000']) {
      expect(text, contains(figure));
    }
  });
}
