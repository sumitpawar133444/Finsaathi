import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../insights/insights_page.dart' show ConsentNeeded;
import 'coach_widgets.dart';

/// The user's transactions (Coach C4) with filters, category chips and a sheet to fix a category, for one
/// transaction or, after a preview, for every similar one.
class TransactionsPage extends ConsumerStatefulWidget {
  const TransactionsPage({super.key});

  @override
  ConsumerState<TransactionsPage> createState() => _TransactionsPageState();
}

class _TransactionsPageState extends ConsumerState<TransactionsPage> {
  final _search = TextEditingController();
  TxnFilter _filter = const TxnFilter();
  List<Txn> _items = const [];
  int _page = 1;
  bool _hasMore = false;
  bool _loading = true;
  bool _busy = false;
  ApiException? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _load({bool more = false}) async {
    setState(() => _loading = true);
    try {
      final page = await ref.read(apiProvider).transactions(filter: _filter, page: more ? _page + 1 : 1);
      if (!mounted) return;
      setState(() {
        _items = more ? [..._items, ...page.items] : page.items;
        _page = page.page;
        _hasMore = page.hasMore;
        _error = null;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _apply(TxnFilter filter) {
    _filter = filter;
    _load();
  }

  /// This month and the eleven before it, as YYYY-MM.
  List<String> _months() {
    final now = ref.read(clockProvider)();
    return [
      for (var back = 0; back < 12; back++)
        () {
          final month = DateTime(now.year, now.month - back);
          return '${month.year}-${'${month.month}'.padLeft(2, '0')}';
        }(),
    ];
  }

  Future<void> _pickMonth() async {
    final l10n = context.l10n;
    final locale = context.localeName;
    final picked = await _choose(context, l10n.coachTransactionsMonth, {
      '': l10n.coachTransactionsAllMonths,
      for (final month in _months()) month: formatMonth(month, locale),
    }, _filter.month ?? '');
    if (picked == null) return;
    _apply(TxnFilter(month: picked.isEmpty ? null : picked, category: _filter.category, query: _filter.query));
  }

  Future<void> _pickCategory(List<TxnCategory> categories) async {
    final l10n = context.l10n;
    final locale = context.localeName;
    final picked = await _choose(context, l10n.coachTransactionsCategory, {
      '': l10n.coachTransactionsAllCategories,
      for (final category in categories) category.id: category.nameIn(locale),
    }, _filter.category ?? '');
    if (picked == null) return;
    _apply(TxnFilter(month: _filter.month, category: picked.isEmpty ? null : picked, query: _filter.query));
  }

  Future<void> _fix(Txn txn) async {
    final l10n = context.l10n;
    final api = ref.read(apiProvider);
    final List<TxnCategory> categories;
    try {
      categories = await ref.read(categoriesProvider.future);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
      return;
    }
    if (!mounted) return;
    final choice = await showModalBottomSheet<(String, bool)>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      useSafeArea: true,
      builder: (_) => _FixSheet(txn: txn, categories: categories),
    );
    if (choice == null || !mounted) return;
    final (category, similar) = choice;
    try {
      if (similar) {
        setState(() => _busy = true);
        final preview = await api.similarTransactions(txn.id, category: category);
        if (!mounted) return;
        setState(() => _busy = false);
        final ok = await showDialog<bool>(
          context: context,
          builder: (_) => _PreviewDialog(preview: preview),
        );
        if (ok != true || !mounted) return;
      }
      setState(() => _busy = true);
      final result = await api.recategorise(txn.id, category, applyTo: similar ? 'similar' : 'this');
      if (!mounted) return;
      showMessage(
        context,
        similar && result.updated > 0 ? l10n.coachFixDoneSimilar(result.updated) : l10n.coachFixDone,
      );
      ref
        ..invalidate(categoriesProvider)
        ..invalidate(categoryRulesProvider)
        ..invalidate(insightsProvider);
      await _load();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final categories = ref.watch(categoriesProvider).value ?? const <TxnCategory>[];
    final categoryLabel = switch (_filter.category) {
      null => l10n.coachTransactionsAllCategories,
      final id => categories.where((c) => c.id == id).firstOrNull?.nameIn(locale) ?? id,
    };
    final error = _error;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.coachTransactionsTitle)),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            TextField(
              controller: _search,
              textInputAction: TextInputAction.search,
              decoration: InputDecoration(
                labelText: l10n.coachTransactionsSearch,
                prefixIcon: const Icon(Icons.search),
              ),
              onSubmitted: (text) =>
                  _apply(TxnFilter(month: _filter.month, category: _filter.category, query: text.trim())),
            ),
            const SizedBox(height: SaathiSpace.s),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.s,
              children: [
                ActionChip(
                  avatar: const Icon(Icons.calendar_month_outlined, size: 18),
                  label: Text(
                    _filter.month == null ? l10n.coachTransactionsAllMonths : formatMonth(_filter.month!, locale),
                  ),
                  onPressed: _pickMonth,
                ),
                ActionChip(
                  avatar: const Icon(Icons.sell_outlined, size: 18),
                  label: Text(categoryLabel),
                  onPressed: () => _pickCategory(categories),
                ),
              ],
            ),
            const SizedBox(height: SaathiSpace.m),
            if (_busy) const LinearProgressIndicator(),
            if (error != null && _items.isEmpty)
              if (error.needsConsent case final template?)
                SizedBox(height: 240, child: ConsentNeeded(template: template))
              else
                ErrorPanel(message: messageFor(context, error), onRetry: _load)
            else if (_loading && _items.isEmpty)
              const Padding(
                padding: EdgeInsets.all(SaathiSpace.xl),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_items.isEmpty) ...[
              Text(l10n.coachTransactionsEmpty),
              const SizedBox(height: SaathiSpace.s),
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: OutlinedButton(
                  onPressed: () => context.push('/statements'),
                  child: Text(l10n.coachHomeAddStatement),
                ),
              ),
            ] else ...[
              for (final txn in _items) _TxnTile(txn: txn, onTap: _busy ? null : () => _fix(txn)),
              if (_hasMore)
                Center(
                  child: TextButton(
                    onPressed: _loading ? null : () => _load(more: true),
                    child: Text(l10n.coachTransactionsLoadMore),
                  ),
                ),
            ],
          ],
        ),
      ),
    );
  }
}

