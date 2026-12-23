"""Resolve a user-supplied game directory, executable, or Windows shortcut."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import url2pathname

from .errors import InputError


@dataclass
class ResolvedInput:
    """The normalized interesting paths for one user input."""

    original: Path
    target: Path
    root: Path
    launch_exe: Path | None = None


def _powershell_resolve_lnk(lnk: Path) -> str:
    """Use the Windows shell COM API to read a .lnk target.

    We pass the path through an environment variable so paths containing
    quotes, spaces or CJK characters do not need shell escaping.
    """

    script = (
        "$ErrorActionPreference='Stop';"
        "$w=New-Object -ComObject WScript.Shell;"
        "$s=$w.CreateShortcut($env:GALPORT_LNK);"
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8;"
        "if ($s.TargetPath) { [Console]::WriteLine($s.TargetPath) }"
    )
    env = os.environ.copy()
    env["GALPORT_LNK"] = str(lnk)
    errors: list[str] = []
    for executable in ("powershell", "pwsh"):
        if not shutil.which(executable):
            continue
        try:
            proc = subprocess.run(
                [
                    executable,
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    script,
                ],
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            errors.append(f"{executable}: {exc}")
            continue
        if proc.returncode == 0:
            output = proc.stdout.lstrip("\ufeff").strip()
            if output:
                return output.splitlines()[-1].strip()
        errors.append(
            f"{executable}: {proc.stderr.strip() or 'shortcut has no TargetPath'}"
        )
    raise InputError(
        "无法解析 Windows 快捷方式。请直接提供游戏目录或 exe。"
        + (f" ({'; '.join(errors)})" if errors else "")
    )


def _looks_like_helper_exe(name: str) -> bool:
    lower = name.lower()
    helpers = (
        "unins",
        "setup",
        "vcredist",
        "dxsetup",
        "crash",
        "elevate",
        "launcher",
        "update",
        "config",
    )
    return lower.startswith(helpers)


def _find_launch_exe(root: Path) -> Path | None:
    exes = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".exe"]
    preferred = [p for p in exes if not _looks_like_helper_exe(p.name)]
    candidates = preferred or exes
    if not candidates:
        return None
    return sorted(candidates, key=lambda p: p.name.lower())[0]


def normalize_input_text(text: str) -> str:
    """Normalize a pasted/dropped path for the GUI and CLI.

    Handles Explorer's quoted "Copy as path", file:// URIs and multi-line
    clipboard text. Only the first non-empty line is used.
    """

    lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    value = lines[0]
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        value = value[1:-1].strip()
    if value.lower().startswith("file://"):
        parsed = urlparse(value)
        path = url2pathname(parsed.path)
        if parsed.netloc and parsed.netloc.lower() != "localhost":
            path = f"//{parsed.netloc}{path}"
        value = path
    return value.strip()


def resolve_input(input_path: str | os.PathLike[str]) -> ResolvedInput:
    """Normalize a folder, executable, or .lnk to a game root.

    The source directory is never modified.
    """

    if isinstance(input_path, str):
        input_path = normalize_input_text(input_path)
        if not input_path:
            raise InputError("路径为空。")
    original = Path(input_path).expanduser()
    if not original.is_absolute():
        original = (Path.cwd() / original).resolve()
    else:
        original = original.resolve()
    if not original.exists():
        raise InputError(f"路径不存在: {original}")

    target = original
    if original.suffix.lower() == ".lnk":
        if os.name != "nt":
            raise InputError("解析 .lnk 只能在 Windows 上进行；请直接提供游戏目录或 exe。")
        target = Path(_powershell_resolve_lnk(original))
        if not target.is_absolute():
            target = (original.parent / target).resolve()
        if not target.exists():
            raise InputError(
                f"快捷方式指向的目标不存在: {target}\n"
                "可能是游戏移动过位置，或快捷方式已经失效。"
            )
    if target.is_file():
        root = target.parent
    elif target.is_dir():
        root = target
    else:
        raise InputError(f"不支持的输入类型: {target}")

    launch_exe: Path | None
    if target.is_file() and target.suffix.lower() == ".exe":
        launch_exe = target
    else:
        launch_exe = _find_launch_exe(root)

    return ResolvedInput(
        original=original,
        target=target,
        root=root,
        launch_exe=launch_exe,
    )
