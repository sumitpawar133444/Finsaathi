import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../state/app_lock.dart';
import '../state/session.dart';
import '../theme/tokens.dart';
import 'common.dart';

/// Covers the app with a lock screen when [appLockProvider] says so, and re-locks after time in the background.
class AppLockGate extends ConsumerStatefulWidget {
  const AppLockGate({super.key, required this.child});

  final Widget child;

  @override
  ConsumerState<AppLockGate> createState() => _AppLockGateState();
}

class _AppLockGateState extends ConsumerState<AppLockGate> with WidgetsBindingObserver {
  DateTime? _backgroundSince;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused) {
      _backgroundSince = DateTime.now();
    } else if (state == AppLifecycleState.resumed && _backgroundSince != null) {
      if (DateTime.now().difference(_backgroundSince!) >= AppLockController.relockAfter) {
        ref.read(appLockProvider.notifier).lock();
      }
      _backgroundSince = null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final locked = ref.watch(appLockProvider) && ref.watch(sessionProvider.select((s) => s.signedIn));
    return Stack(
      children: [
        // Hidden from screen readers and touch while locked.
        ExcludeSemantics(
          excluding: locked,
          child: AbsorbPointer(absorbing: locked, child: widget.child),
        ),
        if (locked) const Positioned.fill(child: _LockScreen()),
      ],
    );
  }
}

class _LockScreen extends ConsumerStatefulWidget {
  const _LockScreen();

  @override
  ConsumerState<_LockScreen> createState() => _LockScreenState();
}

class _LockScreenState extends ConsumerState<_LockScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _unlock());
  }

  Future<void> _unlock() async {
    if (!mounted) return;
    await ref.read(appLockProvider.notifier).unlock(context.l10n.lockedTitle);
  }

  @override
  Widget build(BuildContext context) => Material(
    color: SaathiColors.navy,
    child: SafeArea(
      child: Center(
        child: Padding(
          padding: const EdgeInsets.all(SaathiSpace.xl),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.lock_outline, size: 56, color: SaathiColors.white),
              const SizedBox(height: SaathiSpace.l),
              Text(
                context.l10n.lockedTitle,
                style: Theme.of(context).textTheme.headlineSmall?.copyWith(color: SaathiColors.white),
              ),
              const SizedBox(height: SaathiSpace.xl),
              FilledButton.icon(
                onPressed: _unlock,
                icon: const Icon(Icons.fingerprint),
                label: Text(context.l10n.unlock),
              ),
            ],
          ),
        ),
      ),
    ),
  );
}
