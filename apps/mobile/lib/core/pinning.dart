import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';

/// An HttpClient that trusts only certificates whose SHA-256 (of the DER bytes, base64) is in [pins].
///
/// The context trusts no roots, so every certificate reaches [HttpClient.badCertificateCallback], which accepts
/// exactly the pinned ones. With no pins (debug builds against a local API) the platform's normal checks apply.
HttpClient pinnedHttpClient(List<String> pins) {
  if (pins.isEmpty) return HttpClient();
  final allowed = pins.toSet();
  return HttpClient(context: SecurityContext(withTrustedRoots: false))
    ..badCertificateCallback = (certificate, host, port) => allowed.contains(certificatePin(certificate));
}

String certificatePin(X509Certificate certificate) => base64.encode(sha256.convert(certificate.der).bytes);
