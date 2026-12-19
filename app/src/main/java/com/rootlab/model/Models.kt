package com.rootlab.model

data class DeviceFingerprint(
    val kernelVersion: String,
    val kernelBuildDate: String,
    val securityPatch: String,
    val sdkInt: Int,
    val release: String,
    val model: String,
    val manufacturer: String,
    val vendor: String,
    val supportedAbis: List<String>,
    val selinuxEnforcing: Boolean,
    val knoxPresent: Boolean,
    val dmVerityEnabled: Boolean,
    val bootloaderLocked: Boolean,
    val kernelConfigs: Set<String>,
    val isRooted: Boolean,
    val uid: Int,
    val isDebuggable: Boolean,
    val uname: String,
    val overrideKnox: Boolean = false
)

data class AffectedInfo(
    val kernelMin: String,
    val kernelMax: String,
    val patchDate: String,
    val sdkMin: Int,
    val sdkMax: Int,
    val abis: List<String>
)

data class ChainStep(
    val type: String,
    val id: String
)

data class ExploitEntry(
    val id: String,
    val name: String,
    val cve: String,
    val description: String,
    val affected: AffectedInfo,
    val requires: List<String>,
    val riskLevel: String,
    val oemBlocked: Boolean,
    val notes: String,
    val chain: List<ChainStep>
)

enum class Verdict {
    PATCHED_BY_KERNEL,
    PATCHED_BY_SECURITY_PATCH,
    BLOCKED_BY_SELINUX,
    BLOCKED_BY_DM_VERITY,
    BLOCKED_BY_KNOX,
    BLOCKED_BY_OEM,
    SKIPPED_UNSUPPORTED_ABI,
    SKIPPED_MISSING_CONFIG,
    LIKELY_VULNERABLE,
    CONFIRMED_VULNERABLE,
    ERROR
}

data class ScanResult(
    val exploit: ExploitEntry,
    val verdict: Verdict,
    val reason: String
)
