import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../core/format.dart';
import '../../core/media.dart';
import '../../core/secure_screen.dart';
import '../../ds/ds.dart' show ReadinessRing;
import '../../state/providers.dart';
import '../../state/settings.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../../widgets/voice.dart';
import '../coach/coach_widgets.dart' show ModellingTag;
import '../coach/plan_page.dart' show CompareRow, CompareTable, goalMove;
import '../coach/subscriptions_page.dart' show subscriptionStatus;
import '../goals/goals_page.dart' show goalTypeIcon;
import '../loans/afford_page.dart' show GoalImpactLine, VerdictBanner, scenarioTitle;
import '../loans/loan_widgets.dart' show CompactQuote, LoanDisclaimer, loanCategoryLabel, moneyRange;
import 'assistant_routes.dart';

/// Saathi chat (M9, docs/V1_TO_V2_PARITY.md §7): any money worry in, a reply with its sources and the screen that
/// helps. Money SOS on Home opens this.
class AssistantPage extends ConsumerStatefulWidget {
  const AssistantPage({super.key, this.conversationId, this.recording});

  /// Reopen this conversation.
  final String? conversationId;

  /// Recorded by holding Money SOS on Home: transcribed into the message box for the user to check.
  final List<int>? recording;

  @override
  ConsumerState<AssistantPage> createState() => _AssistantPageState();
}

class _AssistantPageState extends ConsumerState<AssistantPage> {
  /// The speech service's limit for one clip (Sarvam's REST speech to text).
  static const maxRecording = Duration(seconds: 30);

  final _text = TextEditingController();
  final _scroll = ScrollController();
  final _messages = <ChatMessage>[];
  String? _conversationId;
  bool _loading = false;
  Object? _loadError;

  /// The message on its way to the server, kept on screen (and for Try again) until it is saved.
  String? _pending;
  bool _failed = false;
  bool _listening = false;
  bool _transcribing = false;
  bool _transcribed = false;
  Timer? _autoStop;
  late final AudioPlayback _playback;

  bool get _sending => _pending != null && !_failed;

