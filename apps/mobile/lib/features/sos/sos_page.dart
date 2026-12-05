import 'dart:async';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/media.dart';
import '../../core/secure_screen.dart';
import '../../state/providers.dart';
import '../../theme/tokens.dart';
import '../../widgets/approval_sheet.dart';
import '../../widgets/common.dart';
import '../../widgets/live_voice.dart';
import '../../widgets/voice.dart';
import '../onboarding/onboarding_pages.dart' show linkAccounts;

enum _Phase { input, analysing, plan }

/// Money SOS (spec §10 screen 3): say or type what happened, pick who it is for, see the plan, approve.
class SosPage extends ConsumerStatefulWidget {
  const SosPage({super.key, this.startListening = false, this.initialText});

  /// Opened from the home-screen widget: start talking to Saathi at once.
  final bool startListening;

  /// What the user already told Saathi in chat, filled in for them to check.
  final String? initialText;

  @override
  ConsumerState<SosPage> createState() => _SosPageState();
}

class _SosPageState extends ConsumerState<SosPage> {
  final _text = TextEditingController();
  _Phase _phase = _Phase.input;
  bool _transcribed = false;
  PickedFile? _photo;
  String? _actingFor;
  String? _error;
  String? _errorCode;
  CaseView? _case;
  String? _selectedOption;
  bool _approving = false;
  int _step = 0;
  Timer? _ticker;
  late final AudioPlayback _playback;

  @override
  void initState() {
    super.initState();
    _playback = ref.read(audioPlaybackProvider);
    _text.text = widget.initialText ?? '';
    if (widget.startListening) WidgetsBinding.instance.addPostFrameCallback((_) => _talk());
  }

  @override
  void dispose() {
    _ticker?.cancel();
    unawaited(_playback.stop());
    _text.dispose();
    super.dispose();
  }

  /// A live voice conversation; what the user said comes back into the box for them to check.
  Future<void> _talk() async {
    final words = await talkToSaathi(context, ref);
    if (words == null || !mounted) return;
    setState(() {
      _text.text = words;
      _transcribed = true;
    });
  }

  Future<void> _takePhoto() async {
    final photo = await ref.read(photoSourceProvider).takePhoto();
    if (photo != null && mounted) setState(() => _photo = photo);
  }

  Future<void> _submit() async {
    final text = _text.text.trim();
    if (text.length < 3) {
      showMessage(context, context.l10n.sosPrompt);
      return;
    }
    setState(() {
      _phase = _Phase.analysing;
      _step = 0;
      _error = null;
      _errorCode = null;
    });
    _ticker = Timer.periodic(const Duration(milliseconds: 900), (_) {
      if (mounted) setState(() => _step = math.min(_step + 1, 3));
    });
    final api = ref.read(apiProvider);
    try {
      final view = await api.openCase(text, actingForUserId: _actingFor);
      if (_photo != null) {
        try {
          await api.addCaseDocument(
            view.id,
            bytes: _photo!.bytes,
            contentType: _photo!.contentType,
            docType: 'estimate',
          );
        } on ApiException catch (error) {
          if (mounted) showMessage(context, messageFor(context, error));
        }
      }
      unawaited(ref.read(caseCacheProvider).save(view).catchError((Object _) {}));
      if (!mounted) return;
      setState(() {
        _case = view;
        _selectedOption = view.plan.recommendedOptionId ?? view.options.where((o) => o.feasible).firstOrNull?.id;
        _phase = _Phase.plan;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _phase = _Phase.input;
        _error = messageFor(context, error);
        _errorCode = error.code;
      });
    } finally {
      _ticker?.cancel();
    }
  }

