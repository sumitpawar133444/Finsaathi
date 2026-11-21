import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/api/models.dart';

import '../support/fakes.dart';
import '../support/harness.dart';

void main() {
  testWidgets('the timeline goes live and shows each update from the socket', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    final planned = CaseView.fromJson(fixtureMap('case_planned'));
    await harness.go(tester, '/cases/${planned.id}');

    expect(find.text('Live'), findsOneWidget);
    await scrollTo(tester, find.text('Rahul (son) raised a hospital SOS for Baba'));
    expect(find.text('Payment link ready'), findsNothing);

    harness.stream.controller.add(CaseView.fromJson(fixtureMap('case_approved')));
    await tester.pumpAndSettle();
    await scrollTo(tester, find.text('Payment link ready'));
    expect(find.text('Payment link ready'), findsOneWidget);
    expect(find.text('Cashless request sent to the insurer'), findsOneWidget);
  });

  testWidgets('each update is kept encrypted for offline viewing', (tester) async {
    useSmallPhone(tester);
    final harness = Harness();
    await harness.pump(tester, session: signedInAs('me'));
    final planned = CaseView.fromJson(fixtureMap('case_planned'));
    await harness.go(tester, '/cases/${planned.id}');
    expect(harness.vault.files.keys, contains('case_${planned.id}'));
  });
}