  @override
  void initState() {
    super.initState();
    _playback = ref.read(audioPlaybackProvider);
    _conversationId = widget.conversationId;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (widget.conversationId != null) {
        _load(widget.conversationId!);
      } else if (widget.recording != null) {
        _transcribe(widget.recording!);
      }
    });
  }

  @override
  void dispose() {
    _autoStop?.cancel();
    if (_listening) unawaited(ref.read(voiceRecorderProvider).cancel());
    unawaited(_playback.stop());
    _text.dispose();
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _load(String id) async {
    setState(() {
      _loading = true;
      _loadError = null;
      _conversationId = id;
    });
    try {
      final detail = await ref.read(apiProvider).conversation(id);
      if (!mounted) return;
      setState(() {
        _messages
          ..clear()
          ..addAll(detail.messages);
        _pending = null;
        _failed = false;
      });
      _scrollToNewest();
    } on ApiException catch (error) {
      if (mounted) setState(() => _loadError = error);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _startNew() => setState(() {
    _conversationId = null;
    _messages.clear();
    _pending = null;
    _failed = false;
    _loadError = null;
    _transcribed = false;
    _text.clear();
  });

  /// Sends [quick] (a starter, a quick reply or a retry) or what is typed in the box.
  Future<void> _send([String? quick]) async {
    final message = (quick ?? _text.text).trim();
    if (message.isEmpty || _sending || _listening || _transcribing) return;
    if (quick == null) _text.clear();
    setState(() {
      _pending = message;
      _failed = false;
      _transcribed = false;
    });
    _scrollToNewest();
    try {
      final result = await ref.read(apiProvider).sendMessage(message, conversationId: _conversationId);
      if (!mounted) return;
      setState(() {
        _conversationId = result.conversation.id;
        _messages.addAll([result.user, result.reply]);
        _pending = null;
      });
      ref.invalidate(conversationsProvider);
      _scrollToNewest();
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _failed = true);
      showMessage(context, messageFor(context, error));
    }
  }

  void _scrollToNewest() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      if (SaathiMotion.reduced(context)) {
        _scroll.jumpTo(0);
      } else {
        _scroll.animateTo(0, duration: const Duration(milliseconds: 250), curve: SaathiMotion.rise);
      }
    });
  }

  // --- voice: the same flow as the SOS screen ---

  Future<void> _startListening() async {
    if (!await ensureVoiceConsent(context, ref) || !mounted) return;
    final started = await ref.read(voiceRecorderProvider).start();
    if (!mounted) return;
    if (!started) {
      showMessage(context, context.l10n.micDenied);
      return;
    }
    setState(() => _listening = true);
    _autoStop = Timer(maxRecording, _stopListening);
  }

  Future<void> _stopListening() async {
    _autoStop?.cancel();
    if (!_listening) return;
    setState(() => _listening = false);
    final audio = await ref.read(voiceRecorderProvider).stop();
    if (audio != null) await _transcribe(audio);
  }

  Future<void> _transcribe(List<int> audio) async {
    if (!await ensureVoiceConsent(context, ref) || !mounted) return;
    setState(() => _transcribing = true);
    try {
      final transcript = await ref
          .read(apiProvider)
          .transcribe(audio, languageHint: ref.read(settingsProvider).locale, consent: true);
      _text.text = transcript.text;
      _transcribed = true;
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _transcribing = false);
    }
  }

  // --- navigation ---

  void _open(AssistantTarget target) =>
      target.push ? unawaited(context.push(target.location)) : context.go(target.location);

  Future<void> _openHistory() async {
    final id = await showModalBottomSheet<String>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => _HistorySheet(
        currentId: _conversationId,
        onDeleted: (id) {
          if (id == _conversationId) _startNew();
        },
      ),
    );
    if (id != null && mounted) await _load(id);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final started = _messages.isNotEmpty || _pending != null;
    return SecureScreen(
      child: Scaffold(
        appBar: AppBar(
          title: Text(l10n.chatTitle),
          actions: [
            if (started)
              IconButton(
                tooltip: l10n.chatNewConversation,
                icon: const Icon(Icons.add_comment_outlined),
                onPressed: _sending ? null : _startNew,
              ),
            IconButton(
              tooltip: l10n.chatHistory,
              icon: const Icon(Icons.history),
              onPressed: _sending ? null : _openHistory,
            ),
          ],
        ),
        body: SafeArea(
          child: Column(
            children: [
              Expanded(child: _body(context)),
              _composer(context),
            ],
          ),
        ),
      ),
    );
  }

  Widget _body(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_loadError != null) {
      return Center(
        child: ErrorPanel(message: messageFor(context, _loadError!), onRetry: () => _load(_conversationId!)),
      );
    }
    if (_messages.isEmpty && _pending == null) return _EmptyState(onStarter: _send);

    final lastReply = _messages.lastIndexWhere((message) => !message.fromUser);
    final items = <Widget>[
      for (var i = 0; i < _messages.length; i++)
        _messages[i].fromUser
            ? _Bubble(text: _messages[i].text, fromUser: true)
            : _SaathiMessage(
                message: _messages[i],
                showReplies: i == lastReply && _pending == null,
                onReply: _send,
                onOpen: _open,
              ),
      if (_pending != null) ...[
        _Bubble(text: _pending!, fromUser: true, faded: !_failed),
        if (_failed) _NotSent(onRetry: () => _send(_pending)),
      ],
      if (_sending) const _Typing(),
    ];
    return ListView(
      controller: _scroll,
      reverse: true,
      padding: const EdgeInsets.all(SaathiSpace.l),
      children: [
        for (final item in items.reversed)
          Padding(
            padding: const EdgeInsets.only(bottom: SaathiSpace.m),
            child: item,
          ),
      ],
    );
  }

  Widget _composer(BuildContext context) {
    final l10n = context.l10n;
    final busy = _sending || _transcribing;
    return DecoratedBox(
      decoration: const BoxDecoration(
        color: SaathiColors.white,
        border: Border(top: BorderSide(color: SaathiColors.line)),
      ),
      child: Padding(
        padding: const EdgeInsets.fromLTRB(SaathiSpace.s, SaathiSpace.s, SaathiSpace.s, SaathiSpace.s),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (_listening || _transcribing) ...[
              const LinearProgressIndicator(),
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.s, vertical: SaathiSpace.xs),
                child: Text(
                  _listening ? l10n.listening : l10n.transcribing,
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
              ),
            ],
            if (_transcribed)
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.s, vertical: SaathiSpace.xs),
                child: Text(l10n.chatTranscriptCheck, style: const TextStyle(color: SaathiColors.muted)),
              ),
            Row(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Semantics(
                  label: _listening ? l10n.chatMicStop : l10n.chatMicStart,
                  child: IconButton(
                    onPressed: _listening ? _stopListening : (busy ? null : _startListening),
                    icon: Icon(_listening ? Icons.stop_circle : Icons.mic),
                    color: _listening ? SaathiColors.red : SaathiColors.cyanDark,
                  ),
                ),
                Expanded(
                  child: TextField(
                    controller: _text,
                    enabled: !_transcribing,
                    minLines: 1,
                    maxLines: 4,
                    maxLength: 2000,
                    textInputAction: TextInputAction.send,
                    onSubmitted: (_) => _send(),
                    decoration: InputDecoration(hintText: l10n.chatHint, counterText: ''),
                  ),
                ),
                const SizedBox(width: SaathiSpace.xs),
                IconButton.filled(
                  tooltip: l10n.chatSend,
                  onPressed: busy || _listening ? null : () => _send(),
                  icon: const Icon(Icons.send),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState({required this.onStarter});

  final ValueChanged<String> onStarter;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final starters = [l10n.chatStarterCar, l10n.chatStarterSalary, l10n.chatStarterHospital, l10n.chatStarterScam];
    return ListView(
      padding: const EdgeInsets.all(SaathiSpace.side),
      children: [
        const SizedBox(height: SaathiSpace.xl),
        const Icon(Icons.forum_outlined, size: 48, color: SaathiColors.cyanDark),
        const SizedBox(height: SaathiSpace.m),
        Semantics(
          header: true,
          child: Text(
            l10n.chatEmptyTitle,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
          ),
        ),
        const SizedBox(height: SaathiSpace.s),
        Text(
          l10n.chatEmptyBody,
          textAlign: TextAlign.center,
          style: const TextStyle(color: SaathiColors.muted),
        ),
        const SizedBox(height: SaathiSpace.xl),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: SaathiSpace.s,
          runSpacing: SaathiSpace.s,
          children: [
            for (final starter in starters) ActionChip(label: Text(starter), onPressed: () => onStarter(starter)),
          ],
        ),
      ],
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.text, required this.fromUser, this.faded = false});

  final String text;
  final bool fromUser;
  final bool faded;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    const corner = Radius.circular(SaathiRadius.card);
    const tail = Radius.circular(SaathiSpace.xs);
    return Align(
      alignment: fromUser ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(maxWidth: MediaQuery.sizeOf(context).width * 0.82),
        child: Semantics(
          label: fromUser ? l10n.chatYouSaid(text) : l10n.chatSaathiSaid(text),
          excludeSemantics: true,
          child: Opacity(
            opacity: faded ? 0.7 : 1,
            child: DecoratedBox(
              decoration: BoxDecoration(
                color: fromUser ? SaathiColors.navy : SaathiColors.card,
                borderRadius: BorderRadius.only(
                  topLeft: corner,
                  topRight: corner,
                  bottomLeft: fromUser ? corner : tail,
                  bottomRight: fromUser ? tail : corner,
                ),
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.l, vertical: SaathiSpace.m),
                child: Text(text, style: TextStyle(color: fromUser ? SaathiColors.white : SaathiColors.navy)),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Saathi's reply: the text, its card, where its numbers come from, and what to do next.
class _SaathiMessage extends StatelessWidget {
  const _SaathiMessage({required this.message, required this.showReplies, required this.onReply, required this.onOpen});

  final ChatMessage message;
  final bool showReplies;
  final ValueChanged<String> onReply;
  final ValueChanged<AssistantTarget> onOpen;

  @override
  Widget build(BuildContext context) {
    final opens = [
      for (final action in message.actions)
        if (targetFor(action) case final target?) (action, target),
    ];
    final replies = message.actions.where((action) => action.isReply).toList();
    final readiness = message.card?.readiness;
    final cashflow = message.card?.cashflow;
    final goalDraft = message.card?.goalDraft;
    final afford = message.card?.afford;
    final loanCompare = message.card?.loanCompare;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _Bubble(text: message.text, fromUser: false),
        ListenButton(text: message.text),
        if (readiness != null) ...[const SizedBox(height: SaathiSpace.s), _ReadinessCardView(card: readiness)],
        if (cashflow != null) ...[const SizedBox(height: SaathiSpace.s), _CashflowCardView(card: cashflow)],
        if (goalDraft != null) ...[const SizedBox(height: SaathiSpace.s), _GoalDraftCardView(draft: goalDraft)],
        if (afford != null) ...[const SizedBox(height: SaathiSpace.s), _AffordCardView(card: afford)],
        if (loanCompare != null) ...[const SizedBox(height: SaathiSpace.s), _LoanCompareCardView(card: loanCompare)],
        if (message.card?.subscriptions case final register?) ...[
          const SizedBox(height: SaathiSpace.s),
          _SubscriptionsCardView(register: register),
        ],
        if (message.card?.scenario case final scenario?) ...[
          const SizedBox(height: SaathiSpace.s),
          _ScenarioCardView(card: scenario),
        ],
        if (message.card case final card? when _moneyCards.contains(card.type)) ...[
          const SizedBox(height: SaathiSpace.s),
          _MoneyPictureCardView(card: card),
        ],
        // The scenario card shows its own disclosure.
        if (message.card?.scenario == null)
          if (message.disclosure[context.localeName] ?? message.disclosure['en'] case final disclosure?)
            Padding(
              padding: const EdgeInsets.only(top: SaathiSpace.xs),
              child: Text(
                disclosure,
                style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted),
              ),
            ),
        if (message.facts.isNotEmpty) _Sources(facts: message.facts),
        for (final (action, target) in opens)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.s),
            child: target.location.startsWith('/sos') || target.location == '/scam-sos'
                ? FilledButton.icon(
                    style: FilledButton.styleFrom(backgroundColor: SaathiColors.red),
                    onPressed: () => onOpen(target),
                    icon: const Icon(Icons.sos),
                    label: Text(action.label),
                  )
                : OutlinedButton.icon(
                    onPressed: () => onOpen(target),
                    icon: const Icon(Icons.arrow_forward),
                    label: Text(action.label),
                  ),
          ),
        if (showReplies && replies.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: SaathiSpace.s),
            child: Wrap(
              spacing: SaathiSpace.s,
              runSpacing: SaathiSpace.s,
              children: [
                for (final reply in replies)
                  ActionChip(label: Text(reply.label), onPressed: () => onReply(reply.replyText)),
              ],
            ),
          ),
      ],
    );
  }
}

