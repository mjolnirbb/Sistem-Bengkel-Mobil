plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.bengkel.sistemmobil"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.bengkel.sistemmobil"
        minSdk = 26
        targetSdk = 34
        // Workflow GitHub Actions mengisi VERSION_CODE/VERSION_NAME dari run number.
        // Fallback lokal supaya build di komputer tetap jalan.
        versionCode = System.getenv("VERSION_CODE")?.toIntOrNull() ?: 1
        versionName = System.getenv("VERSION_NAME") ?: "1.0.0"
    }

    signingConfigs {
        create("release") {
            // Diisi dari secrets workflow. Tanpa secret (build lokal) config ini
            // kosong dan assembleRelease menghasilkan APK unsigned, bukan error.
            val keystorePath = System.getenv("KEYSTORE_FILE")
            if (!keystorePath.isNullOrEmpty()) {
                storeFile = file(keystorePath)
                storePassword = System.getenv("KEY_STORE_PASSWORD")
                keyAlias = System.getenv("ALIAS")
                keyPassword = System.getenv("KEY_PASSWORD")
            }
        }
    }

    buildTypes {
        getByName("release") {
            isMinifyEnabled = false
            if (!System.getenv("KEYSTORE_FILE").isNullOrEmpty()) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

// Tanpa dependency eksternal: WebView + Bluetooth + update semua pakai Android SDK murni.
