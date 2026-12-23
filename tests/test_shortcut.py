from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from galport.shortcut import normalize_input_text, resolve_input
from tests.helpers import make_game


class ShortcutTests(unittest.TestCase):
    def test_normalize_quoted_clipboard_path(self) -> None:
        self.assertEqual(normalize_input_text('  "C:\\Games\\My Game"  \n'), "C:\\Games\\My Game")

    def test_normalize_file_uri(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "my game"
            root.mkdir()
            normalized = normalize_input_text(root.as_uri())
            self.assertEqual(Path(normalized).resolve(), root.resolve())

    def test_resolve_quoted_path(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = make_game(Path(temp) / "game", {"Game.exe": b"exe"})
            resolved = resolve_input(f'"{root}"')
            self.assertEqual(resolved.root, root)

    def test_folder_input(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = make_game(Path(temp) / "game", {"Game.exe": b"exe"})
            resolved = resolve_input(root)
            self.assertEqual(resolved.root, root)
            self.assertEqual(resolved.launch_exe, root / "Game.exe")

    def test_exe_input_uses_parent(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = make_game(Path(temp) / "game", {"Game.exe": b"exe"})
            resolved = resolve_input(root / "Game.exe")
            self.assertEqual(resolved.root, root)

    @unittest.skipUnless(os.name == "nt", "Windows shortcut only")
    def test_lnk_input(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = make_game(base / "game", {"Game.exe": b"exe"})
            lnk = base / "Game.lnk"
            env = os.environ.copy()
            env["GALPORT_TEST_LNK"] = str(lnk)
            env["GALPORT_TEST_TARGET"] = str(root / "Game.exe")
            script = (
                "$w=New-Object -ComObject WScript.Shell;"
                "$s=$w.CreateShortcut($env:GALPORT_TEST_LNK);"
                "$s.TargetPath=$env:GALPORT_TEST_TARGET;"
                "$s.Save()"
            )
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                env=env,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            resolved = resolve_input(lnk)
            self.assertEqual(resolved.root, root)
            self.assertEqual(resolved.launch_exe, root / "Game.exe")


if __name__ == "__main__":
    unittest.main()