  Future<void> _approve() async {
    final view = _case!;
    final optionId = _selectedOption!;
    setState(() => _approving = true);
    try {
      final approved = await approveJourney(
        context,
        prepare: () => ref.read(apiProvider).approveCase(view.id, optionId),
        approvalOf: (answer) => answer.approval,
        parse: CaseView.fromJson,
      );
      if (!mounted) return;
      if (approved == null) {
        showMessage(context, context.l10n.approvalCancelled);
        return;
      }
      if (approved.value case final executed?) {
        unawaited(ref.read(caseCacheProvider).save(executed).catchError((Object _) {}));
      }
      context.pushReplacement('/cases/${view.id}');
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _approving = false);
    }
  }

  @override
  Widget build(BuildContext context) => SecureScreen(
    child: Scaffold(
      appBar: AppBar(title: Text(context.l10n.moneySos)),
      body: SafeArea(
        child: switch (_phase) {
          _Phase.input => _input(context),
          _Phase.analysing => _AnalysingView(step: _step),
          _Phase.plan => _PlanView(
            view: _case!,
            selectedOption: _selectedOption,
            onSelect: (id) => setState(() => _selectedOption = id),
            approving: _approving,
            onApprove: _approve,
          ),
        },
      ),
    ),
  );

  Widget _input(BuildContext context) {
    final l10n = context.l10n;
    final family = ref.watch(familyProvider).value;
    final owners = family?.canActFor(ref.watch(clockProvider)()) ?? const <FamilyMember>[];
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        Semantics(header: true, child: Text(l10n.sosPrompt, style: Theme.of(context).textTheme.headlineSmall)),
        const SizedBox(height: SaathiSpace.m),
        TextField(
          controller: _text,
          minLines: 3,
          maxLines: 6,
          maxLength: 2000,
          decoration: InputDecoration(hintText: l10n.sosHint),
        ),
        if (_transcribed) Text(l10n.transcriptCheck, style: const TextStyle(color: SaathiColors.muted)),
        const SizedBox(height: SaathiSpace.m),
        Wrap(
          spacing: SaathiSpace.s,
          runSpacing: SaathiSpace.s,
          children: [
            OutlinedButton.icon(onPressed: _talk, icon: const Icon(Icons.mic), label: Text(l10n.liveVoiceStart)),
            if (_photo == null)
              OutlinedButton.icon(
                onPressed: _takePhoto,
                icon: const Icon(Icons.photo_camera),
                label: Text(l10n.addPhoto),
              )
            else
              InputChip(
                avatar: const Icon(Icons.check, color: SaathiColors.green),
                label: Text(l10n.photoAdded),
                deleteButtonTooltipMessage: l10n.removePhoto,
                onDeleted: () => setState(() => _photo = null),
              ),
          ],
        ),
        SectionTitle(l10n.forWhom),
        Wrap(
          spacing: SaathiSpace.s,
          children: [
            ChoiceChip(
              label: Text(l10n.forMe),
              selected: _actingFor == null,
              onSelected: (_) => setState(() => _actingFor = null),
            ),
            for (final owner in owners)
              ChoiceChip(
                label: Text(owner.ownerLabel),
                selected: _actingFor == owner.ownerUserId,
                onSelected: (_) => setState(() => _actingFor = owner.ownerUserId),
              ),
          ],
        ),
        if (_error != null) ...[
          const SizedBox(height: SaathiSpace.l),
          SaathiCard(
            color: SaathiColors.red.withValues(alpha: 0.08),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(_errorCode == 'consent_required' ? l10n.needsConsent : _error!),
                if (_errorCode == 'consent_required')
                  TextButton(
                    onPressed: () => linkAccounts(context, ref, template: 'emergency_once'),
                    child: Text(l10n.linkNow),
                  ),
              ],
            ),
          ),
        ],
        const SizedBox(height: SaathiSpace.xl),
        FilledButton(onPressed: _submit, child: Text(l10n.getPlan)),
      ],
    );
  }
}

class _AnalysingView extends StatelessWidget {
  const _AnalysingView({required this.step});

  final int step;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final steps = [l10n.analysingPolicy, l10n.analysingEstimate, l10n.analysingCash, l10n.analysingOptions];
    return Semantics(
      liveRegion: true,
      child: ListView(
        padding: const EdgeInsets.all(SaathiSpace.xl),
        children: [
          Text(l10n.analysingTitle, style: Theme.of(context).textTheme.headlineSmall),
          const SizedBox(height: SaathiSpace.xl),
          for (var i = 0; i < steps.length; i++)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: i < step
                  ? const Icon(Icons.check_circle, color: SaathiColors.green)
                  : i == step
                  ? const SizedBox.square(dimension: 24, child: CircularProgressIndicator(strokeWidth: 3))
                  : const Icon(Icons.radio_button_unchecked, color: SaathiColors.line),
              title: Text(steps[i], style: TextStyle(color: i <= step ? SaathiColors.navy : SaathiColors.muted)),
            ),
        ],
      ),
    );
  }
}

