import 'package:flutter/material.dart';

import 'tokens.dart';

ThemeData saathiTheme() {
  final scheme = ColorScheme.fromSeed(
    seedColor: SaathiColors.cyanDark,
    primary: SaathiColors.cyanDark,
    onPrimary: SaathiColors.white,
    secondary: SaathiColors.cyan,
    onSecondary: SaathiColors.navy,
    error: SaathiColors.red,
    onError: SaathiColors.white,
    surface: SaathiColors.white,
    onSurface: SaathiColors.navy,
  );
  final base = ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    fontFamily: SaathiType.ui,
    fontFamilyFallback: SaathiType.fallback,
  );
  final text = base.textTheme.apply(bodyColor: SaathiColors.navy, displayColor: SaathiColors.navy);
  TextStyle? display(TextStyle? style) => style?.copyWith(fontFamily: SaathiType.display);
  return base.copyWith(
    scaffoldBackgroundColor: SaathiColors.white,
    textTheme: text.copyWith(
      displayLarge: display(text.displayLarge),
      displayMedium: display(text.displayMedium),
      displaySmall: display(text.displaySmall),
      headlineLarge: display(text.headlineLarge),
      headlineMedium: display(text.headlineMedium),
      headlineSmall: display(text.headlineSmall),
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: SaathiColors.white,
      foregroundColor: SaathiColors.navy,
      elevation: 0,
      scrolledUnderElevation: 1,
      centerTitle: false,
    ),
    cardTheme: const CardThemeData(
      color: SaathiColors.card,
      elevation: 0,
      margin: EdgeInsets.zero,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.all(Radius.circular(SaathiRadius.card))),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(kMinTouchTarget * 2, kMinTouchTarget),
        shape: const StadiumBorder(),
        textStyle: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(kMinTouchTarget * 2, kMinTouchTarget),
        shape: const StadiumBorder(),
        foregroundColor: SaathiColors.cyanDark,
      ),
    ),
    textButtonTheme: TextButtonThemeData(
      style: TextButton.styleFrom(minimumSize: const Size(kMinTouchTarget, kMinTouchTarget)),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: SaathiColors.card,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.all(Radius.circular(SaathiRadius.chip)),
        borderSide: BorderSide.none,
      ),
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: SaathiColors.white,
      indicatorColor: SaathiColors.card,
    ),
    dividerTheme: const DividerThemeData(color: SaathiColors.line, space: 1),
  );
}
