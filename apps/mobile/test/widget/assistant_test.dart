import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/features/alerts/alerts_page.dart';
import 'package:saathi/features/assistant/assistant_page.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/home/home_page.dart';
import 'package:saathi/features/sos/sos_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const sosText = 'Baba ko hospital le gaye, surgery hai. Deposit maang rahe hain.';
const emiText = 'Mera EMI Friday ko hai lekin salary Monday ko aayegi';
const carAsk = 'Sure. Roughly how much will the car cost? A rough figure is fine.';
final carVerdict = fixtureMap('assistant_car_2')['reply']['text'] as String;

List<String> starters(AppLocalizations l10n) => [
  l10n.chatStarterCar,
  l10n.chatStarterSalary,
  l10n.chatStarterHospital,
  l10n.chatStarterScam,
];

/// Signs Rahul in and opens the chat on a 360dp phone at 1.3x text, the hardest common case.
Future<Harness> openChat(WidgetTester tester, {String locale = 'en'}) async {
  useSmallPhone(tester, textScale: 1.3);
  final harness = Harness();
  await harness.pump(tester, session: signedInAs('me'), locale: locale);
  await harness.go(tester, '/assistant');
  return harness;
}

Future<void> send(WidgetTester tester, String text, [AppLocalizations? l10n]) async {
  await tester.enterText(find.byType(TextField), text);
  await tester.tap(find.byTooltip((l10n ?? en).chatSend));
  await tester.pumpAndSettle();
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder historyRow(String title) => find.descendant(of: find.byType(ListTile), matching: find.text(title));

void main() {
  testWidgets('a starter sends at once: Saathi types, then replies', (tester) async {
    final harness = await openChat(tester);
    expect(find.text(en.chatEmptyTitle), findsOneWidget);
    for (final starter in starters(en)) {
      expect(find.widgetWithText(ActionChip, starter), findsOneWidget);
    }

    harness.api.holdSend = Completer<void>();
    await tester.tap(find.widgetWithText(ActionChip, en.chatStarterCar));
    await tester.pump();
    expect(find.text(en.chatTyping), findsOneWidget);
    expect(find.text(en.chatStarterCar), findsOneWidget, reason: 'the message shows while it is sent');
    expect(find.byType(ActionChip), findsNothing);

    harness.api.holdSend!.complete();
    await tester.pumpAndSettle();
    expect(harness.api.sentMessages, [(en.chatStarterCar, null)]);
    expect(find.text(en.chatTyping), findsNothing);
    expect(find.text(carAsk), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('the car question continues in the same conversation and ends with the verdict card and its actions', (
    tester,
  ) async {
    final harness = await openChat(tester);
    await tester.tap(find.widgetWithText(ActionChip, en.chatStarterCar));
    await tester.pumpAndSettle();
    expect(find.text(carAsk), findsOneWidget);
    await send(tester, '8 lakh');

    final carId = fixtureMap('assistant_car_1')['conversation']['id'] as String;
    expect(harness.api.sentMessages.last, ('8 lakh', carId));
    expect(find.text(carVerdict), findsOneWidget);
    expect(find.text(en.affordVerdictNotNow), findsOneWidget);
    expect(find.text(en.affordSourceAccounts), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'See all options'), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'Compare loans'), findsOneWidget);

    await tapVisible(tester, find.text(en.evidenceTitle));
    expect(find.text('Price'), findsOneWidget);
    expect(find.textContaining('Source: user_message · conversation_messages/'), findsOneWidget);
    expect(find.textContaining('Source: aa:mock · core.decision.afford:monthly_income'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets('an EMI reply shows the cash-flow card, where each number comes from, and opens Alerts', (tester) async {
    await openChat(tester);
    await send(tester, emiText);

    expect(find.text(en.chatCashflowTitle), findsOneWidget);
    expect(find.text('salary account · XXXXXXXX4521'), findsOneWidget);
    expect(find.text(en.chatBalanceOn(formatDay('2026-12-02', 'en'))), findsOneWidget);
    expect(find.text('₹11,000'), findsOneWidget);
    expect(find.text(en.chatLowestOn(formatDay('2026-12-09', 'en'))), findsOneWidget);
    expect(find.text('-₹17,000'), findsOneWidget);
    expect(find.text(en.chatNextEmiOn(formatDay('2026-12-05', 'en'))), findsOneWidget);
    expect(find.text('₹14,200'), findsOneWidget);
    expect(find.text(en.chatShortfallOn(formatDay('2026-12-05', 'en'))), findsOneWidget);
    expect(find.text('₹4,400'), findsOneWidget);
    expect(find.text('Source: core.signals.cashflow_forecast'), findsOneWidget);

    expect(find.textContaining('aa:mock'), findsNothing, reason: 'the sources start collapsed');
    await tapVisible(tester, find.text(en.evidenceTitle));
    expect(find.text('Shortfall'), findsOneWidget);
    expect(find.text('Expected balance on the due date'), findsOneWidget);
    expect(find.text('Dec 5, 2026'), findsOneWidget, reason: 'the EMI due date reads as a date');
    expect(find.textContaining('Source: aa:mock · fi_snapshot:'), findsWidgets);
    expect(find.textContaining('EMI + buffer - expected balance'), findsOneWidget);
    expect(find.textContaining('Checked '), findsWidgets);
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.text('See ways to cover it'));
    expect(find.byType(AlertsPage), findsOneWidget);
  });

  testWidgets('the hospital action opens Money SOS with what the user said filled in', (tester) async {
    final harness = await openChat(tester);
    await send(tester, sosText);
    expect(find.text(fixtureMap('assistant_hospital')['reply']['text'] as String), findsOneWidget);

    await tapVisible(tester, find.text('Start Money SOS'));
    expect(find.byType(SosPage), findsOneWidget);
    final field = tester.widget<TextField>(find.descendant(of: find.byType(SosPage), matching: find.byType(TextField)));
    expect(field.controller!.text, sosText);

    await scrollTo(tester, find.text('Get my plan'));
    await tester.tap(find.text('Get my plan'));
    await tester.pumpAndSettle();
    expect(harness.api.calls['openCase'], {'text': sosText, 'acting_for': null});
  });

  testWidgets('a readiness reply shows the score card; its action goes Home', (tester) async {
    await openChat(tester);
    await send(tester, 'How prepared am I for an emergency?');
    expect(find.text('Your crisis readiness score is 62. These fixes would raise it the most.'), findsOneWidget);
    expect(find.text('62'), findsOneWidget);
    expect(find.text('• Add a health top-up (+12 points)'), findsOneWidget);
    expect(find.text('• Build 1 more month of emergency fund (+5 points)'), findsOneWidget);
    expect(tester.takeException(), isNull);

    await tapVisible(tester, find.text('See my readiness'));
    expect(find.byType(HomePage), findsOneWidget);
  });

  test('open actions map to screens in one place; goals, afford and loans open filled in; consents can mark one', () {
    ChatAction open(String route, [Json params = const {}]) =>
        ChatAction(kind: 'open', label: route, route: route, params: params);

    final sos = targetFor(open('sos', {'text': sosText}))!;
    expect(
      (Uri.parse(sos.location).path, Uri.parse(sos.location).queryParameters['text'], sos.push),
      ('/sos', sosText, true),
    );
    expect(targetFor(open('sos'))!.location, '/sos');
    const screens = {
      'scam_sos': '/scam-sos',
      'money_owed': '/recover',
      'appeal_new': '/recover/appeals/new',
      'hospitals': '/hospitals',
      'consents': '/more/consents',
      'alerts': '/alerts',
      'readiness': '/home',
      'help': '/more',
    };
    for (final MapEntry(key: route, value: location) in screens.entries) {
      expect(targetFor(open(route))?.location, location, reason: route);
    }
    expect(assistantRoutesNotBuiltYet, isEmpty);
    final draft = {'name': 'Car', 'type': 'vehicle', 'target_amount': '1000000.00', 'target_date': '2028-12-31'};
    final goals = targetFor(open('goals', draft))!;
    expect((Uri.parse(goals.location).path, goals.push), ('/goals', false));
    expect(Uri.parse(goals.location).queryParameters, {'add': '1', ...draft});
    expect(targetFor(open('goals'))!.location, '/goals');

    final afford = targetFor(open('afford', {'item': 'car', 'price': '800000.00', 'category': 'car', 'x': 'y'}))!;
    expect((Uri.parse(afford.location).path, afford.push), ('/afford', true));
    expect(Uri.parse(afford.location).queryParameters, {'item': 'car', 'price': '800000.00', 'category': 'car'});
    expect(targetFor(open('afford'))!.location, '/afford');
    final loans = targetFor(open('loans', {'category': 'car', 'tenure_months': 60, 'amount': '640000.00'}))!;
    expect((Uri.parse(loans.location).path, loans.push), ('/loans', true));
    expect(Uri.parse(loans.location).queryParameters, {
      'category': 'car',
      'amount': '640000.00',
      'tenure_months': '60',
    });
    final consents = targetFor(open('consents', {'template': 'affordability'}))!;
    expect((consents.location, consents.push), ('/more/consents?template=affordability', false));
    expect(targetFor(const ChatAction(kind: 'reply', label: 'Hi', reply: 'Hi')), isNull);
  });

  test('fact values read as rupees, dates and months; other values as sent', () {
    ChatFact fact(String key, Object? value) => ChatFact(
      key: key,
      label: key,
      value: value,
      evidence: const Evidence(source: 's', sourceRef: 'r'),
    );
    expect(chatFactValue(fact('shortfall', '4400.00'), 'en'), '₹4,400');
    expect(chatFactValue(fact('emi_due_date', '2026-12-05'), 'en'), 'Dec 5, 2026');
    expect(chatFactValue(fact('target_month', '2027-06'), 'en'), 'June 2027');
    expect(chatFactValue(fact('readiness_score', 62), 'en'), '62');
    expect(chatFactValue(fact('helpline', '18002660000'), 'en'), '18002660000');
    expect(chatFactValue(fact('loan_20_down_emi_to_income', '0.300'), 'en'), '30%');
    expect(chatFactValue(fact('best_rate_max', '9.50'), 'en'), '9.50%');
    expect(chatFactValue(fact('loan_20_down_rate_min', '8.55'), 'en'), '8.55%');
  });

  testWidgets('history: rename and delete from the long-press menu, then reopen a conversation', (tester) async {
    final harness = await openChat(tester);
    final rows = fixtureList('assistant_conversations');
    final hospital = rows.firstWhere((row) => row['intent'] == 'hospital');
    final readiness = rows.firstWhere((row) => row['intent'] == 'readiness');

    await tester.tap(find.byTooltip(en.chatHistory));
    await tester.pumpAndSettle();
    expect(find.text(en.chatHistory), findsWidgets);
    expect(historyRow(readiness['title'] as String), findsOneWidget);
    expect(find.text(en.chatUpdated(formatDate(DateTime.parse('2026-12-02T14:00:00Z'), 'en'))), findsWidgets);

    await tester.longPress(historyRow(readiness['title'] as String));
    await tester.pumpAndSettle();
    await tester.tap(find.text(en.chatRename));
    await tester.pumpAndSettle();
    final titleField = find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField));
    expect(tester.widget<TextField>(titleField).controller!.text, readiness['title']);
    await tester.enterText(titleField, 'My readiness');
    await tester.tap(find.text(en.chatSave));
    await tester.pumpAndSettle();
    expect(harness.api.calls['renameConversation'], {'id': readiness['id'], 'title': 'My readiness'});
    expect(historyRow('My readiness'), findsOneWidget);

    await tester.tap(find.byTooltip(en.chatOptionsFor(hospital['title'] as String)));
    await tester.pumpAndSettle();
    await tester.tap(find.text(en.chatDelete));
    await tester.pumpAndSettle();
    expect(find.text(en.chatDeleteConfirm), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, en.chatDelete));
    await tester.pumpAndSettle();
    expect(harness.api.calls['deleteConversation'], hospital['id']);
    expect(historyRow(hospital['title'] as String), findsNothing);

    await tapVisible(tester, historyRow('I want to buy a car'));
    expect(find.byType(BottomSheet), findsNothing);
    expect(find.text(carVerdict), findsOneWidget);
    await scrollTo(tester, find.text(carAsk));
    expect(find.text(carAsk), findsOneWidget);

    await tester.tap(find.byTooltip(en.chatNewConversation));
    await tester.pumpAndSettle();
    expect(find.text(en.chatEmptyTitle), findsOneWidget);
    await send(tester, 'Hello');
    expect(harness.api.sentMessages.last, ('Hello', null));
  });

  testWidgets('/assistant/:id reopens a conversation; an unknown one can be retried', (tester) async {
    final harness = await openChat(tester);
    final carId = fixtureMap('assistant_car_conversation')['id'] as String;
    await harness.go(tester, '/assistant/$carId');
    expect(find.text(carVerdict), findsOneWidget);
    await send(tester, 'Thanks');
    expect(harness.api.sentMessages.last, ('Thanks', carId));

    await harness.go(tester, '/assistant/not-a-conversation');
    expect(find.text('Conversation not found.'), findsOneWidget);
    expect(find.text(en.retry), findsOneWidget);
  });

  testWidgets('a failed send keeps the message with Try again', (tester) async {
    final harness = await openChat(tester);
    harness.api.sendError = const ApiException('Saathi could not answer just now.', status: 503);
    await tester.tap(find.widgetWithText(ActionChip, en.chatStarterCar));
    await tester.pumpAndSettle();
    expect(find.text('Saathi could not answer just now.'), findsOneWidget);
    expect(find.text(en.chatNotSent), findsOneWidget);
    expect(find.text(en.chatStarterCar), findsOneWidget);

    harness.api.sendError = null;
    await tester.tap(find.text(en.retry));
    await tester.pumpAndSettle();
    expect(harness.api.sentMessages, [(en.chatStarterCar, null), (en.chatStarterCar, null)]);
    expect(find.text(en.chatNotSent), findsNothing);
    expect(find.text(carAsk), findsOneWidget);
  });

  testWidgets('talking to Saathi fills the message box to check; bubbles and the mic have labels', (tester) async {
    final harness = await openChat(tester);
    final semantics = tester.ensureSemantics();
    await tester.tap(find.byTooltip(en.liveVoiceStart));
    await tester.pumpAndSettle();
    harness.voice.last
      ..accept()
      ..json({'type': 'transcript', 'role': 'user', 'text': sosText, 'final': true});
    await tester.pumpAndSettle();
    expect(find.text(en.liveVoiceListening), findsOneWidget);
    await tester.tap(find.text(en.liveVoiceUseWords));
    await tester.pumpAndSettle();
    expect(tester.widget<TextField>(find.byType(TextField)).controller!.text, sosText);
    expect(find.text(en.chatTranscriptCheck), findsOneWidget);
    expect(harness.voice.last.closed, isTrue);

    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    expect(harness.api.sentMessages.single, (sosText, null));
    expect(find.bySemanticsLabel(en.chatYouSaid(sosText)), findsOneWidget);
    final reply = fixtureMap('assistant_hospital')['reply']['text'] as String;
    expect(find.bySemanticsLabel(en.chatSaathiSaid(reply)), findsOneWidget);
    semantics.dispose();

    harness.mic.allowed = false;
    await tester.tap(find.byTooltip(en.liveVoiceStart));
    await tester.pumpAndSettle();
    expect(find.text(en.micDenied), findsOneWidget);
    expect(harness.voice.connections, hasLength(1), reason: 'a refused microphone opens no connection');
  });

  for (final (code, l10n, greeting, fixture) in [
    ('hi', hi, 'नमस्ते', 'assistant_greeting_hi'),
    ('mr', mr, 'नमस्कार, तुम्ही काय करू शकता?', 'assistant_greeting_mr'),
  ]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: the empty state, the starters and a reply', (tester) async {
      await openChat(tester, locale: code);
      expect(find.text(l10n.chatEmptyTitle), findsOneWidget);
      expect(find.text(l10n.chatEmptyBody), findsOneWidget);
      expect(find.text(l10n.chatTitle), findsOneWidget);
      for (final starter in starters(l10n)) {
        expect(find.widgetWithText(ActionChip, starter), findsOneWidget);
      }
      for (final starter in starters(en)) {
        expect(find.text(starter), findsNothing);
      }

      await send(tester, greeting, l10n);
      final reply = fixtureMap(fixture)['reply'] as Map;
      expect(find.text(reply['text'] as String), findsOneWidget);
      final quickReplies = [for (final action in reply['actions'] as List) (action as Map)['label']];
      expect(quickReplies, starters(l10n), reason: "the starters are the server's own quick replies");
      for (final label in quickReplies) {
        expect(find.widgetWithText(ActionChip, label as String), findsOneWidget);
      }
      expect(tester.takeException(), isNull);
    });
  }

  test('Hindi and Marathi translate every chat string', () {
    List<String> strings(AppLocalizations l10n) => [
      l10n.chatEmptyTitle,
      l10n.chatEmptyBody,
      ...starters(l10n),
      l10n.chatHint,
      l10n.chatSend,
      l10n.chatMicStart,
      l10n.chatMicStop,
      l10n.chatTranscriptCheck,
      l10n.chatTyping,
      l10n.chatYouSaid('x'),
      l10n.chatSaathiSaid('x'),
      l10n.chatNotSent,
      l10n.chatHistory,
      l10n.chatNoConversations,
      l10n.chatNewConversation,
      l10n.chatUpdated('x'),
      l10n.chatOptionsFor('x'),
      l10n.chatRename,
      l10n.chatRenameTitle,
      l10n.chatSave,
      l10n.chatDelete,
      l10n.chatDeleteConfirm,
      l10n.chatCashflowTitle,
      l10n.chatBalanceOn('x'),
      l10n.chatLowestOn('x'),
      l10n.chatNextEmiOn('x'),
      l10n.chatShortfallOn('x'),
      l10n.chatBalanceTrend(14),
    ];
    final english = strings(en);
    for (final (code, other) in [('hi', strings(hi)), ('mr', strings(mr))]) {
      for (var i = 0; i < english.length; i++) {
        expect(other[i], isNot(english[i]), reason: '$code: "${english[i]}"');
        expect(other[i], isNotEmpty);
      }
    }
  });
}
