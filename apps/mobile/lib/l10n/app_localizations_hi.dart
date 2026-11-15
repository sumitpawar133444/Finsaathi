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
}
