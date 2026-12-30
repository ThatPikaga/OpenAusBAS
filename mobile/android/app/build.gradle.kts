import java.io.File
import org.gradle.api.GradleException

plugins {
    id("com.android.application")
    // The Flutter Gradle Plugin must be applied after the Android and Kotlin Gradle plugins.
    id("dev.flutter.flutter-gradle-plugin")
}

val releaseKeystorePath: String? =
    System.getenv("ANDROID_KEYSTORE_PATH")
        ?: (project.findProperty("ANDROID_KEYSTORE_PATH") as String?)
val releaseKeystorePassword: String? =
    System.getenv("ANDROID_KEYSTORE_PASSWORD")
        ?: (project.findProperty("ANDROID_KEYSTORE_PASSWORD") as String?)
val releaseKeyAlias: String? =
    System.getenv("ANDROID_KEY_ALIAS")
        ?: (project.findProperty("ANDROID_KEY_ALIAS") as String?)
val releaseKeyPassword: String? =
    System.getenv("ANDROID_KEY_PASSWORD")
        ?: (project.findProperty("ANDROID_KEY_PASSWORD") as String?)
val releaseSigningRequested = listOf(
    releaseKeystorePath,
    releaseKeystorePassword,
    releaseKeyAlias,
).any { !it.isNullOrBlank() }
val releaseKeystoreFile = releaseKeystorePath
    ?.takeIf { it.isNotBlank() }
    ?.let { File(it) }
val releaseSigningReady = releaseKeystoreFile?.isFile == true &&
    !releaseKeystorePassword.isNullOrBlank() &&
    !releaseKeyAlias.isNullOrBlank()
if (releaseSigningRequested && !releaseSigningReady) {
    throw GradleException(
        "Incomplete Android release signing config: set ANDROID_KEYSTORE_PATH, " +
            "ANDROID_KEYSTORE_PASSWORD and ANDROID_KEY_ALIAS (and optionally " +
            "ANDROID_KEY_PASSWORD) as environment variables or Gradle properties.",
    )
}

android {
    namespace = "au.openausbas.app"
    compileSdk = flutter.compileSdkVersion
    ndkVersion = flutter.ndkVersion

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    defaultConfig {
        applicationId = "au.openausbas.app"
        // You can update the following values to match your application needs.
        // For more information, see: https://flutter.dev/to/review-gradle-config.
        minSdk = flutter.minSdkVersion
        targetSdk = flutter.targetSdkVersion
        // Uses the version code from pubspec.yaml. When using split APKs, 1000 * ABI_VERSION
        // is added automatically by Flutter. (https://developer.android.com/studio/build/configure-apk-splits#configure-APK-versions)
        // You can force using the value of versionCode by specifying the `-P force-version-code-ignoring-abi=true`
        // flag during build.
        versionCode = flutter.versionCode
        versionName = flutter.versionName
    }

    lint {
        // Android lint (AGP 8.x) crashes on JavaDoc inside some plugin sources
        // with a JavaDocParser NoSuchMethodError, which fails the release build
        // for a reason unrelated to this app. `flutter analyze` and the test
        // suite are our static checks.
        checkReleaseBuilds = false
        abortOnError = false
    }

    signingConfigs {
        if (releaseSigningReady) {
            create("release") {
                storeFile = releaseKeystoreFile
                storePassword = releaseKeystorePassword
                keyAlias = releaseKeyAlias
                keyPassword = releaseKeyPassword
                    ?.takeIf { it.isNotBlank() }
                    ?: releaseKeystorePassword
            }
        }
    }

    buildTypes {
        release {
            // Signed with the release keystore when configured; debug key fallback is for local tests.
            signingConfig = if (releaseSigningReady) {
                signingConfigs.getByName("release")
            } else {
                signingConfigs.getByName("debug")
            }
            // Shrink the APK, with the ML Kit keep rules in proguard-rules.pro.
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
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
