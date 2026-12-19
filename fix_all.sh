#!/data/data/com.termux/files/usr/bin/bash
set -u

ROOT="/sdcard/Download/RootLab"
cd "$ROOT" || { echo "ERROR: $ROOT not found"; exit 1; }

echo "════════════════════════════════════════════════════════"
echo " RootLab Comprehensive Fixer"
echo "════════════════════════════════════════════════════════"

echo "[1/5] Updating settings.gradle with Aliyun mirrors..."
cat > "$ROOT/settings.gradle" << 'SEOF'
pluginManagement {
    repositories {
        maven { url 'https://maven.aliyun.com/repository/google' }
        maven { url 'https://maven.aliyun.com/repository/public' }
        maven { url 'https://maven.aliyun.com/repository/gradle-plugin' }
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        maven { url 'https://maven.aliyun.com/repository/google' }
        maven { url 'https://maven.aliyun.com/repository/public' }
        google()
        mavenCentral()
    }
}
rootProject.name = "RootLab"
include ':app'
SEOF
echo "  OK"

echo ""
echo "[2/5] Updating AGP version in build.gradle..."
sed -i "s/id 'com.android.application' version '8.1.2'/id 'com.android.application' version '8.7.2'/" "$ROOT/build.gradle"
echo "  AGP set to 8.7.2 (compatible with Gradle 8.12)"

echo ""
echo "[3/5] Setting gradle.properties for Termux..."
if ! grep -q "^android.aapt2FromMavenOverride=" "$ROOT/gradle.properties" 2>/dev/null; then
    echo "" >> "$ROOT/gradle.properties"
    echo "android.aapt2FromMavenOverride=/data/data/com.termux/files/usr/bin/aapt2" >> "$ROOT/gradle.properties"
fi
if ! grep -q "^org.gradle.vfs.watch=" "$ROOT/gradle.properties" 2>/dev/null; then
    echo "org.gradle.vfs.watch=false" >> "$ROOT/gradle.properties"
fi
echo "  OK"

echo ""
echo "[4/5] Clearing Gradle caches..."
rm -rf "$HOME/.gradle/caches" 2>/dev/null
rm -rf "$ROOT/.gradle" 2>/dev/null
echo "  OK"

echo ""
echo "[5/5] Building APK (no NDK)..."
echo ""
gradle clean assembleDebug -PuseNative=false --no-daemon --refresh-dependencies 2>&1
RC=$?

echo ""
echo "─────── BUILD END ───────"
if [ "$RC" -eq 0 ]; then
    APK="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
    if [ -f "$APK" ]; then
        echo "✓ BUILD SUCCESSFUL"
        echo "  APK: $APK"
        echo "  Size: $(stat -c%s "$APK") bytes"
        echo ""
        echo "Copy to SD card:"
        echo "  cp \"$APK\" /sdcard/Download/RootLab-lite.apk"
    else
        echo "✗ Build succeeded but APK not found"
    fi
else
    echo "✗ BUILD FAILED (exit code: $RC)"
    echo ""
    echo "If it still fails, please share the FULL error output."
fi
