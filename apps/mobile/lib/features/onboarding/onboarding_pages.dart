// First run (design system §8; docs/Design/saathi-auth-and-onboarding.html, mobile/*): welcome, language, phone
// number, code, link accounts, all set — with ProgressDashes over four steps. New users also add a name and city
// after the code. Money SOS works whether or not accounts are linked.

import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_svg/flutter_svg.dart';
import 'package:go_router/go_router.dart';

import '../../api/models.dart';
import '../../ds/ds.dart';
import '../../state/providers.dart';
import '../../state/session.dart';
import '../../state/settings.dart';
import '../../theme/tokens.dart';
import '../../widgets/common.dart';
import '../demo/demo_widgets.dart';

const _steps = 4;

/// Rahul's synthetic number in data/fixtures/rahul/scenario.json (+91 0..., which no real phone can have).
const rahulDemoPhone = '0000000101';

/// Priya's synthetic number, the coach persona of POST /dev/seed/priya (README).
const priyaDemoPhone = '0000000301';

class SplashPage extends StatelessWidget {
  const SplashPage({super.key});

  @override
  Widget build(BuildContext context) => const Scaffold(
    backgroundColor: SaathiColors.night,
    body: Center(child: CircularProgressIndicator(color: SaathiColors.cyan)),
  );
}

// --- layout -----------------------------------------------------------------------------------------------------

/// A day onboarding step: back (when there is one), the progress dashes, a 36px display title, a line of
/// explanation, the content, and the actions pinned to the bottom (the page scrolls when it doesn't fit).
class _Step extends StatelessWidget {
  const _Step({
    required this.step,
    required this.title,
    required this.children,
    this.body,
    this.actions = const [],
    this.onBack,
    this.leading,
  });

  final int step;
  final String title;
  final Widget? body;

