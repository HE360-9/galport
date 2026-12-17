# GalPort Roadmap

## v0.1.0 — current

- Engine detection: Ren'Py, NScripter/ONScripter, KiriKiri, TyranoScript,
  Unity, RPG Maker MV/MZ
- Evidence, confidence, ambiguity and warnings
- CLI: `scan`, `prepare`, `engines`, `gui`
- Tkinter GUI
- NScripter data staging for OnscripterYuri
- KiriKiri data staging for Krkr2 (Windows DLLs excluded with warnings)
- Unit tests with synthetic fixtures
- Real-world check on `Tsukihime.lnk` → NScripter 2.61

## v0.2.0 — packaging depth

- Ren'Py build command runner (dry-run first, then execution)
- ZIP output and SHA256 checksums
- KiriKiri compatibility diagnostics for plugin/encryption risks
- Better Android data package documentation
- CLI `--verbose` and `--logs-dir`

Acceptance:

- Ren'Py dry-run emits the correct `android_build` command for the configured SDK
- A real KiriKiri stage run reports plugin risks and creates a clean runtime folder
- All tests plus one real NScripter staging run pass

## v0.3.0 — one-game APK

- ONScripter standalone wrapper (data embedded in APK)
- Krkr2 standalone wrapper
- First-run extraction with progress and disk-space check
- Sign/signature-verification guidance
- Asset pipeline: BGM WAV → OGG with script reference rewrite
- Optional font subsetting (with license guard)

Acceptance:

- A self-use APK installs on a clean Android device and starts without a
  separate runtime app
- Saves survive background/resume
- Public distribution remains explicitly blocked by a rights acknowledgment

## v0.4.0 — more engines

- TyranoScript → Capacitor backend
- RPG Maker MV/MZ → Capacitor/WebView backend
- RPG Maker VX Ace detection and manual route only
- Plugin compatibility metadata for KiriKiri

## v0.5.0 — workflow hardening

- Android SDK/NDK discovery and preflight
- Build logs and actionable failure hints
- Android emulator/real-device smoke test harness
- CI for lint and tests
- Project config file (`galport.toml`) for repeatable builds

## Later

- Pinned runtime downloader with SHA256
- Engine compatibility database
- Touch/UI adaptation checklist per engine
- Localization/font/license manifest
- Build profiles for Google Play vs direct APK

## Non-goals

- Universal binary translation of arbitrary Windows games
- Bypassing DRM or extracting protected assets
- Bundling copyrighted game data or fonts
- Guaranteeing that every PC Galgame has an Android version