/// A simple list to pick one of [options] (value to label); null when dismissed.
Future<String?> _choose(BuildContext context, String title, Map<String, String> options, String current) =>
    showDialog<String>(
      context: context,
      builder: (context) => SimpleDialog(
        title: Text(title),
        children: [
          for (final MapEntry(:key, :value) in options.entries)
            ListTile(
              title: Text(value),
              trailing: key == current ? const Icon(Icons.check) : null,
              onTap: () => Navigator.of(context).pop(key),
            ),
        ],
      ),
    );

/// "+₹1,299" for money in, "₹420" for money out: the server's amount with a sign, no arithmetic.
String txnAmount(Txn txn) => '${txn.isCredit ? '+' : ''}${formatInr(txn.amount)}';

class _TxnTile extends StatelessWidget {
  const _TxnTile({required this.txn, required this.onTap});

  final Txn txn;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: SaathiCard(
        onTap: onTap,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(child: Text(txn.narration, maxLines: 2, overflow: TextOverflow.ellipsis)),
                const SizedBox(width: SaathiSpace.s),
                Text(
                  txnAmount(txn),
                  style: TextStyle(
                    fontWeight: FontWeight.w700,
                    fontFeatures: SaathiType.tabular,
                    color: txn.isCredit ? SaathiColors.greenInk : null,
                  ),
                ),
              ],
            ),
            const SizedBox(height: SaathiSpace.xs),
            Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.xs,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                Text(formatDay(txn.date, locale), style: muted),
                CoachTag(txn.categoryIn(locale)),
                if (txn.learned)
                  CoachTag(
                    l10n.coachTransactionsLearned,
                    icon: Icons.auto_awesome_outlined,
                    color: SaathiColors.greenWash,
                    ink: SaathiColors.greenInk,
                  ),
                if (txn.userSet)
                  CoachTag(
                    l10n.coachTransactionsYouSet,
                    icon: Icons.edit_outlined,
                    color: SaathiColors.amberWash,
                    ink: SaathiColors.amberInk,
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Pick a category and whether it is for this transaction only or every similar one.
class _FixSheet extends StatefulWidget {
  const _FixSheet({required this.txn, required this.categories});

  final Txn txn;
  final List<TxnCategory> categories;

  @override
  State<_FixSheet> createState() => _FixSheetState();
}

class _FixSheetState extends State<_FixSheet> {
  late String _category = widget.txn.category;
  bool _similar = false;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final txn = widget.txn;
    final changed = _category != txn.category;
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: MediaQuery.sizeOf(context).height * 0.85),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Flexible(
            child: ListView(
              shrinkWrap: true,
              padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.l),
              children: [
                Text(l10n.coachFixTitle, style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: SaathiSpace.s),
                Text(txn.narration),
                EvidenceList(
                  rows: [
                    EvidenceRow(label: formatDay(txn.date, locale), value: txnAmount(txn), evidence: txn.evidence),
                  ],
                ),
                Wrap(
                  spacing: SaathiSpace.s,
                  runSpacing: SaathiSpace.s,
                  children: [
                    for (final category in widget.categories)
                      ChoiceChip(
                        label: Text(category.nameIn(locale)),
                        selected: _category == category.id,
                        onSelected: (_) => setState(() => _category = category.id),
                      ),
                  ],
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(SaathiSpace.l),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Wrap(
                  spacing: SaathiSpace.s,
                  runSpacing: SaathiSpace.s,
                  children: [
                    ChoiceChip(
                      label: Text(l10n.coachFixApplyThis),
                      selected: !_similar,
                      onSelected: (_) => setState(() => _similar = false),
                    ),
                    ChoiceChip(
                      label: Text(l10n.coachFixApplySimilar),
                      selected: _similar,
                      onSelected: (_) => setState(() => _similar = true),
                    ),
                  ],
                ),
                const SizedBox(height: SaathiSpace.s),
                FilledButton(
                  onPressed: changed || _similar ? () => Navigator.of(context).pop((_category, _similar)) : null,
                  child: Text(l10n.coachFixApply),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// "Apply to N past transactions?" with a few of them, before anything changes.
class _PreviewDialog extends StatelessWidget {
  const _PreviewDialog({required this.preview});

  final SimilarPreview preview;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    return AlertDialog(
      title: Text(l10n.coachFixPreviewTitle(preview.wouldChange)),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(l10n.coachFixPreviewBody(preview.matchValue)),
            if (preview.sample.isNotEmpty) ...[
              const SizedBox(height: SaathiSpace.m),
              Text(l10n.coachFixSamples, style: const TextStyle(fontWeight: FontWeight.w700)),
              for (final txn in preview.sample.take(3))
                Padding(
                  padding: const EdgeInsets.only(top: SaathiSpace.s),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(txn.narration, maxLines: 2, overflow: TextOverflow.ellipsis),
                            Text(formatDay(txn.date, locale), style: muted),
                          ],
                        ),
                      ),
                      const SizedBox(width: SaathiSpace.s),
                      Text(txnAmount(txn), style: const TextStyle(fontWeight: FontWeight.w600)),
                    ],
                  ),
                ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(onPressed: () => Navigator.of(context).pop(false), child: Text(l10n.cancel)),
        FilledButton(onPressed: () => Navigator.of(context).pop(true), child: Text(l10n.coachFixApply)),
      ],
    );
  }
}
