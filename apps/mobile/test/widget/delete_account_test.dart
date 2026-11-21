import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/l10n/app_localizations_en.dart';

import '../support/harness.dart';

final en = AppLocalizationsEn();

Future<void> tapText(WidgetTester tester, String text) async {
  await tester.ensureVisible(find.text(text));
  await tester.pumpAndSettle();
  await tester.tap(find.text(text));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('More lets the user delete their account with a code; the phone forgets everything', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.vault.putJson('case_demo', {'id': 'demo'});
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');

    await scrollTo(tester, find.text(en.deleteAccount));
    await tapText(tester, en.deleteAccount);
    expect(find.text(en.deleteAccountBody), findsOneWidget);
    await tapText(tester, en.sendCode);
    expect(harness.api.calls, contains('requestDeleteCode'));
    expect(find.text(en.otpSentTo('+91 ••••• 0555')), findsOneWidget);

    final deleteButton = find.widgetWithText(FilledButton, en.deleteForever);
    expect(tester.widget<FilledButton>(deleteButton).onPressed, isNull);
    await tester.enterText(find.byType(TextField), '123456');
    await tester.pump();
    await tester.tap(deleteButton);
    await tester.pumpAndSettle();

    expect(harness.api.calls['deleteAccount'], '123456');
    expect(harness.vault.files, isEmpty);
    // Signed out: back to the phone-number step (the language is still chosen).
    expect(harness.router.state.uri.path, '/onboarding/phone');
  });

  testWidgets('a wrong code keeps the account and says so', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/more');

    await scrollTo(tester, find.text(en.deleteAccount));
    await tapText(tester, en.deleteAccount);
    await tapText(tester, en.sendCode);
    await tester.enterText(find.byType(TextField), '000000');
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, en.deleteForever));
    await tester.pumpAndSettle();

    expect(find.text('That code is not right.'), findsOneWidget);
    expect(find.text(en.deleteAccountBody), findsOneWidget);
  });
}
