import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../theme/tokens.dart';

/// ProgressDashes (§8, §10): onboarding steps. Ink on day, cyan on night.
class ProgressDashes extends StatelessWidget {
  const ProgressDashes({super.key, required this.total, required this.current, this.night = false, this.semanticLabel});

  final int total;
  final int current;
  final bool night;

  /// e.g. "Step 2 of 4".
  final String? semanticLabel;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: semanticLabel,
      value: '$current/$total',
      excludeSemantics: true,
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          for (var i = 0; i < total; i++) ...[
            if (i > 0) const SizedBox(width: 6),
            Container(
              width: 22,
              height: 4,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(2),
                color: i < current
                    ? (night ? SaathiColors.cyan : SaathiColors.ink)
                    : (night ? const Color(0xFF22396A) : SaathiColors.mist),
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// "+91 98220 41763", "919822041763" or "09822041763" → "9822041763".
String phoneDigits(String input) {
  var digits = input.replaceAll(RegExp(r'\D'), '');
  if (digits.length > 10 && digits.startsWith('91')) digits = digits.substring(2);
  if (digits.length > 10 && digits.startsWith('0')) digits = digits.substring(1);
  return digits.length > 10 ? digits.substring(0, 10) : digits;
}

/// "9822041763" → "98220 41763".
String formatPhone(String digits) => digits.length > 5 ? '${digits.substring(0, 5)} ${digits.substring(5)}' : digits;

class _PhoneFormatter extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(TextEditingValue oldValue, TextEditingValue newValue) {
    final text = formatPhone(phoneDigits(newValue.text));
    return TextEditingValue(
      text: text,
      selection: TextSelection.collapsed(offset: text.length),
    );
  }
}

BoxDecoration _fieldBox({required bool focused, required bool error}) => BoxDecoration(
  color: Colors.white,
  borderRadius: BorderRadius.circular(SaathiRadius.input),
  border: Border.all(
    color: error ? SaathiColors.red : (focused ? SaathiColors.cyanInk : SaathiColors.mist),
    width: 1.5,
  ),
  boxShadow: focused ? [BoxShadow(color: SaathiColors.cyanInk.withValues(alpha: 0.12), spreadRadius: 4)] : null,
);

/// PhoneField (§8, §10): a fixed +91 prefix, the numeric keypad, and the number shown as "98220 41763".
/// [onChanged] gets the 10 digits only.
class PhoneField extends StatefulWidget {
  const PhoneField({
    super.key,
    required this.label,
    required this.onChanged,
    this.initial = '',
    this.errorText,
    this.autofocus = false,
  });

  final String label;
  final ValueChanged<String> onChanged;
  final String initial;
  final String? errorText;
  final bool autofocus;

  @override
  State<PhoneField> createState() => _PhoneFieldState();
}

class _PhoneFieldState extends State<PhoneField> {
  late final _controller = TextEditingController(text: formatPhone(phoneDigits(widget.initial)));
  final _focus = FocusNode();

  @override
  void initState() {
    super.initState();
    _focus.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _controller.dispose();
    _focus.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final error = widget.errorText;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          widget.label,
          style: SaathiType.of(context, SaathiType.label).copyWith(fontSize: 13.5, color: SaathiColors.slate),
        ),
        const SizedBox(height: SaathiSpace.s),
        Container(
          height: 56,
          padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.l),
          decoration: _fieldBox(focused: _focus.hasFocus, error: error != null),
          child: Row(
            children: [
              ExcludeSemantics(
                child: Container(
                  padding: const EdgeInsets.only(right: SaathiSpace.m),
                  decoration: const BoxDecoration(
                    border: Border(right: BorderSide(color: SaathiColors.mist)),
                  ),
                  child: Text(
                    '+91',
                    style: SaathiType.body.copyWith(fontSize: 17, fontWeight: FontWeight.w600, color: SaathiColors.ink),
                  ),
                ),
              ),
              const SizedBox(width: SaathiSpace.m),
              Expanded(
                child: Semantics(
                  label: widget.label,
                  child: TextField(
                    controller: _controller,
                    focusNode: _focus,
                    autofocus: widget.autofocus,
                    keyboardType: TextInputType.phone,
                    autofillHints: const [AutofillHints.telephoneNumberNational],
                    inputFormatters: [_PhoneFormatter()],
                    style: SaathiType.body.copyWith(
                      fontSize: 17,
                      color: SaathiColors.ink,
                      fontFeatures: SaathiType.tabular,
                    ),
                    decoration: const InputDecoration.collapsed(hintText: null),
                    onChanged: (text) => widget.onChanged(phoneDigits(text)),
                  ),
                ),
              ),
            ],
          ),
        ),
        if (error != null) ...[
          const SizedBox(height: SaathiSpace.s),
          Text(
            error,
            style: SaathiType.of(context, SaathiType.label).copyWith(fontSize: 14, color: SaathiColors.redInk),
          ),
        ],
      ],
    );
  }
}

