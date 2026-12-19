#!/data/data/com.termux/files/usr/bin/bash
set -u

ROOT="/sdcard/Download/RootLab"
cd "$ROOT" || exit 1

echo "▸ Fix 1: local.properties"
echo "sdk.dir=$HOME/android-sdk" > "$ROOT/local.properties"
cat "$ROOT/local.properties"

echo ""
echo "▸ Fix 2: app/build.gradle → use SDK 34 + build-tools 34.0.0"

# Replace compileSdk 33 -> 34
sed -i 's/compileSdk 33/compileSdk 34/g' "$ROOT/app/build.gradle"
sed -i 's/targetSdk 33/targetSdk 34/g' "$ROOT/app/build.gradle"

# Add buildToolsVersion if not present
if ! grep -q "buildToolsVersion" "$ROOT/app/build.gradle"; then
    sed -i 's/compileSdk 34/compileSdk 34\n    buildToolsVersion "34.0.0"/' "$ROOT/app/build.gradle"
fi

echo "  compileSdk     : $(grep -m1 'compileSdk' "$ROOT/app/build.gradle" | tr -d ' ')"
echo "  targetSdk      : $(grep -m1 'targetSdk' "$ROOT/app/build.gradle" | tr -d ' ')"
echo "  buildToolsVer  : $(grep -m1 'buildToolsVersion' "$ROOT/app/build.gradle" | tr -d ' ')"

echo ""
echo "▸ Fix 3: gradle.properties → SDK 34 doesn't need anything special"

echo ""
echo "▸ Done. Trying build now..."
echo ""
echo "═══════════ BUILD START ═══════════"
gradle clean assembleDebug -PuseNative=false --no-daemon 2>&1
RC=$?
echo "═══════════ BUILD END ═══════════"
echo ""

if [ "$RC" -eq 0 ]; then
    APK="$ROOT/app/build/outputs/apk/debug/app-debug.apk"
    if [ -f "$APK" ]; then
        echo "✓ BUILD SUCCESSFUL"
        echo "  APK: $APK"
        echo "  Size: $(stat -c%s "$APK") bytes"
        cp "$APK" "/sdcard/Download/RootLab-lite.apk"
        echo "  Copied to: /sdcard/Download/RootLab-lite.apk"
    fi
else
    echo "✗ BUILD FAILED (exit: $RC)"
    echo ""
    echo "Common next fixes:"
    echo "  • If 'SDK 34 not found' — platform 34 folder is incomplete"
    echo "  • If 'AndroidManifest' error — targetSdk 34 needs exported=true on Activity"
    echo "  • If dependency error — try: gradle clean --refresh-dependencies"
fi
