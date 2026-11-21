import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';

/// Keeps sensitive screens out of screenshots, screen recordings and the recent-apps preview (Android
/// FLAG_SECURE, set by MainActivity). Nested secure screens keep the flag until the last one closes.
class SecureScreen extends StatefulWidget {
  const SecureScreen({super.key, required this.child});

  final Widget child;

  static const channel = MethodChannel('in.finsaathi.app/secure_window');
  static int _depth = 0;

  static Future<void> _apply(bool secure) async {
    try {
      await channel.invokeMethod<void>('setSecure', secure);
    } on MissingPluginException {
      // iOS and tests: no window flag to set.
    } on PlatformException {
      // Leave the screen usable even if the flag could not be set.
    }
  }

  @override
  State<SecureScreen> createState() => _SecureScreenState();
}

class _SecureScreenState extends State<SecureScreen> {
  @override
  void initState() {
    super.initState();
    if (SecureScreen._depth++ == 0) SecureScreen._apply(true);
  }

  @override
  void dispose() {
    if (--SecureScreen._depth == 0) SecureScreen._apply(false);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
