import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/core/media.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/coach/coach_widgets.dart';
import 'package:saathi/features/coach/sms_import_page.dart';
import 'package:saathi/features/coach/subscriptions_page.dart';
import 'package:saathi/features/more/more_page.dart';
import 'package:saathi/l10n/app_localizations.dart';
import 'package:saathi/widgets/common.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const googleOne = '64ca0919-00e3-576b-8a7c-3336c49f013a';
const checkInAlert = 'a813d2bc-14f5-4e73-a4f5-060cd4ba3df4';
const priceChangeAlert = '7968da3c-b0d8-4c3d-88e9-690c9e69515c';

const pastedSms =
    'VM-HDFCBK\nRs.649.00 debited from a/c XX7788 on 20-12-26 to NETFLIX. Ref 123456.\r\n\r\n'
    'Your OTP for login is 482910. Do not share it.\n\n\n'
    'Rs 99 spent on HDFC Bank Card XX7788 at JIOSAAVN on 05-12-26.';

Future<Harness> open(WidgetTester tester, String location, {String locale = 'en', Harness? harness}) async {
  useSmallPhone(tester, textScale: 1.3);
  final h = harness ?? Harness();
  await h.pump(tester, session: signedInAs('me'), locale: locale);
  await h.go(tester, location);
  return h;
}

Future<void> tapVisible(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.pumpAndSettle();
  await tester.tap(finder);
  await tester.pumpAndSettle();
}

Finder line(String label, String value) =>
    find.descendant(of: find.widgetWithText(CoachLine, label), matching: find.text(value));

/// The [label] button on the card of the subscription named [merchant].
Finder answerOn(String merchant, String label) => find.descendant(
  of: find.ancestor(of: find.text(merchant), matching: find.byType(SaathiCard)),
  matching: find.widgetWithText(OutlinedButton, label),
);

Harness pdfHarness({String? password, String fixture = 'import_detail_pdf'}) {
  final harness = Harness();
  harness.statements.file = PickedDocument(name: 'hdfc_statement.pdf', bytes: utf8.encode('%PDF-1.7 synthetic'));
  harness.api
    ..pdfPassword = password
    ..uploadFixture = fixture;
  return harness;
}

Future<void> upload(WidgetTester tester, AppLocalizations l10n) async {
  await tapVisible(tester, find.text(l10n.coachStatementsConsent));
  await tapVisible(tester, find.widgetWithText(FilledButton, l10n.coachStatementsPick));
}

Future<void> typePassword(WidgetTester tester, String password, AppLocalizations l10n) async {
  await tester.enterText(find.descendant(of: find.byType(AlertDialog), matching: find.byType(TextField)), password);
  await tester.tap(find.widgetWithText(FilledButton, l10n.coachPdfPasswordOpen));
  await tester.pumpAndSettle();
}