/// Collapsed "Where these numbers come from": each figure with its source and when it was seen (AGENTS rule 2).
class _Sources extends StatelessWidget {
  const _Sources({required this.facts});

  final List<ChatFact> facts;

  @override
  Widget build(BuildContext context) {
    final locale = context.localeName;
    return ExpansionTile(
      tilePadding: EdgeInsets.zero,
      childrenPadding: EdgeInsets.zero,
      shape: const Border(),
      collapsedShape: const Border(),
      leading: const Icon(Icons.info_outline, size: 18, color: SaathiColors.muted),
      title: Text(
        context.l10n.evidenceTitle,
        style: const TextStyle(color: SaathiColors.cyanDark, fontWeight: FontWeight.w600),
      ),
      children: [
        EvidenceList(
          rows: [
            for (final fact in facts)
              EvidenceRow(label: fact.label, value: chatFactValue(fact, locale), evidence: fact.evidence),
          ],
        ),
      ],
    );
  }
}

final _isoDay = RegExp(r'^\d{4}-\d{2}-\d{2}$');
final _isoMonth = RegExp(r'^\d{4}-\d{2}$');
final _decimal = RegExp(r'^-?\d+(\.\d+)?$');

/// Facts whose digits are not rupees.
const _notAmounts = {'helpline'};

