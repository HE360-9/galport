"""Heuristic, evidence-based detection of common visual-novel engines."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .models import (
    ENGINE_ORDER,
    DetectionResult,
    EngineCandidate,
    EngineEvidence,
)
from .shortcut import ResolvedInput


FONT_SUFFIXES = {".ttf", ".otf", ".ttc"}
EXE_SCAN_LIMIT = 96 * 1024 * 1024
MAX_EXE_FILES = 8

_MARKERS: dict[str, tuple[bytes, ...]] = {
    "nscripter": (b"NScripter",),
    "onscripter": (b"ONScripter",),
    "kirikiri": (b"KiriKiri", b"Kirikiri", b"kirikiri"),
    "renpy": (b"Ren'Py", b"RenPy"),
    "unity": (b"UnityPlayer",),
    "artemis": (b"Artemis",),
    "siglus": (b"SiglusEngine",),
    "bgi": (b"Ethornell",),
    "yuris": (b"YU-RIS", b"yuris"),
    "catsystem2": (b"CatSystem2", b"CatSystem"),
    "livemaker": (b"LiveMaker",),
    "systemnnn": (b"SystemNNN",),
    "system35": (b"System39",),
    "system4": (b"System40", b"AliceStart"),
    "shiinario": (b"ShiinaRio",),
}

_NSCRIPTER_VERSION_RE = re.compile(
    rb"NScripter\s+version\s+([0-9]+(?:\.[0-9]+)*)", re.IGNORECASE
)


@dataclass
class _Draft:
    engine: str
    evidence: list[EngineEvidence] = field(default_factory=list)
    variant: str | None = None

    def add(
        self,
        code: str,
        label: str,
        weight: float,
        detail: str,
        kind: str = "file",
    ) -> None:
        self.evidence.append(
            EngineEvidence(
                code=code,
                label=label,
                weight=weight,
                detail=detail,
                kind=kind,
            )
        )

    def build(self) -> EngineCandidate:
        score = min(1.0, sum(item.weight for item in self.evidence))
        return EngineCandidate(
            engine=self.engine,
            score=round(score, 4),
            evidence=list(self.evidence),
            variant=self.variant,
        )


@dataclass
class _ExeScan:
    hits: dict[str, list[tuple[Path, bytes]]] = field(default_factory=dict)
    nscripter_version: str | None = None

    def found(self, key: str) -> list[tuple[Path, bytes]]:
        return self.hits.get(key, [])

    def first_detail(self, key: str) -> str | None:
        hits = self.found(key)
        if not hits:
            return None
        names = sorted({p.name for p, _ in hits})
        shown = ", ".join(names[:3])
        if len(names) > 3:
            shown += f" 等 {len(names)} 个"
        return shown


def _normalized_entries(root: Path) -> tuple[list[Path], dict[str, Path]]:
    entries: list[Path] = []
    for entry in root.iterdir():
        try:
            entries.append(entry)
        except OSError:
            continue
    return entries, {p.name.lower(): p for p in entries}


def _scan_executables(root: Path) -> _ExeScan:
    scan = _ExeScan()
    exes = sorted(
        (
            p
            for p in root.iterdir()
            if p.is_file() and p.suffix.lower() == ".exe"
        ),
        key=lambda p: p.name.lower(),
    )[:MAX_EXE_FILES]
    for exe in exes:
        try:
            with exe.open("rb") as handle:
                data = handle.read(EXE_SCAN_LIMIT)
        except OSError:
            continue
        for key, markers in _MARKERS.items():
            for marker in markers:
                if marker in data:
                    scan.hits.setdefault(key, []).append((exe, marker))
                    break
        match = _NSCRIPTER_VERSION_RE.search(data)
        if match:
            try:
                scan.nscripter_version = match.group(1).decode("ascii")
            except UnicodeDecodeError:
                pass
    return scan


def _has_renpy_script(game_dir: Path) -> bool:
    try:
        for pattern in ("*.rpy", "*.rpyc"):
            if next(game_dir.rglob(pattern), None) is not None:
                return True
    except OSError:
        return False
    return False


def _dir_child(base: Path, *parts: str) -> Path | None:
    current = base
    for part in parts:
        try:
            children = {p.name.lower(): p for p in current.iterdir()}
        except OSError:
            return None
        current = children.get(part.lower())
        if current is None or not current.is_dir():
            return None
    return current


def _file_in_dir(base: Path, name: str) -> Path | None:
    try:
        children = {p.name.lower(): p for p in base.iterdir()}
    except OSError:
        return None
    candidate = children.get(name.lower())
    if candidate is not None and candidate.is_file():
        return candidate
    return None


def _top_files(files: list[Path], suffixes: set[str]) -> list[Path]:
    return [p for p in files if p.suffix.lower() in suffixes]


def _has_any_top(files: list[Path], suffixes: set[str]) -> bool:
    return any(p.suffix.lower() in suffixes for p in files)


def _file_contains(path: Path, needle: bytes, limit: int = 16 * 1024 * 1024) -> bool:
    try:
        with path.open("rb") as handle:
            remaining = limit
            while remaining > 0:
                chunk = handle.read(min(1024 * 1024, remaining))
                if not chunk:
                    return False
                if needle in chunk:
                    return True
                remaining -= len(chunk)
    except OSError:
        return False
    return False


def _file_prefix(path: Path, length: int = 8) -> bytes:
    try:
        with path.open("rb") as handle:
            return handle.read(length)
    except OSError:
        return b""


def _seen_numbered(files: list[Path]) -> bool:
    return any(re.fullmatch(r"seen\d{3,4}\.txt", p.name, re.IGNORECASE) for p in files)


def _detect_renpy(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("renpy", variant="Ren'Py")
    game_dir = by_lower.get("game")
    if game_dir is not None and game_dir.is_dir() and _has_renpy_script(game_dir):
        draft.add(
            "renpy_game_dir",
            "game/ 下有 Ren'Py 脚本",
            0.55,
            "检测到 game 目录及 .rpy/.rpyc 脚本",
            "directory",
        )
    launcher_names = [p.name for p in files if p.name.lower() in {"renpy.exe", "renpy.py"}]
    if launcher_names or (by_lower.get("renpy") is not None and by_lower["renpy"].is_dir()):
        detail = ", ".join(launcher_names) if launcher_names else "renpy/ 目录"
        draft.add(
            "renpy_launcher",
            "Ren'Py 启动器/运行库",
            0.25,
            f"发现 {detail}",
        )
    if exes.found("renpy"):
        draft.add(
            "renpy_exe_marker",
            "可执行文件内 Ren'Py 标识",
            0.35,
            f"在 {exes.first_detail('renpy')} 中发现 Ren'Py 标识",
            "exe_marker",
        )
    return draft


def _detect_nscripter(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("nscripter", variant="NScripter")
    archives = [p.name for p in files if p.suffix.lower() in {".nsa", ".ns2"}]
    if archives:
        draft.add(
            "nscripter_nsa",
            "NScripter 资源包",
            0.40,
            "发现 " + ", ".join(sorted(archives)[:4]),
        )
    scripts = [name for name in ("0.txt", "00.txt") if name in by_lower]
    if scripts:
        draft.add(
            "nscripter_script",
            "NScripter 文本脚本",
            0.20,
            "发现根目录脚本 " + ", ".join(scripts),
        )
    if any(
        name in by_lower
        for name in ("nscript.dat", "nscr_sec.dat", "nscript.zat")
    ):
        draft.add(
            "nscripter_compiled_script",
            "NScripter 编译脚本",
            0.30,
            "发现 nscript.dat / nscr_sec.dat / nscript.zat",
        )
    if "nscrflog.dat" in by_lower:
        draft.add(
            "nscripter_log",
            "NScripter 日志文件",
            0.05,
            "发现 NScrflog.dat",
        )
    if exes.found("onscripter") or exes.found("nscripter"):
        if exes.found("onscripter"):
            detail = f"在 {exes.first_detail('onscripter')} 中发现 ONScripter 标识"
            draft.variant = "ONScripter"
        else:
            detail = f"在 {exes.first_detail('nscripter')} 中发现 NScripter 标识"
            draft.variant = "NScripter"
        draft.add(
            "nscripter_exe_marker",
            "可执行文件内 NScripter 标识",
            0.45,
            detail,
            "exe_marker",
        )
        if exes.nscripter_version:
            draft.variant = f"{draft.variant} {exes.nscripter_version}"
    if "onscripter.exe" in by_lower:
        draft.variant = "ONScripter"
    return draft


def _detect_kirikiri(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("kirikiri", variant="KiriKiri")
    xp3_names = sorted(p.name for p in files if p.suffix.lower() == ".xp3")
    if xp3_names:
        draft.add(
            "kirikiri_xp3",
            "KiriKiri XP3 资源包",
            0.45,
            "发现 " + ", ".join(xp3_names[:5]),
        )
    if any(name.lower() == "data.xp3" for name in xp3_names):
        draft.add(
            "kirikiri_data_xp3",
            "KiriKiri 主资源包",
            0.20,
            "发现 data.xp3",
        )
    if "startup.tjs" in by_lower:
        draft.add(
            "kirikiri_startup",
            "KiriKiri 启动脚本",
            0.15,
            "发现 startup.tjs",
        )
    if any(p.suffix.lower() == ".ks" for p in files):
        draft.add(
            "kirikiri_ks",
            "KAG 场景脚本",
            0.10,
            "根目录发现 .ks 文件",
        )
    launcher_names = [
        p.name
        for p in files
        if p.suffix.lower() == ".exe"
        and any(token in p.name.lower() for token in ("krkr", "kirikiri", "krkrz"))
    ]
    if launcher_names:
        draft.add(
            "kirikiri_launcher",
            "KiriKiri 启动程序",
            0.20,
            "发现 " + ", ".join(sorted(launcher_names)[:3]),
        )
    if exes.found("kirikiri"):
        draft.add(
            "kirikiri_exe_marker",
            "可执行文件内 KiriKiri 标识",
            0.45,
            f"在 {exes.first_detail('kirikiri')} 中发现 KiriKiri 标识",
            "exe_marker",
        )
    return draft


def _detect_tyrano(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("tyrano", variant="TyranoScript")
    if by_lower.get("tyrano") is not None and by_lower["tyrano"].is_dir():
        draft.add(
            "tyrano_engine_dir",
            "Tyrano 引擎目录",
            0.45,
            "发现 tyrano/ 目录",
            "directory",
        )
    scenario_dir = _dir_child(root, "data", "scenario")
    if scenario_dir is not None:
        try:
            has_ks = next(scenario_dir.glob("*.ks"), None) is not None
        except OSError:
            has_ks = False
        if has_ks:
            draft.add(
                "tyrano_scenario",
                "Tyrano 场景脚本",
                0.30,
                "data/scenario 下有 .ks 场景",
            )
    if "index.html" in by_lower:
        draft.add(
            "tyrano_index",
            "HTML5 入口",
            0.10,
            "发现 index.html",
        )
    return draft


def _detect_unity(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("unity", variant="Unity")
    data_dirs = [
        p for p in root.iterdir() if p.is_dir() and p.name.lower().endswith("_data")
    ]
    has_managed = False
    has_global_managers = False
    for data_dir in data_dirs:
        managed_dir = _dir_child(data_dir, "Managed")
        if managed_dir is not None and _file_in_dir(managed_dir, "Assembly-CSharp.dll") is not None:
            has_managed = True
        if _file_in_dir(data_dir, "globalgamemanagers") is not None:
            has_global_managers = True
    if has_managed:
        draft.add(
            "unity_managed",
            "Unity 托管程序集",
            0.45,
            "发现 *_Data/Managed/Assembly-CSharp.dll",
        )
    if has_global_managers:
        draft.add(
            "unity_globalgamemanagers",
            "Unity 数据文件",
            0.25,
            "发现 *_Data/globalgamemanagers",
        )
    if "unityplayer.dll" in by_lower:
        draft.add(
            "unity_player_dll",
            "Unity 运行库",
            0.30,
            "发现 UnityPlayer.dll",
        )
    if exes.found("unity"):
        draft.add(
            "unity_exe_marker",
            "可执行文件内 UnityPlayer 标识",
            0.20,
            f"在 {exes.first_detail('unity')} 中发现 UnityPlayer 标识",
            "exe_marker",
        )
    return draft


def _detect_rpgmaker(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("rpgmaker", variant="RPG Maker MV/MZ")
    core_paths = [
        _dir_child(root, "www", "js"),
        _dir_child(root, "js"),
    ]
    for js_dir in core_paths:
        if js_dir is not None and _file_in_dir(js_dir, "rpg_core.js") is not None:
            draft.add(
                "rpgmaker_rpg_core",
                "RPG Maker MV/MZ 核心脚本",
                0.55,
                "发现 rpg_core.js",
            )
            break
    system_paths = [
        _dir_child(root, "data"),
        _dir_child(root, "www", "data"),
    ]
    for data_dir in system_paths:
        if data_dir is not None and _file_in_dir(data_dir, "System.json") is not None:
            draft.add(
                "rpgmaker_system_json",
                "RPG Maker 系统数据",
                0.20,
                "发现 System.json",
            )
            break
    if "game.exe" in by_lower:
        draft.add(
            "rpgmaker_game_exe",
            "RPG Maker 启动程序",
            0.10,
            "发现 Game.exe",
        )
    www_dir = _dir_child(root, "www")
    if www_dir is not None and _file_in_dir(www_dir, "index.html") is not None:
        draft.add(
            "rpgmaker_www",
            "RPG Maker Web 入口",
            0.10,
            "发现 www/index.html",
        )
    return draft


def _detect_artemis(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("artemis", variant="Artemis")
    pfs = _top_files(files, {".pfs"})
    if pfs:
        draft.add(
            "artemis_pfs",
            "Artemis PFS 资源包",
            0.45,
            "发现 " + ", ".join(sorted(p.name for p in pfs)[:4]),
        )
    if "system.ini" in by_lower:
        draft.add(
            "artemis_system_ini",
            "Artemis 系统配置",
            0.25,
            "发现 system.ini",
        )
    if exes.found("artemis"):
        draft.add(
            "artemis_exe_marker",
            "可执行文件内 Artemis 标识",
            0.15,
            f"在 {exes.first_detail('artemis')} 中发现 Artemis 标识",
            "exe_marker",
        )
    return draft


def _detect_siglus(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("siglus", variant="SiglusEngine / RealLive / AVG32")
    gameexe = by_lower.get("gameexe.dat") or by_lower.get("gameexe.ini")
    if gameexe is not None:
        draft.add(
            "siglus_gameexe",
            "Siglus / RealLive 配置",
            0.25,
            f"发现 {gameexe.name}",
        )
    scene = by_lower.get("scene.pck")
    if scene is None:
        scene = _file_in_dir(_dir_child(root, "Data") or root / "__missing__", "Scene.pck")
    if scene is not None:
        draft.add(
            "siglus_scene_pck",
            "Siglus 场景包",
            0.40,
            "发现 Scene.pck",
        )
    seen = by_lower.get("seen.txt")
    if seen is not None:
        draft.add(
            "siglus_seen_txt",
            "RealLive 脚本",
            0.30,
            "发现 SEEN.TXT",
        )
    if _seen_numbered(files):
        draft.add(
            "siglus_seen_numbered",
            "AVG32 脚本",
            0.25,
            "发现 SEEN###.TXT",
        )
    if scene is not None:
        draft.variant = "SiglusEngine"
    elif seen is not None:
        draft.variant = "RealLive"
    elif _seen_numbered(files):
        draft.variant = "AVG32"
    return draft


def _detect_fvp(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("fvp", variant="FVP")
    scripts = _top_files(files, {".hcb", ".bch"})
    if scripts:
        draft.add(
            "fvp_script",
            "FVP 脚本",
            0.35,
            "发现 " + ", ".join(sorted(p.name for p in scripts)[:4]),
        )
    if "graph.bin" in by_lower:
        draft.add("fvp_graph", "FVP 图像包", 0.20, "发现 graph.bin")
    if "voice.bin" in by_lower:
        draft.add("fvp_voice", "FVP 语音包", 0.20, "发现 voice.bin")
    return draft


def _detect_cmvs(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("cmvs", variant="CMVS")
    pack_dir = _dir_child(root, "data", "pack")
    if pack_dir is not None:
        if _file_in_dir(pack_dir, "script.cpz") is not None:
            draft.add(
                "cmvs_script",
                "CMVS 脚本包",
                0.45,
                "发现 data/pack/script.cpz",
            )
        starts = [
            name
            for name in ("start.ps3", "start.ps2", "start.pss")
            if _file_in_dir(pack_dir, name) is not None
        ]
        if starts:
            draft.add(
                "cmvs_start",
                "CMVS 启动脚本",
                0.35,
                "发现 " + ", ".join(starts),
            )
    return draft


def _detect_system35(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("system35", variant="AliceSoft System35")
    ald = _top_files(files, {".ald"})
    gamedata = _dir_child(root, "GAMEDATA")
    if not ald and gamedata is not None:
        ald = _top_files(
            [p for p in gamedata.iterdir() if p.is_file()] if gamedata.is_dir() else [],
            {".ald"},
        )
    if ald:
        draft.add(
            "system35_ald",
            "System35 ALD 资源",
            0.35,
            "发现 " + ", ".join(sorted(p.name for p in ald)[:4]),
        )
    if any(name in by_lower for name in ("system39.ini", "system39.ain")):
        draft.add(
            "system35_system39",
            "System35 配置",
            0.25,
            "发现 System39.ini / System39.ain",
        )
    if _has_any_top(files, {".wai", ".bgi", ".alk"}):
        draft.add(
            "system35_aux",
            "System35 辅助数据",
            0.15,
            "发现 .wai / .bgi / .alk 文件",
        )
    return draft


def _detect_system4(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("system4", variant="AliceSoft System4")
    if "system40.ini" in by_lower or "alicestart.ini" in by_lower:
        draft.add(
            "system4_ini",
            "System4 配置",
            0.50,
            "发现 System40.ini / AliceStart.ini",
        )
    if _has_any_top(files, {".ain"}):
        draft.add(
            "system4_ain",
            "System4 数据",
            0.15,
            "发现 .ain 文件",
        )
    return draft


def _detect_systemnnn(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("systemnnn", variant="SystemNNN")
    spt = _dir_child(root, "spt")
    if spt is not None and _file_in_dir(spt, "sys.spt") is not None:
        draft.add(
            "systemnnn_sys_spt",
            "SystemNNN 启动脚本",
            0.55,
            "发现 spt/sys.spt",
        )
    return draft


def _detect_bgi(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("bgi", variant="Ethornell / BGI")
    arcs = [
        p
        for p in files
        if p.name.lower() == "system.arc"
        or re.fullmatch(r"system\.[^.]+\.arc", p.name, re.IGNORECASE)
    ]
    if arcs:
        draft.add(
            "bgi_system_arc",
            "BGI 启动包",
            0.35,
            "发现 " + ", ".join(sorted(p.name for p in arcs)[:4]),
        )
        if any(_file_contains(p, b"ipl._bp") for p in arcs):
            draft.add(
                "bgi_ipl",
                "BGI 启动脚本",
                0.35,
                "system.arc 内发现 ipl._bp",
            )
    if exes.found("bgi"):
        draft.add(
            "bgi_exe_marker",
            "可执行文件内 BGI / Ethornell 标识",
            0.35,
            f"在 {exes.first_detail('bgi')} 中发现 BGI / Ethornell 标识",
            "exe_marker",
        )
    return draft


def _detect_yuris(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("yuris", variant="YU-RIS")
    if "yscfg.dat" in by_lower:
        draft.add(
            "yuris_yscfg",
            "YU-RIS 配置",
            0.40,
            "发现 yscfg.dat",
        )
    pac_dir = _dir_child(root, "pac")
    if pac_dir is not None:
        ypf = [
            p
            for p in (pac_dir.iterdir() if pac_dir.is_dir() else [])
            if p.is_file() and p.suffix.lower() == ".ypf"
        ]
        if ypf:
            draft.add(
                "yuris_ypf",
                "YU-RIS 资源包",
                0.30,
                "发现 pac/*.ypf",
            )
    ys_dll = [
        p
        for p in files
        if p.suffix.lower() == ".dll" and p.name.lower().startswith("ys")
    ]
    if ys_dll:
        draft.add(
            "yuris_dll",
            "YU-RIS 运行库",
            0.20,
            "发现 " + ", ".join(sorted(p.name for p in ys_dll)[:4]),
        )
    if _has_any_top(files, {".ymv"}):
        draft.add(
            "yuris_ymv",
            "YU-RIS 视频",
            0.15,
            "发现 .ymv 文件",
        )
    return draft


def _detect_catsystem2(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("catsystem2", variant="CatSystem2")
    startup = _file_in_dir(_dir_child(root, "config") or root / "__missing__", "startup.xml")
    if startup is not None:
        draft.add(
            "catsystem2_startup",
            "CatSystem2 启动配置",
            0.45,
            "发现 config/startup.xml",
        )
    data_files = _top_files(files, {".int", ".cst", ".hg3", ".kcs"})
    if data_files:
        draft.add(
            "catsystem2_data",
            "CatSystem2 数据",
            0.20,
            "发现 " + ", ".join(sorted(p.name for p in data_files)[:4]),
        )
    return draft


def _detect_minori(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("minori", variant="Minori")
    if "scr.paz" in by_lower:
        draft.add(
            "minori_scr",
            "Minori 脚本包",
            0.30,
            "发现 scr.paz",
        )
    companions = {
        p.name.lower()
        for p in files
        if p.suffix.lower() == ".paz"
        and p.name.lower() in {"bg.paz", "sys.paz", "bgm.paz", "voice.paz", "se.paz", "mov.paz", "st.paz"}
    }
    if len(companions) >= 2:
        draft.add(
            "minori_paz",
            "Minori 资源包",
            0.30,
            "发现多个核心 .paz 资源包",
        )
    elif len(companions) == 1:
        draft.add(
            "minori_paz",
            "Minori 资源包",
            0.15,
            "发现 1 个核心 .paz 资源包",
        )
    return draft


def _detect_shiinario(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("shiinario", variant="ShiinaRio")
    if "rio.ini" in by_lower:
        draft.add(
            "shiinario_rio_ini",
            "ShiinaRio 配置",
            0.30,
            "发现 RIO.INI",
        )
    if _has_any_top(files, {".war"}):
        draft.add(
            "shiinario_war",
            "ShiinaRio 资源包",
            0.35,
            "发现 .war 文件",
        )
    return draft


def _detect_age(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("age", variant="AGE")
    sys4ini = by_lower.get("sys4ini.bin")
    if sys4ini is not None and _file_prefix(sys4ini, 4) == b"S4IC":
        draft.add(
            "age_sys4ini",
            "AGE S4IC 配置",
            0.50,
            "SYS4INI.BIN 带 S4IC 头",
        )
    if _has_any_top(files, {".alf"}):
        draft.add(
            "age_alf",
            "AGE 资源",
            0.20,
            "发现 .alf 文件",
        )
    return draft


def _detect_livemaker(
    root: Path,
    files: list[Path],
    by_lower: dict[str, Path],
    exes: _ExeScan,
) -> _Draft:
    draft = _Draft("livemaker", variant="LiveMaker")
    if _has_any_top(files, {".lpb"}):
        draft.add(
            "livemaker_lpb",
            "LiveMaker 项目",
            0.30,
            "发现 .lpb 项目文件",
        )
    if _has_any_top(files, {".lsb"}):
        draft.add(
            "livemaker_lsb",
            "LiveMaker 脚本",
            0.25,
            "发现 .lsb 脚本",
        )
    if "live.dll" in by_lower:
        draft.add(
            "livemaker_live_dll",
            "LiveMaker 运行库",
            0.20,
            "发现 live.dll",
        )
    if exes.found("livemaker"):
        draft.add(
            "livemaker_exe_marker",
            "可执行文件内 LiveMaker 标识",
            0.15,
            f"在 {exes.first_detail('livemaker')} 中发现 LiveMaker 标识",
            "exe_marker",
        )
    return draft


def detect_game(resolved: ResolvedInput) -> DetectionResult:
    """Detect the engine for a resolved input.

    Detection is intentionally local and heuristic. It never modifies files,
    never executes the game, and never attempts to decrypt protected data.
    """

    root = resolved.root
    if not root.is_dir():
        raise NotADirectoryError(root)

    all_entries, by_lower = _normalized_entries(root)
    files = [p for p in all_entries if p.is_file()]
    exes = _scan_executables(root)

    drafts = [
        _detect_renpy(root, files, by_lower, exes),
        _detect_nscripter(root, files, by_lower, exes),
        _detect_kirikiri(root, files, by_lower, exes),
        _detect_tyrano(root, files, by_lower, exes),
        _detect_unity(root, files, by_lower, exes),
        _detect_rpgmaker(root, files, by_lower, exes),
        _detect_artemis(root, files, by_lower, exes),
        _detect_siglus(root, files, by_lower, exes),
        _detect_fvp(root, files, by_lower, exes),
        _detect_cmvs(root, files, by_lower, exes),
        _detect_system35(root, files, by_lower, exes),
        _detect_system4(root, files, by_lower, exes),
        _detect_systemnnn(root, files, by_lower, exes),
        _detect_bgi(root, files, by_lower, exes),
        _detect_yuris(root, files, by_lower, exes),
        _detect_catsystem2(root, files, by_lower, exes),
        _detect_minori(root, files, by_lower, exes),
        _detect_shiinario(root, files, by_lower, exes),
        _detect_age(root, files, by_lower, exes),
        _detect_livemaker(root, files, by_lower, exes),
    ]
    candidates = [
        draft.build() for draft in drafts if sum(e.weight for e in draft.evidence) > 0
    ]
    order = {engine: index for index, engine in enumerate(ENGINE_ORDER)}
    candidates.sort(key=lambda c: (-c.score, order.get(c.engine, 99)))

    warnings: list[str] = []
    ambiguous = False
    top = candidates[0] if candidates else None
    second = candidates[1] if len(candidates) > 1 else None
    if top is not None and top.score >= 0.35:
        engine = top.engine
        variant = top.variant
        confidence = top.score
        evidence = list(top.evidence)
        if second is not None and second.score >= 0.35 and top.score - second.score < 0.15:
            ambiguous = True
            warnings.append(
                f"识别结果存在歧义：{top.label} ({top.score:.2f}) 与 "
                f"{second.label} ({second.score:.2f}) 特征接近，请人工确认。"
            )
    else:
        engine = "unknown"
        variant = None
        confidence = top.score if top is not None else 0.0
        evidence = list(top.evidence) if top is not None else []
        warnings.append(
            "未发现足够强的引擎特征。请确认这是完整的游戏目录，或检查是否使用了不支持的引擎。"
        )

    return DetectionResult(
        input_path=str(resolved.original),
        root=str(root),
        engine=engine,
        variant=variant,
        confidence=round(confidence, 4),
        evidence=evidence,
        candidates=candidates,
        ambiguous=ambiguous,
        warnings=warnings,
    )
