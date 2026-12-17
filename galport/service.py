"""High-level scan service shared by the CLI and GUI."""

from __future__ import annotations

from pathlib import Path

from .detector import detect_game
from .models import ScanResult
from .planner import build_plan
from .shortcut import ResolvedInput, resolve_input


def scan_resolved(resolved: ResolvedInput) -> ScanResult:
    detection = detect_game(resolved)
    plan = build_plan(resolved, detection)
    return ScanResult(
        input_path=str(resolved.original),
        resolved_target=str(resolved.target),
        root=str(resolved.root),
        detection=detection,
        plan=plan,
    )


def scan_game(input_path: str | Path) -> ScanResult:
    return scan_resolved(resolve_input(input_path))
