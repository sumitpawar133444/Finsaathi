// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Hindi (`hi`).
class AppLocalizationsHi extends AppLocalizations {
  AppLocalizationsHi([String locale = 'hi']) : super(locale);

  @override
  String get appName => 'फिनसाथी';

  @override
  String get continueLabel => 'आगे बढ़ें';

  @override
  String get cancel => 'रद्द करें';

  @override
  String get deleteAccount => 'मेरा अकाउंट मिटाएँ';

  @override
  String get deleteAccountBody =>
      'इससे हर सहमति बंद होगी, आपका डेटा, दस्तावेज़ और केस मिटेंगे, और आप साइन आउट हो जाएँगे। यह वापस नहीं होगा। पुष्टि के लिए हम आपके फ़ोन पर कोड भेजेंगे।';

  @override
  String get deleteForever => 'हमेशा के लिए मिटाएँ';

  @override
  String get accountDeleted => 'आपका अकाउंट और डेटा मिटा दिया गया।';

  @override
  String get retry => 'फिर से कोशिश करें';

  @override
  String get done => 'हो गया';

  @override
  String get skipForNow => 'अभी छोड़ें';

  @override
  String get errorGeneric => 'कुछ गड़बड़ हो गई। कृपया फिर से कोशिश करें।';

  @override
  String get offline => 'आप ऑफ़लाइन हैं। इस फ़ोन पर सहेजी गई जानकारी दिखा रहे हैं।';

  @override
  String get loading => 'लोड हो रहा है…';

  @override
  String get chooseLanguage => 'अपनी भाषा चुनें';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageMarathi => 'मराठी';

  @override
  String get phoneTitle => 'आपका मोबाइल नंबर';

  @override
  String get phoneHint => '10 अंकों का मोबाइल नंबर';

  @override
  String get phoneInvalid => '10 अंकों का मोबाइल नंबर डालें';

  @override
  String get sendCode => 'कोड भेजें';

  @override
  String get otpTitle => 'कोड डालें';

  @override
  String otpSentTo(String phone) {
    return 'हमने $phone पर 6 अंकों का कोड भेजा है';
  }

  @override
  String get otpDemoHint => 'डेमो बिल्ड: कोड 123456 है';

  @override
  String get otpInvalid => '6 अंकों का कोड डालें';

  @override
  String get verify => 'पुष्टि करें';

  @override
  String get profileTitle => 'आपके बारे में';

  @override
  String get nameLabel => 'आपका नाम';

  @override
  String get cityLabel => 'आपका शहर';

  @override
  String get fieldRequired => 'ज़रूरी है';

  @override
  String get linkAccountsTitle => 'अपने खाते जोड़ें';

  @override
  String get linkAccountsBody =>
      'साथी RBI-लाइसेंस वाले अकाउंट एग्रीगेटर के ज़रिए, सिर्फ़ आपकी सहमति से, आपका बैंक बैलेंस और पॉलिसी पढ़ता है। आप इसे कभी भी बंद कर सकते हैं।';

  @override
  String get linkAccountsAction => 'अकाउंट एग्रीगेटर से जोड़ें';

  @override
  String get familyIntroTitle => 'अपने परिवार को जोड़ें';

  @override
  String get familyIntroBody =>
      'आपातकाल में किसी भरोसेमंद परिवार वाले को मदद करने दें। वे क्या कर सकते हैं, यह आप तय करते हैं, और आप उन्हें कभी भी हटा सकते हैं।';

  @override
  String get setUpFamily => 'फ़ैमिली सर्कल बनाएं';

  @override
  String get navHome => 'होम';

  @override
  String get navAlerts => 'अलर्ट';

  @override
  String get navRecover => 'वसूली';

  @override
  String get navFamily => 'परिवार';

  @override
  String get navMore => 'और';

  @override
  String greeting(String name) {
    return 'नमस्ते, $name';
  }

  @override
  String get readinessTitle => 'संकट के लिए तैयारी';

  @override
  String readinessScore(int score) {
    return '100 में से $score';
  }

  @override
  String get topFixes => 'सबसे ज़रूरी सुधार';

  @override
  String fixGain(String points) {
    return '+$points अंक';
  }

  @override
  String get moneySos => 'मनी SOS';

  @override
  String get sosButtonHint => 'बोलने के लिए दबाकर रखें, या लिखने के लिए टैप करें';

  @override
  String get listeningRelease => 'सुन रहे हैं… बोल लें तो छोड़ दें';

  @override
  String get forYou => 'आपके लिए';

  @override
  String get noAlerts => 'अभी किसी चीज़ पर ध्यान देने की ज़रूरत नहीं है।';

  @override
  String get seeAll => 'सब देखें';

  @override
  String get sosPrompt => 'क्या हुआ?';

  @override
  String get sosHint => 'जैसे: बाबा अस्पताल में हैं और सर्जरी के लिए डिपॉज़िट माँग रहे हैं';

  @override
  String get micStart => 'बोलें';

  @override
  String get micStop => 'रोकें';

  @override
  String get micDenied => 'आपकी बात सुनने के लिए साथी को माइक्रोफ़ोन चाहिए। आप लिख भी सकते हैं।';

  @override
  String get listening => 'सुन रहे हैं… बोल लें तो \'रोकें\' दबाएँ';

  @override
  String get transcribing => 'आपकी बात लिख रहे हैं…';

  @override
  String get transcriptCheck => 'देख लें कि आपने यही कहा था, फिर आगे बढ़ें।';

  @override
  String get addPhoto => 'एस्टिमेट की फ़ोटो जोड़ें';

  @override
  String get photoAdded => 'फ़ोटो जुड़ गई';

  @override
  String get removePhoto => 'फ़ोटो हटाएँ';

  @override
  String get forWhom => 'यह किसके लिए है?';

  @override
  String get forMe => 'मेरे लिए';

  @override
  String get getPlan => 'मेरा प्लान बनाएं';

  @override
  String get analysingTitle => 'आपका प्लान बन रहा है';

  @override
  String get analysingPolicy => 'पॉलिसी जाँच रहे हैं';

  @override
  String get analysingEstimate => 'अस्पताल का एस्टिमेट ले रहे हैं';

  @override
  String get analysingCash => 'आप अभी कितना दे सकते हैं, यह देख रहे हैं';

  @override
  String get analysingOptions => 'विकल्पों की तुलना कर रहे हैं';

  @override
  String get planTitle => 'आपका प्लान';

  @override
  String planFor(String name) {
    return '$name के लिए';
  }

  @override
  String get planEstimate => 'अस्पताल का एस्टिमेट';

  @override
  String get planCover => 'बीमा से मिलेगा';

  @override
  String get planPayNow => 'आप अभी देंगे';

  @override
  String get planGap => 'बाकी रकम';

  @override
  String get recommended => 'सुझाया गया';

  @override
  String get whyThis => 'यह क्यों?';

  @override
  String get evidenceTitle => 'ये आँकड़े कहाँ से आए';

  @override
  String evidenceSource(String source) {
    return 'स्रोत: $source';
  }

  @override
  String evidenceSeen(String when) {
    return '$when को जाँचा गया';
  }

  @override
  String get scoreParts => 'विकल्पों की तुलना कैसे हुई';

  @override
  String get scoreCost => 'खर्च';

  @override
  String get scoreRisk => 'जोखिम';

  @override
  String get scoreTime => 'समय';

  @override
  String get scoreEffort => 'मेहनत';

  @override
  String get noCommissionNote =>
      'विकल्प सिर्फ़ खर्च, जोखिम, समय और मेहनत के आधार पर क्रम में रखे जाते हैं। कमीशन का इस पर कोई असर नहीं होता।';

  @override
  String get optionsTitle => 'विकल्पों की तुलना करें';

  @override
  String extraCost(String amount) {
    return 'अतिरिक्त खर्च $amount';
  }

  @override
  String get notPossible => 'अभी संभव नहीं';

  @override
  String get approvePlan => 'यह प्लान मंज़ूर करें';

  @override
  String get approvalReason => 'मंज़ूरी के लिए पुष्टि करें कि यह आप हैं';

  @override
  String get approvalConfirmTitle => 'मंज़ूर करें?';

  @override
  String get approvalConfirmBody =>
      'इस फ़ोन पर स्क्रीन लॉक नहीं है, इसलिए यहाँ पुष्टि करें। साथी सिर्फ़ वही करेगा जो आपने मंज़ूर किया है।';

  @override
  String get approve => 'मंज़ूर करें';

  @override
  String get approvalCancelled => 'मंज़ूरी नहीं मिली। कुछ नहीं किया गया।';

  @override
  String get trackLive => 'लाइव देखें';

  @override
  String get needsConsent =>
      'पहले अकाउंट एग्रीगेटर से अपना बैंक जोड़ें, ताकि साथी देख सके कि आप अभी कितना दे सकते हैं।';

  @override
  String get linkNow => 'अभी जोड़ें';

  @override
  String get alertsTitle => 'अलर्ट';

  @override
  String get markDone => 'हो गया मार्क करें';

  @override
  String get dismiss => 'हटाएँ';

  @override
  String get whatYouCanDo => 'आप क्या कर सकते हैं';

  @override
  String get evidence => 'सबूत';

  @override
  String dueBy(String date) {
    return '$date तक';
  }

  @override
  String get consentsTitle => 'आपका डेटा, आपका स्विच';

  @override
  String get consentsIntro =>
      'हर स्विच एक अनुमति है जो आपने अकाउंट एग्रीगेटर के ज़रिए दी है। किसी को बंद करें तो साथी उसके तहत रखा डेटा मिटा देता है।';

  @override
  String get revokeAll => 'सब बंद करें';

  @override
  String get revokeAllConfirm => 'सारी शेयरिंग बंद करें? साथी आपके खातों से लिया गया हर रिकॉर्ड मिटा देगा।';

  @override
  String revokeConfirm(String title) {
    return '\"$title\" के लिए शेयरिंग बंद करें? साथी इसके तहत रखा डेटा मिटा देगा।';
  }

  @override
  String get turnOff => 'बंद करें';

  @override
  String usedFor(String uses) {
    return 'इसके लिए इस्तेमाल: $uses';
  }

