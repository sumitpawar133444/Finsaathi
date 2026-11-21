import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../state/session.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../alerts/alerts_page.dart';
import '../goals/goals_page.dart';

class HomePage extends ConsumerWidget {
  const HomePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final me = ref.watch(sessionProvider).me;
    final alerts = ref.watch(alertsProvider);
    return Scaffold(
      body: SafeArea(
        child: RefreshIndicator(
          onRefresh: () async {
            ref
              ..invalidate(readinessProvider)
              ..invalidate(alertsProvider)
              ..invalidate(goalsProvider);
            await ref.read(readinessProvider.future);
          },
          child: ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              Semantics(
                header: true,
                child: Text(
                  l10n.greeting(me?.firstName ?? ''),
                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
                ),
              ),
              const SizedBox(height: SaathiSpace.l),
              if (alerts case AsyncData(:final value))
                for (final month in value.map((alert) => alert.readyReviewMonth).nonNulls.take(1))
                  ReviewReadyCard(month: month),
              const ReadinessCard(),
              const SizedBox(height: SaathiSpace.xl),
              const SosButton(),
              const SizedBox(height: SaathiSpace.m),
              Row(
                children: [
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.shield_outlined,
                      label: l10n.scamSos,
                      color: SaathiColors.navy,
                      onTap: () => context.push('/scam-sos'),
                    ),
                  ),
                  const SizedBox(width: SaathiSpace.m),
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.local_hospital_outlined,
                      label: l10n.cashlessHospitals,
                      color: SaathiColors.cyanDark,
                      onTap: () => context.push('/hospitals'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: SaathiSpace.m),
              Row(
                children: [
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.fact_check_outlined,
                      label: l10n.affordTitle,
                      color: SaathiColors.cyanDark,
                      onTap: () => context.push('/afford'),
                    ),
                  ),
                  const SizedBox(width: SaathiSpace.m),
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.account_balance_outlined,
                      label: l10n.loansTitle,
                      color: SaathiColors.navy,
                      onTap: () => context.push('/loans'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: SaathiSpace.m),
              Row(
                children: [
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.insights_outlined,
                      label: l10n.insightsTitle,
                      color: SaathiColors.cyanDark,
                      onTap: () => context.push('/insights'),
                    ),
                  ),
                  const SizedBox(width: SaathiSpace.m),
                  Expanded(
                    child: _QuickAction(
                      icon: Icons.upload_file_outlined,
                      label: l10n.coachHomeAddStatement,
                      color: SaathiColors.navy,
                      onTap: () => context.push('/statements'),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: SaathiSpace.m),
              _QuickAction(
                icon: Icons.tune,
                label: l10n.coachPlanTitle,
                color: SaathiColors.cyanDark,
                onTap: () => context.push('/plan'),
              ),
              SectionTitle(
                l10n.forYou,
                trailing: TextButton(onPressed: () => context.go('/alerts'), child: Text(l10n.seeAll)),
              ),
              AsyncView<List<SaathiAlert>>(
                value: alerts,
                onRetry: () => ref.invalidate(alertsProvider),
                builder: (items) => items.isEmpty
                    ? Text(l10n.noAlerts)
                    : Column(children: [for (final alert in items.take(3)) AlertTile(alert: alert)]),
              ),
              const GoalsHomeCard(),
            ],
          ),
        ),
      ),
    );
  }
}

/// "Your November 2026 review is ready" (Coach C9): only while that alert is open. Opens the review.
class ReviewReadyCard extends StatelessWidget {
  const ReviewReadyCard({super.key, required this.month});

  /// YYYY-MM.
  final String month;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.m),
      child: SaathiCard(
        color: SaathiColors.cyanWash,
        onTap: () => context.push('/reviews/$month'),
        child: Row(
          children: [
            const Icon(Icons.event_note_outlined, color: SaathiColors.cyanDark),
            const SizedBox(width: SaathiSpace.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    l10n.coachReviewReady(formatMonth(month, context.localeName)),
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  Text(l10n.coachReviewReadyBody),
                ],
              ),
            ),
            const Icon(Icons.chevron_right),
          ],
        ),
      ),
    );
  }
}

