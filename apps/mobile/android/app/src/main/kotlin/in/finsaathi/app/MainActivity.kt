package `in`.finsaathi.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.view.WindowManager
import androidx.activity.result.contract.ActivityResultContracts
import com.google.android.gms.auth.api.phone.SmsRetriever
import com.google.android.gms.common.api.CommonStatusCodes
import com.google.android.gms.common.api.Status
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

// FlutterFragmentActivity: local_auth and the approval keys need a FragmentActivity for BiometricPrompt.
class MainActivity : FlutterFragmentActivity() {
    private var smsChannel: MethodChannel? = null
    private var smsReceiver: BroadcastReceiver? = null

    // The system's "Allow Saathi to read this message?" prompt. Only an approved message comes back.
    private val smsConsent = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        val message = result.data?.getStringExtra(SmsRetriever.EXTRA_SMS_MESSAGE)
        if (result.resultCode == RESULT_OK && message != null) smsChannel?.invokeMethod("message", message)
        stopSmsConsent()
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        // Sensitive screens (plans, cases, appeals, vault) ask for FLAG_SECURE: no screenshots, recordings or
        // recent-apps previews while they are open. See lib/core/secure_screen.dart.
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "in.finsaathi.app/secure_window")
            .setMethodCallHandler { call, result ->
                if (call.method == "setSecure") {
                    val secure = call.arguments as? Boolean ?: false
                    runOnUiThread {
                        if (secure) {
                            window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        } else {
                            window.clearFlags(WindowManager.LayoutParams.FLAG_SECURE)
                        }
                        result.success(null)
                    }
                } else {
                    result.notImplemented()
                }
            }

        // Approval keys: a Keystore key unlocked by BiometricPrompt (BIOMETRIC_STRONG), which needs this FragmentActivity.
        // TODO(verify): run createKey/sign on a device with a Class 3 biometric (it compiles; no emulator check yet).
        ApprovalKeys(this, flutterEngine.dartExecutor.binaryMessenger)

        // Sign-in code from the SMS with the user's consent (Google Play services SMS User Consent API; no SMS
        // permission). See lib/core/sms_code.dart.
        // TODO(verify): try on a device with Play services (it compiles); follows developers.google.com/identity/sms-retriever/user-consent.
        smsChannel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "in.finsaathi.app/sms_consent").apply {
            setMethodCallHandler { call, result ->
                when (call.method) {
                    "start" -> startSmsConsent(result)
                    "stop" -> {
                        stopSmsConsent()
                        result.success(null)
                    }
                    else -> result.notImplemented()
                }
            }
        }
    }

    private fun startSmsConsent(result: MethodChannel.Result) {
        stopSmsConsent()
        val receiver = object : BroadcastReceiver() {
            override fun onReceive(context: Context, intent: Intent) {
                if (intent.action != SmsRetriever.SMS_RETRIEVED_ACTION) return
                val extras = intent.extras ?: return
                @Suppress("DEPRECATION")
                val status = extras.get(SmsRetriever.EXTRA_STATUS) as? Status ?: return
                if (status.statusCode != CommonStatusCodes.SUCCESS) return
                @Suppress("DEPRECATION")
                val consent = extras.getParcelable<Intent>(SmsRetriever.EXTRA_CONSENT_INTENT) ?: return
                // Only launch Google Play services' own prompt, never another app's activity.
                val target = consent.resolveActivity(packageManager) ?: return
                if (target.packageName != "com.google.android.gms") return
                smsConsent.launch(consent)
            }
        }
        val filter = IntentFilter(SmsRetriever.SMS_RETRIEVED_ACTION)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(receiver, filter, SmsRetriever.SEND_PERMISSION, null, Context.RECEIVER_EXPORTED)
        } else {
            registerReceiver(receiver, filter, SmsRetriever.SEND_PERMISSION, null)
        }
        smsReceiver = receiver
        SmsRetriever.getClient(this)
            .startSmsUserConsent(null)
            .addOnSuccessListener { result.success(true) }
            .addOnFailureListener { result.success(false) }
    }

    private fun stopSmsConsent() {
        smsReceiver?.let { runCatching { unregisterReceiver(it) } }
        smsReceiver = null
    }

    override fun onDestroy() {
        stopSmsConsent()
        super.onDestroy()
    }
}
