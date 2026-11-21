import 'package:flutter/material.dart';

import '../../theme/tokens.dart';

/// A label with a server figure on the right, as on the Insights cards.
class CoachLine extends StatelessWidget {
  const CoachLine(this.label, this.value, {super.key});

  final String label;
  final String value;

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
            style: const TextStyle(fontWeight: FontWeight.w700, fontFeatures: SaathiType.tabular),
          ),
        ],
      ),
    ),
  );
}

/// A small coloured tag: a transaction's category, or how it got it.
class CoachTag extends StatelessWidget {
  const CoachTag(
    this.text, {
    super.key,
    this.icon,
    this.color = SaathiColors.cyanWash,
    this.ink = SaathiColors.cyanInk,
  });

  final String text;
  final IconData? icon;
  final Color color;
  final Color ink;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.s, vertical: 2),
    decoration: BoxDecoration(color: color, borderRadius: BorderRadius.circular(SaathiRadius.chip)),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (icon != null) ...[Icon(icon, size: 14, color: ink), const SizedBox(width: SaathiSpace.xs)],
        Flexible(
          child: Text(
            text,
            style: TextStyle(color: ink, fontSize: 12, fontWeight: FontWeight.w600),
          ),
        ),
      ],
    ),
  );
}
