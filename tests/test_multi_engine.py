from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from galport.detector import detect_game
from galport.formatting import engine_matrix
from galport.planner import build_plan
from galport.runtime_catalog import (
    ENGINE_SUPPORT,
    TYRANOR_ENGINES,
    catalog_text,
    support_for,
)
from galport.shortcut import resolve_input
from tests.helpers import make_game


class MultiEngineDetectionTests(unittest.TestCase):
    def _detect(self, files: dict[str, bytes | str]):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = make_game(Path(temp.name) / "game", files)
        return detect_game(resolve_input(root))

    def test_artemis(self) -> None:
        result = self._detect({"system.ini": "cfg", "data.pfs": b"pfs"})
        self.assertEqual(result.engine, "artemis")

    def test_siglus(self) -> None:
        result = self._detect({"Gameexe.dat": b"x", "Scene.pck": b"x"})
        self.assertEqual(result.engine, "siglus")
        self.assertEqual(result.variant, "SiglusEngine")

    def test_reallive(self) -> None:
        result = self._detect({"Gameexe.ini": "x", "SEEN.TXT": "x"})
        self.assertEqual(result.engine, "siglus")
        self.assertEqual(result.variant, "RealLive")

    def test_avg32(self) -> None:
        result = self._detect({"Gameexe.ini": "x", "SEEN001.TXT": "x"})
        self.assertEqual(result.engine, "siglus")
        self.assertEqual(result.variant, "AVG32")

    def test_gameexe_alone_is_not_enough(self) -> None:
        result = self._detect({"Gameexe.ini": "x"})
        self.assertNotEqual(result.engine, "siglus")

    def test_fvp(self) -> None:
        result = self._detect(
            {"script.hcb": b"x", "graph.bin": b"x", "voice.bin": b"x"}
        )
        self.assertEqual(result.engine, "fvp")

    def test_cmvs(self) -> None:
        result = self._detect(
            {"data/pack/script.cpz": b"x", "data/pack/start.ps3": b"x"}
        )
        self.assertEqual(result.engine, "cmvs")

    def test_system35(self) -> None:
        result = self._detect({"SA.ALD": b"x", "System39.ini": "x"})
        self.assertEqual(result.engine, "system35")

    def test_system4(self) -> None:
        result = self._detect({"System40.ini": "x", "game.ain": b"x"})
        self.assertEqual(result.engine, "system4")

    def test_systemnnn(self) -> None:
        result = self._detect({"spt/sys.spt": "x"})
        self.assertEqual(result.engine, "systemnnn")

    def test_bgi(self) -> None:
        result = self._detect({"system.arc": b"pack ipl._bp end"})
        self.assertEqual(result.engine, "bgi")

    def test_yuris(self) -> None:
        result = self._detect(
            {"yscfg.dat": b"x", "pac/data.ypf": b"x", "YS01.DLL": b"x"}
        )
        self.assertEqual(result.engine, "yuris")

    def test_catsystem2(self) -> None:
        result = self._detect({"config/startup.xml": "<x/>", "data.int": b"x"})
        self.assertEqual(result.engine, "catsystem2")

    def test_minori(self) -> None:
        result = self._detect({"scr.paz": b"x", "bg.paz": b"x", "sys.paz": b"x"})
        self.assertEqual(result.engine, "minori")

    def test_shiinario(self) -> None:
        result = self._detect({"RIO.INI": "x", "data.war": b"x"})
        self.assertEqual(result.engine, "shiinario")

    def test_age(self) -> None:
        result = self._detect({"SYS4INI.BIN": b"S4ICxxxx", "data.alf": b"x"})
        self.assertEqual(result.engine, "age")

    def test_livemaker(self) -> None:
        result = self._detect(
            {"live.lpb": b"x", "script.lsb": b"x", "live.dll": b"x"}
        )
        self.assertEqual(result.engine, "livemaker")


class MultiEnginePlanTests(unittest.TestCase):
    def _plan(self, files: dict[str, bytes | str]):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = make_game(Path(temp.name) / "game", files)
        resolved = resolve_input(root)
        detection = detect_game(resolved)
        return build_plan(resolved, detection)

    def test_tyranor_fallback_plan(self) -> None:
        plan = self._plan({"system.ini": "cfg", "data.pfs": b"pfs"})
        self.assertEqual(plan.route_id, "tyranor-next")
        self.assertTrue(plan.can_stage)
        self.assertEqual(plan.build_support, "runtime")
        self.assertIn("Tyranor", plan.runtime)
        self.assertTrue(any("prepare" in step for step in plan.steps))

    def test_livemaker_is_honestly_unsupported(self) -> None:
        plan = self._plan({"live.lpb": b"x", "script.lsb": b"x", "live.dll": b"x"})
        self.assertEqual(plan.route_id, "livemaker-manual")
        self.assertEqual(plan.build_support, "unsupported")
        self.assertFalse(plan.can_stage)

    def test_catalog_matches_tyranor_set(self) -> None:
        self.assertIn("artemis", TYRANOR_ENGINES)
        self.assertIn("catsystem2", TYRANOR_ENGINES)
        self.assertEqual(support_for("siglus").runtime, "tyranor-next")
        self.assertIn("Tyranor-Next", catalog_text())
        self.assertIn("Tyranor-Next", engine_matrix())
        self.assertNotEqual(ENGINE_SUPPORT["livemaker"].status, "external")


if __name__ == "__main__":
    unittest.main()
