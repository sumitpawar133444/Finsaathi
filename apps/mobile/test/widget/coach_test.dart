import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/core/format.dart';
import 'package:saathi/core/media.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/coach/category_rules_page.dart';
import 'package:saathi/features/coach/coach_widgets.dart';
import 'package:saathi/features/coach/statements_page.dart';
import 'package:saathi/features/coach/transactions_page.dart';
import 'package:saathi/features/goals/goals_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));
final hi = lookupAppLocalizations(const Locale('hi'));
final mr = lookupAppLocalizations(const Locale('mr'));

const lunch = 'UPI/DR/631011113333/BLR FRESHMENU/freshmenu@ybl/Lunch';
const dinner = 'UPI/DR/628011112222/BLR FRESHMENU/freshmenu@ybl/Dinner';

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

/// The figure on the [label] line of a summary card.
Finder line(String label, String value) =>
    find.descendant(of: find.widgetWithText(CoachLine, label), matching: find.text(value));

Finder pickButton(AppLocalizations l10n) => find.widgetWithText(FilledButton, l10n.coachStatementsPick);

void main() {
  group('statements', () {
    testWidgets('upload needs the consent tick, then shows the server summary with reasons and sources', (
      tester,
    ) async {
      final harness = await open(tester, '/statements');
      expect(find.textContaining('The file is stored encrypted.'), findsOneWidget, reason: 'the server wording');
      expect(tester.widget<FilledButton>(pickButton(en)).onPressed, isNull);
      await tapVisible(tester, pickButton(en));
      expect(harness.statements.picks, 0);
      expect(harness.api.calls.containsKey('uploadImport'), isFalse);

      await tapVisible(tester, find.text(en.coachStatementsConsent));
      await tapVisible(tester, pickButton(en));
      expect(harness.statements.picks, 1);
      expect(harness.api.calls['uploadImport'], {'name': 'sbi_statement.csv', 'bytes': 26, 'agree': true});

      await tester.ensureVisible(find.text(en.coachStatementsSummaryTitle));
      expect(line(en.coachImportRowsRead, '19'), findsOneWidget);
      expect(line(en.coachImportRowsAdded, '19'), findsOneWidget);
      expect(line(en.coachImportRowsDuplicate, '0'), findsOneWidget);
      expect(line(en.coachImportRowsUnreadable, '2'), findsOneWidget);
      expect(find.text(en.coachImportUnreadableRow('28', "unreadable date '31/13/2026'")), findsOneWidget);
      expect(find.text(en.coachImportUnreadableRow('30', 'no amount')), findsOneWidget);
      await tapVisible(tester, find.text(en.evidenceTitle));
      expect(find.text('Money out in the file'), findsOneWidget);
      expect(find.text('₹1,30,486.50'), findsOneWidget);
      expect(find.textContaining('statement_csv · imports/c0cb187d'), findsWidgets);
      expect(tester.takeException(), isNull);

      await tapVisible(tester, find.text(en.coachViewTransactions));
      expect(find.byType(TransactionsPage), findsOneWidget);
    });

    for (final (status, message) in [(413, en.coachStatementsTooBig), (415, en.coachStatementsWrongType)]) {
      testWidgets('a $status from the server explains what to do', (tester) async {
        final harness = Harness()..api.uploadError = ApiException('Refused', status: status);
        await open(tester, '/statements', harness: harness);
        await tapVisible(tester, find.text(en.coachStatementsConsent));
        await tapVisible(tester, pickButton(en));
        expect(find.text(message), findsOneWidget);
        expect(find.text(en.coachStatementsSummaryTitle), findsNothing);
      });
    }

    testWidgets('a file over the server limit is refused before uploading', (tester) async {
      final harness = Harness();
      harness.statements.file = PickedDocument(name: 'big.csv', bytes: Uint8List(10485761));
      await open(tester, '/statements', harness: harness);
      await tapVisible(tester, find.text(en.coachStatementsConsent));
      await tapVisible(tester, pickButton(en));
      expect(find.text(en.coachStatementsTooBig), findsOneWidget);
      expect(harness.api.calls.containsKey('uploadImport'), isFalse);
    });

    testWidgets('an upload is deleted only after confirming', (tester) async {
      final harness = await open(tester, '/statements');
      await scrollTo(tester, find.text('sbi_statement.csv'));
      expect(find.text(en.coachImportCounts('19', '0', '2')), findsOneWidget);

      await tapVisible(tester, find.byTooltip(en.coachImportDelete));
      expect(find.text(en.coachImportDeleteConfirm), findsOneWidget);
      await tester.tap(find.text(en.cancel));
      await tester.pumpAndSettle();
      expect(harness.api.calls.containsKey('deleteImport'), isFalse);

      await tapVisible(tester, find.byTooltip(en.coachImportDelete));
      await tester.tap(find.widgetWithText(FilledButton, en.coachImportDelete));
      await tester.pumpAndSettle();
      expect(harness.api.calls['deleteImport'], 'c0cb187d-99e1-43aa-b540-e2aabeac1a09');
      expect(find.text(en.coachImportDeleted(19)), findsOneWidget);
      expect(find.text(en.coachImportsEmpty), findsOneWidget);
    });
  });

  group('transactions', () {
    testWidgets('the list shows amounts, dates and category chips; filters go to the server', (tester) async {
      final harness = await open(tester, '/transactions');
      expect(find.text(lunch), findsOneWidget);
      expect(find.text('₹420'), findsOneWidget);
      expect(find.text('+₹1,299'), findsOneWidget);
      expect(find.text('Refund'), findsOneWidget);
      expect(find.text(formatDay('2026-11-14', 'en')), findsOneWidget);
      expect(find.text(en.coachTransactionsLoadMore), findsNothing, reason: 'below the first screen');

      await tester.tap(find.text(en.coachTransactionsAllMonths));
      await tester.pumpAndSettle();
      await tester.tap(find.text('November 2026'));
      await tester.pumpAndSettle();
      expect(harness.api.txnRequests.last.$1.toQuery(), {'from': '2026-11-01', 'to': '2026-11-30'});

      await tester.tap(find.text(en.coachTransactionsAllCategories));
      await tester.pumpAndSettle();
      await tapVisible(tester, find.text('Food and dining').last);
      await tester.enterText(find.byType(TextField), 'swiggy');
      await tester.testTextInput.receiveAction(TextInputAction.search);
      await tester.pumpAndSettle();
      expect(harness.api.txnRequests.last.$1.toQuery(), {
        'from': '2026-11-01',
        'to': '2026-11-30',
        'category': 'food',
        'q': 'swiggy',
      });

      await scrollTo(tester, find.text(en.coachTransactionsLoadMore));
      await tapVisible(tester, find.text(en.coachTransactionsLoadMore));
      expect(harness.api.txnRequests.last.$2, 2);
      expect(tester.takeException(), isNull);
    });

    testWidgets('fix "Just this one": the sheet shows the source; the row becomes "You set"', (tester) async {
      final harness = await open(tester, '/transactions');
      await tester.tap(find.text(lunch));
      await tester.pumpAndSettle();
      expect(find.text(en.coachFixTitle), findsOneWidget);
      expect(
        find.textContaining('statement_csv · imports/c0cb187d-99e1-43aa-b540-e2aabeac1a09#row=27'),
        findsOneWidget,
      );
      final apply = find.widgetWithText(FilledButton, en.coachFixApply);
      expect(tester.widget<FilledButton>(apply).onPressed, isNull, reason: 'nothing changed yet');

      await tapVisible(tester, find.widgetWithText(ChoiceChip, 'Dining'));
      expect(tester.takeException(), isNull);
      await tester.tap(apply);
      await tester.pumpAndSettle();
      expect(harness.api.calls['recategorise'], {
        'id': 'dc73f1d5-f89f-417c-986a-2ecb8302d01a',
        'category': 'dining',
        'apply_to': 'this',
      });
      expect(harness.api.calls.containsKey('similarTransactions'), isFalse);
      expect(find.text(en.coachFixDone), findsOneWidget);
      expect(find.text('Dining'), findsOneWidget);
      expect(find.text(en.coachTransactionsYouSet), findsOneWidget);
    });

    testWidgets('fix "All similar": a preview first, then the others become "Learned"', (tester) async {
      final harness = await open(tester, '/transactions');
      await tester.tap(find.text(lunch));
      await tester.pumpAndSettle();
      await tapVisible(tester, find.widgetWithText(ChoiceChip, 'Dining'));
      await tester.tap(find.text(en.coachFixApplySimilar));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, en.coachFixApply));
      await tester.pumpAndSettle();

      expect(harness.api.calls['similarTransactions'], {
        'id': 'dc73f1d5-f89f-417c-986a-2ecb8302d01a',
        'category': 'dining',
      });
      expect(find.text(en.coachFixPreviewTitle(2)), findsOneWidget);
      expect(find.text(en.coachFixPreviewBody('freshmenu@ybl')), findsOneWidget);
      expect(find.text('₹540'), findsWidgets);
      expect(find.text('₹389'), findsOneWidget);
      expect(harness.api.calls.containsKey('recategorise'), isFalse, reason: 'nothing changes before confirming');
      expect(tester.takeException(), isNull);

      await tester.tap(find.descendant(of: find.byType(AlertDialog), matching: find.text(en.coachFixApply)));
      await tester.pumpAndSettle();
      expect(harness.api.calls['recategorise'], {
        'id': 'dc73f1d5-f89f-417c-986a-2ecb8302d01a',
        'category': 'dining',
        'apply_to': 'similar',
      });
      expect(find.text(en.coachFixDoneSimilar(1)), findsOneWidget);
      expect(find.text(en.coachTransactionsYouSet), findsOneWidget);
      await scrollTo(tester, find.text(dinner));
      expect(find.text(en.coachTransactionsLearned), findsOneWidget);
    });

    testWidgets('cancelling the preview changes nothing', (tester) async {
      final harness = await open(tester, '/transactions');
      await tester.tap(find.text(lunch));
      await tester.pumpAndSettle();
      await tester.tap(find.text(en.coachFixApplySimilar));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, en.coachFixApply));
      await tester.pumpAndSettle();
      await tester.tap(find.text(en.cancel));
      await tester.pumpAndSettle();
      expect(harness.api.calls.containsKey('recategorise'), isFalse);
    });
  });

  testWidgets('learned rules: match, category and hits; delete asks how many changes it undoes', (tester) async {
    final harness = await open(tester, '/category-rules');
    expect(find.text('freshmenu@ybl'), findsOneWidget);
    expect(find.text(en.coachRuleKindUpi), findsOneWidget);
    expect(find.text('Dining'), findsOneWidget);
    expect(find.text(en.coachRuleHits(2)), findsOneWidget);

    await tester.tap(find.byTooltip(en.coachRuleDelete));
    await tester.pumpAndSettle();
    expect(find.text(en.coachRuleDeleteConfirm(2)), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, en.coachRuleDelete));
    await tester.pumpAndSettle();
    expect(harness.api.calls['deleteCategoryRule'], '8d5a4ff5-4c15-4765-8015-1800cd869262');
    expect(find.text(en.coachRuleDeleted(2)), findsOneWidget);
    expect(find.text(en.coachRulesEmpty), findsOneWidget);
  });

  testWidgets('More and Home lead to the coach screens', (tester) async {
    final harness = await open(tester, '/more');
    for (final (title, page) in [
      (en.coachStatementsTitle, StatementsPage),
      (en.coachTransactionsTitle, TransactionsPage),
      (en.coachRulesTitle, CategoryRulesPage),
    ]) {
      await tapVisible(tester, find.widgetWithText(ListTile, title));
      expect(find.byType(page), findsOneWidget);
      harness.router.pop();
      await tester.pumpAndSettle();
    }
    await harness.go(tester, '/home');
    await scrollTo(tester, find.text(en.coachHomeAddStatement));
    await tapVisible(tester, find.text(en.coachHomeAddStatement));
    expect(find.byType(StatementsPage), findsOneWidget);
  });

  testWidgets('chat: the investment education reply shows as text with its what-if action', (tester) async {
    final harness = await open(tester, '/assistant');
    await tester.enterText(find.byType(TextField), 'Which mutual fund should I buy?');
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    expect(find.textContaining("I don't name funds, shares or schemes"), findsOneWidget);
    final action = ChatAction.fromJson(
      (fixtureMap('assistant_investment_advice')['reply']['actions'] as List).first as Map<String, dynamic>,
    );
    expect(targetFor(action)?.location, '/goals');
    await tapVisible(tester, find.text('Try a what-if for a goal'));
    expect(find.byType(GoalsPage), findsOneWidget);
    expect(harness.api.sentMessages.single.$1, 'Which mutual fund should I buy?');
  });

  for (final (code, l10n) in [('hi', hi), ('mr', mr)]) {
    testWidgets('in ${code == 'hi' ? 'Hindi' : 'Marathi'}: the coach screens and the fix flow fit at 1.3x', (
      tester,
    ) async {
      final harness = await open(tester, '/statements', locale: code);
      expect(find.text(l10n.coachStatementsTitle), findsOneWidget);
      expect(find.text(l10n.coachStatementsConsent), findsOneWidget);
      await tapVisible(tester, find.text(l10n.coachStatementsConsent));
      await tapVisible(tester, pickButton(l10n));
      await tester.ensureVisible(find.text(l10n.coachStatementsSummaryTitle));
      expect(line(l10n.coachImportRowsRead, '19'), findsOneWidget);
      expect(tester.takeException(), isNull);

      await harness.go(tester, '/transactions');
      expect(find.text(l10n.coachTransactionsAllMonths), findsOneWidget);
      expect(find.text(code == 'hi' ? 'अन्य' : 'इतर'), findsWidgets);
      await tester.tap(find.text(lunch));
      await tester.pumpAndSettle();
      expect(find.text(l10n.coachFixTitle), findsOneWidget);
      await tester.tap(find.text(l10n.coachFixApplySimilar));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, l10n.coachFixApply));
      await tester.pumpAndSettle();
      expect(find.text(l10n.coachFixPreviewTitle(2)), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.tap(find.text(l10n.cancel));
      await tester.pumpAndSettle();

      await harness.go(tester, '/category-rules');
      expect(find.text(l10n.coachRuleHits(2)), findsOneWidget);
      expect(find.text(l10n.coachRuleKindUpi), findsOneWidget);
      expect(tester.takeException(), isNull);
    });
  }
}
