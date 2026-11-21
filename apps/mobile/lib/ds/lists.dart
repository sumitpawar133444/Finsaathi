import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme/tokens.dart';
import 'icons.dart';
import 'primitives.dart';

/// AlertRow (§10): tinted glyph, title, one line of detail and a chevron.
class AlertRow extends StatelessWidget {
  const AlertRow({
    super.key,
    required this.icon,
    required this.title,
    this.detail,
    this.tone = TileTone.amber,
    this.onTap,
    this.trailing,
  });

  final String icon;
  final String title;
  final String? detail;
  final TileTone tone;
  final VoidCallback? onTap;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) {
    return Panel(
      onTap: onTap,
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
      child: Row(
        children: [
          IconTile(tone: tone, child: SaathiIcon(icon)),
          const SizedBox(width: SaathiSpace.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 14.5, color: SaathiColors.ink),
                ),
                if (detail != null) ...[
                  const SizedBox(height: 2),
                  Text(
                    detail!,
                    style: SaathiType.of(
                      context,
                      SaathiType.label,
                    ).copyWith(color: SaathiColors.slate, fontFeatures: SaathiType.tabular),
                  ),
                ],
              ],
            ),
          ),
          trailing ??
              (onTap != null
                  ? const SaathiIcon(SaathiIcons.chevronRight, color: SaathiColors.slate2)
                  : const SizedBox.shrink()),
        ],
      ),
    );
  }
}

/// ReadinessRing (§10): amber arc on a light track with the score in the display face. A null [score] is the
/// first-run "—".
class ReadinessRing extends StatelessWidget {
  const ReadinessRing({
    super.key,
    required this.score,
    required this.semanticLabel,
    this.size = 88,
    this.color = SaathiColors.amber,
  });

