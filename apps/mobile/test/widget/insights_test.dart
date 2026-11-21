import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';
import 'package:saathi/features/assistant/assistant_routes.dart';
import 'package:saathi/features/insights/insights_page.dart';
import 'package:saathi/l10n/app_localizations.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

final en = lookupAppLocalizations(const Locale('en'));

Future<Harness> openInsights(WidgetTester tester, String location, {void Function(FakeSaathiApi api)? setUp}) async {
  useSmallPhone(tester, textScale: 1.3);
  final harness = Harness();
  setUp?.call(harness.api);
  await harness.pump(tester, session: signedInAs('me'));
  await harness.go(tester, location);
  return harness;
}

String location(Harness harness) => harness.router.routerDelegate.currentConfiguration.uri.toString();

/// Scrolls the open tab's list, not the tab bar.
Future<void> scrollInTab(WidgetTester tester, Finder finder) => tester.scrollUntilVisible(
  finder,
  200,
  scrollable: find.descendant(of: find.byType(ListView), matching: find.byType(Scrollable)).first,
);

void main() {
  testWidgets('spending tab shows the server figures, tips and health score', (tester) async {
    await openInsights(tester, '/insights');
    expect(find.text('November 2026'), findsOneWidget);
    expect(find.text('₹92,000'), findsOneWidget);
    expect(find.text('₹99,348'), findsOneWidget);
    expect(find.text('-₹7,348'), findsOneWidget);
    expect(find.text('+14%'), findsOneWidget);
    expect(find.text(en.insightsOutOf('38', '100')), findsOneWidget);
    await scrollInTab(tester, find.text('Spending rose 14% in November 2026'));
    expect(tester.takeException(), isNull);
  });

  testWidgets('without the insights consent the tab leads to that consent', (tester) async {
    final harness = await openInsights(tester, '/insights', setUp: (api) => api.insightsConsented = false);
    expect(find.text(en.insightsNeedsConsent), findsOneWidget);
    await tester.tap(find.text(en.insightsGiveConsent));
    await tester.pumpAndSettle();
    expect(location(harness), '/more/consents?template=insights');
  });

  testWidgets('net worth tab shows what you own, owe and how it is spread', (tester) async {
    await openInsights(tester, '/insights?tab=net-worth');
    expect(find.text('₹5,02,750'), findsOneWidget);
    expect(find.text('₹4,28,300'), findsOneWidget);
    expect(find.text('₹74,450'), findsOneWidget);
    expect(find.text('₹1,76,400'), findsOneWidget);
    await scrollInTab(tester, find.text('Mutual funds'));
    expect(find.text('49.45%'), findsOneWidget);
  });

  testWidgets('credit: consent is asked, confirmed and granted; a simulation shows the server change', (tester) async {
    final harness = await openInsights(tester, '/insights?tab=credit', setUp: (api) => api.creditConsented = false);
    expect(find.text(en.insightsCreditEstimate), findsOneWidget);
    await tester.tap(find.text(en.insightsCreditGrant));
    await tester.pumpAndSettle();
    expect(find.text(en.insightsCreditGrantConfirm), findsOneWidget);
    await tester.tap(find.text(en.insightsCreditGrant).last);
    await tester.pumpAndSettle();
    expect(harness.api.calls.containsKey('grantCreditConsent'), isTrue);
    expect(find.text('835'), findsOneWidget);
    expect(find.text('Excellent'), findsOneWidget);

    final scenario = find.text('Pay card balances down to 10% of the limit');
    await scrollInTab(tester, scenario);
    await tester.tap(scenario);
    await tester.pumpAndSettle();
    expect(harness.api.calls['simulateCredit'], 'pay_card_to_10');
    expect(find.text(en.insightsCreditAfter('855', '+20')), findsOneWidget);
  });

  testWidgets('what-if starts at the delay asked for and shows the shortfall and fixes', (tester) async {
    final harness = await openInsights(tester, '/insights?tab=what-if&salary_delay_days=10');
    expect(harness.api.calls['whatIf'], {'salary_delay_days': 10, 'skip': <String>[]});
    expect(find.text(en.insightsWhatIfDelay(10)), findsOneWidget);
    expect(find.text('₹27,649'), findsOneWidget);
    await scrollInTab(tester, find.text(en.insightsWhatIfCheapest));
    expect(find.textContaining('covers the ₹27,649 shortfall for ₹0'), findsOneWidget);
  });

  testWidgets('chat: money-picture cards show key figures and open their Insights tab', (tester) async {
    useSmallPhone(tester, textScale: 1.3);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    await harness.go(tester, '/assistant');
    await tester.enterText(find.byType(TextField), 'What is my net worth?');
    await tester.tap(find.byTooltip(en.chatSend));
    await tester.pumpAndSettle();
    expect(find.text(en.insightsAssets), findsOneWidget);
    expect(find.text('₹5,02,750'), findsWidgets);
    final open = find.text('See my net worth');
    await tester.ensureVisible(open);
    await tester.pumpAndSettle();
    await tester.tap(open);
    await tester.pumpAndSettle();
    expect(find.byType(InsightsPage), findsOneWidget);
    expect(find.text('₹1,76,400'), findsOneWidget, reason: 'the net worth tab is open');

    ChatAction action(String name) =>
        ChatAction.fromJson((fixtureMap(name)['reply']['actions'] as List).first as Map<String, dynamic>);
    expect(targetFor(action('assistant_insights'))?.location, '/insights?tab=spending');
    expect(targetFor(action('assistant_credit'))?.location, '/insights?tab=credit');
    expect(targetFor(action('assistant_what_if'))?.location, '/insights?tab=what-if&salary_delay_days=10');
  });
}
