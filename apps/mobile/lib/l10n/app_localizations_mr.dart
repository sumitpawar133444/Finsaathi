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
}