class _PlanView extends StatelessWidget {
  const _PlanView({
    required this.view,
    required this.selectedOption,
    required this.onSelect,
    required this.approving,
    required this.onApprove,
  });

  final CaseView view;
  final String? selectedOption;
  final ValueChanged<String> onSelect;
  final bool approving;
  final VoidCallback onApprove;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final plan = view.plan;
    final selected = view.options.where((option) => option.id == selectedOption).firstOrNull;
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        Row(
          children: [
            Expanded(child: Text(l10n.planTitle, style: Theme.of(context).textTheme.headlineSmall)),
            ListenButton(text: _spokenSummary(context)),
          ],
        ),
        if (view.actingForLabel != null) Text(l10n.planFor(view.actingForLabel!)),
        const SizedBox(height: SaathiSpace.m),
        PlanCard(view: view),
        if (plan.lessBorrowed != null) ...[
          const SizedBox(height: SaathiSpace.s),
          Row(
            children: [
              const Icon(Icons.trending_down, color: SaathiColors.green),
              const SizedBox(width: SaathiSpace.s),
              Expanded(
                child: Text(plan.lessBorrowed!, style: const TextStyle(fontWeight: FontWeight.w600)),
              ),
            ],
          ),
        ],
        SectionTitle(l10n.optionsTitle),
        for (final option in view.options)
          _OptionCard(
            option: option,
            selected: option.id == selectedOption,
            onTap: option.feasible ? () => onSelect(option.id) : null,
            onWhy: () => _showWhy(context, option),
          ),
        const SizedBox(height: SaathiSpace.l),
        FilledButton.icon(
          onPressed: approving || selected == null || !selected.feasible || !view.awaitingApproval ? null : onApprove,
          icon: const Icon(Icons.fingerprint),
          label: Text(l10n.approvePlan),
        ),
      ],
    );
  }

  /// The plan card read aloud: the labels and amounts it shows, as the server sent them.
  String _spokenSummary(BuildContext context) {
    final l10n = context.l10n;
    final plan = view.plan;
    return [
      l10n.planTitle,
      if (view.actingForLabel case final who?) l10n.planFor(who),
      for (final (label, amount) in [
        (l10n.planEstimate, plan.estimate),
        (l10n.planCover, plan.cashlessApproved),
        (l10n.planPayNow, plan.payNow),
        (l10n.planGap, plan.gap),
      ])
        if (amount != null) '$label: ${formatInr(amount)}',
      if (plan.recommended case final recommended?) '${l10n.recommended}: $recommended',
    ].join('. ');
  }

  void _showWhy(BuildContext context, CaseOption option) {
    final l10n = context.l10n;
    final labels = {'cost': l10n.scoreCost, 'risk': l10n.scoreRisk, 'time': l10n.scoreTime, 'effort': l10n.scoreEffort};
    showEvidenceSheet(
      context,
      title: option.label,
      rows: [for (final fact in view.factsById(option.evidenceRefs)) EvidenceRow.fromCaseFact(context, fact)],
      footer: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SectionTitle(l10n.scoreParts),
          for (final entry in option.scores.entries)
            Row(
              children: [
                Expanded(child: Text(labels[entry.key] ?? entry.key)),
                Text(entry.value, style: const TextStyle(fontWeight: FontWeight.w600)),
              ],
            ),
          for (final guardrail in option.guardrails)
            Padding(
              padding: const EdgeInsets.only(top: SaathiSpace.s),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    guardrail.passed
                        ? Icons.check_circle
                        : guardrail.blocking
                        ? Icons.cancel
                        : Icons.info,
                    size: 18,
                    color: guardrail.passed
                        ? SaathiColors.green
                        : guardrail.blocking
                        ? SaathiColors.red
                        : SaathiColors.amber,
                  ),
                  const SizedBox(width: SaathiSpace.s),
                  Expanded(child: Text(guardrail.detail)),
                ],
              ),
            ),
          const SizedBox(height: SaathiSpace.m),
          Text(l10n.noCommissionNote, style: const TextStyle(color: SaathiColors.muted)),
        ],
      ),
    );
  }
}

/// Cover · pay now · gap, each tappable for its evidence (AGENTS rule 2).
class PlanCard extends StatelessWidget {
  const PlanCard({super.key, required this.view});

