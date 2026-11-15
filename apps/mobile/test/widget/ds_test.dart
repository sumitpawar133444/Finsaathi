import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:saathi/ds/ds.dart';
import 'package:saathi/theme/tokens.dart';

Widget host(Widget child, {bool reduceMotion = false, Locale? locale}) => MaterialApp(
  locale: locale,
  supportedLocales: const [Locale('en'), Locale('hi'), Locale('mr')],
  localizationsDelegates: GlobalMaterialLocalizations.delegates,
  home: MediaQuery(
    data: MediaQueryData(disableAnimations: reduceMotion),
    child: Scaffold(
      body: Padding(padding: const EdgeInsets.all(20), child: child),
    ),
  ),
);

const _lines = [
  LedgerLine(label: 'Surgery estimate', value: '₹1,60,000', source: 1),
  LedgerLine(label: 'Cashless approved', value: '− ₹1,10,000', source: 2, covered: true),
  LedgerLine(label: 'You can pay now', value: '− ₹20,000', source: 3),
];

void main() {
  group('tokens', () {
    test('the palette is the spec', () {
      expect(SaathiColors.night, const Color(0xFF06132E));
      expect(SaathiColors.cyanInk, const Color(0xFF0070C0));
      expect(SaathiColors.red, const Color(0xFFE5484D));
      expect(SaathiRadius.sos, 26);
      expect(SaathiRadius.button, 16);
    });

    testWidgets('Hindi and Marathi get +10% line height', (tester) async {
      late TextStyle hindi;
      await tester.pumpWidget(
        host(
          Builder(
            builder: (context) {
              hindi = SaathiType.of(context, SaathiType.body);
              return const SizedBox();
            },
          ),
          locale: const Locale('hi'),
        ),
      );
      expect(hindi.height, closeTo(1.5 * 1.1, 0.0001));
      expect(SaathiType.displayL.fontFamily, 'AnekLatin');
      expect(SaathiType.displayL.fontVariations, contains(const FontVariation('wdth', 86)));
    });
  });

  group('Ledger', () {
    testWidgets('shows lines, numbered sources and the real gap', (tester) async {
      await tester.pumpWidget(host(const Ledger(lines: _lines, totalLabel: 'Real gap', totalValue: '₹30,000')));
      expect(find.text('Real gap'), findsOneWidget);
      expect(find.text('₹30,000'), findsOneWidget);
      expect(find.text('2'), findsOneWidget);
    });

    testWidgets('reveals once and lands on the exact total', (tester) async {
      await tester.pumpWidget(
        host(
          const Ledger(
            lines: _lines,
            totalLabel: 'Real gap',
            totalValue: '₹30,000',
            totalAmount: '30000.00',
            reveal: true,
          ),
        ),
      );
      expect(find.text('₹30,000'), findsNothing);
      await tester.pumpAndSettle();
      expect(find.text('₹30,000'), findsOneWidget);
    });

    testWidgets('reduced motion shows everything at once', (tester) async {
      await tester.pumpWidget(
        host(
          const Ledger(
            lines: _lines,
            totalLabel: 'Real gap',
            totalValue: '₹30,000',
            totalAmount: '30000.00',
            reveal: true,
          ),
          reduceMotion: true,
        ),
      );
      expect(find.text('₹30,000'), findsOneWidget);
    });
  });

  group('sign-in inputs', () {
    testWidgets('OtpInput keeps digits only and completes on the sixth', (tester) async {
      String? done;
      final changes = <String>[];
      await tester.pumpWidget(
        host(OtpInput(semanticLabel: 'Enter the code', onChanged: changes.add, onCompleted: (code) => done = code)),
      );
      await tester.enterText(find.byType(TextField), '48a1');
      await tester.pump();
      expect(changes.last, '481');
      expect(find.text('4'), findsOneWidget);
      expect(done, isNull);
      await tester.enterText(find.byType(TextField), '481293');
      await tester.pump();
      expect(done, '481293');
    });

    testWidgets('OtpInput shows its error', (tester) async {
      await tester.pumpWidget(host(const OtpInput(semanticLabel: 'Code', errorText: "That code didn't match.")));
      expect(find.text("That code didn't match."), findsOneWidget);
    });

    testWidgets('PhoneField formats as 98220 41763 and reports digits', (tester) async {
      final changes = <String>[];
      await tester.pumpWidget(host(PhoneField(label: 'Mobile number', onChanged: changes.add)));
      expect(find.text('+91'), findsOneWidget);
      await tester.enterText(find.byType(TextField), '+91 98220 41763');
      await tester.pump();
      expect(find.text('98220 41763'), findsOneWidget);
      expect(changes.last, '9822041763');
      expect(phoneDigits('09822041763'), '9822041763');
    });

    testWidgets('ProgressDashes says which step this is', (tester) async {
      final semantics = tester.ensureSemantics();
      await tester.pumpWidget(host(const ProgressDashes(total: 4, current: 2, semanticLabel: 'Step 2 of 4')));
      expect(find.bySemanticsLabel('Step 2 of 4'), findsOneWidget);
      semantics.dispose();
    });
  });

  group('SOS', () {
    testWidgets('SosControl is one labelled button', (tester) async {
      final semantics = tester.ensureSemantics();
      var taps = 0;
      await tester.pumpWidget(
        host(
          SosControl(
            title: 'Money SOS',
            body: 'Hold and tell Saathi what happened.',
            semanticLabel: 'Start Money SOS',
            onTap: () => taps++,
          ),
        ),
      );
      await tester.tap(find.bySemanticsLabel('Start Money SOS'));
      expect(taps, 1);
      semantics.dispose();
    });

    testWidgets('ListeningOrb breathes while listening and is still with reduced motion', (tester) async {
      await tester.pumpWidget(host(const ListeningOrb(listening: true)));
      await tester.pump(const Duration(milliseconds: 600));
      expect(tester.binding.hasScheduledFrame, isTrue);

      await tester.pumpWidget(host(const ListeningOrb(listening: true), reduceMotion: true));
      await tester.pumpAndSettle();
      expect(tester.binding.hasScheduledFrame, isFalse);
    });

    testWidgets('ActingForSwitch picks a person', (tester) async {
      final semantics = tester.ensureSemantics();
      String? picked;
      await tester.pumpWidget(
        host(
          ActingForSwitch(
            label: 'Acting for',
            value: 'me',
            onChanged: (id) => picked = id,
            options: const [
              ActingForOption(id: 'me', label: 'Me'),
              ActingForOption(id: 'baba', label: 'Baba', avatar: AvatarTone.baba),
            ],
          ),
        ),
      );
      expect(
        tester.getSemantics(find.bySemanticsLabel('Me')),
        isSemantics(isChecked: true, isInMutuallyExclusiveGroup: true),
      );
      await tester.tap(find.text('Baba'));
      expect(picked, 'baba');
      semantics.dispose();
    });
  });

  group('rows and cards', () {
    testWidgets('ConsentRow switches', (tester) async {
      bool? value;
      await tester.pumpWidget(
        host(
          ConsentRow(
            icon: SaathiIcons.bank,
            title: 'Savings ••4821',
            detail: 'EMI and fraud alerts, until 12 Feb',
            value: true,
            onChanged: (on) => value = on,
          ),
        ),
      );
      await tester.tap(find.byType(SaathiToggle));
      expect(value, isFalse);
      expect(find.byType(SvgPicture), findsOneWidget);
    });

    testWidgets('ReadinessRing shows a dash before there is a score', (tester) async {
      await tester.pumpWidget(host(const ReadinessRing(score: null, semanticLabel: 'Link accounts to see your score')));
      expect(find.text('—'), findsOneWidget);
      await tester.pumpWidget(host(const ReadinessRing(score: 62, semanticLabel: '62 out of 100')));
      expect(find.text('62'), findsOneWidget);
    });

    testWidgets('FamilyMemberCard shows what you can and never can do', (tester) async {
      await tester.pumpWidget(
        host(
          const FamilyMemberCard(
            name: 'Baba',
            meta: '72, Kothrud',
            status: 'Active',
            allowed: ['See his health policy'],
            never: 'His money moves only with his OTP',
          ),
        ),
      );
      expect(find.text('See his health policy'), findsOneWidget);
      expect(find.text('His money moves only with his OTP'), findsOneWidget);
    });

    testWidgets('TabBar shows unread counts and reports taps', (tester) async {
      int? tapped;
      await tester.pumpWidget(
        host(
          SaathiTabBar(
            currentIndex: 0,
            onSelect: (index) => tapped = index,
            items: const [
              TabItem(label: 'Home', icon: SaathiIcons.home),
              TabItem(label: 'Alerts', icon: SaathiIcons.bell, count: 2),
              TabItem(label: 'Family', icon: SaathiIcons.users),
              TabItem(label: 'Money back', icon: SaathiIcons.moneyBack),
            ],
          ),
        ),
      );
      expect(find.text('2'), findsOneWidget);
      await tester.tap(find.text('Family'));
      expect(tapped, 2);
    });

    testWidgets('Timeline and money-back items render their states', (tester) async {
      await tester.pumpWidget(
        host(
          const Column(
            children: [
              TimelineStep(state: StepStatus.done, title: 'Cashless request sent'),
              TimelineStep(state: StepStatus.waiting, title: 'Discharge and final bill'),
              TimelineStep(state: StepStatus.next, title: 'Claim settled', last: true),
              MoneyBackItem(
                title: 'Failed UPI to City Hospital',
                detail: 'Bank must reverse by 9 Nov',
                amount: '₹20,000',
                progress: 0.6,
                progressCaption: 'Day 3 of 5.',
              ),
            ],
          ),
        ),
      );
      expect(find.text('Claim settled'), findsOneWidget);
      expect(find.byType(LinearProgressIndicator), findsOneWidget);
    });
  });
}
