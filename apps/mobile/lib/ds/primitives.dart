import 'package:flutter/material.dart';

import '../theme/tokens.dart';

enum SaathiButtonVariant { ink, cyan, cyanInk, ghost, ghostNight, sos, danger }

/// Buttons (§10): 54 tall, radius 16, 16/600. One primary (ink or cyan) per view.
class SaathiButton extends StatelessWidget {
  const SaathiButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.variant = SaathiButtonVariant.ink,
    this.icon,
    this.expand = true,
    this.height = 54,
  });

  final String label;
  final VoidCallback? onPressed;
  final SaathiButtonVariant variant;
  final Widget? icon;
  final bool expand;
  final double height;

  (Color, Color, BorderSide?) get _colours => switch (variant) {
    SaathiButtonVariant.ink => (SaathiColors.ink, Colors.white, null),
    SaathiButtonVariant.cyan => (SaathiColors.cyan, SaathiColors.night, null),
    SaathiButtonVariant.cyanInk => (SaathiColors.cyanInk, Colors.white, null),
    SaathiButtonVariant.ghost => (Colors.transparent, SaathiColors.ink, const BorderSide(color: SaathiColors.mist)),
    SaathiButtonVariant.ghostNight => (
      Colors.transparent,
      SaathiColors.onNight,
      const BorderSide(color: Color(0xFF22396A)),
    ),
    SaathiButtonVariant.sos => (SaathiColors.red, Colors.white, null),
    SaathiButtonVariant.danger => (SaathiColors.redWash, SaathiColors.redInk, null),
  };

  @override
  Widget build(BuildContext context) {
    final (background, foreground, side) = _colours;
    final button = TextButton(
      onPressed: onPressed,
      style: TextButton.styleFrom(
        backgroundColor: background,
        foregroundColor: foreground,
        disabledBackgroundColor: background.withValues(alpha: background.a * 0.5),
        disabledForegroundColor: foreground.withValues(alpha: 0.6),
        minimumSize: Size(kMinTouchTarget, height < kMinTouchTarget ? kMinTouchTarget : height),
        padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.xl),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(SaathiRadius.button),
          side: side ?? BorderSide.none,
        ),
        textStyle: SaathiType.button,
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            IconTheme.merge(
              data: IconThemeData(color: foreground),
              child: icon!,
            ),
            const SizedBox(width: 10),
          ],
          Flexible(child: Text(label, overflow: TextOverflow.ellipsis)),
        ],
      ),
    );
    return expand ? SizedBox(width: double.infinity, child: button) : button;
  }
}

enum PillTone { amber, green, cyan, slate, red, night }

/// StatusPill (§10): sentence case, fully rounded, 28 tall.
class StatusPill extends StatelessWidget {
  const StatusPill(this.label, {super.key, this.tone = PillTone.slate, this.icon});

  final String label;
  final PillTone tone;
  final Widget? icon;

  (Color, Color) get _colours => switch (tone) {
    PillTone.amber => (SaathiColors.amberWash, SaathiColors.amberInk),
    PillTone.green => (SaathiColors.greenWash, SaathiColors.greenInk),
    PillTone.cyan => (SaathiColors.cyanWash, SaathiColors.cyanInk),
    PillTone.slate => (const Color(0xFFEEF2F7), SaathiColors.slate),
    PillTone.red => (SaathiColors.redWash, SaathiColors.redInk),
    PillTone.night => (const Color(0xFF12305F), const Color(0xFF9FE3FA)),
  };

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = _colours;
    return Container(
      height: 28,
      padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.m),
      decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(SaathiRadius.pill)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[icon!, const SizedBox(width: 6)],
          Text(
            label,
            style: SaathiType.caption.copyWith(fontSize: 12.5, fontWeight: FontWeight.w600, color: foreground),
          ),
        ],
      ),
    );
  }
}

enum PanelTone { surface, ink, night }

