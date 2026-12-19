package com.rootlab.ui

import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rootlab.BuildConfig
import com.rootlab.db.ExploitDatabase
import com.rootlab.engine.RuleEngine
import com.rootlab.log.LogStream
import com.rootlab.model.*
import com.rootlab.recon.ReconService
import com.rootlab.runner.ExploitRunner
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private val BG = Color(0xFF000000)
private val FG = Color(0xFF00FF41)
private val DIM = Color(0xFF008000)
private val ACCENT = Color(0xFFFF2020)
private val WARN = Color(0xFFFFFF00)

@Composable
fun RootLabUI(context: Context) {
    val log = remember { LogStream() }
    val recon = remember { ReconService(context) }
    val db = remember { ExploitDatabase(context) }
    val engine = remember { RuleEngine() }
    val runner = remember { ExploitRunner(context, log, BuildConfig.EXPLOIT_REPO) }
    val scope = rememberCoroutineScope()

    var fingerprint by remember { mutableStateOf<DeviceFingerprint?>(null) }
    var scanResults by remember { mutableStateOf<List<ScanResult>>(emptyList()) }
    var busy by remember { mutableStateOf(false) }
    var scanDone by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf("IDLE") }
    var showDisclaimer by remember { mutableStateOf(true) }
    var showConfirm by remember { mutableStateOf(false) }
    var overrideKnox by remember { mutableStateOf(false) }
    var conclusion by remember { mutableStateOf<String?>(null) }
    var bootDone by remember { mutableStateOf(false) }
    var bootLines by remember { mutableStateOf(listOf<String>()) }
    val logLines by log.lines.collectAsState()

    LaunchedEffect(Unit) {
        val boot = listOf(
            "[*] Initializing RootLab...",
            "[*] Probing kernel...",
            "[*] Loading exploit database...",
            "[*] Repo: ${BuildConfig.EXPLOIT_REPO}",
            "[*] Ready."
        )
        for (line in boot) { delay(250); bootLines = bootLines + line }
        bootDone = true
        fingerprint = recon.collect()
    }

    if (showDisclaimer) {
        Disclaimer(onAccept = { showDisclaimer = false })
        return
    }

    val vulnerable = scanResults.filter { it.verdict == Verdict.LIKELY_VULNERABLE && runner.hasBinary(it.exploit.id) }

    Column(Modifier.fillMaxSize().background(BG).padding(12.dp)) {
        TopBar()
        Spacer(Modifier.height(8.dp))

        Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
            if (!bootDone) {
                bootLines.forEach { TermLine(it) }
            } else {
                DevicePanel(fingerprint, runner)
                Spacer(Modifier.height(8.dp))
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Override KNOX: ", color = DIM, fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                    Switch(checked = overrideKnox, onCheckedChange = { overrideKnox = it })
                }
                Spacer(Modifier.height(8.dp))

                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    HackerButton(
                        "SCAN",
                        enabled = !busy,
                        modifier = Modifier.weight(1f)
                    ) {
                        busy = true; status = "SCANNING"; conclusion = null
                        scope.launch {
                            log.write("[*] root@rootlab:~# scan --target=local")
                            val fp = recon.collect().copy(overrideKnox = overrideKnox)
                            fingerprint = fp
                            val entries = db.load()
                            log.write("[*] Loaded ${entries.size} exploit entries.")
                            val results = engine.scan(fp, entries)
                            scanResults = results
                            results.forEach { r ->
                                val sym = when (r.verdict) {
                                    Verdict.LIKELY_VULNERABLE, Verdict.CONFIRMED_VULNERABLE -> "[+]"
                                    Verdict.ERROR -> "[!]"
                                    else -> "[-]"
                                }
                                log.write("$sym ${r.exploit.id} -> ${r.verdict}")
                                log.write("    ${r.reason}")
                            }
                            val v = results.count { it.verdict == Verdict.LIKELY_VULNERABLE }
                            log.write("[*] Scan complete. $v likely vulnerable.")
                            busy = false; scanDone = true
                            status = if (v > 0) "VULNERABLE ($v)" else "PATCHED"
                            if (v == 0) conclusion = buildConclusion(fingerprint, results)
                        }
                    }
                    HackerButton(
                        "ROOT",
                        enabled = scanDone && !busy && vulnerable.isNotEmpty(),
                        accent = ACCENT,
                        modifier = Modifier.weight(1f)
                    ) { showConfirm = true }
                }

                if (busy) {
                    Spacer(Modifier.height(8.dp))
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        CircularProgressIndicator(color = FG, strokeWidth = 2.dp, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Working...", color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
                    }
                    Spacer(Modifier.height(4.dp))
                    HackerButton("STOP", enabled = true, accent = ACCENT, modifier = Modifier.fillMaxWidth()) {
                        runner.stop()
                        log.write("[!] Stop requested.")
                    }
                }

                Spacer(Modifier.height(8.dp))
                TerminalView(logLines)
                conclusion?.let {
                    Spacer(Modifier.height(8.dp))
                    Text(it, color = WARN, fontFamily = FontFamily.Monospace, fontSize = 11.sp)
                }
            }
        }

        Spacer(Modifier.height(8.dp))
        Footer(status)
    }

    if (showConfirm) {
        AlertDialog(
            onDismissRequest = { showConfirm = false },
            containerColor = BG,
            title = { Text("CONFIRM ROOT", color = ACCENT, fontFamily = FontFamily.Monospace) },
            text = {
                Column {
                    Text(
                        "About to attempt root with ${vulnerable.size} exploit(s):\n" +
                            vulnerable.joinToString("\n") { "  - ${it.exploit.name}" },
                        color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp
                    )
                    Spacer(Modifier.height(8.dp))
                    Text(
                        "Binaries will be downloaded from GitHub Releases.\n" +
                            "On KNOX devices the warranty fuse may be tripped irreversibly.",
                        color = WARN, fontFamily = FontFamily.Monospace, fontSize = 11.sp
                    )
                }
            },
            confirmButton = {
                TextButton(onClick = {
                    showConfirm = false
                    busy = true; status = "ROOTING"; conclusion = null
                    scope.launch {
                        log.write("[*] Starting root chain")
                        val fp = fingerprint
                        if (fp?.knoxPresent == true) log.write("[!] KNOX detected - warranty fuse at risk.")
                        if (fp?.dmVerityEnabled == true) log.write("[!] dm-verity enforcing - system writes blocked.")

                        var success = false
                        var winner: String? = null
                        for (r in vulnerable) {
                            if (!busy) break
                            val ok = runner.tryExploit(r.exploit)
                            if (ok) { success = true; winner = r.exploit.id; break }
                            if (runner.isRooted()) { success = true; winner = r.exploit.id; break }
                        }

                        busy = false
                        if (success) {
                            status = "ROOTED via $winner"
                            log.write("[+] ROOTED via $winner")
                        } else {
                            status = "FAILED"
                            conclusion = buildConclusion(fingerprint, scanResults)
                            log.write("[!] All attempts failed.")
                            log.write(conclusion!!)
                        }
                    }
                }) { Text("CONFIRM", color = ACCENT, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold) }
            },
            dismissButton = {
                TextButton(onClick = { showConfirm = false }) {
                    Text("CANCEL", color = DIM, fontFamily = FontFamily.Monospace)
                }
            }
        )
    }
}

