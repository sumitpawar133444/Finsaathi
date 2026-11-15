import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../goals/goals_page.dart' show GoalSources;

/// The tabs, in order, as they appear in `/insights?tab=`.
const insightsTabs = ['spending', 'net-worth', 'credit', 'what-if'];

/// Money picture (M12): spending, net worth, credit health and a salary what-if. Every amount, score and date is
/// the server's, shown as sent with its sources (AGENTS rules 1 and 2).
class InsightsPage extends StatelessWidget {
  const InsightsPage({super.key, this.tab, this.salaryDelayDays});

  final String? tab;

  /// Starts the what-if with the salary this many days late, e.g. from Saathi chat.
  final int? salaryDelayDays;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return DefaultTabController(
      length: insightsTabs.length,
      initialIndex: insightsTabs.indexOf(tab ?? '').clamp(0, insightsTabs.length - 1),
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.insightsTitle),
          bottom: TabBar(
            isScrollable: true,
            tabs: [
              Tab(text: l10n.insightsTabSpending),
              Tab(text: l10n.insightsTabNetWorth),
              Tab(text: l10n.insightsTabCredit),
              Tab(text: l10n.insightsTabWhatIf),
            ],
          ),
        ),
        body: TabBarView(
          children: [
            const _SpendingTab(),
            const _NetWorthTab(),
            const _CreditTab(),
            _WhatIfTab(initialDelay: (salaryDelayDays ?? 0).clamp(0, 20)),
          ],
        ),
      ),
    );
  }
}

/// Loading, a consent prompt when the server answers needs_consent, an error with retry, or the data.
class _Load<T> extends StatelessWidget {
  const _Load({required this.value, required this.onRetry, required this.builder, this.needsConsent});

  final AsyncValue<T> value;
  final VoidCallback onRetry;
  final Widget Function(T data) builder;
  final Widget Function(String template)? needsConsent;

  @override
  Widget build(BuildContext context) => value.when(
    data: builder,
    loading: () => const Center(child: CircularProgressIndicator()),
    error: (error, _) {
      if (error case ApiException(needsConsent: final String template)) {
        return needsConsent?.call(template) ?? ConsentNeeded(template: template);
      }
      return ErrorPanel(message: messageFor(context, error), onRetry: onRetry);
    },
  );
}

/// Points the user to the consent the server asked for.
class ConsentNeeded extends StatelessWidget {
  const ConsentNeeded({super.key, required this.template});

  final String template;

  @override
  Widget build(BuildContext context) => ListView(
    padding: const EdgeInsets.all(SaathiSpace.l),
    children: [
      SaathiCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(context.l10n.insightsNeedsConsent),
            const SizedBox(height: SaathiSpace.m),
            FilledButton(
              onPressed: () =>
                  context.go(Uri(path: '/more/consents', queryParameters: {'template': template}).toString()),
              child: Text(context.l10n.insightsGiveConsent),
            ),
          ],
        ),
      ),
    ],
  );
}

class _Line extends StatelessWidget {
  const _Line(this.label, this.value, {this.note});

  final String label;
  final String value;
  final String? note;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(label),
                if (note case final note?) Text(note, style: const TextStyle(color: SaathiColors.muted)),
              ],
            ),
          ),
          const SizedBox(width: SaathiSpace.s),
          Text(
            value,
            style: const TextStyle(fontWeight: FontWeight.w700, fontFeatures: SaathiType.tabular),
          ),
        ],
      ),
    ),
  );
}