/// Panel / card (§4, §10): surface with a 1px mist border and no shadow; `ink` is the dark summary card.
class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.tone = PanelTone.surface, this.padding, this.onTap});

  final Widget child;
  final PanelTone tone;
  final EdgeInsetsGeometry? padding;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final colour = switch (tone) {
      PanelTone.surface => SaathiColors.surface,
      PanelTone.ink => SaathiColors.ink,
      PanelTone.night => SaathiColors.night,
    };
    final radius = BorderRadius.circular(SaathiRadius.panel);
    return Material(
      color: colour,
      shape: RoundedRectangleBorder(
        borderRadius: radius,
        side: tone == PanelTone.surface ? const BorderSide(color: SaathiColors.mist) : BorderSide.none,
      ),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: onTap,
        child: Padding(padding: padding ?? const EdgeInsets.all(SaathiSpace.l), child: child),
      ),
    );
  }
}

enum TileTone { amber, cyan, green, red, slate }

/// Icon tile: radius 12, tinted by meaning.
class IconTile extends StatelessWidget {
  const IconTile({super.key, required this.child, this.tone = TileTone.cyan, this.size = 40});

  final Widget child;
  final TileTone tone;
  final double size;

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = switch (tone) {
      TileTone.amber => (SaathiColors.amberWash, SaathiColors.amberInk),
      TileTone.cyan => (SaathiColors.cyanWash, SaathiColors.cyanInk),
      TileTone.green => (SaathiColors.greenWash, SaathiColors.greenInk),
      TileTone.red => (SaathiColors.redWash, SaathiColors.redInk),
      TileTone.slate => (const Color(0xFFEEF2F7), SaathiColors.slate),
    };
    return Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(SaathiRadius.tile)),
      child: DefaultTextStyle.merge(
        style: TextStyle(color: foreground),
        child: child,
      ),
    );
  }
}

enum AvatarTone { ink, cyan, baba, aai }

/// Initial in a circle.
class SaathiAvatar extends StatelessWidget {
  const SaathiAvatar(this.name, {super.key, this.size = 40, this.tone = AvatarTone.ink});

  final String name;
  final double size;
  final AvatarTone tone;

  @override
  Widget build(BuildContext context) {
    final (background, foreground) = switch (tone) {
      AvatarTone.ink => (SaathiColors.ink, Colors.white),
      AvatarTone.cyan => (SaathiColors.cyan, SaathiColors.night),
      AvatarTone.baba => (const Color(0xFFC9D9EE), SaathiColors.ink),
      AvatarTone.aai => (const Color(0xFFF6DFC6), const Color(0xFF6B3D12)),
    };
    final initial = name.trim().isEmpty ? '·' : name.trim().characters.first.toUpperCase();
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(color: background, shape: BoxShape.circle),
        child: Text(
          initial,
          style: TextStyle(
            fontFamily: SaathiType.ui,
            fontWeight: FontWeight.w700,
            fontSize: size * 0.38,
            color: foreground,
          ),
        ),
      ),
    );
  }
}

/// The day switch: 46 × 28, green when on (ConsentRow, settings).
class SaathiToggle extends StatelessWidget {
  const SaathiToggle({super.key, required this.value, required this.onChanged, required this.label});

  final bool value;
  final ValueChanged<bool>? onChanged;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      toggled: value,
      label: label,
      button: true,
      enabled: onChanged != null,
      child: GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: onChanged == null ? null : () => onChanged!(!value),
        child: SizedBox(
          width: kMinTouchTarget + 6,
          height: kMinTouchTarget,
          child: Center(
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              width: 46,
              height: 28,
              padding: const EdgeInsets.all(3),
              alignment: value ? Alignment.centerRight : Alignment.centerLeft,
              decoration: BoxDecoration(
                color: value ? SaathiColors.green : const Color(0xFFCBD4E1),
                borderRadius: BorderRadius.circular(14),
              ),
              child: Container(
                width: 22,
                height: 22,
                decoration: const BoxDecoration(
                  color: Colors.white,
                  shape: BoxShape.circle,
                  boxShadow: [BoxShadow(color: Color(0x33000000), blurRadius: 2, offset: Offset(0, 1))],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