  final CaseView view;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final plan = view.plan;
    return SaathiCard(
      child: Column(
        children: [
          _AmountRow(label: l10n.planEstimate, amount: plan.estimate, fact: view.fact('estimate')),
          const Divider(height: SaathiSpace.l),
          _AmountRow(
            label: l10n.planCover,
            amount: plan.cashlessApproved,
            fact: view.fact('cashless_approved'),
            color: SaathiColors.green,
          ),
          _AmountRow(label: l10n.planPayNow, amount: plan.payNow, fact: view.fact('pay_now'), color: SaathiColors.navy),
          _AmountRow(label: l10n.planGap, amount: plan.gap, fact: view.fact('gap'), color: SaathiColors.amber),
          if (plan.recommended != null) ...[
            const Divider(height: SaathiSpace.l),
            Row(
              children: [
                Chip(
                  label: Text(l10n.recommended),
                  backgroundColor: SaathiColors.cyan.withValues(alpha: 0.15),
                  side: BorderSide.none,
                ),
                const SizedBox(width: SaathiSpace.s),
                Expanded(
                  child: Text(plan.recommended!, style: const TextStyle(fontWeight: FontWeight.w700)),
                ),
              ],
            ),
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton.icon(
                onPressed: () => showEvidenceSheet(
                  context,
                  title: l10n.evidenceTitle,
                  rows: [
                    for (final key in [
                      'estimate',
                      'cashless_approved',
                      'liquid_balance',
                      'obligations_next_14_days',
                      'safety_buffer',
                      'pay_now',
                      'gap',
                    ])
                      if (view.fact(key) case final fact?) EvidenceRow.fromCaseFact(context, fact),
                  ],
                  footer: Padding(
                    padding: const EdgeInsets.only(top: SaathiSpace.m),
                    child: Text(l10n.noCommissionNote, style: const TextStyle(color: SaathiColors.muted)),
                  ),
                ),
                icon: const Icon(Icons.help_outline),
                label: Text(l10n.whyThis),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

class _AmountRow extends StatelessWidget {
  const _AmountRow({required this.label, required this.amount, this.fact, this.color});

  final String label;
  final String? amount;
  final CaseFact? fact;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    final value = formatInr(amount);
    return MergeSemantics(
      child: InkWell(
        onTap: fact == null
            ? null
            : () => showEvidenceSheet(context, title: label, rows: [EvidenceRow.fromCaseFact(context, fact!)]),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: kMinTouchTarget),
          child: Row(
            children: [
              Expanded(child: Text(label)),
              Text(
                value,
                style: Theme.of(context).textTheme.titleLarge?.copyWith(color: color, fontWeight: FontWeight.w700),
              ),
              if (fact != null) const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
            ],
          ),
        ),
      ),
    );
  }
}

class _OptionCard extends StatelessWidget {
  const _OptionCard({required this.option, required this.selected, required this.onWhy, this.onTap});

  final CaseOption option;
  final bool selected;
  final VoidCallback? onTap;
  final VoidCallback onWhy;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final failing = option.guardrails.where((guardrail) => !guardrail.passed).map((guardrail) => guardrail.detail);
    return Padding(
      padding: const EdgeInsets.only(bottom: SaathiSpace.s),
      child: Semantics(
        selected: selected,
        inMutuallyExclusiveGroup: true,
        enabled: option.feasible,
        child: SaathiCard(
          color: selected ? SaathiColors.cyan.withValues(alpha: 0.12) : null,
          onTap: onTap,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(
                selected ? Icons.radio_button_checked : Icons.radio_button_unchecked,
                color: option.feasible ? SaathiColors.cyanDark : SaathiColors.line,
              ),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      spacing: SaathiSpace.s,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        Text(option.label, style: const TextStyle(fontWeight: FontWeight.w700)),
                        if (option.recommended)
                          Text(
                            l10n.recommended,
                            style: const TextStyle(color: SaathiColors.green, fontWeight: FontWeight.w600),
                          ),
                      ],
                    ),
                    if (option.summary != null) Text(option.summary!),
                    if (option.feasible && option.extraCost != null)
                      Text(
                        l10n.extraCost(formatInr(option.extraCost)),
                        style: const TextStyle(color: SaathiColors.muted),
                      ),
                    if (!option.feasible)
                      Text(
                        '${l10n.notPossible}: ${failing.join(' ')}',
                        style: const TextStyle(color: SaathiColors.red),
                      ),
                    TextButton(onPressed: onWhy, child: Text(l10n.whyThis)),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