/// How a fact's value reads: amounts in rupees, published rates (% a year) and EMI-to-income ratios as percentages,
/// ISO dates and months in the user's language, anything else as sent.
String chatFactValue(ChatFact fact, String locale) {
  final value = fact.value;
  if (value is! String) return '$value';
  if (_isoDay.hasMatch(value)) return formatDay(value, locale);
  if (_isoMonth.hasMatch(value)) return formatMonth(value, locale);
  if (_decimal.hasMatch(value) && fact.key.endsWith('emi_to_income')) return formatRatioPct(value);
  if (_decimal.hasMatch(value) && (fact.key.endsWith('rate_min') || fact.key.endsWith('rate_max'))) return '$value%';
  if (_decimal.hasMatch(value) && !_notAmounts.contains(fact.key)) return formatInr(value);
  return value;
}

class _ReadinessCardView extends StatelessWidget {
  const _ReadinessCardView({required this.card});

  final ReadinessChatCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final color = card.score >= 75
        ? SaathiColors.green
        : card.score >= 50
        ? SaathiColors.amber
        : SaathiColors.red;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(l10n.readinessTitle, style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: SaathiSpace.m),
          Row(
            children: [
              ReadinessRing(score: card.score, semanticLabel: l10n.readinessScore(card.score), size: 72, color: color),
              const SizedBox(width: SaathiSpace.l),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(l10n.topFixes, style: const TextStyle(fontWeight: FontWeight.w600)),
                    for (final fix in card.fixes)
                      Padding(
                        padding: const EdgeInsets.only(top: SaathiSpace.xs),
                        child: Text('• ${_capitalise(fix.text)} (${l10n.fixGain(_points(fix.estimatedGain))})'),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }

  static String _capitalise(String text) => text.isEmpty ? text : text[0].toUpperCase() + text.substring(1);

  /// "12.00" -> "12": the gain is a display value from the server, trimmed of trailing zeros.
  static String _points(String gain) => gain.contains('.') ? gain.replaceFirst(RegExp(r'\.?0+$'), '') : gain;
}

class _CashflowCardView extends StatelessWidget {
  const _CashflowCardView({required this.card});

  final CashflowCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final muted = Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted);
    String day(String? iso) => iso == null || iso.isEmpty ? '—' : formatDay(iso, locale);
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(l10n.chatCashflowTitle, style: Theme.of(context).textTheme.titleMedium),
          if (card.accountLabel case final account?) Text([account, ?card.maskedNumber].join(' · '), style: muted),
          const SizedBox(height: SaathiSpace.s),
          _CardLine(label: l10n.chatBalanceOn(day(card.asOf)), value: formatInr(card.balance)),
          _CardLine(
            label: l10n.chatLowestOn(day(card.lowestDate)),
            value: formatInr(card.lowestBalance),
            color: card.lowestBalance.startsWith('-') ? SaathiColors.red : null,
          ),
          if (card.nextEmiAmount != null)
            _CardLine(label: l10n.chatNextEmiOn(day(card.nextEmiDate)), value: formatInr(card.nextEmiAmount)),
          if (card.shortfallAmount != null)
            _CardLine(
              label: l10n.chatShortfallOn(day(card.shortfallDate)),
              value: formatInr(card.shortfallAmount),
              color: SaathiColors.red,
            ),
          if (card.days.length > 1) ...[
            const SizedBox(height: SaathiSpace.m),
            _Sparkline(days: card.days, label: l10n.chatBalanceTrend(card.days.length)),
          ],
          const SizedBox(height: SaathiSpace.s),
          Text(l10n.evidenceSource(card.source), style: muted),
        ],
      ),
    );
  }
}

