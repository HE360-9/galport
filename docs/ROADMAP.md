# GalPort Roadmap

## v0.1.0 — baseline

- Engine detection: Ren'Py, NScripter/ONScripter, KiriKiri, TyranoScript,
  Unity, RPG Maker MV/MZ
- Evidence, confidence, ambiguity and warnings
- CLI: `scan`, `prepare`, `engines`, `gui`
- Tkinter GUI
- NScripter and KiriKiri runtime-data staging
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
- Real NScripter staging verified (376.1 MB, 14 files)

## v0.3.0 — packaging convenience

- Optional ZIP archive + SHA256 sidecar for runtime packages
- Ren'Py build controls in the Tk GUI
- Background build/stage workers
- KiriKiri diagnostics for DLL/SO plugins and missing package markers

## v0.4.0 — NScripter standalone APK

- NScripter single-game APK generation from OnscripterYuri runtime:
  - injected launcher dex
  - first-run asset extraction with disk-space check and progress UI
  - generated app label/package/encoding config
  - local debug signing, zipalign, apksigner verification
  - SHA256 and build log
  - `--font` override for old GBK fonts without Unicode cmap
- CLI `standalone` command
- GUI "单游戏 APK…" dialog with tool/runtime/output fields
- Unique Android package per game, so multiple single-game APKs can coexist
- Real Tsukihime standalone APK built (348.3 MB) and launched on Android 11
  with ARM translation; Chinese dialogue displayed using a Unicode font
- Unit tests expanded to standalone helpers

Research notes for the Krkr2 route are in `docs/KRKR2_WRAPPER.md`.

## v0.5.0 — multi-engine runtime catalog

- New detection and route families:
  - Artemis, SiglusEngine/RealLive/AVG32, FVP, CMVS
  - AliceSoft System35/System4, SystemNNN
  - Ethornell/BGI, YU-RIS, CatSystem2, Minori, ShiinaRio, AGE, LiveMaker
- Runtime catalog with explicit `verified` / `experimental` / `external` /
  `planned` / `source-required` / `unsupported` states
- Tyranor-Next external fallback route:
  - per-engine hints for built-in vs external host/Winlator
  - Android 8+ / arm64 and GPL-3.0 notes
  - no bundling or redistribution
- CLI/GUI catalog exposure (`engines` command and GUI menu)
- LiveMaker detected but honestly marked unsupported
- Synthetic detection fixtures and plan tests for every new family
- Documentation: `docs/COMPATIBILITY.md`

Known gap: Tyranor-Next routes are recognition only; GalPort does not yet
generate Tyranor data packages, and no real-game device tests have been run for
these new engines.

## v0.6.0 — Tyranor-Next data packages

- `stage_tyranor()` / `galport prepare` support for all 13 Tyranor fallback
  engines
- Package shape: `<Game>-Tyranor/` with `README_TYRANOR.txt`, `manifest.json`,
  and the game folder
- Preserve original Windows exe/DLL and top-level `.txt` files for Winlator
  and external host modules
- Continue excluding saves, logs, prefs and backup directories
- No `default.ttf` synthesis; original font files remain untouched
- Optional ZIP + SHA256
- Tyranor backend registrations and GUI prepare integration
- Tests for preserved files, excluded files, ZIP output and route plans

Known gap: Tyranor-Next itself is still an external app and no real-game
device compatibility testing has been run. LiveMaker remains unsupported.

## v0.6.1 — TouchGal-style F frontend

- Replaced the main window with the selected **F · TouchGal cards** design,
  implemented using CustomTkinter
- Top navigation: 工作台 / Ren'Py 构建 / 运行时目录 / 分析详情
- Banner-style path input with paste, browse menu and drag-and-drop
- Current-game card with cover art, engine tags, confidence, route and
  engine-specific action buttons
- Runtime cards and dedicated analysis-details page
- CTk-styled standalone APK dialog
- Windows portable packaging with `customtkinter` and `pillow` bundled
- UI smoke tests added

## v0.6.2 — desktop shortcut helper

- Windows portable package includes `Create-Desktop-Shortcut.cmd`
- Menu can launch GalPort, create `GalPort.lnk` on the desktop, create-and-launch,
  or remove the shortcut
- Shortcut targets the `GalPort.exe` next to the script and uses its embedded icon
- README documents the shortcut workflow

## v0.6.3 — clickable folder icon

- The folder icon on the left of the path bar is now a clickable button
- Clicking it opens the native directory picker, starting near the current path
- Selecting a directory fills the path and starts analysis immediately
- Drag-and-drop registration extended to the folder button
- GUI smoke test covers picking a folder and analyzing it

## v0.6.4 — stronger source protection

- Ren'Py lint and android_build now run on a temporary copy of the project;
  `.rpyc`, cache and build files cannot be written back to the source tree
- Staging and standalone output paths remain guarded against being inside the
  game source directory
- Source-tree hashing test added for the runtime-data staging path
- Ren'Py test mutates the project copy and verifies the original stays unchanged
- Actual NScripter source check against a local game confirmed all 49 files and
  their SHA256 hashes were unchanged after staging
- UI completion messages now state that the source game directory was not modified

## v0.6.5 — built-in output file library

- Added a “文件库” page with open-folder, per-entry open/delete and location controls
- Runtime data packages, standalone APKs and Ren'Py builds default to the library
- Default library is `library\` next to the portable executable; a
  `%USERPROFILE%\GalPort Library` fallback is used if the app directory is read-only
- Library path is configurable and stored in `galport-settings.json` next to the app
- Library paths inside the current game source are rejected
- Tests cover library path env override, settings roundtrip, write probe and GUI page creation

## v0.6.6 — file-library open fallback

- “打开文件夹” now launches `explorer.exe` directly instead of using ShellExecute
- If direct Explorer launch fails, the library path is copied to the clipboard
- Added an explicit “复制路径” button on the file-library page
- Tests cover the direct Explorer launch path

## v0.6.7 — current: lint warnings no longer block Ren'Py builds

- Ren'Py lint now runs without `--error-code`
- Lint warnings are still written to `galport-renpy-build.log` for diagnosis
- Projects with advisory lint warnings (for example unreachable statements) can build
- Tests assert the lint command no longer forces an error exit code

## v0.7.0 — Krkr2 standalone

- Fork/patch Krkr2 engine bootstrap for bundled single-game data
- Build with Android SDK + NDK + Gradle
- arm64 hardware regression
- Asset pipeline: BGM WAV → OGG with script reference rewrite
- Optional font subsetting (with license guard)

## v0.8.0 — more engines

- TyranoScript → Capacitor backend
- RPG Maker MV/MZ → Capacitor/WebView backend
- RPG Maker VX Ace detection and manual route only
- Plugin compatibility metadata for KiriKiri

## v0.9.0 — workflow hardening

- Android SDK/NDK discovery and preflight (`doctor`)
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