@Composable
private fun TopBar() {
    var blink by remember { mutableStateOf(true) }
    LaunchedEffect(Unit) { while (true) { delay(500); blink = !blink } }
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text("root@rootlab:~# ", color = FG, fontFamily = FontFamily.Monospace, fontSize = 14.sp, fontWeight = FontWeight.Bold)
        Text(if (blink) "_" else " ", color = FG, fontFamily = FontFamily.Monospace, fontSize = 14.sp)
    }
}

@Composable
private fun DevicePanel(fp: DeviceFingerprint?, runner: ExploitRunner) {
    if (fp == null) { TermLine("[*] Collecting device info..."); return }
    Text("DEVICE INFO", color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp, fontWeight = FontWeight.Bold)
    TermLine("  model       : ${fp.manufacturer} ${fp.model}")
    TermLine("  android     : ${fp.release} (SDK ${fp.sdkInt})")
    TermLine("  kernel      : ${fp.kernelVersion.take(80)}")
    TermLine("  patch       : ${fp.securityPatch}")
    TermLine("  selinux     : ${if (fp.selinuxEnforcing) "ENFORCING" else "PERMISSIVE"}")
    TermLine("  knox        : ${if (fp.knoxPresent) "PRESENT" else "ABSENT"}")
    TermLine("  dm-verity   : ${if (fp.dmVerityEnabled) "ENFORCING" else "OFF"}")
    TermLine("  bootloader  : ${if (fp.bootloaderLocked) "LOCKED" else "UNLOCKED"}")
    TermLine("  abis        : ${fp.supportedAbis.joinToString()}")
    TermLine("  rooted      : ${if (fp.isRooted) "YES" else "NO"}")
    TermLine("  binaries    : ${runner.listBinaries().joinToString().ifEmpty { "none" }}")
}

