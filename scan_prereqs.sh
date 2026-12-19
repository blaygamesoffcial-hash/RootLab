#!/data/data/com.termux/files/usr/bin/bash
set -u

ROOT="/sdcard/Download/RootLab"
GREEN="\033[32m"
RED="\033[31m"
YELLOW="\033[33m"
DIM="\033[2m"
RESET="\033[0m"

ok()   { echo -e "  ${GREEN}✓${RESET} $1"; }
fail() { echo -e "  ${RED}✗${RESET} $1"; }
warn() { echo -e "  ${YELLOW}!${RESET} $1"; }
info() { echo -e "  ${DIM}·${RESET} $1"; }

ERRORS=0
WARNINGS=0

echo ""
echo "═══════════════════════════════════════════════════════════════"
echo "  RootLab Build Prerequisites Scanner"
echo "═══════════════════════════════════════════════════════════════"

echo ""
echo "▸ SYSTEM"
echo "───────────────────────────────────────────────────────────────"

ARCH=$(uname -m)
info "Architecture : $ARCH"
info "Android ver  : $(getprop ro.build.version.release 2>/dev/null)"
info "SDK          : $(getprop ro.build.version.sdk 2>/dev/null)"
info "Device       : $(getprop ro.product.model 2>/dev/null)"
info "Termux prefix: ${PREFIX:-not set}"

FREE_SPACE=$(df -m "$HOME" 2>/dev/null | tail -1 | awk '{print $4}')
if [ -n "$FREE_SPACE" ]; then
    if [ "$FREE_SPACE" -gt 2000 ]; then
        ok "Disk space   : ${FREE_SPACE} MB free"
    elif [ "$FREE_SPACE" -gt 500 ]; then
        warn "Disk space   : ${FREE_SPACE} MB free (may need ~2GB for full build)"
        WARNINGS=$((WARNINGS+1))
    else
        fail "Disk space   : ${FREE_SPACE} MB free (need at least 500MB)"
        ERRORS=$((ERRORS+1))
    fi
fi

echo ""
echo "▸ JAVA"
echo "───────────────────────────────────────────────────────────────"

if command -v java >/dev/null 2>&1; then
    JV=$(java -version 2>&1 | head -1)
    MAJOR=$(echo "$JV" | grep -oE '"[0-9]+' | tr -d '"' | head -1)
    if [ "${MAJOR:-0}" -ge 17 ]; then
        ok "Java         : $JV"
    else
        fail "Java         : $JV (need 17+)"
        ERRORS=$((ERRORS+1))
    fi
else
    fail "Java         : not installed"
    info "  Install: pkg install openjdk-17"
    ERRORS=$((ERRORS+1))
fi
info "JAVA_HOME    : ${JAVA_HOME:-not set}"

echo ""
echo "▸ GRADLE"
echo "───────────────────────────────────────────────────────────────"

if command -v gradle >/dev/null 2>&1; then
    GV=$(gradle --version 2>&1 | grep "^Gradle" | head -1 | awk '{print $2}')
    GMAJ=$(echo "$GV" | cut -d. -f1)
    if [ "${GMAJ:-0}" -ge 8 ]; then
        ok "Gradle       : $GV"
    elif [ "${GMAJ:-0}" -eq 7 ]; then
        warn "Gradle       : $GV (AGP 8.x needs Gradle 8+)"
        WARNINGS=$((WARNINGS+1))
    else
        fail "Gradle       : $GV (too old)"
        ERRORS=$((ERRORS+1))
    fi
else
    fail "Gradle       : not installed"
    info "  Install: pkg install gradle"
    ERRORS=$((ERRORS+1))
fi

if [ -f "$ROOT/gradlew" ]; then
    ok "gradlew      : exists (can use ./gradlew)"
else
    info "gradlew      : not generated (optional)"
fi

echo ""
echo "▸ ANDROID SDK"
echo "───────────────────────────────────────────────────────────────"

SDK_DIR=""
if [ -f "$ROOT/local.properties" ]; then
    SDK_DIR=$(grep "^sdk.dir=" "$ROOT/local.properties" | cut -d= -f2)
    if [ -n "$SDK_DIR" ]; then
        ok "local.properties: sdk.dir=$SDK_DIR"
    else
        fail "local.properties: no sdk.dir line"
        ERRORS=$((ERRORS+1))
    fi
