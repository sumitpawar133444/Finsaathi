import 'package:flutter/material.dart';

import '../theme/tokens.dart';
import 'icons.dart';
import 'primitives.dart';

/// SosControl (§1, §10): the night card with the red mic, the signature element. Hold to talk ([onHoldStart] /
/// [onHoldEnd]); a tap ([onTap]) opens SOS without recording.
class SosControl extends StatelessWidget {
  const SosControl({
    super.key,
    required this.title,
    required this.body,
    required this.semanticLabel,
    this.onTap,
    this.onHoldStart,
    this.onHoldEnd,
  });

  final String title;
  final String body;
  final String semanticLabel;
  final VoidCallback? onTap;
  final VoidCallback? onHoldStart;
  final VoidCallback? onHoldEnd;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      label: semanticLabel,
      excludeSemantics: true,
      onTap: onTap,
      child: GestureDetector(
        onTap: onTap,
        onLongPressStart: onHoldStart == null ? null : (_) => onHoldStart!(),
        onLongPressEnd: onHoldEnd == null ? null : (_) => onHoldEnd!(),
        child: Container(
          clipBehavior: Clip.antiAlias,
          decoration: BoxDecoration(color: SaathiColors.night, borderRadius: BorderRadius.circular(SaathiRadius.sos)),
          padding: const EdgeInsets.fromLTRB(16, 18, 18, 18),
          child: Stack(
            clipBehavior: Clip.none,
            children: [
              const Positioned(right: -78, top: -78, child: _Rings()),
              Row(
                children: [
                  Container(
                    width: 64,
                    height: 64,
                    decoration: BoxDecoration(
                      color: SaathiColors.red,
                      shape: BoxShape.circle,
                      boxShadow: [BoxShadow(color: SaathiColors.red.withValues(alpha: 0.18), spreadRadius: 8)],
                    ),
                    alignment: Alignment.center,
                    child: const SaathiIcon(SaathiIcons.mic, size: 28, color: Colors.white),
                  ),
                  const SizedBox(width: SaathiSpace.l),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          title,
                          style: SaathiType.of(
                            context,
                            SaathiType.displayM,
                          ).copyWith(fontSize: 22, color: Colors.white),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          body,
                          style: SaathiType.of(
                            context,
                            SaathiType.label,
                          ).copyWith(fontSize: 13.5, color: const Color(0xFFA9BBD8)),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _Rings extends StatelessWidget {
  const _Rings();

  @override
  Widget build(BuildContext context) => IgnorePointer(
    child: Container(
      width: 200,
      height: 200,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: SaathiColors.cyan.withValues(alpha: 0.18)),
        boxShadow: [
          BoxShadow(color: SaathiColors.cyan.withValues(alpha: 0.05), spreadRadius: 26),
          BoxShadow(color: SaathiColors.cyan.withValues(alpha: 0.035), spreadRadius: 56),
        ],
      ),
    ),
  );
}

/// ListeningOrb (§7, §10): a red core whose two rings breathe (scale 1 → 1.06, 2.4s) while [listening]. Still when
/// the platform asks for reduced motion.
class ListeningOrb extends StatefulWidget {
  const ListeningOrb({super.key, required this.listening, this.size = 230});

  final bool listening;
  final double size;

  @override
  State<ListeningOrb> createState() => _ListeningOrbState();
}

class _ListeningOrbState extends State<ListeningOrb> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(vsync: this, duration: SaathiMotion.breathe);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _sync();
  }

  @override
  void didUpdateWidget(ListeningOrb oldWidget) {
    super.didUpdateWidget(oldWidget);
    _sync();
  }

  void _sync() {
    final animate = widget.listening && !SaathiMotion.reduced(context);
    if (animate && !_controller.isAnimating) {
      _controller.repeat();
    } else if (!animate && _controller.isAnimating) {
      _controller
        ..stop()
        ..value = 0;
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Widget _ring(double inset, double alpha, double phase) => Positioned(
    left: -inset,
    top: -inset,
    right: -inset,
    bottom: -inset,
    child: AnimatedBuilder(
      animation: _controller,
      builder: (context, child) {
        // One breath per period: 0 → 1 → 0, offset by [phase].
        final t = (_controller.value + phase) % 1.0;
        final curved = Curves.easeInOut.transform(t < 0.5 ? t * 2 : (1 - t) * 2);
        return Transform.scale(
          scale: 1 + 0.06 * curved,
          child: Opacity(opacity: 0.9 - 0.45 * curved, child: child),
        );
      },
      child: DecoratedBox(
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          border: Border.all(color: SaathiColors.cyan.withValues(alpha: alpha)),
        ),
      ),
    ),
  );

  @override
  Widget build(BuildContext context) {
    final core = widget.size * 132 / 230;
    return ExcludeSemantics(
      child: SizedBox(
        width: widget.size,
        height: widget.size,
        child: Stack(
          clipBehavior: Clip.none,
          alignment: Alignment.center,
          children: [
            _ring(0, 0.35, 0),
            _ring(26, 0.15, 0.25),
            Container(
              width: core,
              height: core,
              decoration: BoxDecoration(
                color: SaathiColors.red,
                shape: BoxShape.circle,
                boxShadow: [BoxShadow(color: SaathiColors.red.withValues(alpha: 0.45), blurRadius: 60)],
              ),
              alignment: Alignment.center,
              child: SaathiIcon(SaathiIcons.mic, size: core * 0.35, color: Colors.white, strokeWidth: 1.6),
            ),
          ],
        ),
      ),
    );
  }
}

class ActingForOption {
  const ActingForOption({required this.id, required this.label, this.avatar});

  final String id;
  final String label;

  /// Null for "Me".
  final AvatarTone? avatar;
}

/// ActingForSwitch (§10): whose emergency this is, as a segmented control. The chosen person is white. Use
/// [night] on SOS screens and false on day screens.
class ActingForSwitch extends StatelessWidget {
  const ActingForSwitch({
    super.key,
    required this.options,
    required this.value,
    required this.onChanged,
    required this.label,
    this.night = true,
  });

  final List<ActingForOption> options;
  final String value;
  final ValueChanged<String> onChanged;
  final String label;
  final bool night;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: label,
      container: true,
      child: Container(
        padding: const EdgeInsets.all(4),
        decoration: BoxDecoration(
          color: night ? SaathiColors.night2 : const Color(0xFFEEF2F7),
          borderRadius: BorderRadius.circular(SaathiRadius.pill),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            for (final option in options) ...[
              if (option != options.first) const SizedBox(width: 4),
              _Segment(option: option, selected: option.id == value, night: night, onTap: () => onChanged(option.id)),
            ],
          ],
        ),
      ),
    );
  }
}

class _Segment extends StatelessWidget {
  const _Segment({required this.option, required this.selected, required this.night, required this.onTap});

  final ActingForOption option;
  final bool selected;
  final bool night;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final foreground = selected ? SaathiColors.ink : (night ? SaathiColors.onNightMuted : SaathiColors.slate);
    return Semantics(
      inMutuallyExclusiveGroup: true,
      checked: selected,
      button: true,
      label: option.label,
      excludeSemantics: true,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(SaathiRadius.pill),
        child: Container(
          height: 36,
          constraints: const BoxConstraints(minWidth: kMinTouchTarget),
          padding: EdgeInsets.only(left: option.avatar == null ? 14 : 6, right: 14),
          decoration: BoxDecoration(
            color: selected ? Colors.white : Colors.transparent,
            borderRadius: BorderRadius.circular(SaathiRadius.pill),
          ),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              if (option.avatar != null) ...[
                SaathiAvatar(option.label, size: 28, tone: option.avatar!),
                const SizedBox(width: SaathiSpace.s),
              ],
              Text(
                option.label,
                style: SaathiType.label.copyWith(fontSize: 14, fontWeight: FontWeight.w600, color: foreground),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
