import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../goals/goals_page.dart' show GoalSources;
import 'coach_widgets.dart';

/// Bank statement uploads (Coach C1): the consent first, then a CSV upload with progress, the server's summary of
/// what it read, and every upload with delete.
class StatementsPage extends ConsumerStatefulWidget {
  const StatementsPage({super.key});

  @override
  ConsumerState<StatementsPage> createState() => _StatementsPageState();
}

class _StatementsPageState extends ConsumerState<StatementsPage> {
  bool _agreed = false;

  /// Share of the file sent, while an upload runs.
  double? _progress;
  StatementImport? _summary;
  String? _error;

  void _changed() => ref
    ..invalidate(importsProvider)
    ..invalidate(insightsProvider);

  Future<void> _upload(ImportList list) async {
    final l10n = context.l10n;
    final file = await ref.read(statementPickerProvider).pick();
    if (file == null || !mounted) return;
    if (list.maxBytes case final max? when file.bytes.length > max) {
      setState(() => _error = l10n.coachStatementsTooBig);
      return;
    }
    setState(() {
      _progress = 0;
      _error = null;
      _summary = null;
    });
    try {
      final result = await ref
          .read(apiProvider)
          .uploadImport(
            file.bytes,
            file.name,
            agree: _agreed,
            onProgress: (sent, total) {
              if (mounted && total > 0) setState(() => _progress = sent / total);
            },
          );
      if (!mounted) return;
      setState(() => _summary = result);
      _changed();
    } on ApiException catch (error) {
      if (mounted) {
        setState(
          () => _error = switch (error.status) {
            413 => l10n.coachStatementsTooBig,
            415 => l10n.coachStatementsWrongType,
            _ => messageFor(context, error),
          },
        );
      }
    } finally {
      if (mounted) setState(() => _progress = null);
    }
  }

  Future<void> _open(StatementImport row) async {
    try {
      final detail = await ref.read(apiProvider).getImport(row.id);
      if (mounted) setState(() => _summary = detail);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    }
  }

  Future<void> _delete(StatementImport row) async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.coachImportDeleteConfirm,
      confirmLabel: l10n.coachImportDelete,
    );
    if (!ok || !mounted) return;
    try {
      final removed = await ref.read(apiProvider).deleteImport(row.id);
      if (!mounted) return;
      if (_summary?.id == row.id) setState(() => _summary = null);
      _changed();
      showMessage(context, l10n.coachImportDeleted(removed));
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final progress = _progress;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachStatementsTitle)),
      body: RefreshIndicator(
        onRefresh: () => refreshProvider(ref, importsProvider),
        child: AsyncView<ImportList>(
          value: ref.watch(importsProvider),
          onRetry: () => ref.invalidate(importsProvider),
          builder: (list) => ListView(
            padding: const EdgeInsets.all(SaathiSpace.l),
            children: [
              SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Icon(Icons.lock_outline, color: SaathiColors.green),
                        const SizedBox(width: SaathiSpace.s),
                        Expanded(child: Text(l10n.coachStatementsIntro)),
                      ],
                    ),
                    if (list.consentText.isNotEmpty) ...[
                      const SizedBox(height: SaathiSpace.s),
                      Text(list.consentText, style: const TextStyle(color: SaathiColors.muted)),
                    ],
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      controlAffinity: ListTileControlAffinity.leading,
                      value: _agreed,
                      title: Text(l10n.coachStatementsConsent),
                      onChanged: progress != null ? null : (on) => setState(() => _agreed = on ?? false),
                    ),
                    FilledButton.icon(
                      onPressed: _agreed && progress == null ? () => _upload(list) : null,
                      icon: const Icon(Icons.upload_file),
                      label: Text(l10n.coachStatementsPick),
                    ),
                    if (progress != null) ...[
                      const SizedBox(height: SaathiSpace.m),
                      LinearProgressIndicator(value: progress),
                      const SizedBox(height: SaathiSpace.xs),
                      Text(l10n.coachStatementsUploading('${(progress * 100).round()}')),
                    ],
                    if (_error case final error?) ...[
                      const SizedBox(height: SaathiSpace.m),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.error_outline, color: SaathiColors.red),
                          const SizedBox(width: SaathiSpace.s),
                          Expanded(
                            child: Text(error, style: const TextStyle(color: SaathiColors.redInk)),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
              ),
              if (_summary case final summary?) ImportSummary(upload: summary),
              SectionTitle(l10n.coachImportsTitle),
              if (list.imports.isEmpty) Text(l10n.coachImportsEmpty),
              for (final row in list.imports)
                _ImportTile(row: row, onOpen: () => _open(row), onDelete: () => _delete(row)),
            ],
          ),
        ),
      ),
    );
  }
}

