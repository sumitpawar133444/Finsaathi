// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for English (`en`).
class AppLocalizationsEn extends AppLocalizations {
  AppLocalizationsEn([String locale = 'en']) : super(locale);

  @override
  String get appName => 'FinSaathi';

  @override
  String get continueLabel => 'Continue';

  @override
  String get cancel => 'Cancel';

  @override
  String get deleteAccount => 'Delete my account';

  @override
  String get deleteAccountBody =>
      'This turns off every consent, deletes your data, documents and cases, and signs you out. It cannot be undone. We will send a code to your phone to confirm.';

  @override
  String get deleteForever => 'Delete for ever';

  @override
  String get accountDeleted => 'Your account and data were deleted.';

  @override
  String get retry => 'Try again';

  @override
  String get done => 'Done';

  @override
  String get skipForNow => 'Skip for now';

  @override
  String get errorGeneric => 'Something went wrong. Please try again.';

  @override
  String get offline => 'You\'re offline. Showing what was saved on this phone.';

  @override
  String get loading => 'Loading…';

  @override
  String get chooseLanguage => 'Choose your language';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageMarathi => 'मराठी';

  @override
  String get phoneTitle => 'Your mobile number';

  @override
  String get phoneHint => '10-digit mobile number';

  @override
  String get phoneInvalid => 'Enter a 10-digit mobile number';

  @override
  String get sendCode => 'Send code';

  @override
  String get otpTitle => 'Enter the code';

  @override
  String otpSentTo(String phone) {
    return 'We sent a 6-digit code to $phone';
  }

  @override
  String get otpDemoHint => 'Demo build: the code is 123456';

  @override
  String get otpInvalid => 'Enter the 6-digit code';

  @override
  String get verify => 'Verify';

  @override
  String get profileTitle => 'About you';

  @override
  String get nameLabel => 'Your name';

  @override
  String get cityLabel => 'Your city';

  @override
  String get fieldRequired => 'Required';

  @override
  String get linkAccountsTitle => 'Link your accounts';

  @override
  String get linkAccountsBody =>
      'Saathi reads your bank balance and policies through an RBI-licensed Account Aggregator, only with your consent. You can switch it off any time.';

  @override
  String get linkAccountsAction => 'Link with Account Aggregator';

  @override
  String get familyIntroTitle => 'Add your family';

  @override
  String get familyIntroBody =>
      'Let a trusted family member help in an emergency. You choose what they can do, and you can remove them any time.';

  @override
  String get setUpFamily => 'Set up Family Circle';

  @override
  String get navHome => 'Home';

  @override
  String get navAlerts => 'Alerts';

  @override
  String get navRecover => 'Recover';

  @override
  String get navFamily => 'Family';

  @override
  String get navMore => 'More';

  @override
  String greeting(String name) {
    return 'Namaste, $name';
  }

  @override
  String get readinessTitle => 'Crisis readiness';

  @override
  String readinessScore(int score) {
    return '$score out of 100';
  }

  @override
  String get topFixes => 'Top fixes';

  @override
  String fixGain(String points) {
    return '+$points points';
  }

  @override
  String get moneySos => 'Money SOS';

  @override
  String get sosButtonHint => 'Hold to speak, or tap to type';

  @override
  String get listeningRelease => 'Listening… let go when you\'re done';

  @override
  String get forYou => 'For you';

  @override
  String get noAlerts => 'Nothing needs your attention right now.';

  @override
  String get seeAll => 'See all';

  @override
  String get sosPrompt => 'What happened?';

  @override
  String get sosHint => 'For example: Baba is in hospital and they want a deposit for surgery';

  @override
  String get micStart => 'Speak';

  @override
  String get micStop => 'Stop';

  @override
  String get micDenied => 'Saathi needs the microphone to hear you. You can type instead.';

  @override
  String get listening => 'Listening… tap Stop when you\'re done';

  @override
  String get transcribing => 'Writing down what you said…';

  @override
  String get transcriptCheck => 'Check this is what you said, then continue.';

  @override
  String get addPhoto => 'Add a photo of the estimate';

  @override
  String get photoAdded => 'Photo added';

  @override
  String get removePhoto => 'Remove photo';

  @override
  String get forWhom => 'Who is this for?';

  @override
  String get forMe => 'Myself';

