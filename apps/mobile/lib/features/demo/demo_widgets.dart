// Try the demo: a synthetic family on the server (POST /demo/start), signed in without a phone number. Sign-in shows
// the button when the server offers the demo; Home shows who you are in it and lets you act as someone else.

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../ds/ds.dart';
import '../../state/providers.dart';
import '../../state/session.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';

/// Words for a failed demo call; the codes are the API's (demo_off, rate_limited, demo_full).
String demoFailure(BuildContext context, Object error, {bool switching = false}) {
  final l10n = context.l10n;
  if (error is! ApiException) return l10n.demoFailed;
  final minutes = ((error.retryAfter ?? 60) / 60).ceil().clamp(1, 1440);
  return switch (error.code) {
    'demo_off' => l10n.demoOff,
    'rate_limited' => l10n.demoRateLimited(minutes),
    'demo_full' => l10n.demoFull,
    _ when error.status == 429 => l10n.demoRateLimited(minutes),
    _ when error.status == 503 => l10n.demoFull,
    _ => switching ? messageFor(context, error) : l10n.demoFailed,
  };
}

/// "Try the demo" with its promise that everything in it is invented. Shown only when GET /demo/available says
/// the demo is on; hidden while that is loading or if it failed. Once signed in, the router opens Home.
class TryDemoButton extends ConsumerStatefulWidget {
  const TryDemoButton({super.key, this.night = false});

  /// On the night welcome screen rather than a day step.
  final bool night;

  @override
  ConsumerState<TryDemoButton> createState() => _TryDemoButtonState();
}

class _TryDemoButtonState extends ConsumerState<TryDemoButton> {
  bool _busy = false;
  String? _error;

  Future<void> _start() async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(sessionProvider.notifier).startDemo();
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = demoFailure(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final enabled = switch (ref.watch(demoAvailableProvider)) {
      AsyncData(:final value) => value,
      _ => false,
    };
    if (!enabled) return const SizedBox.shrink();
    final l10n = context.l10n;
    final night = widget.night;
    final note = SaathiType.of(
      context,
      SaathiType.caption,
    ).copyWith(fontSize: 12.5, color: night ? SaathiColors.onNightMuted : SaathiColors.slate);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SaathiButton(
          label: _busy ? l10n.demoStarting : l10n.demoTry,
          variant: night ? SaathiButtonVariant.ghostNight : SaathiButtonVariant.ghost,
          icon: _busy
              ? SizedBox.square(
                  dimension: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: night ? SaathiColors.onNight : SaathiColors.ink,
                  ),
                )
              : const Icon(Icons.science_outlined, size: kIconSize),
          onPressed: _busy ? null : _start,
        ),
        const SizedBox(height: SaathiSpace.s),
        Text(l10n.demoTryNote, textAlign: TextAlign.center, style: note),
        if (_error != null) ...[
          const SizedBox(height: SaathiSpace.s),
          Semantics(
            liveRegion: true,
            child: Text(
              _error!,
              textAlign: TextAlign.center,
              style: note.copyWith(
                fontSize: 13.5,
                color: night ? SaathiColors.redWash : SaathiColors.redInk,
                fontWeight: FontWeight.w600,
              ),
            ),
          ),
        ],
      ],
    );
  }
}

/// Home, for demo people only: the demo family, who you are, "Act as" the others, and how bank linking works.
class DemoCard extends ConsumerStatefulWidget {
  const DemoCard({super.key});

  @override
  ConsumerState<DemoCard> createState() => _DemoCardState();
}

class _DemoCardState extends ConsumerState<DemoCard> {
  /// The key of the person being switched to.
  String? _switching;

  Future<void> _actAs(DemoPerson person) async {
    if (_switching != null) return;
    setState(() => _switching = person.key);
    try {
      final result = await ref.read(sessionProvider.notifier).switchDemoPerson(person.key);
      if (mounted) showMessage(context, context.l10n.demoSwitched(result.demo?.me?.name ?? result.auth.user.name));
    } on ApiException catch (error) {
      if (mounted) showMessage(context, demoFailure(context, error, switching: true));
    } finally {
      if (mounted) setState(() => _switching = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final demo = switch (ref.watch(demoProvider)) {
      AsyncData(:final value) => value,
      _ => null,
    };
    if (demo == null) return const SizedBox.shrink();
    final l10n = context.l10n;
    final me = demo.me;
    final ends = demo.expiresAt == null ? '—' : formatDateTime(demo.expiresAt!, context.localeName);
    final account = me?.aaSandbox;
    final linkers = [
      for (final person in demo.others)
        if (person.aaSandbox != null) person.firstName,
    ];
    final bankText = switch (demo.sandbox) {
      true when account != null => l10n.demoBankSandbox(account.provider, account.fip, account.otp, account.mobile),
      true when linkers.isNotEmpty => l10n.demoBankOthers(linkers.join(', ')),
      _ => l10n.demoBankSynthetic(demo.aaLabel),
    };
    final label = SaathiType.of(context, SaathiType.label);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.m),
      child: SaathiCard(
        color: SaathiColors.amberWash,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.science_outlined, color: SaathiColors.amberInk, size: kIconSize),
                const SizedBox(width: SaathiSpace.s),
                Expanded(
                  child: Semantics(
                    header: true,
                    child: Text(
                      l10n.demoCardTitle(ends),
                      style: label.copyWith(color: SaathiColors.amberInk, fontWeight: FontWeight.w700),
                    ),
                  ),
                ),
              ],
            ),
            if (me != null) ...[
              const SizedBox(height: SaathiSpace.s),
              MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      l10n.demoYouAre(me.name),
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(color: SaathiColors.ink),
                    ),
                    if (me.role.isNotEmpty) Text(me.role, style: label.copyWith(color: SaathiColors.slate)),
                  ],
                ),
              ),
            ],
            if (demo.others.isNotEmpty) ...[
              const SizedBox(height: SaathiSpace.m),
              Wrap(
                spacing: SaathiSpace.s,
                runSpacing: SaathiSpace.s,
                children: [
                  for (final person in demo.others)
                    OutlinedButton.icon(
                      onPressed: _switching == null ? () => _actAs(person) : null,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: SaathiColors.ink,
                        minimumSize: const Size(kMinTouchTarget, kMinTouchTarget),
                      ),
                      icon: _switching == person.key
                          ? const SizedBox.square(dimension: 16, child: CircularProgressIndicator(strokeWidth: 2))
                          : const Icon(Icons.swap_horiz, size: kIconSize),
                      label: Text(l10n.demoActAs(person.firstName)),
                    ),
                ],
              ),
            ],
            Theme(
              data: Theme.of(context).copyWith(dividerColor: Colors.transparent),
              child: ExpansionTile(
                tilePadding: EdgeInsets.zero,
                childrenPadding: const EdgeInsets.only(bottom: SaathiSpace.s),
                expandedAlignment: Alignment.centerLeft,
                iconColor: SaathiColors.ink,
                collapsedIconColor: SaathiColors.ink,
                leading: const Icon(Icons.account_balance_outlined, color: SaathiColors.ink, size: kIconSize),
                title: Text(
                  l10n.demoBankTitle,
                  style: label.copyWith(color: SaathiColors.ink, fontWeight: FontWeight.w600),
                ),
                children: [Text(bankText, style: label.copyWith(color: SaathiColors.ink))],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
