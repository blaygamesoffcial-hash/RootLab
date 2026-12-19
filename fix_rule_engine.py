#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")
re = ROOT / "app/src/main/java/com/rootlab/engine/RuleEngine.kt"

re.write_text(r'''package com.rootlab.engine

import com.rootlab.model.*
import java.text.SimpleDateFormat

class RuleEngine {

    fun scan(fp: DeviceFingerprint, list: List<ExploitEntry>): List<ScanResult> =
        list.map { evaluate(fp, it) }

    fun evaluate(fp: DeviceFingerprint, e: ExploitEntry): ScanResult {
        return try {
            val k = parseKernel(fp.kernelVersion)
            val kMax = parseKernel(e.affected.kernelMax)
            val kMin = parseKernel(e.affected.kernelMin)

            if (k == null && kMin != null && kMax != null &&
                (kMin[0] != 0 || kMax[0] < 90)) {
                return ScanResult(e, Verdict.ERROR,
                    "Kernel version unreadable (${fp.kernelVersion}). Cannot evaluate ${e.name}.")
            }

            if (k != null && kMax != null && compare(k, kMax) > 0) {
                return ScanResult(e, Verdict.PATCHED_BY_KERNEL,
                    "Kernel ${fp.kernelVersion} > ${e.affected.kernelMax} fix threshold. ${e.name} is closed.")
            }
            if (k != null && kMin != null && compare(k, kMin) < 0) {
                return ScanResult(e, Verdict.PATCHED_BY_KERNEL,
                    "Kernel ${fp.kernelVersion} < ${e.affected.kernelMin} minimum affected.")
            }
            if (fp.sdkInt < e.affected.sdkMin || fp.sdkInt > e.affected.sdkMax) {
                return ScanResult(e, Verdict.PATCHED_BY_KERNEL,
                    "SDK ${fp.sdkInt} outside affected range ${e.affected.sdkMin}-${e.affected.sdkMax}.")
            }
            if (fp.securityPatch != "unknown" && e.affected.patchDate.length >= 10) {
                val cmp = compareDates(fp.securityPatch, e.affected.patchDate)
                if (cmp >= 0) {
                    return ScanResult(e, Verdict.PATCHED_BY_SECURITY_PATCH,
                        "Security patch ${fp.securityPatch} >= ${e.affected.patchDate}.")
                }
            }
            afterDate(fp, e)
        } catch (t: Throwable) {
            ScanResult(e, Verdict.ERROR, "Evaluation error: ${t.message}")
        }
    }

    private fun afterDate(fp: DeviceFingerprint, e: ExploitEntry): ScanResult {
        val abiOk = e.affected.abis.isEmpty() || fp.supportedAbis.any { it in e.affected.abis }
        if (!abiOk) return ScanResult(e, Verdict.SKIPPED_UNSUPPORTED_ABI,
            "Required ABI not present. Device has ${fp.supportedAbis.joinToString()}.")

        if (fp.kernelConfigs.isNotEmpty()) {
            for (req in e.requires) {
                if (req !in fp.kernelConfigs) return ScanResult(e, Verdict.SKIPPED_MISSING_CONFIG,
                    "$req not enabled in kernel config.")
            }
        } else if (e.requires.isNotEmpty()) {
            return ScanResult(e, Verdict.LIKELY_VULNERABLE,
                "Kernel config unavailable; cannot verify ${e.requires.joinToString()}. Chain: ${e.chain.joinToString(" -> ") { it.type }}.")
        }

        if (e.oemBlocked) return ScanResult(e, Verdict.BLOCKED_BY_OEM,
            "OEM patch detected for ${e.name}.")

        val hasSystemWrite = e.chain.any { it.type == "system_write" }
        val hasBypass = e.chain.any { it.type == "selinux_bypass" }

        if (fp.knoxPresent && hasSystemWrite)
            return ScanResult(e, Verdict.BLOCKED_BY_KNOX,
                "KNOX present; this exploit may trip warranty fuse irreversibly.")

        if (fp.selinuxEnforcing && hasSystemWrite && !hasBypass)
            return ScanResult(e, Verdict.BLOCKED_BY_SELINUX,
                "SELinux is Enforcing; exploit gained kernel access but cannot transition to root context.")

        if (fp.dmVerityEnabled && hasSystemWrite)
            return ScanResult(e, Verdict.BLOCKED_BY_DM_VERITY,
                "dm-verity is enforcing; writing su to /system risks bootloop.")

        return ScanResult(e, Verdict.LIKELY_VULNERABLE,
            "Device matches affected range. Chain: ${e.chain.joinToString(" -> ") { it.type }}.")
    }

    private fun parseKernel(s: String): List<Int>? {
        val clean = s.substringBefore("-").substringBefore("+").trim()
        val parts = clean.split(".").mapNotNull { it.toIntOrNull() }
        if (parts.isEmpty()) return null
        val full = parts.toMutableList()
        while (full.size < 3) full.add(0)
        return full.take(3)
    }

    private fun compare(a: List<Int>, b: List<Int>): Int {
        for (i in 0 until minOf(a.size, b.size)) {
            if (a[i] != b[i]) return a[i].compareTo(b[i])
        }
        return a.size.compareTo(b.size)
    }

    private fun compareDates(a: String, b: String): Int = try {
        val f = SimpleDateFormat("yyyy-MM-dd")
        val da = f.parse(a); val db = f.parse(b)
        if (da != null && db != null) da.compareTo(db) else 0
    } catch (t: Throwable) { 0 }
}
''', encoding="utf-8")

print("OK  RuleEngine.kt rewritten with block bodies everywhere")
print("")
print("Now rebuild:")
print("  bash /sdcard/Download/RootLab/fix_versions.sh")
