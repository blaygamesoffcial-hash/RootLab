#!/data/data/com.termux/files/usr/bin/bash
set -u

APP_ROOT="${1:-/sdcard/Download/RootLab}"
ASSETS_DIR="$APP_ROOT/app/src/main/assets/exploits"
SRC_DIR="$HOME/rootlab/sources"
BIN_DIR="$HOME/rootlab/binaries"
WORK="$HOME/rootlab/work"

mkdir -p "$ASSETS_DIR" "$SRC_DIR" "$BIN_DIR" "$WORK"

if ! command -v clang >/dev/null 2>&1; then
    echo "[*] Installing clang..."
    pkg install -y clang
fi

echo "[*] clang: $(clang --version | head -1)"

cat > "$SRC_DIR/hello.c" << 'CEOF'
#include <stdio.h>
#include <unistd.h>
#include <sys/utsname.h>

int main(void) {
    printf("[hello] uid=%d euid=%d\n", getuid(), geteuid());
    struct utsname u;
    if (uname(&u) == 0) {
        printf("[hello] uname: %s %s\n", u.sysname, u.release);
    }
    FILE *f = fopen("/data/local/tmp/rootlab_hello_marker", "w");
    if (f) {
        fprintf(f, "uid=%d\n", getuid());
        fclose(f);
        printf("[hello] marker written\n");
    } else {
        printf("[hello] marker write failed\n");
    }
    return 0;
}
CEOF

fetch_source() {
    local id="$1" url="$2"
    local dest="$SRC_DIR/$id.c"
    if [ -f "$dest" ] && [ -s "$dest" ]; then
        echo "  cached $id"
        return 0
    fi
    echo "  fetch $id <- $url"
    curl -sL --max-time 30 -o "$dest" "$url" 2>/dev/null
    if [ ! -s "$dest" ]; then
        echo "  FAIL empty"
        rm -f "$dest"
        return 1
    fi
    if head -c 200 "$dest" | grep -qi "404\|Not Found"; then
        echo "  FAIL 404"
        rm -f "$dest"
        return 1
    fi
    return 0
}

compile_one() {
    local id="$1" flags="${2:-}"
    local src="$SRC_DIR/$id.c"
    local out="$BIN_DIR/$id"
    local log="$WORK/cc_$id.log"
    [ -f "$src" ] || { echo "  no src"; return 1; }
    echo "  clang $id..."
    if clang -O2 -o "$out" "$src" -pie -fPIE $flags 2>"$log"; then
        if [ -f "$out" ] && [ -s "$out" ]; then
            cp "$out" "$ASSETS_DIR/$id"
            cp "$src" "$ASSETS_DIR/$id.c"
            chmod 0644 "$ASSETS_DIR/$id" "$ASSETS_DIR/$id.c"
            echo "  OK -> $ASSETS_DIR/$id ($(stat -c%s "$out") bytes)"
            return 0
        fi
    fi
    echo "  FAIL"
    if [ -f "$log" ]; then
        head -5 "$log" | sed 's/^/    /'
    else
        echo "    (no compiler output)"
    fi
    return 1
}

echo ""
echo "=== Building exploits ==="

echo ""
echo "[hello]"
compile_one "hello"

declare -a REPOS=(
    "dirty_cow|https://raw.githubusercontent.com/timwr/CVE-2016-5195/master/dirtycow.c|"
)

for entry in "${REPOS[@]}"; do
    IFS='|' read -r id url flags <<< "$entry"
    echo ""
    echo "[$id]"
    fetch_source "$id" "$url" || continue
    compile_one "$id" "$flags" || true
done

echo ""
echo "=== Assets summary ==="
ls -la "$ASSETS_DIR" 2>/dev/null

echo ""
echo "=== Verification ==="
for f in "$ASSETS_DIR"/*; do
    [ -e "$f" ] || continue
    case "$f" in
        *.c) continue ;;
    esac
    echo "$(basename "$f"):"
    echo "  size: $(stat -c%s "$f") bytes"
    echo "  type: $(file -b "$f" 2>/dev/null | head -c 60)"
    echo "  arch: $(readelf -h "$f" 2>/dev/null | grep Machine | sed 's/.*: *//')"
done

echo ""
echo "=== Done ==="
echo "Next: cd $APP_ROOT && git add . && git commit -m 'assets' && git push"
