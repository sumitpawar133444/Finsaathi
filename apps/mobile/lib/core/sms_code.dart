import 'dart:async';

import 'package:flutter/services.dart';

/// Reads the sign-in code from the SMS where the phone allows it (design system §8).
///
/// On Android this is Google Play services' SMS User Consent API: when the code arrives, the system asks the user
/// "Allow Saathi to read this message?" and only that one message is shared. No SMS permission is needed.
/// Elsewhere (iOS, or Android without Play services) [codes] stays silent and the keyboard's one-time-code
/// suggestion fills the boxes instead (OtpInput's autofill hint).
abstract interface class SmsCodeReader {
  /// Codes read from incoming SMS while listening. Cancelling the subscription stops listening.
  Stream<String> codes({int length = 6});
}

/// The six-digit code in an SMS, ignoring phone numbers and rupee amounts ("₹1,60,000", "₹150000").
String? codeFrom(String message, {int length = 6}) =>
    RegExp('(?<![\\d₹,.])\\d{$length}(?![\\d,.]\\d|\\d)').firstMatch(message)?.group(0);

class PlatformSmsCodeReader implements SmsCodeReader {
  PlatformSmsCodeReader([MethodChannel? channel]) : _channel = channel ?? const MethodChannel(channelName);

  static const channelName = 'in.finsaathi.app/sms_consent';
  final MethodChannel _channel;

  @override
  Stream<String> codes({int length = 6}) {
    late final StreamController<String> controller;
    controller = StreamController<String>(
      onListen: () async {
        _channel.setMethodCallHandler((call) async {
          if (call.method != 'message' || call.arguments is! String) return;
          final code = codeFrom(call.arguments as String, length: length);
          if (code != null && !controller.isClosed) controller.add(code);
        });
        try {
          await _channel.invokeMethod<bool>('start');
        } on MissingPluginException {
          // Not Android: the keyboard suggestion covers it.
        } on PlatformException {
          // No Play services: same.
        }
      },
      onCancel: () async {
        _channel.setMethodCallHandler(null);
        try {
          await _channel.invokeMethod<void>('stop');
        } on MissingPluginException {
          // Nothing was started.
        } on PlatformException {
          // Already stopped.
        }
        await controller.close();
      },
    );
    return controller.stream;
  }
}
