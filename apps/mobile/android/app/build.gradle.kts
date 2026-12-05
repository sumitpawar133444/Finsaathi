import java.io.FileInputStream
import java.util.Properties

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

// Release signing reads android/key.properties (never committed; see key.properties.example).
val keystoreProperties = Properties().apply {
    val file = rootProject.file("key.properties")
    if (file.exists()) FileInputStream(file).use { load(it) }
}
val hasUploadKey = keystoreProperties.getProperty("storeFile") != null

android {
    namespace = "in.finsaathi.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        // Permanent once the app is on Google Play.
        applicationId = "in.finsaathi.app"
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // From `version:` in pubspec.yaml (the number after "+" is the version code).
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    signingConfigs {
        if (hasUploadKey) {
            create("release") {
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
                storeFile = file(keystoreProperties.getProperty("storeFile"))
                storePassword = keystoreProperties.getProperty("storePassword")
            }
        }
    }

    buildTypes {
        release {
            // Without key.properties, release builds use the debug key so `flutter run --release` works locally.
            // Google Play rejects those, and bundleRelease below refuses to build one.
            signingConfig = signingConfigs.getByName(if (hasUploadKey) "release" else "debug")
        }
    }
}

tasks.matching { it.name == "bundleRelease" }.configureEach {
    doFirst {
        if (!hasUploadKey) {
            throw GradleException(
                "No upload key: create android/key.properties (see android/key.properties.example) before building " +
                    "the Play Store bundle.",
            )
        }
    }
}

kotlin {
    compilerOptions {
        jvmTarget = org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17
    }
}

flutter {
    source = "../.."
}

dependencies {
    // Theme.AppCompat for the launch theme (required by local_auth on Android 8 and below).
    implementation("androidx.appcompat:appcompat:1.7.0")
    // SMS User Consent API: reads the sign-in code from one SMS after the user allows it (lib/core/sms_code.dart).
    implementation("com.google.android.gms:play-services-auth-api-phone:18.1.0")
    // BiometricPrompt with BIOMETRIC_STRONG around a Keystore signature (approval keys, ApprovalKeys.kt).
    implementation("androidx.biometric:biometric:1.1.0")
}
