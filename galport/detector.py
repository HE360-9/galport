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
