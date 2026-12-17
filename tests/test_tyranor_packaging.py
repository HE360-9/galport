from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from galport.detector import detect_game
from galport.planner import build_plan
from galport.shortcut import resolve_input
from galport.staging import stage_tyranor
from tests.helpers import make_game


ENGINE_FIXTURES: dict[str, dict[str, bytes | str]] = {
    "artemis": {"system.ini": "[Artemis]", "data.pfs": b"pfs"},
    "siglus": {"Gameexe.dat": b"x", "Scene.pck": b"x", "SEEN.TXT": "script"},
    "fvp": {"script.hcb": b"x", "graph.bin": b"x", "voice.bin": b"x"},
    "cmvs": {"data/pack/script.cpz": b"x", "data/pack/start.ps3": b"x"},
    "system35": {"SA.ALD": b"x", "System39.ini": "x"},
    "system4": {"System40.ini": "x", "game.ain": b"x"},
    "systemnnn": {"spt/sys.spt": "x"},
    "bgi": {"system.arc": b"pack ipl._bp end"},
    "yuris": {"yscfg.dat": b"x", "pac/data.ypf": b"x", "YS01.DLL": b"x"},
    "catsystem2": {"config/startup.xml": "<x/>", "data.int": b"x"},
    "minori": {"scr.paz": b"x", "bg.paz": b"x", "sys.paz": b"x"},
    "shiinario": {"RIO.INI": "x", "data.war": b"x"},
    "age": {"SYS4INI.BIN": b"S4ICxxxx", "data.alf": b"x"},
}


class TyranorPackagingTests(unittest.TestCase):
    def test_all_tyranor_engines_survive_staging(self) -> None:
        for engine, files in ENGINE_FIXTURES.items():
            with self.subTest(engine=engine):
                temp = tempfile.TemporaryDirectory()
                self.addCleanup(temp.cleanup)
                base = Path(temp.name)
                root = make_game(base / "source", files)
                resolved = resolve_input(root)
                detection = detect_game(resolved)
                self.assertEqual(detection.engine, engine)
                plan = build_plan(resolved, detection)
                self.assertEqual(plan.route_id, "tyranor-next")
                result = stage_tyranor(
                    resolved,
                    detection,
                    plan,
                    base / "out",
                    rights_ok=True,
                )
                restaged = detect_game(resolve_input(result.game_dir))
                self.assertEqual(restaged.engine, engine)
                self.assertTrue((Path(result.output_root) / f"{result.name}-Tyranor").is_dir())


if __name__ == "__main__":
    unittest.main()
