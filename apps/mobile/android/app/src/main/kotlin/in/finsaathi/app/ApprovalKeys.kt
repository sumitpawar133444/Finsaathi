package `in`.finsaathi.app

import android.content.pm.PackageManager
import android.os.Build
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyPermanentlyInvalidatedException
import android.security.keystore.KeyProperties
import android.security.keystore.StrongBoxUnavailableException
import android.util.Base64
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import io.flutter.plugin.common.BinaryMessenger
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.security.KeyPairGenerator
import java.security.KeyStore
import java.security.PrivateKey
import java.security.Signature
import java.security.spec.ECGenParameterSpec

/**
 * Approval keys (G4, docs/GEMINI_PROTOTYPE_PLAN.md §5 step 4): an EC P-256 key in the Android Keystore that signs only
 * inside a BiometricPrompt with a strong (Class 3) biometric. The private key never leaves the keystore; the server
 * verifies SHA256withECDSA signatures against the public key registered with it. See lib/core/approval_keys.dart.
 */
class ApprovalKeys(private val activity: FragmentActivity, messenger: BinaryMessenger) {
    private val channel = MethodChannel(messenger, "in.finsaathi.app/approval_keys")

    init {
        channel.setMethodCallHandler { call, result ->
            try {
                when (call.method) {
                    "isAvailable" -> result.success(isAvailable())
                    "createKey" -> result.success(createKey(call))
                    "sign" -> sign(call, result)
                    "deleteKey" -> {
                        keyStore().deleteEntry(call.argument<String>("alias")!!)
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            } catch (error: KeyPermanentlyInvalidatedException) {
                result.error("key_invalidated", error.message, null)
            } catch (error: Exception) {
                result.error("failed", error.message, null)
            }
        }
    }

    private fun keyStore(): KeyStore = KeyStore.getInstance(KEYSTORE).apply { load(null) }

    private fun isAvailable(): Map<String, Any?> {
        val status = BiometricManager.from(activity).canAuthenticate(BIOMETRIC_STRONG)
        val reason = when (status) {
            BiometricManager.BIOMETRIC_SUCCESS -> null
            BiometricManager.BIOMETRIC_ERROR_NONE_ENROLLED -> "none_enrolled"
            BiometricManager.BIOMETRIC_ERROR_NO_HARDWARE -> "no_hardware"
            BiometricManager.BIOMETRIC_ERROR_HW_UNAVAILABLE -> "hardware_unavailable"
            BiometricManager.BIOMETRIC_ERROR_SECURITY_UPDATE_REQUIRED -> "security_update_required"
            else -> "unavailable"
        }
        return mapOf("available" to (status == BiometricManager.BIOMETRIC_SUCCESS), "reason" to reason)
    }

    private fun createKey(call: MethodCall): Map<String, Any?> {
        val alias = call.argument<String>("alias")!!
        val challenge = call.argument<String>("attestationChallenge")?.let { Base64.decode(it, Base64.DEFAULT) }
        val store = keyStore()
        if (store.containsAlias(alias)) store.deleteEntry(alias)
        // StrongBox (a separate secure chip) where the phone has one; otherwise the TEE-backed keystore.
        val strongBox = Build.VERSION.SDK_INT >= Build.VERSION_CODES.P &&
            activity.packageManager.hasSystemFeature(PackageManager.FEATURE_STRONGBOX_KEYSTORE)
        try {
            generate(alias, challenge, strongBox)
        } catch (error: Exception) {
            if (!strongBox || !isStrongBoxFailure(error)) throw error
            generate(alias, challenge, false)
        }
        val created = keyStore()
        val publicKey = created.getCertificate(alias).publicKey
        val chain = created.getCertificateChain(alias) ?: emptyArray()
        return mapOf(
            "publicKey" to Base64.encodeToString(publicKey.encoded, Base64.NO_WRAP),
            "attestation" to chain.map { Base64.encodeToString(it.encoded, Base64.NO_WRAP) },
        )
    }

    private fun isStrongBoxFailure(error: Exception): Boolean =
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.P &&
            (error is StrongBoxUnavailableException || error.cause is StrongBoxUnavailableException)

    private fun generate(alias: String, challenge: ByteArray?, strongBox: Boolean) {
        val spec = KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_SIGN)
            .setAlgorithmParameterSpec(ECGenParameterSpec("secp256r1"))
            .setDigests(KeyProperties.DIGEST_SHA256)
            .setUserAuthenticationRequired(true)
            .setInvalidatedByBiometricEnrollment(true)
            .apply {
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
                    // Timeout 0: every use needs its own biometric, through the CryptoObject below.
                    setUserAuthenticationParameters(0, KeyProperties.AUTH_BIOMETRIC_STRONG)
                } else {
                    @Suppress("DEPRECATION")
                    setUserAuthenticationValidityDurationSeconds(-1)
                }
                if (challenge != null) setAttestationChallenge(challenge)
                if (strongBox && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) setIsStrongBoxBacked(true)
            }
            .build()
        KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC, KEYSTORE).run {
            initialize(spec)
            generateKeyPair()
        }
    }

    private fun sign(call: MethodCall, result: MethodChannel.Result) {
        val alias = call.argument<String>("alias")!!
        val payload = Base64.decode(call.argument<String>("payload")!!, Base64.DEFAULT)
        val key = keyStore().getKey(alias, null) as? PrivateKey
        if (key == null) {
            result.error("key_invalidated", "No approval key on this phone", null)
            return
        }
        // Throws KeyPermanentlyInvalidatedException when a biometric was added or removed since the key was made.
        val signature = Signature.getInstance("SHA256withECDSA").apply { initSign(key) }
        var answered = false
        fun answer(block: () -> Unit) {
            if (answered) return
            answered = true
            block()
        }
        val callback = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(auth: BiometricPrompt.AuthenticationResult) {
                answer {
                    try {
                        val signer = auth.cryptoObject!!.signature!!
                        signer.update(payload)
                        result.success(mapOf("signature" to Base64.encodeToString(signer.sign(), Base64.NO_WRAP)))
                    } catch (error: Exception) {
                        result.error("failed", error.message, null)
                    }
                }
            }

            override fun onAuthenticationError(code: Int, message: CharSequence) {
                val reason = when (code) {
                    BiometricPrompt.ERROR_USER_CANCELED,
                    BiometricPrompt.ERROR_NEGATIVE_BUTTON,
                    BiometricPrompt.ERROR_CANCELED -> "cancelled"
                    BiometricPrompt.ERROR_LOCKOUT, BiometricPrompt.ERROR_LOCKOUT_PERMANENT -> "lockout"
                    BiometricPrompt.ERROR_HW_NOT_PRESENT,
                    BiometricPrompt.ERROR_HW_UNAVAILABLE,
                    BiometricPrompt.ERROR_NO_BIOMETRICS,
                    BiometricPrompt.ERROR_NO_DEVICE_CREDENTIAL,
                    BiometricPrompt.ERROR_SECURITY_UPDATE_REQUIRED -> "unavailable"
                    else -> "failed"
                }
                answer { result.error(reason, message.toString(), null) }
            }

            // A face or finger that did not match: the prompt stays open for another try.
            override fun onAuthenticationFailed() {}
        }
        val prompt = BiometricPrompt(activity, ContextCompat.getMainExecutor(activity), callback)
        val info = BiometricPrompt.PromptInfo.Builder()
            .setTitle(call.argument<String>("title") ?: "")
            .setSubtitle(call.argument<String>("subtitle"))
            .setNegativeButtonText(call.argument<String>("cancel") ?: "Cancel")
            .setAllowedAuthenticators(BIOMETRIC_STRONG)
            .setConfirmationRequired(true)
            .build()
        activity.runOnUiThread { prompt.authenticate(info, BiometricPrompt.CryptoObject(signature)) }
    }

    companion object {
        private const val KEYSTORE = "AndroidKeyStore"
    }
}
