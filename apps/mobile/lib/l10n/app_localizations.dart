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

  /// No description provided for @caseReference.
  ///
  /// In en, this message translates to:
  /// **'Case reference for the hospital desk: {reference}'**
  String caseReference(String reference);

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

  /// No description provided for @chatTitle.
  ///
  /// In en, this message translates to:
  /// **'Saathi'**
  String get chatTitle;

  /// No description provided for @chatEmptyTitle.
  ///
  /// In en, this message translates to:
  /// **'Hi, I\'m Saathi'**
  String get chatEmptyTitle;

  /// No description provided for @chatEmptyBody.
  ///
  /// In en, this message translates to:
  /// **'Tell me any money worry in your own words: a hospital bill, a scam, a late salary or a big purchase. I\'ll show you where every number comes from.'**
  String get chatEmptyBody;

  /// No description provided for @chatStarterCar.
  ///
  /// In en, this message translates to:
  /// **'I want to buy a car'**
  String get chatStarterCar;

  /// No description provided for @chatStarterSalary.
  ///
  /// In en, this message translates to:
  /// **'My salary is late'**
  String get chatStarterSalary;

  /// No description provided for @chatStarterHospital.
  ///
  /// In en, this message translates to:
  /// **'Hospital emergency'**
  String get chatStarterHospital;

  /// No description provided for @chatStarterScam.
  ///
  /// In en, this message translates to:
  /// **'I was scammed'**
  String get chatStarterScam;

  /// No description provided for @chatHint.
  ///
  /// In en, this message translates to:
  /// **'Type your money worry…'**
  String get chatHint;

  /// No description provided for @chatSend.
  ///
  /// In en, this message translates to:
  /// **'Send'**
  String get chatSend;

  /// No description provided for @chatMicStart.
  ///
  /// In en, this message translates to:
  /// **'Speak your message'**
  String get chatMicStart;

  /// No description provided for @chatMicStop.
  ///
  /// In en, this message translates to:
  /// **'Stop recording'**
  String get chatMicStop;

  /// No description provided for @chatTranscriptCheck.
  ///
  /// In en, this message translates to:
  /// **'Check this is what you said, then send.'**
  String get chatTranscriptCheck;

  /// No description provided for @chatTyping.
  ///
  /// In en, this message translates to:
  /// **'Saathi is typing…'**
  String get chatTyping;

  /// No description provided for @chatYouSaid.
  ///
  /// In en, this message translates to:
  /// **'You said: {text}'**
  String chatYouSaid(String text);

  /// No description provided for @chatSaathiSaid.
  ///
  /// In en, this message translates to:
  /// **'Saathi said: {text}'**
  String chatSaathiSaid(String text);

  /// No description provided for @chatNotSent.
  ///
  /// In en, this message translates to:
  /// **'Not sent.'**
  String get chatNotSent;

  /// No description provided for @chatHistory.
  ///
  /// In en, this message translates to:
  /// **'Your conversations'**
  String get chatHistory;

  /// No description provided for @chatNoConversations.
  ///
  /// In en, this message translates to:
  /// **'No conversations yet.'**
  String get chatNoConversations;

  /// No description provided for @chatNewConversation.
  ///
  /// In en, this message translates to:
  /// **'New conversation'**
  String get chatNewConversation;

  /// No description provided for @chatUpdated.
  ///
  /// In en, this message translates to:
  /// **'Updated {date}'**
  String chatUpdated(String date);

  /// No description provided for @chatOptionsFor.
  ///
  /// In en, this message translates to:
  /// **'Options for {title}'**
  String chatOptionsFor(String title);

  /// No description provided for @chatRename.
  ///
  /// In en, this message translates to:
  /// **'Rename'**
  String get chatRename;

  /// No description provided for @chatRenameTitle.
  ///
  /// In en, this message translates to:
  /// **'Rename conversation'**
  String get chatRenameTitle;

  /// No description provided for @chatSave.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get chatSave;

  /// No description provided for @chatDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get chatDelete;

  /// No description provided for @chatDeleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'Delete this conversation? This cannot be undone.'**
  String get chatDeleteConfirm;

  /// No description provided for @chatCashflowTitle.
  ///
  /// In en, this message translates to:
  /// **'Your cash flow'**
  String get chatCashflowTitle;

  /// No description provided for @chatBalanceOn.
  ///
  /// In en, this message translates to:
  /// **'Balance on {date}'**
  String chatBalanceOn(String date);

  /// No description provided for @chatLowestOn.
  ///
  /// In en, this message translates to:
  /// **'Lowest expected, {date}'**
  String chatLowestOn(String date);

  /// No description provided for @chatNextEmiOn.
  ///
  /// In en, this message translates to:
  /// **'Next EMI, {date}'**
  String chatNextEmiOn(String date);

  /// No description provided for @chatShortfallOn.
  ///
  /// In en, this message translates to:
  /// **'Short by, {date}'**
  String chatShortfallOn(String date);

  /// No description provided for @chatBalanceTrend.
  ///
  /// In en, this message translates to:
  /// **'Expected balance over the next {days} days'**
  String chatBalanceTrend(int days);

  /// No description provided for @goalsTitle.
  ///
  /// In en, this message translates to:
  /// **'Goals'**
  String get goalsTitle;

  /// No description provided for @goalsAdd.
  ///
  /// In en, this message translates to:
  /// **'Add a goal'**
  String get goalsAdd;

  /// No description provided for @goalsEmptyTitle.
  ///
  /// In en, this message translates to:
  /// **'No goals yet'**
  String get goalsEmptyTitle;

  /// No description provided for @goalsEmptyBody.
  ///
  /// In en, this message translates to:
  /// **'Saving for a car, a home or a rainy day? Add a goal and Saathi works out how much to put aside each month.'**
  String get goalsEmptyBody;

  /// No description provided for @goalsAskHint.
  ///
  /// In en, this message translates to:
  /// **'Or tell Saathi in your own words, like “I want to save 10 lakh for a car by December 2028”.'**
  String get goalsAskHint;

  /// No description provided for @goalsAskSaathi.
  ///
  /// In en, this message translates to:
  /// **'Ask Saathi'**
  String get goalsAskSaathi;

  /// No description provided for @goalsCompletedSection.
  ///
  /// In en, this message translates to:
  /// **'Completed ({count})'**
  String goalsCompletedSection(int count);

  /// No description provided for @goalsAllComplete.
  ///
  /// In en, this message translates to:
  /// **'Every goal is complete. Add a new one when you\'re ready.'**
  String get goalsAllComplete;

  /// No description provided for @goalsStatusActive.
  ///
  /// In en, this message translates to:
  /// **'Active'**
  String get goalsStatusActive;

  /// No description provided for @goalsStatusPaused.
  ///
  /// In en, this message translates to:
  /// **'Paused'**
  String get goalsStatusPaused;

  /// No description provided for @goalsStatusCompleted.
  ///
  /// In en, this message translates to:
  /// **'Completed'**
  String get goalsStatusCompleted;

  /// No description provided for @goalsSavedOf.
  ///
  /// In en, this message translates to:
  /// **'{saved} saved of {target}'**
  String goalsSavedOf(String saved, String target);

  /// No description provided for @goalsProgress.
  ///
  /// In en, this message translates to:
  /// **'{percent}% saved'**
  String goalsProgress(int percent);

  /// No description provided for @goalsRemaining.
  ///
  /// In en, this message translates to:
  /// **'Still to save'**
  String get goalsRemaining;

  /// No description provided for @goalsRequiredMonthly.
  ///
  /// In en, this message translates to:
  /// **'Needed each month'**
  String get goalsRequiredMonthly;

  /// No description provided for @goalsTargetMonth.
  ///
  /// In en, this message translates to:
  /// **'Target month'**
  String get goalsTargetMonth;

  /// No description provided for @goalsExpected.
  ///
  /// In en, this message translates to:
  /// **'Expected to finish'**
  String get goalsExpected;

  /// No description provided for @goalsOnTrack.
  ///
  /// In en, this message translates to:
  /// **'On track for your target month'**
  String get goalsOnTrack;

  /// No description provided for @goalsOffTrack.
  ///
  /// In en, this message translates to:
  /// **'Not on track at your current monthly amount'**
  String get goalsOffTrack;

  /// No description provided for @goalsOptionsFor.
  ///
  /// In en, this message translates to:
  /// **'Options for {name}'**
  String goalsOptionsFor(String name);

  /// No description provided for @goalsEdit.
  ///
  /// In en, this message translates to:
  /// **'Edit'**
  String get goalsEdit;

  /// No description provided for @goalsPause.
  ///
  /// In en, this message translates to:
  /// **'Pause'**
  String get goalsPause;

  /// No description provided for @goalsResume.
  ///
  /// In en, this message translates to:
  /// **'Resume'**
  String get goalsResume;

  /// No description provided for @goalsComplete.
  ///
  /// In en, this message translates to:
  /// **'Mark complete'**
  String get goalsComplete;

  /// No description provided for @goalsReopen.
  ///
  /// In en, this message translates to:
  /// **'Reopen'**
  String get goalsReopen;

  /// No description provided for @goalsDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get goalsDelete;

  /// No description provided for @goalsDeleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'Delete the goal “{name}”? This cannot be undone.'**
  String goalsDeleteConfirm(String name);

  /// No description provided for @goalsNewTitle.
  ///
  /// In en, this message translates to:
  /// **'New goal'**
  String get goalsNewTitle;

  /// No description provided for @goalsEditTitle.
  ///
  /// In en, this message translates to:
  /// **'Edit goal'**
  String get goalsEditTitle;

  /// No description provided for @goalsName.
  ///
  /// In en, this message translates to:
  /// **'Goal name'**
  String get goalsName;

  /// No description provided for @goalsType.
  ///
  /// In en, this message translates to:
  /// **'Type'**
  String get goalsType;

  /// No description provided for @goalsTargetAmount.
  ///
  /// In en, this message translates to:
  /// **'Target amount (₹)'**
  String get goalsTargetAmount;

  /// No description provided for @goalsCurrentSavings.
  ///
  /// In en, this message translates to:
  /// **'Saved so far (₹)'**
  String get goalsCurrentSavings;

  /// No description provided for @goalsMonthlyContribution.
  ///
  /// In en, this message translates to:
  /// **'Monthly saving (₹, optional)'**
  String get goalsMonthlyContribution;

  /// No description provided for @goalsTargetMonthOptional.
  ///
  /// In en, this message translates to:
  /// **'Target month (optional)'**
  String get goalsTargetMonthOptional;

  /// No description provided for @goalsNoTargetMonth.
  ///
  /// In en, this message translates to:
  /// **'Not set'**
  String get goalsNoTargetMonth;

  /// No description provided for @goalsClearMonth.
  ///
  /// In en, this message translates to:
  /// **'Clear target month'**
  String get goalsClearMonth;

  /// No description provided for @goalsPickMonth.
  ///
  /// In en, this message translates to:
  /// **'Choose the target month'**
  String get goalsPickMonth;

  /// No description provided for @goalsPreviousYear.
  ///
  /// In en, this message translates to:
  /// **'Previous year'**
  String get goalsPreviousYear;

  /// No description provided for @goalsNextYear.
  ///
  /// In en, this message translates to:
  /// **'Next year'**
  String get goalsNextYear;

  /// No description provided for @goalsPriority.
  ///
  /// In en, this message translates to:
  /// **'Priority'**
  String get goalsPriority;

  /// No description provided for @goalsPriorityHigh.
  ///
  /// In en, this message translates to:
  /// **'High'**
  String get goalsPriorityHigh;

  /// No description provided for @goalsPriorityMedium.
  ///
  /// In en, this message translates to:
  /// **'Medium'**
  String get goalsPriorityMedium;

  /// No description provided for @goalsPriorityLow.
  ///
  /// In en, this message translates to:
  /// **'Low'**
  String get goalsPriorityLow;

  /// No description provided for @goalsTypeEmergencyFund.
  ///
  /// In en, this message translates to:
  /// **'Emergency fund'**
  String get goalsTypeEmergencyFund;

  /// No description provided for @goalsTypeHome.
  ///
  /// In en, this message translates to:
  /// **'House'**
  String get goalsTypeHome;

  /// No description provided for @goalsTypeVehicle.
  ///
  /// In en, this message translates to:
  /// **'Vehicle'**
  String get goalsTypeVehicle;

  /// No description provided for @goalsTypeEducation.
  ///
  /// In en, this message translates to:
  /// **'Education'**
  String get goalsTypeEducation;

  /// No description provided for @goalsTypeWedding.
  ///
  /// In en, this message translates to:
  /// **'Wedding'**
  String get goalsTypeWedding;

  /// No description provided for @goalsTypeTravel.
  ///
  /// In en, this message translates to:
  /// **'Travel'**
  String get goalsTypeTravel;

  /// No description provided for @goalsTypeRetirement.
  ///
  /// In en, this message translates to:
  /// **'Retirement'**
  String get goalsTypeRetirement;

  /// No description provided for @goalsTypeDebtRepayment.
  ///
  /// In en, this message translates to:
  /// **'Pay off a loan'**
  String get goalsTypeDebtRepayment;

  /// No description provided for @goalsTypeCustom.
  ///
  /// In en, this message translates to:
  /// **'Something else'**
  String get goalsTypeCustom;

  /// No description provided for @goalsFieldRequired.
  ///
  /// In en, this message translates to:
  /// **'Please fill this in'**
  String get goalsFieldRequired;

  /// No description provided for @goalsChooseType.
  ///
  /// In en, this message translates to:
  /// **'Choose a type'**
  String get goalsChooseType;

  /// No description provided for @goalsAmountFormat.
  ///
  /// In en, this message translates to:
  /// **'Enter rupees in digits, like 150000'**
  String get goalsAmountFormat;

  /// No description provided for @goalsSave.
  ///
  /// In en, this message translates to:
  /// **'Save goal'**
  String get goalsSave;

  /// No description provided for @goalsSavedTitle.
  ///
  /// In en, this message translates to:
  /// **'Goal saved'**
  String get goalsSavedTitle;

  /// No description provided for @goalsSavedBody.
  ///
  /// In en, this message translates to:
  /// **'Saathi worked out these figures from what you entered.'**
  String get goalsSavedBody;

  /// No description provided for @goalsDone.
  ///
  /// In en, this message translates to:
  /// **'Done'**
  String get goalsDone;

  /// No description provided for @goalsDraftTitle.
  ///
  /// In en, this message translates to:
  /// **'Goal to save for'**
  String get goalsDraftTitle;

  /// No description provided for @goalsTarget.
  ///
  /// In en, this message translates to:
  /// **'Target'**
  String get goalsTarget;

  /// No description provided for @goalsSavedSoFar.
  ///
  /// In en, this message translates to:
  /// **'Saved so far'**
  String get goalsSavedSoFar;

  /// No description provided for @goalsHomeTitle.
  ///
  /// In en, this message translates to:
  /// **'Your goals'**
  String get goalsHomeTitle;

  /// No description provided for @goalsHomeEmpty.
  ///
  /// In en, this message translates to:
  /// **'Saving for something? Set a goal and Saathi shows how much to put aside each month.'**
  String get goalsHomeEmpty;

  /// No description provided for @goalsSetGoal.
  ///
  /// In en, this message translates to:
  /// **'Set a goal'**
  String get goalsSetGoal;

  /// No description provided for @goalsNeededEachMonth.
  ///
  /// In en, this message translates to:
  /// **'Needed each month: {amount}'**
  String goalsNeededEachMonth(String amount);

  /// No description provided for @goalsYes.
  ///
  /// In en, this message translates to:
  /// **'Yes'**
  String get goalsYes;

  /// No description provided for @goalsNo.
  ///
  /// In en, this message translates to:
  /// **'No'**
  String get goalsNo;

  /// No description provided for @loansTitle.
  ///
  /// In en, this message translates to:
  /// **'Compare loans'**
  String get loansTitle;

  /// No description provided for @loansMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Ranked by the most each loan could cost you'**
  String get loansMoreSubtitle;

  /// No description provided for @loansIntro.
  ///
  /// In en, this message translates to:
  /// **'See what each lender could charge you, side by side. You apply on the lender\'s own site.'**
  String get loansIntro;

  /// No description provided for @loansCategory.
  ///
  /// In en, this message translates to:
  /// **'Type of loan'**
  String get loansCategory;

  /// No description provided for @loansCategoryPersonal.
  ///
  /// In en, this message translates to:
  /// **'Personal'**
  String get loansCategoryPersonal;

  /// No description provided for @loansCategoryCar.
  ///
  /// In en, this message translates to:
  /// **'Car'**
  String get loansCategoryCar;

  /// No description provided for @loansCategoryTwoWheeler.
  ///
  /// In en, this message translates to:
  /// **'Two-wheeler'**
  String get loansCategoryTwoWheeler;

  /// No description provided for @loansCategoryHome.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get loansCategoryHome;

  /// No description provided for @loansAmount.
  ///
  /// In en, this message translates to:
  /// **'Loan amount (₹)'**
  String get loansAmount;

  /// No description provided for @loansTenure.
  ///
  /// In en, this message translates to:
  /// **'Loan length'**
  String get loansTenure;

  /// No description provided for @loansTenureUsual.
  ///
  /// In en, this message translates to:
  /// **'Leave empty for the usual {months} months'**
  String loansTenureUsual(int months);

  /// No description provided for @loansTenureDefault.
  ///
  /// In en, this message translates to:
  /// **'Leave empty for the usual length'**
  String get loansTenureDefault;

  /// No description provided for @loansMonths.
  ///
  /// In en, this message translates to:
  /// **'Months'**
  String get loansMonths;

  /// No description provided for @loansYears.
  ///
  /// In en, this message translates to:
  /// **'Years'**
  String get loansYears;

  /// No description provided for @loansTenureRange.
  ///
  /// In en, this message translates to:
  /// **'Choose between {min} and {max} months'**
  String loansTenureRange(int min, int max);

  /// No description provided for @loansWholeNumber.
  ///
  /// In en, this message translates to:
  /// **'Enter a whole number, like 5'**
  String get loansWholeNumber;

  /// No description provided for @loansFieldRequired.
  ///
  /// In en, this message translates to:
  /// **'Please fill this in'**
  String get loansFieldRequired;

  /// No description provided for @loansAmountFormat.
  ///
  /// In en, this message translates to:
  /// **'Enter rupees in digits, like 500000'**
  String get loansAmountFormat;

  /// No description provided for @loansCompare.
  ///
  /// In en, this message translates to:
  /// **'Compare'**
  String get loansCompare;

  /// No description provided for @loansResultsFor.
  ///
  /// In en, this message translates to:
  /// **'{amount} over {months} months'**
  String loansResultsFor(String amount, int months);

  /// No description provided for @loansRankingNote.
  ///
  /// In en, this message translates to:
  /// **'Ranked by the most each loan could cost you in total (interest plus fees), not by the lowest advertised rate. FinSaathi earns nothing from lenders.'**
  String get loansRankingNote;

  /// No description provided for @loansWhyOrder.
  ///
  /// In en, this message translates to:
  /// **'Why this order'**
  String get loansWhyOrder;

  /// No description provided for @loansRate.
  ///
  /// In en, this message translates to:
  /// **'Interest rate'**
  String get loansRate;

  /// No description provided for @loansRateRange.
  ///
  /// In en, this message translates to:
  /// **'{min}% to {max}% a year'**
  String loansRateRange(String min, String max);

  /// No description provided for @loansRateFrom.
  ///
  /// In en, this message translates to:
  /// **'From {min}% a year'**
  String loansRateFrom(String min);

  /// No description provided for @loansEmi.
  ///
  /// In en, this message translates to:
  /// **'EMI each month'**
  String get loansEmi;

  /// No description provided for @loansTotalCost.
  ///
  /// In en, this message translates to:
  /// **'Total cost (interest + fees)'**
  String get loansTotalCost;

  /// No description provided for @loansFees.
  ///
  /// In en, this message translates to:
  /// **'Processing fee'**
  String get loansFees;

  /// No description provided for @loansFeeWithGst.
  ///
  /// In en, this message translates to:
  /// **'{fee}, with GST'**
  String loansFeeWithGst(String fee);

  /// No description provided for @loansAprMax.
  ///
  /// In en, this message translates to:
  /// **'APR, at most'**
  String get loansAprMax;

  /// No description provided for @loansNotPublished.
  ///
  /// In en, this message translates to:
  /// **'Not published'**
  String get loansNotPublished;

  /// No description provided for @loansMoneyRange.
  ///
  /// In en, this message translates to:
  /// **'{min} to {max}'**
  String loansMoneyRange(String min, String max);

  /// No description provided for @loansMoneyFrom.
  ///
  /// In en, this message translates to:
  /// **'From {min}; highest not published'**
  String loansMoneyFrom(String min);

  /// No description provided for @loansChecked.
  ///
  /// In en, this message translates to:
  /// **'Checked {date}'**
  String loansChecked(String date);

  /// No description provided for @loansVisitLender.
  ///
  /// In en, this message translates to:
  /// **'Visit lender'**
  String get loansVisitLender;

  /// No description provided for @loansOpenFailed.
  ///
  /// In en, this message translates to:
  /// **'Couldn\'t open the lender\'s page.'**
  String get loansOpenFailed;

  /// No description provided for @loansIneligibleSection.
  ///
  /// In en, this message translates to:
  /// **'Can\'t lend this amount or length ({count})'**
  String loansIneligibleSection(int count);

  /// No description provided for @loansNoQuotes.
  ///
  /// In en, this message translates to:
  /// **'No lender in our list offers this loan.'**
  String get loansNoQuotes;

  /// No description provided for @loansAlsoFrom.
  ///
  /// In en, this message translates to:
  /// **'Also read on: {pages}'**
  String loansAlsoFrom(String pages);

  /// No description provided for @loansCompareAll.
  ///
  /// In en, this message translates to:
  /// **'Compare all lenders'**
  String get loansCompareAll;

  /// No description provided for @loansTopLenders.
  ///
  /// In en, this message translates to:
  /// **'Lenders for this loan'**
  String get loansTopLenders;

  /// No description provided for @affordTitle.
  ///
  /// In en, this message translates to:
  /// **'Can I afford it?'**
  String get affordTitle;

  /// No description provided for @affordMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'A verdict and your options, from your own numbers'**
  String get affordMoreSubtitle;

  /// No description provided for @affordIntro.
  ///
  /// In en, this message translates to:
  /// **'Tell Saathi what you want to buy. It checks your money and shows your options.'**
  String get affordIntro;

  /// No description provided for @affordItem.
  ///
  /// In en, this message translates to:
  /// **'What are you buying?'**
  String get affordItem;

  /// No description provided for @affordItemHint.
  ///
  /// In en, this message translates to:
  /// **'e.g. car, phone, house'**
  String get affordItemHint;

  /// No description provided for @affordPrice.
  ///
  /// In en, this message translates to:
  /// **'Price (₹)'**
  String get affordPrice;

  /// No description provided for @affordDownPayment.
  ///
  /// In en, this message translates to:
  /// **'Down payment you have in mind (₹, optional)'**
  String get affordDownPayment;

  /// No description provided for @affordMoneyTitle.
  ///
  /// In en, this message translates to:
  /// **'Your monthly money'**
  String get affordMoneyTitle;

  /// No description provided for @affordMoneyBody.
  ///
  /// In en, this message translates to:
  /// **'Saathi needs your monthly income and spending. Rough figures are fine.'**
  String get affordMoneyBody;

  /// No description provided for @affordIncome.
  ///
  /// In en, this message translates to:
  /// **'Monthly income (₹)'**
  String get affordIncome;

  /// No description provided for @affordExpenses.
  ///
  /// In en, this message translates to:
  /// **'Monthly spending, without EMIs (₹)'**
  String get affordExpenses;

  /// No description provided for @affordEmis.
  ///
  /// In en, this message translates to:
  /// **'EMIs you already pay each month (₹, optional)'**
  String get affordEmis;

  /// No description provided for @affordSavings.
  ///
  /// In en, this message translates to:
  /// **'Savings you can use (₹, optional)'**
  String get affordSavings;

  /// No description provided for @affordCheck.
  ///
  /// In en, this message translates to:
  /// **'Check'**
  String get affordCheck;

  /// No description provided for @affordNeedsTitle.
  ///
  /// In en, this message translates to:
  /// **'Saathi needs a few numbers'**
  String get affordNeedsTitle;

  /// No description provided for @affordNeedsBody.
  ///
  /// In en, this message translates to:
  /// **'Fill in your monthly income and spending below, or use your bank data.'**
  String get affordNeedsBody;

  /// No description provided for @affordVerdictYes.
  ///
  /// In en, this message translates to:
  /// **'Yes, you can afford it'**
  String get affordVerdictYes;

  /// No description provided for @affordVerdictPlan.
  ///
  /// In en, this message translates to:
  /// **'Yes, with a plan'**
  String get affordVerdictPlan;

  /// No description provided for @affordVerdictNotNow.
  ///
  /// In en, this message translates to:
  /// **'Not now'**
  String get affordVerdictNotNow;

  /// No description provided for @affordWhyYes.
  ///
  /// In en, this message translates to:
  /// **'You can pay in cash and still keep your emergency savings.'**
  String get affordWhyYes;

  /// No description provided for @affordWhyWait.
  ///
  /// In en, this message translates to:
  /// **'Save for {months} months first, then buy without touching your emergency savings.'**
  String affordWhyWait(int months);

  /// No description provided for @affordWhyLoan.
  ///
  /// In en, this message translates to:
  /// **'A loan fits your budget even at the lender\'s highest published rate.'**
  String get affordWhyLoan;

  /// No description provided for @affordWhyNotNow.
  ///
  /// In en, this message translates to:
  /// **'No option passes the safety checks right now. Freeing up some cash each month would help.'**
  String get affordWhyNotNow;

  /// No description provided for @affordRecommended.
  ///
  /// In en, this message translates to:
  /// **'Saathi suggests'**
  String get affordRecommended;

  /// No description provided for @affordScenarios.
  ///
  /// In en, this message translates to:
  /// **'All options'**
  String get affordScenarios;

  /// No description provided for @affordScenarioCash.
  ///
  /// In en, this message translates to:
  /// **'Pay in cash'**
  String get affordScenarioCash;

  /// No description provided for @affordScenarioWait.
  ///
  /// In en, this message translates to:
  /// **'Save first'**
  String get affordScenarioWait;

  /// No description provided for @affordScenarioLoanDown.
  ///
  /// In en, this message translates to:
  /// **'Loan with {percent}% down'**
  String affordScenarioLoanDown(String percent);

  /// No description provided for @affordScenarioLoanNoDown.
  ///
  /// In en, this message translates to:
  /// **'Loan with no down payment'**
  String get affordScenarioLoanNoDown;

  /// No description provided for @affordScenarioLoanYourDown.
  ///
  /// In en, this message translates to:
  /// **'Loan with your down payment'**
  String get affordScenarioLoanYourDown;

  /// No description provided for @affordScenarioLoanMinDown.
  ///
  /// In en, this message translates to:
  /// **'Loan with the smallest down payment allowed'**
  String get affordScenarioLoanMinDown;

  /// No description provided for @affordScenarioLoan.
  ///
  /// In en, this message translates to:
  /// **'Personal loan'**
  String get affordScenarioLoan;

  /// No description provided for @affordStatusComfortable.
  ///
  /// In en, this message translates to:
  /// **'Comfortable'**
  String get affordStatusComfortable;

  /// No description provided for @affordStatusManageable.
  ///
  /// In en, this message translates to:
  /// **'Manageable'**
  String get affordStatusManageable;

  /// No description provided for @affordStatusHighStress.
  ///
  /// In en, this message translates to:
  /// **'High stress'**
  String get affordStatusHighStress;

  /// No description provided for @affordStatusNotPossible.
  ///
  /// In en, this message translates to:
  /// **'Not possible'**
  String get affordStatusNotPossible;

  /// No description provided for @affordPaidFromSavings.
  ///
  /// In en, this message translates to:
  /// **'Paid from savings'**
  String get affordPaidFromSavings;

  /// No description provided for @affordSavingsAfter.
  ///
  /// In en, this message translates to:
  /// **'Savings left afterwards'**
  String get affordSavingsAfter;

  /// No description provided for @affordDownPaymentLine.
  ///
  /// In en, this message translates to:
  /// **'Down payment'**
  String get affordDownPaymentLine;

  /// No description provided for @affordLoanAmount.
  ///
  /// In en, this message translates to:
  /// **'Loan amount'**
  String get affordLoanAmount;

  /// No description provided for @affordEmiToIncome.
  ///
  /// In en, this message translates to:
  /// **'All EMIs as a share of income'**
  String get affordEmiToIncome;

  /// No description provided for @affordWaitMonths.
  ///
  /// In en, this message translates to:
  /// **'Months to save'**
  String get affordWaitMonths;

  /// No description provided for @affordMonthlySaving.
  ///
  /// In en, this message translates to:
  /// **'Saved each month'**
  String get affordMonthlySaving;

  /// No description provided for @affordLender.
  ///
  /// In en, this message translates to:
  /// **'Lender used'**
  String get affordLender;

  /// No description provided for @affordReasonNeedsBuffer.
  ///
  /// In en, this message translates to:
  /// **'This would use your emergency savings.'**
  String get affordReasonNeedsBuffer;

  /// No description provided for @affordReasonShortOfSavings.
  ///
  /// In en, this message translates to:
  /// **'This is more than your savings.'**
  String get affordReasonShortOfSavings;

  /// No description provided for @affordReasonDownPaymentAboveSpare.
  ///
  /// In en, this message translates to:
  /// **'The down payment would eat into your emergency savings.'**
  String get affordReasonDownPaymentAboveSpare;

  /// No description provided for @affordReasonFailsEmiCheck.
  ///
  /// In en, this message translates to:
  /// **'At the highest published rate, the EMI is too much for your income.'**
  String get affordReasonFailsEmiCheck;

  /// No description provided for @affordReasonNoLender.
  ///
  /// In en, this message translates to:
  /// **'No lender in our list offers this loan.'**
  String get affordReasonNoLender;

  /// No description provided for @affordReasonNoFreeCash.
  ///
  /// In en, this message translates to:
  /// **'Nothing is left over each month to save.'**
  String get affordReasonNoFreeCash;

  /// No description provided for @affordReasonLongWait.
  ///
  /// In en, this message translates to:
  /// **'Saving up would take a long time.'**
  String get affordReasonLongWait;

  /// No description provided for @affordReasonWaitTooLong.
  ///
  /// In en, this message translates to:
  /// **'Saving up would take too long at your current free cash.'**
  String get affordReasonWaitTooLong;

  /// No description provided for @affordReasonWaitTooLongYears.
  ///
  /// In en, this message translates to:
  /// **'Saving up would take more than {years, plural, =1{1 year} other{{years} years}} at your current free cash.'**
  String affordReasonWaitTooLongYears(int years);

  /// No description provided for @affordReasonWaitTooLongMonths.
  ///
  /// In en, this message translates to:
  /// **'Saving up would take more than {months} months at your current free cash.'**
  String affordReasonWaitTooLongMonths(int months);

  /// No description provided for @affordGoalDelayed.
  ///
  /// In en, this message translates to:
  /// **'This would delay {goal} by {months} months.'**
  String affordGoalDelayed(String goal, int months);

  /// No description provided for @affordGoalDelayedUntil.
  ///
  /// In en, this message translates to:
  /// **'This would delay {goal} by {months} months, to {date}.'**
  String affordGoalDelayedUntil(String goal, int months, String date);

  /// No description provided for @affordGoalOk.
  ///
  /// In en, this message translates to:
  /// **'Your goal {goal} stays on track.'**
  String affordGoalOk(String goal);

  /// No description provided for @affordSourceAccounts.
  ///
  /// In en, this message translates to:
  /// **'From your linked accounts'**
  String get affordSourceAccounts;

  /// No description provided for @affordSourceEntered.
  ///
  /// In en, this message translates to:
  /// **'From what you entered'**
  String get affordSourceEntered;

  /// No description provided for @affordSourceMixed.
  ///
  /// In en, this message translates to:
  /// **'From your linked accounts and what you entered'**
  String get affordSourceMixed;

  /// No description provided for @affordUseBankTitle.
  ///
  /// In en, this message translates to:
  /// **'Use my bank data instead'**
  String get affordUseBankTitle;

  /// No description provided for @affordUseBankBody.
  ///
  /// In en, this message translates to:
  /// **'Allow a one-time read of your bank account for this check, so you don\'t have to type. Deleted after 30 days.'**
  String get affordUseBankBody;

  /// No description provided for @voiceListen.
  ///
  /// In en, this message translates to:
  /// **'Listen'**
  String get voiceListen;

  /// No description provided for @voiceStop.
  ///
  /// In en, this message translates to:
  /// **'Stop'**
  String get voiceStop;

  /// No description provided for @voiceConsentTitle.
  ///
  /// In en, this message translates to:
  /// **'Use your voice with Sarvam AI?'**
  String get voiceConsentTitle;

  /// No description provided for @voiceConsentBody.
  ///
  /// In en, this message translates to:
  /// **'To turn what you say into text, and to read Saathi\'s replies aloud, Saathi sends your recording or the text to Sarvam AI, an Indian speech service, for processing. Saathi doesn\'t store the audio. You can turn this off in Settings.'**
  String get voiceConsentBody;

  /// No description provided for @voiceConsentAllow.
  ///
  /// In en, this message translates to:
  /// **'Allow'**
  String get voiceConsentAllow;

  /// No description provided for @voiceConsentDecline.
  ///
  /// In en, this message translates to:
  /// **'Not now'**
  String get voiceConsentDecline;

  /// No description provided for @voiceConsentDeclined.
  ///
  /// In en, this message translates to:
  /// **'Voice is off. You can type instead.'**
  String get voiceConsentDeclined;

  /// No description provided for @liveVoiceStart.
  ///
  /// In en, this message translates to:
  /// **'Talk to Saathi'**
  String get liveVoiceStart;

  /// No description provided for @liveVoiceEnd.
  ///
  /// In en, this message translates to:
  /// **'End voice'**
  String get liveVoiceEnd;

  /// No description provided for @liveVoiceClose.
  ///
  /// In en, this message translates to:
  /// **'Close'**
  String get liveVoiceClose;

  /// No description provided for @liveVoiceConnecting.
  ///
  /// In en, this message translates to:
  /// **'Connecting…'**
  String get liveVoiceConnecting;

  /// No description provided for @liveVoiceListening.
  ///
  /// In en, this message translates to:
  /// **'Listening. Speak whenever you\'re ready.'**
  String get liveVoiceListening;

  /// No description provided for @liveVoiceSpeaking.
  ///
  /// In en, this message translates to:
  /// **'Saathi is speaking. Talk to interrupt.'**
  String get liveVoiceSpeaking;

  /// No description provided for @liveVoicePushToTalk.
  ///
  /// In en, this message translates to:
  /// **'Push to talk (for noisy places)'**
  String get liveVoicePushToTalk;

  /// No description provided for @liveVoicePushToTalkNote.
  ///
  /// In en, this message translates to:
  /// **'Switching starts a new voice conversation.'**
  String get liveVoicePushToTalkNote;

  /// No description provided for @liveVoiceHold.
  ///
  /// In en, this message translates to:
  /// **'Hold to talk'**
  String get liveVoiceHold;

  /// No description provided for @liveVoiceHolding.
  ///
  /// In en, this message translates to:
  /// **'Listening… let go when you\'re done.'**
  String get liveVoiceHolding;

  /// No description provided for @liveVoiceYou.
  ///
  /// In en, this message translates to:
  /// **'You'**
  String get liveVoiceYou;

  /// No description provided for @liveVoiceSaathi.
  ///
  /// In en, this message translates to:
  /// **'Saathi'**
  String get liveVoiceSaathi;

  /// No description provided for @liveVoiceUseWords.
  ///
  /// In en, this message translates to:
  /// **'Use what I said'**
  String get liveVoiceUseWords;

  /// No description provided for @liveVoiceLatency.
  ///
  /// In en, this message translates to:
  /// **'Reply started {seconds} s after you stopped'**
  String liveVoiceLatency(String seconds);

  /// No description provided for @liveVoiceEnded.
  ///
  /// In en, this message translates to:
  /// **'Voice conversation ended.'**
  String get liveVoiceEnded;

  /// No description provided for @liveVoiceUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Live voice isn\'t available right now. You can type instead.'**
  String get liveVoiceUnavailable;

  /// No description provided for @liveVoiceSignIn.
  ///
  /// In en, this message translates to:
  /// **'Sign in again to use voice.'**
  String get liveVoiceSignIn;

  /// No description provided for @liveVoiceDropped.
  ///
  /// In en, this message translates to:
  /// **'The voice connection dropped. Try again, or type instead.'**
  String get liveVoiceDropped;

  /// No description provided for @liveVoiceFailed.
  ///
  /// In en, this message translates to:
  /// **'Voice stopped because of a problem. Try again, or type instead.'**
  String get liveVoiceFailed;

  /// No description provided for @liveVoiceConsentTitle.
  ///
  /// In en, this message translates to:
  /// **'Talk to Saathi live with Google Gemini?'**
  String get liveVoiceConsentTitle;

  /// No description provided for @liveVoiceConsentBody.
  ///
  /// In en, this message translates to:
  /// **'For a live conversation, Saathi streams what you say to Google\'s Gemini service on Google Cloud, which may process it outside India, and plays back its spoken replies. Saathi doesn\'t keep the audio or the transcript after the conversation ends. You can turn this off in Settings.'**
  String get liveVoiceConsentBody;

  /// No description provided for @liveVoiceConsentAllow.
  ///
  /// In en, this message translates to:
  /// **'Allow'**
  String get liveVoiceConsentAllow;

  /// No description provided for @liveVoiceConsentDecline.
  ///
  /// In en, this message translates to:
  /// **'Not now'**
  String get liveVoiceConsentDecline;

  /// No description provided for @liveVoiceConsentDeclined.
  ///
  /// In en, this message translates to:
  /// **'Live voice is off. You can type instead.'**
  String get liveVoiceConsentDeclined;

  /// No description provided for @liveVoiceSettingTitle.
  ///
  /// In en, this message translates to:
  /// **'Live voice with Google Gemini'**
  String get liveVoiceSettingTitle;

  /// No description provided for @liveVoiceSettingBody.
  ///
  /// In en, this message translates to:
  /// **'Lets Saathi stream your voice to Google Gemini for live conversations'**
  String get liveVoiceSettingBody;

  /// No description provided for @voiceSettingTitle.
  ///
  /// In en, this message translates to:
  /// **'Voice with Sarvam AI'**
  String get voiceSettingTitle;

  /// No description provided for @voiceSettingBody.
  ///
  /// In en, this message translates to:
  /// **'Recordings and read-aloud text go to Sarvam AI for processing; Saathi doesn\'t store the audio'**
  String get voiceSettingBody;

  /// No description provided for @insightsTitle.
  ///
  /// In en, this message translates to:
  /// **'Insights'**
  String get insightsTitle;

  /// No description provided for @insightsMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Spending, net worth, credit health and what-ifs'**
  String get insightsMoreSubtitle;

  /// No description provided for @insightsTabSpending.
  ///
  /// In en, this message translates to:
  /// **'Spending'**
  String get insightsTabSpending;

  /// No description provided for @insightsTabNetWorth.
  ///
  /// In en, this message translates to:
  /// **'Net worth'**
  String get insightsTabNetWorth;

  /// No description provided for @insightsTabCredit.
  ///
  /// In en, this message translates to:
  /// **'Credit'**
  String get insightsTabCredit;

  /// No description provided for @insightsTabWhatIf.
  ///
  /// In en, this message translates to:
  /// **'What if'**
  String get insightsTabWhatIf;

  /// No description provided for @insightsIncome.
  ///
  /// In en, this message translates to:
  /// **'Income'**
  String get insightsIncome;

  /// No description provided for @insightsSpent.
  ///
  /// In en, this message translates to:
  /// **'Spent'**
  String get insightsSpent;

  /// No description provided for @insightsInvested.
  ///
  /// In en, this message translates to:
  /// **'Invested'**
  String get insightsInvested;

  /// No description provided for @insightsSaved.
  ///
  /// In en, this message translates to:
  /// **'Saved'**
  String get insightsSaved;

  /// No description provided for @insightsChangeFrom.
  ///
  /// In en, this message translates to:
  /// **'Spending change from {month}'**
  String insightsChangeFrom(String month);

  /// No description provided for @insightsCategories.
  ///
  /// In en, this message translates to:
  /// **'Where the money went'**
  String get insightsCategories;

  /// No description provided for @insightsTips.
  ///
  /// In en, this message translates to:
  /// **'Worth a look'**
  String get insightsTips;

  /// No description provided for @insightsHealth.
  ///
  /// In en, this message translates to:
  /// **'Financial health'**
  String get insightsHealth;

  /// No description provided for @insightsOutOf.
  ///
  /// In en, this message translates to:
  /// **'{value} of {max}'**
  String insightsOutOf(String value, String max);

  /// No description provided for @insightsNeedsConsent.
  ///
  /// In en, this message translates to:
  /// **'Saathi needs your consent to read your bank data for this.'**
  String get insightsNeedsConsent;

  /// No description provided for @insightsGiveConsent.
  ///
  /// In en, this message translates to:
  /// **'Give consent'**
  String get insightsGiveConsent;

  /// No description provided for @insightsAssets.
  ///
  /// In en, this message translates to:
  /// **'What you own'**
  String get insightsAssets;

  /// No description provided for @insightsLiabilities.
  ///
  /// In en, this message translates to:
  /// **'What you owe'**
  String get insightsLiabilities;

  /// No description provided for @insightsNetWorth.
  ///
  /// In en, this message translates to:
  /// **'Net worth'**
  String get insightsNetWorth;

  /// No description provided for @insightsLiquid.
  ///
  /// In en, this message translates to:
  /// **'Bank accounts and fixed deposits'**
  String get insightsLiquid;

  /// No description provided for @insightsAllocation.
  ///
  /// In en, this message translates to:
  /// **'How it is spread'**
  String get insightsAllocation;

  /// No description provided for @insightsLiabilitiesPrompt.
  ///
  /// In en, this message translates to:
  /// **'Saathi doesn\'t know your loans and card dues yet. Allow your credit report to see your net worth.'**
  String get insightsLiabilitiesPrompt;

  /// No description provided for @insightsOpenCredit.
  ///
  /// In en, this message translates to:
  /// **'Set up credit health'**
  String get insightsOpenCredit;

  /// No description provided for @insightsCreditEstimate.
  ///
  /// In en, this message translates to:
  /// **'Saathi\'s estimate, not a bureau score'**
  String get insightsCreditEstimate;

  /// No description provided for @insightsCreditConsentBody.
  ///
  /// In en, this message translates to:
  /// **'Let Saathi fetch your credit report to estimate your credit health and show what would move it. The report is deleted when you withdraw consent.'**
  String get insightsCreditConsentBody;

  /// No description provided for @insightsCreditGrant.
  ///
  /// In en, this message translates to:
  /// **'Allow credit report'**
  String get insightsCreditGrant;

  /// No description provided for @insightsCreditGrantConfirm.
  ///
  /// In en, this message translates to:
  /// **'Saathi will fetch your credit report from the bureau. Continue?'**
  String get insightsCreditGrantConfirm;

  /// No description provided for @insightsCreditRevoke.
  ///
  /// In en, this message translates to:
  /// **'Withdraw consent'**
  String get insightsCreditRevoke;

  /// No description provided for @insightsCreditRevokeConfirm.
  ///
  /// In en, this message translates to:
  /// **'Withdraw consent? Saathi deletes your credit report.'**
  String get insightsCreditRevokeConfirm;

  /// No description provided for @insightsCreditScale.
  ///
  /// In en, this message translates to:
  /// **'On a {min} to {max} scale'**
  String insightsCreditScale(String min, String max);

  /// No description provided for @insightsCreditFactors.
  ///
  /// In en, this message translates to:
  /// **'What makes up the estimate'**
  String get insightsCreditFactors;

  /// No description provided for @insightsCreditTry.
  ///
  /// In en, this message translates to:
  /// **'What would change it'**
  String get insightsCreditTry;

  /// No description provided for @insightsCreditAfter.
  ///
  /// In en, this message translates to:
  /// **'Estimate after: {after} ({change})'**
  String insightsCreditAfter(String after, String change);

  /// No description provided for @insightsWhatIfDelay.
  ///
  /// In en, this message translates to:
  /// **'Salary late by {days} days'**
  String insightsWhatIfDelay(int days);

  /// No description provided for @insightsWhatIfSkip.
  ///
  /// In en, this message translates to:
  /// **'Skip these payments'**
  String get insightsWhatIfSkip;

  /// No description provided for @insightsWhatIfShortfall.
  ///
  /// In en, this message translates to:
  /// **'Shortfall'**
  String get insightsWhatIfShortfall;

  /// No description provided for @insightsWhatIfNoShortfall.
  ///
  /// In en, this message translates to:
  /// **'No shortfall: your balance stays above the floor.'**
  String get insightsWhatIfNoShortfall;

  /// No description provided for @insightsWhatIfLowest.
  ///
  /// In en, this message translates to:
  /// **'Lowest balance, {date}'**
  String insightsWhatIfLowest(String date);

  /// No description provided for @insightsWhatIfPayday.
  ///
  /// In en, this message translates to:
  /// **'Salary expected'**
  String get insightsWhatIfPayday;

  /// No description provided for @insightsWhatIfWithout.
  ///
  /// In en, this message translates to:
  /// **'Shortfall without the what-if'**
  String get insightsWhatIfWithout;

  /// No description provided for @insightsWhatIfFixes.
  ///
  /// In en, this message translates to:
  /// **'Ways to cover it'**
  String get insightsWhatIfFixes;

  /// No description provided for @insightsWhatIfCheapest.
  ///
  /// In en, this message translates to:
  /// **'Cheapest plan'**
  String get insightsWhatIfCheapest;

  /// No description provided for @insightsCost.
  ///
  /// In en, this message translates to:
  /// **'Cost'**
  String get insightsCost;

  /// No description provided for @insightsCostUnknown.
  ///
  /// In en, this message translates to:
  /// **'Cost not known'**
  String get insightsCostUnknown;

  /// No description provided for @coachStatementsTitle.
  ///
  /// In en, this message translates to:
  /// **'Statements'**
  String get coachStatementsTitle;

  /// No description provided for @coachStatementsMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Upload a bank statement (PDF or CSV)'**
  String get coachStatementsMoreSubtitle;

  /// No description provided for @coachStatementsIntro.
  ///
  /// In en, this message translates to:
  /// **'Add a bank statement as a PDF or CSV file. FinSaathi reads your transactions, skips any it already has and sorts them into categories.'**
  String get coachStatementsIntro;

  /// No description provided for @coachStatementsConsent.
  ///
  /// In en, this message translates to:
  /// **'I\'m uploading my own statement; FinSaathi stores it encrypted and deletes it when I delete the import'**
  String get coachStatementsConsent;

  /// No description provided for @coachStatementsPick.
  ///
  /// In en, this message translates to:
  /// **'Choose a PDF or CSV file'**
  String get coachStatementsPick;

  /// No description provided for @coachStatementsUploading.
  ///
  /// In en, this message translates to:
  /// **'Uploading {percent}%'**
  String coachStatementsUploading(String percent);

  /// No description provided for @coachStatementsTooBig.
  ///
  /// In en, this message translates to:
  /// **'The file is too big. Download a shorter period from your bank and try again.'**
  String get coachStatementsTooBig;

  /// No description provided for @coachStatementsWrongType.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi can read PDF and CSV statements. Download your statement as PDF or CSV from your bank and try again.'**
  String get coachStatementsWrongType;

  /// No description provided for @coachStatementsSummaryTitle.
  ///
  /// In en, this message translates to:
  /// **'Statement added'**
  String get coachStatementsSummaryTitle;

  /// No description provided for @coachStatementsPeriod.
  ///
  /// In en, this message translates to:
  /// **'{from} to {to}'**
  String coachStatementsPeriod(String from, String to);

  /// No description provided for @coachImportRowsRead.
  ///
  /// In en, this message translates to:
  /// **'Transactions read'**
  String get coachImportRowsRead;

  /// No description provided for @coachImportRowsAdded.
  ///
  /// In en, this message translates to:
  /// **'Added'**
  String get coachImportRowsAdded;

  /// No description provided for @coachImportRowsDuplicate.
  ///
  /// In en, this message translates to:
  /// **'Duplicates skipped'**
  String get coachImportRowsDuplicate;

  /// No description provided for @coachImportRowsUnreadable.
  ///
  /// In en, this message translates to:
  /// **'Rows that couldn\'t be read'**
  String get coachImportRowsUnreadable;

  /// No description provided for @coachImportUnreadableRow.
  ///
  /// In en, this message translates to:
  /// **'Row {row}: {reason}'**
  String coachImportUnreadableRow(String row, String reason);

  /// No description provided for @coachImportsTitle.
  ///
  /// In en, this message translates to:
  /// **'Your statements'**
  String get coachImportsTitle;

  /// No description provided for @coachImportsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No statements yet.'**
  String get coachImportsEmpty;

  /// No description provided for @coachImportCounts.
  ///
  /// In en, this message translates to:
  /// **'{added} added · {duplicates} duplicates · {unreadable} unreadable'**
  String coachImportCounts(String added, String duplicates, String unreadable);

  /// No description provided for @coachImportDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete statement'**
  String get coachImportDelete;

  /// No description provided for @coachImportDeleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'Delete this statement? FinSaathi deletes the file and every transaction read from it.'**
  String get coachImportDeleteConfirm;

  /// No description provided for @coachImportDeleted.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Statement deleted. 1 transaction removed.} other{Statement deleted. {count} transactions removed.}}'**
  String coachImportDeleted(int count);

  /// No description provided for @coachViewTransactions.
  ///
  /// In en, this message translates to:
  /// **'See transactions'**
  String get coachViewTransactions;

  /// No description provided for @coachTransactionsTitle.
  ///
  /// In en, this message translates to:
  /// **'Transactions'**
  String get coachTransactionsTitle;

  /// No description provided for @coachTransactionsMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Your transactions and their categories'**
  String get coachTransactionsMoreSubtitle;

  /// No description provided for @coachTransactionsAllMonths.
  ///
  /// In en, this message translates to:
  /// **'All months'**
  String get coachTransactionsAllMonths;

  /// No description provided for @coachTransactionsAllCategories.
  ///
  /// In en, this message translates to:
  /// **'All categories'**
  String get coachTransactionsAllCategories;

  /// No description provided for @coachTransactionsMonth.
  ///
  /// In en, this message translates to:
  /// **'Month'**
  String get coachTransactionsMonth;

  /// No description provided for @coachTransactionsCategory.
  ///
  /// In en, this message translates to:
  /// **'Category'**
  String get coachTransactionsCategory;

  /// No description provided for @coachTransactionsSearch.
  ///
  /// In en, this message translates to:
  /// **'Search'**
  String get coachTransactionsSearch;

  /// No description provided for @coachTransactionsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No transactions found. Add a statement to see your transactions here.'**
  String get coachTransactionsEmpty;

  /// No description provided for @coachTransactionsLoadMore.
  ///
  /// In en, this message translates to:
  /// **'Load more'**
  String get coachTransactionsLoadMore;

  /// No description provided for @coachTransactionsLearned.
  ///
  /// In en, this message translates to:
  /// **'Learned'**
  String get coachTransactionsLearned;

  /// No description provided for @coachTransactionsYouSet.
  ///
  /// In en, this message translates to:
  /// **'You set'**
  String get coachTransactionsYouSet;

  /// No description provided for @coachFixTitle.
  ///
  /// In en, this message translates to:
  /// **'Change category'**
  String get coachFixTitle;

  /// No description provided for @coachFixApplyThis.
  ///
  /// In en, this message translates to:
  /// **'Just this one'**
  String get coachFixApplyThis;

  /// No description provided for @coachFixApplySimilar.
  ///
  /// In en, this message translates to:
  /// **'All similar'**
  String get coachFixApplySimilar;

  /// No description provided for @coachFixApply.
  ///
  /// In en, this message translates to:
  /// **'Apply'**
  String get coachFixApply;

  /// No description provided for @coachFixPreviewTitle.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Apply to 1 past transaction?} other{Apply to {count} past transactions?}}'**
  String coachFixPreviewTitle(int count);

  /// No description provided for @coachFixPreviewBody.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi will also remember this for new transactions matching {match}.'**
  String coachFixPreviewBody(String match);

  /// No description provided for @coachFixSamples.
  ///
  /// In en, this message translates to:
  /// **'For example'**
  String get coachFixSamples;

  /// No description provided for @coachFixDone.
  ///
  /// In en, this message translates to:
  /// **'Category changed'**
  String get coachFixDone;

  /// No description provided for @coachFixDoneSimilar.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Category changed for 1 more transaction} other{Category changed for {count} more transactions}}'**
  String coachFixDoneSimilar(int count);

  /// No description provided for @coachRulesTitle.
  ///
  /// In en, this message translates to:
  /// **'Learned rules'**
  String get coachRulesTitle;

  /// No description provided for @coachRulesMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Categories FinSaathi learned from your fixes'**
  String get coachRulesMoreSubtitle;

  /// No description provided for @coachRulesEmpty.
  ///
  /// In en, this message translates to:
  /// **'No learned rules yet. Change a transaction\'s category and choose \'All similar\' to teach FinSaathi.'**
  String get coachRulesEmpty;

  /// No description provided for @coachRuleHits.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Used once} other{Used {count} times}}'**
  String coachRuleHits(int count);

  /// No description provided for @coachRuleKindUpi.
  ///
  /// In en, this message translates to:
  /// **'UPI ID'**
  String get coachRuleKindUpi;

  /// No description provided for @coachRuleKindCounterparty.
  ///
  /// In en, this message translates to:
  /// **'Payee'**
  String get coachRuleKindCounterparty;

  /// No description provided for @coachRuleKindNarration.
  ///
  /// In en, this message translates to:
  /// **'Description contains'**
  String get coachRuleKindNarration;

  /// No description provided for @coachRuleDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete rule'**
  String get coachRuleDelete;

  /// No description provided for @coachRuleDeleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Undo the 1 change this rule made?} other{Undo the {count} changes this rule made?}}'**
  String coachRuleDeleteConfirm(int count);

  /// No description provided for @coachRuleDeleted.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{Rule deleted. 1 transaction changed back.} other{Rule deleted. {count} transactions changed back.}}'**
  String coachRuleDeleted(int count);

  /// No description provided for @coachHomeAddStatement.
  ///
  /// In en, this message translates to:
  /// **'Add a statement'**
  String get coachHomeAddStatement;

  /// No description provided for @coachPdfPasswordTitle.
  ///
  /// In en, this message translates to:
  /// **'This PDF has a password'**
  String get coachPdfPasswordTitle;

  /// No description provided for @coachPdfPasswordBody.
  ///
  /// In en, this message translates to:
  /// **'Type the statement\'s password (your bank\'s email says what it is). FinSaathi uses it only to open this file and never saves it.'**
  String get coachPdfPasswordBody;

  /// No description provided for @coachPdfPasswordWrong.
  ///
  /// In en, this message translates to:
  /// **'That password didn\'t open the file. Check it and try again.'**
  String get coachPdfPasswordWrong;

  /// No description provided for @coachPdfPasswordLabel.
  ///
  /// In en, this message translates to:
  /// **'PDF password'**
  String get coachPdfPasswordLabel;

  /// No description provided for @coachPdfPasswordOpen.
  ///
  /// In en, this message translates to:
  /// **'Open file'**
  String get coachPdfPasswordOpen;

  /// No description provided for @coachImportNeedsReview.
  ///
  /// In en, this message translates to:
  /// **'Needs a look'**
  String get coachImportNeedsReview;

  /// No description provided for @coachImportNeedsReviewBody.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi added what it could read, but something doesn\'t match. Check before relying on these totals.'**
  String get coachImportNeedsReviewBody;

  /// No description provided for @coachReviewBalanceMismatch.
  ///
  /// In en, this message translates to:
  /// **'The transactions read don\'t add up to the closing balance printed on the statement. Some rows may be missing.'**
  String get coachReviewBalanceMismatch;

  /// No description provided for @coachReviewGap.
  ///
  /// In en, this message translates to:
  /// **'Difference to explain'**
  String get coachReviewGap;

  /// No description provided for @coachReviewScanned.
  ///
  /// In en, this message translates to:
  /// **'This PDF looks scanned, so it has no text to read. Download the bank\'s own PDF or a CSV instead.'**
  String get coachReviewScanned;

  /// No description provided for @coachReviewRowsDropped.
  ///
  /// In en, this message translates to:
  /// **'Some suggested rows were left out because their amounts aren\'t in the file.'**
  String get coachReviewRowsDropped;

  /// No description provided for @coachImportSmsName.
  ///
  /// In en, this message translates to:
  /// **'Bank SMS'**
  String get coachImportSmsName;

  /// No description provided for @coachImportUnreadableSms.
  ///
  /// In en, this message translates to:
  /// **'SMS {row}: {reason}'**
  String coachImportUnreadableSms(String row, String reason);

  /// No description provided for @coachStatementsPasteSms.
  ///
  /// In en, this message translates to:
  /// **'Paste bank SMS'**
  String get coachStatementsPasteSms;

  /// No description provided for @coachSmsTitle.
  ///
  /// In en, this message translates to:
  /// **'Paste bank SMS'**
  String get coachSmsTitle;

  /// No description provided for @coachSmsIntro.
  ///
  /// In en, this message translates to:
  /// **'Copy your bank\'s transaction SMS and paste them here, one SMS per block with an empty line between them. You can also share an SMS to FinSaathi.'**
  String get coachSmsIntro;

  /// No description provided for @coachSmsHint.
  ///
  /// In en, this message translates to:
  /// **'Paste SMS here'**
  String get coachSmsHint;

  /// No description provided for @coachSmsCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =0{No SMS yet} =1{1 SMS} other{{count} SMS}}'**
  String coachSmsCount(int count);

  /// No description provided for @coachSmsTooMany.
  ///
  /// In en, this message translates to:
  /// **'Up to {max} SMS at a time.'**
  String coachSmsTooMany(int max);

  /// No description provided for @coachSmsConsent.
  ///
  /// In en, this message translates to:
  /// **'These are my own bank SMS; FinSaathi reads only the transactions and deletes them when I delete the import'**
  String get coachSmsConsent;

  /// No description provided for @coachSmsSubmit.
  ///
  /// In en, this message translates to:
  /// **'Read these SMS'**
  String get coachSmsSubmit;

  /// No description provided for @coachSmsAutoNote.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi doesn\'t read your SMS inbox by itself. Reading bank SMS automatically on Android needs Google Play approval, so for now paste or share them.'**
  String get coachSmsAutoNote;

  /// No description provided for @coachSmsSummaryTitle.
  ///
  /// In en, this message translates to:
  /// **'SMS read'**
  String get coachSmsSummaryTitle;

  /// No description provided for @coachSmsSent.
  ///
  /// In en, this message translates to:
  /// **'SMS sent'**
  String get coachSmsSent;

  /// No description provided for @coachSmsIgnored.
  ///
  /// In en, this message translates to:
  /// **'Left out (OTPs, offers, declined)'**
  String get coachSmsIgnored;

  /// No description provided for @coachSmsLeftOutNote.
  ///
  /// In en, this message translates to:
  /// **'OTPs, offers and declined payments aren\'t transactions, so they are left out.'**
  String get coachSmsLeftOutNote;

  /// No description provided for @coachSubsTitle.
  ///
  /// In en, this message translates to:
  /// **'Subscriptions'**
  String get coachSubsTitle;

  /// No description provided for @coachSubsMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'What you pay for every month or year'**
  String get coachSubsMoreSubtitle;

  /// No description provided for @coachSubsMonthly.
  ///
  /// In en, this message translates to:
  /// **'A month'**
  String get coachSubsMonthly;

  /// No description provided for @coachSubsYearly.
  ///
  /// In en, this message translates to:
  /// **'A year'**
  String get coachSubsYearly;

  /// No description provided for @coachSubsCounted.
  ///
  /// In en, this message translates to:
  /// **'Subscriptions counted'**
  String get coachSubsCounted;

  /// No description provided for @coachSubsNote.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi finds subscriptions in your linked accounts, statements and SMS. It can\'t tell whether you still use one, so it asks you.'**
  String get coachSubsNote;

  /// No description provided for @coachSubsEmpty.
  ///
  /// In en, this message translates to:
  /// **'No subscriptions found yet. Add a statement or bank SMS so FinSaathi can look.'**
  String get coachSubsEmpty;

  /// No description provided for @coachSubsNext.
  ///
  /// In en, this message translates to:
  /// **'Next charge expected {date}'**
  String coachSubsNext(String date);

  /// No description provided for @coachSubsLastSeen.
  ///
  /// In en, this message translates to:
  /// **'Last charged {date}'**
  String coachSubsLastSeen(String date);

  /// No description provided for @coachSubsPriceChange.
  ///
  /// In en, this message translates to:
  /// **'Price went up from {from} to {to}'**
  String coachSubsPriceChange(String from, String to);

  /// No description provided for @coachSubsMissed.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 expected charge didn\'t come} other{{count} expected charges didn\'t come}}'**
  String coachSubsMissed(int count);

  /// No description provided for @coachSubsCheckIn.
  ///
  /// In en, this message translates to:
  /// **'Still using it? Tell FinSaathi below.'**
  String get coachSubsCheckIn;

  /// No description provided for @coachSubsSeenOnce.
  ///
  /// In en, this message translates to:
  /// **'Seen once so far'**
  String get coachSubsSeenOnce;

  /// No description provided for @coachSubsDuplicatesTitle.
  ///
  /// In en, this message translates to:
  /// **'You may be paying twice'**
  String get coachSubsDuplicatesTitle;

  /// No description provided for @coachSubsDuplicate.
  ///
  /// In en, this message translates to:
  /// **'{merchants}: {yearly} a year together. Do you need all of them?'**
  String coachSubsDuplicate(String merchants, String yearly);

  /// No description provided for @coachSubsAmountCadence.
  ///
  /// In en, this message translates to:
  /// **'{amount} · {cadence}'**
  String coachSubsAmountCadence(String amount, String cadence);

  /// No description provided for @coachSubsCadenceMonthly.
  ///
  /// In en, this message translates to:
  /// **'Monthly'**
  String get coachSubsCadenceMonthly;

  /// No description provided for @coachSubsCadenceQuarterly.
  ///
  /// In en, this message translates to:
  /// **'Every 3 months'**
  String get coachSubsCadenceQuarterly;

  /// No description provided for @coachSubsCadenceAnnual.
  ///
  /// In en, this message translates to:
  /// **'Yearly'**
  String get coachSubsCadenceAnnual;

  /// No description provided for @coachSubsStatusActive.
  ///
  /// In en, this message translates to:
  /// **'Active'**
  String get coachSubsStatusActive;

  /// No description provided for @coachSubsStatusNew.
  ///
  /// In en, this message translates to:
  /// **'New'**
  String get coachSubsStatusNew;

  /// No description provided for @coachSubsStatusPriceChanged.
  ///
  /// In en, this message translates to:
  /// **'Price went up'**
  String get coachSubsStatusPriceChanged;

  /// No description provided for @coachSubsStatusMissed.
  ///
  /// In en, this message translates to:
  /// **'Missed a charge'**
  String get coachSubsStatusMissed;

  /// No description provided for @coachSubsStatusStopped.
  ///
  /// In en, this message translates to:
  /// **'Seems stopped'**
  String get coachSubsStatusStopped;

  /// No description provided for @coachSubsStatusUnused.
  ///
  /// In en, this message translates to:
  /// **'Not using'**
  String get coachSubsStatusUnused;

  /// No description provided for @coachSubsStatusIgnored.
  ///
  /// In en, this message translates to:
  /// **'Ignored'**
  String get coachSubsStatusIgnored;

  /// No description provided for @coachSubsUsing.
  ///
  /// In en, this message translates to:
  /// **'Still using'**
  String get coachSubsUsing;

  /// No description provided for @coachSubsNotUsing.
  ///
  /// In en, this message translates to:
  /// **'Not using'**
  String get coachSubsNotUsing;

  /// No description provided for @coachSubsIgnore.
  ///
  /// In en, this message translates to:
  /// **'Ignore'**
  String get coachSubsIgnore;

  /// No description provided for @coachSubsSavedUsing.
  ///
  /// In en, this message translates to:
  /// **'Thanks. FinSaathi will check again later.'**
  String get coachSubsSavedUsing;

  /// No description provided for @coachSubsSavedNotUsing.
  ///
  /// In en, this message translates to:
  /// **'Noted. FinSaathi will remind you to cancel it.'**
  String get coachSubsSavedNotUsing;

  /// No description provided for @coachSubsSavedIgnore.
  ///
  /// In en, this message translates to:
  /// **'OK. FinSaathi won\'t alert you about it.'**
  String get coachSubsSavedIgnore;

  /// No description provided for @coachSubsRules.
  ///
  /// In en, this message translates to:
  /// **'Thresholds: {source}, checked {date}'**
  String coachSubsRules(String source, String date);

  /// No description provided for @coachSubsOpen.
  ///
  /// In en, this message translates to:
  /// **'See subscriptions'**
  String get coachSubsOpen;

  /// No description provided for @coachRules.
  ///
  /// In en, this message translates to:
  /// **'Rules: {source}, checked {date}'**
  String coachRules(String source, String date);

  /// No description provided for @coachModelling.
  ///
  /// In en, this message translates to:
  /// **'Modelling, not advice'**
  String get coachModelling;

  /// No description provided for @coachYouEntered.
  ///
  /// In en, this message translates to:
  /// **'You entered'**
  String get coachYouEntered;

  /// No description provided for @coachInvalidAmount.
  ///
  /// In en, this message translates to:
  /// **'Enter a number, like 25000'**
  String get coachInvalidAmount;

  /// No description provided for @coachProfileTitle.
  ///
  /// In en, this message translates to:
  /// **'Money profile'**
  String get coachProfileTitle;

  /// No description provided for @coachProfileMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Income, fixed costs, emergency fund and goals'**
  String get coachProfileMoreSubtitle;

  /// No description provided for @coachProfileIntro.
  ///
  /// In en, this message translates to:
  /// **'What FinSaathi knows about your money, from your accounts and statements. Fix anything it guessed wrong.'**
  String get coachProfileIntro;

  /// No description provided for @coachProfileEdit.
  ///
  /// In en, this message translates to:
  /// **'Edit your figures'**
  String get coachProfileEdit;

  /// No description provided for @coachProfileIncome.
  ///
  /// In en, this message translates to:
  /// **'Income'**
  String get coachProfileIncome;

  /// No description provided for @coachProfileIncomeMonthly.
  ///
  /// In en, this message translates to:
  /// **'Monthly income'**
  String get coachProfileIncomeMonthly;

  /// No description provided for @coachProfileUnknown.
  ///
  /// In en, this message translates to:
  /// **'Not known yet'**
  String get coachProfileUnknown;

  /// No description provided for @coachProfileFixed.
  ///
  /// In en, this message translates to:
  /// **'Fixed costs'**
  String get coachProfileFixed;

  /// No description provided for @coachProfileFixedTotal.
  ///
  /// In en, this message translates to:
  /// **'Fixed costs a month'**
  String get coachProfileFixedTotal;

  /// No description provided for @coachProfileVariable.
  ///
  /// In en, this message translates to:
  /// **'Variable spending'**
  String get coachProfileVariable;

  /// No description provided for @coachProfileVariableTotal.
  ///
  /// In en, this message translates to:
  /// **'Average a month ({months} months)'**
  String coachProfileVariableTotal(String months);

  /// No description provided for @coachProfileFreeCash.
  ///
  /// In en, this message translates to:
  /// **'Left each month'**
  String get coachProfileFreeCash;

  /// No description provided for @coachProfileEmergency.
  ///
  /// In en, this message translates to:
  /// **'Emergency fund'**
  String get coachProfileEmergency;

  /// No description provided for @coachProfileEmergencyCover.
  ///
  /// In en, this message translates to:
  /// **'{months} of {target} months covered'**
  String coachProfileEmergencyCover(String months, String target);

  /// No description provided for @coachProfileLiquid.
  ///
  /// In en, this message translates to:
  /// **'Bank balances'**
  String get coachProfileLiquid;

  /// No description provided for @coachProfileEssential.
  ///
  /// In en, this message translates to:
  /// **'Essential spending a month'**
  String get coachProfileEssential;

  /// No description provided for @coachProfileTarget.
  ///
  /// In en, this message translates to:
  /// **'Target'**
  String get coachProfileTarget;

  /// No description provided for @coachProfileGap.
  ///
  /// In en, this message translates to:
  /// **'Still to build'**
  String get coachProfileGap;

  /// No description provided for @coachProfileDebts.
  ///
  /// In en, this message translates to:
  /// **'Debts'**
  String get coachProfileDebts;

  /// No description provided for @coachProfileEmis.
  ///
  /// In en, this message translates to:
  /// **'EMIs a month'**
  String get coachProfileEmis;

  /// No description provided for @coachProfileEmiNoLender.
  ///
  /// In en, this message translates to:
  /// **'A loan EMI'**
  String get coachProfileEmiNoLender;

  /// No description provided for @coachProfileOutstanding.
  ///
  /// In en, this message translates to:
  /// **'Owed in total'**
  String get coachProfileOutstanding;

  /// No description provided for @coachProfileGoals.
  ///
  /// In en, this message translates to:
  /// **'Goals'**
  String get coachProfileGoals;

  /// No description provided for @coachProfileGoalTarget.
  ///
  /// In en, this message translates to:
  /// **'{amount} by {date}'**
  String coachProfileGoalTarget(String amount, String date);

  /// No description provided for @coachProfileGoalNeeded.
  ///
  /// In en, this message translates to:
  /// **'Needed each month'**
  String get coachProfileGoalNeeded;

  /// No description provided for @coachProfileGoalFinish.
  ///
  /// In en, this message translates to:
  /// **'Expected to finish'**
  String get coachProfileGoalFinish;

  /// No description provided for @coachProfileOnTrack.
  ///
  /// In en, this message translates to:
  /// **'On track'**
  String get coachProfileOnTrack;

  /// No description provided for @coachProfileBehind.
  ///
  /// In en, this message translates to:
  /// **'Behind'**
  String get coachProfileBehind;

  /// No description provided for @coachProfileBackOnTrack.
  ///
  /// In en, this message translates to:
  /// **'Get back on track'**
  String get coachProfileBackOnTrack;

  /// No description provided for @coachProfileNetWorth.
  ///
  /// In en, this message translates to:
  /// **'Net worth'**
  String get coachProfileNetWorth;

  /// No description provided for @coachProfileNeedsTitle.
  ///
  /// In en, this message translates to:
  /// **'To complete your profile'**
  String get coachProfileNeedsTitle;

  /// No description provided for @coachProfileNeedAccountData.
  ///
  /// In en, this message translates to:
  /// **'Give the spending consent or upload a statement so FinSaathi can work out your income and spending.'**
  String get coachProfileNeedAccountData;

  /// No description provided for @coachProfileNeedIncome.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi doesn\'t know your monthly income yet. You can enter it.'**
  String get coachProfileNeedIncome;

  /// No description provided for @coachProfileNeedNetWorth.
  ///
  /// In en, this message translates to:
  /// **'Net worth needs the net-worth consent.'**
  String get coachProfileNeedNetWorth;

  /// No description provided for @coachProfileNeedLiabilities.
  ///
  /// In en, this message translates to:
  /// **'Loans outstanding come from your credit report, which needs its own consent.'**
  String get coachProfileNeedLiabilities;

  /// No description provided for @coachProfileNeedGoals.
  ///
  /// In en, this message translates to:
  /// **'Add a goal with a target date to plan for it.'**
  String get coachProfileNeedGoals;

  /// No description provided for @coachProfileNeedThirtyDay.
  ///
  /// In en, this message translates to:
  /// **'The 30-day view needs the what-if consent.'**
  String get coachProfileNeedThirtyDay;

  /// No description provided for @coachProfileGiveConsent.
  ///
  /// In en, this message translates to:
  /// **'Give consent'**
  String get coachProfileGiveConsent;

  /// No description provided for @coachProfileEnterIncome.
  ///
  /// In en, this message translates to:
  /// **'Enter income'**
  String get coachProfileEnterIncome;

  /// No description provided for @coachProfileAddGoal.
  ///
  /// In en, this message translates to:
  /// **'Add a goal'**
  String get coachProfileAddGoal;

  /// No description provided for @coachProfileHistory.
  ///
  /// In en, this message translates to:
  /// **'What changed'**
  String get coachProfileHistory;

  /// No description provided for @coachProfileHistoryEmpty.
  ///
  /// In en, this message translates to:
  /// **'No changes yet. FinSaathi takes a snapshot each month and after each edit or upload.'**
  String get coachProfileHistoryEmpty;

  /// No description provided for @coachProfileSnapshot.
  ///
  /// In en, this message translates to:
  /// **'{month} · {reason}'**
  String coachProfileSnapshot(String month, String reason);

  /// No description provided for @coachProfileSnapshotMonthly.
  ///
  /// In en, this message translates to:
  /// **'Monthly snapshot'**
  String get coachProfileSnapshotMonthly;

  /// No description provided for @coachProfileSnapshotEdit.
  ///
  /// In en, this message translates to:
  /// **'After your edit'**
  String get coachProfileSnapshotEdit;

  /// No description provided for @coachProfileSnapshotImport.
  ///
  /// In en, this message translates to:
  /// **'After an upload'**
  String get coachProfileSnapshotImport;

  /// No description provided for @coachProfileSnapshotFigures.
  ///
  /// In en, this message translates to:
  /// **'Fixed {fixed} · Variable {variable}'**
  String coachProfileSnapshotFigures(String fixed, String variable);

  /// No description provided for @coachProfileEditTitle.
  ///
  /// In en, this message translates to:
  /// **'Your own figures'**
  String get coachProfileEditTitle;

  /// No description provided for @coachProfileEditBody.
  ///
  /// In en, this message translates to:
  /// **'Your figures replace what FinSaathi worked out. Leave a field empty to use the worked-out figure again.'**
  String get coachProfileEditBody;

  /// No description provided for @coachProfileEditIncome.
  ///
  /// In en, this message translates to:
  /// **'Monthly income (₹)'**
  String get coachProfileEditIncome;

  /// No description provided for @coachProfileEditRent.
  ///
  /// In en, this message translates to:
  /// **'Monthly rent (₹)'**
  String get coachProfileEditRent;

  /// No description provided for @coachProfileEditTarget.
  ///
  /// In en, this message translates to:
  /// **'Emergency fund target (months)'**
  String get coachProfileEditTarget;

  /// No description provided for @coachProfileEditNow.
  ///
  /// In en, this message translates to:
  /// **'Now used: {value}'**
  String coachProfileEditNow(String value);

  /// No description provided for @coachProfileSave.
  ///
  /// In en, this message translates to:
  /// **'Save'**
  String get coachProfileSave;

  /// No description provided for @coachProfileSaved.
  ///
  /// In en, this message translates to:
  /// **'Saved. Your profile is updated.'**
  String get coachProfileSaved;

  /// No description provided for @coachBudgetTitle.
  ///
  /// In en, this message translates to:
  /// **'Budget'**
  String get coachBudgetTitle;

  /// No description provided for @coachBudgetMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'A monthly plan for each category'**
  String get coachBudgetMoreSubtitle;

  /// No description provided for @coachBudgetIntro.
  ///
  /// In en, this message translates to:
  /// **'Your monthly plan per category. It starts from your 3-month average; change any amount and save.'**
  String get coachBudgetIntro;

  /// No description provided for @coachBudgetAverage.
  ///
  /// In en, this message translates to:
  /// **'3-month average: {amount}'**
  String coachBudgetAverage(String amount);

  /// No description provided for @coachBudgetUnplanned.
  ///
  /// In en, this message translates to:
  /// **'Not in the plan yet'**
  String get coachBudgetUnplanned;

  /// No description provided for @coachBudgetAmountLabel.
  ///
  /// In en, this message translates to:
  /// **'Monthly plan (₹)'**
  String get coachBudgetAmountLabel;

  /// No description provided for @coachBudgetCheck.
  ///
  /// In en, this message translates to:
  /// **'Does the plan fit?'**
  String get coachBudgetCheck;

  /// No description provided for @coachBudgetPlanTotal.
  ///
  /// In en, this message translates to:
  /// **'Plan total'**
  String get coachBudgetPlanTotal;

  /// No description provided for @coachBudgetGoals.
  ///
  /// In en, this message translates to:
  /// **'Put towards goals'**
  String get coachBudgetGoals;

  /// No description provided for @coachBudgetLeftOver.
  ///
  /// In en, this message translates to:
  /// **'Left over'**
  String get coachBudgetLeftOver;

  /// No description provided for @coachBudgetFits.
  ///
  /// In en, this message translates to:
  /// **'Your plan fits your income.'**
  String get coachBudgetFits;

  /// No description provided for @coachBudgetOverIncome.
  ///
  /// In en, this message translates to:
  /// **'Your plan and goal contributions are {amount} a month more than your income after fixed costs.'**
  String coachBudgetOverIncome(String amount);

  /// No description provided for @coachBudgetTotalsNote.
  ///
  /// In en, this message translates to:
  /// **'FinSaathi works these totals out again when you save.'**
  String get coachBudgetTotalsNote;

  /// No description provided for @coachBudgetSave.
  ///
  /// In en, this message translates to:
  /// **'Save plan'**
  String get coachBudgetSave;

  /// No description provided for @coachBudgetSaved.
  ///
  /// In en, this message translates to:
  /// **'Plan saved.'**
  String get coachBudgetSaved;

  /// No description provided for @coachPlanTitle.
  ///
  /// In en, this message translates to:
  /// **'What if…'**
  String get coachPlanTitle;

  /// No description provided for @coachPlanMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Try changes and see how your goals move'**
  String get coachPlanMoreSubtitle;

  /// No description provided for @coachPlanIntro.
  ///
  /// In en, this message translates to:
  /// **'Add changes, then Simulate. FinSaathi works out the numbers from your own data.'**
  String get coachPlanIntro;

  /// No description provided for @coachPlanAdd.
  ///
  /// In en, this message translates to:
  /// **'Add a change'**
  String get coachPlanAdd;

  /// No description provided for @coachPlanTypeCategory.
  ///
  /// In en, this message translates to:
  /// **'Cut a category'**
  String get coachPlanTypeCategory;

  /// No description provided for @coachPlanTypeFixed.
  ///
  /// In en, this message translates to:
  /// **'Fixed cost change'**
  String get coachPlanTypeFixed;

  /// No description provided for @coachPlanTypeIncome.
  ///
  /// In en, this message translates to:
  /// **'Income change'**
  String get coachPlanTypeIncome;

  /// No description provided for @coachPlanTypeOneOff.
  ///
  /// In en, this message translates to:
  /// **'One-off expense'**
  String get coachPlanTypeOneOff;

  /// No description provided for @coachPlanTypeContribution.
  ///
  /// In en, this message translates to:
  /// **'Goal contribution'**
  String get coachPlanTypeContribution;

  /// No description provided for @coachPlanTypePause.
  ///
  /// In en, this message translates to:
  /// **'Pause a subscription'**
  String get coachPlanTypePause;

  /// No description provided for @coachPlanCategory.
  ///
  /// In en, this message translates to:
  /// **'Category'**
  String get coachPlanCategory;

  /// No description provided for @coachPlanChangeBy.
  ///
  /// In en, this message translates to:
  /// **'Change by {pct}%'**
  String coachPlanChangeBy(String pct);

  /// No description provided for @coachPlanAmount.
  ///
  /// In en, this message translates to:
  /// **'Amount (₹)'**
  String get coachPlanAmount;

  /// No description provided for @coachPlanUp.
  ///
  /// In en, this message translates to:
  /// **'Goes up'**
  String get coachPlanUp;

  /// No description provided for @coachPlanDown.
  ///
  /// In en, this message translates to:
  /// **'Goes down'**
  String get coachPlanDown;

  /// No description provided for @coachPlanByAmount.
  ///
  /// In en, this message translates to:
  /// **'By ₹'**
  String get coachPlanByAmount;

  /// No description provided for @coachPlanByPct.
  ///
  /// In en, this message translates to:
  /// **'By %'**
  String get coachPlanByPct;

  /// No description provided for @coachPlanFrom.
  ///
  /// In en, this message translates to:
  /// **'From'**
  String get coachPlanFrom;

  /// No description provided for @coachPlanFromNow.
  ///
  /// In en, this message translates to:
  /// **'From now'**
  String get coachPlanFromNow;

  /// No description provided for @coachPlanMonth.
  ///
  /// In en, this message translates to:
  /// **'Month'**
  String get coachPlanMonth;

  /// No description provided for @coachPlanLabel.
  ///
  /// In en, this message translates to:
  /// **'What for (optional)'**
  String get coachPlanLabel;

  /// No description provided for @coachPlanGoal.
  ///
  /// In en, this message translates to:
  /// **'Goal'**
  String get coachPlanGoal;

  /// No description provided for @coachPlanNewContribution.
  ///
  /// In en, this message translates to:
  /// **'New monthly amount (₹)'**
  String get coachPlanNewContribution;

  /// No description provided for @coachPlanSubscription.
  ///
  /// In en, this message translates to:
  /// **'Subscription'**
  String get coachPlanSubscription;

  /// No description provided for @coachPlanNoChoices.
  ///
  /// In en, this message translates to:
  /// **'Nothing to choose from yet.'**
  String get coachPlanNoChoices;

  /// No description provided for @coachPlanRemove.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get coachPlanRemove;

  /// No description provided for @coachPlanEmpty.
  ///
  /// In en, this message translates to:
  /// **'Add a change above to start.'**
  String get coachPlanEmpty;

  /// No description provided for @coachPlanSimulate.
  ///
  /// In en, this message translates to:
  /// **'Simulate'**
  String get coachPlanSimulate;

  /// No description provided for @coachPlanStale.
  ///
  /// In en, this message translates to:
  /// **'You changed something. Simulate again to update.'**
  String get coachPlanStale;

  /// No description provided for @coachPlanSave.
  ///
  /// In en, this message translates to:
  /// **'Save scenario'**
  String get coachPlanSave;

  /// No description provided for @coachPlanSaveTitle.
  ///
  /// In en, this message translates to:
  /// **'Name this scenario'**
  String get coachPlanSaveTitle;

  /// No description provided for @coachPlanSaved.
  ///
  /// In en, this message translates to:
  /// **'Scenario saved.'**
  String get coachPlanSaved;

  /// No description provided for @coachPlanSavedTitle.
  ///
  /// In en, this message translates to:
  /// **'Saved scenarios'**
  String get coachPlanSavedTitle;

  /// No description provided for @coachPlanSavedEmpty.
  ///
  /// In en, this message translates to:
  /// **'No saved scenarios yet.'**
  String get coachPlanSavedEmpty;

  /// No description provided for @coachPlanLoad.
  ///
  /// In en, this message translates to:
  /// **'Load'**
  String get coachPlanLoad;

  /// No description provided for @coachPlanDelete.
  ///
  /// In en, this message translates to:
  /// **'Delete'**
  String get coachPlanDelete;

  /// No description provided for @coachPlanDeleteConfirm.
  ///
  /// In en, this message translates to:
  /// **'Delete \"{name}\"?'**
  String coachPlanDeleteConfirm(String name);

  /// No description provided for @coachPlanDeleted.
  ///
  /// In en, this message translates to:
  /// **'Scenario deleted.'**
  String get coachPlanDeleted;

  /// No description provided for @coachPlanResult.
  ///
  /// In en, this message translates to:
  /// **'Now and with your changes'**
  String get coachPlanResult;

  /// No description provided for @coachPlanBaseline.
  ///
  /// In en, this message translates to:
  /// **'Now'**
  String get coachPlanBaseline;

  /// No description provided for @coachPlanScenario.
  ///
  /// In en, this message translates to:
  /// **'With changes'**
  String get coachPlanScenario;

  /// No description provided for @coachPlanFreeCash.
  ///
  /// In en, this message translates to:
  /// **'Money left in {month}'**
  String coachPlanFreeCash(String month);

  /// No description provided for @coachPlanEmergencyMonths.
  ///
  /// In en, this message translates to:
  /// **'Emergency fund (months)'**
  String get coachPlanEmergencyMonths;

  /// No description provided for @coachPlanShortfall.
  ///
  /// In en, this message translates to:
  /// **'30-day shortfall'**
  String get coachPlanShortfall;

  /// No description provided for @coachPlanNone.
  ///
  /// In en, this message translates to:
  /// **'None'**
  String get coachPlanNone;

  /// No description provided for @coachPlanGoalsTitle.
  ///
  /// In en, this message translates to:
  /// **'Your goals'**
  String get coachPlanGoalsTitle;

  /// No description provided for @coachPlanFinish.
  ///
  /// In en, this message translates to:
  /// **'Finish'**
  String get coachPlanFinish;

  /// No description provided for @coachPlanTargetDate.
  ///
  /// In en, this message translates to:
  /// **'Target date: {date}'**
  String coachPlanTargetDate(String date);

  /// No description provided for @coachPlanNotReached.
  ///
  /// In en, this message translates to:
  /// **'Not in view'**
  String get coachPlanNotReached;

  /// No description provided for @coachPlanSooner.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 month sooner} other{{count} months sooner}}'**
  String coachPlanSooner(int count);

  /// No description provided for @coachPlanLater.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 month later} other{{count} months later}}'**
  String coachPlanLater(int count);

  /// No description provided for @coachPlanNoChange.
  ///
  /// In en, this message translates to:
  /// **'No change'**
  String get coachPlanNoChange;

  /// No description provided for @coachPlanOnTrackTitle.
  ///
  /// In en, this message translates to:
  /// **'Back on track: {goal}'**
  String coachPlanOnTrackTitle(String goal);

  /// No description provided for @coachPlanOnTrackNeeded.
  ///
  /// In en, this message translates to:
  /// **'{amount} more needed each month'**
  String coachPlanOnTrackNeeded(String amount);

  /// No description provided for @coachPlanCut.
  ///
  /// In en, this message translates to:
  /// **'{category}: cut {pct}%'**
  String coachPlanCut(String category, String pct);

  /// No description provided for @coachPlanCutDetail.
  ///
  /// In en, this message translates to:
  /// **'{before} → {after}, saves {saving}'**
  String coachPlanCutDetail(String before, String after, String saving);

  /// No description provided for @coachPlanTotalSaving.
  ///
  /// In en, this message translates to:
  /// **'Saved a month'**
  String get coachPlanTotalSaving;

  /// No description provided for @coachPlanOnTrackAlready.
  ///
  /// In en, this message translates to:
  /// **'This goal is already on track.'**
  String get coachPlanOnTrackAlready;

  /// No description provided for @coachPlanOnTrackPartly.
  ///
  /// In en, this message translates to:
  /// **'These cuts, within FinSaathi\'s limits, don\'t fully close the gap.'**
  String get coachPlanOnTrackPartly;

  /// No description provided for @coachPlanTryThese.
  ///
  /// In en, this message translates to:
  /// **'Try these in the planner'**
  String get coachPlanTryThese;

  /// No description provided for @coachPlanDescIncome.
  ///
  /// In en, this message translates to:
  /// **'Income'**
  String get coachPlanDescIncome;

  /// No description provided for @coachPlanDescChange.
  ///
  /// In en, this message translates to:
  /// **'{what}: {change}'**
  String coachPlanDescChange(String what, String change);

  /// No description provided for @coachPlanDescFrom.
  ///
  /// In en, this message translates to:
  /// **'{change} from {month}'**
  String coachPlanDescFrom(String change, String month);

  /// No description provided for @coachPlanDescOneOff.
  ///
  /// In en, this message translates to:
  /// **'One-off {amount} in {month}'**
  String coachPlanDescOneOff(String amount, String month);

  /// No description provided for @coachPlanDescContribution.
  ///
  /// In en, this message translates to:
  /// **'{goal}: {amount} a month'**
  String coachPlanDescContribution(String goal, String amount);

  /// No description provided for @coachPlanDescPause.
  ///
  /// In en, this message translates to:
  /// **'Pause {name}'**
  String coachPlanDescPause(String name);

  /// No description provided for @coachPlanDescNewAmount.
  ///
  /// In en, this message translates to:
  /// **'{amount} a month'**
  String coachPlanDescNewAmount(String amount);

  /// No description provided for @coachReviewTitle.
  ///
  /// In en, this message translates to:
  /// **'Monthly review'**
  String get coachReviewTitle;

  /// No description provided for @coachReviewMoreSubtitle.
  ///
  /// In en, this message translates to:
  /// **'What changed, what went well and one scenario to try'**
  String get coachReviewMoreSubtitle;

  /// No description provided for @coachReviewEmpty.
  ///
  /// In en, this message translates to:
  /// **'No month to review yet. A review appears once a month with account data has ended.'**
  String get coachReviewEmpty;

  /// No description provided for @coachReviewReady.
  ///
  /// In en, this message translates to:
  /// **'Your {month} review is ready'**
  String coachReviewReady(String month);

  /// No description provided for @coachReviewReadyBody.
  ///
  /// In en, this message translates to:
  /// **'See what changed, what went well and one scenario to try.'**
  String get coachReviewReadyBody;

  /// No description provided for @coachReviewOpen.
  ///
  /// In en, this message translates to:
  /// **'Open the review'**
  String get coachReviewOpen;

  /// No description provided for @coachReviewAsOf.
  ///
  /// In en, this message translates to:
  /// **'Made on {date}'**
  String coachReviewAsOf(String date);

  /// No description provided for @coachReviewInShort.
  ///
  /// In en, this message translates to:
  /// **'In short'**
  String get coachReviewInShort;

  /// No description provided for @coachReviewMoneyIn.
  ///
  /// In en, this message translates to:
  /// **'Money in'**
  String get coachReviewMoneyIn;

  /// No description provided for @coachReviewSpending.
  ///
  /// In en, this message translates to:
  /// **'Spending'**
  String get coachReviewSpending;

  /// No description provided for @coachReviewKept.
  ///
  /// In en, this message translates to:
  /// **'Kept'**
  String get coachReviewKept;

  /// No description provided for @coachReviewPlanTitle.
  ///
  /// In en, this message translates to:
  /// **'Spending against plan'**
  String get coachReviewPlanTitle;

  /// No description provided for @coachReviewPlanAmount.
  ///
  /// In en, this message translates to:
  /// **'Plan: {amount}'**
  String coachReviewPlanAmount(String amount);

  /// No description provided for @coachReviewPlannedTotal.
  ///
  /// In en, this message translates to:
  /// **'All planned categories'**
  String get coachReviewPlannedTotal;

  /// No description provided for @coachReviewOver.
  ///
  /// In en, this message translates to:
  /// **'Over plan'**
  String get coachReviewOver;

  /// No description provided for @coachReviewUnder.
  ///
  /// In en, this message translates to:
  /// **'Under plan'**
  String get coachReviewUnder;

  /// No description provided for @coachReviewOnPlan.
  ///
  /// In en, this message translates to:
  /// **'On plan'**
  String get coachReviewOnPlan;

  /// No description provided for @coachReviewChangesTitle.
  ///
  /// In en, this message translates to:
  /// **'Top changes'**
  String get coachReviewChangesTitle;

  /// No description provided for @coachReviewComparedWith.
  ///
  /// In en, this message translates to:
  /// **'Compared with {month}'**
  String coachReviewComparedWith(String month);

  /// No description provided for @coachReviewNoChanges.
  ///
  /// In en, this message translates to:
  /// **'No big changes on last month.'**
  String get coachReviewNoChanges;

  /// No description provided for @coachReviewSubsCounts.
  ///
  /// In en, this message translates to:
  /// **'{added} new, {changed} changed in price, {unused} you don\'t use'**
  String coachReviewSubsCounts(int added, int changed, int unused);

  /// No description provided for @coachReviewSubsNoData.
  ///
  /// In en, this message translates to:
  /// **'No subscriptions found in this month\'s data.'**
  String get coachReviewSubsNoData;

  /// No description provided for @coachReviewGoalSaved.
  ///
  /// In en, this message translates to:
  /// **'{pct}% saved'**
  String coachReviewGoalSaved(int pct);

  /// No description provided for @coachReviewGoalThisMonth.
  ///
  /// In en, this message translates to:
  /// **'This month moved the date'**
  String get coachReviewGoalThisMonth;

  /// No description provided for @coachReviewHealthTitle.
  ///
  /// In en, this message translates to:
  /// **'Financial health score'**
  String get coachReviewHealthTitle;

  /// No description provided for @coachReviewHealthSame.
  ///
  /// In en, this message translates to:
  /// **'The same as last month'**
  String get coachReviewHealthSame;

  /// No description provided for @coachReviewHealthChange.
  ///
  /// In en, this message translates to:
  /// **'{change} on last month'**
  String coachReviewHealthChange(String change);

  /// No description provided for @coachReviewWinsTitle.
  ///
  /// In en, this message translates to:
  /// **'What went well'**
  String get coachReviewWinsTitle;

  /// No description provided for @coachReviewWinLine.
  ///
  /// In en, this message translates to:
  /// **'{amount} under plan'**
  String coachReviewWinLine(String amount);

  /// No description provided for @coachReviewNoWins.
  ///
  /// In en, this message translates to:
  /// **'No category came in under plan this month.'**
  String get coachReviewNoWins;

  /// No description provided for @coachReviewScenarioTitle.
  ///
  /// In en, this message translates to:
  /// **'One scenario to try'**
  String get coachReviewScenarioTitle;

  /// No description provided for @coachReviewScenarioSaving.
  ///
  /// In en, this message translates to:
  /// **'Frees {amount} a month'**
  String coachReviewScenarioSaving(String amount);

  /// No description provided for @coachReviewTryInPlan.
  ///
  /// In en, this message translates to:
  /// **'Try it in What if'**
  String get coachReviewTryInPlan;

  /// No description provided for @coachSeedPriya.
  ///
  /// In en, this message translates to:
  /// **'Load the Priya demo data'**
  String get coachSeedPriya;

  /// No description provided for @coachSignInPriya.
  ///
  /// In en, this message translates to:
  /// **'Sign in as Priya'**
  String get coachSignInPriya;

  /// No description provided for @approvalSheetTitle.
  ///
  /// In en, this message translates to:
  /// **'Approve with your voice and this phone'**
  String get approvalSheetTitle;

  /// No description provided for @approvalKfsTitle.
  ///
  /// In en, this message translates to:
  /// **'Key Fact Statement'**
  String get approvalKfsTitle;

  /// No description provided for @approvalKfsIntro.
  ///
  /// In en, this message translates to:
  /// **'Read the loan\'s key facts before you approve.'**
  String get approvalKfsIntro;

  /// No description provided for @approvalKfsProduct.
  ///
  /// In en, this message translates to:
  /// **'Loan'**
  String get approvalKfsProduct;

  /// No description provided for @approvalKfsPrincipal.
  ///
  /// In en, this message translates to:
  /// **'Amount borrowed'**
  String get approvalKfsPrincipal;

  /// No description provided for @approvalKfsRate.
  ///
  /// In en, this message translates to:
  /// **'Interest rate'**
  String get approvalKfsRate;

  /// No description provided for @approvalKfsRateValue.
  ///
  /// In en, this message translates to:
  /// **'{rate}% a year'**
  String approvalKfsRateValue(String rate);

  /// No description provided for @approvalKfsMonths.
  ///
  /// In en, this message translates to:
  /// **'Repay over'**
  String get approvalKfsMonths;

  /// No description provided for @approvalKfsMonthsValue.
  ///
  /// In en, this message translates to:
  /// **'{months} months'**
  String approvalKfsMonthsValue(int months);

  /// No description provided for @approvalKfsEmi.
  ///
  /// In en, this message translates to:
  /// **'Monthly instalment (EMI)'**
  String get approvalKfsEmi;

  /// No description provided for @approvalKfsInterest.
  ///
  /// In en, this message translates to:
  /// **'Total interest'**
  String get approvalKfsInterest;

  /// No description provided for @approvalKfsFee.
  ///
  /// In en, this message translates to:
  /// **'Processing fee'**
  String get approvalKfsFee;

  /// No description provided for @approvalKfsExtra.
  ///
  /// In en, this message translates to:
  /// **'Total cost of borrowing'**
  String get approvalKfsExtra;

  /// No description provided for @approvalKfsPaidTo.
  ///
  /// In en, this message translates to:
  /// **'Paid to'**
  String get approvalKfsPaidTo;

  /// No description provided for @approvalKfsOffer.
  ///
  /// In en, this message translates to:
  /// **'Offer'**
  String get approvalKfsOffer;

  /// No description provided for @approvalKfsAccept.
  ///
  /// In en, this message translates to:
  /// **'I have read it. Accept'**
  String get approvalKfsAccept;

  /// No description provided for @approvalSpokenTitle.
  ///
  /// In en, this message translates to:
  /// **'Say your approval'**
  String get approvalSpokenTitle;

  /// No description provided for @approvalSpokenSay.
  ///
  /// In en, this message translates to:
  /// **'Say “haan, approve” and the amounts:'**
  String get approvalSpokenSay;

  /// No description provided for @approvalSpokenSayNoAmount.
  ///
  /// In en, this message translates to:
  /// **'Say “haan, approve”.'**
  String get approvalSpokenSayNoAmount;

  /// No description provided for @approvalSpokenListening.
  ///
  /// In en, this message translates to:
  /// **'Listening… say it now'**
  String get approvalSpokenListening;

  /// No description provided for @approvalSpokenStart.
  ///
  /// In en, this message translates to:
  /// **'Speak'**
  String get approvalSpokenStart;

  /// No description provided for @approvalYouSaid.
  ///
  /// In en, this message translates to:
  /// **'You said: {text}'**
  String approvalYouSaid(String text);

  /// No description provided for @approvalHeard.
  ///
  /// In en, this message translates to:
  /// **'Saathi heard: {amounts}'**
  String approvalHeard(String amounts);

  /// No description provided for @approvalHeardNothing.
  ///
  /// In en, this message translates to:
  /// **'Saathi heard no amount.'**
  String get approvalHeardNothing;

  /// No description provided for @approvalMissing.
  ///
  /// In en, this message translates to:
  /// **'Still needed: {amounts}'**
  String approvalMissing(String amounts);

  /// No description provided for @approvalExtra.
  ///
  /// In en, this message translates to:
  /// **'Not in this approval: {amounts}'**
  String approvalExtra(String amounts);

  /// No description provided for @approvalNoPhrase.
  ///
  /// In en, this message translates to:
  /// **'Say “haan, approve” with the amounts.'**
  String get approvalNoPhrase;

  /// No description provided for @approvalTryAgain.
  ///
  /// In en, this message translates to:
  /// **'That did not match. Please say it again.'**
  String get approvalTryAgain;

  /// No description provided for @approvalAttemptsLeft.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 try left} other{{count} tries left}}'**
  String approvalAttemptsLeft(int count);

  /// No description provided for @approvalTypedLabel.
  ///
  /// In en, this message translates to:
  /// **'Type the confirmation (debug builds only)'**
  String get approvalTypedLabel;

  /// No description provided for @approvalTypedSend.
  ///
  /// In en, this message translates to:
  /// **'Check'**
  String get approvalTypedSend;

  /// No description provided for @approvalVoiceNeeded.
  ///
  /// In en, this message translates to:
  /// **'Turn on live voice to approve by speaking.'**
  String get approvalVoiceNeeded;

  /// No description provided for @approvalDeviceTitle.
  ///
  /// In en, this message translates to:
  /// **'Confirm on this phone'**
  String get approvalDeviceTitle;

  /// No description provided for @approvalDeviceBody.
  ///
  /// In en, this message translates to:
  /// **'Your fingerprint or face unlocks a key that never leaves this phone. It signs exactly what you said.'**
  String get approvalDeviceBody;

  /// No description provided for @approvalDeviceButton.
  ///
  /// In en, this message translates to:
  /// **'Approve with fingerprint or face'**
  String get approvalDeviceButton;

  /// No description provided for @approvalRegisterPromptTitle.
  ///
  /// In en, this message translates to:
  /// **'Set up approvals on this phone'**
  String get approvalRegisterPromptTitle;

  /// No description provided for @approvalRegisterPromptSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Saathi will ask for this before every approval'**
  String get approvalRegisterPromptSubtitle;

  /// No description provided for @approvalSignPromptTitle.
  ///
  /// In en, this message translates to:
  /// **'Approve with Saathi'**
  String get approvalSignPromptTitle;

  /// No description provided for @approvalSignPromptSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Sign the approval you just said'**
  String get approvalSignPromptSubtitle;

  /// No description provided for @approvalDeviceLabelAndroid.
  ///
  /// In en, this message translates to:
  /// **'Android phone'**
  String get approvalDeviceLabelAndroid;

  /// No description provided for @approvalDeviceLabelIos.
  ///
  /// In en, this message translates to:
  /// **'iPhone'**
  String get approvalDeviceLabelIos;

  /// No description provided for @approvalBiometricUnavailable.
  ///
  /// In en, this message translates to:
  /// **'This phone has no strong fingerprint or face unlock set up. Set one up in Settings, then try again.'**
  String get approvalBiometricUnavailable;

  /// No description provided for @approvalBiometricLockout.
  ///
  /// In en, this message translates to:
  /// **'Too many tries. Unlock your phone with its PIN, wait a little, then try again.'**
  String get approvalBiometricLockout;

  /// No description provided for @approvalBiometricCancelled.
  ///
  /// In en, this message translates to:
  /// **'Not signed. Nothing has been done yet; you can try again.'**
  String get approvalBiometricCancelled;

  /// No description provided for @approvalKeyInvalidated.
  ///
  /// In en, this message translates to:
  /// **'Your fingerprints or face changed, so this phone\'s approval key stopped working. Set it up again.'**
  String get approvalKeyInvalidated;

  /// No description provided for @approvalSignatureRefused.
  ///
  /// In en, this message translates to:
  /// **'Saathi could not verify this phone\'s signature. Set up this phone again.'**
  String get approvalSignatureRefused;

  /// No description provided for @approvalChallengeStale.
  ///
  /// In en, this message translates to:
  /// **'That took too long. Try again.'**
  String get approvalChallengeStale;

  /// No description provided for @approvalRegisterAgain.
  ///
  /// In en, this message translates to:
  /// **'Set up this phone again'**
  String get approvalRegisterAgain;

  /// No description provided for @approvalOtherApprover.
  ///
  /// In en, this message translates to:
  /// **'This needs the account owner\'s approval, on their own phone. Ask them to open Saathi to approve it.'**
  String get approvalOtherApprover;

  /// No description provided for @approvalEnded.
  ///
  /// In en, this message translates to:
  /// **'This approval was cancelled or has expired. Nothing was done.'**
  String get approvalEnded;

  /// No description provided for @approvalStartAgain.
  ///
  /// In en, this message translates to:
  /// **'Start again'**
  String get approvalStartAgain;

  /// No description provided for @approvalDevicesTitle.
  ///
  /// In en, this message translates to:
  /// **'Approval devices'**
  String get approvalDevicesTitle;

  /// No description provided for @approvalDevicesSubtitle.
  ///
  /// In en, this message translates to:
  /// **'Phones that can sign your approvals'**
  String get approvalDevicesSubtitle;

  /// No description provided for @approvalDevicesEmpty.
  ///
  /// In en, this message translates to:
  /// **'No phone is set up yet. Saathi sets this phone up the first time you approve something.'**
  String get approvalDevicesEmpty;

  /// No description provided for @approvalDeviceThisPhone.
  ///
  /// In en, this message translates to:
  /// **'This phone'**
  String get approvalDeviceThisPhone;

  /// No description provided for @approvalDeviceAdded.
  ///
  /// In en, this message translates to:
  /// **'Added {date}'**
  String approvalDeviceAdded(String date);

  /// No description provided for @approvalDeviceLastUsed.
  ///
  /// In en, this message translates to:
  /// **'Last used {date}'**
  String approvalDeviceLastUsed(String date);

  /// No description provided for @approvalDeviceRevoked.
  ///
  /// In en, this message translates to:
  /// **'Removed'**
  String get approvalDeviceRevoked;

  /// No description provided for @approvalDeviceRevoke.
  ///
  /// In en, this message translates to:
  /// **'Remove'**
  String get approvalDeviceRevoke;

  /// No description provided for @approvalDeviceRevokeConfirm.
  ///
  /// In en, this message translates to:
  /// **'Remove this phone? It will no longer be able to approve anything.'**
  String get approvalDeviceRevokeConfirm;

  /// No description provided for @approvalDeviceRevokedDone.
  ///
  /// In en, this message translates to:
  /// **'Removed. It can no longer approve.'**
  String get approvalDeviceRevokedDone;

  /// No description provided for @demoTry.
  ///
  /// In en, this message translates to:
  /// **'Try the demo'**
  String get demoTry;

  /// No description provided for @demoTryNote.
  ///
  /// In en, this message translates to:
  /// **'Synthetic family, no sign-up. Every person, account and policy is invented.'**
  String get demoTryNote;

  /// No description provided for @demoStarting.
  ///
  /// In en, this message translates to:
  /// **'Starting the demo…'**
  String get demoStarting;

  /// No description provided for @demoOff.
  ///
  /// In en, this message translates to:
  /// **'The demo is switched off right now.'**
  String get demoOff;

  /// No description provided for @demoRateLimited.
  ///
  /// In en, this message translates to:
  /// **'Too many demos were started from here. Try again in {minutes, plural, =1{1 minute} other{{minutes} minutes}}.'**
  String demoRateLimited(int minutes);

  /// No description provided for @demoFull.
  ///
  /// In en, this message translates to:
  /// **'The demo is full right now. Please try again in a few minutes.'**
  String get demoFull;

  /// No description provided for @demoFailed.
  ///
  /// In en, this message translates to:
  /// **'Could not start the demo. Please try again.'**
  String get demoFailed;

  /// No description provided for @demoCardTitle.
  ///
  /// In en, this message translates to:
  /// **'Demo family · synthetic people · ends {time}'**
  String demoCardTitle(String time);

  /// No description provided for @demoYouAre.
  ///
  /// In en, this message translates to:
  /// **'You are {name}'**
  String demoYouAre(String name);

  /// No description provided for @demoActAs.
  ///
  /// In en, this message translates to:
  /// **'Act as {name}'**
  String demoActAs(String name);

  /// No description provided for @demoSwitched.
  ///
  /// In en, this message translates to:
  /// **'You are now {name}'**
  String demoSwitched(String name);

  /// No description provided for @demoBankTitle.
  ///
  /// In en, this message translates to:
  /// **'Bank linking in the demo'**
  String get demoBankTitle;

  /// No description provided for @demoBankSandbox.
  ///
  /// In en, this message translates to:
  /// **'Linking a bank opens the {provider}. Choose the test bank {fip} and enter OTP {otp}. Mobile on file: {mobile}.'**
  String demoBankSandbox(String provider, String fip, String otp, String mobile);

  /// No description provided for @demoBankOthers.
  ///
  /// In en, this message translates to:
  /// **'In this demo, bank linking through the sandbox is set up for {names}. Act as them to try it.'**
  String demoBankOthers(String names);

  /// No description provided for @demoBankSynthetic.
  ///
  /// In en, this message translates to:
  /// **'{label}: bank data in this demo is synthetic.'**
  String demoBankSynthetic(String label);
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