class _Title extends StatelessWidget {
  const _Title(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Semantics(
    header: true,
    child: Text(text, style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
  );
}

String _signed(Object value) => '$value'.startsWith('-') ? '$value' : '+$value';

/// A category key as words, e.g. "credit_card" to "credit card".
String _words(String key) => key.replaceAll('_', ' ');

class _SpendingTab extends ConsumerWidget {
  const _SpendingTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return _Load<InsightsReport>(
      value: ref.watch(insightsProvider),
      onRetry: () => ref.invalidate(insightsProvider),
      builder: (report) {
        final health = report.health;
        return ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            SaathiCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  _Title(report.monthLabel),
                  _Line(l10n.insightsIncome, formatInr(report.income)),
                  _Line(l10n.insightsSpent, formatInr(report.spending)),
                  if (report.invested case final invested?) _Line(l10n.insightsInvested, formatInr(invested)),
                  _Line(l10n.insightsSaved, formatInr(report.savings)),
                  if (report.changePct case final pct?)
                    _Line(l10n.insightsChangeFrom(report.previousMonthLabel ?? ''), '${_signed(pct)}%'),
                ],
              ),
            ),
            if (health != null)
              SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _Title(l10n.insightsHealth),
                    _Line(health.label, l10n.insightsOutOf('${health.score}', '${health.max}')),
                    for (final part in health.parts) _Line(part.label, l10n.insightsOutOf(part.points, part.maxPoints)),
                    if (health.about case final about?) Text(about, style: const TextStyle(color: SaathiColors.muted)),
                  ],
                ),
              ),
            SectionTitle(l10n.insightsTips),
            for (final tip in report.tips)
              SaathiCard(
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Icon(
                      tip.tone == 'alert' ? Icons.error_outline : Icons.lightbulb_outline,
                      color: tip.tone == 'alert' ? SaathiColors.red : SaathiColors.amberInk,
                    ),
                    const SizedBox(width: SaathiSpace.s),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(tip.title, style: const TextStyle(fontWeight: FontWeight.w700)),
                          if (tip.detail case final detail?) Text(detail),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            SectionTitle(l10n.insightsCategories),
            SaathiCard(
              child: Column(
                children: [
                  for (final category in report.categories)
                    _Line(
                      _words(category.category),
                      formatInr(category.amount),
                      note: category.change == null ? null : _signed(formatInr(category.change)),
                    ),
                ],
              ),
            ),
            GoalSources(facts: report.facts),
          ],
        );
      },
    );
  }
}

class _NetWorthTab extends ConsumerWidget {
  const _NetWorthTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return _Load<NetWorth>(
      value: ref.watch(netWorthProvider),
      onRetry: () => ref.invalidate(netWorthProvider),
      builder: (worth) => ListView(
        padding: const EdgeInsets.all(SaathiSpace.l),
        children: [
          SaathiCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                _Line(l10n.insightsAssets, formatInr(worth.totalAssets)),
                if (worth.totalLiabilities case final owed?) _Line(l10n.insightsLiabilities, formatInr(owed)),
                if (worth.netWorth case final net?) _Line(l10n.insightsNetWorth, formatInr(net)),
                _Line(l10n.insightsLiquid, formatInr(worth.liquid)),
              ],
            ),
          ),
          if (worth.totalLiabilities == null)
            SaathiCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(l10n.insightsLiabilitiesPrompt),
                  const SizedBox(height: SaathiSpace.s),
                  OutlinedButton(
                    onPressed: () => DefaultTabController.of(context).animateTo(insightsTabs.indexOf('credit')),
                    child: Text(l10n.insightsOpenCredit),
                  ),
                ],
              ),
            ),
          SectionTitle(l10n.insightsAllocation),
          SaathiCard(
            child: Column(
              children: [
                for (final share in worth.allocation)
                  _Line(share.label, formatInr(share.value), note: formatRatioPct(share.share)),
              ],
            ),
          ),
          if (worth.liabilities.isNotEmpty) ...[
            SectionTitle(l10n.insightsLiabilities),
            SaathiCard(
              child: Column(
                children: [
                  for (final debt in worth.liabilities)
                    _Line(debt.lender, formatInr(debt.outstanding), note: _words(debt.kind)),
                ],
              ),
            ),
          ],
          GoalSources(facts: worth.facts),
        ],
      ),
    );
  }
}

class _CreditTab extends ConsumerStatefulWidget {
  const _CreditTab();