/// The goal Saathi drafted from the message, with the server's monthly need as sent. Its sources are the message's
/// facts, listed under the card.
class _GoalDraftCardView extends StatelessWidget {
  const _GoalDraftCardView({required this.draft});

  final GoalDraft draft;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final targetDate = draft.targetDate;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(goalTypeIcon(draft.type), color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(l10n.goalsDraftTitle, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          if (draft.name case final name?) ...[
            const SizedBox(height: SaathiSpace.xs),
            Text(name, style: const TextStyle(fontWeight: FontWeight.w700)),
          ],
          const SizedBox(height: SaathiSpace.s),
          if (draft.targetAmount case final target?) _CardLine(label: l10n.goalsTarget, value: formatInr(target)),
          if (targetDate != null && targetDate.length >= 7)
            _CardLine(label: l10n.goalsTargetMonth, value: formatMonth(targetDate.substring(0, 7), locale)),
          if (draft.currentSavings case final saved?) _CardLine(label: l10n.goalsSavedSoFar, value: formatInr(saved)),
          if (draft.requiredMonthly case final monthly?)
            _CardLine(label: l10n.goalsRequiredMonthly, value: formatInr(monthly)),
        ],
      ),
    );
  }
}

/// "Can I afford it?" in chat: the server's verdict, its recommended plan and the top lenders, in the server's order.
/// The figures' sources are the message's facts, listed under the card.
class _AffordCardView extends StatelessWidget {
  const _AffordCardView({required this.card});

  final AffordCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final recommended = card.recommended;
    final impact = card.goalImpact;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.fact_check_outlined, color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(l10n.affordTitle, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          _CardLine(label: card.item, value: formatInr(card.price)),
          const SizedBox(height: SaathiSpace.s),
          VerdictBanner(verdict: card.verdict, recommended: recommended, dataSource: card.dataSource),
          if (recommended != null) ...[
            const SizedBox(height: SaathiSpace.s),
            Text(
              '${l10n.affordRecommended}: ${scenarioTitle(l10n, recommended)}',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            if (recommended.emiMin != null || recommended.emiMax != null)
              _CardLine(label: l10n.loansEmi, value: moneyRange(l10n, recommended.emiMin, recommended.emiMax)),
            if (recommended.waitMonths case final months?) _CardLine(label: l10n.affordWaitMonths, value: '$months'),
          ],
          if (impact != null) ...[const SizedBox(height: SaathiSpace.s), GoalImpactLine(impact: impact)],
          if (card.quotes.isNotEmpty) ...[
            const SizedBox(height: SaathiSpace.m),
            Text(l10n.loansTopLenders, style: const TextStyle(fontWeight: FontWeight.w700)),
            for (final quote in card.quotes) CompactQuote(quote: quote),
          ],
          const SizedBox(height: SaathiSpace.m),
          LoanDisclaimer(card.disclaimer),
        ],
      ),
    );
  }
}

