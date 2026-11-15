import 'package:flutter/material.dart';

import '../core/format.dart';
import '../theme/tokens.dart';
import 'icons.dart';
import 'primitives.dart';

class LedgerLine {
  const LedgerLine({required this.label, required this.value, this.source, this.covered = false});

  final String label;

  /// Already formatted for display, e.g. "₹1,60,000" or "− ₹1,10,000".
  final String value;

  /// Number of the source this figure comes from (shown as a superscript).
  final int? source;
  final bool covered;
}

/// Ledger (§1, §10): lines, a 2px rule, and the real gap in the display face (amber). Plans are ledgers with
/// numbered sources, never chat bubbles. With [reveal], lines stagger in (120ms) and the total counts up once from
/// [totalAmount] (the server's decimal string); reduced motion shows everything at once. The finished total is
/// always [totalValue].
class Ledger extends StatefulWidget {
  const Ledger({
    super.key,
    required this.lines,
    required this.totalLabel,
    required this.totalValue,
    this.totalAmount,
    this.reveal = false,
  });

  final List<LedgerLine> lines;
  final String totalLabel;
  final String totalValue;
  final String? totalAmount;
  final bool reveal;

  @override
  State<Ledger> createState() => _LedgerState();
}

class _LedgerState extends State<Ledger> with SingleTickerProviderStateMixin {
  late final AnimationController _controller;
  bool _animate = false;

  int get _steps => widget.lines.length + 1;
  Duration get _stagger => SaathiMotion.ledgerStagger * _steps;

