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
  const ConsentsPage({super.key, this.highlight});

  /// A template to scroll to and mark, e.g. affordability when "Can I afford it?" offers bank data.
  final String? highlight;

  @override
  ConsumerState<ConsentsPage> createState() => _ConsentsPageState();
}

class _ConsentsPageState extends ConsumerState<ConsentsPage> {
  final _highlighted = GlobalKey();
  bool _scrolledToHighlight = false;
  String? _busy;

  @override
  void didUpdateWidget(ConsentsPage oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.highlight != oldWidget.highlight) _scrolledToHighlight = false;
  }

  /// Once the templates are on screen, bring the highlighted one into view.
  void _scrollToHighlight() {
    if (_scrolledToHighlight || widget.highlight == null) return;
    _scrolledToHighlight = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final target = _highlighted.currentContext;
      if (target != null && target.mounted) {
        Scrollable.ensureVisible(target, alignment: 0.1, duration: const Duration(milliseconds: 250));
      }
    });
  }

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
                  builder: (consents) {
                    if (templates.any((template) => template.name == widget.highlight)) _scrollToHighlight();
                    return Column(
                      children: [
                        for (final template in templates)
                          _ConsentTile(
                            key: template.name == widget.highlight ? _highlighted : null,
                            highlighted: template.name == widget.highlight,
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
                    );
                  },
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
  const _ConsentTile({
    super.key,
    required this.template,
    required this.consent,
    required this.busy,
    required this.onChanged,
    this.highlighted = false,
  });

  final ConsentTemplate template;
  final Consent? consent;
  final bool busy;
  final bool highlighted;
  final void Function(bool on, Consent? current) onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final current = consent;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        color: highlighted ? SaathiColors.cyanWash : null,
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
