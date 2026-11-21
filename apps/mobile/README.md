# FinSaathi mobile (Flutter)

The FinSaathi app (Android app ID `in.finsaathi.app`; spec §10): Flutter stable, Riverpod, go_router, dio. It talks
to the 2.0 API in `services/saathi_api`. The in-app assistant is called Saathi.

## Run it

1. Start the API from the repo root: `make api` (port 8200).
2. `make mobile-get`, then `make mobile-run` with an Android emulator open. The app reaches the host as
   `http://10.0.2.2:8200`; pass another `MOBILE_API_URL` for a real phone on the same network.
3. On the sign-in screen of a debug build, tap **Load the Rahul demo data**, send the code, and enter `123456`
   (the dev OTP). **More → Demo tools** moves the fixture clock to each moment in the demo (2 Dec EMI and
   card bill-shock alerts, 9 Dec 2:10 AM family SOS, 15 Dec money owed, 23 Dec appeal, 26 Dec 1:30 AM scam).

Build-time settings (`--dart-define`): `SAATHI_API_URL`, `SAATHI_CERT_PINS` (base64 SHA-256 of the server
certificate; required for production), `SAATHI_HELPLINE` (Human Saathi number; empty hides the call button) and
`SAATHI_DEMO_TOOLS` (show the demo tools in a release build). `make mobile-apk` builds an obfuscated release APK.

## Google Play

- **Signing.** Release builds are signed with the upload key named in `android/key.properties` (git-ignored; copy
  `android/key.properties.example`). Without it, `flutter run --release` falls back to the debug key, and
  `flutter build appbundle` stops with an error.
- **Store build.** `make mobile-aab SAATHI_API_URL=https://… SAATHI_CERT_PINS=… SAATHI_HELPLINE=…` writes
  `build/app/outputs/bundle/release/app-release.aab`. Keep `build/symbols` from each release to read crash traces.
- **Version.** `version:` in `pubspec.yaml`; raise the number after `+` for every upload.
- **Icon and store art.** The adaptive launcher icon is `res/mipmap-anydpi-v26/ic_launcher.xml`. All of it comes
  from the official logo and app icon in `docs/Design/`: `python apps/mobile/store/render_art.py` redraws the
  Android and iOS launcher icons, the logo SVGs of both apps, the website's favicons, `store/icon-512.png` and
  `store/feature-graphic.png`.
- **Account deletion.** More → Delete my account: a code to the phone, then `DELETE /me`. The phone's encrypted
  vault is then wiped (files and key) and the app signs out.
- **Listing, data safety and release steps:** `store/README.md`.

## Screens

| Screen | Where | Notes |
|---|---|---|
| Onboarding | `features/onboarding` | Design system §8, with progress dashes over four steps. Welcome, then language (native script first), phone number and the code. New users then add a name and city. Then link accounts (the Account Aggregator page in a WebView) and all set (first readiness score, fingerprint lock). Skipping the link step leaves Money SOS working |
| Home | `features/home` | Readiness score with top fixes, Money SOS (tap to type, hold to speak), Scam SOS and cashless hospitals, "For you" alerts |
| Scam SOS | `features/fraud` | Suspicious payments with the reasons, one-tap block and report; the result says "blocked" only with the bank's reference, otherwise NOT blocked with steps; call 1930, cybercrime.gov.in, copyable report and bank complaint |
| Cashless hospitals | `features/hospitals` | Network hospitals for your or a family member's policy, cashless first, nearest first; approximate location only, or the city centre |
| SOS | `features/sos` | Voice, text or photo, who it is for, live analysis, plan (cover / pay now / gap with evidence, and Listen to hear it), options, biometric approval |
| Alerts | `features/alerts` | List and detail with suggestions and evidence |
| Consents | `features/consents` | "Your data, your switch": one switch per purpose, turn off or turn everything off; approval in a WebView |
| Family Circle | `features/family` | Members and scope switches, accept with the owner's code, ask to join; moving money is never offered |
| Recover | `features/recover` | Appeals (draft, sources, escalation ladder, approve and send) and money owed (deadline, compensation, dispute) |
| Vault | `features/vault` | Your documents and those shared with you; each is copied to the phone encrypted and opens offline; owners share, unshare and delete |
| Case timeline | `features/timeline` | Live over `WS /ws/cases/{id}`, reconnects, falls back to the encrypted saved copy; pre-authorisation status for hospital cases |
| More | `features/more` | Language, biometric lock, voice with Sarvam AI (on or off), Human Saathi, demo tools, sign out |