/// The cheapest lenders at their highest published rates for the loan asked about, in the server's order.
class _LoanCompareCardView extends StatelessWidget {
  const _LoanCompareCardView({required this.card});

  final LoanCompareCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final months = card.tenureMonths;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.account_balance_outlined, color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(l10n.loansTitle, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          Text(
            [
              loanCategoryLabel(l10n, card.category),
              months == null ? formatInr(card.amount) : l10n.loansResultsFor(formatInr(card.amount), months),
            ].join(' · '),
            style: const TextStyle(color: SaathiColors.muted),
          ),
          for (final quote in card.quotes.take(3)) CompactQuote(quote: quote),
          const SizedBox(height: SaathiSpace.m),
          LoanDisclaimer(card.disclaimer),
        ],
      ),
    );
  }
}

/// The subscription register in brief: the server's monthly and yearly totals and the first few subscriptions with
/// their status. The reply's open button leads to the full list; the figures' sources are the message's facts.
class _SubscriptionsCardView extends StatelessWidget {
  const _SubscriptionsCardView({required this.register});

  final SubscriptionRegister register;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.subscriptions_outlined, color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(l10n.coachSubsTitle, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          if (register.monthly case final monthly?) _CardLine(label: l10n.coachSubsMonthly, value: formatInr(monthly)),
          if (register.yearly case final yearly?) _CardLine(label: l10n.coachSubsYearly, value: formatInr(yearly)),
          const Divider(),
          for (final sub in register.subscriptions.take(4))
            _CardLine(label: '${sub.merchant} · ${subscriptionStatus(l10n, sub).$1}', value: formatInr(sub.amount)),
        ],
      ),
    );
  }
}

/// A what-if in brief (Coach C7): the change modelled, money left in the month it starts, and each goal's finish date
/// without and with it. Labelled modelling, not advice; the open button leads to the planner with the change filled
/// in, and the figures' sources are the message's facts.
class _ScenarioCardView extends StatelessWidget {
  const _ScenarioCardView({required this.card});

  final ScenarioChatCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final summary = card.summary;
    final month = summary.changeMonth ?? summary.firstMonth;
    final disclosure = card.disclosure[locale] ?? card.disclosure['en'];
    String day(String? iso) => iso == null ? l10n.coachPlanNotReached : formatDay(iso, locale);
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.tune, color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(l10n.coachPlanTitle, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          const SizedBox(height: SaathiSpace.xs),
          const Align(alignment: AlignmentDirectional.centerStart, child: ModellingTag()),
          const Divider(),
          CompareTable(
            rows: [
              if (month != null)
                CompareRow(
                  l10n.coachPlanFreeCash(formatMonth(month, locale)),
                  formatInr(summary.freeCashChangeMonth.baseline),
                  formatInr(summary.freeCashChangeMonth.scenario),
                ),
              for (final goal in card.goals)
                CompareRow(goal.name, day(goal.baselineCompletion), day(goal.scenarioCompletion)),
            ],
          ),
          for (final goal in card.goals) _CardLine(label: goal.name, value: goalMove(context, goal.deltaMonths)),
          if (disclosure != null)
            Text(disclosure, style: Theme.of(context).textTheme.bodySmall?.copyWith(color: SaathiColors.muted)),
        ],
      ),
    );
  }
}

const _moneyCards = {'insights', 'net_worth', 'credit', 'what_if'};

/// Spending, net worth, credit or what-if in brief: a title and the server's key figures. The reply's open button
/// leads to the full Insights tab; the figures' sources are the message's facts.
class _MoneyPictureCardView extends StatelessWidget {
  const _MoneyPictureCardView({required this.card});

