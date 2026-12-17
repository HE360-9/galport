# GalPort Roadmap

## v0.1.0 — baseline

- Engine detection: Ren'Py, NScripter/ONScripter, KiriKiri, TyranoScript,
  Unity, RPG Maker MV/MZ
- Evidence, confidence, ambiguity and warnings
- CLI: `scan`, `prepare`, `engines`, `gui`
- Tkinter GUI
- NScripter and KiriKiri runtime-data staging
- Unit tests with synthetic fixtures
- Real-world check on `Tsukihime.lnk` → NScripter 2.61

## v0.2.0 — build plugins

- Backend plugin interface and registry
- Ren'Py official `android_build` runner:
  - SDK/launcher/RAPT/Android-config preflight
  - optional lint
  - APK / AAB / install / launch flags
  - dry-run mode
  - build log and SHA256 artifact capture
- CLI `build` command
- KiriKiri DLL warning and runtime staging
- Real NScripter staging verified (376.1 MB, 14 files)
- Ren'Py build orchestration verified with dry-run and mocked execution

## v0.3.0 — current: packaging convenience

- Optional ZIP archive + SHA256 sidecar for runtime packages
- Ren'Py build controls in the Tk GUI (SDK, output, AAB/install/launch/dry-run)
- GUID background build/stage workers
- KiriKiri diagnostics for top-level and plugin-directory DLL/SO files,
  missing `.xp3`, and missing `data.xp3`
- Richer runtime stage results (archive path, bytes, hash)

Acceptance evidence:

- All tests pass
- ZIP archive contains the expected package tree, and the sidecar hash matches
- GUI exposes a build button only for a Ren'Py scan
- KiriKiri plans mention nested Windows plugins, `.so` plugins, and missing
  package markers
- Ren'Py dry-run and mocked execution still pass

## v0.4.0 — one-game APK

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

## v0.5.0 — more engines

- TyranoScript → Capacitor backend
- RPG Maker MV/MZ → Capacitor/WebView backend
- RPG Maker VX Ace detection and manual route only
- Plugin compatibility metadata for KiriKiri

## v0.6.0 — workflow hardening

- Android SDK/NDK discovery and preflight
- Actionable failure hints from build logs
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
