import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../api/models.dart';
import '../../state/providers.dart';
import '../../state/session.dart';
import '../../state/settings.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../../widgets/live_voice.dart';
import '../../widgets/voice.dart';

/// Points in the Rahul demo (spec §13) the fixture clock can jump to.
const demoMoments = {
  '2 Dec, 7:30 PM': '2026-12-02T19:30',
  '9 Dec, 2:10 AM': '2026-12-09T02:10',
  '15 Dec': '2026-12-15T10:00',
  '23 Dec': '2026-12-23T10:00',
  '26 Dec, 1:30 AM': '2026-12-26T01:30',
};

/// Points in the Priya coach demo (docs/COACH_BUILD_PLAN.md §5): the mid-month nudge and the November review.
const priyaDemoMoments = {'Priya, 16 Nov': '2026-11-16T10:00', 'Priya, 1 Dec': '2026-12-01T10:00'};

class MorePage extends ConsumerWidget {
  const MorePage({super.key});

  Future<void> _chooseLanguage(BuildContext context, WidgetRef ref) async {
    final l10n = context.l10n;
    final names = {'en': l10n.languageEnglish, 'hi': l10n.languageHindi, 'mr': l10n.languageMarathi};
    final current = ref.read(settingsProvider).locale;
    final picked = await showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text(l10n.settingsLanguage),
        children: [
          for (final code in supportedLanguages)
            ListTile(
              title: Text(names[code]!),
              trailing: code == current ? const Icon(Icons.check) : null,
              onTap: () => Navigator.of(context).pop(code),
            ),
        ],
      ),
    );
    if (picked != null) await ref.read(settingsProvider.notifier).setLocale(picked);
  }

  Future<void> _demo(BuildContext context, WidgetRef ref, Future<void> Function() action) async {
    try {
      await action();
      ref
        ..invalidate(readinessProvider)
        ..invalidate(alertsProvider)
        ..invalidate(familyProvider)
        ..invalidate(consentsProvider)
        ..invalidate(appealsProvider)
        ..invalidate(moneyOwedProvider)
        ..invalidate(goalsProvider)
        ..invalidate(reviewsProvider);
      if (context.mounted) showMessage(context, context.l10n.demoDone);
    } on ApiException catch (error) {
      if (context.mounted) showMessage(context, messageFor(context, error));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final settings = ref.watch(settingsProvider);
    final config = ref.watch(configProvider);
    final api = ref.read(apiProvider);
    final languageNames = {'en': l10n.languageEnglish, 'hi': l10n.languageHindi, 'mr': l10n.languageMarathi};
    return Scaffold(
      appBar: AppBar(title: Text(l10n.moreTitle)),
      body: ListView(
        children: [
          ListTile(
            leading: const Icon(Icons.savings_outlined),
            title: Text(l10n.goalsTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/goals'),
          ),
          ListTile(
            leading: const Icon(Icons.insights_outlined),
            title: Text(l10n.insightsTitle),
            subtitle: Text(l10n.insightsMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/insights'),
          ),
          ListTile(
            leading: const Icon(Icons.fact_check_outlined),
            title: Text(l10n.affordTitle),
            subtitle: Text(l10n.affordMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/afford'),
          ),
          ListTile(
            leading: const Icon(Icons.account_balance_outlined),
            title: Text(l10n.loansTitle),
            subtitle: Text(l10n.loansMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/loans'),
          ),
          ListTile(
            leading: const Icon(Icons.upload_file_outlined),
            title: Text(l10n.coachStatementsTitle),
            subtitle: Text(l10n.coachStatementsMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/statements'),
          ),
          ListTile(
            leading: const Icon(Icons.sms_outlined),
            contentPadding: const EdgeInsetsDirectional.only(
              start: SaathiSpace.l + SaathiSpace.xl,
              end: SaathiSpace.xl,
            ),
            title: Text(l10n.coachStatementsPasteSms),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/statements/sms'),
          ),
          ListTile(
            leading: const Icon(Icons.subscriptions_outlined),
            title: Text(l10n.coachSubsTitle),
            subtitle: Text(l10n.coachSubsMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/subscriptions'),
          ),
          ListTile(
            leading: const Icon(Icons.receipt_long_outlined),
            title: Text(l10n.coachTransactionsTitle),
            subtitle: Text(l10n.coachTransactionsMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/transactions'),
          ),
          ListTile(
            leading: const Icon(Icons.auto_awesome_outlined),
            title: Text(l10n.coachRulesTitle),
            subtitle: Text(l10n.coachRulesMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/category-rules'),
          ),
          ListTile(
            leading: const Icon(Icons.account_circle_outlined),
            title: Text(l10n.coachProfileTitle),
            subtitle: Text(l10n.coachProfileMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/profile-money'),
          ),
          ListTile(
            leading: const Icon(Icons.pie_chart_outline),
            title: Text(l10n.coachBudgetTitle),
            subtitle: Text(l10n.coachBudgetMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/budget'),
          ),
          ListTile(
            leading: const Icon(Icons.tune),
            title: Text(l10n.coachPlanTitle),
            subtitle: Text(l10n.coachPlanMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/plan'),
          ),
          ListTile(
            leading: const Icon(Icons.event_note_outlined),
            title: Text(l10n.coachReviewTitle),
            subtitle: Text(l10n.coachReviewMoreSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push('/reviews'),
          ),
          ListTile(
            leading: const Icon(Icons.toggle_on_outlined),
            title: Text(l10n.consentsTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/more/consents'),
          ),
          ListTile(
            leading: const Icon(Icons.folder_special_outlined),
            title: Text(l10n.vaultTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/more/vault'),
          ),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.translate),
            title: Text(l10n.settingsLanguage),
            subtitle: Text(languageNames[settings.locale]!),
            onTap: () => _chooseLanguage(context, ref),
          ),
          ListTile(
            leading: const Icon(Icons.verified_user_outlined),
            title: Text(l10n.approvalDevicesTitle),
            subtitle: Text(l10n.approvalDevicesSubtitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.go('/more/approval-devices'),
          ),
          SwitchListTile(
            secondary: const Icon(Icons.fingerprint),
            title: Text(l10n.biometricLock),
            subtitle: Text(l10n.biometricLockHint),
            value: settings.biometricLock,
            onChanged: (on) => ref.read(settingsProvider.notifier).setBiometricLock(on),
          ),
          SwitchListTile(
            secondary: const Icon(Icons.record_voice_over_outlined),
            title: Text(l10n.voiceSettingTitle),
            subtitle: Text(l10n.voiceSettingBody),
            value: settings.voiceConsent,
            onChanged: (on) =>
                on ? ensureVoiceConsent(context, ref) : ref.read(settingsProvider.notifier).setVoiceConsent(false),
          ),
          SwitchListTile(
            secondary: const Icon(Icons.graphic_eq),
            title: Text(l10n.liveVoiceSettingTitle),
            subtitle: Text(l10n.liveVoiceSettingBody),
            value: settings.liveVoiceConsent,
            onChanged: (on) => on
                ? ensureLiveVoiceConsent(context, ref)
                : ref.read(settingsProvider.notifier).setLiveVoiceConsent(false),
          ),
          ListTile(
            leading: const Icon(Icons.support_agent),
            title: Text(l10n.humanSaathi),
            subtitle: Text(config.helpline.isEmpty ? l10n.humanSaathiNotSet : config.helpline),
            trailing: config.helpline.isEmpty
                ? null
                : FilledButton(
                    onPressed: () => launchUrl(Uri(scheme: 'tel', path: config.helpline)),
                    child: Text(l10n.callNow),
                  ),
          ),
          const Divider(),
          if (config.demoTools) ...[
            Padding(
              padding: const EdgeInsets.fromLTRB(SaathiSpace.l, SaathiSpace.l, SaathiSpace.l, 0),
              child: Text(
                l10n.demoTools,
                style: const TextStyle(color: SaathiColors.muted, fontWeight: FontWeight.w600),
              ),
            ),
            for (final moment in [...demoMoments.entries, ...priyaDemoMoments.entries])
              ListTile(
                leading: const Icon(Icons.schedule),
                title: Text(l10n.jumpTo(moment.key)),
                onTap: () => _demo(context, ref, () async {
                  await api.timeTravel(moment.value);
                  await api.runSignals();
                }),
              ),
            ListTile(
              leading: const Icon(Icons.play_circle_outline),
              title: Text(l10n.runSignals),
              onTap: () => _demo(context, ref, api.runSignals),
            ),
            const Divider(),
          ],
          ListTile(
            leading: const Icon(Icons.delete_forever_outlined, color: SaathiColors.red),
            title: Text(l10n.deleteAccount, style: const TextStyle(color: SaathiColors.red)),
            onTap: () => showDialog<void>(context: context, builder: (_) => const _DeleteAccountDialog()),
          ),
          ListTile(
            leading: const Icon(Icons.logout, color: SaathiColors.red),
            title: Text(l10n.signOut, style: const TextStyle(color: SaathiColors.red)),
            onTap: () => ref.read(sessionProvider.notifier).signOut(),
          ),
        ],
      ),
    );
  }
}

/// Account deletion (Google Play requires it in the app): explains what goes, sends a code, deletes with it.
class _DeleteAccountDialog extends ConsumerStatefulWidget {
  const _DeleteAccountDialog();

  @override
  ConsumerState<_DeleteAccountDialog> createState() => _DeleteAccountDialogState();
}

class _DeleteAccountDialogState extends ConsumerState<_DeleteAccountDialog> {
  final _code = TextEditingController();
  String? _sentTo;
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _sendCode() => _run(() async {
    final sentTo = await ref.read(apiProvider).requestDeleteCode();
    if (mounted) setState(() => _sentTo = sentTo);
  });

  Future<void> _delete() => _run(() async {
    final navigator = Navigator.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final done = context.l10n.accountDeleted;
    await ref.read(sessionProvider.notifier).deleteAccount(_code.text);
    if (mounted) navigator.pop();
    messenger.showSnackBar(SnackBar(content: Text(done)));
  });

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final sentTo = _sentTo;
    return AlertDialog(
      title: Text(l10n.deleteAccount),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(l10n.deleteAccountBody),
            if (sentTo != null) ...[
              const SizedBox(height: SaathiSpace.l),
              TextField(
                controller: _code,
                keyboardType: TextInputType.number,
                maxLength: 6,
                autofillHints: const [AutofillHints.oneTimeCode],
                decoration: InputDecoration(labelText: l10n.otpSentTo(sentTo), errorText: _error),
                onChanged: (_) => setState(() {}),
              ),
            ] else if (_error != null) ...[
              const SizedBox(height: SaathiSpace.m),
              Text(_error!, style: const TextStyle(color: SaathiColors.red)),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: _busy ? null : () => Navigator.of(context).pop(), child: Text(l10n.cancel)),
        if (sentTo == null)
          FilledButton(onPressed: _busy ? null : _sendCode, child: Text(l10n.sendCode))
        else
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: SaathiColors.red),
            onPressed: _busy || _code.text.length != 6 ? null : _delete,
            child: Text(l10n.deleteForever),
          ),
      ],
    );
  }
}
