package com.rootlab.runner

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.TimeUnit

class ToolchainManager(
    private val context: Context,
    private val repo: String
) {
    private val baseDir = File(context.filesDir, "toolchain").apply { mkdirs() }
    private val tccFile = File(baseDir, "tcc")

    fun hasTcc(): Boolean = tccFile.exists() && tccFile.length() > 0

    suspend fun ensureTcc(log: (String) -> Unit): File? = withContext(Dispatchers.IO) {
        if (hasTcc()) {
            log("[*] tcc available")
            return@withContext tccFile
        }
        val url = "https://github.com/$repo/releases/download/exploits-latest/tcc-arm64"
        log("[*] GET $url")
        var conn: HttpURLConnection? = null
        try {
            conn = (URL(url).openConnection() as HttpURLConnection).apply {
                connectTimeout = 15000
                readTimeout = 120000
                instanceFollowRedirects = true
                setRequestProperty("User-Agent", "RootLab/2.0")
            }
            if (conn.responseCode != 200) {
                log("[-] tcc unavailable (HTTP ${conn.responseCode})")
                return@withContext null
            }
            val tmp = File(baseDir, "tcc.tmp")
            conn.inputStream.use { input ->
                tmp.outputStream().use { out -> out.write(input.readBytes()) }
            }
            if (tmp.length() == 0L) {
                tmp.delete()
                return@withContext null
            }
            if (tccFile.exists()) tccFile.delete()
            tmp.renameTo(tccFile)
            ProcessBuilder("chmod", "0755", tccFile.absolutePath).start().waitFor(2, TimeUnit.SECONDS)
            log("[+] tcc ready (${tccFile.length()} bytes)")
            tccFile
        } catch (t: Throwable) {
            log("[-] tcc error: ${t.message}")
            null
        } finally {
            try { conn?.disconnect() } catch (_: Throwable) {}
        }
    }
}