  /// Shown above the title (the all-set check mark).
  final Widget? leading;
  final List<Widget> children;
  final List<Widget> actions;
  final VoidCallback? onBack;

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Scaffold(
      backgroundColor: SaathiColors.paper,
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(22, 8, 22, 24),
              sliver: SliverFillRemaining(
                hasScrollBody: false,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    SizedBox(
                      height: kMinTouchTarget,
                      child: Row(
                        children: [
                          if (onBack != null) ...[
                            IconButton(
                              onPressed: onBack,
                              tooltip: MaterialLocalizations.of(context).backButtonTooltip,
                              icon: const SaathiIcon(SaathiIcons.chevronLeft, color: SaathiColors.ink),
                              padding: EdgeInsets.zero,
                            ),
                            const SizedBox(width: SaathiSpace.xs),
                          ],
                          ProgressDashes(total: _steps, current: step, semanticLabel: l10n.obStepOf(step, _steps)),
                        ],
                      ),
                    ),
                    const SizedBox(height: 20),
                    if (leading != null) ...[leading!, const SizedBox(height: 26)],
                    Semantics(
                      header: true,
                      child: Text(
                        title,
                        style: SaathiType.of(context, SaathiType.displayL).copyWith(fontSize: 36, height: 1.05),
                      ),
                    ),
                    if (body != null) ...[
                      const SizedBox(height: SaathiSpace.s),
                      DefaultTextStyle.merge(
                        style: SaathiType.of(
                          context,
                          SaathiType.body,
                        ).copyWith(fontSize: 15, color: SaathiColors.slate, height: 1.5),
                        child: body!,
                      ),
                    ],
                    const SizedBox(height: 20),
                    ...children,
                    const Spacer(),
                    if (actions.isNotEmpty) ...[const SizedBox(height: SaathiSpace.l), ...actions],
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

Widget _gap([double height = SaathiSpace.s]) => SizedBox(height: height);

// --- 1. welcome (night) -----------------------------------------------------------------------------------------

class WelcomePage extends StatelessWidget {
  const WelcomePage({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return Scaffold(
      backgroundColor: SaathiColors.night,
      body: SafeArea(
        child: CustomScrollView(
          slivers: [
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(22, 12, 22, 24),
              sliver: SliverFillRemaining(
                hasScrollBody: false,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const Align(alignment: Alignment.centerLeft, child: _Logo()),
                    const Spacer(),
                    const SizedBox(height: SaathiSpace.xl),
                    const Align(alignment: Alignment.centerLeft, child: _SosOrb()),
                    const SizedBox(height: 28),
                    Semantics(
                      header: true,
                      child: Text(
                        l10n.obWelcomeTitle,
                        style: SaathiType.of(
                          context,
                          SaathiType.displayL,
                        ).copyWith(fontSize: 46, height: 0.95, fontWeight: FontWeight.w700, color: Colors.white),
                      ),
                    ),
                    const SizedBox(height: SaathiSpace.m),
                    Text(
                      l10n.obWelcomeBody,
                      style: SaathiType.of(
                        context,
                        SaathiType.body,
                      ).copyWith(fontSize: 16, height: 1.45, color: SaathiColors.onNightBody),
                    ),
                    const SizedBox(height: SaathiSpace.xl),
                    SaathiButton(
                      label: l10n.obGetStarted,
                      variant: SaathiButtonVariant.cyan,
                      onPressed: () => context.go('/onboarding/language'),
                    ),
                    _gap(10),
                    SaathiButton(
                      label: l10n.obHaveAccount,
                      variant: SaathiButtonVariant.ghostNight,
                      onPressed: () => context.go('/onboarding/phone'),
                    ),
                    _gap(SaathiSpace.l),
                    const TryDemoButton(night: true),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// The official logo (docs/Design/finsaathi-logo.svg), reversed to white for the night screen as the brand sheet asks.
class _Logo extends StatelessWidget {
  const _Logo();

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'FinSaathi',
    excludeSemantics: true,
    child: SvgPicture.asset('assets/brand/finsaathi-logo-white.svg', height: 32, width: 32 * 973 / 196),
  );
}

/// The glowing SOS orb of the welcome screen: still, so it never competes with the words.
class _SosOrb extends StatelessWidget {
  const _SosOrb();

  @override
  Widget build(BuildContext context) => ExcludeSemantics(
    child: Container(
      width: 128,
      height: 128,
      margin: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: SaathiColors.cyan.withValues(alpha: 0.35)),
        boxShadow: [
          BoxShadow(color: SaathiColors.cyan.withValues(alpha: 0.06), spreadRadius: 20),
          BoxShadow(color: SaathiColors.cyan.withValues(alpha: 0.03), spreadRadius: 40),
        ],
      ),
      alignment: Alignment.center,
      child: Container(
        width: 80,
        height: 80,
        decoration: BoxDecoration(
          color: SaathiColors.red,
          shape: BoxShape.circle,
          boxShadow: [BoxShadow(color: SaathiColors.red.withValues(alpha: 0.45), blurRadius: 50)],
        ),
        alignment: Alignment.center,
        child: const SaathiIcon(SaathiIcons.mic, size: 32, color: Colors.white),
      ),
    ),
  );
}

// --- 2. language (step 1 of 4) ----------------------------------------------------------------------------------

class LanguagePage extends ConsumerWidget {
  const LanguagePage({super.key});

  /// Native script first, the English name second (§8).
  static const _english = {'hi': 'Hindi', 'mr': 'Marathi'};

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final current = ref.watch(settingsProvider).locale;
    final names = {'en': l10n.languageEnglish, 'hi': 'हिंदी', 'mr': 'मराठी'};
    return _Step(
      step: 1,
      title: l10n.obLanguageTitle,
      body: Text(l10n.obLanguageBody),
      onBack: () => context.go('/welcome'),
      actions: [SaathiButton(label: l10n.continueLabel, onPressed: () => context.go('/onboarding/phone'))],
      children: [
        for (final code in supportedLanguages)
          Padding(
            padding: const EdgeInsets.only(top: 10),
            child: _LanguageOption(
              native: names[code]!,
              english: _english[code],
              languageCode: code,
              selected: code == current,
              // The screens switch straight away, so the rest of sign-up is in the chosen language.
              onTap: () => ref.read(settingsProvider.notifier).setLocale(code),
            ),
          ),
      ],
    );
  }
}

class _LanguageOption extends StatelessWidget {
  const _LanguageOption({
    required this.native,
    required this.english,
    required this.languageCode,
    required this.selected,
    required this.onTap,
  });

  final String native;
  final String? english;
  final String languageCode;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      inMutuallyExclusiveGroup: true,
      checked: selected,
      button: true,
      label: english == null ? native : '$native, $english',
      excludeSemantics: true,
      child: Material(
        color: selected ? const Color(0xFFF3FAFE) : Colors.white,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(SaathiRadius.card),
          side: BorderSide(color: selected ? SaathiColors.cyanInk : SaathiColors.mist, width: 1.5),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(SaathiRadius.card),
          onTap: onTap,
          child: Container(
            constraints: const BoxConstraints(minHeight: 64),
            padding: const EdgeInsets.symmetric(horizontal: 18, vertical: SaathiSpace.m),
            child: Row(
              children: [
                Text(
                  native,
                  locale: Locale(languageCode),
                  style: SaathiType.titleM.copyWith(fontSize: 17, color: SaathiColors.ink),
                ),
                if (english != null) ...[
                  const SizedBox(width: SaathiSpace.s),
                  Text(english!, style: SaathiType.label.copyWith(color: SaathiColors.slate)),
                ],
                const Spacer(),
                AnimatedContainer(
                  duration: const Duration(milliseconds: 150),
                  width: 22,
                  height: 22,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    border: Border.all(
                      color: selected ? SaathiColors.cyanInk : SaathiColors.mist,
                      width: selected ? 7 : 2,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// --- 3. phone number (step 2 of 4) ------------------------------------------------------------------------------

/// Words for a failed sign-in call; the codes are the API's (services/saathi_api/routers/auth.py).
String _signInFailure(BuildContext context, Object error, {required bool sending}) {
  final l10n = context.l10n;
  if (error is! ApiException) return l10n.errorGeneric;
  if (error.offline) return l10n.offline;
  final minutes = ((error.retryAfter ?? 60) / 60).ceil().clamp(1, 1440);
  return switch (error.code) {
    'otp_wrong' => l10n.obCodeWrong,
    'otp_locked' => l10n.obLocked(minutes),
    'otp_expired' => l10n.obCodeExpired,
    'otp_missing' => l10n.obCodeMissing,
    _ when error.status == 429 => sending ? l10n.obTooManyCodes(minutes) : l10n.obLocked(minutes),
    _ when error.status == 422 => l10n.phoneInvalid,
    _ => error.message,
  };
}

class PhonePage extends ConsumerStatefulWidget {
  const PhonePage({super.key});

  @override
  ConsumerState<PhonePage> createState() => _PhonePageState();
}

class _PhonePageState extends ConsumerState<PhonePage> {
  var _digits = '';
  var _fieldKey = UniqueKey();
  String? _error;
  bool _busy = false;

  Future<void> _send() async {
    if (_busy) return;
    if (_digits.length != 10) {
      setState(() => _error = context.l10n.phoneInvalid);
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final sent = await ref.read(sessionProvider.notifier).requestOtp(_digits);
      if (mounted) await context.push('/onboarding/otp?phone=$_digits&wait=${sent.resendAfterSeconds}');
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = _signInFailure(context, error, sending: true));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  /// Demo builds: load a synthetic scenario (it replaces any earlier copy) and fill in the persona's number.
  Future<void> _loadDemo(Future<void> Function() seed, String phone) async {
    setState(() => _busy = true);
    try {
      await seed();
      if (!mounted) return;
      _fill(phone);
      showMessage(context, context.l10n.demoDone);
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _fill(String phone) => setState(() {
    _digits = phone;
    _fieldKey = UniqueKey();
  });

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final api = ref.read(apiProvider);
    return _Step(
      step: 2,
      title: l10n.phoneTitle,
      body: Text(l10n.obPhoneBody),
      onBack: () => context.go(ref.read(settingsProvider).languageChosen ? '/onboarding/language' : '/welcome'),
      actions: [
        SaathiButton(label: l10n.sendCode, onPressed: _busy ? null : _send),
        _gap(SaathiSpace.m),
        const TryDemoButton(),
        if (ref.watch(configProvider).demoTools) ...[
          TextButton(
            onPressed: _busy ? null : () => _loadDemo(api.seedRahul, rahulDemoPhone),
            child: Text(l10n.seedRahul),
          ),
          TextButton(
            onPressed: _busy ? null : () => _loadDemo(api.seedPriya, priyaDemoPhone),
            child: Text(l10n.coachSeedPriya),
          ),
          // Quick sign-in: Priya's number, then the code (123456 outside production).
          TextButton(
            onPressed: _busy
                ? null
                : () {
                    _fill(priyaDemoPhone);
                    _send();
                  },
            child: Text(l10n.coachSignInPriya),
          ),
        ],
      ],
      children: [
        PhoneField(
          key: _fieldKey,
          label: l10n.phoneHint,
          initial: _digits,
          errorText: _error,
          autofocus: true,
          onChanged: (digits) => setState(() {
            _digits = digits;
            _error = null;
          }),
        ),
      ],
    );
  }
}

// --- 4. code (step 2 of 4) --------------------------------------------------------------------------------------

class OtpPage extends ConsumerStatefulWidget {
  const OtpPage({super.key, required this.phone, this.resendAfterSeconds = 30});

  final String phone;
  final int resendAfterSeconds;

  @override
  ConsumerState<OtpPage> createState() => _OtpPageState();
}

class _OtpPageState extends ConsumerState<OtpPage> {
  final _otp = GlobalKey<OtpInputState>();
  StreamSubscription<String>? _sms;
  Timer? _ticker;
  late int _resendIn = widget.resendAfterSeconds;
  int _lockedFor = 0;
  String? _error;
  bool _codeError = false;
  String? _notice;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _tick();
    // Android: the code arrives with the user's consent and fills the boxes, which verifies it.
    _sms = ref.read(smsCodeReaderProvider).codes().listen((code) => _otp.currentState?.fill(code));
  }

  @override
  void dispose() {
    _sms?.cancel();
    _ticker?.cancel();
    super.dispose();
  }

  /// One timer for the resend countdown and the lockout; it stops once both reach zero.
  void _tick() {
    _ticker?.cancel();
    if (_resendIn <= 0 && _lockedFor <= 0) return;
    _ticker = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (!mounted) return timer.cancel();
      setState(() {
        if (_resendIn > 0) _resendIn--;
        if (_lockedFor > 0) {
          _lockedFor--;
          if (_lockedFor == 0) _error = null;
        }
      });
      if (_resendIn <= 0 && _lockedFor <= 0) timer.cancel();
    });
  }

  Future<void> _verify(String code) async {
    if (_busy || _lockedFor > 0) return;
    if (code.length != 6) {
      setState(() {
        _error = context.l10n.obCodeIncomplete;
        _codeError = true;
      });
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      // The router moves on once the session is signed in: to "About you" for a new user, else Home.
      await ref.read(sessionProvider.notifier).verifyOtp(widget.phone, code);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = _signInFailure(context, error, sending: false);
        _codeError = error.code == 'otp_wrong';
        if (error.code == 'otp_locked' || error.status == 429) {
          _lockedFor = error.retryAfter ?? 600;
          _otp.currentState?.clear();
        }
        // A dead code can't be retried: offer a new one straight away.
        if (error.code == 'otp_expired' || error.code == 'otp_missing') _resendIn = 0;
      });
      _tick();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _resend() async {
    setState(() {
      _busy = true;
      _error = null;
      _notice = null;
    });
    try {
      final sent = await ref.read(sessionProvider.notifier).requestOtp(widget.phone);
      if (!mounted) return;
      _otp.currentState?.clear();
      setState(() {
        _resendIn = sent.resendAfterSeconds;
        _codeError = false;
        _notice = context.l10n.obResent;
      });
      _tick();
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() {
        _error = _signInFailure(context, error, sending: true);
        if (error.code == 'otp_locked') _lockedFor = error.retryAfter ?? 600;
      });
      _tick();
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _change() => context.canPop() ? context.pop() : context.go('/onboarding/phone');

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    final locked = _lockedFor > 0;
    final minutes = (_lockedFor / 60).ceil();
    final error = locked ? l10n.obLocked(minutes) : _error;
    final time = '${_resendIn ~/ 60}:${(_resendIn % 60).toString().padLeft(2, '0')}';
    final slate = SaathiType.of(context, SaathiType.label).copyWith(fontSize: 13.5, color: SaathiColors.slate);
    return _Step(
      step: 2,
      title: l10n.otpTitle,
      onBack: _change,
      body: Wrap(
        crossAxisAlignment: WrapCrossAlignment.center,
        children: [
          Text.rich(
            TextSpan(
              children: [
                for (final (i, part) in l10n.obSentTo('\u0000').split('\u0000').indexed) ...[
                  if (i > 0)
                    TextSpan(
                      text: '+91 ${formatPhone(widget.phone)}',
                      style: const TextStyle(color: SaathiColors.ink, fontWeight: FontWeight.w700),
                    ),
                  TextSpan(text: part),
                ],
              ],
            ),
          ),
          const SizedBox(width: SaathiSpace.xs),
          TextButton(
            onPressed: _change,
            style: TextButton.styleFrom(
              foregroundColor: SaathiColors.cyanInk,
              padding: const EdgeInsets.symmetric(horizontal: SaathiSpace.s),
              minimumSize: const Size(kMinTouchTarget, kMinTouchTarget),
              textStyle: SaathiType.titleM.copyWith(fontSize: 15),
            ),
            child: Text(l10n.obChange),
          ),
        ],
      ),
      actions: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: SaathiSpace.m),
          decoration: BoxDecoration(color: SaathiColors.amberWash, borderRadius: BorderRadius.circular(14)),
          child: Text(
            l10n.obNeverShare,
            style: SaathiType.label.copyWith(fontSize: 13.5, color: SaathiColors.amberInk, height: 1.45),
          ),
        ),
        _gap(SaathiSpace.m),
        SaathiButton(
          label: l10n.verify,
          onPressed: _busy || locked ? null : () => _verify(_otp.currentState?.code ?? ''),
        ),
      ],
      children: [
        OtpInput(
          key: _otp,
          semanticLabel: l10n.otpTitle,
          autofocus: true,
          enabled: !locked,
          errorText: _codeError ? error : null,
          onChanged: (_) {
            if (_codeError || (_error != null && !locked)) {
              setState(() {
                _codeError = false;
                _error = null;
              });
            }
          },
          onCompleted: _verify,
        ),
        if (error != null && !_codeError) ...[
          _gap(SaathiSpace.m),
          Semantics(
            liveRegion: true,
            child: Text(
              error,
              style: SaathiType.of(context, SaathiType.label).copyWith(fontSize: 14, color: SaathiColors.redInk),
            ),
          ),
        ],
        _gap(SaathiSpace.m),
        if (!locked)
          Align(
            alignment: Alignment.centerLeft,
            child: _resendIn > 0
                ? Text(l10n.obResendIn(time), style: slate.copyWith(fontFeatures: SaathiType.tabular))
                : TextButton(
                    onPressed: _busy ? null : _resend,
                    style: TextButton.styleFrom(
                      foregroundColor: SaathiColors.cyanInk,
                      padding: EdgeInsets.zero,
                      minimumSize: const Size(kMinTouchTarget, kMinTouchTarget),
                      textStyle: SaathiType.titleM.copyWith(fontSize: 14.5),
                    ),
                    child: Text(l10n.obResend),
                  ),
          ),
        if (_notice != null)
          Semantics(
            liveRegion: true,
            child: Text(_notice!, style: slate.copyWith(color: SaathiColors.greenInk)),
          ),
        if (ref.watch(configProvider).demoTools) ...[
          _gap(SaathiSpace.m),
          Text(l10n.otpDemoHint, style: slate.copyWith(color: SaathiColors.amberInk)),
        ],
      ],
    );
  }
}

// --- new users: about you (still step 2) ------------------------------------------------------------------------

class ProfilePage extends ConsumerStatefulWidget {
  const ProfilePage({super.key});

  @override
  ConsumerState<ProfilePage> createState() => _ProfilePageState();
}

class _ProfilePageState extends ConsumerState<ProfilePage> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _name;
  late final TextEditingController _city;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final me = ref.read(sessionProvider).me;
    _name = TextEditingController(text: me?.name ?? '');
    _city = TextEditingController(text: me?.city ?? '');
  }

  @override
  void dispose() {
    _name.dispose();
    _city.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      await ref.read(sessionProvider.notifier).saveProfile(name: _name.text, city: _city.text);
      if (mounted) context.go('/onboarding/link');
    } on ApiException catch (error) {
      if (mounted) showMessage(context, messageFor(context, error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    String? required(String? value) => (value ?? '').trim().length < 2 ? l10n.fieldRequired : null;
    return _Step(
      step: 2,
      title: l10n.profileTitle,
      body: Text(l10n.obProfileBody),
      actions: [SaathiButton(label: l10n.continueLabel, onPressed: _busy ? null : _save)],
      children: [
        Form(
          key: _form,
          child: Column(
            children: [
              TextFormField(
                controller: _name,
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.name],
                decoration: InputDecoration(labelText: l10n.nameLabel),
                validator: required,
              ),
              const SizedBox(height: SaathiSpace.l),
              TextFormField(
                controller: _city,
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.addressCity],
                decoration: InputDecoration(labelText: l10n.cityLabel),
                validator: required,
                onFieldSubmitted: (_) => _save(),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

// --- 5. link accounts (step 3 of 4) -----------------------------------------------------------------------------

/// Shows the Account Aggregator's own page at [url] and resolves true when the AA sends the user back approved
/// (ConsentWebViewPage). Tests replace it, since there is no web view there.
typedef AaApproval = Future<bool> Function(BuildContext context, String url);

final aaApprovalProvider = Provider<AaApproval>(
  (ref) =>
      (context, url) async => await context.push<bool>('/consent-approval', extra: url) ?? false,
);

/// Opens the Account Aggregator's consent screen for [template] (spec §5.4) and returns whether the user approved
/// it there. Consents and the readiness score refresh either way.
Future<bool> linkAccounts(BuildContext context, WidgetRef ref, {String template = 'cashflow_alerts'}) async {
  var approved = false;
  try {
    final created = await ref.read(apiProvider).createConsent(template);
    if (context.mounted) approved = await ref.read(aaApprovalProvider)(context, created.redirectUrl);
  } on ApiException catch (error) {
    if (context.mounted) showMessage(context, messageFor(context, error));
  }
  ref
    ..invalidate(consentsProvider)
    ..invalidate(readinessProvider);
  return approved;
}

class LinkAccountsPage extends ConsumerStatefulWidget {
  const LinkAccountsPage({super.key});

  @override
  ConsumerState<LinkAccountsPage> createState() => _LinkAccountsPageState();
}

class _LinkAccountsPageState extends ConsumerState<LinkAccountsPage> {
  bool _busy = false;

  Future<void> _link() async {
    setState(() => _busy = true);
    final approved = await linkAccounts(context, ref);
    if (!mounted) return;
    setState(() => _busy = false);
    if (approved) {
      context.go('/onboarding/all-set');
    } else {
      showMessage(context, context.l10n.obLinkNotDone);
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = context.l10n;
    return _Step(
      step: 3,
      title: l10n.obLinkTitle,
      body: Text(l10n.obLinkBody),
      actions: [
        Text(
          l10n.obLinkSosNote,
          textAlign: TextAlign.center,
          style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate),
        ),
        _gap(SaathiSpace.m),
        SaathiButton(label: l10n.obLinkAction, onPressed: _busy ? null : _link),
        _gap(),
        TextButton(
          onPressed: _busy ? null : () => context.go('/onboarding/all-set'),
          style: TextButton.styleFrom(
            foregroundColor: SaathiColors.slate,
            minimumSize: const Size.fromHeight(kMinTouchTarget),
            textStyle: SaathiType.button,
          ),
          child: Text(l10n.skipForNow),
        ),
      ],
      children: [
        Container(
          padding: const EdgeInsets.all(18),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(SaathiRadius.panel),
            border: Border.all(color: SaathiColors.mist),
          ),
          child: Column(
            children: [
              _Reassurance(icon: SaathiIcons.key, title: l10n.obLink1Title, body: l10n.obLink1Body),
              _gap(SaathiSpace.l),
              _Reassurance(icon: SaathiIcons.lock, title: l10n.obLink2Title, body: l10n.obLink2Body),
              _gap(SaathiSpace.l),
              _Reassurance(icon: SaathiIcons.bank, title: l10n.obLink3Title, body: l10n.obLink3Body),
            ],
          ),
        ),
      ],
    );
  }
}

class _Reassurance extends StatelessWidget {
  const _Reassurance({required this.icon, required this.title, required this.body});

  final String icon;
  final String title;
  final String body;

  @override
  Widget build(BuildContext context) => MergeSemantics(
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding: const EdgeInsets.only(top: 2),
          child: SaathiIcon(icon, color: SaathiColors.cyanInk),
        ),
        const SizedBox(width: SaathiSpace.m),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: SaathiType.of(context, SaathiType.titleM).copyWith(color: SaathiColors.ink)),
              Text(body, style: SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate)),
            ],
          ),
        ),
      ],
    ),
  );
}

// --- 6. all set (step 4 of 4) -----------------------------------------------------------------------------------

class AllSetPage extends ConsumerWidget {
  const AllSetPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = context.l10n;
    final me = ref.watch(sessionProvider).me;
    final consents = ref.watch(consentsProvider).value ?? const [];
    final linked = consents.any((consent) => consent.status == 'ACTIVE' || consent.status == 'PENDING');
    final settings = ref.watch(settingsProvider);
    final label = SaathiType.of(context, SaathiType.label).copyWith(color: SaathiColors.slate);
    return _Step(
      step: 4,
      leading: Align(
        alignment: Alignment.centerLeft,
        child: Container(
          width: 72,
          height: 72,
          decoration: const BoxDecoration(color: SaathiColors.green, shape: BoxShape.circle),
          alignment: Alignment.center,
          child: const SaathiIcon(SaathiIcons.check, size: 34, strokeWidth: 2.6, color: Colors.white),
        ),
      ),
      title: l10n.obAllSetTitle(me?.firstName ?? ''),
      body: Text(linked ? l10n.obAllSetLinked : l10n.obAllSetSkipped),
      actions: [SaathiButton(label: l10n.obGoHome, onPressed: () => context.go('/home'))],
      children: [
        Container(
          padding: const EdgeInsets.all(SaathiSpace.l),
          decoration: BoxDecoration(
            color: Colors.white,
            borderRadius: BorderRadius.circular(SaathiRadius.panel),
            border: Border.all(color: SaathiColors.mist),
          ),
          child: linked
              ? AsyncView<Readiness>(
                  value: ref.watch(readinessProvider),
                  onRetry: () => ref.invalidate(readinessProvider),
                  builder: (readiness) => Row(
                    children: [
                      ReadinessRing(score: readiness.score, size: 72, semanticLabel: l10n.obScoreOf(readiness.score)),
                      const SizedBox(width: SaathiSpace.l),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              l10n.obScoreOf(readiness.score),
                              style: SaathiType.of(context, SaathiType.titleM).copyWith(fontSize: 16),
                            ),
                            if (readiness.fixes.isNotEmpty)
                              Text(l10n.obTopFix(readiness.fixes.first.text), style: label),
                          ],
                        ),
                      ),
                    ],
                  ),
                )
              : Row(
                  children: [
                    ReadinessRing(score: null, size: 72, semanticLabel: l10n.obScoreLater),
                    const SizedBox(width: SaathiSpace.l),
                    Expanded(child: Text(l10n.obScoreLater, style: label)),
                  ],
                ),
        ),
        _gap(SaathiSpace.m),
        Row(
          children: [
            const SaathiIcon(SaathiIcons.fingerprint, color: SaathiColors.cyanInk),
            const SizedBox(width: 10),
            Expanded(child: Text(l10n.obFingerprint, style: label.copyWith(fontSize: 14))),
            SaathiToggle(
              value: settings.biometricLock,
              label: l10n.obFingerprint,
              onChanged: (on) => ref.read(settingsProvider.notifier).setBiometricLock(on),
            ),
          ],
        ),
      ],
    );
  }
}