else
    warn "local.properties: missing"
    info "  Create: echo \"sdk.dir=\$HOME/android-sdk\" > $ROOT/local.properties"
    WARNINGS=$((WARNINGS+1))
fi

if [ -z "$SDK_DIR" ]; then
    for d in "$ANDROID_HOME" "$ANDROID_SDK_ROOT" "$HOME/android-sdk" "$HOME/Android/Sdk"; do
        if [ -n "$d" ] && [ -d "$d" ]; then
            SDK_DIR="$d"
            info "Fallback SDK: $d"
            break
        fi
    done
fi

if [ -n "$SDK_DIR" ] && [ -d "$SDK_DIR" ]; then
    ok "SDK root     : $SDK_DIR"

    if [ -f "$SDK_DIR/platforms/android-33/android.jar" ]; then
        SZ=$(stat -c%s "$SDK_DIR/platforms/android-33/android.jar" 2>/dev/null)
        ok "Platform 33  : android.jar ($SZ bytes)"
    else
        fail "Platform 33  : android.jar missing"
        info "  Need: $SDK_DIR/platforms/android-33/android.jar"
        info "  Download: platform-33_r02.zip and extract"
        ERRORS=$((ERRORS+1))
    fi

    BT="$SDK_DIR/build-tools/33.0.2"
    if [ -d "$BT" ]; then
        MISSING=""
        for tool in aapt2 d8 zipalign apksigner; do
            [ -f "$BT/$tool" ] || MISSING="$MISSING $tool"
        done
        if [ -z "$MISSING" ]; then
            ok "Build-Tools  : 33.0.2 complete"
        else
            fail "Build-Tools  : 33.0.2 missing tools:$MISSING"
            ERRORS=$((ERRORS+1))
        fi
    else
        fail "Build-Tools  : 33.0.2 dir missing"
        info "  Need: $SDK_DIR/build-tools/33.0.2/"
        ERRORS=$((ERRORS+1))
    fi

    if [ -d "$SDK_DIR/platform-tools" ] && [ -f "$SDK_DIR/platform-tools/adb" ]; then
        ok "Platform-Tools: adb present (optional)"
    else
        info "Platform-Tools: not installed (optional, only needed for adb)"
    fi

    echo ""
    echo "  Listing $SDK_DIR:"
    ls -1 "$SDK_DIR" 2>/dev/null | sed 's/^/    /' || echo "    (empty)"
else
    fail "SDK root     : not found"
    info "  Expected: $HOME/android-sdk"
    info "  Or set ANDROID_HOME env var"
    ERRORS=$((ERRORS+1))
fi

echo ""
echo "▸ AAPT2 (Termux ARM64)"
echo "───────────────────────────────────────────────────────────────"

if command -v aapt2 >/dev/null 2>&1; then
    AAPT2_PATH=$(which aapt2)
    ok "aapt2        : $AAPT2_PATH"
    if file "$AAPT2_PATH" 2>/dev/null | grep -q "ARM\|aarch64"; then
        ok "aapt2 arch   : ARM64 (good for Termux)"
    else
        warn "aapt2 arch   : $(file -b "$AAPT2_PATH" 2>/dev/null | head -c 40)"
        WARNINGS=$((WARNINGS+1))
    fi

    if [ -f "$ROOT/gradle.properties" ] && grep -q "^android.aapt2FromMavenOverride=" "$ROOT/gradle.properties"; then
        LINE=$(grep "^android.aapt2FromMavenOverride=" "$ROOT/gradle.properties")
        ok "gradle.properties override: $LINE"
    else
        fail "gradle.properties: missing aapt2 override"
        info "  Add: echo \"android.aapt2FromMavenOverride=$AAPT2_PATH\" >> $ROOT/gradle.properties"
        ERRORS=$((ERRORS+1))
    fi
else
    fail "aapt2        : not installed"
    info "  Install: pkg install aapt2"
    ERRORS=$((ERRORS+1))
fi

echo ""
echo "▸ NETWORK (repository access)"
echo "───────────────────────────────────────────────────────────────"

test_url() {
    local name="$1" url="$2"
    local code
    code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 8 "$url" 2>/dev/null || echo "000")
    if [ "$code" = "200" ] || [ "$code" = "301" ] || [ "$code" = "302" ]; then
        ok "$name : HTTP $code"
    else
        fail "$name : HTTP $code"
    fi
}

