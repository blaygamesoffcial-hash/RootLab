#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")
recon = ROOT / "app/src/main/java/com/rootlab/recon/ReconService.kt"
txt = recon.read_text(encoding="utf-8")

old_rkv = '''    private fun readKernelVersion(): String = try {
        val f = File("/proc/version")
        if (f.exists() && f.canRead()) f.readText().trim() else "unknown"
    } catch (t: Throwable) { "unknown" }'''

new_rkv = '''    private fun readKernelVersion(): String {
        try {
            val f = File("/proc/version")
            if (f.exists() && f.canRead()) {
                val text = f.readText().trim()
                if (text.isNotEmpty()) return text
            }
        } catch (t: Throwable) { }
        try {
            val osv = System.getProperty("os.version")
            if (!osv.isNullOrEmpty()) return osv
        } catch (t: Throwable) { }
        try {
            val p = ProcessBuilder("uname", "-r").redirectErrorStream(true).start()
            val out = p.inputStream.bufferedReader().readText().trim()
            p.waitFor(2, java.util.concurrent.TimeUnit.SECONDS)
            if (out.isNotEmpty()) return out
        } catch (t: Throwable) { }
        return "unknown"
    }'''

if old_rkv in txt:
    txt = txt.replace(old_rkv, new_rkv)
    print("  OK  readKernelVersion fixed (3-level fallback)")
else:
    print("  !   readKernelVersion pattern not found")

old_sel = '''    private fun checkSelinuxEnforcing(): Boolean = try {
        val f = File("/sys/fs/selinux/enforce")
        f.exists() && f.canRead() && f.readText().trim() == "1"
    } catch (t: Throwable) { false }'''

new_sel = '''    private fun checkSelinuxEnforcing(): Boolean {
        try {
            val f = File("/sys/fs/selinux/enforce")
            if (f.exists() && f.canRead()) {
                val v = f.readText().trim()
                if (v == "1") return true
                if (v == "0") return false
            }
        } catch (t: Throwable) { }
        try {
            val prop = getProp("ro.boot.selinux")
            if (prop.equals("enforcing", ignoreCase = true)) return true
            if (prop.equals("permissive", ignoreCase = true)) return false
        } catch (t: Throwable) { }
        try {
            val prop2 = getProp("ro.build.selinux")
            if (prop2.equals("1", ignoreCase = true)) return true
            if (prop2.equals("0", ignoreCase = true)) return false
        } catch (t: Throwable) { }
        return Build.VERSION.SDK_INT >= 28
    }'''

if old_sel in txt:
    txt = txt.replace(old_sel, new_sel)
    print("  OK  checkSelinuxEnforcing fixed (3-level fallback)")
else:
    print("  !   checkSelinuxEnforcing pattern not found")

recon.write_text(txt, encoding="utf-8")

# RuleEngine: don't mark as LIKELY when kernel is unknown and exploit needs kernel check
re_engine = ROOT / "app/src/main/java/com/rootlab/engine/RuleEngine.kt"
etxt = re_engine.read_text(encoding="utf-8")

old_eval = '''    fun evaluate(fp: DeviceFingerprint, e: ExploitEntry): ScanResult = try {
        val k = parseKernel(fp.kernelVersion)
        val kMax = parseKernel(e.affected.kernelMax)
        val kMin = parseKernel(e.affected.kernelMin)

        if (k != null && kMax != null && compare(k, kMax) > 0) {'''

new_eval = '''    fun evaluate(fp: DeviceFingerprint, e: ExploitEntry): ScanResult = try {
        val k = parseKernel(fp.kernelVersion)
        val kMax = parseKernel(e.affected.kernelMax)
        val kMin = parseKernel(e.affected.kernelMin)

        if (k == null && kMin != null && kMax != null &&
            (kMin[0] != 0 || kMax[0] < 90)) {
            return ScanResult(e, Verdict.ERROR,
                "Kernel version unreadable (${fp.kernelVersion}). Cannot evaluate ${e.name}.")
        }

        if (k != null && kMax != null && compare(k, kMax) > 0) {'''

if old_eval in etxt:
    etxt = etxt.replace(old_eval, new_eval)
    print("  OK  RuleEngine guarded against unknown kernel")
else:
    print("  !   RuleEngine evaluate pattern not found")

re_engine.write_text(etxt, encoding="utf-8")

print("")
print("Done. Rebuild:")
print("  bash /sdcard/Download/RootLab/fix_versions.sh")
