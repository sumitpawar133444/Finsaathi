// ignore: unused_import
import 'package:intl/intl.dart' as intl;

import 'app_localizations.dart';

// ignore_for_file: type=lint

/// The translations for Marathi (`mr`).
class AppLocalizationsMr extends AppLocalizations {
  AppLocalizationsMr([String locale = 'mr']) : super(locale);

  @override
  String get appName => 'फिनसाथी';

  @override
  String get continueLabel => 'पुढे चला';

  @override
  String get cancel => 'रद्द करा';

  @override
  String get deleteAccount => 'माझे खाते हटवा';

  @override
  String get deleteAccountBody =>
      'यामुळे प्रत्येक संमती बंद होईल, तुमचा डेटा, कागदपत्रे आणि केस पुसले जातील, आणि तुम्ही साइन आउट व्हाल. हे परत करता येणार नाही. पुष्टीसाठी आम्ही तुमच्या फोनवर कोड पाठवू.';

  @override
  String get deleteForever => 'कायमचे हटवा';

  @override
  String get accountDeleted => 'तुमचे खाते आणि डेटा हटवला गेला.';

  @override
  String get retry => 'पुन्हा प्रयत्न करा';

  @override
  String get done => 'झाले';

  @override
  String get skipForNow => 'आत्ता वगळा';

  @override
  String get errorGeneric => 'काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.';

  @override
  String get offline => 'तुम्ही ऑफलाइन आहात. या फोनवर जतन केलेली माहिती दाखवत आहोत.';

  @override
  String get loading => 'लोड होत आहे…';

  @override
  String get chooseLanguage => 'तुमची भाषा निवडा';

  @override
  String get languageEnglish => 'English';

  @override
  String get languageHindi => 'हिन्दी';

  @override
  String get languageMarathi => 'मराठी';

  @override
  String get phoneTitle => 'तुमचा मोबाईल नंबर';

  @override
  String get phoneHint => '10 अंकी मोबाईल नंबर';

  @override
  String get phoneInvalid => '10 अंकी मोबाईल नंबर टाका';

  @override
  String get sendCode => 'कोड पाठवा';

  @override
  String get otpTitle => 'कोड टाका';

  @override
  String otpSentTo(String phone) {
    return 'आम्ही $phone वर 6 अंकी कोड पाठवला आहे';
  }

  @override
  String get otpDemoHint => 'डेमो बिल्ड: कोड 123456 आहे';

  @override
  String get otpInvalid => '6 अंकी कोड टाका';

  @override
  String get verify => 'खात्री करा';

  @override
  String get profileTitle => 'तुमच्याबद्दल';

  @override
  String get nameLabel => 'तुमचे नाव';

  @override
  String get cityLabel => 'तुमचे शहर';

  @override
  String get fieldRequired => 'आवश्यक';

  @override
  String get linkAccountsTitle => 'तुमची खाती जोडा';

  @override
  String get linkAccountsBody =>
      'साथी RBI-परवानाधारक अकाउंट अ‍ॅग्रिगेटरमार्फत, फक्त तुमच्या संमतीने, तुमचा बँक बॅलन्स आणि पॉलिसी वाचतो. तुम्ही हे कधीही बंद करू शकता.';

  @override
  String get linkAccountsAction => 'अकाउंट अ‍ॅग्रिगेटरने जोडा';

  @override
  String get familyIntroTitle => 'तुमच्या कुटुंबाला जोडा';

  @override
  String get familyIntroBody =>
      'आणीबाणीत एखाद्या विश्वासू कुटुंबीयाला मदत करू द्या. ते काय करू शकतात हे तुम्ही ठरवता, आणि तुम्ही त्यांना कधीही काढू शकता.';

  @override
  String get setUpFamily => 'फॅमिली सर्कल तयार करा';

  @override
  String get navHome => 'होम';

  @override
  String get navAlerts => 'सूचना';

  @override
  String get navRecover => 'वसुली';

  @override
  String get navFamily => 'कुटुंब';

  @override
  String get navMore => 'अधिक';

  @override
  String greeting(String name) {
    return 'नमस्कार, $name';
  }

  @override
  String get readinessTitle => 'संकटासाठी तयारी';

  @override
  String readinessScore(int score) {
    return '100 पैकी $score';
  }

  @override
  String get topFixes => 'सर्वात महत्त्वाच्या सुधारणा';

  @override
  String fixGain(String points) {
    return '+$points गुण';
  }

  @override
  String get moneySos => 'मनी SOS';

  @override
  String get sosButtonHint => 'बोलण्यासाठी दाबून ठेवा, किंवा लिहिण्यासाठी टॅप करा';

  @override
  String get listeningRelease => 'ऐकत आहोत… बोलून झाल्यावर सोडा';

  @override
  String get forYou => 'तुमच्यासाठी';

  @override
  String get noAlerts => 'आत्ता कशाकडेही लक्ष देण्याची गरज नाही.';

  @override
  String get seeAll => 'सर्व पहा';

  @override
  String get sosPrompt => 'काय झाले?';

  @override
  String get sosHint => 'उदा.: बाबा हॉस्पिटलमध्ये आहेत आणि शस्त्रक्रियेसाठी डिपॉझिट मागत आहेत';

  @override
  String get micStart => 'बोला';

  @override
  String get micStop => 'थांबा';

  @override
  String get micDenied => 'तुमचे बोलणे ऐकण्यासाठी साथीला मायक्रोफोन हवा. तुम्ही लिहूही शकता.';

  @override
  String get listening => 'ऐकत आहोत… बोलून झाल्यावर \'थांबा\' दाबा';

  @override
  String get transcribing => 'तुमचे बोलणे लिहून घेत आहोत…';

  @override
  String get transcriptCheck => 'तुम्ही हेच म्हणालात याची खात्री करा, मग पुढे चला.';

  @override
  String get addPhoto => 'एस्टिमेटचा फोटो जोडा';

  @override
  String get photoAdded => 'फोटो जोडला';

  @override
  String get removePhoto => 'फोटो काढा';

  @override
  String get forWhom => 'हे कोणासाठी आहे?';

  @override
  String get forMe => 'माझ्यासाठी';

  @override
  String get getPlan => 'माझा प्लॅन बनवा';

  @override
  String get analysingTitle => 'तुमचा प्लॅन तयार होत आहे';

  @override
  String get analysingPolicy => 'पॉलिसी तपासत आहोत';

  @override
  String get analysingEstimate => 'हॉस्पिटलचा एस्टिमेट घेत आहोत';

  @override
  String get analysingCash => 'तुम्ही आत्ता किती देऊ शकता ते पाहत आहोत';

  @override
  String get analysingOptions => 'पर्यायांची तुलना करत आहोत';

  @override
  String get planTitle => 'तुमचा प्लॅन';

  @override
  String planFor(String name) {
    return '$name यांच्यासाठी';
  }

  @override
  String get planEstimate => 'हॉस्पिटलचा एस्टिमेट';

  @override
  String get planCover => 'विमा देईल';

  @override
  String get planPayNow => 'तुम्ही आत्ता द्याल';

  @override
  String get planGap => 'उरलेली रक्कम';

  @override
  String get recommended => 'सुचवलेला';

  @override
  String get whyThis => 'हेच का?';

  @override
  String get evidenceTitle => 'हे आकडे कुठून आले';

  @override
  String evidenceSource(String source) {
    return 'स्रोत: $source';
  }

  @override
  String evidenceSeen(String when) {
    return '$when रोजी तपासले';
  }

  @override
  String get scoreParts => 'पर्यायांची तुलना कशी केली';

  @override
  String get scoreCost => 'खर्च';

  @override
  String get scoreRisk => 'धोका';

  @override
  String get scoreTime => 'वेळ';

  @override
  String get scoreEffort => 'मेहनत';

  @override
  String get noCommissionNote =>
      'पर्याय फक्त खर्च, धोका, वेळ आणि मेहनत यांवरून क्रमाने लावले जातात. कमिशनचा क्रमावर काहीही परिणाम होत नाही.';

  @override
  String get optionsTitle => 'पर्यायांची तुलना करा';

  @override
  String extraCost(String amount) {
    return 'जादा खर्च $amount';
  }

  @override
  String get notPossible => 'आत्ता शक्य नाही';

  @override
  String get approvePlan => 'हा प्लॅन मंजूर करा';

  @override
  String get approvalReason => 'मंजुरीसाठी हे तुम्हीच आहात याची खात्री करा';

  @override
  String get approvalConfirmTitle => 'मंजूर करायचे?';

  @override
  String get approvalConfirmBody => 'या फोनवर स्क्रीन लॉक नाही, म्हणून इथे खात्री करा. तुम्ही मंजूर केलेलेच साथी करेल.';

  @override
  String get approve => 'मंजूर करा';

  @override
  String get approvalCancelled => 'मंजुरी मिळाली नाही. काहीही केले नाही.';

  @override
  String get trackLive => 'थेट पहा';

  @override
  String get needsConsent =>
      'आधी अकाउंट अ‍ॅग्रिगेटरने तुमची बँक जोडा, म्हणजे तुम्ही आत्ता किती देऊ शकता हे साथीला कळेल.';

  @override
  String get linkNow => 'आत्ता जोडा';

  @override
  String get alertsTitle => 'सूचना';

  @override
  String get markDone => 'झाले म्हणून खूण करा';

  @override
  String get dismiss => 'काढून टाका';

  @override
  String get whatYouCanDo => 'तुम्ही काय करू शकता';

  @override
  String get evidence => 'पुरावा';

  @override
  String dueBy(String date) {
    return '$date पर्यंत';
  }

  @override
  String get consentsTitle => 'तुमचा डेटा, तुमचा स्विच';

  @override
  String get consentsIntro =>
      'प्रत्येक स्विच म्हणजे तुम्ही अकाउंट अ‍ॅग्रिगेटरमार्फत दिलेली एक परवानगी. एखादा बंद केला की त्याअंतर्गत ठेवलेला डेटा साथी हटवतो.';

  @override
  String get revokeAll => 'सर्व बंद करा';

  @override
  String get revokeAllConfirm => 'सर्व शेअरिंग बंद करायचे? साथी तुमच्या खात्यांमधून घेतलेली प्रत्येक नोंद हटवेल.';

  @override
  String revokeConfirm(String title) {
    return '\"$title\" साठी शेअरिंग बंद करायचे? साथी त्याअंतर्गत ठेवलेला डेटा हटवेल.';
  }

  @override
  String get turnOff => 'बंद करा';

  @override
  String usedFor(String uses) {
    return 'यासाठी वापर: $uses';
  }

