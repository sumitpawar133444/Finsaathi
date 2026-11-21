import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../l10n/app_localizations.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../goals/goals_page.dart' show GoalSources;
import 'coach_widgets.dart';

String cadenceLabel(AppLocalizations l10n, String cadence) => switch (cadence) {
  'quarterly' => l10n.coachSubsCadenceQuarterly,
  'annual' => l10n.coachSubsCadenceAnnual,
  _ => l10n.coachSubsCadenceMonthly,
};

/// The status chip's words and colours: [Subscription.status], with "New" for a subscription seen once.
(String, Color, Color) subscriptionStatus(AppLocalizations l10n, Subscription sub) => switch (sub.status) {
  'price_changed' => (l10n.coachSubsStatusPriceChanged, SaathiColors.amberWash, SaathiColors.amberInk),
  'missed' => (l10n.coachSubsStatusMissed, SaathiColors.amberWash, SaathiColors.amberInk),
  'stopped' => (l10n.coachSubsStatusStopped, SaathiColors.mist, SaathiColors.slate),
  'marked_unused' => (l10n.coachSubsStatusUnused, SaathiColors.redWash, SaathiColors.redInk),
  'paused_by_user' => (l10n.coachSubsStatusIgnored, SaathiColors.mist, SaathiColors.slate),
  _ when sub.isNew => (l10n.coachSubsStatusNew, SaathiColors.cyanWash, SaathiColors.cyanInk),
  _ => (l10n.coachSubsStatusActive, SaathiColors.greenWash, SaathiColors.greenInk),
};

/// Subscriptions (Coach C5): the server's monthly and yearly totals, possible duplicates and every subscription with
/// its next charge, status and sources. "Still using it?" can only be asked, never detected: the answers go back to
/// the server, which raises or quiets the alerts.
class SubscriptionsPage extends ConsumerStatefulWidget {
  const SubscriptionsPage({super.key});

  @override
  ConsumerState<SubscriptionsPage> createState() => _SubscriptionsPageState();
}

class _SubscriptionsPageState extends ConsumerState<SubscriptionsPage> {
  /// The subscription whose answer is being sent.
  String? _sending;

  Future<void> _answer(Subscription sub, String feedback) async {
    final l10n = context.l10n;
    setState(() => _sending = sub.id);
    try {
      await ref.read(apiProvider).subscriptionFeedback(sub.id, feedback);
      if (!mounted) return;
      ref
        ..invalidate(subscriptionsProvider)
        ..invalidate(alertsProvider);
      showMessage(context, switch (feedback) {
        'not_using' => l10n.coachSubsSavedNotUsing,
        'ignore' => l10n.coachSubsSavedIgnore,
        _ => l10n.coachSubsSavedUsing,
      });
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _sending = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachSubsTitle)),
      body: RefreshIndicator(
        onRefresh: () => refreshProvider(ref, subscriptionsProvider),
        child: AsyncView<SubscriptionRegister>(
          value: ref.watch(subscriptionsProvider),
          onRetry: () => ref.invalidate(subscriptionsProvider),
          builder: (register) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (register.monthly case final monthly?) CoachLine(l10n.coachSubsMonthly, formatInr(monthly)),
                    if (register.yearly case final yearly?) CoachLine(l10n.coachSubsYearly, formatInr(yearly)),
                    if (register.count case final count?) CoachLine(l10n.coachSubsCounted, '$count'),
                    const SizedBox(height: SaathiSpace.s),
                    Text(l10n.coachSubsNote, style: muted),
                    if (register.rulesSource case final source?)
                      Text(
                        l10n.coachSubsRules(
                          source,
                          register.rulesLastVerified == null ? '—' : formatDay(register.rulesLastVerified!, locale),
                        ),
                        style: muted,
                      ),
                    if (register.facts.isNotEmpty) GoalSources(facts: register.facts),
                  ],
                ),
              ),
              if (!register.hasData || register.subscriptions.isEmpty) ...[
                const SizedBox(height: SaathiSpace.m),
                Text(l10n.coachSubsEmpty),
                const SizedBox(height: SaathiSpace.s),
                Align(
                  alignment: AlignmentDirectional.centerStart,
                  child: OutlinedButton(
                    onPressed: () => context.push('/statements'),
                    child: Text(l10n.coachHomeAddStatement),
                  ),
                ),
              ],
              if (register.duplicates.isNotEmpty) ...[
                SectionTitle(l10n.coachSubsDuplicatesTitle),
                for (final duplicate in register.duplicates)
                  Padding(
                    padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                    child: Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.copy_all_outlined, color: SaathiColors.amberInk),
                        const SizedBox(width: SaathiSpace.s),
                        Expanded(
                          child: Text(
                            l10n.coachSubsDuplicate(duplicate.merchants.join(', '), formatInr(duplicate.yearly)),
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
              if (register.subscriptions.isNotEmpty) SectionTitle(l10n.coachSubsTitle),
              for (final sub in register.subscriptions)
                _SubscriptionTile(sub: sub, busy: _sending != null, onAnswer: (feedback) => _answer(sub, feedback)),
            ],
          ),
        ),
      ),
    );
  }
}

class _SubscriptionTile extends StatelessWidget {
  const _SubscriptionTile({required this.sub, required this.busy, required this.onAnswer});

  final Subscription sub;
  final bool busy;
  final ValueChanged<String> onAnswer;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final (status, wash, ink) = subscriptionStatus(l10n, sub);
    final account = [?sub.bank, ?sub.maskedNumber];
    Widget answer(String feedback, String label) {
      final chosen = sub.answer == feedback;
      return OutlinedButton.icon(
        onPressed: busy || chosen ? null : () => onAnswer(feedback),
        icon: Icon(chosen ? Icons.check : Icons.radio_button_unchecked, size: 18),
        label: Text(label),
      );
    }

    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Text(sub.merchant, style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
                const SizedBox(width: SaathiSpace.s),
                Flexible(
                  child: CoachTag(status, color: wash, ink: ink),
                ),
              ],
            ),
            Text(
              l10n.coachSubsAmountCadence(formatInr(sub.amount), cadenceLabel(l10n, sub.cadence)),
              style: const TextStyle(fontWeight: FontWeight.w600, fontFeatures: SaathiType.tabular),
            ),
            if (account.isNotEmpty) Text(account.join(' · '), style: muted),
            if (sub.status == 'stopped' && sub.lastSeen != null)
              Text(l10n.coachSubsLastSeen(formatDay(sub.lastSeen!, locale)), style: muted)
            else if (sub.nextExpected case final next?)
              Text(l10n.coachSubsNext(formatDay(next, locale)), style: muted),
            if (!sub.cadenceConfirmed) Text(l10n.coachSubsSeenOnce, style: muted),
            if (sub.priceChange case final change?)
              Text(
                l10n.coachSubsPriceChange(formatInr(change.from), formatInr(change.to)),
                style: const TextStyle(color: SaathiColors.amberInk),
              ),
            if (sub.missedCharges > 0)
              Text(l10n.coachSubsMissed(sub.missedCharges), style: const TextStyle(color: SaathiColors.amberInk)),
            if (sub.checkIn != null) Text(l10n.coachSubsCheckIn, style: const TextStyle(color: SaathiColors.cyanInk)),
            const SizedBox(height: SaathiSpace.s),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.xs,
              children: [
                answer('using', l10n.coachSubsUsing),
                answer('not_using', l10n.coachSubsNotUsing),
                answer('ignore', l10n.coachSubsIgnore),
              ],
            ),
            if (sub.facts.isNotEmpty) GoalSources(facts: sub.facts),
          ],
        ),
      ),
    );
  }
}
