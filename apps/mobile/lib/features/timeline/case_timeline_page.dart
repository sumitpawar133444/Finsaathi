import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/case_stream.dart';
import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../sos/sos_page.dart' show PlanCard;

enum Connection { connecting, live, reconnecting, offline }

class TimelineState {
  const TimelineState({this.view, this.connection = Connection.connecting, this.notFound = false});

  final CaseView? view;
  final Connection connection;
  final bool notFound;

  TimelineState copyWith({CaseView? view, Connection? connection, bool? notFound}) => TimelineState(
    view: view ?? this.view,
    connection: connection ?? this.connection,
    notFound: notFound ?? this.notFound,
  );
}

final caseTimelineProvider = NotifierProvider.autoDispose.family<CaseTimelineController, TimelineState, String>(
  CaseTimelineController.new,
);

/// Shows the saved copy at once, then the server's, then every update from the WebSocket. Reconnects with
/// backoff; each reconnect first fetches the case over HTTP, which also refreshes an expired session.
class CaseTimelineController extends Notifier<TimelineState> {
  CaseTimelineController(this.caseId);

  final String caseId;
  StreamSubscription<CaseView>? _subscription;
  Timer? _retry;
  int _attempt = 0;

  @override
  TimelineState build() {
    ref.onDispose(() {
      _retry?.cancel();
      unawaited(_subscription?.cancel());
    });
    unawaited(Future.microtask(_start));
    return const TimelineState();
  }

  Future<void> _start() async {
    try {
      final saved = await ref.read(caseCacheProvider).load(caseId);
      if (ref.mounted && saved != null && state.view == null) state = state.copyWith(view: saved);
    } on Exception {
      // A missing or unreadable saved copy only means there is nothing to show offline.
    }
    await _connect();
  }

  Future<void> _connect() async {
    try {
      _show(await ref.read(apiProvider).getCase(caseId));
    } on ApiException catch (error) {
      if (!ref.mounted) return;
      if (error.status == 404 || error.status == 403) {
        state = state.copyWith(notFound: true);
        return;
      }
      state = state.copyWith(connection: error.offline ? Connection.offline : Connection.reconnecting);
      _scheduleRetry();
      return;
    }
    if (!ref.mounted) return;
    await _subscription?.cancel();
    _subscription = ref
        .read(caseStreamClientProvider)
        .watch(caseId)
        .listen(
          (view) {
            _attempt = 0;
            _show(view);
          },
          onError: (Object error) {
            if (!ref.mounted) return;
            if (error is CaseStreamClosed && error.forbidden) {
              state = state.copyWith(notFound: true);
              return;
            }
            state = state.copyWith(connection: Connection.reconnecting);
            _scheduleRetry();
          },
          cancelOnError: true,
        );
  }

  void _show(CaseView view) {
    if (!ref.mounted) return;
    state = state.copyWith(view: view, connection: Connection.live);
    unawaited(ref.read(caseCacheProvider).save(view).catchError((Object _) {}));
  }

  void _scheduleRetry() {
    _retry?.cancel();
    final seconds = math.min(30, 2 << math.min(_attempt++, 4));
    _retry = Timer(Duration(seconds: seconds), () => unawaited(_connect()));
  }
}

class CaseTimelinePage extends ConsumerWidget {
  const CaseTimelinePage({super.key, required this.caseId});