  final ChatCard card;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locale = context.localeName;
    final (title, lines) = switch (card) {
      ChatCard(insights: final report?) => (
        '${l10n.insightsTabSpending} · ${report.monthLabel}',
        [
          _CardLine(label: l10n.insightsIncome, value: formatInr(report.income)),
          _CardLine(label: l10n.insightsSpent, value: formatInr(report.spending)),
          _CardLine(label: l10n.insightsSaved, value: formatInr(report.savings)),
          if (report.health case final health?)
            _CardLine(label: l10n.insightsHealth, value: l10n.insightsOutOf('${health.score}', '${health.max}')),
        ],
      ),
      ChatCard(netWorth: final worth?) => (
        l10n.insightsTabNetWorth,
        [
          _CardLine(label: l10n.insightsAssets, value: formatInr(worth.totalAssets)),
          if (worth.totalLiabilities case final owed?)
            _CardLine(label: l10n.insightsLiabilities, value: formatInr(owed)),
          if (worth.netWorth case final net?) _CardLine(label: l10n.insightsNetWorth, value: formatInr(net)),
        ],
      ),
      ChatCard(credit: final credit?) => (
        l10n.insightsCreditEstimate,
        [_CardLine(label: credit.bandLabel ?? '', value: '${credit.score ?? '—'}')],
      ),
      ChatCard(whatIf: final whatIf?) => (
        l10n.insightsWhatIfDelay(whatIf.salaryDelayDays),
        [
          if (whatIf.shortfall case final shortfall?)
            _CardLine(label: l10n.insightsWhatIfShortfall, value: formatInr(shortfall.amount), color: SaathiColors.red),
          if (whatIf.payday case final payday?)
            _CardLine(label: l10n.insightsWhatIfPayday, value: formatDay(payday, locale)),
          if (whatIf.cheapestPlan case final plan?) Text(plan.summary),
        ],
      ),
      _ => ('', const <Widget>[]),
    };
    return SaathiCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            children: [
              const Icon(Icons.insights_outlined, color: SaathiColors.cyanDark),
              const SizedBox(width: SaathiSpace.s),
              Expanded(child: Text(title, style: Theme.of(context).textTheme.titleMedium)),
            ],
          ),
          ...lines,
        ],
      ),
    );
  }
}

class _CardLine extends StatelessWidget {
  const _CardLine({required this.label, required this.value, this.color});

  final String label;
  final String value;
  final Color? color;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Padding(
      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.xs),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(child: Text(label)),
          const SizedBox(width: SaathiSpace.s),
          Text(
            value,
            style: TextStyle(fontWeight: FontWeight.w700, color: color, fontFeatures: SaathiType.tabular),
          ),
        ],
      ),
    ),
  );
}

/// The projected daily balances as a line. Drawing only: the figures shown come from the server as they are.
class _Sparkline extends StatelessWidget {
  const _Sparkline({required this.days, required this.label});

  final List<CashflowDay> days;
  final String label;

  @override
  Widget build(BuildContext context) => Semantics(
    label: label,
    excludeSemantics: true,
    child: SizedBox(
      height: 40,
      width: double.infinity,
      child: CustomPaint(painter: _SparklinePainter([for (final day in days) double.tryParse(day.balance) ?? 0])),
    ),
  );
}

class _SparklinePainter extends CustomPainter {
  _SparklinePainter(this.points);

  final List<double> points;

  @override
  void paint(Canvas canvas, Size size) {
    if (points.length < 2) return;
    final low = points.reduce((a, b) => a < b ? a : b);
    final high = points.reduce((a, b) => a > b ? a : b);
    final span = high == low ? 1.0 : high - low;
    Offset at(int i) =>
        Offset(size.width * i / (points.length - 1), size.height - (points[i] - low) / span * size.height);
    if (low < 0 && high > 0) {
      final zero = size.height - (0 - low) / span * size.height;
      canvas.drawLine(Offset(0, zero), Offset(size.width, zero), Paint()..color = SaathiColors.line);
    }
    final path = Path()..moveTo(at(0).dx, at(0).dy);
    for (var i = 1; i < points.length; i++) {
      path.lineTo(at(i).dx, at(i).dy);
    }
    canvas.drawPath(
      path,
      Paint()
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..color = SaathiColors.cyanDark,
    );
    canvas.drawCircle(at(points.indexOf(low)), 3.5, Paint()..color = SaathiColors.red);
  }

  @override
  bool shouldRepaint(_SparklinePainter oldDelegate) => oldDelegate.points != points;
}