  @override
  String recordsHeld(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count नोंदी ठेवल्या आहेत',
      one: '1 नोंद ठेवली आहे',
      zero: 'एकही नोंद ठेवलेली नाही',
    );
    return '$_temp0';
  }

  @override
  String get consentPending => 'अकाउंट अ‍ॅग्रिगेटरवर तुमच्या मंजुरीची वाट पाहत आहोत';

  @override
  String expiresOn(String date) {
    return '$date पर्यंत';
  }

  @override
  String get approveOnAa => 'अकाउंट अ‍ॅग्रिगेटरवर मंजूर करा';

  @override
  String get familyTitle => 'फॅमिली सर्कल';

  @override
  String get myCircle => 'जे तुम्हाला मदत करू शकतात';

  @override
  String get memberOf => 'ज्यांना तुम्ही मदत करू शकता';

  @override
  String get noOneYet => 'अजून कोणी नाही.';

  @override
  String get askToJoin => 'कुटुंबीयाच्या सर्कलमध्ये सामील होण्याची विनंती करा';

  @override
  String get ownerPhone => 'त्यांचा मोबाईल नंबर';

  @override
  String get relationLabel => 'त्यांच्याशी तुमचे नाते (उदा. मुलगा)';

  @override
  String get aliasLabel => 'तुम्ही त्यांना काय म्हणता (उदा. बाबा)';

  @override
  String get sendRequest => 'विनंती पाठवा';

  @override
  String get requestSent =>
      'विनंती पाठवली. त्यांच्या फोनवर एक कोड येईल; तो मंजूर करायला किंवा तुम्हाला वाचून दाखवायला सांगा.';

  @override
  String get waitingToAccept => 'तुमच्या मंजुरीची वाट';

  @override
  String get acceptWithCode => 'कोडने मंजूर करा';

  @override
  String get enterCodeFromPhone => 'तुमच्या फोनवर आलेला कोड टाका';

  @override
  String get removeMember => 'काढा';

  @override
  String removeConfirm(String name) {
    return '$name यांना तुमच्या फॅमिली सर्कलमधून काढायचे? त्यांचा प्रवेश लगेच बंद होईल.';
  }

  @override
  String get scope_view_policy => 'तुमच्या पॉलिसी पाहणे';

  @override
  String get scope_raise_claim => 'तुमच्यासाठी क्लेम आणि SOS सुरू करणे';

  @override
  String get scope_track_case => 'केसचे अपडेट पाहणे';

  @override
  String get scope_view_accounts => 'तुमचा बँक डेटा पाहणे';

  @override
  String get neverMoveMoney =>
      'तुमच्या सर्कलमधील कोणीही तुमचे पैसे हलवू शकत नाही. तुमच्या खात्यांमधून पेमेंटसाठी तुमचीच मंजुरी लागते.';

  @override
  String get recoverTitle => 'वसुली';

  @override
  String get appealsTab => 'अपील';

  @override
  String get moneyOwedTab => 'येणे बाकी';

  @override
  String get newAppeal => 'क्लेममधील कपातीविरुद्ध अपील करा';

  @override
  String get pasteLetter => 'विमा कंपनीचे सेटलमेंट पत्र इथे चिकटवा';

  @override
  String get draftAppeal => 'माझे अपील तयार करा';

  @override
  String get noAppeals => 'अजून एकही अपील नाही.';

  @override
  String deducted(String amount) {
    return '$amount कापले';
  }

  @override
  String nextStepBy(String date) {
    return 'पुढचे पाऊल $date पर्यंत';
  }

  @override
  String get whyAppeal => 'तुम्ही अपील का करू शकता';

  @override
  String get yourLetter => 'तुमचे अपील पत्र';

  @override
  String get sources => 'स्रोत';

  @override
  String get ladderTitle => 'हे पुढे कुठे जाईल';

  @override
  String get approveAndSend => 'मंजूर करा आणि विमा कंपनीला पाठवा';

  @override
  String get openPortal => 'मंजूर करा आणि पोर्टलची लिंक मिळवा';

  @override
  String sentRef(String ref) {
    return 'पाठवले · संदर्भ $ref';
  }

  @override
  String get noMoneyOwed => 'तुमचे कोणतेही पैसे येणे बाकी नाहीत.';

  @override
  String owedDueBy(String date) {
    return 'रिफंड $date पर्यंत मिळायला हवा';
  }

  @override
  String owedCompensation(String amount) {
    return 'आतापर्यंत $amount भरपाई देय';
  }

  @override
  String get owedWithinTime => 'अजून RBI च्या मुदतीत आहे';

  @override
  String owedRule(int days, String amount) {
    return 'RBI नियम: $days दिवसांत रिफंड, त्यानंतर प्रत्येक दिवसाच्या उशिरासाठी $amount';
  }

  @override
  String get raiseDispute => 'तक्रार नोंदवा';

  @override
  String get disputeRaised => 'तक्रार नोंदवली';

  @override
  String get refunded => 'रिफंड मिळाला';

  @override
  String get vaultTitle => 'इमर्जन्सी व्हॉल्ट';

  @override
  String get vaultIntro => 'या फोनवर एन्क्रिप्ट करून ठेवलेल्या प्रती. त्या इंटरनेटशिवायही उघडतात.';

  @override
  String get addDocument => 'दस्तऐवज जोडा';

  @override
  String get takePhoto => 'फोटो काढा';

  @override
  String get fromGallery => 'गॅलरीतून निवडा';

  @override
  String get noDocuments => 'अजून एकही दस्तऐवज नाही.';

  @override
  String get deleteDocument => 'हटवा';

  @override
  String get doc_health_policy => 'हेल्थ पॉलिसी';

  @override
  String get doc_prescription => 'प्रिस्क्रिप्शन';

  @override
  String get doc_discharge_summary => 'डिस्चार्ज समरी';

  @override
  String get doc_kyc_masked => 'ओळखपत्र (लपवलेले)';

  @override
  String get doc_nominee_details => 'नॉमिनीची माहिती';

  @override
  String get doc_other => 'इतर दस्तऐवज';

  @override
  String get timelineTitle => 'केस टाइमलाइन';

  @override
  String get live => 'थेट';

  @override
  String get reconnecting => 'पुन्हा जोडत आहोत…';

  @override
  String get savedCopy => 'ऑफलाइन: शेवटची जतन केलेली प्रत दाखवत आहोत';

  @override
  String caseReference(String reference) {
    return 'रुग्णालयाच्या डेस्कसाठी केस संदर्भ: $reference';
  }

  @override
  String get caseNotFound => 'ही केस तुमच्यासाठी उपलब्ध नाही.';

  @override
  String get moreTitle => 'अधिक';

  @override
  String get settingsLanguage => 'भाषा';

  @override
  String get biometricLock => 'फिंगरप्रिंट किंवा चेहऱ्याने लॉक करा';

  @override
  String get biometricLockHint => 'फिनसाथी उघडताना आणि प्रत्येक मंजुरीआधी विचारले जाईल';

  @override
  String get humanSaathi => 'प्रत्यक्ष साथीशी बोला';

  @override
  String get humanSaathiNotSet => 'या बिल्डमध्ये प्रत्यक्ष साथीची हेल्पलाइन सेट केलेली नाही.';

  @override
  String get callNow => 'कॉल करा';

  @override
  String get signOut => 'साइन आउट';

  @override
  String get demoTools => 'डेमो टूल';

  @override
  String get seedRahul => 'राहुलचा डेमो डेटा लोड करा';

  @override
  String jumpTo(String label) {
    return '$label वर जा';
  }

  @override
  String get runSignals => 'आजची तपासणी चालवा';

  @override
  String get demoDone => 'झाले';

  @override
  String get lockedTitle => 'फिनसाथी लॉक आहे';

  @override
  String get unlock => 'अनलॉक करा';

  @override
  String get scamSos => 'स्कॅम SOS';

  @override
  String get scamSosIntro =>
      'कोणी तुम्हाला फसवले असेल, किंवा तुमच्या नकळत खात्यातून पैसे गेले असतील, तर आत्ताच पाऊल उचला. साथी तुमच्या बँकांना UPI आणि कार्ड ब्लॉक करायला सांगेल, 1930 वर तक्रार करायला मदत करेल, आणि बँकेसाठी तक्रार पत्र तयार करेल.';

  @override
  String get suspiciousPayments => 'चुकीचे वाटणारे पेमेंट';

  @override
  String get noSuspicious =>
      'साथीला गेल्या 3 दिवसांत कोणतेही संशयास्पद पेमेंट सापडले नाही. तरीही तुम्ही खाती ब्लॉक करून मदत मिळवू शकता.';

  @override
  String get dontApprove => 'मंजूर करू नका';

  @override
  String collectRequestFrom(String amount, String handle) {
    return '$handle कडून $amount ची विनंती';
  }

  @override
  String paymentTo(String amount, String payee) {
    return '$payee ला $amount';
  }

  @override
  String get blockAndReport => 'ब्लॉक करा आणि तक्रार करा';

  @override
  String get blockingTitle => 'ब्लॉक करणे';

  @override
  String get nothingBlocked => 'आपोआप काहीही ब्लॉक झाले नाही. खालील पावले आत्ताच उचला.';

  @override
  String get partlyBlocked => 'फक्त ब्लॉक असे लिहिलेलेच ब्लॉक आहे. बाकीसाठी खालील पावले आत्ताच उचला.';

  @override
  String get channelUpi => 'UPI';

  @override
  String get channelCard => 'डेबिट कार्ड';

  @override
  String outcomeBlocked(String channel, String account, String bank) {
    return '$account वर $channel ब्लॉक, $bank ने खात्री केली';
  }

  @override
  String outcomeRequested(String channel, String account, String bank) {
    return '$account वर $channel: ब्लॉकची विनंती पाठवली, $bank ने अजून खात्री केलेली नाही';
  }

  @override
  String outcomeNotBlocked(String channel, String account) {
    return '$account वर $channel ब्लॉक नाही. साथी हे तुमच्यासाठी ब्लॉक करू शकत नाही.';
  }

  @override
  String bankReference(String ref) {
    return 'बँक संदर्भ $ref';
  }

  @override
  String get doTheseSteps => 'आत्ता हे करा';

  @override
  String get reportTitle => 'तक्रार नोंदवा';

  @override
  String callNumber(String number) {
    return '$number वर कॉल करा';
  }

  @override
  String get openReportPortal => 'cybercrime.gov.in उघडा';

  @override
  String fileWithin(String portal, int hours) {
    return 'कॉलनंतर, SMS ने मिळालेल्या पोचपावती क्रमांकासह $hours तासांच्या आत $portal वर तक्रार नोंदवा.';
  }

  @override
  String get whatToTell => 'त्यांना काय सांगायचे';

  @override
  String get copy => 'कॉपी करा';

  @override
  String get copied => 'कॉपी झाले';

  @override
  String get bankComplaint => 'तुमच्या बँकेला तक्रार';

  @override
  String get trackCase => 'ही केस पहा';

  @override
  String get cashlessHospitals => 'कॅशलेस हॉस्पिटल';

  @override
  String get myPolicy => 'माझी पॉलिसी';

  @override
  String policyOf(String owner) {
    return '$owner यांची पॉलिसी';
  }

  @override
  String get nearYou => 'तुमच्या जवळ';

  @override
  String nearCityCentre(String city) {
    return '$city च्या मध्यभागाजवळ (लोकेशन शेअर केले नाही)';
  }

  @override
  String get cashlessBadge => 'कॅशलेस';

  @override
  String get inNetworkPayClaim => 'नेटवर्कमध्ये: पैसे भरा, मग क्लेम करा';

  @override
  String get notInNetwork => 'नेटवर्कमध्ये नाही';

  @override
  String get emergency247 => '24x7 इमर्जन्सी';

  @override
  String kmAway(String km) {
    return '$km किमी दूर';
  }

  @override
  String get directions => 'रस्ता पहा';

  @override
  String get noPolicies =>
      'शोधण्यासाठी कोणतीही हेल्थ पॉलिसी नाही. तुमची पॉलिसी व्हॉल्टमध्ये जोडा, किंवा कुटुंबीयांना त्यांची शेअर करायला सांगा.';

  @override
  String get noHospitals => '15 किमीच्या आत कोणतेही नेटवर्क हॉस्पिटल नाही.';

  @override
  String get preauthTitle => 'कॅशलेस प्री-ऑथरायझेशन';

  @override
  String preauth_approved(String amount) {
    return 'मंजूर: $amount';
  }

  @override
  String preauth_final_bill_submitted(String amount) {
    return '$amount चे अंतिम बिल विमा कंपनीला पाठवले';
  }

  @override
  String preauth_settled(String amount, String deducted) {
    return 'सेटल: $amount दिले, $deducted कापले';
  }

  @override
  String get refresh => 'रिफ्रेश करा';

  @override
  String sharedBy(String owner) {
    return '$owner यांनी तुमच्यासोबत शेअर केले';
  }

  @override
  String sharedWithNames(String names) {
    return '$names यांच्यासोबत शेअर केले';
  }

  @override
  String get shareDocument => 'शेअर करा';

  @override
  String stopSharingWith(String name) {
    return '$name यांच्यासोबत शेअर करणे थांबवा';
  }

  @override
  String get shareWith => 'यांच्यासोबत शेअर करा';

  @override
  String get noOneToShareWith => 'दस्तऐवज शेअर करण्यासाठी तुमच्या सर्कलमध्ये कुटुंबीयांना जोडा.';

  @override
  String get savedOffline => 'या फोनवर जतन केले';

  @override
  String get vaultOffline => 'ऑफलाइन: या फोनवर जतन केलेल्या प्रती दाखवत आहोत';

  @override
  String pdfSavedOffline(String size) {
    return 'PDF, $size KB. एन्क्रिप्ट केलेली प्रत या फोनवर जतन आहे; ॲपमध्ये PDF प्रीव्ह्यू अजून तयार नाही.';
  }

  @override
  String get deleteDocConfirm => 'हा दस्तऐवज हटवायचा? ज्यांच्यासोबत शेअर केला आहे त्यांच्याकडूनही तो जाईल.';

  @override
  String get doc_settlement_letter => 'सेटलमेंट पत्र';

  @override
  String get doc_estimate => 'हॉस्पिटलचा एस्टिमेट';

  @override
  String get doc_bill => 'हॉस्पिटलचे बिल';

  @override
  String obStepOf(int current, int total) {
    return '$total पैकी पायरी $current';
  }

  @override
  String get obWelcomeTitle => 'संकट आलं? साथीला सांगा.';

  @override
  String get obWelcomeBody => 'पैशांच्या कोणत्याही इमर्जन्सीसाठी एक स्पष्ट योजना, दोन मिनिटांपेक्षा कमी वेळात.';

  @override
  String get obGetStarted => 'सुरुवात करा';

  @override
  String get obHaveAccount => 'माझं खातं आधीच आहे';

  @override
  String get obLanguageTitle => 'साथीने कोणत्या भाषेत बोलावं?';

  @override
  String get obLanguageBody => 'तुम्ही हे कधीही बदलू शकता. बोलताना भाषा मिसळूही शकता.';

  @override
  String get obPhoneBody => 'आम्ही या नंबरवर 6 अंकी कोड पाठवू. फिनसाथीवर नवीन आहात? यामुळे तुमचं खातं तयार होईल.';

  @override
  String obSentTo(String phone) {
    return '$phone वर पाठवला.';
  }

  @override
  String get obChange => 'बदला';

  @override
  String obResendIn(String time) {
    return '$time नंतर कोड पुन्हा पाठवा';
  }

  @override
  String get obResend => 'कोड पुन्हा पाठवा';

  @override
  String get obResent => 'आम्ही नवीन कोड पाठवला आहे.';

  @override
  String get obNeverShare => 'हा कोड कोणालाही सांगू नका. साथी तो विचारण्यासाठी कधीही फोन करणार नाही.';

  @override
  String get obCodeIncomplete => 'कोडचे सर्व 6 अंक टाका.';

  @override
  String get obCodeWrong => 'हा कोड जुळला नाही. SMS तपासा आणि पुन्हा प्रयत्न करा.';

  @override
  String obLocked(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनिटांनी', one: '1 मिनिटाने');
    return 'खूप जास्त प्रयत्न झाले. $_temp0 पुन्हा प्रयत्न करा.';
  }

  @override
  String obTooManyCodes(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनिटांनी', one: '1 मिनिटाने');
    return 'तुम्ही खूप कोड मागवले आहेत. $_temp0 पुन्हा प्रयत्न करा.';
  }

  @override
  String get obCodeExpired => 'या कोडची मुदत संपली आहे. नवीन कोड मागवा.';

  @override
  String get obCodeMissing => 'या नंबरसाठी कोणताही कोड प्रतीक्षेत नाही. नवीन कोड मागवा.';

  @override
  String get obProfileBody => 'साथी योजनांमध्ये तुमचं नाव आणि हॉस्पिटल खर्चाच्या तुलनेसाठी तुमचं शहर वापरतो.';

  @override
  String get obLinkTitle => 'तुमची खाती सुरक्षितपणे जोडा';

  @override
  String get obLinkBody =>
      'साथी भारताचं अकाउंट अ‍ॅग्रिगेटर नेटवर्क वापरतो, म्हणजे लवकर सावध करता येईल आणि अचूक योजना करता येईल.';

  @override
  String get obLink1Title => 'प्रत्येक शेअरिंगला तुम्ही मंजुरी देता';

  @override
  String get obLink1Body => 'अकाउंट अ‍ॅग्रिगेटरच्या स्वतःच्या स्क्रीनवर';

  @override
  String get obLink2Title => 'आम्ही तुमचे पासवर्ड कधीच पाहत नाही';

  @override
  String get obLink2Body => 'फक्त तुम्ही निवडलेला डेटा, तुम्ही निवडलेल्या कारणासाठी';

  @override
  String get obLink3Title => 'कधीही शेअरिंग थांबवा';

  @override
  String get obLink3Body => 'सेटिंग्जमध्ये प्रत्येक खात्यासाठी एक स्विच';

  @override
  String get obLinkAction => 'खाती जोडा';

  @override
  String get obLinkSosNote => 'हे वगळलं तरी मनी SOS काम करतो.';

  @override
  String get obLinkNotDone => 'तुमची खाती अजून जोडलेली नाहीत. पुन्हा प्रयत्न करा, किंवा वगळा आणि नंतर जोडा.';

  @override
  String obAllSetTitle(String name) {
    return 'सगळं तयार आहे, $name';
  }

  @override
  String get obAllSetLinked => 'साथी आता लक्ष ठेवत आहे. तुमचा रेडिनेस स्कोर तयार आहे.';

  @override
  String get obAllSetSkipped =>
      'गरज पडेल तेव्हा मनी SOS तयार आहे. लवकर सूचना आणि तुमचा स्कोर मिळवण्यासाठी नंतर खाती जोडा.';

  @override
  String obScoreOf(int score) {
    return '100 पैकी $score';
  }

  @override
  String obTopFix(String fix) {
    return 'सर्वात महत्त्वाची सुधारणा: $fix';
  }

  @override
  String get obScoreLater => 'तुमचा रेडिनेस स्कोर पाहण्यासाठी खाती जोडा';

  @override
  String get obFingerprint => 'मंजुरीसाठी फिंगरप्रिंट लॉक सुरू करा';

  @override
  String get obGoHome => 'होमवर जा';

  @override
  String get chatTitle => 'Saathi';

  @override
  String get chatEmptyTitle => 'नमस्कार, मी Saathi';

  @override
  String get chatEmptyBody =>
      'पैशांची कोणतीही काळजी तुमच्या शब्दांत सांगा: रुग्णालयाचे बिल, फसवणूक, उशिरा आलेला पगार किंवा मोठी खरेदी. प्रत्येक आकडा कुठून आला तेही मी दाखवतो.';

  @override
  String get chatStarterCar => 'मला कार खरेदी करायची आहे';

  @override
  String get chatStarterSalary => 'माझा पगार उशिरा आहे';

  @override
  String get chatStarterHospital => 'रुग्णालयात आणीबाणी आहे';

  @override
  String get chatStarterScam => 'माझी फसवणूक झाली';

  @override
  String get chatHint => 'तुमची पैशांची काळजी लिहा…';

  @override
  String get chatSend => 'पाठवा';

  @override
  String get chatMicStart => 'बोलून सांगा';

  @override
  String get chatMicStop => 'रेकॉर्डिंग थांबवा';

  @override
  String get chatTranscriptCheck => 'तुम्ही हेच म्हणालात ना ते तपासा, मग पाठवा.';

  @override
  String get chatTyping => 'Saathi लिहित आहे…';

  @override
  String chatYouSaid(String text) {
    return 'तुम्ही म्हणालात: $text';
  }

  @override
  String chatSaathiSaid(String text) {
    return 'Saathi म्हणाला: $text';
  }

  @override
  String get chatNotSent => 'संदेश गेला नाही.';

  @override
  String get chatHistory => 'तुमची संभाषणे';

  @override
  String get chatNoConversations => 'अजून कोणतेही संभाषण नाही.';

  @override
  String get chatNewConversation => 'नवीन संभाषण';

  @override
  String chatUpdated(String date) {
    return '$date रोजी अपडेट झाले';
  }

  @override
  String chatOptionsFor(String title) {
    return '$title साठी पर्याय';
  }

  @override
  String get chatRename => 'नाव बदला';

  @override
  String get chatRenameTitle => 'संभाषणाचे नाव बदला';

  @override
  String get chatSave => 'सेव्ह करा';

  @override
  String get chatDelete => 'हटवा';

  @override
  String get chatDeleteConfirm => 'हे संभाषण हटवायचे? ते परत आणता येणार नाही.';

  @override
  String get chatCashflowTitle => 'तुमचा कॅश फ्लो';

  @override
  String chatBalanceOn(String date) {
    return '$date रोजी शिल्लक';
  }

  @override
  String chatLowestOn(String date) {
    return 'सर्वात कमी अंदाज, $date';
  }

  @override
  String chatNextEmiOn(String date) {
    return 'पुढचा EMI, $date';
  }

  @override
  String chatShortfallOn(String date) {
    return 'इतकी तूट, $date';
  }

  @override
  String chatBalanceTrend(int days) {
    return 'पुढील $days दिवसांतील अंदाजे शिल्लक';
  }

  @override
  String get goalsTitle => 'उद्दिष्टे';

  @override
  String get goalsAdd => 'उद्दिष्ट जोडा';

  @override
  String get goalsEmptyTitle => 'अजून कोणतेही उद्दिष्ट नाही';

  @override
  String get goalsEmptyBody =>
      'कार, घर किंवा अडीअडचणीसाठी बचत करताय? उद्दिष्ट जोडा, दर महिन्याला किती बाजूला ठेवायचे ते Saathi सांगेल.';

  @override
  String get goalsAskHint =>
      'किंवा Saathi ला तुमच्या शब्दांत सांगा, उदा. “मला डिसेंबर 2028 पर्यंत कारसाठी 10 लाख वाचवायचे आहेत”.';

  @override
  String get goalsAskSaathi => 'Saathi ला विचारा';

  @override
  String goalsCompletedSection(int count) {
    return 'पूर्ण झालेली ($count)';
  }

  @override
  String get goalsAllComplete => 'तुमची सगळी उद्दिष्टे पूर्ण झाली. तयार असाल तेव्हा नवे उद्दिष्ट जोडा.';

  @override
  String get goalsStatusActive => 'सुरू';

  @override
  String get goalsStatusPaused => 'थांबवलेले';

  @override
  String get goalsStatusCompleted => 'पूर्ण';

  @override
  String goalsSavedOf(String saved, String target) {
    return '$target पैकी $saved जमा';
  }

  @override
  String goalsProgress(int percent) {
    return '$percent% जमा';
  }

  @override
  String get goalsRemaining => 'अजून जमवायचे';

  @override
  String get goalsRequiredMonthly => 'दर महिन्याला लागणारे';

  @override
  String get goalsTargetMonth => 'उद्दिष्टाचा महिना';

  @override
  String get goalsExpected => 'पूर्ण होण्याचा अंदाज';

  @override
  String get goalsOnTrack => 'उद्दिष्टाच्या महिन्यापर्यंत पोहोचण्याच्या मार्गावर';

  @override
  String get goalsOffTrack => 'सध्याच्या मासिक बचतीने उद्दिष्ट वेळेत पूर्ण होणार नाही';

  @override
  String goalsOptionsFor(String name) {
    return '$name साठी पर्याय';
  }

  @override
  String get goalsEdit => 'बदला';

  @override
  String get goalsPause => 'थांबवा';

  @override
  String get goalsResume => 'पुन्हा सुरू करा';

  @override
  String get goalsComplete => 'पूर्ण झाले म्हणून खूण करा';

  @override
  String get goalsReopen => 'पुन्हा उघडा';

  @override
  String get goalsDelete => 'हटवा';

  @override
  String goalsDeleteConfirm(String name) {
    return '“$name” हे उद्दिष्ट हटवायचे? ते परत आणता येणार नाही.';
  }

  @override
  String get goalsNewTitle => 'नवे उद्दिष्ट';

  @override
  String get goalsEditTitle => 'उद्दिष्ट बदला';

  @override
  String get goalsName => 'उद्दिष्टाचे नाव';

  @override
  String get goalsType => 'कशासाठी';

  @override
  String get goalsTargetAmount => 'एकूण रक्कम (₹)';

  @override
  String get goalsCurrentSavings => 'आतापर्यंत जमा (₹)';

  @override
  String get goalsMonthlyContribution => 'दरमहा बचत (₹, ऐच्छिक)';

  @override
  String get goalsTargetMonthOptional => 'उद्दिष्टाचा महिना (ऐच्छिक)';

  @override
  String get goalsNoTargetMonth => 'ठरवलेला नाही';

  @override
  String get goalsClearMonth => 'उद्दिष्टाचा महिना काढा';

  @override
  String get goalsPickMonth => 'उद्दिष्टाचा महिना निवडा';

  @override
  String get goalsPreviousYear => 'मागील वर्ष';

  @override
  String get goalsNextYear => 'पुढील वर्ष';

  @override
  String get goalsPriority => 'प्राधान्य';

  @override
  String get goalsPriorityHigh => 'जास्त';

  @override
  String get goalsPriorityMedium => 'मध्यम';

  @override
  String get goalsPriorityLow => 'कमी';

  @override
  String get goalsTypeEmergencyFund => 'आपत्कालीन निधी';

  @override
  String get goalsTypeHome => 'घर';

  @override
  String get goalsTypeVehicle => 'गाडी';

  @override
  String get goalsTypeEducation => 'शिक्षण';

  @override
  String get goalsTypeWedding => 'लग्न';

  @override
  String get goalsTypeTravel => 'प्रवास';

  @override
  String get goalsTypeRetirement => 'निवृत्ती';

  @override
  String get goalsTypeDebtRepayment => 'कर्ज फेडणे';

  @override
  String get goalsTypeCustom => 'इतर';

  @override
  String get goalsFieldRequired => 'हे भरणे आवश्यक आहे';

  @override
  String get goalsChooseType => 'एक प्रकार निवडा';

  @override
  String get goalsAmountFormat => 'रक्कम अंकांत लिहा, उदा. 150000';

  @override
  String get goalsSave => 'उद्दिष्ट सेव्ह करा';

  @override
  String get goalsSavedTitle => 'उद्दिष्ट सेव्ह झाले';

  @override
  String get goalsSavedBody => 'तुम्ही दिलेल्या माहितीवरून Saathi ने हे आकडे काढले आहेत.';

  @override
  String get goalsDone => 'ठीक आहे';

  @override
  String get goalsDraftTitle => 'बचतीचे उद्दिष्ट';

  @override
  String get goalsTarget => 'एकूण रक्कम';

  @override
  String get goalsSavedSoFar => 'आतापर्यंत जमा';

  @override
  String get goalsHomeTitle => 'तुमची उद्दिष्टे';

  @override
  String get goalsHomeEmpty => 'कशासाठी बचत करताय? उद्दिष्ट ठरवा, दर महिन्याला किती बाजूला ठेवायचे ते Saathi दाखवेल.';

  @override
  String get goalsSetGoal => 'उद्दिष्ट ठरवा';

  @override
  String goalsNeededEachMonth(String amount) {
    return 'दर महिन्याला लागणारे: $amount';
  }

  @override
  String get goalsYes => 'हो';

  @override
  String get goalsNo => 'नाही';

  @override
  String get loansTitle => 'कर्जांची तुलना';

  @override
  String get loansMoreSubtitle => 'प्रत्येक कर्जाच्या जास्तीत जास्त खर्चानुसार क्रम';

  @override
  String get loansIntro =>
      'प्रत्येक कर्जदाता तुमच्याकडून किती घेऊ शकतो ते एकत्र पाहा. अर्ज तुम्ही कर्जदात्याच्या स्वतःच्या वेबसाइटवर करता.';

  @override
  String get loansCategory => 'कर्जाचा प्रकार';

  @override
  String get loansCategoryPersonal => 'वैयक्तिक';

  @override
  String get loansCategoryCar => 'कार';

  @override
  String get loansCategoryTwoWheeler => 'दुचाकी';

  @override
  String get loansCategoryHome => 'घर';

  @override
  String get loansAmount => 'कर्जाची रक्कम (₹)';

  @override
  String get loansTenure => 'कर्जाचा कालावधी';

  @override
  String loansTenureUsual(int months) {
    return 'रिकामे ठेवल्यास नेहमीचा कालावधी: $months महिने';
  }

  @override
  String get loansTenureDefault => 'रिकामे ठेवल्यास नेहमीचा कालावधी';

  @override
  String get loansMonths => 'महिने';

  @override
  String get loansYears => 'वर्षे';

  @override
  String loansTenureRange(int min, int max) {
    return '$min ते $max महिन्यांच्या दरम्यान निवडा';
  }

  @override
  String get loansWholeNumber => 'पूर्ण संख्या लिहा, उदा. 5';

  @override
  String get loansFieldRequired => 'हे भरणे आवश्यक आहे';

  @override
  String get loansAmountFormat => 'रक्कम अंकांत लिहा, उदा. 500000';

  @override
  String get loansCompare => 'तुलना करा';

  @override
  String loansResultsFor(String amount, int months) {
    return '$amount, $months महिन्यांसाठी';
  }

  @override
  String get loansRankingNote =>
      'क्रम प्रत्येक कर्ज तुम्हाला एकूण जास्तीत जास्त किती पडू शकते (व्याज आणि शुल्क) यावर आहे, सर्वात कमी जाहिरात केलेल्या दरावर नाही. FinSaathi कर्जदात्यांकडून काहीही कमवत नाही.';

  @override
  String get loansWhyOrder => 'हा क्रम का';

  @override
  String get loansRate => 'व्याजदर';

  @override
  String loansRateRange(String min, String max) {
    return 'वार्षिक $min% ते $max%';
  }

  @override
  String loansRateFrom(String min) {
    return 'वार्षिक $min% पासून';
  }

  @override
  String get loansEmi => 'दरमहा EMI';

  @override
  String get loansTotalCost => 'एकूण खर्च (व्याज + शुल्क)';

  @override
  String get loansFees => 'प्रोसेसिंग शुल्क';

  @override
  String loansFeeWithGst(String fee) {
    return '$fee, GST सह';
  }

  @override
  String get loansAprMax => 'APR, जास्तीत जास्त';

  @override
  String get loansNotPublished => 'प्रकाशित नाही';

  @override
  String loansMoneyRange(String min, String max) {
    return '$min ते $max';
  }

  @override
  String loansMoneyFrom(String min) {
    return '$min पासून; जास्तीत जास्त प्रकाशित नाही';
  }

  @override
  String loansChecked(String date) {
    return '$date रोजी तपासले';
  }

  @override
  String get loansVisitLender => 'कर्जदात्याची साइट उघडा';

  @override
  String get loansOpenFailed => 'कर्जदात्याचे पेज उघडता आले नाही.';

  @override
  String loansIneligibleSection(int count) {
    return 'ही रक्कम किंवा कालावधी देत नाहीत ($count)';
  }

  @override
  String get loansNoQuotes => 'आमच्या यादीतील कोणताही कर्जदाता हे कर्ज देत नाही.';

  @override
  String loansAlsoFrom(String pages) {
    return 'येथेही वाचले: $pages';
  }

  @override
  String get loansCompareAll => 'सर्व कर्जदात्यांची तुलना करा';

  @override
  String get loansTopLenders => 'या कर्जासाठी कर्जदाते';

  @override
  String get affordTitle => 'मला हे परवडेल का?';

  @override
  String get affordMoreSubtitle => 'तुमच्या स्वतःच्या आकड्यांवरून निर्णय आणि पर्याय';

  @override
  String get affordIntro => 'तुम्हाला काय घ्यायचे आहे ते Saathi ला सांगा. तो तुमचे पैसे तपासून पर्याय दाखवेल.';

  @override
  String get affordItem => 'तुम्ही काय घेताय?';

  @override
  String get affordItemHint => 'उदा. कार, फोन, घर';

  @override
  String get affordPrice => 'किंमत (₹)';

  @override
  String get affordDownPayment => 'किती डाउन पेमेंट करायचा विचार आहे (₹, ऐच्छिक)';

  @override
  String get affordMoneyTitle => 'तुमचे दरमहा पैसे';

  @override
  String get affordMoneyBody => 'Saathi ला तुमचे मासिक उत्पन्न आणि खर्च हवे आहेत. अंदाजे आकडेही चालतील.';

  @override
  String get affordIncome => 'मासिक उत्पन्न (₹)';

  @override
  String get affordExpenses => 'मासिक खर्च, EMI सोडून (₹)';

  @override
  String get affordEmis => 'दरमहा आधीच भरत असलेले EMI (₹, ऐच्छिक)';

  @override
  String get affordSavings => 'वापरता येणारी बचत (₹, ऐच्छिक)';

  @override
  String get affordCheck => 'तपासा';

  @override
  String get affordNeedsTitle => 'Saathi ला काही आकडे हवे आहेत';

  @override
  String get affordNeedsBody => 'खाली तुमचे मासिक उत्पन्न आणि खर्च भरा, किंवा तुमच्या बँकेचा डेटा वापरा.';

  @override
  String get affordVerdictYes => 'हो, तुम्हाला हे परवडेल';

  @override
  String get affordVerdictPlan => 'हो, योजनेसह';

  @override
  String get affordVerdictNotNow => 'आत्ता नाही';

  @override
  String get affordWhyYes => 'तुम्ही रोख पैसे देऊ शकता आणि तरीही तुमची आपत्कालीन बचत राहील.';

  @override
  String affordWhyWait(int months) {
    return 'आधी $months महिने बचत करा, मग आपत्कालीन बचतीला हात न लावता घ्या.';
  }

  @override
  String get affordWhyLoan => 'कर्जदात्याच्या सर्वात जास्त प्रकाशित दरानेही कर्ज तुमच्या बजेटमध्ये बसते.';

  @override
  String get affordWhyNotNow =>
      'आत्ता कोणताही पर्याय सुरक्षा तपासणीत बसत नाही. दरमहा थोडे पैसे मोकळे केल्यास मदत होईल.';

  @override
  String get affordRecommended => 'Saathi ची सूचना';

  @override
  String get affordScenarios => 'सर्व पर्याय';

  @override
  String get affordScenarioCash => 'रोख पैसे द्या';

  @override
  String get affordScenarioWait => 'आधी बचत करा';

  @override
  String affordScenarioLoanDown(String percent) {
    return '$percent% डाउन पेमेंटसह कर्ज';
  }

  @override
  String get affordScenarioLoanNoDown => 'डाउन पेमेंटशिवाय कर्ज';

  @override
  String get affordScenarioLoanYourDown => 'तुमच्या डाउन पेमेंटसह कर्ज';

  @override
  String get affordScenarioLoanMinDown => 'किमान परवानगी असलेल्या डाउन पेमेंटसह कर्ज';

  @override
  String get affordScenarioLoan => 'वैयक्तिक कर्ज';

  @override
  String get affordStatusComfortable => 'आरामात';

  @override
  String get affordStatusManageable => 'जमण्यासारखे';

  @override
  String get affordStatusHighStress => 'खूप ताण';

  @override
  String get affordStatusNotPossible => 'शक्य नाही';

  @override
  String get affordPaidFromSavings => 'बचतीतून भरले';

  @override
  String get affordSavingsAfter => 'नंतर उरलेली बचत';

  @override
  String get affordDownPaymentLine => 'डाउन पेमेंट';

  @override
  String get affordLoanAmount => 'कर्जाची रक्कम';

  @override
  String get affordEmiToIncome => 'उत्पन्नातील सर्व EMI चा वाटा';

  @override
  String get affordWaitMonths => 'बचतीचे महिने';

  @override
  String get affordMonthlySaving => 'दरमहा बचत';

  @override
  String get affordLender => 'गणनेसाठी घेतलेला कर्जदाता';

  @override
  String get affordReasonNeedsBuffer => 'यात तुमची आपत्कालीन बचत वापरली जाईल.';

  @override
  String get affordReasonShortOfSavings => 'हे तुमच्या बचतीपेक्षा जास्त आहे.';

  @override
  String get affordReasonDownPaymentAboveSpare => 'डाउन पेमेंटमुळे तुमची आपत्कालीन बचत कमी होईल.';

  @override
  String get affordReasonFailsEmiCheck => 'सर्वात जास्त प्रकाशित दराने EMI तुमच्या उत्पन्नाच्या मानाने खूप जास्त आहे.';

  @override
  String get affordReasonNoLender => 'आमच्या यादीतील कोणताही कर्जदाता हे कर्ज देत नाही.';

  @override
  String get affordReasonNoFreeCash => 'दरमहा बचतीसाठी काहीच उरत नाही.';

  @override
  String get affordReasonLongWait => 'बचत करायला खूप वेळ लागेल.';

  @override
  String get affordReasonWaitTooLong => 'दरमहा सध्या जितके पैसे उरतात, त्यातून बचत करायला खूप जास्त वेळ लागेल.';

  @override
  String affordReasonWaitTooLongYears(int years) {
    return 'दरमहा सध्या जितके पैसे उरतात, त्यातून बचत करायला $years वर्षांपेक्षा जास्त वेळ लागेल.';
  }

  @override
  String affordReasonWaitTooLongMonths(int months) {
    return 'दरमहा सध्या जितके पैसे उरतात, त्यातून बचत करायला $months महिन्यांपेक्षा जास्त वेळ लागेल.';
  }

  @override
  String affordGoalDelayed(String goal, int months) {
    return 'यामुळे $goal ला $months महिने उशीर होईल.';
  }

  @override
  String affordGoalDelayedUntil(String goal, int months, String date) {
    return 'यामुळे $goal ला $months महिने उशीर होईल, $date पर्यंत.';
  }

  @override
  String affordGoalOk(String goal) {
    return 'तुमचे उद्दिष्ट $goal वेळेवर राहील.';
  }

  @override
  String get affordSourceAccounts => 'तुमच्या जोडलेल्या खात्यांमधून';

  @override
  String get affordSourceEntered => 'तुम्ही भरलेल्या माहितीवरून';

  @override
  String get affordSourceMixed => 'तुमची जोडलेली खाती आणि तुम्ही भरलेल्या माहितीवरून';

  @override
  String get affordUseBankTitle => 'त्याऐवजी माझ्या बँकेचा डेटा वापरा';

  @override
  String get affordUseBankBody =>
      'या तपासणीसाठी तुमचे बँक खाते एकदा वाचण्याची परवानगी द्या, म्हणजे टाइप करावे लागणार नाही. 30 दिवसांनी हटवले जाते.';

  @override
  String get voiceListen => 'ऐका';

  @override
  String get voiceStop => 'थांबवा';

  @override
  String get voiceConsentTitle => 'Sarvam AI सोबत आवाज वापरायचा?';

  @override
  String get voiceConsentBody =>
      'तुमचे बोलणे लिखित शब्दांत बदलण्यासाठी आणि साथीची उत्तरे वाचून दाखवण्यासाठी, साथी तुमचे रेकॉर्डिंग किंवा मजकूर प्रक्रियेसाठी Sarvam AI (एक भारतीय स्पीच सेवा) कडे पाठवतो. साथी ऑडिओ साठवत नाही. तुम्ही हे सेटिंग्जमध्ये बंद करू शकता.';

  @override
  String get voiceConsentAllow => 'परवानगी द्या';

  @override
  String get voiceConsentDecline => 'आत्ता नाही';

  @override
  String get voiceConsentDeclined => 'आवाज बंद आहे. तुम्ही लिहू शकता.';

  @override
  String get liveVoiceStart => 'साथीशी बोला';

  @override
  String get liveVoiceEnd => 'आवाज बंद करा';

  @override
  String get liveVoiceClose => 'बंद करा';

  @override
  String get liveVoiceConnecting => 'जोडत आहोत…';

  @override
  String get liveVoiceListening => 'ऐकत आहोत. तयार असाल तेव्हा बोला.';

  @override
  String get liveVoiceSpeaking => 'साथी बोलत आहे. मध्येच बोलून थांबवू शकता.';

  @override
  String get liveVoicePushToTalk => 'दाबून बोला (गोंगाटाच्या ठिकाणी)';

  @override
  String get liveVoicePushToTalkNote => 'बदलल्यावर नवीन आवाजी संभाषण सुरू होईल.';

  @override
  String get liveVoiceHold => 'दाबून धरा आणि बोला';

  @override
  String get liveVoiceHolding => 'ऐकत आहोत… बोलून झाल्यावर सोडा.';

  @override
  String get liveVoiceYou => 'तुम्ही';

  @override
  String get liveVoiceSaathi => 'साथी';

  @override
  String get liveVoiceUseWords => 'मी जे बोललो ते वापरा';

  @override
  String liveVoiceLatency(String seconds) {
    return 'तुम्ही थांबल्यानंतर $seconds सेकंदांनी उत्तर सुरू झाले';
  }

  @override
  String get liveVoiceEnded => 'आवाजी संभाषण संपले.';

  @override
  String get liveVoiceUnavailable => 'लाइव्ह आवाज सध्या उपलब्ध नाही. तुम्ही लिहू शकता.';

  @override
  String get liveVoiceSignIn => 'आवाज वापरण्यासाठी पुन्हा साइन इन करा.';

  @override
  String get liveVoiceDropped => 'आवाजाचे कनेक्शन तुटले. पुन्हा प्रयत्न करा किंवा लिहा.';

  @override
  String get liveVoiceFailed => 'काही अडचणीमुळे आवाज थांबला. पुन्हा प्रयत्न करा किंवा लिहा.';

  @override
  String get liveVoiceConsentTitle => 'Google Gemini सोबत साथीशी लाइव्ह बोलायचे?';

  @override
  String get liveVoiceConsentBody =>
      'लाइव्ह संभाषणासाठी साथी तुमचा आवाज Google Cloud वरील Google च्या Gemini सेवेकडे पाठवतो, जी तो भारताबाहेरही प्रक्रिया करू शकते, आणि तिची बोललेली उत्तरे ऐकवतो. संभाषण संपल्यानंतर साथी ऑडिओ किंवा लिखित संभाषण ठेवत नाही. तुम्ही हे सेटिंग्जमध्ये बंद करू शकता.';

  @override
  String get liveVoiceConsentAllow => 'परवानगी द्या';

  @override
  String get liveVoiceConsentDecline => 'आत्ता नाही';

  @override
  String get liveVoiceConsentDeclined => 'लाइव्ह आवाज बंद आहे. तुम्ही लिहू शकता.';

  @override
  String get liveVoiceSettingTitle => 'Google Gemini सोबत लाइव्ह आवाज';

  @override
  String get liveVoiceSettingBody => 'लाइव्ह संभाषणासाठी साथी तुमचा आवाज Google Gemini कडे पाठवू शकतो';

  @override
  String get voiceSettingTitle => 'Sarvam AI सोबत आवाज';

  @override
  String get voiceSettingBody =>
      'रेकॉर्डिंग आणि वाचून दाखवायचा मजकूर प्रक्रियेसाठी Sarvam AI कडे जातो; साथी ऑडिओ साठवत नाही';

  @override
  String get insightsTitle => 'माहिती';

  @override
  String get insightsMoreSubtitle => 'खर्च, नेट वर्थ, क्रेडिट हेल्थ आणि जर-तर';

  @override
  String get insightsTabSpending => 'खर्च';

  @override
  String get insightsTabNetWorth => 'नेट वर्थ';

  @override
  String get insightsTabCredit => 'क्रेडिट';

  @override
  String get insightsTabWhatIf => 'जर-तर';

  @override
  String get insightsIncome => 'उत्पन्न';

  @override
  String get insightsSpent => 'खर्च केले';

  @override
  String get insightsInvested => 'गुंतवणूक केली';

  @override
  String get insightsSaved => 'बचत';

  @override
  String insightsChangeFrom(String month) {
    return '$month पासून खर्चातील बदल';
  }

  @override
  String get insightsCategories => 'पैसे कुठे गेले';

  @override
  String get insightsTips => 'लक्ष देण्यासारखे';

  @override
  String get insightsHealth => 'आर्थिक आरोग्य';

  @override
  String insightsOutOf(String value, String max) {
    return '$max पैकी $value';
  }

  @override
  String get insightsNeedsConsent => 'यासाठी साथीला तुमचा बँक डेटा वाचण्याची संमती हवी.';

  @override
  String get insightsGiveConsent => 'संमती द्या';

  @override
  String get insightsAssets => 'तुमच्याकडे काय आहे';

  @override
  String get insightsLiabilities => 'तुमचे देणे';

  @override
  String get insightsNetWorth => 'नेट वर्थ';

  @override
  String get insightsLiquid => 'बँक खाती आणि एफडी';

  @override
  String get insightsAllocation => 'पैसे कसे विभागले आहेत';

  @override
  String get insightsLiabilitiesPrompt =>
      'साथीला अजून तुमची कर्जे आणि कार्डची थकबाकी माहीत नाही. नेट वर्थ पाहण्यासाठी तुमच्या क्रेडिट रिपोर्टला परवानगी द्या.';

  @override
  String get insightsOpenCredit => 'क्रेडिट हेल्थ सेट करा';

  @override
  String get insightsCreditEstimate => 'साथीचा अंदाज, ब्युरो स्कोअर नाही';

  @override
  String get insightsCreditConsentBody =>
      'तुमची क्रेडिट हेल्थ अंदाजण्यासाठी आणि ती कशाने बदलेल हे दाखवण्यासाठी साथीला तुमचा क्रेडिट रिपोर्ट आणू द्या. संमती मागे घेतल्यावर रिपोर्ट हटवला जातो.';

  @override
  String get insightsCreditGrant => 'क्रेडिट रिपोर्टला परवानगी द्या';

  @override
  String get insightsCreditGrantConfirm => 'साथी ब्युरोकडून तुमचा क्रेडिट रिपोर्ट आणेल. पुढे जायचे?';

  @override
  String get insightsCreditRevoke => 'संमती मागे घ्या';

  @override
  String get insightsCreditRevokeConfirm => 'संमती मागे घ्यायची? साथी तुमचा क्रेडिट रिपोर्ट हटवेल.';

  @override
  String insightsCreditScale(String min, String max) {
    return '$min ते $max च्या प्रमाणावर';
  }

  @override
  String get insightsCreditFactors => 'अंदाज कशावरून ठरतो';

  @override
  String get insightsCreditTry => 'तो कशाने बदलेल';

  @override
  String insightsCreditAfter(String after, String change) {
    return 'नंतरचा अंदाज: $after ($change)';
  }

  @override
  String insightsWhatIfDelay(int days) {
    return 'पगार $days दिवस उशिरा';
  }

  @override
  String get insightsWhatIfSkip => 'ही देयके वगळा';

  @override
  String get insightsWhatIfShortfall => 'तूट';

  @override
  String get insightsWhatIfNoShortfall => 'तूट नाही: तुमची शिल्लक किमान मर्यादेच्या वर राहील.';

  @override
  String insightsWhatIfLowest(String date) {
    return 'सर्वात कमी शिल्लक, $date';
  }

  @override
  String get insightsWhatIfPayday => 'पगार अपेक्षित';

  @override
  String get insightsWhatIfWithout => 'जर-तर शिवाय तूट';

  @override
  String get insightsWhatIfFixes => 'भरून काढण्याचे मार्ग';

  @override
  String get insightsWhatIfCheapest => 'सर्वात स्वस्त योजना';

  @override
  String get insightsCost => 'खर्च';

  @override
  String get insightsCostUnknown => 'खर्च माहीत नाही';

  @override
  String get coachStatementsTitle => 'स्टेटमेंट';

  @override
  String get coachStatementsMoreSubtitle => 'बँक स्टेटमेंट (PDF किंवा CSV) अपलोड करा';

  @override
  String get coachStatementsIntro =>
      'तुमचे बँक स्टेटमेंट PDF किंवा CSV फाइल म्हणून जोडा. FinSaathi तुमचे व्यवहार वाचते, आधीपासून असलेले वगळते आणि त्यांना वर्गांमध्ये विभागते.';

  @override
  String get coachStatementsConsent =>
      'मी माझेच स्टेटमेंट अपलोड करत आहे; FinSaathi ते एन्क्रिप्ट करून ठेवते आणि इम्पोर्ट हटवल्यावर ते हटवते';

  @override
  String get coachStatementsPick => 'PDF किंवा CSV फाइल निवडा';

  @override
  String coachStatementsUploading(String percent) {
    return 'अपलोड होत आहे $percent%';
  }

  @override
  String get coachStatementsTooBig =>
      'फाइल खूप मोठी आहे. बँकेतून कमी कालावधीचे स्टेटमेंट डाउनलोड करून पुन्हा प्रयत्न करा.';

  @override
  String get coachStatementsWrongType =>
      'FinSaathi PDF आणि CSV स्टेटमेंट वाचू शकते. बँकेतून स्टेटमेंट PDF किंवा CSV मध्ये डाउनलोड करून पुन्हा प्रयत्न करा.';

  @override
  String get coachStatementsSummaryTitle => 'स्टेटमेंट जोडले';

  @override
  String coachStatementsPeriod(String from, String to) {
    return '$from ते $to';
  }

  @override
  String get coachImportRowsRead => 'वाचलेले व्यवहार';

  @override
  String get coachImportRowsAdded => 'जोडले';

  @override
  String get coachImportRowsDuplicate => 'डुप्लिकेट, वगळले';

  @override
  String get coachImportRowsUnreadable => 'न वाचता आलेल्या ओळी';

  @override
  String coachImportUnreadableRow(String row, String reason) {
    return 'ओळ $row: $reason';
  }

  @override
  String get coachImportsTitle => 'तुमची स्टेटमेंट';

  @override
  String get coachImportsEmpty => 'अजून कोणतेही स्टेटमेंट नाही.';

  @override
  String coachImportCounts(String added, String duplicates, String unreadable) {
    return '$added जोडले · $duplicates डुप्लिकेट · $unreadable न वाचलेले';
  }

  @override
  String get coachImportDelete => 'स्टेटमेंट हटवा';

  @override
  String get coachImportDeleteConfirm =>
      'हे स्टेटमेंट हटवायचे? FinSaathi फाइल आणि त्यातून वाचलेला प्रत्येक व्यवहार हटवेल.';

  @override
  String coachImportDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'स्टेटमेंट हटवले. $count व्यवहार काढले.',
      one: 'स्टेटमेंट हटवले. 1 व्यवहार काढला.',
    );
    return '$_temp0';
  }

  @override
  String get coachViewTransactions => 'व्यवहार पहा';

  @override
  String get coachTransactionsTitle => 'व्यवहार';

  @override
  String get coachTransactionsMoreSubtitle => 'तुमचे व्यवहार आणि त्यांचे वर्ग';

  @override
  String get coachTransactionsAllMonths => 'सर्व महिने';

  @override
  String get coachTransactionsAllCategories => 'सर्व वर्ग';

  @override
  String get coachTransactionsMonth => 'महिना';

  @override
  String get coachTransactionsCategory => 'वर्ग';

  @override
  String get coachTransactionsSearch => 'शोधा';

  @override
  String get coachTransactionsEmpty => 'कोणतेही व्यवहार सापडले नाहीत. येथे व्यवहार पाहण्यासाठी स्टेटमेंट जोडा.';

  @override
  String get coachTransactionsLoadMore => 'आणखी दाखवा';

  @override
  String get coachTransactionsLearned => 'शिकलेले';

  @override
  String get coachTransactionsYouSet => 'तुम्ही निवडले';

  @override
  String get coachFixTitle => 'वर्ग बदला';

  @override
  String get coachFixApplyThis => 'फक्त हा एक';

  @override
  String get coachFixApplySimilar => 'असे सर्व';

  @override
  String get coachFixApply => 'लागू करा';

  @override
  String coachFixPreviewTitle(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'मागील $count व्यवहारांवर लागू करायचे?',
      one: 'मागील 1 व्यवहारावर लागू करायचे?',
    );
    return '$_temp0';
  }

  @override
  String coachFixPreviewBody(String match) {
    return '$match शी जुळणाऱ्या नवीन व्यवहारांसाठीही FinSaathi हे लक्षात ठेवेल.';
  }

  @override
  String get coachFixSamples => 'उदाहरणे';

  @override
  String get coachFixDone => 'वर्ग बदलला';

  @override
  String coachFixDoneSimilar(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'आणखी $count व्यवहारांचा वर्ग बदलला',
      one: 'आणखी 1 व्यवहाराचा वर्ग बदलला',
    );
    return '$_temp0';
  }

  @override
  String get coachRulesTitle => 'शिकलेले नियम';

  @override
  String get coachRulesMoreSubtitle => 'तुमच्या दुरुस्त्यांमधून FinSaathi ने शिकलेले वर्ग';

  @override
  String get coachRulesEmpty =>
      'अजून कोणताही शिकलेला नियम नाही. एखाद्या व्यवहाराचा वर्ग बदला आणि \'असे सर्व\' निवडा, FinSaathi शिकेल.';

  @override
  String coachRuleHits(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count वेळा वापरला', one: '1 वेळा वापरला');
    return '$_temp0';
  }

  @override
  String get coachRuleKindUpi => 'UPI आयडी';

  @override
  String get coachRuleKindCounterparty => 'घेणारा';

  @override
  String get coachRuleKindNarration => 'वर्णनात';

  @override
  String get coachRuleDelete => 'नियम हटवा';

  @override
  String coachRuleDeleteConfirm(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'या नियमाने केलेले $count बदल परत घ्यायचे?',
      one: 'या नियमाने केलेला 1 बदल परत घ्यायचा?',
    );
    return '$_temp0';
  }

  @override
  String coachRuleDeleted(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: 'नियम हटवला. $count व्यवहार पूर्वीसारखे झाले.',
      one: 'नियम हटवला. 1 व्यवहार पूर्वीसारखा झाला.',
    );
    return '$_temp0';
  }

  @override
  String get coachHomeAddStatement => 'स्टेटमेंट जोडा';

  @override
  String get coachPdfPasswordTitle => 'या PDF ला पासवर्ड आहे';

  @override
  String get coachPdfPasswordBody =>
      'स्टेटमेंटचा पासवर्ड लिहा (बँकेच्या ईमेलमध्ये दिलेला असतो). FinSaathi तो फक्त ही फाइल उघडण्यासाठी वापरते आणि कधीही सेव्ह करत नाही.';

  @override
  String get coachPdfPasswordWrong => 'या पासवर्डने फाइल उघडली नाही. तपासून पुन्हा प्रयत्न करा.';

  @override
  String get coachPdfPasswordLabel => 'PDF पासवर्ड';

  @override
  String get coachPdfPasswordOpen => 'फाइल उघडा';

  @override
  String get coachImportNeedsReview => 'एकदा तपासा';

  @override
  String get coachImportNeedsReviewBody =>
      'FinSaathi ने जे वाचता आले ते जोडले, पण काहीतरी जुळत नाही. या बेरजांवर विसंबण्यापूर्वी तपासा.';

  @override
  String get coachReviewBalanceMismatch =>
      'वाचलेले व्यवहार स्टेटमेंटवर छापलेल्या क्लोजिंग बॅलन्सशी जुळत नाहीत. काही ओळी सुटल्या असतील.';

  @override
  String get coachReviewGap => 'स्पष्ट करायचा फरक';

  @override
  String get coachReviewScanned =>
      'ही PDF स्कॅन केलेली दिसते, त्यात वाचण्याजोगा मजकूर नाही. बँकेची स्वतःची PDF किंवा CSV डाउनलोड करा.';

  @override
  String get coachReviewRowsDropped => 'काही सुचवलेल्या ओळी वगळल्या कारण त्यांची रक्कम फाइलमध्ये नाही.';

  @override
  String get coachImportSmsName => 'बँक SMS';

  @override
  String coachImportUnreadableSms(String row, String reason) {
    return 'SMS $row: $reason';
  }

  @override
  String get coachStatementsPasteSms => 'बँक SMS पेस्ट करा';

  @override
  String get coachSmsTitle => 'बँक SMS पेस्ट करा';

  @override
  String get coachSmsIntro =>
      'बँकेचे व्यवहाराचे SMS कॉपी करून इथे पेस्ट करा, प्रत्येक SMS वेगळ्या ब्लॉकमध्ये आणि मध्ये एक रिकामी ओळ. तुम्ही SMS FinSaathi वर शेअरही करू शकता.';

  @override
  String get coachSmsHint => 'SMS इथे पेस्ट करा';

  @override
  String coachSmsCount(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count SMS',
      one: '1 SMS',
      zero: 'अजून SMS नाही',
    );
    return '$_temp0';
  }

  @override
  String coachSmsTooMany(int max) {
    return 'एका वेळी जास्तीत जास्त $max SMS.';
  }

  @override
  String get coachSmsConsent =>
      'हे माझे स्वतःचे बँक SMS आहेत; FinSaathi फक्त व्यवहार वाचते आणि इम्पोर्ट हटवल्यावर ते हटवते';

  @override
  String get coachSmsSubmit => 'हे SMS वाचा';

  @override
  String get coachSmsAutoNote =>
      'FinSaathi तुमचा SMS इनबॉक्स स्वतः वाचत नाही. Android वर बँक SMS आपोआप वाचण्यासाठी Google Play ची मंजुरी लागते, म्हणून सध्या ते पेस्ट किंवा शेअर करा.';

  @override
  String get coachSmsSummaryTitle => 'SMS वाचले';

  @override
  String get coachSmsSent => 'पाठवलेले SMS';

  @override
  String get coachSmsIgnored => 'वगळले (OTP, ऑफर, अयशस्वी)';

  @override
  String get coachSmsLeftOutNote => 'OTP, ऑफर आणि अयशस्वी पेमेंट व्यवहार नाहीत, म्हणून ते वगळले जातात.';

  @override
  String get coachSubsTitle => 'सबस्क्रिप्शन';

  @override
  String get coachSubsMoreSubtitle => 'दर महिन्याला किंवा वर्षाला तुम्ही कशासाठी पैसे भरता';

  @override
  String get coachSubsMonthly => 'दर महिन्याला';

  @override
  String get coachSubsYearly => 'दर वर्षी';

  @override
  String get coachSubsCounted => 'मोजलेली सबस्क्रिप्शन';

  @override
  String get coachSubsNote =>
      'FinSaathi तुमच्या जोडलेल्या खात्यांत, स्टेटमेंटमध्ये आणि SMS मध्ये सबस्क्रिप्शन शोधते. तुम्ही ते अजून वापरता की नाही हे त्याला कळत नाही, म्हणून ते तुम्हाला विचारते.';

  @override
  String get coachSubsEmpty =>
      'अजून कोणतेही सबस्क्रिप्शन सापडले नाही. स्टेटमेंट किंवा बँक SMS जोडा म्हणजे FinSaathi पाहू शकेल.';

  @override
  String coachSubsNext(String date) {
    return 'पुढील पेमेंट $date ला अपेक्षित';
  }

  @override
  String coachSubsLastSeen(String date) {
    return 'शेवटचे पेमेंट $date';
  }

  @override
  String coachSubsPriceChange(String from, String to) {
    return 'किंमत $from वरून $to झाली';
  }

  @override
  String coachSubsMissed(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count अपेक्षित पेमेंट आली नाहीत',
      one: '1 अपेक्षित पेमेंट आले नाही',
    );
    return '$_temp0';
  }

  @override
  String get coachSubsCheckIn => 'अजून वापरता? खाली FinSaathi ला सांगा.';

  @override
  String get coachSubsSeenOnce => 'आतापर्यंत एकदाच दिसले';

  @override
  String get coachSubsDuplicatesTitle => 'कदाचित तुम्ही दोनदा पैसे भरत आहात';

  @override
  String coachSubsDuplicate(String merchants, String yearly) {
    return '$merchants: मिळून वर्षाला $yearly. सगळ्यांची गरज आहे का?';
  }

  @override
  String coachSubsAmountCadence(String amount, String cadence) {
    return '$amount · $cadence';
  }

  @override
  String get coachSubsCadenceMonthly => 'दर महिन्याला';

  @override
  String get coachSubsCadenceQuarterly => 'दर 3 महिन्यांनी';

  @override
  String get coachSubsCadenceAnnual => 'दर वर्षी';

  @override
  String get coachSubsStatusActive => 'चालू';

  @override
  String get coachSubsStatusNew => 'नवीन';

  @override
  String get coachSubsStatusPriceChanged => 'किंमत वाढली';

  @override
  String get coachSubsStatusMissed => 'पेमेंट आले नाही';

  @override
  String get coachSubsStatusStopped => 'बंद झाले असावे';

  @override
  String get coachSubsStatusUnused => 'वापरत नाही';

  @override
  String get coachSubsStatusIgnored => 'दुर्लक्षित';

  @override
  String get coachSubsUsing => 'अजून वापरतो';

  @override
  String get coachSubsNotUsing => 'वापरत नाही';

  @override
  String get coachSubsIgnore => 'दुर्लक्ष करा';

  @override
  String get coachSubsSavedUsing => 'धन्यवाद. FinSaathi नंतर पुन्हा विचारेल.';

  @override
  String get coachSubsSavedNotUsing => 'ठीक आहे. FinSaathi तुम्हाला ते रद्द करण्याची आठवण करेल.';

  @override
  String get coachSubsSavedIgnore => 'ठीक आहे. FinSaathi याबद्दल अलर्ट पाठवणार नाही.';

  @override
  String coachSubsRules(String source, String date) {
    return 'मर्यादा: $source, $date ला तपासल्या';
  }

  @override
  String get coachSubsOpen => 'सबस्क्रिप्शन पाहा';

  @override
  String coachRules(String source, String date) {
    return 'नियम: $source, $date ला तपासले';
  }

  @override
  String get coachModelling => 'अंदाज आहे, सल्ला नाही';

  @override
  String get coachYouEntered => 'तुम्ही भरले';

  @override
  String get coachInvalidAmount => 'आकडा भरा, उदा. 25000';

  @override
  String get coachProfileTitle => 'पैशांची प्रोफाइल';

  @override
  String get coachProfileMoreSubtitle => 'उत्पन्न, ठरलेले खर्च, इमर्जन्सी फंड आणि उद्दिष्टे';

  @override
  String get coachProfileIntro =>
      'तुमच्या खात्यांमधून आणि स्टेटमेंटमधून FinSaathi ला तुमच्या पैशांबद्दल काय माहीत आहे. चुकीचा अंदाज असेल तर दुरुस्त करा.';

  @override
  String get coachProfileEdit => 'तुमचे आकडे बदला';

  @override
  String get coachProfileIncome => 'उत्पन्न';

  @override
  String get coachProfileIncomeMonthly => 'महिन्याचे उत्पन्न';

  @override
  String get coachProfileUnknown => 'अजून माहीत नाही';

  @override
  String get coachProfileFixed => 'ठरलेले खर्च';

  @override
  String get coachProfileFixedTotal => 'दरमहा ठरलेले खर्च';

  @override
  String get coachProfileVariable => 'बदलता खर्च';

  @override
  String coachProfileVariableTotal(String months) {
    return 'महिन्याची सरासरी ($months महिने)';
  }

  @override
  String get coachProfileFreeCash => 'दरमहा उरते';

  @override
  String get coachProfileEmergency => 'इमर्जन्सी फंड';

  @override
  String coachProfileEmergencyCover(String months, String target) {
    return '$target पैकी $months महिन्यांची सोय';
  }

  @override
  String get coachProfileLiquid => 'बँक बॅलन्स';

  @override
  String get coachProfileEssential => 'दरमहा आवश्यक खर्च';

  @override
  String get coachProfileTarget => 'उद्दिष्ट';

  @override
  String get coachProfileGap => 'अजून जमवायचे';

  @override
  String get coachProfileDebts => 'कर्ज';

  @override
  String get coachProfileEmis => 'दरमहा EMI';

  @override
  String get coachProfileEmiNoLender => 'एक कर्ज EMI';

  @override
  String get coachProfileOutstanding => 'एकूण थकबाकी';

  @override
  String get coachProfileGoals => 'उद्दिष्टे';

  @override
  String coachProfileGoalTarget(String amount, String date) {
    return '$date पर्यंत $amount';
  }

  @override
  String get coachProfileGoalNeeded => 'दरमहा लागणारे';

  @override
  String get coachProfileGoalFinish => 'पूर्ण होण्याचा अंदाज';

  @override
  String get coachProfileOnTrack => 'योग्य मार्गावर';

  @override
  String get coachProfileBehind => 'मागे';

  @override
  String get coachProfileBackOnTrack => 'पुन्हा योग्य मार्गावर आणा';

  @override
  String get coachProfileNetWorth => 'नेट वर्थ';

  @override
  String get coachProfileNeedsTitle => 'प्रोफाइल पूर्ण करण्यासाठी';

  @override
  String get coachProfileNeedAccountData =>
      'खर्चाची संमती द्या किंवा स्टेटमेंट अपलोड करा, म्हणजे FinSaathi तुमचे उत्पन्न आणि खर्च काढू शकेल.';

  @override
  String get coachProfileNeedIncome => 'FinSaathi ला अजून तुमचे महिन्याचे उत्पन्न माहीत नाही. तुम्ही ते भरू शकता.';

  @override
  String get coachProfileNeedNetWorth => 'नेट वर्थसाठी नेट-वर्थ संमती लागते.';

  @override
  String get coachProfileNeedLiabilities => 'थकीत कर्जे तुमच्या क्रेडिट रिपोर्टमधून येतात, त्यासाठी वेगळी संमती लागते.';

  @override
  String get coachProfileNeedGoals => 'नियोजनासाठी तारखेसह एक उद्दिष्ट जोडा.';

  @override
  String get coachProfileNeedThirtyDay => '30 दिवसांच्या अंदाजासाठी \'जर असे झाले तर\' संमती लागते.';

  @override
  String get coachProfileGiveConsent => 'संमती द्या';

  @override
  String get coachProfileEnterIncome => 'उत्पन्न भरा';

  @override
  String get coachProfileAddGoal => 'उद्दिष्ट जोडा';

  @override
  String get coachProfileHistory => 'काय बदलले';

  @override
  String get coachProfileHistoryEmpty =>
      'अजून कोणताही बदल नाही. FinSaathi दर महिन्याला आणि प्रत्येक बदल किंवा अपलोडनंतर स्नॅपशॉट घेते.';

  @override
  String coachProfileSnapshot(String month, String reason) {
    return '$month · $reason';
  }

  @override
  String get coachProfileSnapshotMonthly => 'महिन्याचा स्नॅपशॉट';

  @override
  String get coachProfileSnapshotEdit => 'तुमच्या बदलानंतर';

  @override
  String get coachProfileSnapshotImport => 'अपलोडनंतर';

  @override
  String coachProfileSnapshotFigures(String fixed, String variable) {
    return 'ठरलेले $fixed · बदलते $variable';
  }

  @override
  String get coachProfileEditTitle => 'तुमचे स्वतःचे आकडे';

  @override
  String get coachProfileEditBody =>
      'तुमचे आकडे FinSaathi ने काढलेल्या आकड्यांची जागा घेतील. काढलेला आकडा पुन्हा वापरण्यासाठी जागा रिकामी ठेवा.';

  @override
  String get coachProfileEditIncome => 'महिन्याचे उत्पन्न (₹)';

  @override
  String get coachProfileEditRent => 'महिन्याचे भाडे (₹)';

  @override
  String get coachProfileEditTarget => 'इमर्जन्सी फंड उद्दिष्ट (महिने)';

  @override
  String coachProfileEditNow(String value) {
    return 'सध्या वापरले: $value';
  }

  @override
  String get coachProfileSave => 'सेव्ह करा';

  @override
  String get coachProfileSaved => 'सेव्ह झाले. तुमची प्रोफाइल अपडेट झाली.';

  @override
  String get coachBudgetTitle => 'बजेट';

  @override
  String get coachBudgetMoreSubtitle => 'प्रत्येक श्रेणीसाठी महिन्याची योजना';

  @override
  String get coachBudgetIntro =>
      'प्रत्येक श्रेणीसाठी तुमची महिन्याची योजना. ती तुमच्या 3 महिन्यांच्या सरासरीवरून सुरू होते; कोणतीही रक्कम बदला आणि सेव्ह करा.';

  @override
  String coachBudgetAverage(String amount) {
    return '3 महिन्यांची सरासरी: $amount';
  }

  @override
  String get coachBudgetUnplanned => 'अजून योजनेत नाही';

  @override
  String get coachBudgetAmountLabel => 'महिन्याची योजना (₹)';

  @override
  String get coachBudgetCheck => 'योजना बसते का?';

  @override
  String get coachBudgetPlanTotal => 'योजनेची एकूण रक्कम';

  @override
  String get coachBudgetGoals => 'उद्दिष्टांसाठी';

  @override
  String get coachBudgetLeftOver => 'उरलेले';

  @override
  String get coachBudgetFits => 'तुमची योजना तुमच्या उत्पन्नात बसते.';

  @override
  String coachBudgetOverIncome(String amount) {
    return 'ठरलेल्या खर्चानंतरच्या उत्पन्नापेक्षा तुमची योजना आणि उद्दिष्टांची बचत दरमहा $amount ने जास्त आहे.';
  }

  @override
  String get coachBudgetTotalsNote => 'सेव्ह केल्यावर FinSaathi ही एकूण रक्कम पुन्हा काढते.';

  @override
  String get coachBudgetSave => 'योजना सेव्ह करा';

  @override
  String get coachBudgetSaved => 'योजना सेव्ह झाली.';

  @override
  String get coachPlanTitle => 'जर असे झाले तर…';

  @override
  String get coachPlanMoreSubtitle => 'बदल करून पाहा आणि उद्दिष्टे कशी सरकतात ते बघा';

  @override
  String get coachPlanIntro => 'बदल जोडा, मग \'हिशोब पाहा\' दाबा. FinSaathi तुमच्याच डेटावरून आकडे काढते.';

  @override
  String get coachPlanAdd => 'बदल जोडा';

  @override
  String get coachPlanTypeCategory => 'श्रेणीत कपात';

  @override
  String get coachPlanTypeFixed => 'ठरलेल्या खर्चात बदल';

  @override
  String get coachPlanTypeIncome => 'उत्पन्नात बदल';

  @override
  String get coachPlanTypeOneOff => 'एकदाचा खर्च';

  @override
  String get coachPlanTypeContribution => 'उद्दिष्टाची बचत';

  @override
  String get coachPlanTypePause => 'सबस्क्रिप्शन थांबवा';

  @override
  String get coachPlanCategory => 'श्रेणी';

  @override
  String coachPlanChangeBy(String pct) {
    return '$pct% बदल';
  }

  @override
  String get coachPlanAmount => 'रक्कम (₹)';

  @override
  String get coachPlanUp => 'वाढेल';

  @override
  String get coachPlanDown => 'कमी होईल';

  @override
  String get coachPlanByAmount => '₹ मध्ये';

  @override
  String get coachPlanByPct => '% मध्ये';

  @override
  String get coachPlanFrom => 'कधीपासून';

  @override
  String get coachPlanFromNow => 'आतापासून';

  @override
  String get coachPlanMonth => 'महिना';

  @override
  String get coachPlanLabel => 'कशासाठी (ऐच्छिक)';

  @override
  String get coachPlanGoal => 'उद्दिष्ट';

  @override
  String get coachPlanNewContribution => 'नवीन महिन्याची रक्कम (₹)';

  @override
  String get coachPlanSubscription => 'सबस्क्रिप्शन';

  @override
  String get coachPlanNoChoices => 'अजून निवडण्यासारखे काही नाही.';

  @override
  String get coachPlanRemove => 'काढा';

  @override
  String get coachPlanEmpty => 'सुरू करण्यासाठी वर एक बदल जोडा.';

  @override
  String get coachPlanSimulate => 'हिशोब पाहा';

  @override
  String get coachPlanStale => 'तुम्ही काहीतरी बदलले. अपडेटसाठी पुन्हा हिशोब पाहा.';

  @override
  String get coachPlanSave => 'सिनारिओ सेव्ह करा';

  @override
  String get coachPlanSaveTitle => 'या सिनारिओचे नाव';

  @override
  String get coachPlanSaved => 'सिनारिओ सेव्ह झाला.';

  @override
  String get coachPlanSavedTitle => 'सेव्ह केलेले सिनारिओ';

  @override
  String get coachPlanSavedEmpty => 'अजून सेव्ह केलेला सिनारिओ नाही.';

  @override
  String get coachPlanLoad => 'उघडा';

  @override
  String get coachPlanDelete => 'काढा';

  @override
  String coachPlanDeleteConfirm(String name) {
    return '\"$name\" काढायचा?';
  }

  @override
  String get coachPlanDeleted => 'सिनारिओ काढला.';

  @override
  String get coachPlanResult => 'आता आणि तुमच्या बदलांसह';

  @override
  String get coachPlanBaseline => 'आता';

  @override
  String get coachPlanScenario => 'बदलांसह';

  @override
  String coachPlanFreeCash(String month) {
    return '$month मध्ये उरलेले पैसे';
  }

  @override
  String get coachPlanEmergencyMonths => 'इमर्जन्सी फंड (महिने)';

  @override
  String get coachPlanShortfall => '30 दिवसांतील तूट';

  @override
  String get coachPlanNone => 'काही नाही';

  @override
  String get coachPlanGoalsTitle => 'तुमची उद्दिष्टे';

  @override
  String get coachPlanFinish => 'पूर्ण होईल';

  @override
  String coachPlanTargetDate(String date) {
    return 'उद्दिष्ट तारीख: $date';
  }

  @override
  String get coachPlanNotReached => 'दिसणाऱ्या काळात नाही';

  @override
  String coachPlanSooner(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count महिने आधी', one: '1 महिना आधी');
    return '$_temp0';
  }

  @override
  String coachPlanLater(int count) {
    String _temp0 = intl.Intl.pluralLogic(count, locale: localeName, other: '$count महिने उशिरा', one: '1 महिना उशिरा');
    return '$_temp0';
  }

  @override
  String get coachPlanNoChange => 'काही बदल नाही';

  @override
  String coachPlanOnTrackTitle(String goal) {
    return 'पुन्हा योग्य मार्गावर: $goal';
  }

  @override
  String coachPlanOnTrackNeeded(String amount) {
    return 'दरमहा आणखी $amount लागतील';
  }

  @override
  String coachPlanCut(String category, String pct) {
    return '$category: $pct% कपात';
  }

  @override
  String coachPlanCutDetail(String before, String after, String saving) {
    return '$before → $after, $saving बचत';
  }

  @override
  String get coachPlanTotalSaving => 'दरमहा बचत';

  @override
  String get coachPlanOnTrackAlready => 'हे उद्दिष्ट आधीच योग्य मार्गावर आहे.';

  @override
  String get coachPlanOnTrackPartly => 'FinSaathi च्या मर्यादेत या कपातींनी पूर्ण तूट भरत नाही.';

  @override
  String get coachPlanTryThese => 'हे प्लॅनरमध्ये करून पाहा';

  @override
  String get coachPlanDescIncome => 'उत्पन्न';

  @override
  String coachPlanDescChange(String what, String change) {
    return '$what: $change';
  }

  @override
  String coachPlanDescFrom(String change, String month) {
    return '$month पासून $change';
  }

  @override
  String coachPlanDescOneOff(String amount, String month) {
    return '$month मध्ये एकदा $amount';
  }

  @override
  String coachPlanDescContribution(String goal, String amount) {
    return '$goal: दरमहा $amount';
  }

  @override
  String coachPlanDescPause(String name) {
    return '$name थांबवा';
  }

  @override
  String coachPlanDescNewAmount(String amount) {
    return 'दरमहा $amount';
  }

  @override
  String get coachReviewTitle => 'मासिक आढावा';

  @override
  String get coachReviewMoreSubtitle => 'काय बदलले, काय चांगले झाले आणि करून पाहण्यासाठी एक अंदाज';

  @override
  String get coachReviewEmpty =>
      'आढाव्यासाठी अजून कोणताही महिना नाही. खात्याचा डेटा असलेला महिना संपल्यावर आढावा दिसेल.';

  @override
  String coachReviewReady(String month) {
    return 'तुमचा $month चा आढावा तयार आहे';
  }

  @override
  String get coachReviewReadyBody => 'काय बदलले, काय चांगले झाले आणि करून पाहण्यासाठी एक अंदाज पाहा.';

  @override
  String get coachReviewOpen => 'आढावा उघडा';

  @override
  String coachReviewAsOf(String date) {
    return '$date रोजी तयार';
  }

  @override
  String get coachReviewInShort => 'थोडक्यात';

  @override
  String get coachReviewMoneyIn => 'उत्पन्न';

  @override
  String get coachReviewSpending => 'खर्च';

  @override
  String get coachReviewKept => 'शिल्लक';

  @override
  String get coachReviewPlanTitle => 'प्लानच्या तुलनेत खर्च';

  @override
  String coachReviewPlanAmount(String amount) {
    return 'प्लान: $amount';
  }

  @override
  String get coachReviewPlannedTotal => 'प्लानमधील सर्व प्रकार';

  @override
  String get coachReviewOver => 'प्लानपेक्षा जास्त';

  @override
  String get coachReviewUnder => 'प्लानपेक्षा कमी';

  @override
  String get coachReviewOnPlan => 'प्लाननुसार';

  @override
  String get coachReviewChangesTitle => 'सर्वात मोठे बदल';

  @override
  String coachReviewComparedWith(String month) {
    return '$month च्या तुलनेत';
  }

  @override
  String get coachReviewNoChanges => 'मागच्या महिन्याच्या तुलनेत मोठा बदल नाही.';

  @override
  String coachReviewSubsCounts(int added, int changed, int unused) {
    return '$added नवीन, $changed ची किंमत बदलली, $unused जी तुम्ही वापरत नाही';
  }

  @override
  String get coachReviewSubsNoData => 'या महिन्याच्या डेटामध्ये कोणतेही सबस्क्रिप्शन सापडले नाही.';

  @override
  String coachReviewGoalSaved(int pct) {
    return '$pct% जमा';
  }

  @override
  String get coachReviewGoalThisMonth => 'या महिन्याचा तारखेवर परिणाम';

  @override
  String get coachReviewHealthTitle => 'आर्थिक आरोग्य स्कोअर';

  @override
  String get coachReviewHealthSame => 'मागच्या महिन्याइतकाच';

  @override
  String coachReviewHealthChange(String change) {
    return 'मागच्या महिन्याच्या तुलनेत $change';
  }

  @override
  String get coachReviewWinsTitle => 'काय चांगले झाले';

  @override
  String coachReviewWinLine(String amount) {
    return 'प्लानपेक्षा $amount कमी';
  }

  @override
  String get coachReviewNoWins => 'या महिन्यात कोणताही प्रकार प्लानपेक्षा कमी राहिला नाही.';

  @override
  String get coachReviewScenarioTitle => 'करून पाहण्यासाठी एक अंदाज';

  @override
  String coachReviewScenarioSaving(String amount) {
    return 'दरमहा $amount मोकळे होतात';
  }

  @override
  String get coachReviewTryInPlan => 'What if मध्ये करून पाहा';

  @override
  String get coachSeedPriya => 'प्रियाचा डेमो डेटा लोड करा';

  @override
  String get coachSignInPriya => 'प्रिया म्हणून साइन इन करा';

  @override
  String get approvalSheetTitle => 'तुमच्या आवाजाने आणि या फोनने मंजुरी द्या';

  @override
  String get approvalKfsTitle => 'की फॅक्ट स्टेटमेंट (मुख्य तथ्ये)';

  @override
  String get approvalKfsIntro => 'मंजुरी देण्यापूर्वी कर्जाच्या मुख्य गोष्टी वाचा.';

  @override
  String get approvalKfsProduct => 'कर्ज';

  @override
  String get approvalKfsPrincipal => 'कर्जाची रक्कम';

  @override
  String get approvalKfsRate => 'व्याजदर';

  @override
  String approvalKfsRateValue(String rate) {
    return 'वार्षिक $rate%';
  }

  @override
  String get approvalKfsMonths => 'परतफेडीचा कालावधी';

  @override
  String approvalKfsMonthsValue(int months) {
    return '$months महिने';
  }

  @override
  String get approvalKfsEmi => 'मासिक हप्ता (EMI)';

  @override
  String get approvalKfsInterest => 'एकूण व्याज';

  @override
  String get approvalKfsFee => 'प्रोसेसिंग फी';

  @override
  String get approvalKfsExtra => 'कर्जाचा एकूण खर्च';

  @override
  String get approvalKfsPaidTo => 'पैसे कोणाला जातील';

  @override
  String get approvalKfsOffer => 'ऑफर';

  @override
  String get approvalKfsAccept => 'मी वाचले. स्वीकारा';

  @override
  String get approvalSpokenTitle => 'बोलून मंजुरी द्या';

  @override
  String get approvalSpokenSay => '“हो, मंजूर” (किंवा “haan, approve”) आणि या रकमा बोला:';

  @override
  String get approvalSpokenSayNoAmount => '“हो, मंजूर” (किंवा “haan, approve”) असे बोला.';

  @override
  String get approvalSpokenListening => 'ऐकत आहोत… आता बोला';

  @override
  String get approvalSpokenStart => 'बोला';

  @override
  String approvalYouSaid(String text) {
    return 'तुम्ही म्हणालात: $text';
  }

  @override
  String approvalHeard(String amounts) {
    return 'साथीने ऐकले: $amounts';
  }

  @override
  String get approvalHeardNothing => 'साथीला कोणतीही रक्कम ऐकू आली नाही.';

  @override
  String approvalMissing(String amounts) {
    return 'अजून हवे: $amounts';
  }

  @override
  String approvalExtra(String amounts) {
    return 'या मंजुरीत नाही: $amounts';
  }

  @override
  String get approvalNoPhrase => 'रकमांसोबत “हो, मंजूर” असे बोला.';

  @override
  String get approvalTryAgain => 'जुळले नाही. कृपया पुन्हा बोला.';

  @override
  String approvalAttemptsLeft(int count) {
    String _temp0 = intl.Intl.pluralLogic(
      count,
      locale: localeName,
      other: '$count प्रयत्न बाकी',
      one: '1 प्रयत्न बाकी',
    );
    return '$_temp0';
  }

  @override
  String get approvalTypedLabel => 'पुष्टी टाइप करा (फक्त डीबग बिल्डमध्ये)';

  @override
  String get approvalTypedSend => 'तपासा';

  @override
  String get approvalVoiceNeeded => 'बोलून मंजुरी देण्यासाठी लाइव्ह व्हॉइस सुरू करा.';

  @override
  String get approvalDeviceTitle => 'या फोनवर खात्री करा';

  @override
  String get approvalDeviceBody =>
      'तुमचा फिंगरप्रिंट किंवा चेहरा अशी किल्ली उघडतो जी या फोनबाहेर कधीच जात नाही. तुम्ही जे बोललात त्यावरच ती सही करते.';

  @override
  String get approvalDeviceButton => 'फिंगरप्रिंट किंवा चेहऱ्याने मंजुरी द्या';

  @override
  String get approvalRegisterPromptTitle => 'या फोनवर मंजुरी सेट करा';

  @override
  String get approvalRegisterPromptSubtitle => 'प्रत्येक मंजुरीआधी साथी हे विचारेल';

  @override
  String get approvalSignPromptTitle => 'साथीमध्ये मंजुरी द्या';

  @override
  String get approvalSignPromptSubtitle => 'तुम्ही आत्ता जे बोललात त्यावर सही करा';

  @override
  String get approvalDeviceLabelAndroid => 'Android फोन';

  @override
  String get approvalDeviceLabelIos => 'iPhone';

  @override
  String get approvalBiometricUnavailable =>
      'या फोनवर मजबूत फिंगरप्रिंट किंवा फेस अनलॉक सेट नाही. सेटिंग्जमध्ये सेट करा आणि पुन्हा प्रयत्न करा.';

  @override
  String get approvalBiometricLockout => 'खूप वेळा प्रयत्न झाले. फोन PIN ने उघडा, थोडे थांबा आणि पुन्हा प्रयत्न करा.';

  @override
  String get approvalBiometricCancelled => 'सही झाली नाही. अजून काहीही केलेले नाही; तुम्ही पुन्हा प्रयत्न करू शकता.';

  @override
  String get approvalKeyInvalidated =>
      'तुमचे फिंगरप्रिंट किंवा चेहरा बदलला आहे, म्हणून या फोनची मंजुरीची किल्ली आता चालत नाही. ती पुन्हा सेट करा.';

  @override
  String get approvalSignatureRefused => 'साथी या फोनची सही तपासू शकला नाही. हा फोन पुन्हा सेट करा.';

  @override
  String get approvalChallengeStale => 'खूप वेळ लागला. पुन्हा प्रयत्न करा.';

  @override
  String get approvalRegisterAgain => 'हा फोन पुन्हा सेट करा';

  @override
  String get approvalOtherApprover =>
      'यासाठी खातेदाराची मंजुरी त्यांच्याच फोनवर लागते. त्यांना साथी उघडून मंजुरी द्यायला सांगा.';

  @override
  String get approvalEnded => 'ही मंजुरी रद्द झाली किंवा तिची वेळ संपली. काहीही केलेले नाही.';

  @override
  String get approvalStartAgain => 'पुन्हा सुरू करा';

  @override
  String get approvalDevicesTitle => 'मंजुरीचे फोन';

  @override
  String get approvalDevicesSubtitle => 'तुमच्या मंजुरीवर सही करू शकणारे फोन';

  @override
  String get approvalDevicesEmpty => 'अजून कोणताही फोन सेट नाही. पहिल्यांदा मंजुरी देताना साथी हा फोन सेट करेल.';

  @override
  String get approvalDeviceThisPhone => 'हा फोन';

  @override
  String approvalDeviceAdded(String date) {
    return '$date रोजी जोडला';
  }

  @override
  String approvalDeviceLastUsed(String date) {
    return 'शेवटचा वापर $date';
  }

  @override
  String get approvalDeviceRevoked => 'काढला';

  @override
  String get approvalDeviceRevoke => 'काढा';

  @override
  String get approvalDeviceRevokeConfirm => 'हा फोन काढायचा? त्यानंतर तो कोणतीही मंजुरी देऊ शकणार नाही.';

  @override
  String get approvalDeviceRevokedDone => 'काढला. आता तो मंजुरी देऊ शकत नाही.';

  @override
  String get demoTry => 'डेमो वापरून पाहा';

  @override
  String get demoTryNote => 'काल्पनिक कुटुंब, साइन-अपची गरज नाही. प्रत्येक व्यक्ती, खाते आणि पॉलिसी काल्पनिक आहे.';

  @override
  String get demoStarting => 'डेमो सुरू होत आहे…';

  @override
  String get demoOff => 'डेमो सध्या बंद आहे.';

  @override
  String demoRateLimited(int minutes) {
    String _temp0 = intl.Intl.pluralLogic(minutes, locale: localeName, other: '$minutes मिनिटांनी', one: '1 मिनिटाने');
    return 'इथून खूप डेमो सुरू झाले आहेत. $_temp0 पुन्हा प्रयत्न करा.';
  }

  @override
  String get demoFull => 'डेमो सध्या भरलेला आहे. काही मिनिटांनी पुन्हा प्रयत्न करा.';

  @override
  String get demoFailed => 'डेमो सुरू करता आला नाही. पुन्हा प्रयत्न करा.';

  @override
  String demoCardTitle(String time) {
    return 'डेमो कुटुंब · काल्पनिक लोक · $time ला संपेल';
  }

  @override
  String demoYouAre(String name) {
    return 'तुम्ही $name आहात';
  }

  @override
  String demoActAs(String name) {
    return '$name म्हणून पाहा';
  }

  @override
  String demoSwitched(String name) {
    return 'आता तुम्ही $name आहात';
  }

  @override
  String get demoBankTitle => 'डेमोमध्ये बँक जोडणे';

  @override
  String demoBankSandbox(String provider, String fip, String otp, String mobile) {
    return 'बँक जोडताना $provider उघडेल. टेस्ट बँक $fip निवडा आणि OTP $otp टाका. नोंदवलेला मोबाइल: $mobile.';
  }

  @override
  String demoBankOthers(String names) {
    return 'या डेमोमध्ये सँडबॉक्समधून बँक जोडणे $names यांच्यासाठी सेट केले आहे. वापरून पाहण्यासाठी त्यांच्या रूपात पाहा.';
  }

  @override
  String demoBankSynthetic(String label) {
    return '$label: या डेमोमधील बँक डेटा काल्पनिक आहे.';
  }
}
