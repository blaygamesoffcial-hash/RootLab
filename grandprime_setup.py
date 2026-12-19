#!/usr/bin/env python3
import json
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")
print(f"Updating at: {ROOT}")

# ─── 1. Models.kt: add overrideKnox field ───
models = ROOT / "app/src/main/java/com/rootlab/model/Models.kt"
txt = models.read_text(encoding="utf-8")
if "overrideKnox" not in txt:
    txt = txt.replace(
        "    val isDebuggable: Boolean,\n    val uname: String\n)",
        "    val isDebuggable: Boolean,\n    val uname: String,\n    val overrideKnox: Boolean = false\n)"
    )
    models.write_text(txt, encoding="utf-8")
    print("  OK  Models.kt (overrideKnox added)")
else:
    print("  OK  Models.kt (already has overrideKnox)")

# ─── 2. RuleEngine.kt: respect overrideKnox ───
re_path = ROOT / "app/src/main/java/com/rootlab/engine/RuleEngine.kt"
txt = re_path.read_text(encoding="utf-8")
old = "if (fp.knoxPresent && hasSystemWrite)"
new = "if (fp.knoxPresent && hasSystemWrite && !fp.overrideKnox)"
if old in txt:
    txt = txt.replace(old, new)
    re_path.write_text(txt, encoding="utf-8")
    print("  OK  RuleEngine.kt (KNOX override supported)")
else:
    print("  !   RuleEngine.kt pattern not found (check manually)")

# ─── 3. ExploitRunner.kt: auto-install Magisk after root ───
runner = ROOT / "app/src/main/java/com/rootlab/runner/ExploitRunner.kt"
txt = runner.read_text(encoding="utf-8")

if "installRootManager" not in txt:
    # Add installRootManager method and call after root success
    install_method = '''
    suspend fun installRootManager(): Boolean = withContext(Dispatchers.IO) {
        log.write("[*] Installing root manager (Magisk v20.4)...")
        val apk = downloader.fetchRawAsset("magisk-20.4.apk") { log.write(it) }
        if (apk == null) {
            log.write("[-] Magisk APK not available; skipping")
            return@withContext false
        }
        val dest = File("/data/local/tmp/rootlab_magisk.apk")
        try {
            apk.copyTo(dest, overwrite = true)
            val p = ProcessBuilder("su", "-c", "pm install -r ${dest.absolutePath}")
                .redirectErrorStream(true).start()
            val out = p.inputStream.bufferedReader().readText()
            p.waitFor(60, TimeUnit.SECONDS)
            if (out.contains("Success")) {
                log.write("[+] Magisk installed")
                true
            } else {
                log.write("[-] Install failed: ${out.take(200)}")
                false
            }
        } catch (t: Throwable) {
            log.write("[-] Manager install error: ${t.message}")
            false
        } finally {
            try { dest.delete() } catch (_: Throwable) {}
        }
    }
'''
    # Insert method before isRooted
    if "    fun isRooted():" in txt:
        txt = txt.replace("    fun isRooted():", install_method + "\n    fun isRooted():")
        runner.write_text(txt, encoding="utf-8")
        print("  OK  ExploitRunner.kt (installRootManager added)")
    else:
        print("  !   ExploitRunner.kt isRooted not found")
else:
    print("  OK  ExploitRunner.kt (already has installRootManager)")

# ─── 4. Update downloads to use ExploitDownloader.fetchRawAsset ───
# Check if fetchRawAsset exists in ExploitDownloader
dl_path = ROOT / "app/src/main/java/com/rootlab/runner/ExploitDownloader.kt"
if dl_path.exists():
    dl_txt = dl_path.read_text(encoding="utf-8")
    if "fetchRawAsset" not in dl_txt:
        # Add fetchRawAsset method
        dl_method = '''
    suspend fun fetchRawAsset(name: String, log: (String) -> Unit): File? = withContext(Dispatchers.IO) {
        val target = File(cacheDir, name)
        if (target.exists() && target.length() > 0L) {
            log("[*] Using cached $name")
            return@withContext target
        }
        val url = "https://github.com/$repo/releases/download/exploits-latest/$name"
        downloadTo(target, url, log)
    }
'''
        if "    private suspend fun downloadTo(" in dl_txt:
            dl_txt = dl_txt.replace(
                "    private suspend fun downloadTo(",
                dl_method + "\n    private suspend fun downloadTo("
            )
            dl_path.write_text(dl_txt, encoding="utf-8")
            print("  OK  ExploitDownloader.kt (fetchRawAsset added)")
        else:
            print("  !   ExploitDownloader.kt downloadTo not found")
    else:
        print("  OK  ExploitDownloader.kt (already has fetchRawAsset)")

