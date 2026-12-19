# RootLab

Android native exploit scanner and root runner. Kotlin UI + C++/JNI helpers. Offline-first. Dry-run by default. Auto-downloads exploit binaries from GitHub Releases.

## Features

- Device Recon: kernel, security patch, SELinux, KNOX, dm-verity, bootloader state, kernel configs, ABI, root state
- Exploit Database: 17 entries from RageAgainstTheCage to CVE-2020-0041
- Rule Engine: dry-run verdicts with human-readable reasons
- Exploit Runner: downloads binaries from GitHub Releases, executes, streams logs
- Hacker Console UI: green-on-black terminal aesthetic

## Setup

Edit `app/build.gradle`:

    buildConfigField "String", "EXPLOIT_REPO", "\"YOUR_USERNAME/RootLab\""

## How it works

1. Commit PoC sources to `exploits/<id>.c`
2. Workflow cross-compiles to armeabi-v7a, arm64-v8a, x86_64
3. Release tagged `exploits-latest` created with assets `<id>-<abi>`
4. App downloads and executes on demand

## Legal

Use only on devices you own. Rooting voids warranty. KNOX fuse is irreversible. Failed exploits may cause bootloops.

## License

Use at your own risk.