@Composable
private fun TermLine(s: String) {
    Text(s, color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
}

@Composable
private fun HackerButton(
    text: String, enabled: Boolean, accent: Color = FG,
    modifier: Modifier = Modifier, onClick: () -> Unit
) {
    Box(
        modifier
            .height(48.dp)
            .border(2.dp, if (enabled) accent else DIM, RoundedCornerShape(4.dp))
            .pointerInput(enabled) { if (enabled) detectTapGestures(onTap = { onClick() }) },
        contentAlignment = Alignment.Center
    ) {
        Text(text, color = if (enabled) accent else DIM, fontFamily = FontFamily.Monospace, fontSize = 16.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun TerminalView(lines: List<String>) {
    Column(
        Modifier
            .fillMaxWidth()
            .height(340.dp)
            .border(1.dp, DIM, RoundedCornerShape(4.dp))
            .background(Color(0xFF0A0A0A))
            .padding(8.dp)
            .verticalScroll(rememberScrollState())
    ) {
        if (lines.isEmpty()) TermLine("[*] Log output appears here.")
        lines.forEach { line ->
            val color = when {
                line.contains("[+]") -> FG
                line.contains("[-]") -> Color(0xFFFF6666)
                line.contains("[!]") -> WARN
                else -> DIM
            }
            Text(line, color = color, fontFamily = FontFamily.Monospace, fontSize = 11.sp)
        }
    }
}

@Composable
private fun Footer(status: String) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text("STATUS: ", color = DIM, fontFamily = FontFamily.Monospace, fontSize = 12.sp)
        Text(status, color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun Disclaimer(onAccept: () -> Unit) {
    Column(
        Modifier.fillMaxSize().background(BG).padding(24.dp),
        verticalArrangement = Arrangement.Center,
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text("RootLab", color = FG, fontFamily = FontFamily.Monospace, fontSize = 32.sp, fontWeight = FontWeight.Bold)
        Spacer(Modifier.height(16.dp))
        Text(
            "LEGAL & ETHICAL USE ONLY.\n\n" +
                "This tool attempts privilege escalation on devices you OWN.\n" +
                "Using it on devices you do not own is illegal in most jurisdictions.\n\n" +
                "WARNING:\n" +
                "  - Rooting voids manufacturer warranty.\n" +
                "  - On KNOX-enabled Samsung devices the warranty fuse is\n" +
                "    irreversible.\n" +
                "  - Failed exploits may cause bootloops. Keep Odin + stock\n" +
                "    firmware available.\n" +
                "  - Exploit binaries are downloaded from GitHub Releases at\n" +
                "    runtime. Confirm the source repo is trustworthy.\n",
            color = FG, fontFamily = FontFamily.Monospace, fontSize = 12.sp
        )
        Spacer(Modifier.height(24.dp))
        HackerButton("I UNDERSTAND", true, FG, Modifier.fillMaxWidth()) { onAccept() }
    }
}

private fun buildConclusion(fp: DeviceFingerprint?, results: List<ScanResult>): String {
    val patch = fp?.securityPatch ?: "unknown"
    val locked = if (fp?.bootloaderLocked == true) "locked" else "unlocked"
    val model = fp?.model ?: "your device"
    return "CONCLUSION: firmware is patched ($patch) and bootloader is $locked. " +
        "Recommended path: Odin + CF-Auto-Root for $model."
}