# ─── 5. Add new exploits to DB ───
db_path = ROOT / "app/src/main/assets/exploits_db.json"
data = json.loads(db_path.read_text(encoding="utf-8"))

new_exploits = [
    {
        "id": "cve_2016_8655",
        "name": "CVE-2016-8655 (AF_PACKET)",
        "cve": "CVE-2016-8655",
        "description": "Race condition in AF_PACKET sockets allows local privilege escalation. Uses packet socket with unsupported features.",
        "affected": {"kernelMin": "3.10.0", "kernelMax": "4.8.15", "patchDate": "2016-12-01", "sdkMin": 19, "sdkMax": 25, "abis": ["armeabi-v7a", "arm64-v8a", "x86_64"]},
        "requires": ["CONFIG_PACKET"],
        "riskLevel": "high",
        "oemBlocked": False,
        "notes": "December 2016 Android Security Bulletin. Kernel 3.10.x vulnerable.",
        "chain": [
            {"type": "kernel_lpe", "id": "cve_2016_8655"},
            {"type": "selinux_bypass", "id": "selinux_bypass_v1"},
            {"type": "system_write", "id": "inject_su"},
            {"type": "verify_root", "id": "verify_su"}
        ]
    },
    {
        "id": "cve_2017_11176",
        "name": "CVE-2017-11176 (netlink)",
        "cve": "CVE-2017-11176",
        "description": "Use-after-free in netlink_sock_destruct. Well-studied exploit, works on many ARM devices.",
        "affected": {"kernelMin": "3.10.0", "kernelMax": "4.11.9", "patchDate": "2017-07-01", "sdkMin": 19, "sdkMax": 25, "abis": ["armeabi-v7a", "arm64-v8a", "x86_64"]},
        "requires": [],
        "riskLevel": "high",
        "oemBlocked": False,
        "notes": "August 2017 Android Security Bulletin. Detailed writeup by mwrlabs.",
        "chain": [
            {"type": "kernel_lpe", "id": "cve_2017_11176"},
            {"type": "selinux_bypass", "id": "selinux_bypass_v1"},
            {"type": "system_write", "id": "inject_su"},
            {"type": "verify_root", "id": "verify_su"}
        ]
    },
    {
        "id": "cve_2017_8890",
        "name": "CVE-2017-8890 (inet)",
        "cve": "CVE-2017-8890",
        "description": "Double-free in inet_csk_clone_lock. Exploitable on kernel 3.10.x via TCP_MD5SIG option.",
        "affected": {"kernelMin": "3.10.0", "kernelMax": "4.10.14", "patchDate": "2017-05-01", "sdkMin": 19, "sdkMax": 25, "abis": ["armeabi-v7a", "arm64-v8a", "x86_64"]},
        "requires": [],
        "riskLevel": "high",
        "oemBlocked": False,
        "notes": "May 2017 Android Security Bulletin. Exploited in the wild.",
        "chain": [
            {"type": "kernel_lpe", "id": "cve_2017_8890"},
            {"type": "selinux_bypass", "id": "selinux_bypass_v1"},
            {"type": "system_write", "id": "inject_su"},
            {"type": "verify_root", "id": "verify_su"}
        ]
    }
]

existing_ids = {e["id"] for e in data}
added = 0
for ne in new_exploits:
    if ne["id"] not in existing_ids:
        data.append(ne)
        added += 1

if added > 0:
    db_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  OK  exploits_db.json (+{added} new exploits, now {len(data)} total)")
else:
    print(f"  OK  exploits_db.json (all {len(data)} already present)")

print("")
print("Done. Next steps:")
print("  1. bash /sdcard/Download/RootLab/fix_versions.sh   (rebuild)")
print("  2. adb install -r .../app-debug.apk")
print("  3. Open app → toggle KNOX override ON → SCAN → ROOT")