class ReadinessCard extends ConsumerWidget {
  const ReadinessCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return SaathiCard(
      child: AsyncView<Readiness>(
        value: ref.watch(readinessProvider),
        onRetry: () => ref.invalidate(readinessProvider),
        builder: (readiness) {
          final color = readiness.score >= 75
              ? SaathiColors.green
              : readiness.score >= 50
              ? SaathiColors.amber
              : SaathiColors.red;
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(l10n.readinessTitle, style: Theme.of(context).textTheme.titleMedium),
              const SizedBox(height: SaathiSpace.m),
              Row(
                children: [
                  Semantics(
                    label: l10n.readinessScore(readiness.score),
                    excludeSemantics: true,
                    child: SizedBox.square(
                      dimension: 88,
                      child: Stack(
                        fit: StackFit.expand,
                        children: [
                          CircularProgressIndicator(
                            value: readiness.score / 100,
                            strokeWidth: 9,
                            color: color,
                            backgroundColor: SaathiColors.white,
                          ),
                          Center(
                            child: Text(
                              '${readiness.score}',
                              style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: SaathiSpace.l),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(l10n.topFixes, style: const TextStyle(fontWeight: FontWeight.w600)),
                        for (final fix in readiness.fixes.take(2))
                          Padding(
                            padding: const EdgeInsets.only(top: SaathiSpace.xs),
                            child: Text('• ${_capitalise(fix.text)} (${l10n.fixGain(_points(fix.estimatedGain))})'),
                          ),
                      ],
                    ),
                  ),
                ],
              ),
            ],
          );
        },
      ),
    );
  }

  static String _capitalise(String text) => text.isEmpty ? text : text[0].toUpperCase() + text.substring(1);

  /// "12.00" -> "12": the gain is a display value from the server, trimmed of trailing zeros.
  static String _points(String gain) => gain.contains('.') ? gain.replaceFirst(RegExp(r'\.?0+$'), '') : gain;
}

class _QuickAction extends StatelessWidget {
  const _QuickAction({required this.icon, required this.label, required this.color, required this.onTap});

  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => SaathiCard(
    onTap: onTap,
    child: Row(
      children: [
        Icon(icon, color: color),
        const SizedBox(width: SaathiSpace.s),
        Expanded(
          child: Text(
            label,
            style: TextStyle(color: color, fontWeight: FontWeight.w700),
          ),
        ),
      ],
    ),
  );
}

/// The big red button: ask Saathi about any money worry. Tap to type; hold to speak straight away.
class SosButton extends ConsumerStatefulWidget {
  const SosButton({super.key});

  @override
  ConsumerState<SosButton> createState() => _SosButtonState();
}

class _SosButtonState extends ConsumerState<SosButton> {
  bool _listening = false;

  Future<void> _startHold() async {
    final started = await ref.read(voiceRecorderProvider).start();
    if (!mounted) return;
    if (!started) {
      showMessage(context, context.l10n.micDenied);
      return;
    }
    setState(() => _listening = true);
  }

  Future<void> _endHold() async {
    if (!_listening) return;
    setState(() => _listening = false);
    final audio = await ref.read(voiceRecorderProvider).stop();
    if (mounted) await context.push('/assistant', extra: audio);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Semantics(
      button: true,
      label: l10n.moneySos,
      hint: l10n.sosButtonHint,
      excludeSemantics: true,
      child: GestureDetector(
        onTap: () => context.push('/assistant'),
        onLongPressStart: (_) => _startHold(),
        onLongPressEnd: (_) => _endHold(),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 200),
          constraints: const BoxConstraints(minHeight: 120),
          padding: const EdgeInsets.all(SaathiSpace.l),
          decoration: BoxDecoration(
            color: _listening ? SaathiColors.navy : SaathiColors.red,
            borderRadius: BorderRadius.circular(SaathiRadius.card),
          ),
          child: Row(
            children: [
              Icon(_listening ? Icons.graphic_eq : Icons.sos, size: 48, color: SaathiColors.white),
              const SizedBox(width: SaathiSpace.l),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      l10n.moneySos,
                      style: Theme.of(context).textTheme.headlineSmall
                          ?.copyWith(color: SaathiColors.white, fontWeight: FontWeight.w800),
                    ),
                    Text(
                      _listening ? l10n.listeningRelease : l10n.sosButtonHint,
                      style: const TextStyle(color: SaathiColors.white),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
