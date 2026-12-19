#!/usr/bin/env python3
import json
import re
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")
if not ROOT.exists():
    print("ERROR: RootLab not found")
    raise SystemExit(1)

print(f"Updating at: {ROOT}")

# 1. AssetExploitProvider.kt (new)
provider_path = ROOT / "app/src/main/java/com/rootlab/runner/AssetExploitProvider.kt"
provider_path.write_text(r'''package com.rootlab.runner

import android.content.Context
import java.io.File

class AssetExploitProvider(private val context: Context) {

    private val cacheDir = File(context.cacheDir, "exploits").apply { mkdirs() }

    fun listAvailable(): List<String> {
        return try {
            context.assets.list("exploits")
                ?.filter { !it.endsWith(".c") && !it.endsWith(".txt") }
                ?: emptyList()
        } catch (t: Throwable) { emptyList() }
    }

    fun hasBinary(id: String): Boolean = id in listAvailable()

    fun extract(id: String): File? {
        val target = File(cacheDir, id)
        if (target.exists() && target.length() > 0L) return target
        return try {
            context.assets.open("exploits/$id").use { input ->
                target.outputStream().use { out ->
                    val buf = ByteArray(8192)
                    var n: Int
                    while (input.read(buf).also { n = it } > 0) out.write(buf, 0, n)
                }
            }
            if (target.length() > 0L) target else { target.delete(); null }
        } catch (t: Throwable) { null }
    }
}
''', encoding="utf-8")
print(f"  OK  runner/AssetExploitProvider.kt")

# 2. ExploitRunner.kt (replace with asset-based version)
runner_path = ROOT / "app/src/main/java/com/rootlab/runner/ExploitRunner.kt"
runner_path.write_text(r'''package com.rootlab.runner

import android.content.Context
import com.rootlab.log.LogStream
import com.rootlab.model.ExploitEntry
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class ExploitRunner(
    context: Context,
    private val log: LogStream,
    private val repo: String = ""
) {
    private val provider = AssetExploitProvider(context)
    private val stopFlag = AtomicBoolean(false)
    private var proc: Process? = null

    fun stop() {
        stopFlag.set(true)
        try { proc?.destroyForcibly() } catch (_: Throwable) {}
    }

    fun hasBinary(id: String): Boolean = provider.hasBinary(id)

    fun listBinaries(): List<String> = provider.listAvailable()

    fun isRooted(): Boolean = try {
        val p = ProcessBuilder("su", "-c", "id").redirectErrorStream(true).start()
        val out = p.inputStream.bufferedReader().readText()
        p.waitFor(2, TimeUnit.SECONDS)
        out.contains("uid=0")
    } catch (_: Throwable) { false }

    suspend fun tryExploit(entry: ExploitEntry): Boolean = withContext(Dispatchers.IO) {
        stopFlag.set(false)
        log.write("[*] ── ${entry.name} (${entry.cve}) ──")

        val bin = provider.extract(entry.id)
        if (bin == null) {
            log.write("[-] No binary in assets for ${entry.id}")
            return@withContext false
        }

        log.write("[*] Extracted ${bin.length()} bytes")
        executeBinary(bin, entry.id)
    }

    private suspend fun executeBinary(binary: File, id: String): Boolean = withContext(Dispatchers.IO) {
        val execPath = File("/data/local/tmp", "rl_$id")
        try {
            binary.copyTo(execPath, overwrite = true)
            ProcessBuilder("chmod", "0755", execPath.absolutePath).start().waitFor(2, TimeUnit.SECONDS)
            log.write("[*] Exec ${execPath.absolutePath}")

            val p = ProcessBuilder(execPath.absolutePath).redirectErrorStream(true).start()
            proc = p
            val reader = p.inputStream.bufferedReader()
            val deadline = System.currentTimeMillis() + 60_000L
            while (System.currentTimeMillis() < deadline && !stopFlag.get()) {
                val line = reader.readLine() ?: break
                if (line.isNotBlank()) log.write("  $line")
            }
            if (stopFlag.get()) {
                p.destroyForcibly()
                log.write("[!] Stopped by user.")
                return@withContext false
            }
            val rc = if (p.waitFor(5, TimeUnit.SECONDS)) p.exitValue() else { p.destroyForcibly(); -1 }
            log.write("[*] Exit code: $rc")

            if (isRooted()) {
                log.write("[+] ROOT CONFIRMED via $id")
                return@withContext true
            }
            log.write("[-] Not rooted after $id")
            false
        } catch (t: Throwable) {
            log.write("[-] Exec error: ${t.message}")
            false
        } finally {
            try { execPath.delete() } catch (_: Throwable) {}
            proc = null
        }
    }
}
''', encoding="utf-8")
print(f"  OK  runner/ExploitRunner.kt")

# 3. Patch RootLabUI.kt
ui_path = ROOT / "app/src/main/java/com/rootlab/ui/RootLabUI.kt"
ui = ui_path.read_text(encoding="utf-8")

if "runner.hasBinary" not in ui:
    ui = ui.replace(
        "val vulnerable = scanResults.filter { it.verdict == Verdict.LIKELY_VULNERABLE }",
        "val vulnerable = scanResults.filter { it.verdict == Verdict.LIKELY_VULNERABLE && runner.hasBinary(it.exploit.id) }"
    )

if "binaries    :" not in ui:
    ui = ui.replace(
        'TermLine("  rooted      : ${if (fp.isRooted) "YES" else "NO"}")',
        'TermLine("  rooted      : ${if (fp.isRooted) "YES" else "NO"}")\n    TermLine("  binaries    : ${runner.listBinaries().joinToString().ifEmpty { "none" }}")'
    )

if "runner = remember { ExploitRunner" in ui and "BuildConfig.EXPLOIT_REPO" not in ui:
    pass  # already compatible

ui_path.write_text(ui, encoding="utf-8")
print(f"  OK  ui/RootLabUI.kt")

# 4. Add hello to exploits_db.json
db_path = ROOT / "app/src/main/assets/exploits_db.json"
data = json.loads(db_path.read_text(encoding="utf-8"))
if not any(e.get("id") == "hello" for e in data):
    data.insert(0, {
        "id": "hello",
        "name": "Hello Test",
        "cve": "NONE",
        "description": "Local compile pipeline test.",
        "affected": {
            "kernelMin": "0.0.0",
            "kernelMax": "99.99",
            "patchDate": "2099-12-31",
            "sdkMin": 1,
            "sdkMax": 99,
            "abis": ["arm64-v8a", "armeabi-v7a", "x86_64"]
        },
        "requires": [],
        "riskLevel": "low",
        "oemBlocked": False,
        "notes": "Test only — no actual exploit.",
        "chain": [
            {"type": "kernel_lpe", "id": "hello"},
            {"type": "verify_root", "id": "verify_su"}
        ]
    })
    db_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"  OK  exploits_db.json (added hello)")
else:
    print(f"  OK  exploits_db.json (hello already exists)")

print("")
print("Done. Next:")
print("  cd /sdcard/Download/RootLab")
print("  git add . && git commit -m 'local assets + hello test' && git push")
