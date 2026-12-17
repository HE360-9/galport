# Krkr2 Standalone Wrapper — Research Notes

Status: **research / not implemented**. NScripter standalone APK is implemented
and tested in v0.4.0; Krkr2 needs a different integration because its engine
activity is not exposed the way OnscripterYuri's is.

## What was inspected

APK: `krkr2-1.4.4-all.apk` (release `v1.4.4`)

- SHA256: `443be0d4d76c5026c7980eb625bef482c7c43275b3176bc2b6b7399c5755f497`
- Package: `org.github.krkr2`
- Native metadata: `android.app.lib_name = krkr2`
- Launcher: `org.github.krkr2.MainActivity`
- `MainActivity` extends `org.tvp.kirikiri2.KR2Activity`
- The manifest has only one exported game activity; there is no separate
  exported engine activity with path arguments.
- Searches for `getStringExtra` / `getBooleanExtra` / `getIntExtra` in the
  decoded smali did not find a game-path Intent protocol.
- The app uses `MANAGE_EXTERNAL_STORAGE` on Android 11+ and its own file/game
  selection flow.

## Why the NScripter approach does not transfer directly

The OnscripterYuri wrapper works because:

1. `com.yuri.onscripter.ONScripter` is an exported Activity.
2. It accepts a `gameargs` `ArrayList<String>` Intent extra.
3. Its Java/native layer starts the ONScripter engine from those arguments.
4. A separate launcher can therefore copy assets and call the existing engine
   Activity without rebuilding the native engine.

Krkr2 v1.4.4 does not expose an equivalent “start this game directory”
Activity/Intent. Its Java entry point owns the game selection and engine
lifecycle. Simply copying assets and launching `MainActivity` would only show
the existing game picker, not auto-start the bundled game.

## Recommended next step

Build Krkr2 from source and add a **single-game bootstrap**:

1. Fork `2468785842/krkr2` at a pinned release tag.
2. Add a generated asset/config block (`assets/galport/...`) and a launcher
   Activity similar to the NScripter wrapper.
3. First run: copy bundled data to app-specific storage, check space, and mark
   completion.
4. Start the engine with the extracted path instead of showing the file list.
   This requires changing the Java/Kotlin bootstrap or adding an internal
   Intent/route that the engine activity consumes.
5. Build with Android SDK + NDK + Gradle, sign, and test on arm64 hardware.
6. Keep the runtime source and GPL obligations available.

This is a source-level change, not a repack-only change. It should be a
separate milestone with real-device regression.

## Acceptance criteria for the Krkr2 standalone milestone (v0.7)

- A generated Krkr2 single-game APK installs alongside other game APKs.
- First launch extracts the bundled game and reaches the game title without a
  file picker.
- Saves survive background/resume.
- A custom plugin or missing `data.xp3` produces an explicit error rather than
  a silent black screen.
- The build script is reproducible from a pinned runtime version and source
  tree.
