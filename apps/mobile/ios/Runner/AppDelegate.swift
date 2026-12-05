import CryptoKit
import Flutter
import LocalAuthentication
import Security
import UIKit

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  private var approvalKeys: ApprovalKeys?

  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)
    if let registrar = engineBridge.pluginRegistry.registrar(forPlugin: "ApprovalKeys") {
      approvalKeys = ApprovalKeys(messenger: registrar.messenger())
    }
  }
}

/// Approval keys (G4, docs/GEMINI_PROTOTYPE_PLAN.md §5 step 4): an EC P-256 key in the Secure Enclave that signs only
/// after Face ID or Touch ID with the biometrics enrolled when it was made. The private key never leaves the enclave;
/// the server verifies the signatures against the public key registered with it. See lib/core/approval_keys.dart.
// TODO(verify): build and run on an iPhone with Face ID or Touch ID (written on Windows; not compiled yet).
final class ApprovalKeys {
  private let channel: FlutterMethodChannel

  init(messenger: FlutterBinaryMessenger) {
    channel = FlutterMethodChannel(name: "in.finsaathi.app/approval_keys", binaryMessenger: messenger)
    channel.setMethodCallHandler { [weak self] call, result in
      self?.handle(call, result: result)
    }
  }

  private func handle(_ call: FlutterMethodCall, result: @escaping FlutterResult) {
    let args = call.arguments as? [String: Any] ?? [:]
    let alias = args["alias"] as? String ?? ""
    switch call.method {
    case "isAvailable":
      result(isAvailable())
    case "createKey":
      createKey(alias: alias, result: result)
    case "sign":
      guard let payload = Data(base64Encoded: args["payload"] as? String ?? "") else {
        result(FlutterError(code: "failed", message: "The payload is not base64", details: nil))
        return
      }
      sign(alias: alias, payload: payload, title: args["title"] as? String ?? "", cancel: args["cancel"] as? String, result: result)
    case "deleteKey":
      deleteKey(alias: alias)
      result(nil)
    default:
      result(FlutterMethodNotImplemented)
    }
  }

  private func tag(_ alias: String) -> Data { Data(alias.utf8) }

  private func isAvailable() -> [String: Any?] {
    let context = LAContext()
    var error: NSError?
    let biometric = context.canEvaluatePolicy(.deviceOwnerAuthenticationWithBiometrics, error: &error)
    guard SecureEnclave.isAvailable else { return ["available": false, "reason": "no_secure_enclave"] }
    guard biometric else {
      let reason: String
      switch (error as? LAError)?.code {
      case .biometryNotEnrolled: reason = "none_enrolled"
      case .biometryNotAvailable: reason = "no_hardware"
      case .biometryLockout: reason = "lockout"
      case .passcodeNotSet: reason = "passcode_not_set"
      default: reason = "unavailable"
      }
      return ["available": false, "reason": reason]
    }
    return ["available": true, "reason": nil]
  }

  private func createKey(alias: String, result: @escaping FlutterResult) {
    deleteKey(alias: alias)
    var error: Unmanaged<CFError>?
    guard let access = SecAccessControlCreateWithFlags(
      nil,
      kSecAttrAccessibleWhenPasscodeSetThisDeviceOnly,
      [.privateKeyUsage, .biometryCurrentSet],
      &error
    ) else {
      result(FlutterError(code: "unavailable", message: Self.describe(error), details: nil))
      return
    }
    let attributes: [String: Any] = [
      kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
      kSecAttrKeySizeInBits as String: 256,
      kSecAttrTokenID as String: kSecAttrTokenIDSecureEnclave,
      kSecPrivateKeyAttrs as String: [
        kSecAttrIsPermanent as String: true,
        kSecAttrApplicationTag as String: tag(alias),
        kSecAttrAccessControl as String: access,
      ] as [String: Any],
    ]
    guard let key = SecKeyCreateRandomKey(attributes as CFDictionary, &error) else {
      result(FlutterError(code: "unavailable", message: Self.describe(error), details: nil))
      return
    }
    // The 65-byte uncompressed X9.63 point (04 || X || Y); the server accepts it as well as SPKI DER.
    guard let publicKey = SecKeyCopyPublicKey(key),
          let point = SecKeyCopyExternalRepresentation(publicKey, &error) as Data? else {
      result(FlutterError(code: "failed", message: Self.describe(error), details: nil))
      return
    }
    // TODO(verify): App Attest (DCAppAttestService) for an attestation chain; out of scope, so none is sent.
    result(["publicKey": point.base64EncodedString(), "attestation": [String]()])
  }

  private func sign(alias: String, payload: Data, title: String, cancel: String?, result: @escaping FlutterResult) {
    let context = LAContext()
    context.localizedReason = title
    if let cancel = cancel { context.localizedCancelTitle = cancel }
    let query: [String: Any] = [
      kSecClass as String: kSecClassKey,
      kSecAttrApplicationTag as String: tag(alias),
      kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
      kSecReturnRef as String: true,
      kSecUseAuthenticationContext as String: context,
    ]
    var item: CFTypeRef?
    let status = SecItemCopyMatching(query as CFDictionary, &item)
    guard status == errSecSuccess, let found = item else {
      result(FlutterError(code: "key_invalidated", message: "No approval key on this phone (\(status))", details: nil))
      return
    }
    let key = found as! SecKey  // swiftlint:disable:this force_cast
    // The biometric prompt runs inside SecKeyCreateSignature: keep it off the main thread.
    DispatchQueue.global(qos: .userInitiated).async {
      var error: Unmanaged<CFError>?
      let signature = SecKeyCreateSignature(key, .ecdsaSignatureMessageX962SHA256, payload as CFData, &error) as Data?
      DispatchQueue.main.async {
        if let signature = signature {
          result(["signature": signature.base64EncodedString()])
        } else {
          result(Self.signError(error))
        }
      }
    }
  }

  private func deleteKey(alias: String) {
    let query: [String: Any] = [
      kSecClass as String: kSecClassKey,
      kSecAttrApplicationTag as String: tag(alias),
      kSecAttrKeyType as String: kSecAttrKeyTypeECSECPrimeRandom,
    ]
    SecItemDelete(query as CFDictionary)
  }

  private static func describe(_ error: Unmanaged<CFError>?) -> String? {
    error.map { ($0.takeRetainedValue() as Error).localizedDescription }
  }

  private static func signError(_ error: Unmanaged<CFError>?) -> FlutterError {
    guard let failure = error?.takeRetainedValue() as Error? else {
      return FlutterError(code: "failed", message: nil, details: nil)
    }
    let nsError = failure as NSError
    let code: String
    if nsError.domain == LAErrorDomain {
      switch LAError.Code(rawValue: nsError.code) {
      case .userCancel, .appCancel, .systemCancel, .userFallback: code = "cancelled"
      case .biometryLockout: code = "lockout"
      case .biometryNotAvailable, .biometryNotEnrolled, .passcodeNotSet: code = "unavailable"
      case .invalidContext: code = "key_invalidated"
      default: code = "failed"
      }
    } else if nsError.domain == NSOSStatusErrorDomain && OSStatus(nsError.code) == errSecItemNotFound {
      // biometryCurrentSet: the enrolled faces or fingers changed, so the enclave no longer releases the key.
      code = "key_invalidated"
    } else if nsError.domain == NSOSStatusErrorDomain && OSStatus(nsError.code) == errSecUserCanceled {
      code = "cancelled"
    } else {
      code = "failed"
    }
    return FlutterError(code: code, message: failure.localizedDescription, details: nil)
  }
}