  final int? score;
  final String semanticLabel;
  final double size;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: semanticLabel,
      excludeSemantics: true,
      child: SizedBox(
        width: size,
        height: size,
        child: CustomPaint(
          painter: _RingPainter(score: score, color: color, stroke: size >= 110 ? 8 * size / 88 : 9 * size / 88),
          child: Center(
            child: Text(
              score == null ? '—' : '${score!.clamp(0, 100)}',
              style: SaathiType.amountXL.copyWith(
                fontSize: size * 0.34,
                color: score == null ? SaathiColors.slate2 : SaathiColors.ink,
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _RingPainter extends CustomPainter {
  _RingPainter({required this.score, required this.color, required this.stroke});

  final int? score;
  final Color color;
  final double stroke;

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Offset.zero & size;
    final radius = size.width * 36 / 88;
    final centre = rect.center;
    final track = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..color = const Color(0xFFEEF2F7);
    canvas.drawCircle(centre, radius, track);
    if (score == null) return;
    final arc = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = stroke
      ..strokeCap = StrokeCap.round
      ..color = color;
    final sweep = 2 * math.pi * score!.clamp(0, 100) / 100;
    canvas.drawArc(Rect.fromCircle(center: centre, radius: radius), -math.pi / 2, sweep, false, arc);
  }

  @override
  bool shouldRepaint(_RingPainter oldDelegate) => oldDelegate.score != score || oldDelegate.color != color;
}

enum StepStatus { done, waiting, next }

/// TimelineStep (§10): a green check when done, an amber clock while waiting, an empty bead for what comes next.
/// Steps draw the line that joins them; mark the last with [last].
class TimelineStep extends StatelessWidget {
  const TimelineStep({super.key, required this.state, required this.title, this.detail, this.last = false});

  final StepStatus state;
  final String title;
  final String? detail;
  final bool last;

  @override
  Widget build(BuildContext context) {
    final bead = switch (state) {
      StepStatus.done => Container(
        width: 24,
        height: 24,
        decoration: const BoxDecoration(color: SaathiColors.green, shape: BoxShape.circle),
        alignment: Alignment.center,
        child: const SaathiIcon(SaathiIcons.check, size: 14, strokeWidth: 2.6, color: Colors.white),
      ),
      StepStatus.waiting => Container(
        width: 24,
        height: 24,
        decoration: BoxDecoration(
          color: SaathiColors.surface,
          shape: BoxShape.circle,
          border: Border.all(color: SaathiColors.amber, width: 2),
        ),
        alignment: Alignment.center,
        child: const SaathiIcon(SaathiIcons.clock, size: 14, strokeWidth: 2.2, color: SaathiColors.amberInk),
      ),
      StepStatus.next => Container(
        width: 24,
        height: 24,
        decoration: BoxDecoration(
          color: SaathiColors.surface,
          shape: BoxShape.circle,
          border: Border.all(color: SaathiColors.mist, width: 2),
        ),
      ),
    };
    return IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          SizedBox(
            width: 30,
            child: Column(
              children: [
                bead,
                if (!last)
                  Expanded(
                    child: Center(child: Container(width: 2, color: SaathiColors.mist)),
                  ),
              ],
            ),
          ),
          const SizedBox(width: 6),
          Expanded(
            child: Padding(
              padding: EdgeInsets.only(bottom: last ? 0 : 18),
              child: MergeSemantics(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 15, color: SaathiColors.ink),
                    ),
                    if (detail != null) ...[
                      const SizedBox(height: 2),
                      Text(
                        detail!,
                        style: SaathiType.of(
                          context,
                          SaathiType.label,
                        ).copyWith(color: SaathiColors.slate, fontFeatures: SaathiType.tabular),
                      ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// ConsentRow (§10): one thing shared, why and until when, and one switch.
class ConsentRow extends StatelessWidget {
  const ConsentRow({
    super.key,
    required this.icon,
    required this.title,
    required this.detail,
    required this.value,
    required this.onChanged,
    this.divider = true,
  });

  final String icon;
  final String title;
  final String detail;
  final bool value;
  final ValueChanged<bool>? onChanged;
  final bool divider;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 10),
      decoration: BoxDecoration(
        border: divider ? const Border(bottom: BorderSide(color: SaathiColors.mist)) : null,
      ),
      child: Row(
        children: [
          SaathiIcon(icon, color: value ? SaathiColors.cyanInk : SaathiColors.slate2),
          const SizedBox(width: SaathiSpace.m),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: SaathiType.of(context, SaathiType.titleM).copyWith(
                    fontSize: 15,
                    color: value ? SaathiColors.ink : SaathiColors.slate,
                    fontFeatures: SaathiType.tabular,
                  ),
                ),
                Text(detail, style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate)),
              ],
            ),
          ),
          SaathiToggle(value: value, onChanged: onChanged, label: title),
        ],
      ),
    );
  }
}

/// FamilyMemberCard (§10): who, what you may do for them (green checks), and what you never can (lock), in one
/// card. Without [allowed] it is a single row, e.g. a pending invite.
class FamilyMemberCard extends StatelessWidget {
  const FamilyMemberCard({
    super.key,
    required this.name,
    this.meta,
    this.avatar = AvatarTone.baba,
    this.status,
    this.statusTone = PillTone.green,
    this.allowed = const [],
    this.never,
    this.footnote,
    this.action,
  });

  final String name;
  final String? meta;
  final AvatarTone avatar;
  final String? status;
  final PillTone statusTone;
  final List<String> allowed;
  final String? never;
  final String? footnote;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final body = SaathiType.of(context, SaathiType.body).copyWith(fontSize: 14, color: SaathiColors.ink);
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              SaathiAvatar(name, tone: avatar),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      name,
                      style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 16, color: SaathiColors.ink),
                    ),
                    if (meta != null)
                      Text(meta!, style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate)),
                  ],
                ),
              ),
              if (status != null) StatusPill(status!, tone: statusTone),
            ],
          ),
          if (allowed.isNotEmpty || never != null) ...[
            const SizedBox(height: 14),
            for (final item in allowed)
              Padding(
                padding: const EdgeInsets.only(bottom: 9),
                child: Row(
                  children: [
                    const SaathiIcon(SaathiIcons.check, size: 18, color: SaathiColors.greenInk),
                    const SizedBox(width: SaathiSpace.m),
                    Expanded(child: Text(item, style: body)),
                  ],
                ),
              ),
            if (never != null)
              Row(
                children: [
                  const SaathiIcon(SaathiIcons.lock, size: 18, color: SaathiColors.slate),
                  const SizedBox(width: SaathiSpace.m),
                  Expanded(
                    child: Text(never!, style: body.copyWith(color: SaathiColors.slate)),
                  ),
                ],
              ),
          ],
          if (footnote != null) ...[
            const SizedBox(height: SaathiSpace.m),
            Text(
              footnote!,
              style: SaathiType.of(context, SaathiType.caption).copyWith(fontSize: 12.5, color: SaathiColors.slate),
            ),
          ],
          if (action != null) ...[const SizedBox(height: SaathiSpace.m), action!],
        ],
      ),
    );
  }
}

