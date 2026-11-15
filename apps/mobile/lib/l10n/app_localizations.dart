import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_hi.dart';
import 'app_localizations_mr.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'l10n/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale) : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate = _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates = <LocalizationsDelegate<dynamic>>[
    delegate,
    GlobalMaterialLocalizations.delegate,
    GlobalCupertinoLocalizations.delegate,
    GlobalWidgetsLocalizations.delegate,
  ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[Locale('en'), Locale('hi'), Locale('mr')];

  /// No description provided for @appName.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi'**
  String get appName;

  /// No description provided for @continueLabel.
  ///
  /// In en, this message translates to:
  /// **'Continue'**
  String get continueLabel;

  /// No description provided for @cancel.
  ///
  /// In en, this message translates to:
  /// **'Cancel'**
  String get cancel;

  /// No description provided for @deleteAccount.
  ///
  /// In en, this message translates to:
  /// **'Delete my account'**
  String get deleteAccount;

  /// No description provided for @deleteAccountBody.
  ///
  /// In en, this message translates to:
  /// **'This turns off every consent, deletes your data, documents and cases, and signs you out. It cannot be undone. We will send a code to your phone to confirm.'**
  String get deleteAccountBody;

  /// No description provided for @deleteForever.
  ///
  /// In en, this message translates to:
  /// **'Delete for ever'**
  String get deleteForever;

  /// No description provided for @accountDeleted.
  ///
  /// In en, this message translates to:
  /// **'Your account and data were deleted.'**
  String get accountDeleted;

  /// No description provided for @retry.
  ///
  /// In en, this message translates to:
  /// **'Try again'**
  String get retry;

  /// No description provided for @done.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get done;

  /// No description provided for @skipForNow.
  ///
  /// In en, this message translates to:
  /// **'Skip for now'**
  String get skipForNow;

  /// No description provided for @errorGeneric.
  ///
  /// In en, this message translates to:
  /// **'Something went wrong. Please try again.'**
  String get errorGeneric;

  /// No description provided for @offline.
  ///
  /// In en, this message translates to:
  /// **'You\'re offline. Showing what was saved on this phone.'**
  String get offline;

  /// No description provided for @loading.
  ///
  /// In en, this message translates to:
  /// **'Loading…'**
  String get loading;

  /// No description provided for @chooseLanguage.
  ///
  /// In en, this message translates to:
  /// **'Choose your language'**
  String get chooseLanguage;

  /// No description provided for @languageEnglish.
  ///
  /// In en, this message translates to:
  /// **'English'**
  String get languageEnglish;

  /// No description provided for @languageHindi.
  ///
  /// In en, this message translates to:
  /// **'हिन्दी'**
  String get languageHindi;

  /// No description provided for @languageMarathi.
  ///
  /// In en, this message translates to:
  /// **'मराठी'**
  String get languageMarathi;

  /// No description provided for @phoneTitle.
  ///
  /// In en, this message translates to:
  /// **'Your mobile number'**
  String get phoneTitle;

  /// No description provided for @phoneHint.
  ///
  /// In en, this message translates to:
  /// **'10-digit mobile number'**
  String get phoneHint;

  /// No description provided for @phoneInvalid.
  ///
  /// In en, this message translates to:
  /// **'Enter a 10-digit mobile number'**
  String get phoneInvalid;

  /// No description provided for @sendCode.
  ///
  /// In en, this message translates to:
  /// **'Send code'**
  String get sendCode;

  /// No description provided for @otpTitle.
  ///
  /// In en, this message translates to:
  /// **'Enter the code'**
  String get otpTitle;

  /// No description provided for @otpSentTo.
  ///
  /// In en, this message translates to:
  /// **'We sent a 6-digit code to {phone}'**
  String otpSentTo(String phone);

  /// No description provided for @otpDemoHint.
  ///
  /// In en, this message translates to:
  /// **'Demo build: the code is 123456'**
  String get otpDemoHint;

  /// No description provided for @otpInvalid.
  ///
  /// In en, this message translates to:
  /// **'Enter the 6-digit code'**
  String get otpInvalid;

  /// No description provided for @verify.
  ///
  /// In en, this message translates to:
  /// **'Verify'**
  String get verify;

  /// No description provided for @profileTitle.
  ///
  /// In en, this message translates to:
  /// **'About you'**
  String get profileTitle;

  /// No description provided for @nameLabel.
  ///
  /// In en, this message translates to:
  /// **'Your name'**
  String get nameLabel;

  /// No description provided for @cityLabel.
  ///
  /// In en, this message translates to:
  /// **'Your city'**
  String get cityLabel;

  /// No description provided for @fieldRequired.
  ///
  /// In en, this message translates to:
  /// **'Required'**
  String get fieldRequired;

  /// No description provided for @linkAccountsTitle.
  ///
  /// In en, this message translates to:
  /// **'Link your accounts'**
  String get linkAccountsTitle;

  /// No description provided for @linkAccountsBody.
  ///
  /// In en, this message translates to:
  /// **'Saathi reads your bank balance and policies through an RBI-licensed Account Aggregator, only with your consent. You can switch it off any time.'**
  String get linkAccountsBody;

  /// No description provided for @linkAccountsAction.
  ///
  /// In en, this message translates to:
  /// **'Link with Account Aggregator'**
  String get linkAccountsAction;

  /// No description provided for @familyIntroTitle.
  ///
  /// In en, this message translates to:
  /// **'Add your family'**
  String get familyIntroTitle;

  /// No description provided for @familyIntroBody.
  ///
  /// In en, this message translates to:
  /// **'Let a trusted family member help in an emergency. You choose what they can do, and you can remove them any time.'**
  String get familyIntroBody;

  /// No description provided for @setUpFamily.
  ///
  /// In en, this message translates to:
  /// **'Set up Family Circle'**
  String get setUpFamily;

  /// No description provided for @navHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get navHome;

  /// No description provided for @navAlerts.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get navAlerts;

  /// No description provided for @navRecover.
  ///
  /// In en, this message translates to:
  /// **'Recover'**
  String get navRecover;

  /// No description provided for @navFamily.
  ///
  /// In en, this message translates to:
  /// **'Family'**
  String get navFamily;

  /// No description provided for @navMore.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get navMore;

  /// No description provided for @greeting.
  ///
  /// In en, this message translates to:
  /// **'Namaste, {name}'**
  String greeting(String name);

  /// No description provided for @readinessTitle.
  ///
  /// In en, this message translates to:
  /// **'Crisis readiness'**
  String get readinessTitle;

  /// No description provided for @readinessScore.
  ///
  /// In en, this message translates to:
  /// **'{score} out of 100'**
  String readinessScore(int score);

  /// No description provided for @topFixes.
  ///
  /// In en, this message translates to:
  /// **'Top fixes'**
  String get topFixes;

  /// No description provided for @fixGain.
  ///
  /// In en, this message translates to:
  /// **'+{points} points'**
  String fixGain(String points);

  /// No description provided for @moneySos.
  ///
  /// In en, this message translates to:
  /// **'Money SOS'**
  String get moneySos;

  /// No description provided for @sosButtonHint.
  ///
  /// In en, this message translates to:
  /// **'Hold to speak, or tap to type'**
  String get sosButtonHint;

  /// No description provided for @listeningRelease.
  ///
  /// In en, this message translates to:
  /// **'Listening… let go when you\'re done'**
  String get listeningRelease;

  /// No description provided for @forYou.
  ///
  /// In en, this message translates to:
  /// **'For you'**
  String get forYou;

  /// No description provided for @noAlerts.
  ///
  /// In en, this message translates to:
  /// **'Nothing needs your attention right now.'**
  String get noAlerts;

  /// No description provided for @seeAll.
  ///
  /// In en, this message translates to:
  /// **'See all'**
  String get seeAll;

  /// No description provided for @sosPrompt.
  ///
  /// In en, this message translates to:
  /// **'What happened?'**
  String get sosPrompt;

  /// No description provided for @sosHint.
  ///
  /// In en, this message translates to:
  /// **'For example: Baba is in hospital and they want a deposit for surgery'**
  String get sosHint;

  /// No description provided for @micStart.
  ///
  /// In en, this message translates to:
  /// **'Speak'**
  String get micStart;

  /// No description provided for @micStop.
  ///
  /// In en, this message translates to:
  /// **'Stop'**
  String get micStop;

  /// No description provided for @micDenied.
  ///
  /// In en, this message translates to:
  /// **'Saathi needs the microphone to hear you. You can type instead.'**
  String get micDenied;

  /// No description provided for @listening.
  ///
  /// In en, this message translates to:
  /// **'Listening… tap Stop when you\'re done'**
  String get listening;

  /// No description provided for @transcribing.
  ///
  /// In en, this message translates to:
  /// **'Writing down what you said…'**
  String get transcribing;

  /// No description provided for @transcriptCheck.
  ///
  /// In en, this message translates to:
  /// **'Check this is what you said, then continue.'**
  String get transcriptCheck;

  /// No description provided for @addPhoto.
  ///
  /// In en, this message translates to:
  /// **'Add a photo of the estimate'**
  String get addPhoto;

  /// No description provided for @photoAdded.
  ///
  /// In en, this message translates to:
  /// **'Photo added'**
  String get photoAdded;

  /// No description provided for @removePhoto.
  ///
  /// In en, this message translates to:
  /// **'Remove photo'**
  String get removePhoto;

  /// No description provided for @forWhom.
  ///
  /// In en, this message translates to:
  /// **'Who is this for?'**
  String get forWhom;

  /// No description provided for @forMe.
  ///
  /// In en, this message translates to:
  /// **'Myself'**
  String get forMe;

  /// No description provided for @getPlan.
  ///
  /// In en, this message translates to:
  /// **'Get my plan'**
  String get getPlan;

  /// No description provided for @analysingTitle.
  ///
  /// In en, this message translates to:
  /// **'Working on your plan'**
  String get analysingTitle;

  /// No description provided for @analysingPolicy.
  ///
  /// In en, this message translates to:
  /// **'Checking the policy'**
  String get analysingPolicy;

  /// No description provided for @analysingEstimate.
  ///
  /// In en, this message translates to:
  /// **'Getting the hospital estimate'**
  String get analysingEstimate;

  /// No description provided for @analysingCash.
  ///
  /// In en, this message translates to:
  /// **'Working out what you can pay now'**
  String get analysingCash;

  /// No description provided for @analysingOptions.
  ///
  /// In en, this message translates to:
  /// **'Comparing options'**
  String get analysingOptions;

  /// No description provided for @planTitle.
  ///
  /// In en, this message translates to:
  /// **'Your plan'**
  String get planTitle;

  /// No description provided for @planFor.
  ///
  /// In en, this message translates to:
  /// **'For {name}'**
  String planFor(String name);

  /// No description provided for @planEstimate.
  ///
  /// In en, this message translates to:
  /// **'Hospital estimate'**
  String get planEstimate;

  /// No description provided for @planCover.
  ///
  /// In en, this message translates to:
  /// **'Insurance covers'**
  String get planCover;

  /// No description provided for @planPayNow.
  ///
  /// In en, this message translates to:
  /// **'You pay now'**
  String get planPayNow;

  /// No description provided for @planGap.
  ///
  /// In en, this message translates to:
  /// **'Gap to fund'**
  String get planGap;

  /// No description provided for @recommended.
  ///
  /// In en, this message translates to:
  /// **'Recommended'**
  String get recommended;

  /// No description provided for @whyThis.
  ///
  /// In en, this message translates to:
  /// **'Why this?'**
  String get whyThis;

  /// No description provided for @evidenceTitle.
  ///
  /// In en, this message translates to:
  /// **'Where these numbers come from'**
  String get evidenceTitle;

  /// No description provided for @evidenceSource.
  ///
  /// In en, this message translates to:
  /// **'Source: {source}'**
  String evidenceSource(String source);

  /// No description provided for @evidenceSeen.
  ///
  /// In en, this message translates to:
  /// **'Checked {when}'**
  String evidenceSeen(String when);

  /// No description provided for @scoreParts.
  ///
  /// In en, this message translates to:
  /// **'How the options were compared'**
  String get scoreParts;

  /// No description provided for @scoreCost.
  ///
  /// In en, this message translates to:
  /// **'Cost'**
  String get scoreCost;

  /// No description provided for @scoreRisk.
  ///
  /// In en, this message translates to:
  /// **'Risk'**
  String get scoreRisk;

  /// No description provided for @scoreTime.
  ///
  /// In en, this message translates to:
  /// **'Time'**
  String get scoreTime;

  /// No description provided for @scoreEffort.
  ///
  /// In en, this message translates to:
  /// **'Effort'**
  String get scoreEffort;

  /// No description provided for @noCommissionNote.
  ///
  /// In en, this message translates to:
  /// **'Options are ranked only on cost, risk, time and effort. Commission never affects the ranking.'**
  String get noCommissionNote;

  /// No description provided for @optionsTitle.
  ///
  /// In en, this message translates to:
  /// **'Compare options'**
  String get optionsTitle;

  /// No description provided for @extraCost.
  ///
  /// In en, this message translates to:
  /// **'Extra cost {amount}'**
  String extraCost(String amount);

  /// No description provided for @notPossible.
  ///
  /// In en, this message translates to:
  /// **'Not possible now'**
  String get notPossible;

  /// No description provided for @approvePlan.
  ///
  /// In en, this message translates to:
  /// **'Approve this plan'**
  String get approvePlan;

  /// No description provided for @approvalReason.
  ///
  /// In en, this message translates to:
  /// **'Confirm it\'s you to approve'**
  String get approvalReason;

  /// No description provided for @approvalConfirmTitle.
  ///
  /// In en, this message translates to:
  /// **'Approve?'**
  String get approvalConfirmTitle;

  /// No description provided for @approvalConfirmBody.
  ///
  /// In en, this message translates to:
  /// **'This phone has no screen lock, so confirm here. Saathi will carry out only what you approved.'**
  String get approvalConfirmBody;

  /// No description provided for @approve.
  ///
  /// In en, this message translates to:
  /// **'Approve'**
  String get approve;

  /// No description provided for @approvalCancelled.
  ///
  /// In en, this message translates to:
  /// **'Not approved. Nothing was done.'**
  String get approvalCancelled;

  /// No description provided for @trackLive.
  ///
  /// In en, this message translates to:
  /// **'Track live'**
  String get trackLive;

  /// No description provided for @needsConsent.
  ///
  /// In en, this message translates to:
  /// **'Link your bank through the Account Aggregator first, so Saathi can see what you can pay now.'**
  String get needsConsent;

  /// No description provided for @linkNow.
  ///
  /// In en, this message translates to:
  /// **'Link now'**
  String get linkNow;

  /// No description provided for @alertsTitle.
  ///
  /// In en, this message translates to:
  /// **'Alerts'**
  String get alertsTitle;

  /// No description provided for @markDone.
  ///
  /// In en, this message translates to:
  /// **'Mark as done'**
  String get markDone;

  /// No description provided for @dismiss.
  ///
  /// In en, this message translates to:
  /// **'Dismiss'**
  String get dismiss;

  /// No description provided for @whatYouCanDo.
  ///
  /// In en, this message translates to:
  /// **'What you can do'**
  String get whatYouCanDo;

  /// No description provided for @evidence.
  ///
  /// In en, this message translates to:
  /// **'Evidence'**
  String get evidence;

  /// No description provided for @dueBy.
  ///
  /// In en, this message translates to:
  /// **'Due {date}'**
  String dueBy(String date);

  /// No description provided for @consentsTitle.
  ///
  /// In en, this message translates to:
  /// **'Your data, your switch'**
  String get consentsTitle;

  /// No description provided for @consentsIntro.
  ///
  /// In en, this message translates to:
  /// **'Each switch is one permission you gave through the Account Aggregator. Turn one off and Saathi deletes the data it holds under it.'**
  String get consentsIntro;

  /// No description provided for @revokeAll.
  ///
  /// In en, this message translates to:
  /// **'Turn everything off'**
  String get revokeAll;

  /// No description provided for @revokeAllConfirm.
  ///
  /// In en, this message translates to:
  /// **'Stop all sharing? Saathi will delete every record it holds from your accounts.'**
  String get revokeAllConfirm;

  /// No description provided for @revokeConfirm.
  ///
  /// In en, this message translates to:
  /// **'Stop sharing for \"{title}\"? Saathi will delete the data it holds under it.'**
  String revokeConfirm(String title);

  /// No description provided for @turnOff.
  ///
  /// In en, this message translates to:
  /// **'Turn off'**
  String get turnOff;

  /// No description provided for @usedFor.
  ///
  /// In en, this message translates to:
  /// **'Used for: {uses}'**
  String usedFor(String uses);

  /// No description provided for @recordsHeld.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =0{No records held} =1{1 record held} other{{count} records held}}'**
  String recordsHeld(int count);

  /// No description provided for @consentPending.
  ///
  /// In en, this message translates to:
  /// **'Waiting for your approval on the Account Aggregator'**
  String get consentPending;

  /// No description provided for @expiresOn.
  ///
  /// In en, this message translates to:
  /// **'Until {date}'**
  String expiresOn(String date);

  /// No description provided for @approveOnAa.
  ///
  /// In en, this message translates to:
  /// **'Approve on Account Aggregator'**
  String get approveOnAa;

  /// No description provided for @familyTitle.
  ///
  /// In en, this message translates to:
  /// **'Family Circle'**
  String get familyTitle;

  /// No description provided for @myCircle.
  ///
  /// In en, this message translates to:
  /// **'People who can help you'**
  String get myCircle;

  /// No description provided for @memberOf.
  ///
  /// In en, this message translates to:
  /// **'People you can help'**
  String get memberOf;

  /// No description provided for @noOneYet.
  ///
  /// In en, this message translates to:
  /// **'No one yet.'**
  String get noOneYet;

  /// No description provided for @askToJoin.
  ///
  /// In en, this message translates to:
  /// **'Ask to join a family member\'s circle'**
  String get askToJoin;

  /// No description provided for @ownerPhone.
  ///
  /// In en, this message translates to:
  /// **'Their mobile number'**
  String get ownerPhone;

  /// No description provided for @relationLabel.
  ///
  /// In en, this message translates to:
  /// **'Your relation to them (e.g. son)'**
  String get relationLabel;

  /// No description provided for @aliasLabel.
  ///
  /// In en, this message translates to:
  /// **'What you call them (e.g. Baba)'**
  String get aliasLabel;

  /// No description provided for @sendRequest.
  ///
  /// In en, this message translates to:
  /// **'Send request'**
  String get sendRequest;

  /// No description provided for @requestSent.
  ///
  /// In en, this message translates to:
  /// **'Request sent. They\'ll get a code on their phone; ask them to accept it, or to read it out to you.'**
  String get requestSent;

  /// No description provided for @waitingToAccept.
  ///
  /// In en, this message translates to:
  /// **'Waiting for you to accept'**
  String get waitingToAccept;

  /// No description provided for @acceptWithCode.
  ///
  /// In en, this message translates to:
  /// **'Accept with code'**
  String get acceptWithCode;

  /// No description provided for @enterCodeFromPhone.
  ///
  /// In en, this message translates to:
  /// **'Enter the code sent to your phone'**
  String get enterCodeFromPhone;

  /// No description provided for @removeMember.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get removeMember;

  /// No description provided for @removeConfirm.
  ///
  /// In en, this message translates to:
  /// **'Remove {name} from your Family Circle? They lose access immediately.'**
  String removeConfirm(String name);

  /// No description provided for @scope_view_policy.
  ///
  /// In en, this message translates to:
  /// **'See your policies'**
  String get scope_view_policy;

  /// No description provided for @scope_raise_claim.
  ///
  /// In en, this message translates to:
  /// **'Start claims and SOS for you'**
  String get scope_raise_claim;

  /// No description provided for @scope_track_case.
  ///
  /// In en, this message translates to:
  /// **'See case updates'**
  String get scope_track_case;

  /// No description provided for @scope_view_accounts.
  ///
  /// In en, this message translates to:
  /// **'See your bank data'**
  String get scope_view_accounts;

  /// No description provided for @neverMoveMoney.
  ///
  /// In en, this message translates to:
  /// **'Nobody in your circle can move your money. Payments from your accounts need your own approval.'**
  String get neverMoveMoney;

  /// No description provided for @recoverTitle.
  ///
  /// In en, this message translates to:
  /// **'Recover'**
  String get recoverTitle;

  /// No description provided for @appealsTab.
  ///
  /// In en, this message translates to:
  /// **'Appeals'**
  String get appealsTab;

  /// No description provided for @moneyOwedTab.
  ///
  /// In en, this message translates to:
  /// **'Money owed'**
  String get moneyOwedTab;

  /// No description provided for @newAppeal.
  ///
  /// In en, this message translates to:
  /// **'Appeal a claim deduction'**
  String get newAppeal;

  /// No description provided for @pasteLetter.
  ///
  /// In en, this message translates to:
  /// **'Paste the insurer\'s settlement letter'**
  String get pasteLetter;

  /// No description provided for @draftAppeal.
  ///
  /// In en, this message translates to:
  /// **'Draft my appeal'**
  String get draftAppeal;

  /// No description provided for @noAppeals.
  ///
  /// In en, this message translates to:
  /// **'No appeals yet.'**
  String get noAppeals;

  /// No description provided for @deducted.
  ///
  /// In en, this message translates to:
  /// **'{amount} deducted'**
  String deducted(String amount);

  /// No description provided for @nextStepBy.
  ///
  /// In en, this message translates to:
  /// **'Next step by {date}'**
  String nextStepBy(String date);

  /// No description provided for @whyAppeal.
  ///
  /// In en, this message translates to:
  /// **'Why you can appeal'**
  String get whyAppeal;

  /// No description provided for @yourLetter.
  ///
  /// In en, this message translates to:
  /// **'Your appeal letter'**
  String get yourLetter;

  /// No description provided for @sources.
  ///
  /// In en, this message translates to:
  /// **'Sources'**
  String get sources;

  /// No description provided for @ladderTitle.
  ///
  /// In en, this message translates to:
  /// **'Where this goes'**
  String get ladderTitle;

  /// No description provided for @approveAndSend.
  ///
  /// In en, this message translates to:
  /// **'Approve and send to insurer'**
  String get approveAndSend;

  /// No description provided for @openPortal.
  ///
  /// In en, this message translates to:
  /// **'Approve and get the portal link'**
  String get openPortal;

  /// No description provided for @sentRef.
  ///
  /// In en, this message translates to:
  /// **'Sent · reference {ref}'**
  String sentRef(String ref);

  /// No description provided for @noMoneyOwed.
  ///
  /// In en, this message translates to:
  /// **'No money owed to you.'**
  String get noMoneyOwed;

  /// No description provided for @owedDueBy.
  ///
  /// In en, this message translates to:
  /// **'Refund due by {date}'**
  String owedDueBy(String date);

  /// No description provided for @owedCompensation.
  ///
  /// In en, this message translates to:
  /// **'{amount} compensation owed so far'**
  String owedCompensation(String amount);

  /// No description provided for @owedWithinTime.
  ///
  /// In en, this message translates to:
  /// **'Still within the RBI time limit'**
  String get owedWithinTime;

  /// No description provided for @owedRule.
  ///
  /// In en, this message translates to:
  /// **'RBI rule: refund within {days} days, then {amount} for each day late'**
  String owedRule(int days, String amount);

  /// No description provided for @raiseDispute.
  ///
  /// In en, this message translates to:
  /// **'Raise dispute'**
  String get raiseDispute;

  /// No description provided for @disputeRaised.
  ///
  /// In en, this message translates to:
  /// **'Dispute raised'**
  String get disputeRaised;

  /// No description provided for @refunded.
  ///
  /// In en, this message translates to:
  /// **'Refunded'**
  String get refunded;

  /// No description provided for @vaultTitle.
  ///
  /// In en, this message translates to:
  /// **'Emergency vault'**
  String get vaultTitle;

  /// No description provided for @vaultIntro.
  ///
  /// In en, this message translates to:
  /// **'Encrypted copies kept on this phone. They open even without internet.'**
  String get vaultIntro;

  /// No description provided for @addDocument.
  ///
  /// In en, this message translates to:
  /// **'Add a document'**
  String get addDocument;

  /// No description provided for @takePhoto.
  ///
  /// In en, this message translates to:
  /// **'Take a photo'**
  String get takePhoto;

  /// No description provided for @fromGallery.
  ///
  /// In en, this message translates to:
  /// **'Choose from gallery'**
  String get fromGallery;

  /// No description provided for @noDocuments.
  ///
  /// In en, this message translates to:
  /// **'No documents yet.'**
  String get noDocuments;

  /// No description provided for @deleteDocument.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get deleteDocument;

  /// No description provided for @doc_health_policy.
  ///
  /// In en, this message translates to:
  /// **'Health policy'**
  String get doc_health_policy;

  /// No description provided for @doc_prescription.
  ///
  /// In en, this message translates to:
  /// **'Prescription'**
  String get doc_prescription;

  /// No description provided for @doc_discharge_summary.
  ///
  /// In en, this message translates to:
  /// **'Discharge summary'**
  String get doc_discharge_summary;

  /// No description provided for @doc_kyc_masked.
  ///
  /// In en, this message translates to:
  /// **'ID proof (masked)'**
  String get doc_kyc_masked;

  /// No description provided for @doc_nominee_details.
  ///
  /// In en, this message translates to:
  /// **'Nominee details'**
  String get doc_nominee_details;

  /// No description provided for @doc_other.
  ///
  /// In en, this message translates to:
  /// **'Other document'**
  String get doc_other;

  /// No description provided for @timelineTitle.
  ///
  /// In en, this message translates to:
  /// **'Case timeline'**
  String get timelineTitle;

  /// No description provided for @live.
  ///
  /// In en, this message translates to:
  /// **'Live'**
  String get live;

  /// No description provided for @reconnecting.
  ///
  /// In en, this message translates to:
  /// **'Reconnecting…'**
  String get reconnecting;

  /// No description provided for @savedCopy.
  ///
  /// In en, this message translates to:
  /// **'Offline: showing the last saved copy'**
  String get savedCopy;

  /// No description provided for @caseNotFound.
  ///
  /// In en, this message translates to:
  /// **'This case is not available to you.'**
  String get caseNotFound;

  /// No description provided for @moreTitle.
  ///
  /// In en, this message translates to:
  /// **'More'**
  String get moreTitle;

  /// No description provided for @settingsLanguage.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get settingsLanguage;

  /// No description provided for @biometricLock.
  ///
  /// In en, this message translates to:
  /// **'Lock with fingerprint or face'**
  String get biometricLock;

  /// No description provided for @biometricLockHint.
  ///
  /// In en, this message translates to:
  /// **'Asked when you open FinSaathi and before every approval'**
  String get biometricLockHint;

  /// No description provided for @humanSaathi.
  ///
  /// In en, this message translates to:
  /// **'Talk to a Human Saathi'**
  String get humanSaathi;

  /// No description provided for @humanSaathiNotSet.
  ///
  /// In en, this message translates to:
  /// **'The Human Saathi helpline is not set up in this build.'**
  String get humanSaathiNotSet;

  /// No description provided for @callNow.
  ///
  /// In en, this message translates to:
  /// **'Call'**
  String get callNow;

  /// No description provided for @signOut.
  ///
  /// In en, this message translates to:
  /// **'Sign out'**
  String get signOut;

  /// No description provided for @demoTools.
  ///
  /// In en, this message translates to:
  /// **'Demo tools'**
  String get demoTools;

  /// No description provided for @seedRahul.
  ///
  /// In en, this message translates to:
  /// **'Load the Rahul demo data'**
  String get seedRahul;

  /// No description provided for @jumpTo.
  ///
  /// In en, this message translates to:
  /// **'Jump to {label}'**
  String jumpTo(String label);

  /// No description provided for @runSignals.
  ///
  /// In en, this message translates to:
  /// **'Run today\'s checks'**
  String get runSignals;

  /// No description provided for @demoDone.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get demoDone;

  /// No description provided for @lockedTitle.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi is locked'**
  String get lockedTitle;

  /// No description provided for @unlock.
  ///
  /// In en, this message translates to:
  /// **'Unlock'**
  String get unlock;

  /// No description provided for @scamSos.
  ///
  /// In en, this message translates to:
  /// **'Scam SOS'**
  String get scamSos;

  /// No description provided for @scamSosIntro.
  ///
  /// In en, this message translates to:
  /// **'If you were tricked, or money left your account without you, act now. Saathi will ask your banks to block UPI and cards, help you report it on 1930, and draft a complaint to your bank.'**
  String get scamSosIntro;

  /// No description provided for @suspiciousPayments.
  ///
  /// In en, this message translates to:
  /// **'Payments that look wrong'**
  String get suspiciousPayments;

  /// No description provided for @noSuspicious.
  ///
  /// In en, this message translates to:
  /// **'Saathi found no suspicious payments in the last 3 days. You can still block your accounts and get help.'**
  String get noSuspicious;

  /// No description provided for @dontApprove.
  ///
  /// In en, this message translates to:
  /// **'Don\'t approve'**
  String get dontApprove;

  /// No description provided for @collectRequestFrom.
  ///
  /// In en, this message translates to:
  /// **'{amount} request from {handle}'**
  String collectRequestFrom(String amount, String handle);

  /// No description provided for @paymentTo.
  ///
  /// In en, this message translates to:
  /// **'{amount} to {payee}'**
  String paymentTo(String amount, String payee);

  /// No description provided for @blockAndReport.
  ///
  /// In en, this message translates to:
  /// **'Block and report'**
  String get blockAndReport;

  /// No description provided for @blockingTitle.
  ///
  /// In en, this message translates to:
  /// **'Blocking'**
  String get blockingTitle;

  /// No description provided for @nothingBlocked.
  ///
  /// In en, this message translates to:
  /// **'Nothing was blocked automatically. Do the steps below now.'**
  String get nothingBlocked;

  /// No description provided for @partlyBlocked.
  ///
  /// In en, this message translates to:
  /// **'Only what is marked blocked is blocked. Do the steps for the rest now.'**
  String get partlyBlocked;

  /// No description provided for @channelUpi.
  ///
  /// In en, this message translates to:
  /// **'UPI'**
  String get channelUpi;

  /// No description provided for @channelCard.
  ///
  /// In en, this message translates to:
  /// **'Debit card'**
  String get channelCard;

  /// No description provided for @outcomeBlocked.
  ///
  /// In en, this message translates to:
  /// **'{channel} blocked on {account}, confirmed by {bank}'**
  String outcomeBlocked(String channel, String account, String bank);

  /// No description provided for @outcomeRequested.
  ///
  /// In en, this message translates to:
  /// **'{channel} on {account}: block requested, {bank} has not confirmed it'**
  String outcomeRequested(String channel, String account, String bank);

  /// No description provided for @outcomeNotBlocked.
  ///
  /// In en, this message translates to:
  /// **'{channel} on {account} is NOT blocked. Saathi cannot block it for you.'**
  String outcomeNotBlocked(String channel, String account);

  /// No description provided for @bankReference.
  ///
  /// In en, this message translates to:
  /// **'Bank reference {ref}'**
  String bankReference(String ref);

  /// No description provided for @doTheseSteps.
  ///
  /// In en, this message translates to:
  /// **'Do this now'**
  String get doTheseSteps;

  /// No description provided for @reportTitle.
  ///
  /// In en, this message translates to:
  /// **'Report it'**
  String get reportTitle;

  /// No description provided for @callNumber.
  ///
  /// In en, this message translates to:
  /// **'Call {number}'**
  String callNumber(String number);

  /// No description provided for @openReportPortal.
  ///
  /// In en, this message translates to:
  /// **'Open cybercrime.gov.in'**
  String get openReportPortal;

  /// No description provided for @fileWithin.
  ///
  /// In en, this message translates to:
  /// **'After the call, file the complaint on {portal} within {hours} hours, using the acknowledgement number you get by SMS.'**
  String fileWithin(String portal, int hours);

  /// No description provided for @whatToTell.
  ///
  /// In en, this message translates to:
  /// **'What to tell them'**
  String get whatToTell;

  /// No description provided for @copy.
  ///
  /// In en, this message translates to:
  /// **'Copy'**
  String get copy;

  /// No description provided for @copied.
  ///
  /// In en, this message translates to:
  /// **'Copied'**
  String get copied;

  /// No description provided for @bankComplaint.
  ///
  /// In en, this message translates to:
  /// **'Complaint to your bank'**
  String get bankComplaint;

  /// No description provided for @trackCase.
  ///
  /// In en, this message translates to:
  /// **'Track this case'**
  String get trackCase;

  /// No description provided for @cashlessHospitals.
  ///
  /// In en, this message translates to:
  /// **'Cashless hospitals'**
  String get cashlessHospitals;

  /// No description provided for @myPolicy.
  ///
  /// In en, this message translates to:
  /// **'My policy'**
  String get myPolicy;

  /// No description provided for @policyOf.
  ///
  /// In en, this message translates to:
  /// **'{owner}\'s policy'**
  String policyOf(String owner);

  /// No description provided for @nearYou.
  ///
  /// In en, this message translates to:
  /// **'Near you'**
  String get nearYou;

  /// No description provided for @nearCityCentre.
  ///
  /// In en, this message translates to:
  /// **'Near the centre of {city} (location not shared)'**
  String nearCityCentre(String city);

  /// No description provided for @cashlessBadge.
  ///
  /// In en, this message translates to:
  /// **'Cashless'**
  String get cashlessBadge;

  /// No description provided for @inNetworkPayClaim.
  ///
  /// In en, this message translates to:
  /// **'In network: pay, then claim'**
  String get inNetworkPayClaim;

  /// No description provided for @notInNetwork.
  ///
  /// In en, this message translates to:
  /// **'Not in network'**
  String get notInNetwork;

  /// No description provided for @emergency247.
  ///
  /// In en, this message translates to:
  /// **'24x7 emergency'**
  String get emergency247;

  /// No description provided for @kmAway.
  ///
  /// In en, this message translates to:
  /// **'{km} km away'**
  String kmAway(String km);

  /// No description provided for @directions.
  ///
  /// In en, this message translates to:
  /// **'Directions'**
  String get directions;

  /// No description provided for @noPolicies.
  ///
  /// In en, this message translates to:
  /// **'No health policy to search with. Add yours to the vault, or ask a family member to share theirs.'**
  String get noPolicies;

  /// No description provided for @noHospitals.
  ///
  /// In en, this message translates to:
  /// **'No network hospitals within 15 km.'**
  String get noHospitals;

  /// No description provided for @preauthTitle.
  ///
  /// In en, this message translates to:
  /// **'Cashless pre-authorisation'**
  String get preauthTitle;

  /// No description provided for @preauth_approved.
  ///
  /// In en, this message translates to:
  /// **'Approved: {amount}'**
  String preauth_approved(String amount);

  /// No description provided for @preauth_final_bill_submitted.
  ///
  /// In en, this message translates to:
  /// **'Final bill of {amount} sent to the insurer'**
  String preauth_final_bill_submitted(String amount);

  /// No description provided for @preauth_settled.
  ///
  /// In en, this message translates to:
  /// **'Settled: {amount} paid, {deducted} deducted'**
  String preauth_settled(String amount, String deducted);

  /// No description provided for @refresh.
  ///
  /// In en, this message translates to:
  /// **'Refresh'**
  String get refresh;

  /// No description provided for @sharedBy.
  ///
  /// In en, this message translates to:
  /// **'Shared with you by {owner}'**
  String sharedBy(String owner);

  /// No description provided for @sharedWithNames.
  ///
  /// In en, this message translates to:
  /// **'Shared with {names}'**
  String sharedWithNames(String names);

  /// No description provided for @shareDocument.
  ///
  /// In en, this message translates to:
  /// **'Share'**
  String get shareDocument;

  /// No description provided for @stopSharingWith.
  ///
  /// In en, this message translates to:
  /// **'Stop sharing with {name}'**
  String stopSharingWith(String name);

  /// No description provided for @shareWith.
  ///
  /// In en, this message translates to:
  /// **'Share with'**
  String get shareWith;

  /// No description provided for @noOneToShareWith.
  ///
  /// In en, this message translates to:
  /// **'Add family members to your circle to share documents.'**
  String get noOneToShareWith;

  /// No description provided for @savedOffline.
  ///
  /// In en, this message translates to:
  /// **'Saved on this phone'**
  String get savedOffline;

  /// No description provided for @vaultOffline.
  ///
  /// In en, this message translates to:
  /// **'Offline: showing the copies saved on this phone'**
  String get vaultOffline;

  /// No description provided for @pdfSavedOffline.
  ///
  /// In en, this message translates to:
  /// **'PDF, {size} KB. The encrypted copy is saved on this phone; in-app PDF preview is not built yet.'**
  String pdfSavedOffline(String size);

  /// No description provided for @deleteDocConfirm.
  ///
  /// In en, this message translates to:
  /// **'Delete this document? Everyone it is shared with loses it too.'**
  String get deleteDocConfirm;

  /// No description provided for @doc_settlement_letter.
  ///
  /// In en, this message translates to:
  /// **'Settlement letter'**
  String get doc_settlement_letter;

  /// No description provided for @doc_estimate.
  ///
  /// In en, this message translates to:
  /// **'Hospital estimate'**
  String get doc_estimate;

  /// No description provided for @doc_bill.
  ///
  /// In en, this message translates to:
  /// **'Hospital bill'**
  String get doc_bill;

  /// No description provided for @obStepOf.
  ///
  /// In en, this message translates to:
  /// **'Step {current} of {total}'**
  String obStepOf(int current, int total);

  /// No description provided for @obWelcomeTitle.
  ///
  /// In en, this message translates to:
  /// **'Life happened? Tell Saathi.'**
  String get obWelcomeTitle;

  /// No description provided for @obWelcomeBody.
  ///
  /// In en, this message translates to:
  /// **'One clear plan for any money emergency, in under two minutes.'**
  String get obWelcomeBody;

  /// No description provided for @obGetStarted.
  ///
  /// In en, this message translates to:
  /// **'Get started'**
  String get obGetStarted;

  /// No description provided for @obHaveAccount.
  ///
  /// In en, this message translates to:
  /// **'I already have an account'**
  String get obHaveAccount;

  /// No description provided for @obLanguageTitle.
  ///
  /// In en, this message translates to:
  /// **'Which language should Saathi speak?'**
  String get obLanguageTitle;

  /// No description provided for @obLanguageBody.
  ///
  /// In en, this message translates to:
  /// **'You can change this any time. You can also mix languages when you talk.'**
  String get obLanguageBody;

  /// No description provided for @obPhoneBody.
  ///
  /// In en, this message translates to:
  /// **'We\'ll send a 6-digit code to this number. New to FinSaathi? This creates your account.'**
  String get obPhoneBody;

  /// No description provided for @obSentTo.
  ///
  /// In en, this message translates to:
  /// **'Sent to {phone}.'**
  String obSentTo(String phone);

  /// No description provided for @obChange.
  ///
  /// In en, this message translates to:
  /// **'Change'**
  String get obChange;

  /// No description provided for @obResendIn.
  ///
  /// In en, this message translates to:
  /// **'Resend code in {time}'**
  String obResendIn(String time);

  /// No description provided for @obResend.
  ///
  /// In en, this message translates to:
  /// **'Resend code'**
  String get obResend;

  /// No description provided for @obResent.
  ///
  /// In en, this message translates to:
  /// **'We\'ve sent a new code.'**
  String get obResent;

  /// No description provided for @obNeverShare.
  ///
  /// In en, this message translates to:
  /// **'Never share this code. Saathi will never call you to ask for it.'**
  String get obNeverShare;

  /// No description provided for @obCodeIncomplete.
  ///
  /// In en, this message translates to:
  /// **'Enter all 6 digits of the code.'**
  String get obCodeIncomplete;

  /// No description provided for @obCodeWrong.
  ///
  /// In en, this message translates to:
  /// **'That code didn\'t match. Check the SMS and try again.'**
  String get obCodeWrong;

  /// No description provided for @obLocked.
  ///
  /// In en, this message translates to:
  /// **'Too many attempts. Try again in {minutes, plural, =1{1 minute} other{{minutes} minutes}}.'**
  String obLocked(int minutes);

  /// No description provided for @obTooManyCodes.
  ///
  /// In en, this message translates to:
  /// **'You\'ve asked for too many codes. Try again in {minutes, plural, =1{1 minute} other{{minutes} minutes}}.'**
  String obTooManyCodes(int minutes);

  /// No description provided for @obCodeExpired.
  ///
  /// In en, this message translates to:
  /// **'This code has expired. Ask for a new one.'**
  String get obCodeExpired;

  /// No description provided for @obCodeMissing.
  ///
  /// In en, this message translates to:
  /// **'No code is waiting for this number. Ask for a new one.'**
  String get obCodeMissing;

  /// No description provided for @obProfileBody.
  ///
  /// In en, this message translates to:
  /// **'Saathi uses your name in plans and your city to compare hospital costs.'**
  String get obProfileBody;

  /// No description provided for @obLinkTitle.
  ///
  /// In en, this message translates to:
  /// **'Link your accounts safely'**
  String get obLinkTitle;

  /// No description provided for @obLinkBody.
  ///
  /// In en, this message translates to:
  /// **'Saathi uses India\'s Account Aggregator network so it can warn you early and plan accurately.'**
  String get obLinkBody;

  /// No description provided for @obLink1Title.
  ///
  /// In en, this message translates to:
  /// **'You approve every share'**
  String get obLink1Title;

  /// No description provided for @obLink1Body.
  ///
  /// In en, this message translates to:
  /// **'On the Account Aggregator\'s own screen'**
  String get obLink1Body;

  /// No description provided for @obLink2Title.
  ///
  /// In en, this message translates to:
  /// **'We never see your passwords'**
  String get obLink2Title;

  /// No description provided for @obLink2Body.
  ///
  /// In en, this message translates to:
  /// **'Only the data you choose, for the reason you choose'**
  String get obLink2Body;

  /// No description provided for @obLink3Title.
  ///
  /// In en, this message translates to:
  /// **'Stop sharing any time'**
  String get obLink3Title;

  /// No description provided for @obLink3Body.
  ///
  /// In en, this message translates to:
  /// **'One switch per account in Settings'**
  String get obLink3Body;

  /// No description provided for @obLinkAction.
  ///
  /// In en, this message translates to:
  /// **'Link accounts'**
  String get obLinkAction;

  /// No description provided for @obLinkSosNote.
  ///
  /// In en, this message translates to:
  /// **'Money SOS works even if you skip this.'**
  String get obLinkSosNote;

  /// No description provided for @obLinkNotDone.
  ///
  /// In en, this message translates to:
  /// **'Your accounts aren\'t linked yet. You can try again, or skip and link them later.'**
  String get obLinkNotDone;

  /// No description provided for @obAllSetTitle.
  ///
  /// In en, this message translates to:
  /// **'You\'re all set, {name}'**
  String obAllSetTitle(String name);

  /// No description provided for @obAllSetLinked.
  ///
  /// In en, this message translates to:
  /// **'Saathi is now keeping watch. Your readiness score is ready.'**
  String get obAllSetLinked;

  /// No description provided for @obAllSetSkipped.
  ///
  /// In en, this message translates to:
  /// **'Money SOS is ready whenever you need it. Link accounts later to get early warnings and your score.'**
  String get obAllSetSkipped;

  /// No description provided for @obScoreOf.
  ///
  /// In en, this message translates to:
  /// **'{score} out of 100'**
  String obScoreOf(int score);

  /// No description provided for @obTopFix.
  ///
  /// In en, this message translates to:
  /// **'Top fix: {fix}'**
  String obTopFix(String fix);

  /// No description provided for @obScoreLater.
  ///
  /// In en, this message translates to:
  /// **'Link accounts to see your readiness score'**
  String get obScoreLater;

  /// No description provided for @obFingerprint.
  ///
  /// In en, this message translates to:
  /// **'Turn on fingerprint lock for approvals'**
  String get obFingerprint;

  /// No description provided for @obGoHome.
  ///
  /// In en, this message translates to:
  /// **'Go to home'**
  String get obGoHome;
}

class _AppLocalizationsDelegate extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) => <String>['en', 'hi', 'mr'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'hi':
      return AppLocalizationsHi();
    case 'mr':
      return AppLocalizationsMr();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