  @override
  String get getPlan => 'Get my plan';

  @override
  String get analysingTitle => 'Working on your plan';

  @override
  String get analysingPolicy => 'Checking the policy';

  @override
  String get analysingEstimate => 'Getting the hospital estimate';

  @override
  String get analysingCash => 'Working out what you can pay now';

  @override
  String get analysingOptions => 'Comparing options';

  @override
  String get planTitle => 'Your plan';

  @override
  String planFor(String name) {
    return 'For $name';
  }

  @override
  String get planEstimate => 'Hospital estimate';

  @override
  String get planCover => 'Insurance covers';

  @override
  String get planPayNow => 'You pay now';

  @override
  String get planGap => 'Gap to fund';

  @override
  String get recommended => 'Recommended';

  @override
  String get whyThis => 'Why this?';

  @override
  String get evidenceTitle => 'Where these numbers come from';

  @override
  String evidenceSource(String source) {
    return 'Source: $source';
  }

  @override
  String evidenceSeen(String when) {
    return 'Checked $when';
  }

  @override
  String get scoreParts => 'How the options were compared';

  @override
  String get scoreCost => 'Cost';

  @override
  String get scoreRisk => 'Risk';

  @override
  String get scoreTime => 'Time';

  @override
  String get scoreEffort => 'Effort';

  @override
  String get noCommissionNote =>
      'Options are ranked only on cost, risk, time and effort. Commission never affects the ranking.';

  @override
  String get optionsTitle => 'Compare options';

  @override
  String extraCost(String amount) {
    return 'Extra cost $amount';
  }

  @override
  String get notPossible => 'Not possible now';

  @override
  String get approvePlan => 'Approve this plan';

  @override
  String get approvalReason => 'Confirm it\'s you to approve';

  @override
  String get approvalConfirmTitle => 'Approve?';

  @override
  String get approvalConfirmBody =>
      'This phone has no screen lock, so confirm here. Saathi will carry out only what you approved.';

  @override
  String get approve => 'Approve';

  @override
  String get approvalCancelled => 'Not approved. Nothing was done.';

  @override
  String get trackLive => 'Track live';

  @override
  String get needsConsent =>
      'Link your bank through the Account Aggregator first, so Saathi can see what you can pay now.';

  @override
  String get linkNow => 'Link now';

  @override
  String get alertsTitle => 'Alerts';

  @override
  String get markDone => 'Mark as done';

  @override
  String get dismiss => 'Dismiss';

  @override
  String get whatYouCanDo => 'What you can do';

  @override
  String get evidence => 'Evidence';

  @override
  String dueBy(String date) {
    return 'Due $date';
  }

  @override
  String get consentsTitle => 'Your data, your switch';

  @override
  String get consentsIntro =>
      'Each switch is one permission you gave through the Account Aggregator. Turn one off and Saathi deletes the data it holds under it.';

  @override
  String get revokeAll => 'Turn everything off';

  @override
  String get revokeAllConfirm => 'Stop all sharing? Saathi will delete every record it holds from your accounts.';

  @override
  String revokeConfirm(String title) {
    return 'Stop sharing for \"$title\"? Saathi will delete the data it holds under it.';
  }

  @override
  String get turnOff => 'Turn off';

  @override
  String usedFor(String uses) {
    return 'Used for: $uses';
  }

