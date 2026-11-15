import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../onboarding/onboarding_pages.dart' show linkAccounts;

/// "Your data, your switch" (spec §6.17): one switch per consent purpose; off revokes and deletes the data.
class ConsentsPage extends ConsumerStatefulWidget {
  const ConsentsPage({super.key});

  @override
  ConsumerState<ConsentsPage> createState() => _ConsentsPageState();
}

class _ConsentsPageState extends ConsumerState<ConsentsPage> {
  String? _busy;

  Future<void> _run(String key, Future<void> Function() action) async {
    setState(() => _busy = key);
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      ref.invalidate(consentsProvider);
      if (mounted) setState(() => _busy = null);
    }
  }

  Future<void> _toggle(ConsentTemplate template, Consent? current, bool on) async {
    final l10n = context.l10n;
    if (on) {
      await _run(template.name, () => linkAccounts(context, ref, template: template.name));
      return;
    }
    if (current == null) return;
    final ok = await confirmDialog(context, message: l10n.revokeConfirm(template.title), confirmLabel: l10n.turnOff);
    if (ok) await _run(template.name, () => ref.read(apiProvider).revokeConsent(current.id));
  }

  Future<void> _revokeAll() async {
    final l10n = context.l10n;
    final ok = await confirmDialog(context, message: l10n.revokeAllConfirm, confirmLabel: l10n.revokeAll);
    if (ok) await _run('all', () => ref.read(apiProvider).revokeAllConsents());
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final templates = ref.watch(consentTemplatesProvider);
    final consents = ref.watch(consentsProvider);
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(title: Text(l10n.consentsTitle)),
        body: RefreshIndicator(
          onRefresh: () => ref.refresh(consentsProvider.future),
          child: ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              Text(l10n.consentsIntro),
              const SizedBox(height: SaathiSpace.l),
              AsyncView<List<ConsentTemplate>>(
                value: templates,
                onRetry: () => ref.invalidate(consentTemplatesProvider),
                builder: (templates) => AsyncView<List<Consent>>(
                  value: consents,
                  onRetry: () => ref.invalidate(consentsProvider),
                  builder: (consents) => Column(
                    children: [
                      for (final template in templates)
                        _ConsentTile(
                          template: template,
                          consent: consents.where((c) => c.template == template.name && c.isOn).firstOrNull,
                          busy: _busy == template.name || _busy == 'all',
                          onChanged: (on, current) => _toggle(template, current, on),
                        ),
                      const SizedBox(height: SaathiSpace.l),
                      if (consents.any((consent) => consent.isOn))
                        OutlinedButton.icon(
                          style: OutlinedButton.styleFrom(foregroundColor: SaathiColors.red),
                          onPressed: _busy == null ? _revokeAll : null,
                          icon: const Icon(Icons.power_settings_new),
                          label: Text(l10n.revokeAll),
                        ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ConsentTile extends StatelessWidget {
  const _ConsentTile({required this.template, required this.consent, required this.busy, required this.onChanged});

  final ConsentTemplate template;
  final Consent? consent;
  final bool busy;
  final void Function(bool on, Consent? current) onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final current = consent;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(template.title, style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(template.purposeText),
              value: current != null,
              onChanged: busy ? null : (on) => onChanged(on, current),
            ),
            Text(template.fiTypes.join(' · '), style: muted),
            Text(l10n.usedFor(template.usedBy.map((use) => use.replaceAll('_', ' ')).join(', ')), style: muted),
            if (current != null) ...[
              if (current.isPending)
                Text(l10n.consentPending, style: const TextStyle(color: SaathiColors.amber))
              else
                Text(l10n.recordsHeld(current.recordsHeld), style: muted),
              if (current.expiresAt != null)
                Text(l10n.expiresOn(formatDate(current.expiresAt!, context.localeName)), style: muted),
            ],
          ],
        ),
      ),
    );
  }
}
