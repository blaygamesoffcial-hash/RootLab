#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")

# ─── Fix 1: ReconService.kt ───
recon = ROOT / "app/src/main/java/com/rootlab/recon/ReconService.kt"
txt = recon.read_text(encoding="utf-8")

old_block = '''    private fun checkBootloaderLocked(): Boolean = try {
        val locked = getProp("ro.boot.flash.locked")
        if (locked == "1") return true
        val vb = getProp("ro.boot.verifiedbootstate")
        vb.equals("green", ignoreCase = true)
    } catch (t: Throwable) { false }'''

new_block = '''    private fun checkBootloaderLocked(): Boolean {
        return try {
            val locked = getProp("ro.boot.flash.locked")
            if (locked == "1") {
                true
            } else {
                val vb = getProp("ro.boot.verifiedbootstate")
                vb.equals("green", ignoreCase = true)
            }
        } catch (t: Throwable) { false }
    }'''

if old_block in txt:
    txt = txt.replace(old_block, new_block)
    print("  ✓ fixed checkBootloaderLocked")
else:
    print("  ! checkBootloaderLocked pattern not found (maybe already fixed)")
    # try more permissive: just replace the return inside that function
    if "if (locked == \"1\") return true" in txt:
        txt = txt.replace(
            'if (locked == "1") return true',
            'if (locked == "1") { return true }'
        )
        # actually that still doesn't work with expression body; need block body

recon.write_text(txt, encoding="utf-8")

# ─── Fix 2: RootLabUI.kt ───
ui = ROOT / "app/src/main/java/com/rootlab/ui/RootLabUI.kt"
txt = ui.read_text(encoding="utf-8")

# 2a. Change DevicePanel signature to accept runner
old_sig = "private fun DevicePanel(fp: DeviceFingerprint?) {"
new_sig = "private fun DevicePanel(fp: DeviceFingerprint?, runner: ExploitRunner) {"
if old_sig in txt:
    txt = txt.replace(old_sig, new_sig)
    print("  ✓ DevicePanel signature updated")
else:
    print("  ! DevicePanel signature pattern not found")

# 2b. Update call site: DevicePanel(fingerprint) -> DevicePanel(fingerprint, runner)
if "DevicePanel(fingerprint)" in txt:
    txt = txt.replace("DevicePanel(fingerprint)", "DevicePanel(fingerprint, runner)")
    print("  ✓ DevicePanel call site updated")

# 2c. Ensure ExploitRunner import exists
if "import com.rootlab.runner.ExploitRunner" not in txt:
    txt = txt.replace(
        "import com.rootlab.runner.ExploitRunner\n",
        ""
    )  # remove if dupe
    # add after last import
    lines = txt.splitlines()
    last_import_idx = 0
    for i, l in enumerate(lines):
        if l.startswith("import "):
            last_import_idx = i
    lines.insert(last_import_idx + 1, "import com.rootlab.runner.ExploitRunner")
    txt = "\n".join(lines)
    print("  ✓ ExploitRunner import added")

ui.write_text(txt, encoding="utf-8")

print("")
print("Done. Now rebuild:")
print("  bash /sdcard/Download/RootLab/fix_versions.sh")