test_url "dl.google.com      " "https://dl.google.com/android/repository/repository2-3.xml"
test_url "maven.google.com   " "https://maven.google.com/"
test_url "repo.maven.apache  " "https://repo.maven.apache.org/maven2/"
test_url "plugins.gradle.org " "https://plugins.gradle.org/m2/"

echo ""
echo "▸ PROJECT FILES"
echo "───────────────────────────────────────────────────────────────"

check_file() {
    local p="$1" label="$2"
    if [ -f "$ROOT/$p" ]; then
        local sz=$(stat -c%s "$ROOT/$p" 2>/dev/null)
        if [ "$sz" -gt 0 ]; then
            ok "$label ($sz bytes)"
        else
            warn "$label (empty)"
            WARNINGS=$((WARNINGS+1))
        fi
    else
        fail "$label : MISSING"
        ERRORS=$((ERRORS+1))
    fi
}

check_file "build.gradle" "root build.gradle"
check_file "settings.gradle" "settings.gradle"
check_file "gradle.properties" "gradle.properties"
check_file "app/build.gradle" "app/build.gradle"
check_file "app/src/main/AndroidManifest.xml" "AndroidManifest.xml"
check_file "app/src/main/assets/exploits_db.json" "exploits_db.json"

echo ""
echo "  Kotlin sources:"
KT_COUNT=$(find "$ROOT/app/src/main/java" -name "*.kt" 2>/dev/null | wc -l)
if [ "$KT_COUNT" -ge 10 ]; then
    ok "$KT_COUNT .kt files"
else
    warn "Only $KT_COUNT .kt files (expected 10+)"
    WARNINGS=$((WARNINGS+1))
fi

echo ""
echo "  Assets:"
if [ -d "$ROOT/app/src/main/assets/exploits" ]; then
    ASSET_COUNT=$(ls "$ROOT/app/src/main/assets/exploits/" 2>/dev/null | wc -l)
    if [ "$ASSET_COUNT" -gt 0 ]; then
        ok "assets/exploits/ has $ASSET_COUNT files"
        ls "$ROOT/app/src/main/assets/exploits/" 2>/dev/null | head -5 | sed 's/^/    /'
    else
        warn "assets/exploits/ is empty"
        WARNINGS=$((WARNINGS+1))
    fi
else
    warn "assets/exploits/ dir missing"
    WARNINGS=$((WARNINGS+1))
fi

echo ""
echo "▸ BUILD CONFIG CHECKS"
echo "───────────────────────────────────────────────────────────────"

if [ -f "$ROOT/settings.gradle" ]; then
    if grep -q "google()" "$ROOT/settings.gradle"; then
        ok "settings.gradle has google()"
    else
        fail "settings.gradle missing google() in pluginManagement"
        ERRORS=$((ERRORS+1))
    fi
fi

if [ -f "$ROOT/app/build.gradle" ]; then
    if grep -q "EXPLOIT_REPO" "$ROOT/app/build.gradle"; then
        REPO_LINE=$(grep "EXPLOIT_REPO" "$ROOT/app/build.gradle" | head -1 | sed 's/^ *//')
        if echo "$REPO_LINE" | grep -q "YOUR_USERNAME"; then
            warn "EXPLOIT_REPO still has YOUR_USERNAME placeholder"
            info "  Not needed if using local assets only"
            WARNINGS=$((WARNINGS+1))
        else
            ok "EXPLOIT_REPO configured"
        fi
    fi
    if grep -q "useNative" "$ROOT/app/build.gradle"; then
        ok "useNative flag supported"
    else
        info "useNative flag not present (build will use NDK by default)"
    fi
fi

echo ""
echo "═══════════════════════════════════════════════════════════════"
if [ "$ERRORS" -eq 0 ] && [ "$WARNINGS" -eq 0 ]; then
    echo -e "  ${GREEN}ALL CHECKS PASSED${RESET} — ready to build"
    echo ""
    echo "  Next: cd $ROOT && ./gradlew assembleDebug -PuseNative=false"
elif [ "$ERRORS" -eq 0 ]; then
    echo -e "  ${YELLOW}$WARNINGS WARNING(S), 0 ERRORS${RESET} — build should work"
    echo ""
    echo "  Next: cd $ROOT && ./gradlew assembleDebug -PuseNative=false"
else
    echo -e "  ${RED}$ERRORS ERROR(S)${RESET}, $WARNINGS WARNING(S)"
    echo ""
    echo "  Fix the errors above before building."
fi
echo "═══════════════════════════════════════════════════════════════"
echo ""
