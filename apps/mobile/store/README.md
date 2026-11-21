# FinSaathi on Google Play

Everything the Play Console asks for, prepared from what the app actually does. Check each answer against your
production setup before submitting: the backend, SMS provider and partners you use change some of them.

## Files

| File | Use |
|---|---|
| `icon-512.png` | App icon (512×512) |
| `feature-graphic.png` | Feature graphic (1024×500) |
| `render_art.py` | Redraws both from `docs/Design/`, with the launcher icons, logo SVGs and website favicons |

Phone screenshots (at least 2, up to 8; 1080×1920 or similar) should come from a release build on a real phone, with
the production API: Home, Money SOS listening, a plan, the case timeline, alerts, consents.

## Store listing

- **App name:** FinSaathi
- **Category:** Finance
- **Short description** (80 characters max):
  > Money emergency? Tell Saathi and get one clear plan you approve, in minutes.
- **Full description:**

  > Life happened? Tell Saathi.
  >
  > A hospital bill, a failed UPI payment or an EMI you can't meet: say what happened in English, Hindi or Marathi,
  > and FinSaathi turns it into one clear plan.
  >
  > • Money SOS: hold the button and speak. FinSaathi reads the bill and your policy, works out what insurance covers
  >   and what you can pay now, and compares every way to cover the rest.
  > • Every number shows where it came from: the bill, the policy clause or your bank statement.
  > • Nothing happens without your approval. FinSaathi never moves your money on its own.
  > • Early warnings: hear about an EMI that may bounce, or a policy cap, before it hurts.
  > • Family Circle: help your parents with their policies and emergencies, with the permissions they choose.
  > • Money back: track refunds, claims and compensation you are owed.
  > • Scam SOS: act fast if money left your account without you.
  >
  > Your data, your switch. FinSaathi sees bank data only through RBI-licensed Account Aggregators, only for the
  > purpose you choose and only for as long as you allow. Turn sharing off and the data is deleted. Recommendations
  > are never ranked by what anyone earns.

## App content

### Privacy policy
The website's `/privacy` page on your public domain (for example `https://finsaathi.in/privacy`). Update it to name
FinSaathi, your company, and your support email first.

### App access
Reviewers must be able to sign in. Give them a test phone number and code under **App access → All or some
functionality is restricted**. The production API doesn't have this yet: it sends real codes by SMS, so either give
reviewers a number whose texts you can read and answer quickly (unreliable), or add a review account that accepts
one fixed code for one number, configured only on production.

### Ads
No ads.

### Content rating
Answer the questionnaire as a **finance/utility** app: no violence, no sexual content, no gambling, no user-to-user
chat with strangers (Family Circle is between people who invite each other), no location sharing with other users.

### Target audience
18 and over.

### Financial features
Declare what's true for your launch. The app **shows loan and claim options and their costs** but does not lend,
take deposits or sell insurance itself. If Google classifies it as offering personal loans in India, Play requires
proof such as RBI registration or a regulated lending partner.

### Health
The app handles hospital estimates and insurance policies. In the Health apps declaration, choose the options for
**medical bills / health insurance**, not medical advice or diagnosis.

### Data safety (draft)

Encrypted in transit: **yes** (HTTPS only; release builds pin the server certificate). Users can request deletion:
**yes** (in the app: More → Delete my account; and the web URL below).

| Data type | Collected | Shared | Optional? | Why |
|---|---|---|---|---|
| Name | Yes | No | No | Account, plans |
| Phone number | Yes | No | No | Sign-in, account |
| Approximate location | Yes | No | Yes | Ranking nearby cashless hospitals |
| Financial info: bank balances and transactions | Yes | No | Yes | Warnings, what you can pay now (Account Aggregator consent) |
| Financial info: insurance policies, claims | Yes | No | Yes | Cover, claims, appeals |
| Health info: hospital bills and estimates | Yes | No | Yes | Money SOS plans |
| Photos (bills, documents) | Yes | No | Yes | Reading estimates, the emergency vault |
| Files and docs (vault) | Yes | No | Yes | The emergency vault |
| Voice recordings | Yes | No | Yes | Money SOS by voice (sent for transcription) |
| App interactions (approvals, timeline) | Yes | No | No | The case timeline and audit log |

"Shared" means given to a third party for its own use. Sending a cashless request to an insurer, or a dispute to a
bank, happens only when the user approves it, so it counts as a user-initiated transfer. Service providers that
process data for you (hosting, SMS, speech-to-text) aren't "sharing" either, but list them in the privacy policy.

### Account deletion
- **In the app:** More → Delete my account.
- **Web URL** (required): a page on your site that says how to delete an account. It can point to the website's
  Settings → Delete my account and give a support email for people without the app.

### Permissions
| Permission | Asked when |
|---|---|
| Microphone | The user holds the Money SOS button |
| Camera | The user takes a photo of a bill or document |
| Approximate location | The user opens cashless hospitals |
| Biometrics | The user turns on the fingerprint lock or approves a plan |

The app doesn't read SMS (sign-in codes use Google's SMS User Consent prompt) and doesn't use background location.

## Release steps

1. **Upload key** (once):
   ```powershell
   keytool -genkey -v -keystore "$env:USERPROFILE\finsaathi-upload.jks" -storetype JKS -keyalg RSA -keysize 2048 -validity 10000 -alias upload
   ```
   Copy `android/key.properties.example` to `android/key.properties` and fill it in. Back up both, privately.
2. **Certificate pins** for your API (base64 SHA-256 of the certificate):
   ```bash
   openssl s_client -connect api.finsaathi.in:443 -servername api.finsaathi.in </dev/null \
     | openssl x509 -outform DER | openssl dgst -sha256 -binary | openssl base64
   ```
   Include the next certificate's pin too, or every installed copy stops connecting when the certificate renews.
3. **Build:** `make mobile-aab SAATHI_API_URL=https://api.finsaathi.in SAATHI_CERT_PINS=PIN1,PIN2 SAATHI_HELPLINE=+91…`
4. **Play Console:** create the app (FinSaathi, free), turn on Play App Signing, fill in the store listing and every
   App content form above.
5. **Internal testing** first, then **closed testing**. A new personal developer account needs 12 testers for 14
   days before it can apply for production.
6. **Production:** staged rollout (for example 20%), then 100%.
7. **Every update:** raise the `+N` in `pubspec.yaml`, build with the same key and settings, upload.
