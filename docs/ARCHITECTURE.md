# GalPort Architecture

## Goal

Given a local PC visual-novel game, determine its engine, choose the cheapest
Android route, and produce a repeatable output without pretending to be a
generic binary-to-APK translator.

## Pipeline

```text
input (.lnk / .exe / folder)
        |
        v
shortcut.resolve_input()
        |
        v
detector.detect_game()
   evidence -> candidates -> confidence
        |
        v
planner.build_plan()
   engine -> runtime / route / warnings
        |
        +------------------------------+
        |                              |
        v                              v
CLI / GUI rendering              staging / build backend
```

## Design rules

1. **Explainable detection.** Every claim has a file or exe-string evidence
   item and a weight. No opaque model.
2. **Engine-specific runtime.** NScripter uses OnscripterYuri, KiriKiri uses
   Krkr2, Ren'Py uses its official Android build. Engines are not
   interchangeable. Engines without a verified runtime are mapped to an
   external multi-engine runtime (Tyranor-Next) or marked unsupported; the
   catalog distinguishes the two.
3. **Source is read-only.** `scan` never writes. `prepare` writes only to an
   explicit output directory outside the source tree. Ren'Py builds run their
   lint/android_build commands on a temporary copy of the project.
4. **No DRM bypass.** Protected archives, external Windows plugins and
   anti-tamper schemes are reported as risks, not cracked.
5. **Local only.** No telemetry, upload or asset download in v0.1.
6. **Rights are separate.** The tool can automate work but cannot grant
   redistribution rights.

## Detection scoring

Each engine is a draft candidate:

```text
candidate.score = min(1.0, sum(evidence.weight))
```

Examples:

| Engine | Strong evidence | Weight |
|---|---|---|
| Ren'Py | `game/` with `.rpy` | 0.55 |
| Ren'Py | exe contains `Ren'Py` | 0.35 |
| NScripter | `arc.nsa` | 0.40 |
| NScripter | exe contains `NScripter` | 0.45 |
| KiriKiri | `.xp3` | 0.45 |
| KiriKiri | exe contains `KiriKiri` | 0.45 |
| Unity | `Managed/Assembly-CSharp.dll` | 0.45 |
| Unity | `UnityPlayer.dll` | 0.30 |

The top candidate is selected at `>= 0.35`. If two candidates are both above
`0.35` and within `0.15`, the result is marked ambiguous.

## Runtime catalog

`runtime_catalog.py` maps each engine to an Android route and exposes an
explicit status (`verified`, `experimental`, `external`, `planned`,
`source-required`, `unsupported`). Tyranor-Next is an external GPL-3.0
multi-engine runtime used for engines that GalPort does not package itself.
The catalog is shown by `galport engines` and the GUI's runtime-catalog menu.
v0.6 can generate clean Tyranor data packages through `stage_tyranor()` and
the corresponding backends, preserving exe/DLL and top-level txt while
excluding saves/backups. It still does not generate Tyranor host APKs or
single-game APKs.

## Backend plugins

Execution is handled by engine-specific backends in `galport/backends/`. Each
backend declares capabilities and implements the methods it supports:

```python
class Backend(ABC):
    engine: str
    route_id: str
    can_stage: bool
    can_build: bool

    def prepare(context, output_root, *, name=None, rights_ok=False) -> StageResult: ...
    def build(context, options: BuildOptions) -> BuildResult: ...
```

Capability values used by the planner:

- `runtime`: produce a data directory for a general Android runtime
- `command`: invoke an official build tool (for example Ren'Py)
- `source-required`: cannot operate on a compiled game
- `planned` / `unsupported`

The registry (`get_backend`, `register_backend`, `all_backends`) lets a new
engine adapter be added without changing the CLI. `RuntimeDataBackend` wraps
the staging functions for NScripter and KiriKiri; `RenPyBackend` implements the
official `android_build` command runner, lint, log capture and artifact
hashing.

## Current implementation

- `shortcut.py`: `.lnk` via Windows Shell COM, plus folder/exe normalization.
- `detector.py`: file signatures, exe marker scanning, confidence and
  ambiguity.
- `planner.py`: route, steps, tools, effort and warnings per engine.
- `staging.py`: NScripter/KiriKiri data cleanup, Tyranor data packages,
  font normalization, README
  and manifest generation.
- `backends/`: Ren'Py build runner and runtime-data adapters.
- `standalone.py`: NScripter single-game APK pipeline.
- `runtime_catalog.py`: engine → Android runtime mapping, status vocabulary,
  and Tyranor-Next fallback notes.
- `toolchain.py`: JDK / Android build-tools / apktool discovery.
- `data/`: injected launcher dex, manifest template, logo/cover/banner assets.
- `wrapper/`: Java source for the injected launcher.
- `library.py`: output-library path selection, settings and write checks.
- `gui_touch.py`: selected F (TouchGal cards) CustomTkinter front-end.
- `gui.py`: legacy Tkinter UI retained as a fallback.
- `service.py`: shared scan entry point.
- `cli.py` / `gui.py`: two front-ends over the same core; the GUI includes
  Ren'Py build controls and background workers.
- `formatting.py`: plain-text renderers.
- Runtime packages can optionally be exported as ZIP with a `.sha256` sidecar.

## What is intentionally not built yet

- Krkr2 standalone APK (source-level bootstrap; research in
  `docs/KRKR2_WRAPPER.md`)
- Runtime downloader
- Asset compression/repacking
- Automatic Android device testing
- Full KiriKiri plugin compatibility detection

The Ren'Py build runner has mocked and dry-run test coverage; a real build
still requires the user's Ren'Py SDK, RAPT, JDK and Android SDK.
The NScripter standalone pipeline has been exercised against a real game on an
Android 11 emulator; Krkr2 needs its own source-level integration and real
arm64 hardware regression.