  @override
  ConsumerState<_CreditTab> createState() => _CreditTabState();
}

class _CreditTabState extends ConsumerState<_CreditTab> {
  final _simulations = <String, CreditSimulation>{};
  bool _busy = false;

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _grant() async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.insightsCreditGrantConfirm,
      confirmLabel: l10n.insightsCreditGrant,
    );
    if (!ok) return;
    await _run(() async {
      await ref.read(apiProvider).grantCreditConsent();
      ref
        ..invalidate(creditProvider)
        ..invalidate(netWorthProvider);
    });
  }

  Future<void> _revoke() async {
    final l10n = context.l10n;
    final ok = await confirmDialog(
      context,
      message: l10n.insightsCreditRevokeConfirm,
      confirmLabel: l10n.insightsCreditRevoke,
    );
    if (!ok) return;
    await _run(() async {
      await ref.read(apiProvider).revokeCreditConsent();
      _simulations.clear();
      ref
        ..invalidate(creditProvider)
        ..invalidate(netWorthProvider);
    });
  }

  Future<void> _simulate(String scenario) => _run(() async {
    final result = await ref.read(apiProvider).simulateCredit(scenario);
    if (mounted) setState(() => _simulations[scenario] = result);
  });

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return _Load<CreditHealth>(
      value: ref.watch(creditProvider),
      onRetry: () => ref.invalidate(creditProvider),
      needsConsent: (_) => ListView(
        padding: const EdgeInsets.all(SaathiSpace.l),
        children: [
          SaathiCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _Title(l10n.insightsCreditEstimate),
                const SizedBox(height: SaathiSpace.s),
                Text(l10n.insightsCreditConsentBody),
                const SizedBox(height: SaathiSpace.m),
                FilledButton(onPressed: _busy ? null : _grant, child: Text(l10n.insightsCreditGrant)),
              ],
            ),
          ),
        ],
      ),
      builder: (credit) => ListView(
        padding: const EdgeInsets.all(SaathiSpace.l),
        children: [
          SaathiCard(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _Title(l10n.insightsCreditEstimate),
                const SizedBox(height: SaathiSpace.s),
                Text(
                  '${credit.score ?? '—'}',
                  style: Theme.of(context).textTheme.displaySmall?.copyWith(fontWeight: FontWeight.w800),
                ),
                if (credit.bandLabel case final band?) Text(band, style: const TextStyle(fontWeight: FontWeight.w700)),
                if (credit.scaleMin != null && credit.scaleMax != null)
                  Text(l10n.insightsCreditScale('${credit.scaleMin}', '${credit.scaleMax}')),
                const SizedBox(height: SaathiSpace.s),
                Text(credit.disclaimer, style: const TextStyle(color: SaathiColors.muted)),
                Align(
                  alignment: AlignmentDirectional.centerEnd,
                  child: TextButton(onPressed: _busy ? null : _revoke, child: Text(l10n.insightsCreditRevoke)),
                ),
              ],
            ),
          ),
          SectionTitle(l10n.insightsCreditFactors),
          SaathiCard(
            child: Column(
              children: [
                for (final factor in credit.factors)
                  _Line(
                    factor.label,
                    l10n.insightsOutOf(factor.points, factor.maxPoints),
                    note: [factor.value, ?factor.tip].join(' · '),
                  ),
              ],
            ),
          ),
          SectionTitle(l10n.insightsCreditTry),
          for (final scenario in credit.simulations)
            Padding(
              padding: const EdgeInsets.only(bottom: SaathiSpace.s),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  OutlinedButton(
                    onPressed: _busy ? null : () => _simulate(scenario.scenario),
                    child: Text(scenario.label),
                  ),
                  if (_simulations[scenario.scenario] case final result?)
                    Padding(
                      padding: const EdgeInsets.all(SaathiSpace.xs),
                      child: Text(
                        l10n.insightsCreditAfter('${result.after ?? '—'}', _signed(result.change)),
                        style: const TextStyle(fontWeight: FontWeight.w700),
                      ),
                    ),
                ],
              ),
            ),
          GoalSources(facts: credit.facts),
        ],
      ),
    );
  }
}

