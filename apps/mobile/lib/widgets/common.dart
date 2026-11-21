import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../api/models.dart';
import '../core/format.dart';
import '../l10n/app_localizations.dart';
import '../theme/tokens.dart';

extension L10nContext on BuildContext {
  AppLocalizations get l10n => AppLocalizations.of(this);
  String get localeName => Localizations.localeOf(this).languageCode;
}

/// What to tell the user about a failure.
String messageFor(BuildContext context, Object error) {
  if (error is ApiException) return error.offline ? context.l10n.offline : error.message;
  return context.l10n.errorGeneric;
}

void showMessage(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}

/// Loading, error-with-retry and data states for one server call.
class AsyncView<T> extends StatelessWidget {
  const AsyncView({super.key, required this.value, required this.builder, this.onRetry});

  final AsyncValue<T> value;
  final Widget Function(T data) builder;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => value.when(
    data: builder,
    loading: () => const Padding(
      padding: EdgeInsets.all(SaathiSpace.xl),
      child: Center(child: CircularProgressIndicator()),
    ),
    error: (error, _) => ErrorPanel(message: messageFor(context, error), onRetry: onRetry),
  );
}

class ErrorPanel extends StatelessWidget {
  const ErrorPanel({super.key, required this.message, this.onRetry});

  final String message;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.all(SaathiSpace.l),
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(message, textAlign: TextAlign.center),
        if (onRetry != null) ...[
          const SizedBox(height: SaathiSpace.s),
          OutlinedButton(onPressed: onRetry, child: Text(context.l10n.retry)),
        ],
      ],
    ),
  );
}

class SectionTitle extends StatelessWidget {
  const SectionTitle(this.text, {super.key, this.trailing});

  final String text;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: SaathiSpace.xl, bottom: SaathiSpace.s),
    child: Row(
      children: [
        Expanded(
          child: Semantics(
            header: true,
            child: Text(text, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          ),
        ),
        ?trailing,
      ],
    ),
  );
}

class SaathiCard extends StatelessWidget {
  const SaathiCard({super.key, required this.child, this.onTap, this.color});

  final Widget child;
  final VoidCallback? onTap;
  final Color? color;

  @override
  Widget build(BuildContext context) => Card(
    color: color,
    clipBehavior: Clip.antiAlias,
    child: InkWell(
      onTap: onTap,
      child: Padding(padding: const EdgeInsets.all(SaathiSpace.l), child: child),
    ),
  );
}

/// One evidence line: what the figure is, its value, and where it came from.
class EvidenceRow {
  const EvidenceRow({required this.label, required this.value, required this.evidence});

  factory EvidenceRow.fromCaseFact(BuildContext context, CaseFact fact) => EvidenceRow(
    label: factLabel(context, fact.key),
    value: fact.text ?? formatInr(fact.amount),
    evidence: fact.evidence,
  );

  factory EvidenceRow.fromAlertFact(AlertFact fact) {
    final value = fact.value;
    // Percentages and month counts (the coach nudges' thresholds) are not rupees.
    final rupees = !RegExp(r'(_pct|months)$').hasMatch(fact.key);
    final shown =
        fact.text ??
        (rupees && value is String && RegExp(r'^\d+(\.\d+)?$').hasMatch(value) ? formatInr(value) : '$value');
    return EvidenceRow(label: fact.label, value: shown, evidence: fact.evidence);
  }

  final String label;
  final String value;
  final Evidence evidence;
}

String factLabel(BuildContext context, String key) {
  final l10n = context.l10n;
  return switch (key) {
    'estimate' => l10n.planEstimate,
    'cashless_approved' => l10n.planCover,
    'pay_now' => l10n.planPayNow,
    'gap' => l10n.planGap,
    _ =>
      key.startsWith('clause_')
          ? 'Clause ${key.substring(7).replaceAll('_', '.')}'
          : key.replaceAll('_', ' ').replaceFirstMapped(RegExp('^.'), (m) => m[0]!.toUpperCase()),
  };
}

class EvidenceList extends StatelessWidget {
  const EvidenceList({super.key, required this.rows});

  final List<EvidenceRow> rows;

  @override
  Widget build(BuildContext context) {
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final row in rows)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: SaathiSpace.s),
            child: MergeSemantics(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(child: Text(row.label)),
                      const SizedBox(width: SaathiSpace.s),
                      Flexible(
                        child: Text(
                          row.value,
                          textAlign: TextAlign.end,
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                      ),
                    ],
                  ),
                  Text(context.l10n.evidenceSource('${row.evidence.source} · ${row.evidence.sourceRef}'), style: muted),
                  if (row.evidence.observedAt != null)
                    Text(
                      context.l10n.evidenceSeen(formatDateTime(row.evidence.observedAt!, context.localeName)),
                      style: muted,
                    ),
                ],
              ),
            ),
          ),
      ],
    );
  }
}

Future<void> showEvidenceSheet(
  BuildContext context, {
  required String title,
  required List<EvidenceRow> rows,
  Widget? footer,
}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    showDragHandle: true,
    builder: (context) => SafeArea(
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.6,
        maxChildSize: 0.95,
        builder: (context, controller) => ListView(
          controller: controller,
          padding: const EdgeInsets.fromLTRB(SaathiSpace.l, 0, SaathiSpace.l, SaathiSpace.xl),
          children: [
            Text(title, style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: SaathiSpace.s),
            EvidenceList(rows: rows),
            ?footer,
          ],
        ),
      ),
    ),
  );
}

/// Asks a yes/no question; true when confirmed.
Future<bool> confirmDialog(
  BuildContext context, {
  required String message,
  required String confirmLabel,
  String? title,
}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      title: title == null ? null : Text(title),
      content: Text(message),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(context.l10n.cancel)),
        FilledButton(onPressed: () => Navigator.of(context).pop(true), child: Text(confirmLabel)),
      ],
    ),
  );
  return result ?? false;
}

/// A single short text entry (e.g. a one-time code). Null when cancelled.
Future<String?> promptForText(
  BuildContext context, {
  required String title,
  required String confirmLabel,
  TextInputType keyboardType = TextInputType.text,
  int? maxLength,
  String? initialValue,
}) => showDialog<String>(
  context: context,
  builder: (context) => _TextPrompt(
    title: title,
    confirmLabel: confirmLabel,
    keyboardType: keyboardType,
    maxLength: maxLength,
    initialValue: initialValue,
  ),
);

class _TextPrompt extends StatefulWidget {
  const _TextPrompt({
    required this.title,
    required this.confirmLabel,
    required this.keyboardType,
    this.maxLength,
    this.initialValue,
  });

  final String title;
  final String confirmLabel;
  final TextInputType keyboardType;
  final int? maxLength;
  final String? initialValue;

  @override
  State<_TextPrompt> createState() => _TextPromptState();
}

class _TextPromptState extends State<_TextPrompt> {
  late final _controller = TextEditingController(text: widget.initialValue);

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: Text(widget.title),
    content: TextField(
      controller: _controller,
      keyboardType: widget.keyboardType,
      maxLength: widget.maxLength,
      autofocus: true,
    ),
    actions: [
      TextButton(onPressed: () => Navigator.of(context).pop(), child: Text(context.l10n.cancel)),
      FilledButton(
        onPressed: () => Navigator.of(context).pop(_controller.text.trim()),
        child: Text(widget.confirmLabel),
      ),
    ],
  );
}

/// Shorthand for invalidating and waiting on a provider after the user pulls to refresh.
Future<void> refreshProvider<T>(WidgetRef ref, FutureProvider<T> provider) => ref.refresh(provider.future);