  @override
  String recordsHeld(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count records held',
      one: '1 record held',
      zero: 'No records held',
    );
    return '$_temp0';
  }

  @override
  String get consentPending => 'Waiting for your approval on the Account Aggregator';

  @override
  String expiresOn(String date) {
    return 'Until $date';
  }

  @override
  String get approveOnAa => 'Approve on Account Aggregator';

  @override
  String get familyTitle => 'Family Circle';

  @override
  String get myCircle => 'People who can help you';

  @override
  String get memberOf => 'People you can help';

  @override
  String get noOneYet => 'No one yet.';

  @override
  String get askToJoin => 'Ask to join a family member\'s circle';

  @override
  String get ownerPhone => 'Their mobile number';

  @override
  String get relationLabel => 'Your relation to them (e.g. son)';

  @override
  String get aliasLabel => 'What you call them (e.g. Baba)';

  @override
  String get sendRequest => 'Send request';

  @override
  String get requestSent =>
      'Request sent. They\'ll get a code on their phone; ask them to accept it, or to read it out to you.';

  @override
  String get waitingToAccept => 'Waiting for you to accept';

  @override
  String get acceptWithCode => 'Accept with code';

  @override
  String get enterCodeFromPhone => 'Enter the code sent to your phone';

  @override
  String get removeMember => 'Remove';

  @override
  String removeConfirm(String name) {
    return 'Remove $name from your Family Circle? They lose access immediately.';
  }

  @override
  String get scope_view_policy => 'See your policies';

  @override
  String get scope_raise_claim => 'Start claims and SOS for you';

  @override
  String get scope_track_case => 'See case updates';

  @override
  String get scope_view_accounts => 'See your bank data';

  @override
  String get neverMoveMoney =>
      'Nobody in your circle can move your money. Payments from your accounts need your own approval.';

  @override
  String get recoverTitle => 'Recover';

  @override
  String get appealsTab => 'Appeals';

  @override
  String get moneyOwedTab => 'Money owed';

  @override
  String get newAppeal => 'Appeal a claim deduction';

  @override
  String get pasteLetter => 'Paste the insurer\'s settlement letter';

  @override
  String get draftAppeal => 'Draft my appeal';

  @override
  String get noAppeals => 'No appeals yet.';

  @override
  String deducted(String amount) {
    return '$amount deducted';
  }

  @override
  String nextStepBy(String date) {
    return 'Next step by $date';
  }

  @override
  String get whyAppeal => 'Why you can appeal';

  @override
  String get yourLetter => 'Your appeal letter';

  @override
  String get sources => 'Sources';

  @override
  String get ladderTitle => 'Where this goes';

  @override
  String get approveAndSend => 'Approve and send to insurer';

  @override
  String get openPortal => 'Approve and get the portal link';

  @override
  String sentRef(String ref) {
    return 'Sent · reference $ref';
  }

  @override
  String get noMoneyOwed => 'No money owed to you.';

  @override
  String owedDueBy(String date) {
    return 'Refund due by $date';
  }

  @override
  String owedCompensation(String amount) {
    return '$amount compensation owed so far';
  }

  @override
  String get owedWithinTime => 'Still within the RBI time limit';

  @override
  String owedRule(int days, String amount) {
    return 'RBI rule: refund within $days days, then $amount for each day late';
  }

  @override
  String get raiseDispute => 'Raise dispute';

  @override
  String get disputeRaised => 'Dispute raised';

  @override
  String get refunded => 'Refunded';

  @override
  String get vaultTitle => 'Emergency vault';

  @override
  String get vaultIntro => 'Encrypted copies kept on this phone. They open even without internet.';

  @override
  String get addDocument => 'Add a document';

  @override
  String get takePhoto => 'Take a photo';

  @override
  String get fromGallery => 'Choose from gallery';

  @override
  String get noDocuments => 'No documents yet.';

  @override
  String get deleteDocument => 'Delete';

  @override
  String get doc_health_policy => 'Health policy';

  @override
  String get doc_prescription => 'Prescription';

  @override
  String get doc_discharge_summary => 'Discharge summary';

  @override
  String get doc_kyc_masked => 'ID proof (masked)';

  @override
  String get doc_nominee_details => 'Nominee details';

  @override
  String get doc_other => 'Other document';

  @override
  String get timelineTitle => 'Case timeline';

  @override
  String get live => 'Live';

  @override
  String get reconnecting => 'Reconnecting…';

  @override
  String get savedCopy => 'Offline: showing the last saved copy';

  @override
  String get caseNotFound => 'This case is not available to you.';

  @override
  String get moreTitle => 'More';

  @override
  String get settingsLanguage => 'Language';

  @override
  String get biometricLock => 'Lock with fingerprint or face';

  @override
  String get biometricLockHint => 'Asked when you open FinSaathi and before every approval';

  @override
  String get humanSaathi => 'Talk to a Human Saathi';

  @override
  String get humanSaathiNotSet => 'The Human Saathi helpline is not set up in this build.';

  @override
  String get callNow => 'Call';

  @override
  String get signOut => 'Sign out';

  @override
  String get demoTools => 'Demo tools';

  @override
  String get seedRahul => 'Load the Rahul demo data';

  @override
  String jumpTo(String label) {
    return 'Jump to $label';
  }

  @override
  String get runSignals => 'Run today\'s checks';

  @override
  String get demoDone => 'Done';

  @override
  String get lockedTitle => 'FinSaathi is locked';

  @override
  String get unlock => 'Unlock';

  @override
  String get scamSos => 'Scam SOS';

  @override
  String get scamSosIntro =>
      'If you were tricked, or money left your account without you, act now. Saathi will ask your banks to block UPI and cards, help you report it on 1930, and draft a complaint to your bank.';

  @override
  String get suspiciousPayments => 'Payments that look wrong';

  @override
  String get noSuspicious =>
      'Saathi found no suspicious payments in the last 3 days. You can still block your accounts and get help.';

  @override
  String get dontApprove => 'Don\'t approve';

  @override
  String collectRequestFrom(String amount, String handle) {
    return '$amount request from $handle';
  }

  @override
  String paymentTo(String amount, String payee) {
    return '$amount to $payee';
  }

  @override
  String get blockAndReport => 'Block and report';

  @override
  String get blockingTitle => 'Blocking';

  @override
  String get nothingBlocked => 'Nothing was blocked automatically. Do the steps below now.';

  @override
  String get partlyBlocked => 'Only what is marked blocked is blocked. Do the steps for the rest now.';

  @override
  String get channelUpi => 'UPI';

  @override
  String get channelCard => 'Debit card';

  @override
  String outcomeBlocked(String channel, String account, String bank) {
    return '$channel blocked on $account, confirmed by $bank';
  }

  @override
  String outcomeRequested(String channel, String account, String bank) {
    return '$channel on $account: block requested, $bank has not confirmed it';
  }

  @override
  String outcomeNotBlocked(String channel, String account) {
    return '$channel on $account is NOT blocked. Saathi cannot block it for you.';
  }

  @override
  String bankReference(String ref) {
    return 'Bank reference $ref';
  }

  @override
  String get doTheseSteps => 'Do this now';

  @override
  String get reportTitle => 'Report it';

  @override
  String callNumber(String number) {
    return 'Call $number';
  }

  @override
  String get openReportPortal => 'Open cybercrime.gov.in';

  @override
  String fileWithin(String portal, int hours) {
    return 'After the call, file the complaint on $portal within $hours hours, using the acknowledgement number you get by SMS.';
  }

  @override
  String get whatToTell => 'What to tell them';

  @override
  String get copy => 'Copy';

  @override
  String get copied => 'Copied';

  @override
  String get bankComplaint => 'Complaint to your bank';

  @override
  String get trackCase => 'Track this case';

  @override
  String get cashlessHospitals => 'Cashless hospitals';

  @override
  String get myPolicy => 'My policy';

  @override
  String policyOf(String owner) {
    return '$owner\'s policy';
  }

  @override
  String get nearYou => 'Near you';

  @override
  String nearCityCentre(String city) {
    return 'Near the centre of $city (location not shared)';
  }

  @override
  String get cashlessBadge => 'Cashless';

  @override
  String get inNetworkPayClaim => 'In network: pay, then claim';

  @override
  String get notInNetwork => 'Not in network';

  @override
  String get emergency247 => '24x7 emergency';

  @override
  String kmAway(String km) {
    return '$km km away';
  }

  @override
  String get directions => 'Directions';

  @override
  String get noPolicies =>
      'No health policy to search with. Add yours to the vault, or ask a family member to share theirs.';

  @override
  String get noHospitals => 'No network hospitals within 15 km.';

  @override
  String get preauthTitle => 'Cashless pre-authorisation';

  @override
  String preauth_approved(String amount) {
    return 'Approved: $amount';
  }

  @override
  String preauth_final_bill_submitted(String amount) {
    return 'Final bill of $amount sent to the insurer';
  }

  @override
  String preauth_settled(String amount, String deducted) {
    return 'Settled: $amount paid, $deducted deducted';
  }

  @override
  String get refresh => 'Refresh';

  @override
  String sharedBy(String owner) {
    return 'Shared with you by $owner';
  }

  @override
  String sharedWithNames(String names) {
    return 'Shared with $names';
  }

  @override
  String get shareDocument => 'Share';

  @override
  String stopSharingWith(String name) {
    return 'Stop sharing with $name';
  }

  @override
  String get shareWith => 'Share with';

  @override
  String get noOneToShareWith => 'Add family members to your circle to share documents.';

  @override
  String get savedOffline => 'Saved on this phone';

  @override
  String get vaultOffline => 'Offline: showing the copies saved on this phone';

  @override
  String pdfSavedOffline(String size) {
    return 'PDF, $size KB. The encrypted copy is saved on this phone; in-app PDF preview is not built yet.';
  }

  @override
  String get deleteDocConfirm => 'Delete this document? Everyone it is shared with loses it too.';

  @override
  String get doc_settlement_letter => 'Settlement letter';

  @override
  String get doc_estimate => 'Hospital estimate';

  @override
  String get doc_bill => 'Hospital bill';

  @override
  String obStepOf(int current, int total) {
    return 'Step $current of $total';
  }

  @override
  String get obWelcomeTitle => 'Life happened? Tell Saathi.';

  @override
  String get obWelcomeBody => 'One clear plan for any money emergency, in under two minutes.';

  @override
  String get obGetStarted => 'Get started';

  @override
  String get obHaveAccount => 'I already have an account';

  @override
  String get obLanguageTitle => 'Which language should Saathi speak?';

  @override
  String get obLanguageBody => 'You can change this any time. You can also mix languages when you talk.';

  @override
  String get obPhoneBody => 'We\'ll send a 6-digit code to this number. New to FinSaathi? This creates your account.';

  @override
  String obSentTo(String phone) {
    return 'Sent to $phone.';
  }

  @override
  String get obChange => 'Change';

  @override
  String obResendIn(String time) {
    return 'Resend code in $time';
  }

  @override
  String get obResend => 'Resend code';

  @override
  String get obResent => 'We\'ve sent a new code.';

  @override
  String get obNeverShare => 'Never share this code. Saathi will never call you to ask for it.';

  @override
  String get obCodeIncomplete => 'Enter all 6 digits of the code.';

  @override
  String get obCodeWrong => 'That code didn\'t match. Check the SMS and try again.';

  @override
  String obLocked(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes minutes', one: '1 minute');
    return 'Too many attempts. Try again in $_temp0.';
  }

  @override
  String obTooManyCodes(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes minutes', one: '1 minute');
    return 'You\'ve asked for too many codes. Try again in $_temp0.';
  }

  @override
  String get obCodeExpired => 'This code has expired. Ask for a new one.';

  @override
  String get obCodeMissing => 'No code is waiting for this number. Ask for a new one.';

  @override
  String get obProfileBody => 'Saathi uses your name in plans and your city to compare hospital costs.';

  @override
  String get obLinkTitle => 'Link your accounts safely';

  @override
  String get obLinkBody =>
      'Saathi uses India\'s Account Aggregator network so it can warn you early and plan accurately.';

  @override
  String get obLink1Title => 'You approve every share';

  @override
  String get obLink1Body => 'On the Account Aggregator\'s own screen';

  @override
  String get obLink2Title => 'We never see your passwords';

  @override
  String get obLink2Body => 'Only the data you choose, for the reason you choose';

  @override
  String get obLink3Title => 'Stop sharing any time';

  @override
  String get obLink3Body => 'One switch per account in Settings';

  @override
  String get obLinkAction => 'Link accounts';

  @override
  String get obLinkSosNote => 'Money SOS works even if you skip this.';

  @override
  String get obLinkNotDone => 'Your accounts aren\'t linked yet. You can try again, or skip and link them later.';

  @override
  String obAllSetTitle(String name) {
    return 'You\'re all set, $name';
  }

  @override
  String get obAllSetLinked => 'Saathi is now keeping watch. Your readiness score is ready.';

  @override
  String get obAllSetSkipped =>
      'Money SOS is ready whenever you need it. Link accounts later to get early warnings and your score.';

  @override
  String obScoreOf(int score) {
    return '$score out of 100';
  }

  @override
  String obTopFix(String fix) {
    return 'Top fix: $fix';
  }

  @override
  String get obScoreLater => 'Link accounts to see your readiness score';

  @override
  String get obFingerprint => 'Turn on fingerprint lock for approvals';

  @override
  String get obGoHome => 'Go to home';
}
