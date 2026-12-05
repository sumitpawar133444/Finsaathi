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
  String caseReference(String reference) {
    return 'Case reference for the hospital desk: $reference';
  }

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

  @override
  String get chatTitle => 'Saathi';

  @override
  String get chatEmptyTitle => 'Hi, I\'m Saathi';

  @override
  String get chatEmptyBody =>
      'Tell me any money worry in your own words: a hospital bill, a scam, a late salary or a big purchase. I\'ll show you where every number comes from.';

  @override
  String get chatStarterCar => 'I want to buy a car';

  @override
  String get chatStarterSalary => 'My salary is late';

  @override
  String get chatStarterHospital => 'Hospital emergency';

  @override
  String get chatStarterScam => 'I was scammed';

  @override
  String get chatHint => 'Type your money worry…';

  @override
  String get chatSend => 'Send';

  @override
  String get chatMicStart => 'Speak your message';

  @override
  String get chatMicStop => 'Stop recording';

  @override
  String get chatTranscriptCheck => 'Check this is what you said, then send.';

  @override
  String get chatTyping => 'Saathi is typing…';

  @override
  String chatYouSaid(String text) {
    return 'You said: $text';
  }

  @override
  String chatSaathiSaid(String text) {
    return 'Saathi said: $text';
  }

  @override
  String get chatNotSent => 'Not sent.';

  @override
  String get chatHistory => 'Your conversations';

  @override
  String get chatNoConversations => 'No conversations yet.';

  @override
  String get chatNewConversation => 'New conversation';

  @override
  String chatUpdated(String date) {
    return 'Updated $date';
  }

  @override
  String chatOptionsFor(String title) {
    return 'Options for $title';
  }

  @override
  String get chatRename => 'Rename';

  @override
  String get chatRenameTitle => 'Rename conversation';

  @override
  String get chatSave => 'Save';

  @override
  String get chatDelete => 'Delete';

  @override
  String get chatDeleteConfirm => 'Delete this conversation? This cannot be undone.';

  @override
  String get chatCashflowTitle => 'Your cash flow';

  @override
  String chatBalanceOn(String date) {
    return 'Balance on $date';
  }

  @override
  String chatLowestOn(String date) {
    return 'Lowest expected, $date';
  }

  @override
  String chatNextEmiOn(String date) {
    return 'Next EMI, $date';
  }

  @override
  String chatShortfallOn(String date) {
    return 'Short by, $date';
  }

  @override
  String chatBalanceTrend(int days) {
    return 'Expected balance over the next $days days';
  }

  @override
  String get goalsTitle => 'Goals';

  @override
  String get goalsAdd => 'Add a goal';

  @override
  String get goalsEmptyTitle => 'No goals yet';

  @override
  String get goalsEmptyBody =>
      'Saving for a car, a home or a rainy day? Add a goal and Saathi works out how much to put aside each month.';

  @override
  String get goalsAskHint =>
      'Or tell Saathi in your own words, like “I want to save 10 lakh for a car by December 2028”.';

  @override
  String get goalsAskSaathi => 'Ask Saathi';

  @override
  String goalsCompletedSection(int count) {
    return 'Completed ($count)';
  }

  @override
  String get goalsAllComplete => 'Every goal is complete. Add a new one when you\'re ready.';

  @override
  String get goalsStatusActive => 'Active';

  @override
  String get goalsStatusPaused => 'Paused';

  @override
  String get goalsStatusCompleted => 'Completed';

  @override
  String goalsSavedOf(String saved, String target) {
    return '$saved saved of $target';
  }

  @override
  String goalsProgress(int percent) {
    return '$percent% saved';
  }

  @override
  String get goalsRemaining => 'Still to save';

  @override
  String get goalsRequiredMonthly => 'Needed each month';

  @override
  String get goalsTargetMonth => 'Target month';

  @override
  String get goalsExpected => 'Expected to finish';

  @override
  String get goalsOnTrack => 'On track for your target month';

  @override
  String get goalsOffTrack => 'Not on track at your current monthly amount';

  @override
  String goalsOptionsFor(String name) {
    return 'Options for $name';
  }

  @override
  String get goalsEdit => 'Edit';

  @override
  String get goalsPause => 'Pause';

  @override
  String get goalsResume => 'Resume';

  @override
  String get goalsComplete => 'Mark complete';

  @override
  String get goalsReopen => 'Reopen';

  @override
  String get goalsDelete => 'Delete';

  @override
  String goalsDeleteConfirm(String name) {
    return 'Delete the goal “$name”? This cannot be undone.';
  }

  @override
  String get goalsNewTitle => 'New goal';

  @override
  String get goalsEditTitle => 'Edit goal';

  @override
  String get goalsName => 'Goal name';

  @override
  String get goalsType => 'Type';

  @override
  String get goalsTargetAmount => 'Target amount (₹)';

  @override
  String get goalsCurrentSavings => 'Saved so far (₹)';

  @override
  String get goalsMonthlyContribution => 'Monthly saving (₹, optional)';

  @override
  String get goalsTargetMonthOptional => 'Target month (optional)';

  @override
  String get goalsNoTargetMonth => 'Not set';

  @override
  String get goalsClearMonth => 'Clear target month';

  @override
  String get goalsPickMonth => 'Choose the target month';

  @override
  String get goalsPreviousYear => 'Previous year';

  @override
  String get goalsNextYear => 'Next year';

  @override
  String get goalsPriority => 'Priority';

  @override
  String get goalsPriorityHigh => 'High';

  @override
  String get goalsPriorityMedium => 'Medium';

  @override
  String get goalsPriorityLow => 'Low';

  @override
  String get goalsTypeEmergencyFund => 'Emergency fund';

  @override
  String get goalsTypeHome => 'House';

  @override
  String get goalsTypeVehicle => 'Vehicle';

  @override
  String get goalsTypeEducation => 'Education';

  @override
  String get goalsTypeWedding => 'Wedding';

  @override
  String get goalsTypeTravel => 'Travel';

  @override
  String get goalsTypeRetirement => 'Retirement';

  @override
  String get goalsTypeDebtRepayment => 'Pay off a loan';

  @override
  String get goalsTypeCustom => 'Something else';

  @override
  String get goalsFieldRequired => 'Please fill this in';

  @override
  String get goalsChooseType => 'Choose a type';

  @override
  String get goalsAmountFormat => 'Enter rupees in digits, like 150000';

  @override
  String get goalsSave => 'Save goal';

  @override
  String get goalsSavedTitle => 'Goal saved';

  @override
  String get goalsSavedBody => 'Saathi worked out these figures from what you entered.';

  @override
  String get goalsDone => 'Done';

  @override
  String get goalsDraftTitle => 'Goal to save for';

  @override
  String get goalsTarget => 'Target';

  @override
  String get goalsSavedSoFar => 'Saved so far';

  @override
  String get goalsHomeTitle => 'Your goals';

  @override
  String get goalsHomeEmpty => 'Saving for something? Set a goal and Saathi shows how much to put aside each month.';

  @override
  String get goalsSetGoal => 'Set a goal';

  @override
  String goalsNeededEachMonth(String amount) {
    return 'Needed each month: $amount';
  }

  @override
  String get goalsYes => 'Yes';

  @override
  String get goalsNo => 'No';

  @override
  String get loansTitle => 'Compare loans';

  @override
  String get loansMoreSubtitle => 'Ranked by the most each loan could cost you';

  @override
  String get loansIntro => 'See what each lender could charge you, side by side. You apply on the lender\'s own site.';

  @override
  String get loansCategory => 'Type of loan';

  @override
  String get loansCategoryPersonal => 'Personal';

  @override
  String get loansCategoryCar => 'Car';

  @override
  String get loansCategoryTwoWheeler => 'Two-wheeler';

  @override
  String get loansCategoryHome => 'Home';

  @override
  String get loansAmount => 'Loan amount (₹)';

  @override
  String get loansTenure => 'Loan length';

  @override
  String loansTenureUsual(int months) {
    return 'Leave empty for the usual $months months';
  }

  @override
  String get loansTenureDefault => 'Leave empty for the usual length';

  @override
  String get loansMonths => 'Months';

  @override
  String get loansYears => 'Years';

  @override
  String loansTenureRange(int min, int max) {
    return 'Choose between $min and $max months';
  }

  @override
  String get loansWholeNumber => 'Enter a whole number, like 5';

  @override
  String get loansFieldRequired => 'Please fill this in';

  @override
  String get loansAmountFormat => 'Enter rupees in digits, like 500000';

  @override
  String get loansCompare => 'Compare';

  @override
  String loansResultsFor(String amount, int months) {
    return '$amount over $months months';
  }

  @override
  String get loansRankingNote =>
      'Ranked by the most each loan could cost you in total (interest plus fees), not by the lowest advertised rate. FinSaathi earns nothing from lenders.';

  @override
  String get loansWhyOrder => 'Why this order';

  @override
  String get loansRate => 'Interest rate';

  @override
  String loansRateRange(String min, String max) {
    return '$min% to $max% a year';
  }

  @override
  String loansRateFrom(String min) {
    return 'From $min% a year';
  }

  @override
  String get loansEmi => 'EMI each month';

  @override
  String get loansTotalCost => 'Total cost (interest + fees)';

  @override
  String get loansFees => 'Processing fee';

  @override
  String loansFeeWithGst(String fee) {
    return '$fee, with GST';
  }

  @override
  String get loansAprMax => 'APR, at most';

  @override
  String get loansNotPublished => 'Not published';

  @override
  String loansMoneyRange(String min, String max) {
    return '$min to $max';
  }

  @override
  String loansMoneyFrom(String min) {
    return 'From $min; highest not published';
  }

  @override
  String loansChecked(String date) {
    return 'Checked $date';
  }

  @override
  String get loansVisitLender => 'Visit lender';

  @override
  String get loansOpenFailed => 'Couldn\'t open the lender\'s page.';

  @override
  String loansIneligibleSection(int count) {
    return 'Can\'t lend this amount or length ($count)';
  }

  @override
  String get loansNoQuotes => 'No lender in our list offers this loan.';

  @override
  String loansAlsoFrom(String pages) {
    return 'Also read on: $pages';
  }

  @override
  String get loansCompareAll => 'Compare all lenders';

  @override
  String get loansTopLenders => 'Lenders for this loan';

  @override
  String get affordTitle => 'Can I afford it?';

  @override
  String get affordMoreSubtitle => 'A verdict and your options, from your own numbers';

  @override
  String get affordIntro => 'Tell Saathi what you want to buy. It checks your money and shows your options.';

  @override
  String get affordItem => 'What are you buying?';

  @override
  String get affordItemHint => 'e.g. car, phone, house';

  @override
  String get affordPrice => 'Price (₹)';

  @override
  String get affordDownPayment => 'Down payment you have in mind (₹, optional)';

  @override
  String get affordMoneyTitle => 'Your monthly money';

  @override
  String get affordMoneyBody => 'Saathi needs your monthly income and spending. Rough figures are fine.';

  @override
  String get affordIncome => 'Monthly income (₹)';

  @override
  String get affordExpenses => 'Monthly spending, without EMIs (₹)';

  @override
  String get affordEmis => 'EMIs you already pay each month (₹, optional)';

  @override
  String get affordSavings => 'Savings you can use (₹, optional)';

  @override
  String get affordCheck => 'Check';

  @override
  String get affordNeedsTitle => 'Saathi needs a few numbers';

  @override
  String get affordNeedsBody => 'Fill in your monthly income and spending below, or use your bank data.';

  @override
  String get affordVerdictYes => 'Yes, you can afford it';

  @override
  String get affordVerdictPlan => 'Yes, with a plan';

  @override
  String get affordVerdictNotNow => 'Not now';

  @override
  String get affordWhyYes => 'You can pay in cash and still keep your emergency savings.';

  @override
  String affordWhyWait(int months) {
    return 'Save for $months months first, then buy without touching your emergency savings.';
  }

  @override
  String get affordWhyLoan => 'A loan fits your budget even at the lender\'s highest published rate.';

  @override
  String get affordWhyNotNow =>
      'No option passes the safety checks right now. Freeing up some cash each month would help.';

  @override
  String get affordRecommended => 'Saathi suggests';

  @override
  String get affordScenarios => 'All options';

  @override
  String get affordScenarioCash => 'Pay in cash';

  @override
  String get affordScenarioWait => 'Save first';

  @override
  String affordScenarioLoanDown(String percent) {
    return 'Loan with $percent% down';
  }

  @override
  String get affordScenarioLoanNoDown => 'Loan with no down payment';

  @override
  String get affordScenarioLoanYourDown => 'Loan with your down payment';

  @override
  String get affordScenarioLoanMinDown => 'Loan with the smallest down payment allowed';

  @override
  String get affordScenarioLoan => 'Personal loan';

  @override
  String get affordStatusComfortable => 'Comfortable';

  @override
  String get affordStatusManageable => 'Manageable';

  @override
  String get affordStatusHighStress => 'High stress';

  @override
  String get affordStatusNotPossible => 'Not possible';

  @override
  String get affordPaidFromSavings => 'Paid from savings';

  @override
  String get affordSavingsAfter => 'Savings left afterwards';

  @override
  String get affordDownPaymentLine => 'Down payment';

  @override
  String get affordLoanAmount => 'Loan amount';

  @override
  String get affordEmiToIncome => 'All EMIs as a share of income';

  @override
  String get affordWaitMonths => 'Months to save';

  @override
  String get affordMonthlySaving => 'Saved each month';

  @override
  String get affordLender => 'Lender used';

  @override
  String get affordReasonNeedsBuffer => 'This would use your emergency savings.';

  @override
  String get affordReasonShortOfSavings => 'This is more than your savings.';

  @override
  String get affordReasonDownPaymentAboveSpare => 'The down payment would eat into your emergency savings.';

  @override
  String get affordReasonFailsEmiCheck => 'At the highest published rate, the EMI is too much for your income.';

  @override
  String get affordReasonNoLender => 'No lender in our list offers this loan.';

  @override
  String get affordReasonNoFreeCash => 'Nothing is left over each month to save.';

  @override
  String get affordReasonLongWait => 'Saving up would take a long time.';

  @override
  String get affordReasonWaitTooLong => 'Saving up would take too long at your current free cash.';

  @override
  String affordReasonWaitTooLongYears(int years) {
    String _temp0 = intl.Intl.pluralLogic(years, locale: localeName, other: '$years years', one: '1 year');
    return 'Saving up would take more than $_temp0 at your current free cash.';
  }

  @override
  String affordReasonWaitTooLongMonths(int months) {
    return 'Saving up would take more than $months months at your current free cash.';
  }

  @override
  String affordGoalDelayed(String goal, int months) {
    return 'This would delay $goal by $months months.';
  }

  @override
  String affordGoalDelayedUntil(String goal, int months, String date) {
    return 'This would delay $goal by $months months, to $date.';
  }

  @override
  String affordGoalOk(String goal) {
    return 'Your goal $goal stays on track.';
  }

  @override
  String get affordSourceAccounts => 'From your linked accounts';

  @override
  String get affordSourceEntered => 'From what you entered';

  @override
  String get affordSourceMixed => 'From your linked accounts and what you entered';

  @override
  String get affordUseBankTitle => 'Use my bank data instead';

  @override
  String get affordUseBankBody =>
      'Allow a one-time read of your bank account for this check, so you don\'t have to type. Deleted after 30 days.';

  @override
  String get voiceListen => 'Listen';

  @override
  String get voiceStop => 'Stop';

  @override
  String get voiceConsentTitle => 'Use your voice with Sarvam AI?';

  @override
  String get voiceConsentBody =>
      'To turn what you say into text, and to read Saathi\'s replies aloud, Saathi sends your recording or the text to Sarvam AI, an Indian speech service, for processing. Saathi doesn\'t store the audio. You can turn this off in Settings.';

  @override
  String get voiceConsentAllow => 'Allow';

  @override
  String get voiceConsentDecline => 'Not now';

  @override
  String get voiceConsentDeclined => 'Voice is off. You can type instead.';

  @override
  String get liveVoiceStart => 'Talk to Saathi';

  @override
  String get liveVoiceEnd => 'End voice';

  @override
  String get liveVoiceClose => 'Close';

  @override
  String get liveVoiceConnecting => 'Connecting…';

  @override
  String get liveVoiceListening => 'Listening. Speak whenever you\'re ready.';

  @override
  String get liveVoiceSpeaking => 'Saathi is speaking. Talk to interrupt.';

  @override
  String get liveVoicePushToTalk => 'Push to talk (for noisy places)';

  @override
  String get liveVoicePushToTalkNote => 'Switching starts a new voice conversation.';

  @override
  String get liveVoiceHold => 'Hold to talk';

  @override
  String get liveVoiceHolding => 'Listening… let go when you\'re done.';

  @override
  String get liveVoiceYou => 'You';

  @override
  String get liveVoiceSaathi => 'Saathi';

  @override
  String get liveVoiceUseWords => 'Use what I said';

  @override
  String liveVoiceLatency(String seconds) {
    return 'Reply started $seconds s after you stopped';
  }

  @override
  String get liveVoiceEnded => 'Voice conversation ended.';

  @override
  String get liveVoiceUnavailable => 'Live voice isn\'t available right now. You can type instead.';

  @override
  String get liveVoiceSignIn => 'Sign in again to use voice.';

  @override
  String get liveVoiceDropped => 'The voice connection dropped. Try again, or type instead.';

  @override
  String get liveVoiceFailed => 'Voice stopped because of a problem. Try again, or type instead.';

  @override
  String get liveVoiceConsentTitle => 'Talk to Saathi live with Google Gemini?';

  @override
  String get liveVoiceConsentBody =>
      'For a live conversation, Saathi streams what you say to Google\'s Gemini service on Google Cloud, which may process it outside India, and plays back its spoken replies. Saathi doesn\'t keep the audio or the transcript after the conversation ends. You can turn this off in Settings.';

  @override
  String get liveVoiceConsentAllow => 'Allow';

  @override
  String get liveVoiceConsentDecline => 'Not now';

  @override
  String get liveVoiceConsentDeclined => 'Live voice is off. You can type instead.';

  @override
  String get liveVoiceSettingTitle => 'Live voice with Google Gemini';

  @override
  String get liveVoiceSettingBody => 'Lets Saathi stream your voice to Google Gemini for live conversations';

  @override
  String get voiceSettingTitle => 'Voice with Sarvam AI';

  @override
  String get voiceSettingBody =>
      'Recordings and read-aloud text go to Sarvam AI for processing; Saathi doesn\'t store the audio';

  @override
  String get insightsTitle => 'Insights';

  @override
  String get insightsMoreSubtitle => 'Spending, net worth, credit health and what-ifs';

  @override
  String get insightsTabSpending => 'Spending';

  @override
  String get insightsTabNetWorth => 'Net worth';

  @override
  String get insightsTabCredit => 'Credit';

  @override
  String get insightsTabWhatIf => 'What if';

  @override
  String get insightsIncome => 'Income';

  @override
  String get insightsSpent => 'Spent';

  @override
  String get insightsInvested => 'Invested';

  @override
  String get insightsSaved => 'Saved';

  @override
  String insightsChangeFrom(String month) {
    return 'Spending change from $month';
  }

  @override
  String get insightsCategories => 'Where the money went';

  @override
  String get insightsTips => 'Worth a look';

  @override
  String get insightsHealth => 'Financial health';

  @override
  String insightsOutOf(String value, String max) {
    return '$value of $max';
  }

  @override
  String get insightsNeedsConsent => 'Saathi needs your consent to read your bank data for this.';

  @override
  String get insightsGiveConsent => 'Give consent';

  @override
  String get insightsAssets => 'What you own';

  @override
  String get insightsLiabilities => 'What you owe';

  @override
  String get insightsNetWorth => 'Net worth';

  @override
  String get insightsLiquid => 'Bank accounts and fixed deposits';

  @override
  String get insightsAllocation => 'How it is spread';

  @override
  String get insightsLiabilitiesPrompt =>
      'Saathi doesn\'t know your loans and card dues yet. Allow your credit report to see your net worth.';

  @override
  String get insightsOpenCredit => 'Set up credit health';

  @override
  String get insightsCreditEstimate => 'Saathi\'s estimate, not a bureau score';

  @override
  String get insightsCreditConsentBody =>
      'Let Saathi fetch your credit report to estimate your credit health and show what would move it. The report is deleted when you withdraw consent.';

  @override
  String get insightsCreditGrant => 'Allow credit report';

  @override
  String get insightsCreditGrantConfirm => 'Saathi will fetch your credit report from the bureau. Continue?';

  @override
  String get insightsCreditRevoke => 'Withdraw consent';

  @override
  String get insightsCreditRevokeConfirm => 'Withdraw consent? Saathi deletes your credit report.';

  @override
  String insightsCreditScale(String min, String max) {
    return 'On a $min to $max scale';
  }

  @override
  String get insightsCreditFactors => 'What makes up the estimate';

  @override
  String get insightsCreditTry => 'What would change it';

  @override
  String insightsCreditAfter(String after, String change) {
    return 'Estimate after: $after ($change)';
  }

  @override
  String insightsWhatIfDelay(int days) {
    return 'Salary late by $days days';
  }

  @override
  String get insightsWhatIfSkip => 'Skip these payments';

  @override
  String get insightsWhatIfShortfall => 'Shortfall';

  @override
  String get insightsWhatIfNoShortfall => 'No shortfall: your balance stays above the floor.';

  @override
  String insightsWhatIfLowest(String date) {
    return 'Lowest balance, $date';
  }

  @override
  String get insightsWhatIfPayday => 'Salary expected';

  @override
  String get insightsWhatIfWithout => 'Shortfall without the what-if';

  @override
  String get insightsWhatIfFixes => 'Ways to cover it';

  @override
  String get insightsWhatIfCheapest => 'Cheapest plan';

  @override
  String get insightsCost => 'Cost';

  @override
  String get insightsCostUnknown => 'Cost not known';

  @override
  String get coachStatementsTitle => 'Statements';

  @override
  String get coachStatementsMoreSubtitle => 'Upload a bank statement (PDF or CSV)';

  @override
  String get coachStatementsIntro =>
      'Add a bank statement as a PDF or CSV file. FinSaathi reads your transactions, skips any it already has and sorts them into categories.';

  @override
  String get coachStatementsConsent =>
      'I\'m uploading my own statement; FinSaathi stores it encrypted and deletes it when I delete the import';

  @override
  String get coachStatementsPick => 'Choose a PDF or CSV file';

  @override
  String coachStatementsUploading(String percent) {
    return 'Uploading $percent%';
  }

  @override
  String get coachStatementsTooBig => 'The file is too big. Download a shorter period from your bank and try again.';

  @override
  String get coachStatementsWrongType =>
      'FinSaathi can read PDF and CSV statements. Download your statement as PDF or CSV from your bank and try again.';

  @override
  String get coachStatementsSummaryTitle => 'Statement added';

  @override
  String coachStatementsPeriod(String from, String to) {
    return '$from to $to';
  }

  @override
  String get coachImportRowsRead => 'Transactions read';

  @override
  String get coachImportRowsAdded => 'Added';

  @override
  String get coachImportRowsDuplicate => 'Duplicates skipped';

  @override
  String get coachImportRowsUnreadable => 'Rows that couldn\'t be read';

  @override
  String coachImportUnreadableRow(String row, String reason) {
    return 'Row $row: $reason';
  }

  @override
  String get coachImportsTitle => 'Your statements';

  @override
  String get coachImportsEmpty => 'No statements yet.';

  @override
  String coachImportCounts(String added, String duplicates, String unreadable) {
    return '$added added · $duplicates duplicates · $unreadable unreadable';
  }

  @override
  String get coachImportDelete => 'Delete statement';

  @override
  String get coachImportDeleteConfirm =>
      'Delete this statement? FinSaathi deletes the file and every transaction read from it.';

  @override
  String coachImportDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Statement deleted. $count transactions removed.',
      one: 'Statement deleted. 1 transaction removed.',
    );
    return '$_temp0';
  }

  @override
  String get coachViewTransactions => 'See transactions';

  @override
  String get coachTransactionsTitle => 'Transactions';

  @override
  String get coachTransactionsMoreSubtitle => 'Your transactions and their categories';

  @override
  String get coachTransactionsAllMonths => 'All months';

  @override
  String get coachTransactionsAllCategories => 'All categories';

  @override
  String get coachTransactionsMonth => 'Month';

  @override
  String get coachTransactionsCategory => 'Category';

  @override
  String get coachTransactionsSearch => 'Search';

  @override
  String get coachTransactionsEmpty => 'No transactions found. Add a statement to see your transactions here.';

  @override
  String get coachTransactionsLoadMore => 'Load more';

  @override
  String get coachTransactionsLearned => 'Learned';

  @override
  String get coachTransactionsYouSet => 'You set';

  @override
  String get coachFixTitle => 'Change category';

  @override
  String get coachFixApplyThis => 'Just this one';

  @override
  String get coachFixApplySimilar => 'All similar';

  @override
  String get coachFixApply => 'Apply';

  @override
  String coachFixPreviewTitle(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Apply to $count past transactions?',
      one: 'Apply to 1 past transaction?',
    );
    return '$_temp0';
  }

  @override
  String coachFixPreviewBody(String match) {
    return 'FinSaathi will also remember this for new transactions matching $match.';
  }

  @override
  String get coachFixSamples => 'For example';

  @override
  String get coachFixDone => 'Category changed';

  @override
  String coachFixDoneSimilar(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Category changed for $count more transactions',
      one: 'Category changed for 1 more transaction',
    );
    return '$_temp0';
  }

  @override
  String get coachRulesTitle => 'Learned rules';

  @override
  String get coachRulesMoreSubtitle => 'Categories FinSaathi learned from your fixes';

  @override
  String get coachRulesEmpty =>
      'No learned rules yet. Change a transaction\'s category and choose \'All similar\' to teach FinSaathi.';

  @override
  String coachRuleHits(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: 'Used $count times', one: 'Used once');
    return '$_temp0';
  }

  @override
  String get coachRuleKindUpi => 'UPI ID';

  @override
  String get coachRuleKindCounterparty => 'Payee';

  @override
  String get coachRuleKindNarration => 'Description contains';

  @override
  String get coachRuleDelete => 'Delete rule';

  @override
  String coachRuleDeleteConfirm(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Undo the $count changes this rule made?',
      one: 'Undo the 1 change this rule made?',
    );
    return '$_temp0';
  }

  @override
  String coachRuleDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'Rule deleted. $count transactions changed back.',
      one: 'Rule deleted. 1 transaction changed back.',
    );
    return '$_temp0';
  }

  @override
  String get coachHomeAddStatement => 'Add a statement';

  @override
  String get coachPdfPasswordTitle => 'This PDF has a password';

  @override
  String get coachPdfPasswordBody =>
      'Type the statement\'s password (your bank\'s email says what it is). FinSaathi uses it only to open this file and never saves it.';

  @override
  String get coachPdfPasswordWrong => 'That password didn\'t open the file. Check it and try again.';

  @override
  String get coachPdfPasswordLabel => 'PDF password';

  @override
  String get coachPdfPasswordOpen => 'Open file';

  @override
  String get coachImportNeedsReview => 'Needs a look';

  @override
  String get coachImportNeedsReviewBody =>
      'FinSaathi added what it could read, but something doesn\'t match. Check before relying on these totals.';

  @override
  String get coachReviewBalanceMismatch =>
      'The transactions read don\'t add up to the closing balance printed on the statement. Some rows may be missing.';

  @override
  String get coachReviewGap => 'Difference to explain';

  @override
  String get coachReviewScanned =>
      'This PDF looks scanned, so it has no text to read. Download the bank\'s own PDF or a CSV instead.';

  @override
  String get coachReviewRowsDropped => 'Some suggested rows were left out because their amounts aren\'t in the file.';

  @override
  String get coachImportSmsName => 'Bank SMS';

  @override
  String coachImportUnreadableSms(String row, String reason) {
    return 'SMS $row: $reason';
  }

  @override
  String get coachStatementsPasteSms => 'Paste bank SMS';

  @override
  String get coachSmsTitle => 'Paste bank SMS';

  @override
  String get coachSmsIntro =>
      'Copy your bank\'s transaction SMS and paste them here, one SMS per block with an empty line between them. You can also share an SMS to FinSaathi.';

  @override
  String get coachSmsHint => 'Paste SMS here';

  @override
  String coachSmsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count SMS',
      one: '1 SMS',
      zero: 'No SMS yet',
    );
    return '$_temp0';
  }

  @override
  String coachSmsTooMany(int max) {
    return 'Up to $max SMS at a time.';
  }

  @override
  String get coachSmsConsent =>
      'These are my own bank SMS; FinSaathi reads only the transactions and deletes them when I delete the import';

  @override
  String get coachSmsSubmit => 'Read these SMS';

  @override
  String get coachSmsAutoNote =>
      'FinSaathi doesn\'t read your SMS inbox by itself. Reading bank SMS automatically on Android needs Google Play approval, so for now paste or share them.';

  @override
  String get coachSmsSummaryTitle => 'SMS read';

  @override
  String get coachSmsSent => 'SMS sent';

  @override
  String get coachSmsIgnored => 'Left out (OTPs, offers, declined)';

  @override
  String get coachSmsLeftOutNote => 'OTPs, offers and declined payments aren\'t transactions, so they are left out.';

  @override
  String get coachSubsTitle => 'Subscriptions';

  @override
  String get coachSubsMoreSubtitle => 'What you pay for every month or year';

  @override
  String get coachSubsMonthly => 'A month';

  @override
  String get coachSubsYearly => 'A year';

  @override
  String get coachSubsCounted => 'Subscriptions counted';

  @override
  String get coachSubsNote =>
      'FinSaathi finds subscriptions in your linked accounts, statements and SMS. It can\'t tell whether you still use one, so it asks you.';

  @override
  String get coachSubsEmpty => 'No subscriptions found yet. Add a statement or bank SMS so FinSaathi can look.';

  @override
  String coachSubsNext(String date) {
    return 'Next charge expected $date';
  }

  @override
  String coachSubsLastSeen(String date) {
    return 'Last charged $date';
  }

  @override
  String coachSubsPriceChange(String from, String to) {
    return 'Price went up from $from to $to';
  }

  @override
  String coachSubsMissed(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count expected charges didn\'t come',
      one: '1 expected charge didn\'t come',
    );
    return '$_temp0';
  }

  @override
  String get coachSubsCheckIn => 'Still using it? Tell FinSaathi below.';

  @override
  String get coachSubsSeenOnce => 'Seen once so far';

  @override
  String get coachSubsDuplicatesTitle => 'You may be paying twice';

  @override
  String coachSubsDuplicate(String merchants, String yearly) {
    return '$merchants: $yearly a year together. Do you need all of them?';
  }

  @override
  String coachSubsAmountCadence(String amount, String cadence) {
    return '$amount · $cadence';
  }

  @override
  String get coachSubsCadenceMonthly => 'Monthly';

  @override
  String get coachSubsCadenceQuarterly => 'Every 3 months';

  @override
  String get coachSubsCadenceAnnual => 'Yearly';

  @override
  String get coachSubsStatusActive => 'Active';

  @override
  String get coachSubsStatusNew => 'New';

  @override
  String get coachSubsStatusPriceChanged => 'Price went up';

  @override
  String get coachSubsStatusMissed => 'Missed a charge';

  @override
  String get coachSubsStatusStopped => 'Seems stopped';

  @override
  String get coachSubsStatusUnused => 'Not using';

  @override
  String get coachSubsStatusIgnored => 'Ignored';

  @override
  String get coachSubsUsing => 'Still using';

  @override
  String get coachSubsNotUsing => 'Not using';

  @override
  String get coachSubsIgnore => 'Ignore';

  @override
  String get coachSubsSavedUsing => 'Thanks. FinSaathi will check again later.';

  @override
  String get coachSubsSavedNotUsing => 'Noted. FinSaathi will remind you to cancel it.';

  @override
  String get coachSubsSavedIgnore => 'OK. FinSaathi won\'t alert you about it.';

  @override
  String coachSubsRules(String source, String date) {
    return 'Thresholds: $source, checked $date';
  }

  @override
  String get coachSubsOpen => 'See subscriptions';

  @override
  String coachRules(String source, String date) {
    return 'Rules: $source, checked $date';
  }

  @override
  String get coachModelling => 'Modelling, not advice';

  @override
  String get coachYouEntered => 'You entered';

  @override
  String get coachInvalidAmount => 'Enter a number, like 25000';

  @override
  String get coachProfileTitle => 'Money profile';

  @override
  String get coachProfileMoreSubtitle => 'Income, fixed costs, emergency fund and goals';

  @override
  String get coachProfileIntro =>
      'What FinSaathi knows about your money, from your accounts and statements. Fix anything it guessed wrong.';

  @override
  String get coachProfileEdit => 'Edit your figures';

  @override
  String get coachProfileIncome => 'Income';

  @override
  String get coachProfileIncomeMonthly => 'Monthly income';

  @override
  String get coachProfileUnknown => 'Not known yet';

  @override
  String get coachProfileFixed => 'Fixed costs';

  @override
  String get coachProfileFixedTotal => 'Fixed costs a month';

  @override
  String get coachProfileVariable => 'Variable spending';

  @override
  String coachProfileVariableTotal(String months) {
    return 'Average a month ($months months)';
  }

  @override
  String get coachProfileFreeCash => 'Left each month';

  @override
  String get coachProfileEmergency => 'Emergency fund';

  @override
  String coachProfileEmergencyCover(String months, String target) {
    return '$months of $target months covered';
  }

  @override
  String get coachProfileLiquid => 'Bank balances';

  @override
  String get coachProfileEssential => 'Essential spending a month';

  @override
  String get coachProfileTarget => 'Target';

  @override
  String get coachProfileGap => 'Still to build';

  @override
  String get coachProfileDebts => 'Debts';

  @override
  String get coachProfileEmis => 'EMIs a month';

  @override
  String get coachProfileEmiNoLender => 'A loan EMI';

  @override
  String get coachProfileOutstanding => 'Owed in total';

  @override
  String get coachProfileGoals => 'Goals';

  @override
  String coachProfileGoalTarget(String amount, String date) {
    return '$amount by $date';
  }

  @override
  String get coachProfileGoalNeeded => 'Needed each month';

  @override
  String get coachProfileGoalFinish => 'Expected to finish';

  @override
  String get coachProfileOnTrack => 'On track';

  @override
  String get coachProfileBehind => 'Behind';

  @override
  String get coachProfileBackOnTrack => 'Get back on track';

  @override
  String get coachProfileNetWorth => 'Net worth';

  @override
  String get coachProfileNeedsTitle => 'To complete your profile';

  @override
  String get coachProfileNeedAccountData =>
      'Give the spending consent or upload a statement so FinSaathi can work out your income and spending.';

  @override
  String get coachProfileNeedIncome => 'FinSaathi doesn\'t know your monthly income yet. You can enter it.';

  @override
  String get coachProfileNeedNetWorth => 'Net worth needs the net-worth consent.';

  @override
  String get coachProfileNeedLiabilities =>
      'Loans outstanding come from your credit report, which needs its own consent.';

  @override
  String get coachProfileNeedGoals => 'Add a goal with a target date to plan for it.';

  @override
  String get coachProfileNeedThirtyDay => 'The 30-day view needs the what-if consent.';

  @override
  String get coachProfileGiveConsent => 'Give consent';

  @override
  String get coachProfileEnterIncome => 'Enter income';

  @override
  String get coachProfileAddGoal => 'Add a goal';

  @override
  String get coachProfileHistory => 'What changed';

  @override
  String get coachProfileHistoryEmpty =>
      'No changes yet. FinSaathi takes a snapshot each month and after each edit or upload.';

  @override
  String coachProfileSnapshot(String month, String reason) {
    return '$month · $reason';
  }

  @override
  String get coachProfileSnapshotMonthly => 'Monthly snapshot';

  @override
  String get coachProfileSnapshotEdit => 'After your edit';

  @override
  String get coachProfileSnapshotImport => 'After an upload';

  @override
  String coachProfileSnapshotFigures(String fixed, String variable) {
    return 'Fixed $fixed · Variable $variable';
  }

  @override
  String get coachProfileEditTitle => 'Your own figures';

  @override
  String get coachProfileEditBody =>
      'Your figures replace what FinSaathi worked out. Leave a field empty to use the worked-out figure again.';

  @override
  String get coachProfileEditIncome => 'Monthly income (₹)';

  @override
  String get coachProfileEditRent => 'Monthly rent (₹)';

  @override
  String get coachProfileEditTarget => 'Emergency fund target (months)';

  @override
  String coachProfileEditNow(String value) {
    return 'Now used: $value';
  }

  @override
  String get coachProfileSave => 'Save';

  @override
  String get coachProfileSaved => 'Saved. Your profile is updated.';

  @override
  String get coachBudgetTitle => 'Budget';

  @override
  String get coachBudgetMoreSubtitle => 'A monthly plan for each category';

  @override
  String get coachBudgetIntro =>
      'Your monthly plan per category. It starts from your 3-month average; change any amount and save.';

  @override
  String coachBudgetAverage(String amount) {
    return '3-month average: $amount';
  }

  @override
  String get coachBudgetUnplanned => 'Not in the plan yet';

  @override
  String get coachBudgetAmountLabel => 'Monthly plan (₹)';

  @override
  String get coachBudgetCheck => 'Does the plan fit?';

  @override
  String get coachBudgetPlanTotal => 'Plan total';

  @override
  String get coachBudgetGoals => 'Put towards goals';

  @override
  String get coachBudgetLeftOver => 'Left over';

  @override
  String get coachBudgetFits => 'Your plan fits your income.';

  @override
  String coachBudgetOverIncome(String amount) {
    return 'Your plan and goal contributions are $amount a month more than your income after fixed costs.';
  }

  @override
  String get coachBudgetTotalsNote => 'FinSaathi works these totals out again when you save.';

  @override
  String get coachBudgetSave => 'Save plan';

  @override
  String get coachBudgetSaved => 'Plan saved.';

  @override
  String get coachPlanTitle => 'What if…';

  @override
  String get coachPlanMoreSubtitle => 'Try changes and see how your goals move';

  @override
  String get coachPlanIntro => 'Add changes, then Simulate. FinSaathi works out the numbers from your own data.';

  @override
  String get coachPlanAdd => 'Add a change';

  @override
  String get coachPlanTypeCategory => 'Cut a category';

  @override
  String get coachPlanTypeFixed => 'Fixed cost change';

  @override
  String get coachPlanTypeIncome => 'Income change';

  @override
  String get coachPlanTypeOneOff => 'One-off expense';

  @override
  String get coachPlanTypeContribution => 'Goal contribution';

  @override
  String get coachPlanTypePause => 'Pause a subscription';

  @override
  String get coachPlanCategory => 'Category';

  @override
  String coachPlanChangeBy(String pct) {
    return 'Change by $pct%';
  }

  @override
  String get coachPlanAmount => 'Amount (₹)';

  @override
  String get coachPlanUp => 'Goes up';

  @override
  String get coachPlanDown => 'Goes down';

  @override
  String get coachPlanByAmount => 'By ₹';

  @override
  String get coachPlanByPct => 'By %';

  @override
  String get coachPlanFrom => 'From';

  @override
  String get coachPlanFromNow => 'From now';

  @override
  String get coachPlanMonth => 'Month';

  @override
  String get coachPlanLabel => 'What for (optional)';

  @override
  String get coachPlanGoal => 'Goal';

  @override
  String get coachPlanNewContribution => 'New monthly amount (₹)';

  @override
  String get coachPlanSubscription => 'Subscription';

  @override
  String get coachPlanNoChoices => 'Nothing to choose from yet.';

  @override
  String get coachPlanRemove => 'Remove';

  @override
  String get coachPlanEmpty => 'Add a change above to start.';

  @override
  String get coachPlanSimulate => 'Simulate';

  @override
  String get coachPlanStale => 'You changed something. Simulate again to update.';

  @override
  String get coachPlanSave => 'Save scenario';

  @override
  String get coachPlanSaveTitle => 'Name this scenario';

  @override
  String get coachPlanSaved => 'Scenario saved.';

  @override
  String get coachPlanSavedTitle => 'Saved scenarios';

  @override
  String get coachPlanSavedEmpty => 'No saved scenarios yet.';

  @override
  String get coachPlanLoad => 'Load';

  @override
  String get coachPlanDelete => 'Delete';

  @override
  String coachPlanDeleteConfirm(String name) {
    return 'Delete \"$name\"?';
  }

  @override
  String get coachPlanDeleted => 'Scenario deleted.';

  @override
  String get coachPlanResult => 'Now and with your changes';

  @override
  String get coachPlanBaseline => 'Now';

  @override
  String get coachPlanScenario => 'With changes';

  @override
  String coachPlanFreeCash(String month) {
    return 'Money left in $month';
  }

  @override
  String get coachPlanEmergencyMonths => 'Emergency fund (months)';

  @override
  String get coachPlanShortfall => '30-day shortfall';

  @override
  String get coachPlanNone => 'None';

  @override
  String get coachPlanGoalsTitle => 'Your goals';

  @override
  String get coachPlanFinish => 'Finish';

  @override
  String coachPlanTargetDate(String date) {
    return 'Target date: $date';
  }

  @override
  String get coachPlanNotReached => 'Not in view';

  @override
  String coachPlanSooner(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count months sooner',
      one: '1 month sooner',
    );
    return '$_temp0';
  }

  @override
  String coachPlanLater(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count months later',
      one: '1 month later',
    );
    return '$_temp0';
  }

  @override
  String get coachPlanNoChange => 'No change';

  @override
  String coachPlanOnTrackTitle(String goal) {
    return 'Back on track: $goal';
  }

  @override
  String coachPlanOnTrackNeeded(String amount) {
    return '$amount more needed each month';
  }

  @override
  String coachPlanCut(String category, String pct) {
    return '$category: cut $pct%';
  }

  @override
  String coachPlanCutDetail(String before, String after, String saving) {
    return '$before → $after, saves $saving';
  }

  @override
  String get coachPlanTotalSaving => 'Saved a month';

  @override
  String get coachPlanOnTrackAlready => 'This goal is already on track.';

  @override
  String get coachPlanOnTrackPartly => 'These cuts, within FinSaathi\'s limits, don\'t fully close the gap.';

  @override
  String get coachPlanTryThese => 'Try these in the planner';

  @override
  String get coachPlanDescIncome => 'Income';

  @override
  String coachPlanDescChange(String what, String change) {
    return '$what: $change';
  }

  @override
  String coachPlanDescFrom(String change, String month) {
    return '$change from $month';
  }

  @override
  String coachPlanDescOneOff(String amount, String month) {
    return 'One-off $amount in $month';
  }

  @override
  String coachPlanDescContribution(String goal, String amount) {
    return '$goal: $amount a month';
  }

  @override
  String coachPlanDescPause(String name) {
    return 'Pause $name';
  }

  @override
  String coachPlanDescNewAmount(String amount) {
    return '$amount a month';
  }

  @override
  String get coachReviewTitle => 'Monthly review';

  @override
  String get coachReviewMoreSubtitle => 'What changed, what went well and one scenario to try';

  @override
  String get coachReviewEmpty => 'No month to review yet. A review appears once a month with account data has ended.';

  @override
  String coachReviewReady(String month) {
    return 'Your $month review is ready';
  }

  @override
  String get coachReviewReadyBody => 'See what changed, what went well and one scenario to try.';

  @override
  String get coachReviewOpen => 'Open the review';

  @override
  String coachReviewAsOf(String date) {
    return 'Made on $date';
  }

  @override
  String get coachReviewInShort => 'In short';

  @override
  String get coachReviewMoneyIn => 'Money in';

  @override
  String get coachReviewSpending => 'Spending';

  @override
  String get coachReviewKept => 'Kept';

  @override
  String get coachReviewPlanTitle => 'Spending against plan';

  @override
  String coachReviewPlanAmount(String amount) {
    return 'Plan: $amount';
  }

  @override
  String get coachReviewPlannedTotal => 'All planned categories';

  @override
  String get coachReviewOver => 'Over plan';

  @override
  String get coachReviewUnder => 'Under plan';

  @override
  String get coachReviewOnPlan => 'On plan';

  @override
  String get coachReviewChangesTitle => 'Top changes';

  @override
  String coachReviewComparedWith(String month) {
    return 'Compared with $month';
  }

  @override
  String get coachReviewNoChanges => 'No big changes on last month.';

  @override
  String coachReviewSubsCounts(int added, int changed, int unused) {
    return '$added new, $changed changed in price, $unused you don\'t use';
  }

  @override
  String get coachReviewSubsNoData => 'No subscriptions found in this month\'s data.';

  @override
  String coachReviewGoalSaved(int pct) {
    return '$pct% saved';
  }

  @override
  String get coachReviewGoalThisMonth => 'This month moved the date';

  @override
  String get coachReviewHealthTitle => 'Financial health score';

  @override
  String get coachReviewHealthSame => 'The same as last month';

  @override
  String coachReviewHealthChange(String change) {
    return '$change on last month';
  }

  @override
  String get coachReviewWinsTitle => 'What went well';

  @override
  String coachReviewWinLine(String amount) {
    return '$amount under plan';
  }

  @override
  String get coachReviewNoWins => 'No category came in under plan this month.';

  @override
  String get coachReviewScenarioTitle => 'One scenario to try';

  @override
  String coachReviewScenarioSaving(String amount) {
    return 'Frees $amount a month';
  }

  @override
  String get coachReviewTryInPlan => 'Try it in What if';

  @override
  String get coachSeedPriya => 'Load the Priya demo data';

  @override
  String get coachSignInPriya => 'Sign in as Priya';

  @override
  String get approvalSheetTitle => 'Approve with your voice and this phone';

  @override
  String get approvalKfsTitle => 'Key Fact Statement';

  @override
  String get approvalKfsIntro => 'Read the loan\'s key facts before you approve.';

  @override
  String get approvalKfsProduct => 'Loan';

  @override
  String get approvalKfsPrincipal => 'Amount borrowed';

  @override
  String get approvalKfsRate => 'Interest rate';

  @override
  String approvalKfsRateValue(String rate) {
    return '$rate% a year';
  }

  @override
  String get approvalKfsMonths => 'Repay over';

  @override
  String approvalKfsMonthsValue(int months) {
    return '$months months';
  }

  @override
  String get approvalKfsEmi => 'Monthly instalment (EMI)';

  @override
  String get approvalKfsInterest => 'Total interest';

  @override
  String get approvalKfsFee => 'Processing fee';

  @override
  String get approvalKfsExtra => 'Total cost of borrowing';

  @override
  String get approvalKfsPaidTo => 'Paid to';

  @override
  String get approvalKfsOffer => 'Offer';

  @override
  String get approvalKfsAccept => 'I have read it. Accept';

  @override
  String get approvalSpokenTitle => 'Say your approval';

  @override
  String get approvalSpokenSay => 'Say “haan, approve” and the amounts:';

  @override
  String get approvalSpokenSayNoAmount => 'Say “haan, approve”.';

  @override
  String get approvalSpokenListening => 'Listening… say it now';

  @override
  String get approvalSpokenStart => 'Speak';

  @override
  String approvalYouSaid(String text) {
    return 'You said: $text';
  }

  @override
  String approvalHeard(String amounts) {
    return 'Saathi heard: $amounts';
  }

  @override
  String get approvalHeardNothing => 'Saathi heard no amount.';

  @override
  String approvalMissing(String amounts) {
    return 'Still needed: $amounts';
  }

  @override
  String approvalExtra(String amounts) {
    return 'Not in this approval: $amounts';
  }

  @override
  String get approvalNoPhrase => 'Say “haan, approve” with the amounts.';

  @override
  String get approvalTryAgain => 'That did not match. Please say it again.';

  @override
  String approvalAttemptsLeft(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count tries left', one: '1 try left');
    return '$_temp0';
  }

  @override
  String get approvalTypedLabel => 'Type the confirmation (debug builds only)';

  @override
  String get approvalTypedSend => 'Check';

  @override
  String get approvalVoiceNeeded => 'Turn on live voice to approve by speaking.';

  @override
  String get approvalDeviceTitle => 'Confirm on this phone';

  @override
  String get approvalDeviceBody =>
      'Your fingerprint or face unlocks a key that never leaves this phone. It signs exactly what you said.';

  @override
  String get approvalDeviceButton => 'Approve with fingerprint or face';

  @override
  String get approvalRegisterPromptTitle => 'Set up approvals on this phone';

  @override
  String get approvalRegisterPromptSubtitle => 'Saathi will ask for this before every approval';

  @override
  String get approvalSignPromptTitle => 'Approve with Saathi';

  @override
  String get approvalSignPromptSubtitle => 'Sign the approval you just said';

  @override
  String get approvalDeviceLabelAndroid => 'Android phone';

  @override
  String get approvalDeviceLabelIos => 'iPhone';

  @override
  String get approvalBiometricUnavailable =>
      'This phone has no strong fingerprint or face unlock set up. Set one up in Settings, then try again.';

  @override
  String get approvalBiometricLockout =>
      'Too many tries. Unlock your phone with its PIN, wait a little, then try again.';

  @override
  String get approvalBiometricCancelled => 'Not signed. Nothing has been done yet; you can try again.';

  @override
  String get approvalKeyInvalidated =>
      'Your fingerprints or face changed, so this phone\'s approval key stopped working. Set it up again.';

  @override
  String get approvalSignatureRefused => 'Saathi could not verify this phone\'s signature. Set up this phone again.';

  @override
  String get approvalChallengeStale => 'That took too long. Try again.';

  @override
  String get approvalRegisterAgain => 'Set up this phone again';

  @override
  String get approvalOtherApprover =>
      'This needs the account owner\'s approval, on their own phone. Ask them to open Saathi to approve it.';

  @override
  String get approvalEnded => 'This approval was cancelled or has expired. Nothing was done.';

  @override
  String get approvalStartAgain => 'Start again';

  @override
  String get approvalDevicesTitle => 'Approval devices';

  @override
  String get approvalDevicesSubtitle => 'Phones that can sign your approvals';

  @override
  String get approvalDevicesEmpty =>
      'No phone is set up yet. Saathi sets this phone up the first time you approve something.';

  @override
  String get approvalDeviceThisPhone => 'This phone';

  @override
  String approvalDeviceAdded(String date) {
    return 'Added $date';
  }

  @override
  String approvalDeviceLastUsed(String date) {
    return 'Last used $date';
  }

  @override
  String get approvalDeviceRevoked => 'Removed';

  @override
  String get approvalDeviceRevoke => 'Remove';

  @override
  String get approvalDeviceRevokeConfirm => 'Remove this phone? It will no longer be able to approve anything.';

  @override
  String get approvalDeviceRevokedDone => 'Removed. It can no longer approve.';

  @override
  String get demoTry => 'Try the demo';

  @override
  String get demoTryNote => 'Synthetic family, no sign-up. Every person, account and policy is invented.';

  @override
  String get demoStarting => 'Starting the demo…';

  @override
  String get demoOff => 'The demo is switched off right now.';

  @override
  String demoRateLimited(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes minutes', one: '1 minute');
    return 'Too many demos were started from here. Try again in $_temp0.';
  }

  @override
  String get demoFull => 'The demo is full right now. Please try again in a few minutes.';

  @override
  String get demoFailed => 'Could not start the demo. Please try again.';

  @override
  String demoCardTitle(String time) {
    return 'Demo family · synthetic people · ends $time';
  }

  @override
  String demoYouAre(String name) {
    return 'You are $name';
  }

  @override
  String demoActAs(String name) {
    return 'Act as $name';
  }

  @override
  String demoSwitched(String name) {
    return 'You are now $name';
  }

  @override
  String get demoBankTitle => 'Bank linking in the demo';

  @override
  String demoBankSandbox(String provider, String fip, String otp, String mobile) {
    return 'Linking a bank opens the $provider. Choose the test bank $fip and enter OTP $otp. Mobile on file: $mobile.';
  }

  @override
  String demoBankOthers(String names) {
    return 'In this demo, bank linking through the sandbox is set up for $names. Act as them to try it.';
  }

  @override
  String demoBankSynthetic(String label) {
    return '$label: bank data in this demo is synthetic.';
  }
}