Voice (M15): recordings stop at 30 seconds and go to `POST /speech/transcribe` with the app's language as a hint;
**Listen** (`widgets/voice.dart`) on Saathi's chat replies and the SOS plan plays `POST /speech/speak` audio from
memory with `audioplayers`. Before the first voice use a dialog explains that the recording or text goes to Sarvam
AI for processing and that Saathi doesn't store the audio; the answer is kept on the phone and sent with every voice
request.

Strings are in `lib/l10n/app_{en,hi,mr}.arb`; design tokens in `lib/theme/tokens.dart`. Amounts arrive as decimal
strings and are only formatted (`formatInr`, Indian grouping), never calculated in the app.

## Security

- Tokens and the vault key live in the platform keystore (`flutter_secure_storage`); cloud backup is off.
- The app locks on open and after a minute in the background when the biometric lock is on (default), and every
  approval asks for biometrics first. A phone without a screen lock gets an in-app confirmation instead, recorded
  as `tap`, not `biometric`.
- Sensitive screens set Android `FLAG_SECURE` (no screenshots or recent-apps preview).
- Release builds talk only to certificates in `SAATHI_CERT_PINS` and refuse cleartext; debug builds allow HTTP to
  the emulator host only.

## Sign-in code from the SMS

On Android the code step uses Google Play services' **SMS User Consent API**. When the code arrives, the system asks
"Allow Saathi to read this message?". If the user allows it, only that one message is shared and the code fills the
boxes and is checked. No SMS permission is needed.

- The Kotlin side is in `MainActivity.kt` (channel `in.finsaathi.app/sms_consent`); the Dart side is in
  `lib/core/sms_code.dart`. Only Google Play services' own prompt is ever launched.
- On iOS, and on Android without Play services, the keyboard suggests the code from Messages instead (`OtpInput` uses
  the one-time-code autofill hint).
- The step follows the API's rules: a wrong code turns the boxes red, the fifth wrong code locks sign-in for 10
  minutes, and the resend countdown comes from the API (`config/rules/auth.yaml`).

## Android home-screen widget

`android/app/src/main/kotlin/in/finsaathi/app/SosWidgetProvider.kt` draws a red Money SOS button. A tap opens
`saathi://sos?mic=1` through `home_widget`, and the app goes straight to SOS with the microphone listening.

## Tests

`make test-mobile` runs the format check, `flutter analyze` and the tests. The widget tests drive the real screens
against `test/fixtures/api/*.json`, which are real responses from the 2.0 API for the Rahul scenario. Re-capture
them with `make mobile-fixtures` after changing a response.

On Windows, if the Flutter SDK path contains a space (for example `C:\Users\First Last\flutter`), `flutter test`
fails to build a native-assets hook. Run Flutter through the short path instead (`C:\Users\FIRSTL~1\flutter\...`)
or install the SDK in a folder without spaces.

## Not built yet

- Push notifications. TODO(verify): add `firebase_messaging` following FlutterFire's setup docs once a Firebase
  project exists. Until then the live timeline and alerts carry every update.
- iOS home-screen widget (optional in the spec; needs a WidgetKit target).
- In-app PDF preview: PDFs in the vault are saved offline (encrypted) but not rendered yet; images are.
