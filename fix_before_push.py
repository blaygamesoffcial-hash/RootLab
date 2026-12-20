#!/usr/bin/env python3
from pathlib import Path

ROOT = Path("/sdcard/Download/RootLab")

# 1. extractNativeLibs
m = ROOT / "app/src/main/AndroidManifest.xml"
txt = m.read_text(encoding="utf-8")
if "extractNativeLibs" not in txt:
    txt = txt.replace("<application", '<application\n        android:extractNativeLibs="true"')
    m.write_text(txt, encoding="utf-8")
    print("  OK  manifest: extractNativeLibs added")

# 2. NativeLibProvider
nlp = ROOT / "app/src/main/java/com/rootlab/runner/NativeLibProvider.kt"
if not nlp.exists():
    nlp.write_text(r'''package com.rootlab.runner

import android.content.Context
import java.io.File

class NativeLibProvider(private val context: Context) {
    private val libDir: File by lazy { File(context.applicationInfo.nativeLibraryDir) }

    fun listAvailable(): List<String> {
        val files = libDir.listFiles() ?: return emptyList()
        return files
            .filter { it.name.startsWith("lib") && it.name.endsWith(".so") }
            .map { it.name.removePrefix("lib").removeSuffix(".so") }
    }

    fun hasBinary(id: String): Boolean {
        val f = File(libDir, "lib$id.so")
        return f.exists() && f.canExecute()
    }

    fun resolve(id: String): File? {
        val f = File(libDir, "lib$id.so")
        if (!f.exists()) return null
        if (!f.canExecute()) {
            try {
                Runtime.getRuntime().exec(arrayOf("chmod", "0755", f.absolutePath)).waitFor()
            } catch (t: Throwable) { return null }
        }
        return if (f.canExecute()) f else null
    }
}
''', encoding="utf-8")
    print("  OK  NativeLibProvider.kt created")

# 3. ExploitRunner uses NativeLibProvider
er = ROOT / "app/src/main/java/com/rootlab/runner/ExploitRunner.kt"
txt = er.read_text(encoding="utf-8")
if "NativeLibProvider" not in txt:
    er.write_text(r'''package com.rootlab.runner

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
    private val provider = NativeLibProvider(context)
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

        val bin = provider.resolve(entry.id)
        if (bin == null) {
            log.write("[-] No native binary for ${entry.id}")
            return@withContext false
        }

        log.write("[*] Resolved: ${bin.absolutePath}")
        executeBinary(bin, entry.id)
    }

    private suspend fun executeBinary(binary: File, id: String): Boolean = withContext(Dispatchers.IO) {
        try {
            log.write("[*] Exec: ${binary.absolutePath}")
            val p = ProcessBuilder(binary.absolutePath).redirectErrorStream(true).start()
            proc = p
            val reader = p.inputStream.bufferedReader()
            val deadline = System.currentTimeMillis() + 60_000L
            while (System.currentTimeMillis() < deadline && !stopFlag.get()) {
                val line = reader.readLine() ?: break
                if (line.isNotBlank()) log.write("  $line")
            }
            if (stopFlag.get()) {
                p.destroyForcibly()
                return@withContext false
            }
            val rc = if (p.waitFor(5, TimeUnit.SECONDS)) p.exitValue() else { p.destroyForcibly(); -1 }
            log.write("[*] Exit: $rc")
            if (isRooted()) {
                log.write("[+] ROOT CONFIRMED via $id")
                return@withContext true
            }
            log.write("[-] Not rooted after $id")
            false
        } catch (t: Throwable) {
            log.write("[-] Exec error: ${t.message}")
            false
        } finally { proc = null }
    }
}
''', encoding="utf-8")
    print("  OK  ExploitRunner.kt rewritten")

# 4. jniLibs config
bg = ROOT / "app/build.gradle"
txt = bg.read_text(encoding="utf-8")
if "jniLibs.srcDirs" not in txt:
    txt = txt.replace(
        "    buildFeatures {",
        "    sourceSets {\n        main {\n            jniLibs.srcDirs = ['src/main/jniLibs']\n        }\n    }\n\n    buildFeatures {"
    )
    bg.write_text(txt, encoding="utf-8")
    print("  OK  build.gradle: jniLibs config added")

print("Done.")
