package com.rootlab.runner

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.TimeUnit

class OnDeviceCompiler(
    private val tcc: File,
    private val workDir: File
) {
    init { workDir.mkdirs() }

    suspend fun compile(source: File, outputName: String, log: (String) -> Unit): File? =
        withContext(Dispatchers.IO) {
            val output = File(workDir, outputName)
            if (output.exists()) output.delete()

            val cmd = listOf(tcc.absolutePath, "-o", output.absolutePath, source.absolutePath)
            log("[*] tcc ${source.name} -> $outputName")

            try {
                val p = ProcessBuilder(cmd).redirectErrorStream(true).start()
                val out = p.inputStream.bufferedReader().readText()
                val done = p.waitFor(60, TimeUnit.SECONDS)
                if (!done) {
                    p.destroyForcibly()
                    log("[-] Compile timeout")
                    return@withContext null
                }
                if (p.exitValue() != 0) {
                    val tail = out.lines().filter { it.isNotBlank() }.takeLast(3).joinToString(" | ")
                    log("[-] Compile failed: $tail")
                    return@withContext null
                }
                if (!output.exists() || output.length() == 0L) {
                    log("[-] No output binary")
                    return@withContext null
                }
                ProcessBuilder("chmod", "0755", output.absolutePath).start().waitFor(2, TimeUnit.SECONDS)
                log("[+] Compiled $outputName (${output.length()} bytes)")
                output
            } catch (t: Throwable) {
                log("[-] Compile error: ${t.message}")
                null
            }
        }
}