  @override
  String recordsHeld(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count रिकॉर्ड रखे हैं',
      one: '1 रिकॉर्ड रखा है',
      zero: 'कोई रिकॉर्ड नहीं रखा',
    );
    return '$_temp0';
  }

  @override
  String get consentPending => 'अकाउंट एग्रीगेटर पर आपकी मंज़ूरी का इंतज़ार है';

  @override
  String expiresOn(String date) {
    return '$date तक';
  }

  @override
  String get approveOnAa => 'अकाउंट एग्रीगेटर पर मंज़ूर करें';

  @override
  String get familyTitle => 'फ़ैमिली सर्कल';

  @override
  String get myCircle => 'जो आपकी मदद कर सकते हैं';

  @override
  String get memberOf => 'जिनकी आप मदद कर सकते हैं';

  @override
  String get noOneYet => 'अभी कोई नहीं।';

  @override
  String get askToJoin => 'परिवार वाले के सर्कल में जुड़ने का अनुरोध करें';

  @override
  String get ownerPhone => 'उनका मोबाइल नंबर';

  @override
  String get relationLabel => 'उनसे आपका रिश्ता (जैसे बेटा)';

  @override
  String get aliasLabel => 'आप उन्हें क्या कहते हैं (जैसे बाबा)';

  @override
  String get sendRequest => 'अनुरोध भेजें';

  @override
  String get requestSent =>
      'अनुरोध भेज दिया। उनके फ़ोन पर एक कोड आएगा; उनसे इसे मंज़ूर करने या आपको पढ़कर सुनाने को कहें।';

  @override
  String get waitingToAccept => 'आपकी मंज़ूरी का इंतज़ार';

  @override
  String get acceptWithCode => 'कोड से मंज़ूर करें';

  @override
  String get enterCodeFromPhone => 'अपने फ़ोन पर आया कोड डालें';

  @override
  String get removeMember => 'हटाएँ';

  @override
  String removeConfirm(String name) {
    return '$name को अपने फ़ैमिली सर्कल से हटाएँ? उनकी पहुँच तुरंत बंद हो जाएगी।';
  }

  @override
  String get scope_view_policy => 'आपकी पॉलिसी देखें';

  @override
  String get scope_raise_claim => 'आपके लिए क्लेम और SOS शुरू करें';

  @override
  String get scope_track_case => 'केस के अपडेट देखें';

  @override
  String get scope_view_accounts => 'आपका बैंक डेटा देखें';

  @override
  String get neverMoveMoney =>
      'आपके सर्कल में कोई भी आपका पैसा नहीं निकाल सकता। आपके खातों से भुगतान के लिए आपकी अपनी मंज़ूरी चाहिए।';

  @override
  String get recoverTitle => 'वसूली';

  @override
  String get appealsTab => 'अपील';

  @override
  String get moneyOwedTab => 'बकाया पैसा';

  @override
  String get newAppeal => 'क्लेम में कटौती के ख़िलाफ़ अपील करें';

  @override
  String get pasteLetter => 'बीमा कंपनी का सेटलमेंट पत्र यहाँ चिपकाएँ';

  @override
  String get draftAppeal => 'मेरी अपील तैयार करें';

  @override
  String get noAppeals => 'अभी कोई अपील नहीं।';

  @override
  String deducted(String amount) {
    return '$amount काटे गए';
  }

  @override
  String nextStepBy(String date) {
    return 'अगला कदम $date तक';
  }

  @override
  String get whyAppeal => 'आप अपील क्यों कर सकते हैं';

  @override
  String get yourLetter => 'आपका अपील पत्र';

  @override
  String get sources => 'स्रोत';

  @override
  String get ladderTitle => 'यह आगे कहाँ जाएगा';

  @override
  String get approveAndSend => 'मंज़ूर करें और बीमा कंपनी को भेजें';

  @override
  String get openPortal => 'मंज़ूर करें और पोर्टल का लिंक पाएँ';

  @override
  String sentRef(String ref) {
    return 'भेज दिया · संदर्भ $ref';
  }

  @override
  String get noMoneyOwed => 'आपका कोई पैसा बकाया नहीं है।';

  @override
  String owedDueBy(String date) {
    return 'रिफ़ंड $date तक मिलना चाहिए';
  }

  @override
  String owedCompensation(String amount) {
    return 'अब तक $amount मुआवज़ा बनता है';
  }

  @override
  String get owedWithinTime => 'अभी RBI की समय-सीमा के अंदर है';

  @override
  String owedRule(int days, String amount) {
    return 'RBI नियम: $days दिनों में रिफ़ंड, उसके बाद हर दिन की देरी पर $amount';
  }

  @override
  String get raiseDispute => 'शिकायत दर्ज करें';

  @override
  String get disputeRaised => 'शिकायत दर्ज हो गई';

  @override
  String get refunded => 'रिफ़ंड मिल गया';

  @override
  String get vaultTitle => 'इमरजेंसी वॉल्ट';

  @override
  String get vaultIntro => 'इस फ़ोन पर एन्क्रिप्ट करके रखी कॉपियाँ। ये बिना इंटरनेट के भी खुलती हैं।';

  @override
  String get addDocument => 'दस्तावेज़ जोड़ें';

  @override
  String get takePhoto => 'फ़ोटो लें';

  @override
  String get fromGallery => 'गैलरी से चुनें';

  @override
  String get noDocuments => 'अभी कोई दस्तावेज़ नहीं।';

  @override
  String get deleteDocument => 'मिटाएँ';

  @override
  String get doc_health_policy => 'हेल्थ पॉलिसी';

  @override
  String get doc_prescription => 'पर्चा';

  @override
  String get doc_discharge_summary => 'डिस्चार्ज समरी';

  @override
  String get doc_kyc_masked => 'पहचान पत्र (छिपा हुआ)';

  @override
  String get doc_nominee_details => 'नॉमिनी की जानकारी';

  @override
  String get doc_other => 'अन्य दस्तावेज़';

  @override
  String get timelineTitle => 'केस टाइमलाइन';

  @override
  String get live => 'लाइव';

  @override
  String get reconnecting => 'फिर से जुड़ रहे हैं…';

  @override
  String get savedCopy => 'ऑफ़लाइन: आख़िरी सहेजी कॉपी दिखा रहे हैं';

  @override
  String caseReference(String reference) {
    return 'अस्पताल डेस्क के लिए केस संदर्भ: $reference';
  }

  @override
  String get caseNotFound => 'यह केस आपके लिए उपलब्ध नहीं है।';

  @override
  String get moreTitle => 'और';

  @override
  String get settingsLanguage => 'भाषा';

  @override
  String get biometricLock => 'फ़िंगरप्रिंट या चेहरे से लॉक करें';

  @override
  String get biometricLockHint => 'फिनसाथी खोलते समय और हर मंज़ूरी से पहले पूछा जाएगा';

  @override
  String get humanSaathi => 'किसी इंसानी साथी से बात करें';

  @override
  String get humanSaathiNotSet => 'इस बिल्ड में इंसानी साथी की हेल्पलाइन सेट नहीं है।';

  @override
  String get callNow => 'कॉल करें';

  @override
  String get signOut => 'साइन आउट';

  @override
  String get demoTools => 'डेमो टूल';

  @override
  String get seedRahul => 'राहुल का डेमो डेटा लोड करें';

  @override
  String jumpTo(String label) {
    return '$label पर जाएँ';
  }

  @override
  String get runSignals => 'आज की जाँच चलाएँ';

  @override
  String get demoDone => 'हो गया';

  @override
  String get lockedTitle => 'फिनसाथी लॉक है';

  @override
  String get unlock => 'अनलॉक करें';

  @override
  String get scamSos => 'स्कैम SOS';

  @override
  String get scamSosIntro =>
      'अगर किसी ने आपको धोखा दिया, या आपके खाते से बिना आपके पैसे गए, तो अभी कदम उठाएँ। साथी आपके बैंकों से UPI और कार्ड ब्लॉक करने को कहेगा, 1930 पर शिकायत में मदद करेगा, और बैंक के लिए शिकायत पत्र तैयार करेगा।';

  @override
  String get suspiciousPayments => 'जो भुगतान गड़बड़ लगते हैं';

  @override
  String get noSuspicious =>
      'साथी को पिछले 3 दिनों में कोई संदिग्ध भुगतान नहीं मिला। आप फिर भी अपने खाते ब्लॉक करा सकते हैं और मदद पा सकते हैं।';

  @override
  String get dontApprove => 'मंज़ूर न करें';

  @override
  String collectRequestFrom(String amount, String handle) {
    return '$handle से $amount का अनुरोध';
  }

  @override
  String paymentTo(String amount, String payee) {
    return '$payee को $amount';
  }

  @override
  String get blockAndReport => 'ब्लॉक करें और शिकायत करें';

  @override
  String get blockingTitle => 'ब्लॉक करना';

  @override
  String get nothingBlocked => 'अपने-आप कुछ भी ब्लॉक नहीं हुआ। नीचे दिए कदम अभी उठाएँ।';

  @override
  String get partlyBlocked => 'सिर्फ़ वही ब्लॉक है जिस पर ब्लॉक लिखा है। बाकी के लिए नीचे दिए कदम अभी उठाएँ।';

  @override
  String get channelUpi => 'UPI';

  @override
  String get channelCard => 'डेबिट कार्ड';

  @override
  String outcomeBlocked(String channel, String account, String bank) {
    return '$account पर $channel ब्लॉक, $bank ने पुष्टि की';
  }

  @override
  String outcomeRequested(String channel, String account, String bank) {
    return '$account पर $channel: ब्लॉक का अनुरोध भेजा, $bank ने अभी पुष्टि नहीं की';
  }

  @override
  String outcomeNotBlocked(String channel, String account) {
    return '$account पर $channel ब्लॉक नहीं है। साथी इसे आपके लिए ब्लॉक नहीं कर सकता।';
  }

  @override
  String bankReference(String ref) {
    return 'बैंक संदर्भ $ref';
  }

  @override
  String get doTheseSteps => 'अभी यह करें';

  @override
  String get reportTitle => 'शिकायत दर्ज करें';

  @override
  String callNumber(String number) {
    return '$number पर कॉल करें';
  }

  @override
  String get openReportPortal => 'cybercrime.gov.in खोलें';

  @override
  String fileWithin(String portal, int hours) {
    return 'कॉल के बाद, SMS से मिले पावती नंबर के साथ $hours घंटे के अंदर $portal पर शिकायत दर्ज करें।';
  }

  @override
  String get whatToTell => 'उन्हें क्या बताना है';

  @override
  String get copy => 'कॉपी करें';

  @override
  String get copied => 'कॉपी हो गया';

  @override
  String get bankComplaint => 'आपके बैंक को शिकायत';

  @override
  String get trackCase => 'यह केस देखें';

  @override
  String get cashlessHospitals => 'कैशलेस अस्पताल';

  @override
  String get myPolicy => 'मेरी पॉलिसी';

  @override
  String policyOf(String owner) {
    return '$owner की पॉलिसी';
  }

  @override
  String get nearYou => 'आपके पास';

  @override
  String nearCityCentre(String city) {
    return '$city के केंद्र के पास (लोकेशन साझा नहीं की)';
  }

  @override
  String get cashlessBadge => 'कैशलेस';

  @override
  String get inNetworkPayClaim => 'नेटवर्क में: भुगतान करें, फिर क्लेम करें';

  @override
  String get notInNetwork => 'नेटवर्क में नहीं';

  @override
  String get emergency247 => '24x7 इमरजेंसी';

  @override
  String kmAway(String km) {
    return '$km किमी दूर';
  }

  @override
  String get directions => 'रास्ता देखें';

  @override
  String get noPolicies =>
      'खोजने के लिए कोई हेल्थ पॉलिसी नहीं है। अपनी पॉलिसी वॉल्ट में जोड़ें, या परिवार वाले से उनकी साझा करने को कहें।';

  @override
  String get noHospitals => '15 किमी के अंदर कोई नेटवर्क अस्पताल नहीं।';

  @override
  String get preauthTitle => 'कैशलेस प्री-ऑथराइज़ेशन';

  @override
  String preauth_approved(String amount) {
    return 'मंज़ूर: $amount';
  }

  @override
  String preauth_final_bill_submitted(String amount) {
    return '$amount का अंतिम बिल बीमा कंपनी को भेजा गया';
  }

  @override
  String preauth_settled(String amount, String deducted) {
    return 'सेटल: $amount दिए गए, $deducted काटे गए';
  }

  @override
  String get refresh => 'रीफ़्रेश करें';

  @override
  String sharedBy(String owner) {
    return '$owner ने आपके साथ साझा किया';
  }

  @override
  String sharedWithNames(String names) {
    return '$names के साथ साझा';
  }

  @override
  String get shareDocument => 'साझा करें';

  @override
  String stopSharingWith(String name) {
    return '$name के साथ साझा करना बंद करें';
  }

  @override
  String get shareWith => 'इनके साथ साझा करें';

  @override
  String get noOneToShareWith => 'दस्तावेज़ साझा करने के लिए अपने सर्कल में परिवार वालों को जोड़ें।';

  @override
  String get savedOffline => 'इस फ़ोन पर सहेजा गया';

  @override
  String get vaultOffline => 'ऑफ़लाइन: इस फ़ोन पर सहेजी कॉपियाँ दिखा रहे हैं';

  @override
  String pdfSavedOffline(String size) {
    return 'PDF, $size KB। एन्क्रिप्टेड कॉपी इस फ़ोन पर सहेजी है; ऐप में PDF प्रीव्यू अभी नहीं बना है।';
  }

  @override
  String get deleteDocConfirm => 'यह दस्तावेज़ मिटाएँ? जिनके साथ साझा है, उनके पास से भी हट जाएगा।';

  @override
  String get doc_settlement_letter => 'सेटलमेंट पत्र';

  @override
  String get doc_estimate => 'अस्पताल का एस्टिमेट';

  @override
  String get doc_bill => 'अस्पताल का बिल';

  @override
  String obStepOf(int current, int total) {
    return '$total में से चरण $current';
  }

  @override
  String get obWelcomeTitle => 'मुसीबत आई? साथी को बताइए।';

  @override
  String get obWelcomeBody => 'पैसों की किसी भी इमरजेंसी के लिए एक साफ़ योजना, दो मिनट से कम में।';

  @override
  String get obGetStarted => 'शुरू करें';

  @override
  String get obHaveAccount => 'मेरा खाता पहले से है';

  @override
  String get obLanguageTitle => 'साथी किस भाषा में बात करे?';

  @override
  String get obLanguageBody => 'आप इसे कभी भी बदल सकते हैं। बोलते समय भाषाएँ मिला भी सकते हैं।';

  @override
  String get obPhoneBody => 'हम इस नंबर पर 6 अंकों का कोड भेजेंगे। फिनसाथी पर नए हैं? इससे आपका खाता बन जाएगा।';

  @override
  String obSentTo(String phone) {
    return '$phone पर भेजा गया।';
  }

  @override
  String get obChange => 'बदलें';

  @override
  String obResendIn(String time) {
    return '$time में कोड दोबारा भेजें';
  }

  @override
  String get obResend => 'कोड दोबारा भेजें';

  @override
  String get obResent => 'हमने नया कोड भेज दिया है।';

  @override
  String get obNeverShare => 'यह कोड किसी को न बताएँ। साथी इसे माँगने के लिए कभी फ़ोन नहीं करेगा।';

  @override
  String get obCodeIncomplete => 'कोड के सभी 6 अंक डालें।';

  @override
  String get obCodeWrong => 'यह कोड मेल नहीं खाया। SMS देखें और फिर से कोशिश करें।';

  @override
  String obLocked(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनट', one: '1 मिनट');
    return 'बहुत ज़्यादा कोशिशें हो गईं। $_temp0 बाद फिर से कोशिश करें।';
  }

  @override
  String obTooManyCodes(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनट', one: '1 मिनट');
    return 'आपने बहुत सारे कोड माँग लिए हैं। $_temp0 बाद फिर से कोशिश करें।';
  }

  @override
  String get obCodeExpired => 'इस कोड की समय-सीमा ख़त्म हो गई है। नया कोड माँगें।';

  @override
  String get obCodeMissing => 'इस नंबर के लिए कोई कोड इंतज़ार में नहीं है। नया कोड माँगें।';

  @override
  String get obProfileBody =>
      'साथी योजनाओं में आपका नाम और अस्पताल के ख़र्च की तुलना के लिए आपका शहर इस्तेमाल करता है।';

  @override
  String get obLinkTitle => 'अपने खाते सुरक्षित रूप से जोड़ें';

  @override
  String get obLinkBody =>
      'साथी भारत के अकाउंट एग्रीगेटर नेटवर्क का इस्तेमाल करता है, ताकि जल्दी चेता सके और सही योजना बना सके।';

  @override
  String get obLink1Title => 'हर साझा करने को आप मंज़ूर करते हैं';

  @override
  String get obLink1Body => 'अकाउंट एग्रीगेटर की अपनी स्क्रीन पर';

  @override
  String get obLink2Title => 'हम आपके पासवर्ड कभी नहीं देखते';

  @override
  String get obLink2Body => 'सिर्फ़ वही डेटा जो आप चुनें, उसी कारण से जो आप चुनें';

  @override
  String get obLink3Title => 'कभी भी साझा करना बंद करें';

  @override
  String get obLink3Body => 'सेटिंग्स में हर खाते के लिए एक स्विच';

  @override
  String get obLinkAction => 'खाते जोड़ें';

  @override
  String get obLinkSosNote => 'यह छोड़ने पर भी मनी SOS काम करता है।';

  @override
  String get obLinkNotDone => 'आपके खाते अभी जुड़े नहीं हैं। फिर से कोशिश करें, या छोड़ें और बाद में जोड़ें।';

  @override
  String obAllSetTitle(String name) {
    return 'सब तैयार है, $name';
  }

  @override
  String get obAllSetLinked => 'साथी अब नज़र रख रहा है। आपका रेडीनेस स्कोर तैयार है।';

  @override
  String get obAllSetSkipped =>
      'ज़रूरत पड़ने पर मनी SOS तैयार है। जल्दी चेतावनी और अपना स्कोर पाने के लिए बाद में खाते जोड़ें।';

  @override
  String obScoreOf(int score) {
    return '100 में से $score';
  }

  @override
  String obTopFix(String fix) {
    return 'सबसे ज़रूरी सुधार: $fix';
  }

  @override
  String get obScoreLater => 'अपना रेडीनेस स्कोर देखने के लिए खाते जोड़ें';

  @override
  String get obFingerprint => 'मंज़ूरी के लिए फ़िंगरप्रिंट लॉक चालू करें';

  @override
  String get obGoHome => 'होम पर जाएँ';

  @override
  String get chatTitle => 'Saathi';

  @override
  String get chatEmptyTitle => 'नमस्ते, मैं Saathi हूँ';

  @override
  String get chatEmptyBody =>
      'अपनी कोई भी पैसों की चिंता अपने शब्दों में बताइए: अस्पताल का बिल, धोखाधड़ी, देर से आई सैलरी या कोई बड़ी खरीद। हर आँकड़ा कहाँ से आया, यह भी मैं दिखाऊँगा।';

  @override
  String get chatStarterCar => 'मुझे कार खरीदनी है';

  @override
  String get chatStarterSalary => 'मेरी सैलरी लेट है';

  @override
  String get chatStarterHospital => 'अस्पताल में इमरजेंसी है';

  @override
  String get chatStarterScam => 'मेरे साथ धोखा हुआ';

  @override
  String get chatHint => 'अपनी पैसों की चिंता लिखिए…';

  @override
  String get chatSend => 'भेजें';

  @override
  String get chatMicStart => 'बोलकर बताइए';

  @override
  String get chatMicStop => 'रिकॉर्डिंग रोकें';

  @override
  String get chatTranscriptCheck => 'देख लीजिए कि आपने यही कहा था, फिर भेजिए।';

  @override
  String get chatTyping => 'Saathi लिख रहा है…';

  @override
  String chatYouSaid(String text) {
    return 'आपने कहा: $text';
  }

  @override
  String chatSaathiSaid(String text) {
    return 'Saathi ने कहा: $text';
  }

  @override
  String get chatNotSent => 'संदेश नहीं गया।';

  @override
  String get chatHistory => 'आपकी बातचीत';

  @override
  String get chatNoConversations => 'अभी कोई बातचीत नहीं है।';

  @override
  String get chatNewConversation => 'नई बातचीत';

  @override
  String chatUpdated(String date) {
    return '$date को अपडेट हुई';
  }

  @override
  String chatOptionsFor(String title) {
    return '$title के विकल्प';
  }

  @override
  String get chatRename => 'नाम बदलें';

  @override
  String get chatRenameTitle => 'बातचीत का नाम बदलें';

  @override
  String get chatSave => 'सेव करें';

  @override
  String get chatDelete => 'हटाएँ';

  @override
  String get chatDeleteConfirm => 'यह बातचीत हटाएँ? इसे वापस नहीं लाया जा सकेगा।';

  @override
  String get chatCashflowTitle => 'आपका कैश फ़्लो';

  @override
  String chatBalanceOn(String date) {
    return '$date को बैलेंस';
  }

  @override
  String chatLowestOn(String date) {
    return 'सबसे कम अनुमान, $date';
  }

  @override
  String chatNextEmiOn(String date) {
    return 'अगली EMI, $date';
  }

  @override
  String chatShortfallOn(String date) {
    return 'इतनी कमी, $date';
  }

  @override
  String chatBalanceTrend(int days) {
    return 'अगले $days दिनों में अनुमानित बैलेंस';
  }

  @override
  String get goalsTitle => 'लक्ष्य';

  @override
  String get goalsAdd => 'लक्ष्य जोड़ें';

  @override
  String get goalsEmptyTitle => 'अभी कोई लक्ष्य नहीं';

  @override
  String get goalsEmptyBody =>
      'कार, घर या बुरे वक़्त के लिए बचत कर रहे हैं? लक्ष्य जोड़िए, Saathi बताएगा कि हर महीने कितना अलग रखना है।';

  @override
  String get goalsAskHint =>
      'या Saathi को अपने शब्दों में बताइए, जैसे “मुझे दिसंबर 2028 तक कार के लिए 10 लाख बचाने हैं”।';

  @override
  String get goalsAskSaathi => 'Saathi से पूछें';

  @override
  String goalsCompletedSection(int count) {
    return 'पूरे हुए ($count)';
  }

  @override
  String get goalsAllComplete => 'आपके सारे लक्ष्य पूरे हो गए। जब चाहें, नया लक्ष्य जोड़ें।';

  @override
  String get goalsStatusActive => 'चालू';

  @override
  String get goalsStatusPaused => 'रुका हुआ';

  @override
  String get goalsStatusCompleted => 'पूरा हुआ';

  @override
  String goalsSavedOf(String saved, String target) {
    return '$target में से $saved जमा';
  }

  @override
  String goalsProgress(int percent) {
    return '$percent% जमा';
  }

  @override
  String get goalsRemaining => 'अभी जमा करना बाकी';

  @override
  String get goalsRequiredMonthly => 'हर महीने ज़रूरी';

  @override
  String get goalsTargetMonth => 'लक्ष्य का महीना';

  @override
  String get goalsExpected => 'कब तक पूरा होगा';

  @override
  String get goalsOnTrack => 'आप लक्ष्य के महीने तक पहुँचने की राह पर हैं';

  @override
  String get goalsOffTrack => 'अभी की मासिक बचत से लक्ष्य समय पर पूरा नहीं होगा';

  @override
  String goalsOptionsFor(String name) {
    return '$name के विकल्प';
  }

  @override
  String get goalsEdit => 'बदलें';

  @override
  String get goalsPause => 'रोकें';

  @override
  String get goalsResume => 'फिर से शुरू करें';

  @override
  String get goalsComplete => 'पूरा हुआ मानें';

  @override
  String get goalsReopen => 'फिर से खोलें';

  @override
  String get goalsDelete => 'हटाएँ';

  @override
  String goalsDeleteConfirm(String name) {
    return 'लक्ष्य “$name” हटाएँ? इसे वापस नहीं लाया जा सकेगा।';
  }

  @override
  String get goalsNewTitle => 'नया लक्ष्य';

  @override
  String get goalsEditTitle => 'लक्ष्य बदलें';

  @override
  String get goalsName => 'लक्ष्य का नाम';

  @override
  String get goalsType => 'किस लिए';

  @override
  String get goalsTargetAmount => 'कुल रकम (₹)';

  @override
  String get goalsCurrentSavings => 'अब तक जमा (₹)';

  @override
  String get goalsMonthlyContribution => 'हर महीने की बचत (₹, ज़रूरी नहीं)';

  @override
  String get goalsTargetMonthOptional => 'लक्ष्य का महीना (ज़रूरी नहीं)';

  @override
  String get goalsNoTargetMonth => 'तय नहीं';

  @override
  String get goalsClearMonth => 'लक्ष्य का महीना हटाएँ';

  @override
  String get goalsPickMonth => 'लक्ष्य का महीना चुनें';

  @override
  String get goalsPreviousYear => 'पिछला साल';

  @override
  String get goalsNextYear => 'अगला साल';

  @override
  String get goalsPriority => 'प्राथमिकता';

  @override
  String get goalsPriorityHigh => 'ज़्यादा';

  @override
  String get goalsPriorityMedium => 'मध्यम';

  @override
  String get goalsPriorityLow => 'कम';

  @override
  String get goalsTypeEmergencyFund => 'इमरजेंसी फ़ंड';

  @override
  String get goalsTypeHome => 'घर';

  @override
  String get goalsTypeVehicle => 'गाड़ी';

  @override
  String get goalsTypeEducation => 'पढ़ाई';

  @override
  String get goalsTypeWedding => 'शादी';

  @override
  String get goalsTypeTravel => 'घूमना-फिरना';

  @override
  String get goalsTypeRetirement => 'रिटायरमेंट';

  @override
  String get goalsTypeDebtRepayment => 'कर्ज़ चुकाना';

  @override
  String get goalsTypeCustom => 'कुछ और';

  @override
  String get goalsFieldRequired => 'यह भरना ज़रूरी है';

  @override
  String get goalsChooseType => 'कोई एक चुनें';

  @override
  String get goalsAmountFormat => 'रकम अंकों में लिखें, जैसे 150000';

  @override
  String get goalsSave => 'लक्ष्य सेव करें';

  @override
  String get goalsSavedTitle => 'लक्ष्य सेव हो गया';

  @override
  String get goalsSavedBody => 'Saathi ने ये आँकड़े आपकी दी हुई जानकारी से निकाले हैं।';

  @override
  String get goalsDone => 'ठीक है';

  @override
  String get goalsDraftTitle => 'बचत का लक्ष्य';

  @override
  String get goalsTarget => 'कुल रकम';

  @override
  String get goalsSavedSoFar => 'अब तक जमा';

  @override
  String get goalsHomeTitle => 'आपके लक्ष्य';

  @override
  String get goalsHomeEmpty =>
      'किसी चीज़ के लिए बचत कर रहे हैं? लक्ष्य तय कीजिए, Saathi बताएगा कि हर महीने कितना अलग रखना है।';

  @override
  String get goalsSetGoal => 'लक्ष्य तय करें';

  @override
  String goalsNeededEachMonth(String amount) {
    return 'हर महीने ज़रूरी: $amount';
  }

  @override
  String get goalsYes => 'हाँ';

  @override
  String get goalsNo => 'नहीं';

  @override
  String get loansTitle => 'लोन की तुलना';

  @override
  String get loansMoreSubtitle => 'हर लोन की ज़्यादा से ज़्यादा लागत के हिसाब से क्रम';

  @override
  String get loansIntro => 'देखिए हर लेंडर आपसे कितना ले सकता है, एक साथ। आवेदन आप लेंडर की अपनी वेबसाइट पर करते हैं।';

  @override
  String get loansCategory => 'लोन का प्रकार';

  @override
  String get loansCategoryPersonal => 'पर्सनल';

  @override
  String get loansCategoryCar => 'कार';

  @override
  String get loansCategoryTwoWheeler => 'दोपहिया';

  @override
  String get loansCategoryHome => 'घर';

  @override
  String get loansAmount => 'लोन की रकम (₹)';

  @override
  String get loansTenure => 'लोन की अवधि';

  @override
  String loansTenureUsual(int months) {
    return 'खाली छोड़ें तो सामान्य अवधि: $months महीने';
  }

  @override
  String get loansTenureDefault => 'खाली छोड़ें तो सामान्य अवधि';

  @override
  String get loansMonths => 'महीने';

  @override
  String get loansYears => 'साल';

  @override
  String loansTenureRange(int min, int max) {
    return '$min से $max महीने के बीच चुनें';
  }

  @override
  String get loansWholeNumber => 'पूरी संख्या लिखें, जैसे 5';

  @override
  String get loansFieldRequired => 'यह भरना ज़रूरी है';

  @override
  String get loansAmountFormat => 'रकम अंकों में लिखें, जैसे 500000';

  @override
  String get loansCompare => 'तुलना करें';

  @override
  String loansResultsFor(String amount, int months) {
    return '$amount, $months महीनों के लिए';
  }

  @override
  String get loansRankingNote =>
      'क्रम इस पर है कि हर लोन आपको कुल मिलाकर ज़्यादा से ज़्यादा कितने का पड़ सकता है (ब्याज और फ़ीस), सबसे कम विज्ञापित दर पर नहीं। FinSaathi लेंडरों से कुछ नहीं कमाता।';

  @override
  String get loansWhyOrder => 'यह क्रम क्यों';

  @override
  String get loansRate => 'ब्याज दर';

  @override
  String loansRateRange(String min, String max) {
    return '$min% से $max% सालाना';
  }

  @override
  String loansRateFrom(String min) {
    return '$min% सालाना से शुरू';
  }

  @override
  String get loansEmi => 'हर महीने की EMI';

  @override
  String get loansTotalCost => 'कुल लागत (ब्याज + फ़ीस)';

  @override
  String get loansFees => 'प्रोसेसिंग फ़ीस';

  @override
  String loansFeeWithGst(String fee) {
    return '$fee, GST सहित';
  }

  @override
  String get loansAprMax => 'APR, ज़्यादा से ज़्यादा';

  @override
  String get loansNotPublished => 'प्रकाशित नहीं';

  @override
  String loansMoneyRange(String min, String max) {
    return '$min से $max';
  }

  @override
  String loansMoneyFrom(String min) {
    return '$min से शुरू; सबसे ज़्यादा प्रकाशित नहीं';
  }

  @override
  String loansChecked(String date) {
    return '$date को जाँचा';
  }

  @override
  String get loansVisitLender => 'लेंडर की साइट खोलें';

  @override
  String get loansOpenFailed => 'लेंडर का पेज नहीं खुल सका।';

  @override
  String loansIneligibleSection(int count) {
    return 'यह रकम या अवधि नहीं देते ($count)';
  }

  @override
  String get loansNoQuotes => 'हमारी सूची में कोई लेंडर यह लोन नहीं देता।';

  @override
  String loansAlsoFrom(String pages) {
    return 'यहाँ भी पढ़ा: $pages';
  }

  @override
  String get loansCompareAll => 'सभी लेंडरों की तुलना करें';

  @override
  String get loansTopLenders => 'इस लोन के लिए लेंडर';

  @override
  String get affordTitle => 'क्या मैं इसे ले सकता हूँ?';

  @override
  String get affordMoreSubtitle => 'आपके अपने आँकड़ों से फ़ैसला और विकल्प';

  @override
  String get affordIntro => 'Saathi को बताइए आप क्या खरीदना चाहते हैं। वह आपके पैसों की जाँच करके विकल्प दिखाएगा।';

  @override
  String get affordItem => 'आप क्या खरीद रहे हैं?';

  @override
  String get affordItemHint => 'जैसे कार, फ़ोन, घर';

  @override
  String get affordPrice => 'कीमत (₹)';

  @override
  String get affordDownPayment => 'आप कितना डाउन पेमेंट सोच रहे हैं (₹, वैकल्पिक)';

  @override
  String get affordMoneyTitle => 'आपका हर महीने का पैसा';

  @override
  String get affordMoneyBody => 'Saathi को आपकी मासिक आय और खर्च चाहिए। अंदाज़न आँकड़े भी चलेंगे।';

  @override
  String get affordIncome => 'मासिक आय (₹)';

  @override
  String get affordExpenses => 'मासिक खर्च, EMI छोड़कर (₹)';

  @override
  String get affordEmis => 'हर महीने पहले से भरी जा रही EMI (₹, वैकल्पिक)';

  @override
  String get affordSavings => 'इस्तेमाल लायक बचत (₹, वैकल्पिक)';

  @override
  String get affordCheck => 'जाँचें';

  @override
  String get affordNeedsTitle => 'Saathi को कुछ आँकड़े चाहिए';

  @override
  String get affordNeedsBody => 'नीचे अपनी मासिक आय और खर्च भरें, या अपने बैंक का डेटा इस्तेमाल करें।';

  @override
  String get affordVerdictYes => 'हाँ, आप इसे ले सकते हैं';

  @override
  String get affordVerdictPlan => 'हाँ, एक योजना के साथ';

  @override
  String get affordVerdictNotNow => 'अभी नहीं';

  @override
  String get affordWhyYes => 'आप नकद दे सकते हैं और फिर भी आपकी इमरजेंसी बचत बनी रहेगी।';

  @override
  String affordWhyWait(int months) {
    return 'पहले $months महीने बचत करें, फिर इमरजेंसी बचत छुए बिना खरीदें।';
  }

  @override
  String get affordWhyLoan => 'लेंडर की सबसे ऊँची प्रकाशित दर पर भी लोन आपके बजट में आता है।';

  @override
  String get affordWhyNotNow =>
      'अभी कोई भी विकल्प सुरक्षा जाँच में पास नहीं होता। हर महीने थोड़ा पैसा बचाना मदद करेगा।';

  @override
  String get affordRecommended => 'Saathi का सुझाव';

  @override
  String get affordScenarios => 'सभी विकल्प';

  @override
  String get affordScenarioCash => 'नकद में भुगतान';

  @override
  String get affordScenarioWait => 'पहले बचत करें';

  @override
  String affordScenarioLoanDown(String percent) {
    return '$percent% डाउन पेमेंट के साथ लोन';
  }

  @override
  String get affordScenarioLoanNoDown => 'बिना डाउन पेमेंट के लोन';

  @override
  String get affordScenarioLoanYourDown => 'आपके डाउन पेमेंट के साथ लोन';

  @override
  String get affordScenarioLoanMinDown => 'सबसे कम मंज़ूर डाउन पेमेंट के साथ लोन';

  @override
  String get affordScenarioLoan => 'पर्सनल लोन';

  @override
  String get affordStatusComfortable => 'आराम से';

  @override
  String get affordStatusManageable => 'संभाल सकते हैं';

  @override
  String get affordStatusHighStress => 'बहुत दबाव';

  @override
  String get affordStatusNotPossible => 'मुमकिन नहीं';

  @override
  String get affordPaidFromSavings => 'बचत से भुगतान';

  @override
  String get affordSavingsAfter => 'बाद में बची बचत';

  @override
  String get affordDownPaymentLine => 'डाउन पेमेंट';

  @override
  String get affordLoanAmount => 'लोन की रकम';

  @override
  String get affordEmiToIncome => 'आय में सभी EMI का हिस्सा';

  @override
  String get affordWaitMonths => 'बचत के महीने';

  @override
  String get affordMonthlySaving => 'हर महीने बचत';

  @override
  String get affordLender => 'गणना में लिया गया लेंडर';

  @override
  String get affordReasonNeedsBuffer => 'इससे आपकी इमरजेंसी बचत खर्च होगी।';

  @override
  String get affordReasonShortOfSavings => 'यह आपकी बचत से ज़्यादा है।';

  @override
  String get affordReasonDownPaymentAboveSpare => 'डाउन पेमेंट से आपकी इमरजेंसी बचत कम हो जाएगी।';

  @override
  String get affordReasonFailsEmiCheck => 'सबसे ऊँची प्रकाशित दर पर EMI आपकी आय के हिसाब से बहुत ज़्यादा है।';

  @override
  String get affordReasonNoLender => 'हमारी सूची में कोई लेंडर यह लोन नहीं देता।';

  @override
  String get affordReasonNoFreeCash => 'हर महीने बचाने के लिए कुछ नहीं बचता।';

  @override
  String get affordReasonLongWait => 'बचत करने में बहुत समय लगेगा।';

  @override
  String get affordReasonWaitTooLong => 'हर महीने अभी जितना पैसा बचता है, उससे बचत करने में बहुत ज़्यादा समय लगेगा।';

  @override
  String affordReasonWaitTooLongYears(int years) {
    return 'हर महीने अभी जितना पैसा बचता है, उससे बचत करने में $years साल से ज़्यादा लगेंगे।';
  }

  @override
  String affordReasonWaitTooLongMonths(int months) {
    return 'हर महीने अभी जितना पैसा बचता है, उससे बचत करने में $months महीने से ज़्यादा लगेंगे।';
  }

  @override
  String affordGoalDelayed(String goal, int months) {
    return 'इससे $goal में $months महीने की देरी होगी।';
  }

  @override
  String affordGoalDelayedUntil(String goal, int months, String date) {
    return 'इससे $goal में $months महीने की देरी होगी, $date तक।';
  }

  @override
  String affordGoalOk(String goal) {
    return 'आपका लक्ष्य $goal समय पर रहेगा।';
  }

  @override
  String get affordSourceAccounts => 'आपके जुड़े हुए खातों से';

  @override
  String get affordSourceEntered => 'आपने जो भरा उससे';

  @override
  String get affordSourceMixed => 'आपके जुड़े खातों और आपके भरे आँकड़ों से';

  @override
  String get affordUseBankTitle => 'इसकी जगह मेरे बैंक का डेटा इस्तेमाल करें';

  @override
  String get affordUseBankBody =>
      'इस जाँच के लिए अपने बैंक खाते को एक बार पढ़ने की अनुमति दें, ताकि आपको टाइप न करना पड़े। 30 दिन बाद डिलीट हो जाता है।';

  @override
  String get voiceListen => 'सुनें';

  @override
  String get voiceStop => 'रोकें';

  @override
  String get voiceConsentTitle => 'Sarvam AI के साथ आवाज़ इस्तेमाल करें?';

  @override
  String get voiceConsentBody =>
      'आपकी बात को लिखे हुए शब्दों में बदलने और साथी के जवाब पढ़कर सुनाने के लिए, साथी आपकी रिकॉर्डिंग या टेक्स्ट को प्रोसेस करने के लिए Sarvam AI (एक भारतीय स्पीच सेवा) को भेजता है। साथी ऑडियो सेव नहीं करता। आप इसे सेटिंग्स में बंद कर सकते हैं।';

  @override
  String get voiceConsentAllow => 'अनुमति दें';

  @override
  String get voiceConsentDecline => 'अभी नहीं';

  @override
  String get voiceConsentDeclined => 'आवाज़ बंद है। आप लिख सकते हैं।';

  @override
  String get liveVoiceStart => 'साथी से बात करें';

  @override
  String get liveVoiceEnd => 'आवाज़ बंद करें';

  @override
  String get liveVoiceClose => 'बंद करें';

  @override
  String get liveVoiceConnecting => 'जोड़ रहे हैं…';

  @override
  String get liveVoiceListening => 'सुन रहे हैं। जब तैयार हों, बोलिए।';

  @override
  String get liveVoiceSpeaking => 'साथी बोल रहा है। बीच में बोलकर रोक सकते हैं।';

  @override
  String get liveVoicePushToTalk => 'दबाकर बोलें (शोर वाली जगह के लिए)';

  @override
  String get liveVoicePushToTalkNote => 'बदलने पर आवाज़ वाली नई बातचीत शुरू होगी।';

  @override
  String get liveVoiceHold => 'दबाए रखें और बोलें';

  @override
  String get liveVoiceHolding => 'सुन रहे हैं… बोलकर छोड़ दें।';

  @override
  String get liveVoiceYou => 'आप';

  @override
  String get liveVoiceSaathi => 'साथी';

  @override
  String get liveVoiceUseWords => 'जो मैंने कहा, वही लें';

  @override
  String liveVoiceLatency(String seconds) {
    return 'आपके रुकने के $seconds सेकंड बाद जवाब शुरू हुआ';
  }

  @override
  String get liveVoiceEnded => 'आवाज़ वाली बातचीत खत्म हुई।';

  @override
  String get liveVoiceUnavailable => 'लाइव आवाज़ अभी उपलब्ध नहीं है। आप लिख सकते हैं।';

  @override
  String get liveVoiceSignIn => 'आवाज़ इस्तेमाल करने के लिए फिर से साइन इन करें।';

  @override
  String get liveVoiceDropped => 'आवाज़ का कनेक्शन टूट गया। फिर कोशिश करें या लिखें।';

  @override
  String get liveVoiceFailed => 'किसी समस्या से आवाज़ बंद हो गई। फिर कोशिश करें या लिखें।';

  @override
  String get liveVoiceConsentTitle => 'Google Gemini के साथ साथी से लाइव बात करें?';

  @override
  String get liveVoiceConsentBody =>
      'लाइव बातचीत के लिए साथी आपकी आवाज़ Google Cloud पर Google की Gemini सेवा को भेजता है, जो इसे भारत के बाहर भी प्रोसेस कर सकती है, और उसके बोले गए जवाब सुनाता है। बातचीत खत्म होने के बाद साथी ऑडियो या लिखित बातचीत नहीं रखता। आप इसे सेटिंग्स में बंद कर सकते हैं।';

  @override
  String get liveVoiceConsentAllow => 'अनुमति दें';

  @override
  String get liveVoiceConsentDecline => 'अभी नहीं';

  @override
  String get liveVoiceConsentDeclined => 'लाइव आवाज़ बंद है। आप लिख सकते हैं।';

  @override
  String get liveVoiceSettingTitle => 'Google Gemini के साथ लाइव आवाज़';

  @override
  String get liveVoiceSettingBody => 'लाइव बातचीत के लिए साथी आपकी आवाज़ Google Gemini को भेज सकता है';

  @override
  String get voiceSettingTitle => 'Sarvam AI के साथ आवाज़';

  @override
  String get voiceSettingBody =>
      'रिकॉर्डिंग और पढ़कर सुनाया जाने वाला टेक्स्ट प्रोसेस होने के लिए Sarvam AI को जाता है; साथी ऑडियो सेव नहीं करता';

  @override
  String get insightsTitle => 'जानकारी';

  @override
  String get insightsMoreSubtitle => 'खर्च, नेट वर्थ, क्रेडिट हेल्थ और अगर-तो';

  @override
  String get insightsTabSpending => 'खर्च';

  @override
  String get insightsTabNetWorth => 'नेट वर्थ';

  @override
  String get insightsTabCredit => 'क्रेडिट';

  @override
  String get insightsTabWhatIf => 'अगर-तो';

  @override
  String get insightsIncome => 'आमदनी';

  @override
  String get insightsSpent => 'खर्च किया';

  @override
  String get insightsInvested => 'निवेश किया';

  @override
  String get insightsSaved => 'बचत';

  @override
  String insightsChangeFrom(String month) {
    return '$month से खर्च में बदलाव';
  }

  @override
  String get insightsCategories => 'पैसा कहाँ गया';

  @override
  String get insightsTips => 'ध्यान देने लायक';

  @override
  String get insightsHealth => 'आर्थिक सेहत';

  @override
  String insightsOutOf(String value, String max) {
    return '$max में से $value';
  }

  @override
  String get insightsNeedsConsent => 'इसके लिए साथी को आपका बैंक डेटा पढ़ने की सहमति चाहिए।';

  @override
  String get insightsGiveConsent => 'सहमति दें';

  @override
  String get insightsAssets => 'आपके पास क्या है';

  @override
  String get insightsLiabilities => 'आप पर कितना बकाया है';

  @override
  String get insightsNetWorth => 'नेट वर्थ';

  @override
  String get insightsLiquid => 'बैंक खाते और एफडी';

  @override
  String get insightsAllocation => 'पैसा कैसे बँटा है';

  @override
  String get insightsLiabilitiesPrompt =>
      'साथी को अभी आपके लोन और कार्ड बकाया की जानकारी नहीं है। नेट वर्थ देखने के लिए अपनी क्रेडिट रिपोर्ट की अनुमति दें।';

  @override
  String get insightsOpenCredit => 'क्रेडिट हेल्थ सेट करें';

  @override
  String get insightsCreditEstimate => 'साथी का अनुमान, ब्यूरो स्कोर नहीं';

  @override
  String get insightsCreditConsentBody =>
      'साथी को आपकी क्रेडिट रिपोर्ट लाने दें ताकि वह आपकी क्रेडिट हेल्थ का अनुमान लगा सके और बता सके कि उसे क्या बदलेगा। सहमति वापस लेने पर रिपोर्ट मिटा दी जाती है।';

  @override
  String get insightsCreditGrant => 'क्रेडिट रिपोर्ट की अनुमति दें';

  @override
  String get insightsCreditGrantConfirm => 'साथी ब्यूरो से आपकी क्रेडिट रिपोर्ट लाएगा। आगे बढ़ें?';

  @override
  String get insightsCreditRevoke => 'सहमति वापस लें';

  @override
  String get insightsCreditRevokeConfirm => 'सहमति वापस लें? साथी आपकी क्रेडिट रिपोर्ट मिटा देगा।';

  @override
  String insightsCreditScale(String min, String max) {
    return '$min से $max के पैमाने पर';
  }

  @override
  String get insightsCreditFactors => 'अनुमान किन बातों से बनता है';

  @override
  String get insightsCreditTry => 'इसे क्या बदलेगा';

  @override
  String insightsCreditAfter(String after, String change) {
    return 'बाद में अनुमान: $after ($change)';
  }

  @override
  String insightsWhatIfDelay(int days) {
    return 'सैलरी $days दिन देर से';
  }

  @override
  String get insightsWhatIfSkip => 'ये भुगतान छोड़ें';

  @override
  String get insightsWhatIfShortfall => 'कमी';

  @override
  String get insightsWhatIfNoShortfall => 'कोई कमी नहीं: आपका बैलेंस न्यूनतम सीमा से ऊपर रहेगा।';

  @override
  String insightsWhatIfLowest(String date) {
    return 'सबसे कम बैलेंस, $date';
  }

  @override
  String get insightsWhatIfPayday => 'सैलरी की उम्मीद';

  @override
  String get insightsWhatIfWithout => 'अगर-तो के बिना कमी';

  @override
  String get insightsWhatIfFixes => 'पूरा करने के तरीके';

  @override
  String get insightsWhatIfCheapest => 'सबसे सस्ता प्लान';

  @override
  String get insightsCost => 'लागत';

  @override
  String get insightsCostUnknown => 'लागत पता नहीं';

  @override
  String get coachStatementsTitle => 'स्टेटमेंट';

  @override
  String get coachStatementsMoreSubtitle => 'बैंक स्टेटमेंट (PDF या CSV) अपलोड करें';

  @override
  String get coachStatementsIntro =>
      'अपना बैंक स्टेटमेंट PDF या CSV फ़ाइल के रूप में जोड़ें। FinSaathi आपके लेन-देन पढ़ता है, जो पहले से हैं उन्हें छोड़ देता है और उन्हें श्रेणियों में बाँटता है।';

  @override
  String get coachStatementsConsent =>
      'मैं अपना ही स्टेटमेंट अपलोड कर रहा/रही हूँ; FinSaathi इसे एन्क्रिप्ट करके रखता है और इम्पोर्ट हटाने पर इसे मिटा देता है';

  @override
  String get coachStatementsPick => 'PDF या CSV फ़ाइल चुनें';

  @override
  String coachStatementsUploading(String percent) {
    return 'अपलोड हो रहा है $percent%';
  }

  @override
  String get coachStatementsTooBig => 'फ़ाइल बहुत बड़ी है। बैंक से कम अवधि का स्टेटमेंट डाउनलोड करके फिर कोशिश करें।';

  @override
  String get coachStatementsWrongType =>
      'FinSaathi PDF और CSV स्टेटमेंट पढ़ सकता है। बैंक से स्टेटमेंट PDF या CSV में डाउनलोड करके फिर कोशिश करें।';

  @override
  String get coachStatementsSummaryTitle => 'स्टेटमेंट जुड़ गया';

  @override
  String coachStatementsPeriod(String from, String to) {
    return '$from से $to';
  }

  @override
  String get coachImportRowsRead => 'पढ़े गए लेन-देन';

  @override
  String get coachImportRowsAdded => 'जोड़े गए';

  @override
  String get coachImportRowsDuplicate => 'दोहराए गए, छोड़े गए';

  @override
  String get coachImportRowsUnreadable => 'जो पंक्तियाँ पढ़ी नहीं जा सकीं';

  @override
  String coachImportUnreadableRow(String row, String reason) {
    return 'पंक्ति $row: $reason';
  }

  @override
  String get coachImportsTitle => 'आपके स्टेटमेंट';

  @override
  String get coachImportsEmpty => 'अभी कोई स्टेटमेंट नहीं।';

  @override
  String coachImportCounts(String added, String duplicates, String unreadable) {
    return '$added जोड़े · $duplicates दोहराए · $unreadable पढ़े नहीं गए';
  }

  @override
  String get coachImportDelete => 'स्टेटमेंट हटाएँ';

  @override
  String get coachImportDeleteConfirm => 'यह स्टेटमेंट हटाएँ? FinSaathi फ़ाइल और उससे पढ़ा गया हर लेन-देन मिटा देगा।';

  @override
  String coachImportDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'स्टेटमेंट हटाया गया। $count लेन-देन हटाए गए।',
      one: 'स्टेटमेंट हटाया गया। 1 लेन-देन हटाया गया।',
    );
    return '$_temp0';
  }

  @override
  String get coachViewTransactions => 'लेन-देन देखें';

  @override
  String get coachTransactionsTitle => 'लेन-देन';

  @override
  String get coachTransactionsMoreSubtitle => 'आपके लेन-देन और उनकी श्रेणियाँ';

  @override
  String get coachTransactionsAllMonths => 'सभी महीने';

  @override
  String get coachTransactionsAllCategories => 'सभी श्रेणियाँ';

  @override
  String get coachTransactionsMonth => 'महीना';

  @override
  String get coachTransactionsCategory => 'श्रेणी';

  @override
  String get coachTransactionsSearch => 'खोजें';

  @override
  String get coachTransactionsEmpty => 'कोई लेन-देन नहीं मिला। यहाँ लेन-देन देखने के लिए स्टेटमेंट जोड़ें।';

  @override
  String get coachTransactionsLoadMore => 'और दिखाएँ';

  @override
  String get coachTransactionsLearned => 'सीखा हुआ';

  @override
  String get coachTransactionsYouSet => 'आपने चुना';

  @override
  String get coachFixTitle => 'श्रेणी बदलें';

  @override
  String get coachFixApplyThis => 'सिर्फ़ यह वाला';

  @override
  String get coachFixApplySimilar => 'ऐसे सभी';

  @override
  String get coachFixApply => 'लागू करें';

  @override
  String coachFixPreviewTitle(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'पिछले $count लेन-देन पर लागू करें?',
      one: 'पिछले 1 लेन-देन पर लागू करें?',
    );
    return '$_temp0';
  }

  @override
  String coachFixPreviewBody(String match) {
    return '$match से मेल खाने वाले नए लेन-देन के लिए भी FinSaathi यह याद रखेगा।';
  }

  @override
  String get coachFixSamples => 'उदाहरण';

  @override
  String get coachFixDone => 'श्रेणी बदल दी गई';

  @override
  String coachFixDoneSimilar(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count और लेन-देन की श्रेणी बदली गई',
      one: '1 और लेन-देन की श्रेणी बदली गई',
    );
    return '$_temp0';
  }

  @override
  String get coachRulesTitle => 'सीखे गए नियम';

  @override
  String get coachRulesMoreSubtitle => 'आपके सुधारों से FinSaathi ने जो श्रेणियाँ सीखीं';

  @override
  String get coachRulesEmpty =>
      'अभी कोई सीखा हुआ नियम नहीं। किसी लेन-देन की श्रेणी बदलें और \'ऐसे सभी\' चुनें, FinSaathi सीख जाएगा।';

  @override
  String coachRuleHits(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count बार इस्तेमाल हुआ',
      one: '1 बार इस्तेमाल हुआ',
    );
    return '$_temp0';
  }

  @override
  String get coachRuleKindUpi => 'UPI आईडी';

  @override
  String get coachRuleKindCounterparty => 'पाने वाला';

  @override
  String get coachRuleKindNarration => 'विवरण में';

  @override
  String get coachRuleDelete => 'नियम हटाएँ';

  @override
  String coachRuleDeleteConfirm(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'इस नियम से हुए $count बदलाव वापस लें?',
      one: 'इस नियम से हुआ 1 बदलाव वापस लें?',
    );
    return '$_temp0';
  }

  @override
  String coachRuleDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'नियम हटाया गया। $count लेन-देन पहले जैसे हुए।',
      one: 'नियम हटाया गया। 1 लेन-देन पहले जैसा हुआ।',
    );
    return '$_temp0';
  }

  @override
  String get coachHomeAddStatement => 'स्टेटमेंट जोड़ें';

  @override
  String get coachPdfPasswordTitle => 'इस PDF पर पासवर्ड है';

  @override
  String get coachPdfPasswordBody =>
      'स्टेटमेंट का पासवर्ड लिखें (बैंक के ईमेल में लिखा होता है)। FinSaathi इसे सिर्फ़ यह फ़ाइल खोलने के लिए इस्तेमाल करता है और कभी सेव नहीं करता।';

  @override
  String get coachPdfPasswordWrong => 'इस पासवर्ड से फ़ाइल नहीं खुली। जाँचकर फिर कोशिश करें।';

  @override
  String get coachPdfPasswordLabel => 'PDF पासवर्ड';

  @override
  String get coachPdfPasswordOpen => 'फ़ाइल खोलें';

  @override
  String get coachImportNeedsReview => 'एक बार देख लें';

  @override
  String get coachImportNeedsReviewBody =>
      'FinSaathi ने जो पढ़ पाया वह जोड़ दिया, पर कुछ मेल नहीं खा रहा। इन जोड़ों पर भरोसा करने से पहले जाँच लें।';

  @override
  String get coachReviewBalanceMismatch =>
      'पढ़े गए लेन-देन स्टेटमेंट पर छपे क्लोज़िंग बैलेंस से मेल नहीं खाते। कुछ पंक्तियाँ छूट गई हो सकती हैं।';

  @override
  String get coachReviewGap => 'समझाने लायक अंतर';

  @override
  String get coachReviewScanned =>
      'यह PDF स्कैन की हुई लगती है, इसमें पढ़ने लायक टेक्स्ट नहीं है। बैंक की अपनी PDF या CSV डाउनलोड करें।';

  @override
  String get coachReviewRowsDropped => 'कुछ सुझाई गई पंक्तियाँ छोड़ दी गईं क्योंकि उनकी रकम फ़ाइल में नहीं है।';

  @override
  String get coachImportSmsName => 'बैंक SMS';

  @override
  String coachImportUnreadableSms(String row, String reason) {
    return 'SMS $row: $reason';
  }

  @override
  String get coachStatementsPasteSms => 'बैंक SMS चिपकाएँ';

  @override
  String get coachSmsTitle => 'बैंक SMS चिपकाएँ';

  @override
  String get coachSmsIntro =>
      'बैंक के लेन-देन वाले SMS कॉपी करके यहाँ चिपकाएँ, हर SMS अलग ब्लॉक में और बीच में एक खाली लाइन। आप SMS को FinSaathi पर शेयर भी कर सकते हैं।';

  @override
  String get coachSmsHint => 'SMS यहाँ चिपकाएँ';

  @override
  String coachSmsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count SMS',
      one: '1 SMS',
      zero: 'अभी कोई SMS नहीं',
    );
    return '$_temp0';
  }

  @override
  String coachSmsTooMany(int max) {
    return 'एक बार में ज़्यादा से ज़्यादा $max SMS।';
  }

  @override
  String get coachSmsConsent =>
      'ये मेरे अपने बैंक SMS हैं; FinSaathi सिर्फ़ लेन-देन पढ़ता है और इम्पोर्ट हटाने पर उन्हें मिटा देता है';

  @override
  String get coachSmsSubmit => 'ये SMS पढ़ें';

  @override
  String get coachSmsAutoNote =>
      'FinSaathi आपका SMS इनबॉक्स खुद नहीं पढ़ता। Android पर बैंक SMS अपने-आप पढ़ने के लिए Google Play की मंज़ूरी चाहिए, इसलिए अभी उन्हें चिपकाएँ या शेयर करें।';

  @override
  String get coachSmsSummaryTitle => 'SMS पढ़े गए';

  @override
  String get coachSmsSent => 'भेजे गए SMS';

  @override
  String get coachSmsIgnored => 'छोड़े गए (OTP, ऑफ़र, असफल)';

  @override
  String get coachSmsLeftOutNote => 'OTP, ऑफ़र और असफल भुगतान लेन-देन नहीं हैं, इसलिए छोड़ दिए जाते हैं।';

  @override
  String get coachSubsTitle => 'सब्सक्रिप्शन';

  @override
  String get coachSubsMoreSubtitle => 'हर महीने या साल आप किसके लिए भुगतान करते हैं';

  @override
  String get coachSubsMonthly => 'हर महीने';

  @override
  String get coachSubsYearly => 'हर साल';

  @override
  String get coachSubsCounted => 'गिने गए सब्सक्रिप्शन';

  @override
  String get coachSubsNote =>
      'FinSaathi आपके जुड़े खातों, स्टेटमेंट और SMS में सब्सक्रिप्शन ढूँढता है। आप इसे अब भी इस्तेमाल करते हैं या नहीं, यह वह नहीं जान सकता, इसलिए आपसे पूछता है।';

  @override
  String get coachSubsEmpty => 'अभी कोई सब्सक्रिप्शन नहीं मिला। स्टेटमेंट या बैंक SMS जोड़ें ताकि FinSaathi देख सके।';

  @override
  String coachSubsNext(String date) {
    return 'अगला भुगतान $date को अपेक्षित';
  }

  @override
  String coachSubsLastSeen(String date) {
    return 'आख़िरी भुगतान $date';
  }

  @override
  String coachSubsPriceChange(String from, String to) {
    return 'क़ीमत $from से बढ़कर $to हुई';
  }

  @override
  String coachSubsMissed(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count अपेक्षित भुगतान नहीं आए',
      one: '1 अपेक्षित भुगतान नहीं आया',
    );
    return '$_temp0';
  }

  @override
  String get coachSubsCheckIn => 'अब भी इस्तेमाल करते हैं? नीचे FinSaathi को बताएँ।';

  @override
  String get coachSubsSeenOnce => 'अभी तक एक बार दिखा';

  @override
  String get coachSubsDuplicatesTitle => 'शायद आप दो बार भुगतान कर रहे हैं';

  @override
  String coachSubsDuplicate(String merchants, String yearly) {
    return '$merchants: साथ में साल के $yearly। क्या सभी की ज़रूरत है?';
  }

  @override
  String coachSubsAmountCadence(String amount, String cadence) {
    return '$amount · $cadence';
  }

  @override
  String get coachSubsCadenceMonthly => 'हर महीने';

  @override
  String get coachSubsCadenceQuarterly => 'हर 3 महीने';

  @override
  String get coachSubsCadenceAnnual => 'हर साल';

  @override
  String get coachSubsStatusActive => 'चालू';

  @override
  String get coachSubsStatusNew => 'नया';

  @override
  String get coachSubsStatusPriceChanged => 'क़ीमत बढ़ी';

  @override
  String get coachSubsStatusMissed => 'भुगतान नहीं आया';

  @override
  String get coachSubsStatusStopped => 'बंद लगता है';

  @override
  String get coachSubsStatusUnused => 'इस्तेमाल नहीं';

  @override
  String get coachSubsStatusIgnored => 'अनदेखा';

  @override
  String get coachSubsUsing => 'इस्तेमाल करता हूँ';

  @override
  String get coachSubsNotUsing => 'इस्तेमाल नहीं';

  @override
  String get coachSubsIgnore => 'अनदेखा करें';

  @override
  String get coachSubsSavedUsing => 'धन्यवाद। FinSaathi बाद में फिर पूछेगा।';

  @override
  String get coachSubsSavedNotUsing => 'ठीक है। FinSaathi आपको इसे रद्द करने की याद दिलाएगा।';

  @override
  String get coachSubsSavedIgnore => 'ठीक है। FinSaathi इसके बारे में अलर्ट नहीं भेजेगा।';

  @override
  String coachSubsRules(String source, String date) {
    return 'सीमाएँ: $source, $date को जाँची गईं';
  }

  @override
  String get coachSubsOpen => 'सब्सक्रिप्शन देखें';

  @override
  String coachRules(String source, String date) {
    return 'नियम: $source, $date को जाँचे गए';
  }

  @override
  String get coachModelling => 'अनुमान है, सलाह नहीं';

  @override
  String get coachYouEntered => 'आपने डाला';

  @override
  String get coachInvalidAmount => 'संख्या डालें, जैसे 25000';

  @override
  String get coachProfileTitle => 'पैसों की प्रोफ़ाइल';

  @override
  String get coachProfileMoreSubtitle => 'आमदनी, तय खर्च, इमरजेंसी फ़ंड और लक्ष्य';

  @override
  String get coachProfileIntro =>
      'आपके खातों और स्टेटमेंट से FinSaathi आपके पैसों के बारे में क्या जानता है। जो ग़लत अंदाज़ा लगा हो, उसे ठीक करें।';

  @override
  String get coachProfileEdit => 'अपने आंकड़े बदलें';

  @override
  String get coachProfileIncome => 'आमदनी';

  @override
  String get coachProfileIncomeMonthly => 'महीने की आमदनी';

  @override
  String get coachProfileUnknown => 'अभी पता नहीं';

  @override
  String get coachProfileFixed => 'तय खर्च';

  @override
  String get coachProfileFixedTotal => 'हर महीने तय खर्च';

  @override
  String get coachProfileVariable => 'बदलता खर्च';

  @override
  String coachProfileVariableTotal(String months) {
    return 'महीने का औसत ($months महीने)';
  }

  @override
  String get coachProfileFreeCash => 'हर महीने बचता है';

  @override
  String get coachProfileEmergency => 'इमरजेंसी फ़ंड';

  @override
  String coachProfileEmergencyCover(String months, String target) {
    return '$target में से $months महीने का इंतज़ाम';
  }

  @override
  String get coachProfileLiquid => 'बैंक बैलेंस';

  @override
  String get coachProfileEssential => 'हर महीने ज़रूरी खर्च';

  @override
  String get coachProfileTarget => 'लक्ष्य';

  @override
  String get coachProfileGap => 'अभी जोड़ना बाकी';

  @override
  String get coachProfileDebts => 'कर्ज़';

  @override
  String get coachProfileEmis => 'हर महीने EMI';

  @override
  String get coachProfileEmiNoLender => 'एक लोन EMI';

  @override
  String get coachProfileOutstanding => 'कुल बकाया';

  @override
  String get coachProfileGoals => 'लक्ष्य';

  @override
  String coachProfileGoalTarget(String amount, String date) {
    return '$date तक $amount';
  }

  @override
  String get coachProfileGoalNeeded => 'हर महीने ज़रूरी';

  @override
  String get coachProfileGoalFinish => 'पूरा होने का अनुमान';

  @override
  String get coachProfileOnTrack => 'सही रास्ते पर';

  @override
  String get coachProfileBehind => 'पीछे';

  @override
  String get coachProfileBackOnTrack => 'फिर से सही रास्ते पर लाएँ';

  @override
  String get coachProfileNetWorth => 'नेट वर्थ';

  @override
  String get coachProfileNeedsTitle => 'प्रोफ़ाइल पूरी करने के लिए';

  @override
  String get coachProfileNeedAccountData =>
      'खर्च की सहमति दें या स्टेटमेंट अपलोड करें ताकि FinSaathi आपकी आमदनी और खर्च निकाल सके।';

  @override
  String get coachProfileNeedIncome => 'FinSaathi को अभी आपकी महीने की आमदनी नहीं पता। आप इसे डाल सकते हैं।';

  @override
  String get coachProfileNeedNetWorth => 'नेट वर्थ के लिए नेट-वर्थ सहमति चाहिए।';

  @override
  String get coachProfileNeedLiabilities => 'बकाया लोन आपकी क्रेडिट रिपोर्ट से आते हैं, जिसके लिए अलग सहमति चाहिए।';

  @override
  String get coachProfileNeedGoals => 'योजना बनाने के लिए तारीख़ वाला एक लक्ष्य जोड़ें।';

  @override
  String get coachProfileNeedThirtyDay => '30 दिन के अनुमान के लिए \'क्या होगा अगर\' सहमति चाहिए।';

  @override
  String get coachProfileGiveConsent => 'सहमति दें';

  @override
  String get coachProfileEnterIncome => 'आमदनी डालें';

  @override
  String get coachProfileAddGoal => 'लक्ष्य जोड़ें';

  @override
  String get coachProfileHistory => 'क्या बदला';

  @override
  String get coachProfileHistoryEmpty =>
      'अभी कोई बदलाव नहीं। FinSaathi हर महीने और हर बदलाव या अपलोड के बाद एक स्नैपशॉट लेता है।';

  @override
  String coachProfileSnapshot(String month, String reason) {
    return '$month · $reason';
  }

  @override
  String get coachProfileSnapshotMonthly => 'महीने का स्नैपशॉट';

  @override
  String get coachProfileSnapshotEdit => 'आपके बदलाव के बाद';

  @override
  String get coachProfileSnapshotImport => 'अपलोड के बाद';

  @override
  String coachProfileSnapshotFigures(String fixed, String variable) {
    return 'तय $fixed · बदलता $variable';
  }

  @override
  String get coachProfileEditTitle => 'आपके अपने आंकड़े';

  @override
  String get coachProfileEditBody =>
      'आपके आंकड़े FinSaathi के निकाले आंकड़ों की जगह लेंगे। निकाला गया आंकड़ा फिर से इस्तेमाल करने के लिए खाना ख़ाली छोड़ें।';

  @override
  String get coachProfileEditIncome => 'महीने की आमदनी (₹)';

  @override
  String get coachProfileEditRent => 'महीने का किराया (₹)';

  @override
  String get coachProfileEditTarget => 'इमरजेंसी फ़ंड लक्ष्य (महीने)';

  @override
  String coachProfileEditNow(String value) {
    return 'अभी इस्तेमाल: $value';
  }

  @override
  String get coachProfileSave => 'सेव करें';

  @override
  String get coachProfileSaved => 'सेव हो गया। आपकी प्रोफ़ाइल अपडेट हो गई।';

  @override
  String get coachBudgetTitle => 'बजट';

  @override
  String get coachBudgetMoreSubtitle => 'हर श्रेणी के लिए महीने की योजना';

  @override
  String get coachBudgetIntro =>
      'हर श्रेणी के लिए आपकी महीने की योजना। यह आपके 3 महीने के औसत से शुरू होती है; कोई भी रकम बदलें और सेव करें।';

  @override
  String coachBudgetAverage(String amount) {
    return '3 महीने का औसत: $amount';
  }

  @override
  String get coachBudgetUnplanned => 'अभी योजना में नहीं';

  @override
  String get coachBudgetAmountLabel => 'महीने की योजना (₹)';

  @override
  String get coachBudgetCheck => 'क्या योजना फ़िट बैठती है?';

  @override
  String get coachBudgetPlanTotal => 'योजना का कुल';

  @override
  String get coachBudgetGoals => 'लक्ष्यों के लिए';

  @override
  String get coachBudgetLeftOver => 'बचा हुआ';

  @override
  String get coachBudgetFits => 'आपकी योजना आपकी आमदनी में फ़िट बैठती है।';

  @override
  String coachBudgetOverIncome(String amount) {
    return 'तय खर्च के बाद आपकी आमदनी से आपकी योजना और लक्ष्य की बचत हर महीने $amount ज़्यादा है।';
  }

  @override
  String get coachBudgetTotalsNote => 'सेव करने पर FinSaathi ये कुल फिर से निकालता है।';

  @override
  String get coachBudgetSave => 'योजना सेव करें';

  @override
  String get coachBudgetSaved => 'योजना सेव हो गई।';

  @override
  String get coachPlanTitle => 'क्या होगा अगर…';

  @override
  String get coachPlanMoreSubtitle => 'बदलाव आज़माएँ और देखें आपके लक्ष्य कैसे खिसकते हैं';

  @override
  String get coachPlanIntro =>
      'बदलाव जोड़ें, फिर \'हिसाब देखें\' दबाएँ। FinSaathi आपके अपने डेटा से आंकड़े निकालता है।';

  @override
  String get coachPlanAdd => 'बदलाव जोड़ें';

  @override
  String get coachPlanTypeCategory => 'किसी श्रेणी में कटौती';

  @override
  String get coachPlanTypeFixed => 'तय खर्च में बदलाव';

  @override
  String get coachPlanTypeIncome => 'आमदनी में बदलाव';

  @override
  String get coachPlanTypeOneOff => 'एक बार का खर्च';

  @override
  String get coachPlanTypeContribution => 'लक्ष्य की बचत';

  @override
  String get coachPlanTypePause => 'सब्सक्रिप्शन रोकें';

  @override
  String get coachPlanCategory => 'श्रेणी';

  @override
  String coachPlanChangeBy(String pct) {
    return '$pct% बदलाव';
  }

  @override
  String get coachPlanAmount => 'रकम (₹)';

  @override
  String get coachPlanUp => 'बढ़ेगा';

  @override
  String get coachPlanDown => 'घटेगा';

  @override
  String get coachPlanByAmount => '₹ में';

  @override
  String get coachPlanByPct => '% में';

  @override
  String get coachPlanFrom => 'कब से';

  @override
  String get coachPlanFromNow => 'अभी से';

  @override
  String get coachPlanMonth => 'महीना';

  @override
  String get coachPlanLabel => 'किसलिए (वैकल्पिक)';

  @override
  String get coachPlanGoal => 'लक्ष्य';

  @override
  String get coachPlanNewContribution => 'नई महीने की रकम (₹)';

  @override
  String get coachPlanSubscription => 'सब्सक्रिप्शन';

  @override
  String get coachPlanNoChoices => 'अभी चुनने को कुछ नहीं।';

  @override
  String get coachPlanRemove => 'हटाएँ';

  @override
  String get coachPlanEmpty => 'शुरू करने के लिए ऊपर एक बदलाव जोड़ें।';

  @override
  String get coachPlanSimulate => 'हिसाब देखें';

  @override
  String get coachPlanStale => 'आपने कुछ बदला है। अपडेट के लिए फिर से हिसाब देखें।';

  @override
  String get coachPlanSave => 'सीनारियो सेव करें';

  @override
  String get coachPlanSaveTitle => 'इस सीनारियो का नाम';

  @override
  String get coachPlanSaved => 'सीनारियो सेव हो गया।';

  @override
  String get coachPlanSavedTitle => 'सेव किए सीनारियो';

  @override
  String get coachPlanSavedEmpty => 'अभी कोई सेव किया सीनारियो नहीं।';

  @override
  String get coachPlanLoad => 'खोलें';

  @override
  String get coachPlanDelete => 'हटाएँ';

  @override
  String coachPlanDeleteConfirm(String name) {
    return '\"$name\" हटाएँ?';
  }

  @override
  String get coachPlanDeleted => 'सीनारियो हटा दिया।';

  @override
  String get coachPlanResult => 'अभी और आपके बदलावों के साथ';

  @override
  String get coachPlanBaseline => 'अभी';

  @override
  String get coachPlanScenario => 'बदलाव के साथ';

  @override
  String coachPlanFreeCash(String month) {
    return '$month में बचे पैसे';
  }

  @override
  String get coachPlanEmergencyMonths => 'इमरजेंसी फ़ंड (महीने)';

  @override
  String get coachPlanShortfall => '30 दिन में कमी';

  @override
  String get coachPlanNone => 'कोई नहीं';

  @override
  String get coachPlanGoalsTitle => 'आपके लक्ष्य';

  @override
  String get coachPlanFinish => 'पूरा होगा';

  @override
  String coachPlanTargetDate(String date) {
    return 'लक्ष्य तारीख़: $date';
  }

  @override
  String get coachPlanNotReached => 'दिखी अवधि में नहीं';

  @override
  String coachPlanSooner(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count महीने पहले', one: '1 महीना पहले');
    return '$_temp0';
  }

  @override
  String coachPlanLater(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count महीने देर से',
      one: '1 महीना देर से',
    );
    return '$_temp0';
  }

  @override
  String get coachPlanNoChange => 'कोई बदलाव नहीं';

  @override
  String coachPlanOnTrackTitle(String goal) {
    return 'फिर से सही रास्ते पर: $goal';
  }

  @override
  String coachPlanOnTrackNeeded(String amount) {
    return 'हर महीने $amount और चाहिए';
  }

  @override
  String coachPlanCut(String category, String pct) {
    return '$category: $pct% कटौती';
  }

  @override
  String coachPlanCutDetail(String before, String after, String saving) {
    return '$before → $after, $saving बचत';
  }

  @override
  String get coachPlanTotalSaving => 'हर महीने बचत';

  @override
  String get coachPlanOnTrackAlready => 'यह लक्ष्य पहले से सही रास्ते पर है।';

  @override
  String get coachPlanOnTrackPartly => 'FinSaathi की सीमाओं के भीतर ये कटौतियाँ पूरी कमी नहीं भरतीं।';

  @override
  String get coachPlanTryThese => 'इन्हें प्लानर में आज़माएँ';

  @override
  String get coachPlanDescIncome => 'आमदनी';

  @override
  String coachPlanDescChange(String what, String change) {
    return '$what: $change';
  }

  @override
  String coachPlanDescFrom(String change, String month) {
    return '$month से $change';
  }

  @override
  String coachPlanDescOneOff(String amount, String month) {
    return '$month में एक बार $amount';
  }

  @override
  String coachPlanDescContribution(String goal, String amount) {
    return '$goal: महीने के $amount';
  }

  @override
  String coachPlanDescPause(String name) {
    return '$name रोकें';
  }

  @override
  String coachPlanDescNewAmount(String amount) {
    return 'महीने के $amount';
  }

  @override
  String get coachReviewTitle => 'मासिक समीक्षा';

  @override
  String get coachReviewMoreSubtitle => 'क्या बदला, क्या अच्छा रहा और आज़माने के लिए एक अनुमान';

  @override
  String get coachReviewEmpty =>
      'अभी समीक्षा के लिए कोई महीना नहीं है। खाते के डेटा वाला महीना ख़त्म होने पर समीक्षा दिखेगी।';

  @override
  String coachReviewReady(String month) {
    return 'आपकी $month की समीक्षा तैयार है';
  }

  @override
  String get coachReviewReadyBody => 'देखें क्या बदला, क्या अच्छा रहा और आज़माने के लिए एक अनुमान।';

  @override
  String get coachReviewOpen => 'समीक्षा खोलें';

  @override
  String coachReviewAsOf(String date) {
    return '$date को बनी';
  }

  @override
  String get coachReviewInShort => 'संक्षेप में';

  @override
  String get coachReviewMoneyIn => 'आमदनी';

  @override
  String get coachReviewSpending => 'ख़र्च';

  @override
  String get coachReviewKept => 'बचत';

  @override
  String get coachReviewPlanTitle => 'प्लान के मुक़ाबले ख़र्च';

  @override
  String coachReviewPlanAmount(String amount) {
    return 'प्लान: $amount';
  }

  @override
  String get coachReviewPlannedTotal => 'प्लान वाली सभी श्रेणियाँ';

  @override
  String get coachReviewOver => 'प्लान से ज़्यादा';

  @override
  String get coachReviewUnder => 'प्लान से कम';

  @override
  String get coachReviewOnPlan => 'प्लान के मुताबिक़';

  @override
  String get coachReviewChangesTitle => 'सबसे बड़े बदलाव';

  @override
  String coachReviewComparedWith(String month) {
    return '$month के मुक़ाबले';
  }

  @override
  String get coachReviewNoChanges => 'पिछले महीने के मुक़ाबले कोई बड़ा बदलाव नहीं।';

  @override
  String coachReviewSubsCounts(int added, int changed, int unused) {
    return '$added नए, $changed की क़ीमत बदली, $unused जिन्हें आप इस्तेमाल नहीं करते';
  }

  @override
  String get coachReviewSubsNoData => 'इस महीने के डेटा में कोई सब्सक्रिप्शन नहीं मिला।';

  @override
  String coachReviewGoalSaved(int pct) {
    return '$pct% जमा';
  }

  @override
  String get coachReviewGoalThisMonth => 'इस महीने तारीख़ पर असर';

  @override
  String get coachReviewHealthTitle => 'फ़ाइनेंशियल हेल्थ स्कोर';

  @override
  String get coachReviewHealthSame => 'पिछले महीने जितना ही';

  @override
  String coachReviewHealthChange(String change) {
    return 'पिछले महीने के मुक़ाबले $change';
  }

  @override
  String get coachReviewWinsTitle => 'क्या अच्छा रहा';

  @override
  String coachReviewWinLine(String amount) {
    return 'प्लान से $amount कम';
  }

  @override
  String get coachReviewNoWins => 'इस महीने कोई श्रेणी प्लान से कम नहीं रही।';

  @override
  String get coachReviewScenarioTitle => 'आज़माने के लिए एक अनुमान';

  @override
  String coachReviewScenarioSaving(String amount) {
    return 'हर महीने $amount बचते हैं';
  }

  @override
  String get coachReviewTryInPlan => 'What if में आज़माएँ';

  @override
  String get coachSeedPriya => 'प्रिया का डेमो डेटा लोड करें';

  @override
  String get coachSignInPriya => 'प्रिया के रूप में साइन इन करें';

  @override
  String get approvalSheetTitle => 'अपनी आवाज़ और इस फ़ोन से मंज़ूरी दें';

  @override
  String get approvalKfsTitle => 'की फ़ैक्ट स्टेटमेंट (मुख्य तथ्य)';

  @override
  String get approvalKfsIntro => 'मंज़ूरी देने से पहले लोन की मुख्य बातें पढ़ लें।';

  @override
  String get approvalKfsProduct => 'लोन';

  @override
  String get approvalKfsPrincipal => 'उधार की रकम';

  @override
  String get approvalKfsRate => 'ब्याज दर';

  @override
  String approvalKfsRateValue(String rate) {
    return '$rate% सालाना';
  }

  @override
  String get approvalKfsMonths => 'चुकाने की अवधि';

  @override
  String approvalKfsMonthsValue(int months) {
    return '$months महीने';
  }

  @override
  String get approvalKfsEmi => 'मासिक किस्त (EMI)';

  @override
  String get approvalKfsInterest => 'कुल ब्याज';

  @override
  String get approvalKfsFee => 'प्रोसेसिंग फ़ीस';

  @override
  String get approvalKfsExtra => 'उधार की कुल लागत';

  @override
  String get approvalKfsPaidTo => 'पैसा किसे जाएगा';

  @override
  String get approvalKfsOffer => 'ऑफ़र';

  @override
  String get approvalKfsAccept => 'मैंने पढ़ लिया। स्वीकार करें';

  @override
  String get approvalSpokenTitle => 'बोलकर मंज़ूरी दें';

  @override
  String get approvalSpokenSay => '“हाँ, मंजूर” (या “haan, approve”) और ये रकमें बोलें:';

  @override
  String get approvalSpokenSayNoAmount => '“हाँ, मंजूर” (या “haan, approve”) बोलें।';

  @override
  String get approvalSpokenListening => 'सुन रहे हैं… अभी बोलें';

  @override
  String get approvalSpokenStart => 'बोलें';

  @override
  String approvalYouSaid(String text) {
    return 'आपने कहा: $text';
  }

  @override
  String approvalHeard(String amounts) {
    return 'साथी ने सुना: $amounts';
  }

  @override
  String get approvalHeardNothing => 'साथी को कोई रकम सुनाई नहीं दी।';

  @override
  String approvalMissing(String amounts) {
    return 'अभी बाकी: $amounts';
  }

  @override
  String approvalExtra(String amounts) {
    return 'इस मंज़ूरी में नहीं: $amounts';
  }

  @override
  String get approvalNoPhrase => 'रकमों के साथ “हाँ, मंजूर” बोलें।';

  @override
  String get approvalTryAgain => 'मेल नहीं खाया। कृपया फिर से बोलें।';

  @override
  String approvalAttemptsLeft(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count कोशिशें बाकी', one: '1 कोशिश बाकी');
    return '$_temp0';
  }

  @override
  String get approvalTypedLabel => 'पुष्टि टाइप करें (सिर्फ़ डीबग बिल्ड में)';

  @override
  String get approvalTypedSend => 'जाँचें';

  @override
  String get approvalVoiceNeeded => 'बोलकर मंज़ूरी देने के लिए लाइव वॉइस चालू करें।';

  @override
  String get approvalDeviceTitle => 'इस फ़ोन पर पुष्टि करें';

  @override
  String get approvalDeviceBody =>
      'आपका फ़िंगरप्रिंट या चेहरा एक ऐसी चाबी खोलता है जो इस फ़ोन से कभी बाहर नहीं जाती। वह ठीक वही साइन करती है जो आपने कहा।';

  @override
  String get approvalDeviceButton => 'फ़िंगरप्रिंट या चेहरे से मंज़ूरी दें';

  @override
  String get approvalRegisterPromptTitle => 'इस फ़ोन पर मंज़ूरी सेट करें';

  @override
  String get approvalRegisterPromptSubtitle => 'हर मंज़ूरी से पहले साथी यह पूछेगा';

  @override
  String get approvalSignPromptTitle => 'साथी में मंज़ूरी दें';

  @override
  String get approvalSignPromptSubtitle => 'जो आपने अभी कहा, उस पर साइन करें';

  @override
  String get approvalDeviceLabelAndroid => 'Android फ़ोन';

  @override
  String get approvalDeviceLabelIos => 'iPhone';

  @override
  String get approvalBiometricUnavailable =>
      'इस फ़ोन पर मज़बूत फ़िंगरप्रिंट या फ़ेस अनलॉक सेट नहीं है। सेटिंग्स में सेट करें, फिर दोबारा कोशिश करें।';

  @override
  String get approvalBiometricLockout =>
      'बहुत ज़्यादा कोशिशें हो गईं। फ़ोन को PIN से खोलें, थोड़ा रुकें, फिर दोबारा कोशिश करें।';

  @override
  String get approvalBiometricCancelled => 'साइन नहीं हुआ। अभी कुछ नहीं किया गया है; आप फिर से कोशिश कर सकते हैं।';

  @override
  String get approvalKeyInvalidated =>
      'आपके फ़िंगरप्रिंट या चेहरा बदल गए हैं, इसलिए इस फ़ोन की मंज़ूरी वाली चाबी अब काम नहीं करती। इसे फिर से सेट करें।';

  @override
  String get approvalSignatureRefused => 'साथी इस फ़ोन का साइन जाँच नहीं सका। इस फ़ोन को फिर से सेट करें।';

  @override
  String get approvalChallengeStale => 'बहुत देर हो गई। फिर से कोशिश करें।';

  @override
  String get approvalRegisterAgain => 'इस फ़ोन को फिर से सेट करें';

  @override
  String get approvalOtherApprover =>
      'इसके लिए खाताधारक की मंज़ूरी चाहिए, उनके अपने फ़ोन पर। उनसे साथी खोलकर मंज़ूरी देने को कहें।';

  @override
  String get approvalEnded => 'यह मंज़ूरी रद्द हो गई या इसका समय निकल गया। कुछ नहीं किया गया।';

  @override
  String get approvalStartAgain => 'फिर से शुरू करें';

  @override
  String get approvalDevicesTitle => 'मंज़ूरी वाले फ़ोन';

  @override
  String get approvalDevicesSubtitle => 'वे फ़ोन जो आपकी मंज़ूरी पर साइन कर सकते हैं';

  @override
  String get approvalDevicesEmpty => 'अभी कोई फ़ोन सेट नहीं है। पहली बार मंज़ूरी देते समय साथी इस फ़ोन को सेट कर देगा।';

  @override
  String get approvalDeviceThisPhone => 'यह फ़ोन';

  @override
  String approvalDeviceAdded(String date) {
    return '$date को जोड़ा गया';
  }

  @override
  String approvalDeviceLastUsed(String date) {
    return 'आख़िरी बार इस्तेमाल $date';
  }

  @override
  String get approvalDeviceRevoked => 'हटाया गया';

  @override
  String get approvalDeviceRevoke => 'हटाएँ';

  @override
  String get approvalDeviceRevokeConfirm => 'यह फ़ोन हटाएँ? इसके बाद यह कोई मंज़ूरी नहीं दे पाएगा।';

  @override
  String get approvalDeviceRevokedDone => 'हटा दिया गया। अब यह मंज़ूरी नहीं दे सकता।';

  @override
  String get demoTry => 'डेमो आज़माएँ';

  @override
  String get demoTryNote => 'काल्पनिक परिवार, साइन-अप की ज़रूरत नहीं। हर व्यक्ति, खाता और पॉलिसी गढ़ी हुई है।';

  @override
  String get demoStarting => 'डेमो शुरू हो रहा है…';

  @override
  String get demoOff => 'डेमो अभी बंद है।';

  @override
  String demoRateLimited(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनट', one: '1 मिनट');
    return 'यहाँ से बहुत सारे डेमो शुरू किए गए हैं। $_temp0 बाद फिर से कोशिश करें।';
  }

  @override
  String get demoFull => 'डेमो अभी भरा हुआ है। कुछ मिनट बाद फिर से कोशिश करें।';

  @override
  String get demoFailed => 'डेमो शुरू नहीं हो सका। फिर से कोशिश करें।';

  @override
  String demoCardTitle(String time) {
    return 'डेमो परिवार · काल्पनिक लोग · $time पर खत्म';
  }

  @override
  String demoYouAre(String name) {
    return 'आप $name हैं';
  }

  @override
  String demoActAs(String name) {
    return '$name बनकर देखें';
  }

  @override
  String demoSwitched(String name) {
    return 'अब आप $name हैं';
  }

  @override
  String get demoBankTitle => 'डेमो में बैंक जोड़ना';

  @override
  String demoBankSandbox(String provider, String fip, String otp, String mobile) {
    return 'बैंक जोड़ने पर $provider खुलेगा। टेस्ट बैंक $fip चुनें और OTP $otp डालें। दर्ज मोबाइल: $mobile।';
  }

  @override
  String demoBankOthers(String names) {
    return 'इस डेमो में सैंडबॉक्स से बैंक जोड़ना $names के लिए सेट है। आज़माने के लिए उनके रूप में देखें।';
  }

  @override
  String demoBankSynthetic(String label) {
    return '$label: इस डेमो में बैंक डेटा काल्पनिक है।';
  }
}