String _counts(BuildContext context, StatementImport row) =>
    context.l10n.coachImportCounts('${row.rowsAdded}', '${row.rowsDuplicate}', '${row.rowsUnreadable}');

String? _account(StatementImport row) {
  final parts = [?row.bank, ?row.maskedAccount];
  return parts.isEmpty ? null : parts.join(' · ');
}

/// What the server read from one upload, with the rows it couldn't read and the sources of its counts.
class ImportSummary extends StatelessWidget {
  const ImportSummary({super.key, required this.upload});

  final StatementImport upload;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    final from = upload.periodFrom;
    final to = upload.periodTo;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            header: true,
            child: Text(
              l10n.coachStatementsSummaryTitle,
              style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700),
            ),
          ),
          Text(upload.originalName, style: const TextStyle(fontWeight: FontWeight.w600)),
          if (_account(upload) case final account?) Text(account, style: muted),
          if (from != null && to != null)
            Text(l10n.coachStatementsPeriod(formatDay(from, locale), formatDay(to, locale)), style: muted),
          const SizedBox(height: SaathiSpace.s),
          CoachLine(l10n.coachImportRowsRead, '${upload.rowsParsed}'),
          CoachLine(l10n.coachImportRowsAdded, '${upload.rowsAdded}'),
          CoachLine(l10n.coachImportRowsDuplicate, '${upload.rowsDuplicate}'),
          CoachLine(l10n.coachImportRowsUnreadable, '${upload.rowsUnreadable}'),
          for (final row in upload.unreadableRows)
            Padding(
              padding: const EdgeInsets.only(top: SaathiSpace.xs),
              child: Text(l10n.coachImportUnreadableRow('${row.row ?? '—'}', row.reason), style: muted),
            ),
          const SizedBox(height: SaathiSpace.s),
          Align(
            alignment: AlignmentDirectional.centerStart,
            child: OutlinedButton(
              onPressed: () => context.push('/transactions'),
              child: Text(l10n.coachViewTransactions),
            ),
          ),
          if (upload.facts.isNotEmpty) GoalSources(facts: upload.facts),
        ],
      ),
    );
  }
}

class _ImportTile extends StatelessWidget {
  const _ImportTile({required this.row, required this.onOpen, required this.onDelete});

  final StatementImport row;
  final VoidCallback onOpen;
  final VoidCallback onDelete;

  @override
  Widget build(BuildContext context) {
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        onTap: onOpen,
        child: Row(
          children: [
            const Icon(Icons.description_outlined, color: SaathiColors.cyanDark),
            const SizedBox(width: SaathiSpace.m),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(row.originalName, style: const TextStyle(fontWeight: FontWeight.w600)),
                  if (_account(row) case final account?) Text(account, style: muted),
                  if (row.importedAt case final at?) Text(formatDate(at, context.localeName), style: muted),
                  Text(_counts(context, row)),
                ],
              ),
            ),
            IconButton(
              tooltip: context.l10n.coachImportDelete,
              icon: const Icon(Icons.delete_outline, color: SaathiColors.red),
              onPressed: onDelete,
            ),
          ],
        ),
      ),
    );
  }
}
