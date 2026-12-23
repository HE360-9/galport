# Multi-engine Runtime Catalog

GalPort v0.5 added a runtime catalog instead of pretending that every PC
Galgame can be converted by one algorithm. v0.6 adds Tyranor data packages for
the fallback engines. The catalog is exposed by:

```powershell
python -m galport engines
```

and in the Tk GUI via **工具 → 运行时目录**.

## Status vocabulary

| Status | Meaning |
|---|---|
| `verified` | GalPort has an actually exercised pipeline, with documented device/emulator evidence |
| `experimental` | A pipeline exists but device/engine compatibility is not fully verified |
| `external` | The route points at a separate application (currently Tyranor-Next) that GalPort neither bundles nor drives |
| `planned` | A route is designed but not implemented |
| `source-required` | Requires original engine/project source and a real build toolchain |
| `unsupported` | No verified Android route; GalPort says so explicitly |

## Current engines

GalPort now detects:

- Ren'Py
- NScripter / ONScripter
- KiriKiri
- TyranoScript
- Unity
- RPG Maker MV/MZ
- Artemis
- SiglusEngine / RealLive / AVG32
- FVP
- CMVS
- AliceSoft System35 / System4
- SystemNNN
- Ethornell / BGI
- YU-RIS
- CatSystem2
- Minori
- ShiinaRio
- AGE
- LiveMaker

Detection is local and file-based. It does not execute the game, decrypt
archives, or upload anything.

## Tyranor-Next fallback

[Tyranor-Next](https://github.com/SIRENA-Core/Tyranor-Next) is a GPL-3.0
multi-engine visual-novel Android runtime. GalPort recommends it as an
external fallback for these detected engine families:

- Artemis
- SiglusEngine / RealLive / AVG32
- FVP
- CMVS
- AliceSoft System35 / System4
- SystemNNN
- Ethornell / BGI
- YU-RIS (external host module)
- CatSystem2 (external Winlator)
- Minori (external host module)
- ShiinaRio (external host module)
- AGE (external host module)

Important limits:

- Tyranor-Next is **not bundled, downloaded, or redistributed** by GalPort.
- It requires Android 8+ and an arm64 device.
- Some engines require additional host APKs or Winlator; those are separate
  components and their compatibility must be tested separately.
- GalPort v0.6 can generate a **Tyranor data package** for these engines with
  `galport prepare`. It preserves original Windows exe/DLL and top-level engine
  files while excluding saves, logs and backup directories. It does **not**
  generate a Tyranor host APK or a single-game APK.
- The signatures come from Tyranor-Next's public compatibility table,
  but the GalPort implementation and its tests only prove that the signatures
  are recognized. They do not prove that a real retail game runs on a device.
- This is why the catalog says "external runtime" rather than "supported":
  the user still has to install Tyranor-Next, keep the original game files,
  and test the particular game version.

Reference: [Tyranor-Next README / supported-engine table](https://github.com/SIRENA-Core/Tyranor-Next#支持范围).

## Tyranor data package

```powershell
python -m galport prepare "D:\Games\SomeArtemisGame" `
  --output "D:\GalPort\tyranor-out" `
  --zip `
  --ack-rights
```

Output shape:

```text
tyranor-out\
├─ SomeArtemisGame-Tyranor\
│  ├─ README_TYRANOR.txt
│  ├─ manifest.json
│  └─ SomeArtemisGame\
│     ├─ system.ini
│     ├─ data.pfs
│     └─ ...
└─ SomeArtemisGame-Tyranor.zip
```

The importer does not create `default.ttf` for Tyranor routes, so original
font files remain untouched. Windows exe/DLL and top-level `.txt` files are
kept because some engines need Winlator or external host modules. Saves,
backups and logs are still excluded.

## LiveMaker

GalPort detects LiveMaker from `.lpb` / `.lsb` / `live.dll` combinations.
Tyranor-Next's project description mentions LiveMaker, but its currently
documented engine table does not list a LiveMaker runtime. GalPort therefore
marks LiveMaker as `unsupported` and does not generate a runner or APK. If a
real runtime appears, this can be re-evaluated.

## What is still not covered

- Games with custom/private engines and no public runtime
- Engines requiring Windows-only DLL plugins or DirectX-specific behavior
- DRM / online-verification / anti-tamper games
- Games that cannot be legally packaged or redistributed
- Engines not listed above
- Tyranor-Next engine families that GalPort does not detect yet:
  SoftPAL, MAGES., RPG Maker XP/VX/VX Ace, EasyRPG, VN, PSP, and UK2/PC-98

The last group is deliberately listed: even the external Tyranor-Next runtime
covers more engines than GalPort's current detector. Expanding GalPort's
detector should be driven by real game samples and regression tests, not by
copying every row of the upstream table blindly.

The honest goal is to cover common engines with explicit evidence, not to claim
universal conversion.