void main() {
  group('PDF statements', () {
    testWidgets('a protected PDF asks for the password and retries; a wrong one asks again', (tester) async {
      final harness = await open(tester, '/statements', harness: pdfHarness(password: 'RAHU0101'));
      await upload(tester, en);
      expect(find.text(en.coachPdfPasswordTitle), findsOneWidget);
      expect(find.text(en.coachPdfPasswordWrong), findsNothing);
      expect(tester.takeException(), isNull);

      await typePassword(tester, 'guess', en);
      expect(find.text(en.coachPdfPasswordWrong), findsOneWidget, reason: 'the server refused it again');
      await typePassword(tester, 'RAHU0101', en);

      expect(harness.api.uploadPasswords, [null, 'guess', 'RAHU0101']);
      expect(find.byType(AlertDialog), findsNothing);
      await tester.ensureVisible(find.text(en.coachStatementsSummaryTitle));
      expect(find.text('hdfc_statement.pdf'), findsWidgets);
      expect(line(en.coachImportRowsRead, '10'), findsOneWidget);
      expect(find.text(en.coachImportNeedsReview), findsNothing);
      await tapVisible(tester, find.text(en.evidenceTitle));
      expect(find.textContaining('statement_pdf · imports/e26c827a'), findsWidgets);
    });

    testWidgets('cancelling the password dialog uploads nothing more and shows no error', (tester) async {
      final harness = await open(tester, '/statements', harness: pdfHarness(password: 'RAHU0101'));
      await upload(tester, en);
      await tester.tap(find.text(en.cancel));
      await tester.pumpAndSettle();
      expect(harness.api.uploadPasswords, [null]);
      expect(find.text(en.coachStatementsSummaryTitle), findsNothing);
      expect(find.byIcon(Icons.error_outline), findsNothing);
    });

    testWidgets('needs_review shows the balance gap with its sources, and the upload is tagged', (tester) async {
      await open(tester, '/statements', harness: pdfHarness(fixture: 'import_needs_review'));
      await upload(tester, en);
      await tester.ensureVisible(find.text(en.coachImportNeedsReview).first);
      expect(find.text(en.coachImportNeedsReviewBody), findsOneWidget);
      expect(find.text(en.coachReviewBalanceMismatch), findsOneWidget);
      expect(line(en.coachReviewGap, '-₹2,499'), findsOneWidget);
      await tapVisible(tester, find.text(en.evidenceTitle));
      expect(find.text('Difference to explain (printed - computed)'), findsOneWidget);
      expect(find.text('Closing balance printed on the statement'), findsOneWidget);
      expect(
        find.textContaining('statement_pdf · imports/ae83d3f6-28be-45c2-9e3e-d24e9818a042#balance_check'),
        findsWidgets,
      );
      await scrollTo(tester, find.widgetWithText(CoachTag, en.coachImportNeedsReview));
      expect(find.widgetWithText(CoachTag, en.coachImportNeedsReview), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('a scanned PDF says it can\'t be read and what to upload instead', (tester) async {
      final harness = pdfHarness(fixture: 'import_needs_review');
      harness.api.uploadJson = {
        ...fixtureMap('import_needs_review'),
        'review': [
          {'code': 'scanned_pdf_ocr_unavailable', 'detail': 'This PDF has no text layer.', 'pages': 1},
        ],
      };
      await open(tester, '/statements', harness: harness);
      await upload(tester, en);
      await tester.ensureVisible(find.text(en.coachReviewScanned));
      expect(find.text(en.coachReviewScanned), findsOneWidget);
      expect(find.widgetWithText(CoachLine, en.coachReviewGap), findsNothing);
    });
  });

  group('bank SMS', () {
    test('pasted text splits into one SMS per block; a first-line sender ID becomes the sender', () {
      final now = DateTime(2026, 12, 26, 10, 30);
      final messages = splitPastedSms(pastedSms, now);
      expect(messages.map((m) => m.sender), ['VM-HDFCBK', pastedSmsSender, pastedSmsSender]);
      expect(messages.first.body, startsWith('Rs.649.00 debited'));
      expect(messages.first.toJson()['received_at'], '2026-12-26T10:30:00.000');
      expect(splitPastedSms('  \n\n ', now), isEmpty);
    });

    testWidgets('paste, agree, send: the server summary with sent, read and duplicates', (tester) async {
      final harness = await open(tester, '/statements');
      await tapVisible(tester, find.widgetWithText(OutlinedButton, en.coachStatementsPasteSms));
      expect(find.byType(SmsImportPage), findsOneWidget);
      expect(find.text(en.coachSmsAutoNote), findsOneWidget, reason: 'automatic reading is not built');

      await tester.enterText(find.byType(TextField), pastedSms);
      await tester.pumpAndSettle();
      expect(find.text(en.coachSmsCount(3)), findsOneWidget);
      final send = find.widgetWithText(FilledButton, en.coachSmsSubmit);
      expect(tester.widget<FilledButton>(send).onPressed, isNull, reason: 'consent first');

      await tapVisible(tester, find.text(en.coachSmsConsent));
      await tapVisible(tester, send);
      expect(harness.api.calls['importSms'], {'messages': 3, 'agree': true});
      expect(harness.api.smsBatches.single.first.sender, 'VM-HDFCBK');

      await tester.ensureVisible(find.text(en.coachSmsSummaryTitle));
      expect(line(en.coachSmsSent, '3'), findsOneWidget);
      expect(line(en.coachImportRowsRead, '72'), findsOneWidget);
      expect(line(en.coachImportRowsAdded, '66'), findsOneWidget);
      expect(line(en.coachImportRowsDuplicate, '6'), findsOneWidget);
      expect(find.text(en.coachSmsLeftOutNote), findsOneWidget);
      expect(find.text(en.coachSmsCount(0)), findsOneWidget, reason: 'the pasted text is cleared');
      await tapVisible(tester, find.text(en.evidenceTitle));
      expect(find.textContaining('sms · imports/6d36e645'), findsWidgets);
      expect(tester.takeException(), isNull);
    });

    testWidgets('shared text arrives filled in', (tester) async {
      await open(tester, '/statements/sms?text=${Uri.encodeQueryComponent('Rs 99 spent at JIOSAAVN')}');
      expect(find.text('Rs 99 spent at JIOSAAVN'), findsOneWidget);
      expect(find.text(en.coachSmsCount(1)), findsOneWidget);
    });
  });

  group('subscriptions', () {
    testWidgets('server totals, duplicates and each subscription with status and next charge', (tester) async {
      await open(tester, '/subscriptions');
      expect(line(en.coachSubsMonthly, '₹1,815'), findsOneWidget);
      expect(line(en.coachSubsYearly, '₹21,780'), findsOneWidget);
      expect(line(en.coachSubsCounted, '6'), findsOneWidget);
      expect(find.text(en.coachSubsNote), findsOneWidget);
      await tapVisible(tester, find.text(en.evidenceTitle).first);
      expect(find.text('Subscriptions a year'), findsOneWidget);
      expect(
        find.textContaining("core.signals.subscriptions · sum of each subscription's latest price"),
        findsOneWidget,
      );

      await scrollTo(tester, find.text(en.coachSubsDuplicate('Spotify, JioSaavn', '₹2,856')));
      await scrollTo(tester, find.text('cult.fit'));
      expect(find.text(en.coachSubsStatusStopped), findsOneWidget);
      expect(find.text(en.coachSubsLastSeen(formatDay('2026-09-03', 'en'))), findsOneWidget);
      expect(find.text(en.coachSubsMissed(3)), findsOneWidget);

      await scrollTo(tester, find.text(en.coachSubsPriceChange('₹119', '₹139')));
      expect(find.text(en.coachSubsStatusPriceChanged), findsOneWidget);
      expect(find.text(en.coachSubsAmountCadence('₹139', en.coachSubsCadenceMonthly)), findsOneWidget);
      expect(find.text(en.coachSubsNext(formatDay('2027-01-12', 'en'))), findsOneWidget);
      expect(tester.takeException(), isNull);
    });

    testWidgets('"Still using" sends the answer; an answer already given is shown as chosen', (tester) async {
      final harness = await open(tester, '/subscriptions');
      await scrollTo(tester, answerOn('Netflix', en.coachSubsNotUsing));
      expect(find.text(en.coachSubsStatusUnused), findsWidgets);
      expect(tester.widget<OutlinedButton>(answerOn('Netflix', en.coachSubsNotUsing)).onPressed, isNull);

      await scrollTo(tester, find.text(en.coachSubsCheckIn));
      await tapVisible(tester, answerOn('Google One', en.coachSubsUsing));
      expect(harness.api.calls['subscriptionFeedback'], {'id': googleOne, 'feedback': 'using'});
      expect(find.text(en.coachSubsSavedUsing), findsOneWidget);
      await tester.pumpAndSettle();
      expect(find.text(en.coachSubsCheckIn), findsNothing, reason: 'the server closed the check-in');

      await tapVisible(tester, answerOn('Google One', en.coachSubsIgnore));
      expect(harness.api.calls['subscriptionFeedback'], {'id': googleOne, 'feedback': 'ignore'});
      expect(find.text(en.coachSubsSavedIgnore), findsOneWidget);
    });

    testWidgets('with nothing to look in, it says how to add data', (tester) async {
      final harness = Harness()
        ..api.subscriptionRegister = {
          ...fixtureMap('subscriptions'),
          'has_data': false,
          'subscriptions': <Object>[],
          'duplicates': <Object>[],
        };
      await open(tester, '/subscriptions', harness: harness);
      expect(find.text(en.coachSubsEmpty), findsOneWidget);
    });
  });

  group('subscription alerts', () {
    testWidgets('the 7 new kinds are listed', (tester) async {
      await open(tester, '/alerts');
      for (final title in [
        'Cancel Netflix to save ₹7,788 a year',
        'Still using Google One?',
        'You pay for 2 music subscriptions',
        "Epaper Subscription didn't charge around 9 Dec 2026",
        'New subscription: Audible, ₹199',
        'Spotify went up from ₹119 to ₹139',
        'cult.fit seems to have stopped',
      ]) {
        await scrollTo(tester, find.text(title));
        expect(find.text(title), findsOneWidget);
      }
      expect(tester.takeException(), isNull);
    });

    testWidgets('a check-in answers from the alert; every kind leads to Subscriptions', (tester) async {
      final harness = await open(tester, '/alerts');
      await harness.go(tester, '/alerts/$checkInAlert');
      expect(find.text('Still using Google One?'), findsOneWidget);
      for (final answer in ['I still use it', "I don't use it: remind me to cancel", 'Stop alerts about it']) {
        expect(find.widgetWithText(OutlinedButton, answer), findsOneWidget);
      }
      await tapVisible(tester, find.widgetWithText(OutlinedButton, "I don't use it: remind me to cancel"));
      expect(harness.api.calls['subscriptionFeedback'], {'id': googleOne, 'feedback': 'not_using'});
      expect(find.text(en.coachSubsSavedNotUsing), findsOneWidget);

      await harness.go(tester, '/alerts/$priceChangeAlert');
      expect(find.text('Spotify went up from ₹119 to ₹139'), findsOneWidget);
      await scrollTo(tester, find.text(en.coachSubsOpen));
      await tapVisible(tester, find.text(en.coachSubsOpen));
      expect(find.byType(SubscriptionsPage), findsOneWidget);
    });

    testWidgets('the cancel reminder lists its step, and existing alerts read as before', (tester) async {
      final harness = await open(tester, '/alerts/b814caae-7b40-4155-a573-00744a238519');
      expect(find.text("Cancel it in the merchant's app, or stop the mandate with your bank"), findsOneWidget);
      expect(find.byType(OutlinedButton), findsNothing, reason: 'no answers on a cancel reminder');
      final emi = fixtureList('alerts').first;
      await harness.go(tester, '/alerts/${emi['id']}');
      expect(find.text(emi['title'] as String), findsOneWidget);
      expect(find.text(en.coachSubsOpen), findsNothing);
    });
  });

  testWidgets('chat: the subscriptions card shows the totals and opens the list', (tester) async {
    final harness = await open(tester, '/assistant');
    await tester.enterText(find.byType(TextField), 'What am I paying for every month?');
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    expect(find.text(en.coachSubsTitle), findsOneWidget);
    expect(find.text('₹1,815'), findsWidgets);
    expect(find.text('₹21,780'), findsWidgets);
    expect(find.text('cult.fit · ${en.coachSubsStatusStopped}'), findsOneWidget);
    final action = ChatAction.fromJson(
      (fixtureMap('assistant_subscriptions')['reply']['actions'] as List).first as Map<String, dynamic>,
    );
    expect(targetFor(action)?.location, '/subscriptions');
    expect(tester.takeException(), isNull);
    await tapVisible(tester, find.text('See my subscriptions'));
    expect(find.byType(SubscriptionsPage), findsOneWidget);
    expect(harness.api.sentMessages.single.$1, 'What am I paying for every month?');
  });

  testWidgets('More leads to Subscriptions and to Paste bank SMS', (tester) async {
    final harness = await open(tester, '/more');
    for (final (title, page) in [(en.coachStatementsPasteSms, SmsImportPage), (en.coachSubsTitle, SubscriptionsPage)]) {
      await tester.scrollUntilVisible(
        find.widgetWithText(ListTile, title),
        200,
        scrollable: find.descendant(of: find.byType(MorePage), matching: find.byType(Scrollable)).first,
      );
      await tapVisible(tester, find.widgetWithText(ListTile, title));
      expect(find.byType(page), findsOneWidget);
      harness.router.pop();
      await tester.pumpAndSettle();
    }
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: PDF password, SMS, subscriptions and alerts fit at 1.3x', (
      tester,
    ) async {
      final harness = await open(
        tester,
        '/statements',
        locale: code,
        harness: pdfHarness(password: 'RAHU0101'),
      );
      expect(find.text(l10n.coachStatementsPick), findsOneWidget);
      await upload(tester, l10n);
      expect(find.text(l10n.coachPdfPasswordTitle), findsOneWidget);
      expect(tester.takeException(), isNull);
      await typePassword(tester, 'guess', l10n);
      expect(find.text(l10n.coachPdfPasswordWrong), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.tap(find.text(l10n.cancel));
      await tester.pumpAndSettle();

      await harness.go(tester, '/statements/sms');
      expect(find.text(l10n.coachSmsTitle), findsOneWidget);
      expect(find.text(l10n.coachSmsAutoNote), findsOneWidget);
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/subscriptions');
      expect(line(l10n.coachSubsMonthly, '₹1,815'), findsOneWidget);
      await scrollTo(tester, find.text(l10n.coachSubsPriceChange('₹119', '₹139')));
      expect(find.text(l10n.coachSubsStatusPriceChanged), findsOneWidget);
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/alerts/$checkInAlert');
      final alert = fixtureList('alerts').firstWhere((row) => row['id'] == checkInAlert);
      final text = (alert['data'] as Map)['text'] as Map;
      expect(find.text((text[code] as Map)['title'] as String), findsOneWidget);
      final suggestion = ((alert['data'] as Map)['suggestions'] as List).first as Map;
      await scrollTo(tester, find.text((suggestion['texts'] as Map)[code] as String));
      await scrollTo(tester, find.text(l10n.coachSubsOpen));
      expect(tester.takeException(), isNull);
    });
  }
}