  final String caseId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final timeline = ref.watch(caseTimelineProvider(caseId));
    final view = timeline.view;
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.timelineTitle), actions: [_ConnectionBadge(timeline.connection)]),
        body: timeline.notFound
            ? ErrorPanel(message: l10n.caseNotFound)
            : view == null
            ? const Center(child: CircularProgressIndicator())
            : ListView(
                padding: const EdgeInsets.all(SaathiSpace.l),
                children: [
                  if (timeline.connection == Connection.offline)
                    Padding(
                      padding: const EdgeInsets.only(bottom: SaathiSpace.m),
                      child: Text(l10n.savedCopy, style: const TextStyle(color: SaathiColors.amber)),
                    ),
                  if (view.summary != null) Text(view.summary!, style: Theme.of(context).textTheme.titleLarge),
                  if (view.reference != null)
                    Padding(
                      padding: const EdgeInsets.only(top: SaathiSpace.xs),
                      child: SelectableText(l10n.caseReference(view.reference!)),
                    ),
                  const SizedBox(height: SaathiSpace.m),
                  if (view.plan.gap != null) PlanCard(view: view),
                  if (view.fact('cashless_approved') != null) _PreauthCard(caseId: view.id),
                  SectionTitle(l10n.timelineTitle),
                  for (final (index, entry) in view.timeline.indexed)
                    _TimelineRow(entry: entry, last: index == view.timeline.length - 1),
                ],
              ),
      ),
    );
  }
}

/// Where the cashless pre-authorisation stands (spec §6.10), from the hospital/TPA.
class _PreauthCard extends ConsumerWidget {
  const _PreauthCard({required this.caseId});

  final String caseId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final status = ref.watch(preauthProvider(caseId));
    return Padding(
      padding: const EdgeInsets.only(top: SaathiSpace.m),
      child: SaathiCard(
        child: Row(
          children: [
            const Icon(Icons.verified_outlined, color: SaathiColors.green),
            const SizedBox(width: SaathiSpace.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.preauthTitle, style: const TextStyle(fontWeight: FontWeight.w700)),
                  status.when(
                    data: (preauth) => Text(switch (preauth.status) {
                      'approved' => l10n.preauth_approved(formatInr(preauth.approvedAmount)),
                      'final_bill_submitted' => l10n.preauth_final_bill_submitted(formatInr(preauth.finalBill)),
                      'settled' => l10n.preauth_settled(
                        formatInr(preauth.approvedAmount),
                        formatInr(preauth.deductedAmount),
                      ),
                      _ => '—',
                    }),
                    loading: () => Text(l10n.loading),
                    error: (error, _) => Text(messageFor(context, error)),
                  ),
                ],
              ),
            ),
            IconButton(
              tooltip: l10n.refresh,
              onPressed: () => ref.invalidate(preauthProvider(caseId)),
              icon: const Icon(Icons.refresh),
            ),
          ],
        ),
      ),
    );
  }
}

class _ConnectionBadge extends StatelessWidget {
  const _ConnectionBadge(this.connection);

  final Connection connection;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final (label, color) = switch (connection) {
      Connection.live => (l10n.live, SaathiColors.green),
      Connection.offline => (l10n.savedCopy, SaathiColors.amber),
      Connection.connecting || Connection.reconnecting => (l10n.reconnecting, SaathiColors.muted),
    };
    return Semantics(
      liveRegion: true,
      label: label,
      excludeSemantics: true,
      child: Padding(
        padding: const EdgeInsets.only(right: SaathiSpace.l),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.circle, size: 10, color: color),
            const SizedBox(width: SaathiSpace.xs),
            Text(connection == Connection.live ? l10n.live : '…', style: TextStyle(color: color)),
          ],
        ),
      ),
    );
  }
}

class _TimelineRow extends StatelessWidget {
  const _TimelineRow({required this.entry, required this.last});

  final TimelineEntry entry;
  final bool last;

  @override
  Widget build(BuildContext context) => IntrinsicHeight(
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          width: 24,
          child: Column(
            children: [
              const Icon(Icons.circle, size: 12, color: SaathiColors.cyanDark),
              if (!last) const Expanded(child: VerticalDivider(width: 2, thickness: 2, color: SaathiColors.line)),
            ],
          ),
        ),
        const SizedBox(width: SaathiSpace.s),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.only(bottom: SaathiSpace.l),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(entry.title, style: const TextStyle(fontWeight: FontWeight.w600)),
                if (entry.detail != null) Text(entry.detail!),
                if (entry.at != null)
                  Text(
                    formatDateTime(entry.at!, context.localeName),
                    style: const TextStyle(color: SaathiColors.muted),
                  ),
              ],
            ),
          ),
        ),
      ],
    ),
  );
}
