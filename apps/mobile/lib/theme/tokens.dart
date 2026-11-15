import 'package:flutter/widgets.dart';

/// Design tokens (docs/Design/SAATHI_DESIGN_SYSTEM.md §2–§4). Use these instead of literal colours or sizes.
abstract final class SaathiColors {
  // §2 v2 palette
  static const night = Color(0xFF06132E);
  static const night2 = Color(0xFF0E2552);
  static const ink = Color(0xFF0A1F44);
  static const cyan = Color(0xFF00B8F0);
  static const cyanInk = Color(0xFF0070C0);
  static const cyanWash = Color(0xFFE5F6FD);
  static const paper = Color(0xFFF5F7FA);
  static const surface = Color(0xFFFFFFFF);
  static const mist = Color(0xFFE3E9F1);
  static const slate = Color(0xFF5B6B82);
  static const slate2 = Color(0xFF8A97AB);
  static const amber = Color(0xFFF59E0B);
  static const amberInk = Color(0xFF8A5300);
  static const amberWash = Color(0xFFFEF4E2);
  static const green = Color(0xFF12A150);
  static const greenInk = Color(0xFF0B6E37);
  static const greenWash = Color(0xFFE4F5EA);

  /// SOS and fraud only, and destructive actions.
  static const red = Color(0xFFE5484D);
  static const redInk = Color(0xFFB4232A);
  static const redWash = Color(0xFFFDECEC);

  /// Text on night: primary, body, secondary.
  static const onNight = Color(0xFFEAF1FB);
  static const onNightBody = Color(0xFFB9CAE3);
  static const onNightMuted = Color(0xFF9FB2D1);

  // Pre-v2 names that current screens still use; remove as screens move to the design system.
  static const navy = ink;
  static const cyanDark = Color(0xFF0077C8);
  static const card = Color(0xFFF2F6FB);
  static const white = Color(0xFFFFFFFF);

  /// Secondary text: navy at reduced strength, still above 4.5:1 on white and on [card].
  static const muted = Color(0xFF4A5A78);

  /// Hairlines and dividers.
  static const line = Color(0xFFD9E2EE);
}

/// §4 spacing: a 4-point grid. App side padding is [l] + [xs] (20).
abstract final class SaathiSpace {
  static const double xs = 4;
  static const double s = 8;
  static const double m = 12;
  static const double l = 16;
  static const double side = 20;
  static const double xl = 24;
  static const double xxl = 32;
}

/// §4 radii, a hierarchy rather than one size.
abstract final class SaathiRadius {
  static const double sheet = 28;
  static const double sos = 26;
  static const double showcase = 24;
  static const double panel = 18;
  static const double card = 16;
  static const double button = 16;
  static const double input = 14;
  static const double tile = 12;
  static const double chip = 12;
  static const double pill = 999;
}

/// Minimum touch target for every tappable element (§4: at least 48dp on mobile).
const double kMinTouchTarget = 48;

/// §4 icons: Lucide, 1.8 stroke, 20 by default.
const double kIconSize = 20;
const double kIconStroke = 1.8;

/// §3 type. Display is Anek Latin (Anek Devanagari for Hindi and Marathi) with the width axis; UI is Inter.
/// Amounts use tabular figures. Use [SaathiType.of] so Hindi and Marathi get +10% line height.
abstract final class SaathiType {
  static const display = 'AnekLatin';
  static const ui = 'Inter';
  static const fallback = ['AnekDevanagari'];
  static const tabular = [FontFeature.tabularFigures()];

  static TextStyle _display(double size, double lineHeight, double weight, double width) => TextStyle(
    fontFamily: display,
    fontFamilyFallback: fallback,
    fontSize: size,
    height: lineHeight / size,
    fontWeight: _weight(weight),
    fontVariations: [FontVariation('wght', weight), FontVariation('wdth', width)],
    letterSpacing: -0.01 * size,
  );

  static TextStyle _ui(double size, double height, double weight) => TextStyle(
    fontFamily: ui,
    fontFamilyFallback: fallback,
    fontSize: size,
    height: height,
    fontWeight: _weight(weight),
    fontVariations: [FontVariation('wght', weight)],
  );

  static FontWeight _weight(double weight) => FontWeight.values[((weight / 100).round() - 1).clamp(0, 8)];

  // App scale (mobile)
  static final displayL = _display(30, 32, 650, 86);
  static final displayM = _display(28, 30, 650, 86);
  static final amountXL = _display(40, 40, 700, 80).copyWith(fontFeatures: tabular);
  static final transcript = _display(25, 31, 500, 92);
  static final titleM = _ui(15.5, 1.3, 650);
  static final body = _ui(14.5, 1.5, 400);
  static final label = _ui(13, 1.4, 500);
  static final caption = _ui(12, 1.35, 500);
  static final button = _ui(16, 1, 600);

  /// [style] with +10% line height for Hindi and Marathi (§3).
  static TextStyle of(BuildContext context, TextStyle style) {
    final code = Localizations.maybeLocaleOf(context)?.languageCode;
    if ((code == 'hi' || code == 'mr') && style.height != null) return style.copyWith(height: style.height! * 1.1);
    return style;
  }
}

/// §7 motion.
abstract final class SaathiMotion {
  /// The listening orb breathes on this period while recording.
  static const breathe = Duration(milliseconds: 2400);

  /// Plan ready: ledger lines stagger in by this much, then the real gap counts up once.
  static const ledgerStagger = Duration(milliseconds: 120);
  static const countUp = Duration(milliseconds: 900);
  static const rise = Cubic(0.2, 0.7, 0.2, 1);
  static const sheet = Cubic(0.2, 0.8, 0.2, 1);

  /// Reduced motion: no loops, no count-ups, no entrance animation.
  static bool reduced(BuildContext context) => MediaQuery.maybeDisableAnimationsOf(context) ?? false;
}
