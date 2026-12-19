#!/data/data/com.termux/files/usr/bin/bash
set -u

ROOT="/sdcard/Download/RootLab"
cd "$ROOT" || { echo "ERROR: $ROOT not found"; exit 1; }

echo "════════════════════════════════════════════════════════"
echo " RootLab Gradle Build Fixer"
echo "════════════════════════════════════════════════════════"
echo ""

echo "[1/6] Fixing settings.gradle..."
cat > "$ROOT/settings.gradle" << 'SEOF'
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}
rootProject.name = "RootLab"
include ':app'
SEOF
echo "  OK"

echo ""
echo "[2/6] Checking Java version..."
if command -v java >/dev/null 2>&1; then
    JV=$(java -version 2>&1 | head -1)
    echo "  $JV"
else
    echo "  Java not found. Installing openjdk-17..."
    pkg install -y openjdk-17 || { echo "  FAIL: cannot install java"; exit 1; }
    export JAVA_HOME="$PREFIX/lib/jvm/java-17-openjdk"
fi
if [ -d "$PREFIX/lib/jvm/java-17-openjdk" ]; then
    export JAVA_HOME="$PREFIX/lib/jvm/java-17-openjdk"
    export PATH="$JAVA_HOME/bin:$PATH"
    echo "  JAVA_HOME=$JAVA_HOME"
fi

echo ""
echo "[3/6] Checking Gradle version..."
if command -v gradle >/dev/null 2>&1; then
    GV=$(gradle --version 2>&1 | grep "^Gradle" | head -1)
    echo "  $GV"
    GVER=$(echo "$GV" | awk '{print $2}' | cut -d. -f1)
    if [ "${GVER:-0}" -lt 8 ]; then
        echo "  WARNING: Gradle < 8 detected, AGP 8.1.2 needs Gradle 8+"
    fi
else
    echo "  Gradle not found. Installing..."
    pkg install -y gradle || { echo "  FAIL: cannot install gradle"; exit 1; }
fi

echo ""
echo "[4/6] Installing aapt2 (ARM64 version)..."
if ! command -v aapt2 >/dev/null 2>&1; then
    echo "  Installing aapt2 from Termux..."
    pkg install -y aapt2 || echo "  WARN: aapt2 install failed"
fi
if command -v aapt2 >/dev/null 2>&1; then
    AAPT2_PATH=$(which aapt2)
    echo "  aapt2: $AAPT2_PATH"
    if ! grep -q "^android.aapt2FromMavenOverride=" "$ROOT/gradle.properties" 2>/dev/null; then
        echo "" >> "$ROOT/gradle.properties"
        echo "android.aapt2FromMavenOverride=$AAPT2_PATH" >> "$ROOT/gradle.properties"
        echo "  Added aapt2 override to gradle.properties"
    else
        sed -i "s|^android.aapt2FromMavenOverride=.*|android.aapt2FromMavenOverride=$AAPT2_PATH|" "$ROOT/gradle.properties"
        echo "  Updated aapt2 override"
    fi
else
    echo "  WARN: aapt2 not available, build may fail"
fi

echo ""
echo "[5/6] Clearing Gradle caches..."
rm -rf "$HOME/.gradle/caches" 2>/dev/null
rm -rf "$HOME/.gradle/daemon" 2>/dev/null
echo "  OK"

echo ""
echo "[6/6] Building APK (no NDK)..."
echo ""
echo "─────── BUILD START ───────"
if command -v gradlew >/dev/null 2>&1 && [ -f "$ROOT/gradlew" ]; then
    ./gradlew assembleDebug -PuseNative=false --no-daemon --refresh-dependencies 2>&1
    RC=$?
else
    gradle assembleDebug -PuseNative=false --no-daemon --refresh-dependencies 2>&1
    RC=$?
fi

echo ""
echo "─────── BUILD END ───────"
echo ""

if [ "$RC" -eq 0 ]; then
    APK="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
    if [ -f "$APK" ]; then
        echo "✓ BUILD SUCCESSFUL"
        echo "  APK: $APK"
        echo "  Size: $(stat -c%s "$APK") bytes"
        echo ""
        echo "Install with:"
        echo "  cp \"$APK\" /sdcard/Download/RootLab-lite.apk"
    else
        echo "✗ Build completed but APK not found at expected path"
    fi
else
    echo "✗ BUILD FAILED (exit code: $RC)"
    echo ""
    echo "Common fixes:"
    echo "  1. If aapt2 error:    pkg install -y aapt2 && bash $0"
    echo "  2. If SDK error:      install Android SDK, set sdk.dir in local.properties"
    echo "  3. If network error:  check internet, try again"
    echo "  4. If AGP error:      upgrade Gradle: pkg upgrade gradle"
fi
