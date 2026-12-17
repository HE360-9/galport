from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from galport.detector import detect_game
from galport.shortcut import resolve_input
from tests.helpers import make_game


class EngineDetectorTests(unittest.TestCase):
    def _detect(self, files: dict[str, bytes | str]):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = make_game(Path(temp.name) / "game", files)
        return detect_game(resolve_input(root))

    def test_nscripter(self) -> None:
        result = self._detect(
            {
                "arc.nsa": b"nsa",
                "0.txt": "text",
                "NScrflog.dat": "log",
                "Tsukihime.exe": b"junk NScripter Version 2.61 junk",
            }
        )
        self.assertEqual(result.engine, "nscripter")
        self.assertIn("2.61", result.variant or "")
        self.assertGreaterEqual(result.confidence, 0.9)
        self.assertTrue(any(e.code == "nscripter_exe_marker" for e in result.evidence))

    def test_kirikiri(self) -> None:
        result = self._detect(
            {
                "data.xp3": b"xp3",
                "patch.xp3": b"patch",
                "startup.tjs": "start",
                "krkr.exe": b"junk KiriKiri junk",
            }
        )
        self.assertEqual(result.engine, "kirikiri")
        self.assertGreaterEqual(result.confidence, 0.9)

    def test_renpy(self) -> None:
        result = self._detect(
            {
                "game/script.rpy": "label start:\n    return\n",
                "renpy.exe": b"Ren'Py launcher",
            }
        )
        self.assertEqual(result.engine, "renpy")
        self.assertGreaterEqual(result.confidence, 0.85)

    def test_tyrano(self) -> None:
        result = self._detect(
            {
                "tyrano/tyrano.js": "// engine",
                "data/scenario/first.ks": "first",
                "index.html": "<html></html>",
            }
        )
        self.assertEqual(result.engine, "tyrano")

    def test_unity(self) -> None:
        result = self._detect(
            {
                "Game_Data/Managed/Assembly-CSharp.dll": b"managed",
                "Game_Data/globalgamemanagers": b"data",
                "UnityPlayer.dll": b"unity",
                "Game.exe": b"UnityPlayer",
            }
        )
        self.assertEqual(result.engine, "unity")

    def test_rpgmaker(self) -> None:
        result = self._detect(
            {
                "www/js/rpg_core.js": "// core",
                "www/data/System.json": "{}",
                "www/index.html": "<html></html>",
                "Game.exe": b"nwjs",
            }
        )
        self.assertEqual(result.engine, "rpgmaker")

    def test_unknown(self) -> None:
        result = self._detect({"readme.txt": "hello"})
        self.assertEqual(result.engine, "unknown")
        self.assertEqual(result.confidence, 0.0)
        self.assertTrue(result.warnings)


if __name__ == "__main__":
    unittest.main()