/// OtpInput (§8, §10): six boxes over one real text field, so the keyboard's SMS code suggestion (Android autofill
/// and iOS one-time-code), paste and Backspace all work. [onCompleted] fires when every box has a digit; [errorText]
/// turns the boxes red.
class OtpInput extends StatefulWidget {
  const OtpInput({
    super.key,
    required this.semanticLabel,
    this.length = 6,
    this.onChanged,
    this.onCompleted,
    this.errorText,
    this.autofocus = false,
    this.boxHeight = 56,
    this.enabled = true,
  });

  final String semanticLabel;
  final int length;
  final ValueChanged<String>? onChanged;
  final ValueChanged<String>? onCompleted;
  final String? errorText;
  final bool autofocus;
  final double boxHeight;

  /// False while sign-in is locked: the boxes can't be typed into.
  final bool enabled;

  @override
  State<OtpInput> createState() => OtpInputState();
}

class OtpInputState extends State<OtpInput> {
  final _controller = TextEditingController();
  final _focus = FocusNode();

  /// The digits typed so far.
  String get code => _controller.text;

  /// Clears the boxes (for example after a wrong code).
  void clear() => _controller.clear();

  /// Fills the boxes with a code read from the SMS, as if typed: [OtpInput.onCompleted] fires when it is complete.
  void fill(String code) {
    final digits = code.replaceAll(RegExp(r'\D'), '');
    final clipped = digits.length > widget.length ? digits.substring(0, widget.length) : digits;
    _controller.value = TextEditingValue(
      text: clipped,
      selection: TextSelection.collapsed(offset: clipped.length),
    );
    _changed(clipped);
  }

  @override
  void initState() {
    super.initState();
    _focus.addListener(() => setState(() {}));
    _controller.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _controller.dispose();
    _focus.dispose();
    super.dispose();
  }

  void _changed(String code) {
    widget.onChanged?.call(code);
    if (code.length == widget.length) widget.onCompleted?.call(code);
  }

  @override
  Widget build(BuildContext context) {
    final code = _controller.text;
    final error = widget.errorText != null;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Stack(
          children: [
            ExcludeSemantics(
              child: Opacity(
                opacity: widget.enabled ? 1 : 0.5,
                child: Row(
                  children: [
                    for (var i = 0; i < widget.length; i++) ...[
                      if (i > 0) const SizedBox(width: SaathiSpace.s),
                      Expanded(
                        child: Container(
                          height: widget.boxHeight,
                          alignment: Alignment.center,
                          decoration: _fieldBox(
                            focused: _focus.hasFocus && i == code.length.clamp(0, widget.length - 1),
                            error: error,
                          ),
                          child: Text(
                            i < code.length ? code[i] : '',
                            style: SaathiType.amountXL.copyWith(
                              fontSize: widget.boxHeight * 0.46,
                              color: SaathiColors.ink,
                            ),
                          ),
                        ),
                      ),
                    ],
                  ],
                ),
              ),
            ),
            Positioned.fill(
              child: Semantics(
                label: widget.semanticLabel,
                textField: true,
                child: TextField(
                  controller: _controller,
                  focusNode: _focus,
                  autofocus: widget.autofocus,
                  enabled: widget.enabled,
                  keyboardType: TextInputType.number,
                  autofillHints: const [AutofillHints.oneTimeCode],
                  inputFormatters: [
                    FilteringTextInputFormatter.digitsOnly,
                    LengthLimitingTextInputFormatter(widget.length),
                  ],
                  showCursor: false,
                  enableInteractiveSelection: false,
                  style: const TextStyle(color: Colors.transparent, fontSize: 1),
                  decoration: const InputDecoration.collapsed(hintText: null),
                  onChanged: _changed,
                ),
              ),
            ),
          ],
        ),
        if (widget.errorText != null) ...[
          const SizedBox(height: SaathiSpace.m),
          Text(
            widget.errorText!,
            style: SaathiType.of(context, SaathiType.label).copyWith(fontSize: 14, color: SaathiColors.redInk),
          ),
        ],
      ],
    );
  }
}