  @override
  void initState() {
    super.initState();
    _controller = AnimationController(vsync: this, duration: _stagger + SaathiMotion.countUp);
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _animate = widget.reveal && !SaathiMotion.reduced(context);
    if (_animate && _controller.value == 0 && !_controller.isAnimating) {
      _controller.forward();
    } else if (!_animate) {
      _controller.value = 1;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  double get _staggerShare => _stagger.inMilliseconds / _controller.duration!.inMilliseconds;

  bool _shown(int index) => !_animate || _controller.value >= _staggerShare * (index + 1) / _steps;

  String _total() {
    final amount = widget.totalAmount;
    if (!_animate || amount == null || _controller.value >= 1) return widget.totalValue;
    final target = double.tryParse(amount);
    if (target == null) return widget.totalValue;
    final k = ((_controller.value - _staggerShare) / (1 - _staggerShare)).clamp(0.0, 1.0);
    // Display-only animation towards the server's figure; the finished text is the exact formatted value.
    return formatInr((target * Curves.easeOutCubic.transform(k)).round().toString());
  }

  @override
  Widget build(BuildContext context) {
    final line = SaathiType.of(context, SaathiType.body).copyWith(fontSize: 15, color: SaathiColors.ink);
    return AnimatedBuilder(
      animation: _controller,
      builder: (context, _) => Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          for (final (index, entry) in widget.lines.indexed)
            AnimatedOpacity(
              duration: const Duration(milliseconds: 300),
              opacity: _shown(index) ? 1 : 0,
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 9),
                child: Row(
                  crossAxisAlignment: CrossAxisAlignment.baseline,
                  textBaseline: TextBaseline.alphabetic,
                  children: [
                    Expanded(
                      child: Text.rich(
                        TextSpan(
                          text: entry.label,
                          children: [
                            if (entry.source != null)
                              WidgetSpan(
                                alignment: PlaceholderAlignment.top,
                                child: Padding(
                                  padding: const EdgeInsets.only(left: 3),
                                  child: Text(
                                    '${entry.source}',
                                    style: const TextStyle(
                                      fontFamily: SaathiType.ui,
                                      fontSize: 10.5,
                                      fontWeight: FontWeight.w700,
                                      color: SaathiColors.cyanInk,
                                    ),
                                  ),
                                ),
                              ),
                          ],
                        ),
                        style: line,
                      ),
                    ),
                    Text(
                      entry.value,
                      style: line.copyWith(
                        fontSize: 16,
                        fontWeight: FontWeight.w600,
                        fontFeatures: SaathiType.tabular,
                        color: entry.covered ? SaathiColors.greenInk : SaathiColors.ink,
                      ),
                    ),
                  ],
                ),
              ),
            ),
          AnimatedOpacity(
            duration: const Duration(milliseconds: 300),
            opacity: _shown(widget.lines.length) ? 1 : 0,
            child: Container(
              margin: const EdgeInsets.only(top: 6),
              padding: const EdgeInsets.only(top: 12),
              decoration: const BoxDecoration(
                border: Border(top: BorderSide(color: SaathiColors.ink, width: 2)),
              ),
              child: Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  Expanded(
                    child: Text(widget.totalLabel, style: line.copyWith(fontWeight: FontWeight.w600)),
                  ),
                  Text(_total(), style: SaathiType.amountXL.copyWith(color: SaathiColors.amberInk)),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// SourceNote (§10): the numbered chip under a ledger that says where a figure came from.
class SourceNote extends StatelessWidget {
  const SourceNote({super.key, required this.n, required this.text});

  final int n;
  final String text;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
    decoration: BoxDecoration(color: const Color(0xFFF1F4F8), borderRadius: BorderRadius.circular(8)),
    child: Text.rich(
      TextSpan(
        children: [
          TextSpan(
            text: '$n ',
            style: const TextStyle(fontWeight: FontWeight.w700, color: SaathiColors.cyanInk),
          ),
          TextSpan(text: text),
        ],
      ),
      style: SaathiType.caption.copyWith(fontSize: 11.5, color: SaathiColors.slate),
    ),
  );
}

class SourceNotes extends StatelessWidget {
  const SourceNotes({super.key, required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 10),
    child: Wrap(spacing: 6, runSpacing: 6, children: children),
  );
}

/// OptionCard (§10): one way to pay. [best] gets the green border and wash plus a pill. Commission never decides
/// [best] (AGENTS rule 3): pass the server's recommendation.
class OptionCard extends StatelessWidget {
  const OptionCard({
    super.key,
    required this.title,
    this.summary,
    this.best = false,
    this.bestLabel,
    this.trailing,
    this.onTap,
    this.selected = false,
  });

  final String title;
  final String? summary;
  final bool best;
  final String? bestLabel;
  final Widget? trailing;
  final VoidCallback? onTap;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    final border = selected ? SaathiColors.cyanInk : (best ? SaathiColors.green : SaathiColors.mist);
    return Semantics(
      button: onTap != null,
      selected: selected,
      child: Material(
        color: best ? const Color(0xFFF6FCF8) : SaathiColors.surface,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(SaathiRadius.button),
          side: BorderSide(color: border, width: selected ? 2 : 1.5),
        ),
        child: InkWell(
          onTap: onTap,
          borderRadius: BorderRadius.circular(SaathiRadius.button),
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: kMinTouchTarget),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
              child: Row(
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title,
                          style: SaathiType.of(
                            context,
                            SaathiType.titleM,
                          ).copyWith(fontSize: 15, color: SaathiColors.ink),
                        ),
                        if (summary != null) ...[
                          const SizedBox(height: 2),
                          Text(
                            summary!,
                            style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate),
                          ),
                        ],
                      ],
                    ),
                  ),
                  const SizedBox(width: SaathiSpace.m),
                  if (best && bestLabel != null)
                    StatusPill(bestLabel!, tone: PillTone.green)
                  else if (trailing != null)
                    trailing!
                  else if (onTap != null)
                    const SaathiIcon(SaathiIcons.chevronRight, color: SaathiColors.slate2),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// ClauseExcerpt (§10): a quoted policy clause with the words that matter highlighted.
class ClauseExcerpt extends StatelessWidget {
  const ClauseExcerpt({super.key, required this.text, this.highlight = const []});

  final String text;
  final List<String> highlight;

  List<TextSpan> _spans() {
    final spans = <TextSpan>[];
    var rest = text;
    while (rest.isNotEmpty) {
      int? at;
      String? hit;
      for (final phrase in highlight.where((phrase) => phrase.isNotEmpty)) {
        final index = rest.indexOf(phrase);
        if (index >= 0 && (at == null || index < at)) {
          at = index;
          hit = phrase;
        }
      }
      if (at == null || hit == null) {
        spans.add(TextSpan(text: rest));
        break;
      }
      if (at > 0) spans.add(TextSpan(text: rest.substring(0, at)));
      spans.add(
        TextSpan(
          text: hit,
          style: const TextStyle(backgroundColor: Color(0xFFFCE7B2)),
        ),
      );
      rest = rest.substring(at + hit.length);
    }
    return spans;
  }

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
    decoration: const BoxDecoration(
      color: Color(0xFFFFFBEF),
      border: Border(left: BorderSide(color: SaathiColors.amber, width: 3)),
      borderRadius: BorderRadius.horizontal(right: Radius.circular(10)),
    ),
    child: Text.rich(
      TextSpan(children: _spans()),
      style: SaathiType.of(context, SaathiType.body).copyWith(fontSize: 13.5, color: const Color(0xFF3A3A2E)),
    ),
  );
}
