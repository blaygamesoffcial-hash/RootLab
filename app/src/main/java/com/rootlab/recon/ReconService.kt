package com.rootlab.recon

import android.content.Context
import android.content.pm.ApplicationInfo
import android.os.Build
import com.rootlab.BuildConfig
import com.rootlab.model.DeviceFingerprint
import java.io.File
import java.util.zip.GZIPInputStream

class ReconService(private val context: Context) {

    external fun nativeUname(): String

    companion object {
        private val nativeReady: Boolean = try {
            if (BuildConfig.NATIVE_ENABLED) {
                System.loadLibrary("native-lib")
                true
            } else false
        } catch (t: Throwable) { false }
    }

    private fun safeUname(): String {
        if (!nativeReady) return ""
        return try { nativeUname() } catch (t: Throwable) { "" }
    }

    fun collect(): DeviceFingerprint = DeviceFingerprint(
        kernelVersion = readKernelVersion(),
        kernelBuildDate = parseKernelBuildDate(),
        securityPatch = safeStr { Build.VERSION.SECURITY_PATCH },
        sdkInt = Build.VERSION.SDK_INT,
        release = safeStr { Build.VERSION.RELEASE },
        model = safeStr { Build.MODEL },
        manufacturer = safeStr { Build.MANUFACTURER },
        vendor = getProp("ro.product.vendor.manufacturer").ifEmpty { safeStr { Build.MANUFACTURER } },
        supportedAbis = try { Build.SUPPORTED_ABIS?.toList() ?: emptyList() } catch (t: Throwable) { emptyList() },
        selinuxEnforcing = checkSelinuxEnforcing(),
        knoxPresent = checkKnox(),
        dmVerityEnabled = checkDmVerity(),
        bootloaderLocked = checkBootloaderLocked(),
        kernelConfigs = readKernelConfigs(),
        isRooted = checkRooted(),
        uid = try { android.os.Process.myUid() } catch (t: Throwable) { -1 },
        isDebuggable = (context.applicationInfo.flags and ApplicationInfo.FLAG_DEBUGGABLE) != 0,
        uname = safeUname()
    )

    private fun safeStr(f: () -> String?): String =
        try { f() ?: "unknown" } catch (t: Throwable) { "unknown" }

    private fun readKernelVersion(): String {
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
    }

    private fun parseKernelBuildDate(): String = try {
        val text = File("/proc/version").readText()
        val parts = text.split(Regex("\\s+"))
        val months = mapOf(
            "Jan" to "01", "Feb" to "02", "Mar" to "03", "Apr" to "04",
            "May" to "05", "Jun" to "06", "Jul" to "07", "Aug" to "08",
            "Sep" to "09", "Oct" to "10", "Nov" to "11", "Dec" to "12"
        )
        val idx = parts.indexOfFirst { it in months }
        if (idx >= 0 && idx + 4 < parts.size) {
            val m = months[parts[idx + 1]] ?: "01"
            val d = parts[idx + 2].padStart(2, '0')
            val y = parts[idx + 4]
            "$y-$m-$d"
        } else "unknown"
    } catch (t: Throwable) { "unknown" }

    private fun checkSelinuxEnforcing(): Boolean {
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
    }

    private fun checkKnox(): Boolean = try {
        val knoxNames = listOf(
            "com.sec.enterprise.knox.cloudmdm.smdms",
            "com.knox.vpn.proxyhandler",
            "com.sec.knox.knoxsetupwizardclient",
            "com.samsung.knox.securefolder"
        )
        val hasPkg = knoxNames.any { n ->
            try { context.packageManager.getPackageInfo(n, 0); true } catch (t: Throwable) { false }
        }
        val hasProp = try {
            getProp("ro.build.knox.container").isNotEmpty() ||
                getProp("ro.config.knox").isNotEmpty()
        } catch (t: Throwable) { false }
        hasPkg || hasProp
    } catch (t: Throwable) { false }

    private fun checkDmVerity(): Boolean = try {
        getProp("ro.boot.veritymode").equals("enforcing", ignoreCase = true)
    } catch (t: Throwable) { false }

    private fun checkBootloaderLocked(): Boolean {
        return try {
            val locked = getProp("ro.boot.flash.locked")
            if (locked == "1") {
                true
            } else {
                val vb = getProp("ro.boot.verifiedbootstate")
                vb.equals("green", ignoreCase = true)
            }
        } catch (t: Throwable) { false }
    }

    private fun getProp(name: String): String = try {
        val p = Runtime.getRuntime().exec(arrayOf("getprop", name))
        val out = p.inputStream.bufferedReader().readText().trim()
        p.waitFor()
        out
    } catch (t: Throwable) { "" }

    private fun readKernelConfigs(): Set<String> {
        val result = mutableSetOf<String>()
        try {
            val gz = File("/proc/config.gz")
            if (gz.exists() && gz.canRead()) {
                GZIPInputStream(gz.inputStream()).bufferedReader().useLines { lines ->
                    lines.forEach { l ->
                        if (l.startsWith("CONFIG_") && l.endsWith("=y")) result.add(l.substringBefore("="))
                    }
                }
                if (result.isNotEmpty()) return result
            }
        } catch (t: Throwable) { }
        try {
            val bc = File("/boot/config")
            if (bc.exists() && bc.canRead()) {
                bc.readLines().forEach { l ->
                    if (l.startsWith("CONFIG_") && l.endsWith("=y")) result.add(l.substringBefore("="))
                }
            }
        } catch (t: Throwable) { }
        return result
    }

    private fun checkRooted(): Boolean {
        try {
            val paths = System.getenv("PATH")?.split(":") ?: emptyList()
            val dirs = paths + listOf("/system/bin", "/system/xbin", "/sbin", "/su/bin", "/system/sbin", "/vendor/bin")
            val names = listOf("su", "daemonsu", "magisk")
            for (d in dirs) for (n in names) if (File(d, n).exists()) return true
            val p = ProcessBuilder("su", "-c", "id").redirectErrorStream(true).start()
            val out = p.inputStream.bufferedReader().readText()
            p.waitFor()
            if (out.contains("uid=0")) return true
        } catch (t: Throwable) { }
        return false
    }
}
