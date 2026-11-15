import 'package:intl/intl.dart';

final _decimal = RegExp(r'^-?\d+(\.\d+)?$');

/// Formats a rupee amount the API sent as a decimal string ("160000.00") with Indian grouping: ₹1,60,000.
///
/// Works on the digits of the string, never through floating point: the app displays amounts, it does not
/// calculate them. Paise are shown only when non-zero. Anything that is not a plain decimal is returned as is.
String formatInr(Object? amount) {
  if (amount == null) return '—';
  var text = amount.toString().trim();
  if (!_decimal.hasMatch(text)) return text;
  final negative = text.startsWith('-');
  if (negative) text = text.substring(1);
  final parts = text.split('.');
  final whole = parts[0].replaceFirst(RegExp(r'^0+(?=\d)'), '');
  final paise = parts.length > 1 ? parts[1].padRight(2, '0').substring(0, 2) : '00';
  return '${negative ? '-' : ''}₹${_groupIndian(whole)}${paise == '00' ? '' : '.$paise'}';
}

/// A ratio the API sent as a decimal string ("0.337") as a percentage ("33.7%"), by moving the decimal point in the
/// string rather than multiplying. Anything that is not a plain decimal is returned as is.
String formatRatioPct(Object? ratio) {
  if (ratio == null) return '—';
  var text = ratio.toString().trim();
  if (!_decimal.hasMatch(text)) return text;
  final negative = text.startsWith('-');
  if (negative) text = text.substring(1);
  final parts = text.split('.');
  final fraction = (parts.length > 1 ? parts[1] : '').padRight(2, '0');
  final whole = '${parts[0]}${fraction.substring(0, 2)}'.replaceFirst(RegExp(r'^0+(?=\d)'), '');
  final rest = fraction.substring(2).replaceFirst(RegExp(r'0+$'), '');
  return '${negative ? '-' : ''}$whole${rest.isEmpty ? '' : '.$rest'}%';
}

String _groupIndian(String digits) {
  if (digits.length <= 3) return digits;
  final lastThree = digits.substring(digits.length - 3);
  var rest = digits.substring(0, digits.length - 3);
  final groups = <String>[];
  while (rest.length > 2) {
    groups.insert(0, rest.substring(rest.length - 2));
    rest = rest.substring(0, rest.length - 2);
  }
  if (rest.isNotEmpty) groups.insert(0, rest);
  return '${groups.join(',')},$lastThree';
}

/// "9 Dec 2026" in the user's language.
String formatDate(DateTime when, String locale) => DateFormat.yMMMd(locale).format(when.toLocal());

/// "9 Dec, 2:10 am" in the user's language.
String formatDateTime(DateTime when, String locale) =>
    '${DateFormat.MMMd(locale).format(when.toLocal())}, ${DateFormat.jm(locale).format(when.toLocal())}';

/// Dates the API sends without a time ("2026-12-14") are calendar dates, not instants.
DateTime parseDay(String isoDate) {
  final parts = isoDate.split('-').map(int.parse).toList();
  return DateTime(parts[0], parts[1], parts[2]);
}

String formatDay(String isoDate, String locale) => DateFormat.yMMMd(locale).format(parseDay(isoDate));

/// "2027-06" as "June 2027" in the user's language.
String formatMonth(String isoMonth, String locale) {
  final parts = isoMonth.split('-').map(int.parse).toList();
  return DateFormat.yMMMM(locale).format(DateTime(parts[0], parts[1]));
}
