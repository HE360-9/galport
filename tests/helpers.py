from __future__ import annotations

from pathlib import Path


def make_game(base: Path, files: dict[str, bytes | str]) -> Path:
    for relative, contents in files.items():
        path = base / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(contents, str):
            path.write_text(contents, encoding="utf-8")
        else:
            path.write_bytes(contents)
    return base
