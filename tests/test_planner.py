from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from galport.service import scan_game
from tests.helpers import make_game


class PlannerTests(unittest.TestCase):
    def _scan(self, files: dict[str, bytes | str]):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = make_game(Path(temp.name) / "game", files)
        return scan_game(root)

    def test_nscripter_route(self) -> None:
        result = self._scan(
            {
                "arc.nsa": b"nsa",
                "0.txt": "text",
                "Tsukihime.exe": b"NScripter Version 2.61",
                "微软简楷体.TTF": b"font",
            }
        )
        self.assertEqual(result.plan.route_id, "onscripter-yuri")
        self.assertTrue(result.plan.can_stage)
        self.assertTrue(any("default.ttf" in warning for warning in result.plan.warnings))

    def test_kirikiri_route_warns_about_dll(self) -> None:
        result = self._scan(
            {
                "data.xp3": b"xp3",
                "startup.tjs": "start",
                "plugin.dll": b"dll",
            }
        )
        self.assertEqual(result.plan.route_id, "krkr2-runtime")
        self.assertTrue(result.plan.can_stage)
        self.assertTrue(any("DLL" in warning for warning in result.plan.warnings))

    def test_kirikiri_nested_plugin_and_package_diagnostics(self) -> None:
        result = self._scan(
            {
                "patch.xp3": b"patch",
                "startup.tjs": "start",
                "plugin/foo.dll": b"dll",
                "plugin/bar.so": b"so",
            }
        )
        self.assertEqual(result.plan.route_id, "krkr2-runtime")
        joined = "\n".join(result.plan.warnings)
        self.assertIn("foo.dll", joined)
        self.assertIn(".so", joined)
        self.assertIn("data.xp3", joined)

    def test_renpy_route(self) -> None:
        result = self._scan(
            {
                "game/script.rpy": "label start:\n    return\n",
                "renpy.exe": b"Ren'Py",
            }
        )
        self.assertEqual(result.plan.route_id, "renpy-official")
        self.assertEqual(result.plan.build_support, "command")

    def test_unknown_route(self) -> None:
        result = self._scan({"readme.txt": "hello"})
        self.assertEqual(result.plan.route_id, "manual")


if __name__ == "__main__":
    unittest.main()