class _Typing extends StatelessWidget {
  const _Typing();

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Align(
      alignment: Alignment.centerLeft,
      child: Semantics(
        liveRegion: true,
        label: l10n.chatTyping,
        excludeSemantics: true,
        child: DecoratedBox(
          decoration: BoxDecoration(color: SaathiColors.card, borderRadius: BorderRadius.circular(SaathiRadius.card)),
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.l, vertical: SaathiSpace.m),
            child: Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const SizedBox.square(dimension: 14, child: CircularProgressIndicator(strokeWidth: 2)),
                const SizedBox(width: SaathiSpace.s),
                Flexible(
                  child: Text(l10n.chatTyping, style: const TextStyle(color: SaathiColors.muted)),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _NotSent extends StatelessWidget {
  const _NotSent({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Wrap(
      alignment: WrapAlignment.end,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: SaathiSpace.s,
      children: [
        const Icon(Icons.error_outline, size: 18, color: SaathiColors.red),
        Text(l10n.chatNotSent, style: const TextStyle(color: SaathiColors.red)),
        TextButton(onPressed: onRetry, child: Text(l10n.retry)),
      ],
    );
  }
}

/// The user's conversations, newest first: tap to reopen; long-press (or the menu button) to rename or delete.
class _HistorySheet extends ConsumerWidget {
  const _HistorySheet({required this.currentId, required this.onDeleted});

  final String? currentId;
  final ValueChanged<String> onDeleted;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    return SafeArea(
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.6,
        maxChildSize: 0.95,
        builder: (context, controller) => ListView(
          controller: controller,
          padding: const EdgeInsets.fromLTRB(SaathiSpace.l, 0, SaathiSpace.l, SaathiSpace.xl),
          children: [
            Semantics(header: true, child: Text(l10n.chatHistory, style: Theme.of(context).textTheme.titleLarge)),
            const SizedBox(height: SaathiSpace.s),
            AsyncView<List<ConversationSummary>>(
              value: ref.watch(conversationsProvider),
              onRetry: () => ref.invalidate(conversationsProvider),
              builder: (conversations) => conversations.isEmpty
                  ? Padding(
                      padding: const EdgeInsets.symmetric(vertical: SaathiSpace.l),
                      child: Text(l10n.chatNoConversations),
                    )
                  : Column(
                      children: [
                        for (final conversation in conversations)
                          _ConversationTile(
                            conversation: conversation,
                            selected: conversation.id == currentId,
                            onOptions: () => _options(context, ref, conversation),
                          ),
                      ],
                    ),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _options(BuildContext context, WidgetRef ref, ConversationSummary conversation) async {
    final l10n = context.l10n;
    final choice = await showModalBottomSheet<String>(
      context: context,
      builder: (context) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.edit_outlined),
              title: Text(l10n.chatRename),
              onTap: () => Navigator.of(context).pop('rename'),
            ),
            ListTile(
              leading: const Icon(Icons.delete_outline, color: SaathiColors.red),
              title: Text(l10n.chatDelete, style: const TextStyle(color: SaathiColors.red)),
              onTap: () => Navigator.of(context).pop('delete'),
            ),
          ],
        ),
      ),
    );
    if (!context.mounted) return;
    final api = ref.read(apiProvider);
    try {
      if (choice == 'rename') {
        final title = await promptForText(
          context,
          title: l10n.chatRenameTitle,
          confirmLabel: l10n.chatSave,
          maxLength: 60,
          initialValue: conversation.title,
        );
        if (title == null || title.isEmpty || title == conversation.title) return;
        await api.renameConversation(conversation.id, title);
        ref.invalidate(conversationsProvider);
      } else if (choice == 'delete') {
        final confirmed = await confirmDialog(context, message: l10n.chatDeleteConfirm, confirmLabel: l10n.chatDelete);
        if (!confirmed) return;
        await api.deleteConversation(conversation.id);
        ref.invalidate(conversationsProvider);
        onDeleted(conversation.id);
      }
    } on ApiException catch (error) {
      if (context.mounted) showMessage(context, messageFor(context, error));
    }
  }
}

class _ConversationTile extends StatelessWidget {
  const _ConversationTile({required this.conversation, required this.selected, required this.onOptions});

  final ConversationSummary conversation;
  final bool selected;
  final VoidCallback onOptions;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final updated = conversation.updatedAt;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      selected: selected,
      title: Text(
        conversation.title,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: const TextStyle(fontWeight: FontWeight.w600),
      ),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (conversation.lastMessage case final last?) Text(last, maxLines: 2, overflow: TextOverflow.ellipsis),
          if (updated != null)
            Text(
              l10n.chatUpdated(formatDate(updated, context.localeName)),
              style: const TextStyle(color: SaathiColors.muted),
            ),
        ],
      ),
      trailing: IconButton(
        tooltip: l10n.chatOptionsFor(conversation.title),
        icon: const Icon(Icons.more_vert),
        onPressed: onOptions,
      ),
      onTap: () => Navigator.of(context).pop(conversation.id),
      onLongPress: onOptions,
    );
  }
}