class _WhatIfTab extends ConsumerStatefulWidget {
  const _WhatIfTab({required this.initialDelay});

  final int initialDelay;

  @override
  ConsumerState<_WhatIfTab> createState() => _WhatIfTabState();
}

class _WhatIfTabState extends ConsumerState<_WhatIfTab> {
  late int _delay = widget.initialDelay;
  final _skip = <String>{};
  late Future<WhatIfResult> _result = _load();

  Future<WhatIfResult> _load() => ref.read(apiProvider).whatIf(salaryDelayDays: _delay, skip: _skip.toList());

  void _reload() => setState(() => _result = _load());

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    String day(String? iso) => iso == null ? '—' : formatDay(iso, locale);
    return FutureBuilder<WhatIfResult>(
      future: _result,
      builder: (context, snapshot) {
        final result = snapshot.data;
        if (result == null) {
          if (snapshot.error case final error?) {
            if (error case ApiException(needsConsent: final String template)) {
              return ConsentNeeded(template: template);
            }
            return ErrorPanel(message: messageFor(context, error), onRetry: _reload);
          }
          return const Center(child: CircularProgressIndicator());
        }
        final shortfall = result.shortfall;
        final plan = result.cheapestPlan;
        return ListView(
          padding: const EdgeInsets.all(SaathiSpace.l),
          children: [
            Text(l10n.insightsWhatIfDelay(_delay), style: const TextStyle(fontWeight: FontWeight.w700)),
            Slider(
              value: _delay.toDouble(),
              max: 20,
              divisions: 20,
              label: '$_delay',
              onChanged: (value) => setState(() => _delay = value.round()),
              onChangeEnd: (_) => _reload(),
            ),
            SaathiCard(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (shortfall == null)
                    Text(l10n.insightsWhatIfNoShortfall)
                  else ...[
                    _Line(l10n.insightsWhatIfShortfall, formatInr(shortfall.amount)),
                    if (shortfall.lowestBalance case final lowest?)
                      _Line(l10n.insightsWhatIfLowest(day(shortfall.lowestDate)), formatInr(lowest)),
                  ],
                  _Line(l10n.insightsWhatIfPayday, day(result.payday)),
                  if (result.withoutWhatIf case final base?) _Line(l10n.insightsWhatIfWithout, formatInr(base.amount)),
                ],
              ),
            ),
            if (plan != null)
              SaathiCard(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _Title(l10n.insightsWhatIfCheapest),
                    Text(plan.summary),
                    _Line(l10n.insightsCost, plan.cost == null ? l10n.insightsCostUnknown : formatInr(plan.cost)),
                  ],
                ),
              ),
            if (result.fixes.isNotEmpty) ...[
              SectionTitle(l10n.insightsWhatIfFixes),
              for (final (index, fix) in result.fixes.indexed)
                SaathiCard(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Text('${index + 1}. ${fix.title}', style: const TextStyle(fontWeight: FontWeight.w700)),
                      if (fix.detail case final detail?) Text(detail),
                      _Line(l10n.insightsCost, fix.cost == null ? l10n.insightsCostUnknown : formatInr(fix.cost)),
                    ],
                  ),
                ),
            ],
            SectionTitle(l10n.insightsWhatIfSkip),
            for (final payment in result.recurring.where((payment) => payment.kind != 'salary'))
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                value: _skip.contains(payment.id),
                title: Text(payment.label),
                subtitle: Text(formatInr(payment.amount)),
                onChanged: (on) {
                  if (on ?? false) {
                    _skip.add(payment.id);
                  } else {
                    _skip.remove(payment.id);
                  }
                  _reload();
                },
              ),
            if (result.method case final method?) Text(method, style: const TextStyle(color: SaathiColors.muted)),
            GoalSources(facts: result.facts),
          ],
        );
      },
    );
  }
}
