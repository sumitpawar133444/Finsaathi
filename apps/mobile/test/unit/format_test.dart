import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:saathi/core/format.dart';

void main() {
  setUpAll(() => initializeDateFormatting('en'));

  test('rupees use Indian grouping, with paise only when there are some', () {
    expect(formatInr('160000.00'), '₹1,60,000');
    expect(formatInr('110000.00'), '₹1,10,000');
    expect(formatInr('20000.00'), '₹20,000');
    expect(formatInr('30000'), '₹30,000');
    expect(formatInr('4400.00'), '₹4,400');
    expect(formatInr('100'), '₹100');
    expect(formatInr('0'), '₹0');
    expect(formatInr('1234567.50'), '₹12,34,567.50');
    expect(formatInr('10000000.00'), '₹1,00,00,000');
    expect(formatInr('0099.5'), '₹99.50');
    expect(formatInr('-500.00'), '-₹500');
  });

  test('anything that is not a plain decimal is shown as sent', () {
    expect(formatInr(null), '—');
    expect(formatInr('₹1,60,000'), '₹1,60,000');
    expect(formatInr('n/a'), 'n/a');
  });

  test('ratios read as percentages by moving the decimal point in the string, not by multiplying', () {
    expect(formatRatioPct('0.300'), '30%');
    expect(formatRatioPct('0.337'), '33.7%');
    expect(formatRatioPct('0.3195'), '31.95%');
    expect(formatRatioPct('0.05'), '5%');
    expect(formatRatioPct('0.001'), '0.1%');
    expect(formatRatioPct('1'), '100%');
    expect(formatRatioPct('1.250'), '125%');
    expect(formatRatioPct('0'), '0%');
    expect(formatRatioPct('-0.02'), '-2%');
    expect(formatRatioPct(null), '—');
    expect(formatRatioPct('n/a'), 'n/a');
  });

  test('calendar dates from the API are not shifted by time zones', () {
    expect(parseDay('2026-12-14'), DateTime(2026, 12, 14));
    expect(formatDay('2026-12-14', 'en'), 'Dec 14, 2026');
  });
}