class LadderStage {
  const LadderStage(this.label, {this.current = false});

  final String label;
  final bool current;
}

/// MoneyBackItem (§10): an appeal or refund with its amount, the evidence quote, where it goes next ([ladder]) or how
/// long the bank has left ([progress]), and the next action.
class MoneyBackItem extends StatelessWidget {
  const MoneyBackItem({
    super.key,
    required this.title,
    required this.detail,
    required this.amount,
    this.quote,
    this.ladder,
    this.progress,
    this.progressCaption,
    this.progressColor = SaathiColors.amber,
    this.action,
  });

  final String title;
  final String detail;
  final String amount;
  final String? quote;
  final List<LadderStage>? ladder;

  /// 0 to 1.
  final double? progress;
  final String? progressCaption;
  final Color progressColor;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    return Panel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(title, style: SaathiType.of(context, SaathiType.titleM).copyWith(color: SaathiColors.ink)),
                    Text(detail, style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate)),
                  ],
                ),
              ),
              const SizedBox(width: SaathiSpace.m),
              Text(
                amount,
                style: SaathiType.titleM.copyWith(
                  fontSize: 17,
                  fontWeight: FontWeight.w700,
                  fontFeatures: SaathiType.tabular,
                ),
              ),
            ],
          ),
          if (quote != null)
            Container(
              margin: const EdgeInsets.symmetric(vertical: SaathiSpace.m),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              decoration: BoxDecoration(color: const Color(0xFFF1F4F8), borderRadius: BorderRadius.circular(10)),
              child: Text(
                quote!,
                style: SaathiType.of(context, SaathiType.body).copyWith(fontSize: 13.5, color: const Color(0xFF33445F)),
              ),
            ),
          if (ladder != null)
            Wrap(
              crossAxisAlignment: WrapCrossAlignment.center,
              spacing: 6,
              runSpacing: 6,
              children: [
                for (final (index, stage) in ladder!.indexed) ...[
                  StatusPill(stage.label, tone: stage.current ? PillTone.cyan : PillTone.slate),
                  if (index < ladder!.length - 1)
                    const SaathiIcon(SaathiIcons.chevronRight, size: 14, color: SaathiColors.slate2),
                ],
              ],
            ),
          if (progress != null) ...[
            const SizedBox(height: SaathiSpace.m),
            Semantics(
              value: '${(progress! * 100).round()}%',
              child: ClipRRect(
                borderRadius: BorderRadius.circular(4),
                child: LinearProgressIndicator(
                  value: progress!.clamp(0, 1),
                  minHeight: 8,
                  backgroundColor: const Color(0xFFEEF2F7),
                  color: progressColor,
                ),
              ),
            ),
            if (progressCaption != null) ...[
              const SizedBox(height: SaathiSpace.s),
              Text(
                progressCaption!,
                style: SaathiType.of(
                  context,
                  SaathiType.caption,
                ).copyWith(fontSize: 12.5, color: SaathiColors.slate, fontFeatures: SaathiType.tabular),
              ),
            ],
          ],
          if (action != null) ...[const SizedBox(height: 14), action!],
        ],
      ),
    );
  }
}
