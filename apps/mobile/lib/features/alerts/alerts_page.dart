import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../assistant/assistant_routes.dart';

Color severityColor(String severity) => switch (severity) {
  'high' => SaathiColors.red,
  'medium' => SaathiColors.amber,
  _ => SaathiColors.cyanDark,
};

class AlertTile extends StatelessWidget {
  const AlertTile({super.key, required this.alert});

  final SaathiAlert alert;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: SaathiSpace.s),
    child: SaathiCard(
      onTap: () => context.go('/alerts/${alert.id}'),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 6,
            height: 44,
            decoration: BoxDecoration(color: severityColor(alert.severity), borderRadius: BorderRadius.circular(3)),
          ),
          const SizedBox(width: SaathiSpace.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(alert.titleIn(context.localeName), style: const TextStyle(fontWeight: FontWeight.w600)),
                if (alert.dueAt != null)
                  Text(
                    context.l10n.dueBy(formatDate(alert.dueAt!, context.localeName)),
                    style: const TextStyle(color: SaathiColors.muted),
                  ),
              ],
            ),
          ),
          const Icon(Icons.chevron_right),
        ],
      ),
    ),
  );
}

class AlertsPage extends ConsumerWidget {
  const AlertsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.alertsTitle)),
      body: RefreshIndicator(
        onRefresh: () => ref.refresh(alertsProvider.future),
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            AsyncView<List<SaathiAlert>>(
              value: ref.watch(alertsProvider),
              onRetry: () => ref.invalidate(alertsProvider),
              builder: (alerts) => alerts.isEmpty
                  ? Text(l10n.noAlerts)
                  : Column(children: [for (final alert in alerts) AlertTile(alert: alert)]),
            ),
          ],
        ),
      ),
    );
  }
}

class AlertDetailPage extends ConsumerStatefulWidget {
  const AlertDetailPage({super.key, required this.alertId});

  final String alertId;

  @override
  ConsumerState<AlertDetailPage> createState() => _AlertDetailPageState();
}

class _AlertDetailPageState extends ConsumerState<AlertDetailPage> {
  bool _busy = false;

  static AssistantTarget? _targetOf(AlertSuggestion suggestion, String locale) {
    if (suggestion.kind != 'open' || suggestion.route == null) return null;
    return targetFor(
      ChatAction(kind: 'open', label: suggestion.textIn(locale), route: suggestion.route, params: suggestion.params),
    );
  }

  Future<void> _update(Future<void> Function() call, {String? done}) async {
    setState(() => _busy = true);
    try {
      await call();
      ref.invalidate(alertsProvider);
      if (!mounted) return;
      if (done != null) showMessage(context, done);
      context.pop();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final api = ref.read(apiProvider);
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.alertsTitle)),
        body: AsyncView<List<SaathiAlert>>(
          value: ref.watch(alertsProvider),
          onRetry: () => ref.invalidate(alertsProvider),
          builder: (alerts) {
            final alert = alerts.where((item) => item.id == widget.alertId).firstOrNull;
            if (alert == null) return ErrorPanel(message: l10n.errorGeneric);
            final locale = context.localeName;
            final subscriptionId = alert.subscriptionId;
            final answers = [
              if (alert.isSubscription && subscriptionId != null)
                for (final suggestion in alert.suggestions)
                  if (suggestion.answer case final answer?) (suggestion, answer),
            ];
            // Coach nudges and reviews: "open" suggestions lead to What if (filled in) or the review, as in chat.
            final opens = [
              for (final suggestion in alert.suggestions)
                if (_targetOf(suggestion, locale) case final target?) (suggestion, target),
            ];
            final steps = [
              for (final suggestion in alert.suggestions)
                if (!answers.any((item) => item.$1 == suggestion) && !opens.any((item) => item.$1 == suggestion))
                  suggestion,
            ];
            return ListView(
              padding: const EdgeInsets.all(SaathiSpace.l),
              children: [
                Text(
                  alert.titleIn(locale),
                  style: Theme.of(context).textTheme.titleLarge?.copyWith(color: severityColor(alert.severity)),
                ),
                const SizedBox(height: SaathiSpace.m),
                Text(alert.bodyIn(locale)),
                if (steps.isNotEmpty) ...[
                  SectionTitle(l10n.whatYouCanDo),
                  for (final suggestion in steps)
                    ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const Icon(Icons.check_circle_outline, color: SaathiColors.cyanDark),
                      title: Text(suggestion.textIn(locale)),
                    ),
                ],
                if (opens.isNotEmpty) ...[
                  if (steps.isEmpty) SectionTitle(l10n.whatYouCanDo),
                  for (final (suggestion, target) in opens)
                    Padding(
                      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                      child: OutlinedButton.icon(
                        onPressed: () => target.push ? context.push(target.location) : context.go(target.location),
                        icon: Icon(target.location.startsWith('/reviews') ? Icons.event_note_outlined : Icons.tune),
                        label: Text(
                          target.location.startsWith('/reviews') ? l10n.coachReviewOpen : suggestion.textIn(locale),
                          textAlign: TextAlign.center,
                        ),
                      ),
                    ),
                ],
                if (answers.isNotEmpty && subscriptionId != null) ...[
                  SectionTitle(l10n.coachSubsCheckIn),
                  for (final (suggestion, answer) in answers)
                    Padding(
                      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
                      child: OutlinedButton(
                        onPressed: _busy
                            ? null
                            : () => _update(
                                () async {
                                  await api.subscriptionFeedback(subscriptionId, answer);
                                  ref.invalidate(subscriptionsProvider);
                                },
                                done: switch (answer) {
                                  'not_using' => l10n.coachSubsSavedNotUsing,
                                  'ignore' => l10n.coachSubsSavedIgnore,
                                  _ => l10n.coachSubsSavedUsing,
                                },
                              ),
                        child: Text(suggestion.textIn(locale), textAlign: TextAlign.center),
                      ),
                    ),
                ],
                if (alert.isSubscription) ...[
                  const SizedBox(height: SaathiSpace.s),
                  Align(
                    alignment: AlignmentDirectional.centerStart,
                    child: TextButton.icon(
                      onPressed: () => context.push('/subscriptions'),
                      icon: const Icon(Icons.subscriptions_outlined),
                      label: Text(l10n.coachSubsOpen),
                    ),
                  ),
                ],
                if (alert.facts.isNotEmpty) ...[
                  SectionTitle(l10n.evidence),
                  EvidenceList(rows: alert.facts.map(EvidenceRow.fromAlertFact).toList()),
                ],
                const SizedBox(height: SaathiSpace.xl),
                if (alert.offersScamSos) ...[
                  FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: SaathiColors.red),
                    onPressed: () => context.push('/scam-sos'),
                    icon: const Icon(Icons.shield),
                    label: Text(l10n.scamSos),
                  ),
                  const SizedBox(height: SaathiSpace.s),
                ],
                FilledButton(
                  onPressed: _busy ? null : () => _update(() => api.actOnAlert(alert.id)),
                  child: Text(l10n.markDone),
                ),
                TextButton(
                  onPressed: _busy ? null : () => _update(() => api.dismissAlert(alert.id)),
                  child: Text(l10n.dismiss),
                ),
              ],
            );
          },
        ),
      ),
    );
  }
}
