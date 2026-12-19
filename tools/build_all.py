import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build-out"
OUT.mkdir(exist_ok=True)
NDK = os.environ.get("ANDROID_NDK_HOME", "")
API = 21

if not NDK:
    print("ERROR: ANDROID_NDK_HOME not set")
    sys.exit(1)

CC_MAP = {
    "armeabi-v7a": f"{NDK}/toolchains/llvm/prebuilt/linux-x86_64/bin/armv7a-linux-androideabi{API}-clang",
    "arm64-v8a":   f"{NDK}/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android{API}-clang",
    "x86_64":      f"{NDK}/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android{API}-clang",
}

def run(cmd, check=False):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)
    if check and r.returncode != 0:
        print(f"  FAIL: {cmd[:80]}")
        print(f"  {r.stderr[:300]}")
    return r

def compile_source(c_file: Path, name: str):
    success = 0
    for abi, cc in CC_MAP.items():
        if not Path(cc).exists():
            print(f"  SKIP {abi}: compiler missing")
            continue
        out_bin = OUT / f"{name}-{abi}"
        r = run(f'"{cc}" -O2 -o "{out_bin}" "{c_file}" -pthread')
        if r.returncode == 0 and out_bin.exists() and out_bin.stat().st_size > 0:
            print(f"  OK   {name}-{abi} ({out_bin.stat().st_size}b)")
            success += 1
        else:
            err = r.stderr.splitlines()[-1] if r.stderr else "unknown"
            print(f"  FAIL {name}-{abi}: {err[:100]}")
    return success

def main():
    src_file = ROOT / "tools" / "exploit_sources.json"
    if not src_file.exists():
        print(f"No {src_file}. Skipping.")
        return
    sources = json.loads(src_file.read_text())
    print(f"Loaded {len(sources)} exploit sources")
    built = 0
    for item in sources:
        name = item["id"]
        repo = item["repo"]
        c_file_rel = item.get("file")
        work = ROOT / "tmp" / name
        if work.exists():
            shutil.rmtree(work)
        print(f"\n=== {name} ===")
        repo_url = repo if repo.startswith("http") else f"https://github.com/{repo}.git"
        r = run(f"git clone --depth 1 {repo_url} {work}", check=False)
        if r.returncode != 0:
            print(f"  CLONE FAILED: {repo}")
            continue
        c_file = None
        if c_file_rel:
            candidate = work / c_file_rel
            if candidate.exists():
                c_file = candidate
        if not c_file:
            c_files = sorted(work.rglob("*.c"), key=lambda p: len(p.parts))
            if not c_files:
                print(f"  NO .c FILE in {repo}")
                continue
            c_file = c_files[0]
        print(f"  compiling {c_file.relative_to(work)}")
        n = compile_source(c_file, name)
        if n > 0:
            shutil.copy2(c_file, OUT / f"{name}.c")
            print(f"  copied source to build-out/{name}.c")
            built += n
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n=== Done: {built} binaries built ===")
    for f in sorted(OUT.iterdir()):
        print(f"  {f.name} ({f.stat().st_size}b)")

if __name__ == "__main__":
    main()
