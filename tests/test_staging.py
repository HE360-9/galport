from __future__ import annotations

import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from galport.detector import detect_game
from galport.errors import StagingError
from galport.planner import build_plan
from galport.shortcut import resolve_input
from galport.staging import stage_nscripter
from tests.helpers import make_game


class StagingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.root = make_game(
            self.base / "月姫 Ver0.91",
            {
                "arc.nsa": b"nsa",
                "0.txt": "script",
                "Tsukihime.exe": b"NScripter Version 2.61",
                "NScrflog.dat": "log",
                "envdata": b"env",
                "gloval.sav": b"global",
                "pref.json": "{}",
                "save1.dat": b"save",
                "微软简楷体.TTF": b"font",
                "bgm/01.wav": b"wav",
                "全CG存档/gloval.sav": b"backup",
                "汉化补丁备份/0.txt": "old",
                "游戏说明.txt": "readme",
                "bgm/save2.dat": b"nested-save",
            },
        )
        self.resolved = resolve_input(self.root)
        self.detection = detect_game(self.resolved)
        self.plan = build_plan(self.resolved, self.detection)

    def _stage(self, output: Path, **kwargs):
        return stage_nscripter(
            self.resolved,
            self.detection,
            self.plan,
            output,
            **kwargs,
        )

    def test_stage_cleans_and_renames_font(self) -> None:
        result = self._stage(self.base / "out", rights_ok=True)
        game_dir = Path(result.game_dir)
        self.assertEqual(result.name, "Tsukihime")
        self.assertEqual(game_dir.name, "Tsukihime")
        self.assertTrue((game_dir / "arc.nsa").exists())
        self.assertTrue((game_dir / "0.txt").exists())
        self.assertTrue((game_dir / "bgm" / "01.wav").exists())
        self.assertTrue((game_dir / "default.ttf").exists())
        self.assertFalse((game_dir / "Tsukihime.exe").exists())
        self.assertFalse((game_dir / "pref.json").exists())
        self.assertFalse((game_dir / "save1.dat").exists())
        self.assertFalse((game_dir / "NScrflog.dat").exists())
        self.assertFalse((game_dir / "全CG存档").exists())
        self.assertFalse((game_dir / "汉化补丁备份").exists())
        self.assertFalse((game_dir / "bgm" / "save2.dat").exists())
        self.assertTrue((Path(result.output_root) / "Tsukihime-Android" / "README_ANDROID.txt").exists())
        manifest = json.loads(
            (Path(result.output_root) / "Tsukihime-Android" / "manifest.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(manifest["engine"], "nscripter")
        self.assertTrue(manifest["rights_acknowledged"])
        self.assertEqual(result.font_source, "微软简楷体.TTF")

    def test_zip_output_and_checksum(self) -> None:
        result = self._stage(self.base / "outzip", rights_ok=True, zip_output=True)
        archive = Path(result.archive_path or "")
        self.assertTrue(archive.exists())
        self.assertEqual(result.archive_path, str(archive))
        self.assertGreater(result.archive_bytes or 0, 0)
        checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
        self.assertEqual(result.archive_sha256, checksum)
        sidecar = archive.with_name(archive.name + ".sha256")
        self.assertTrue(sidecar.exists())
        self.assertIn(checksum, sidecar.read_text(encoding="utf-8"))
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
        self.assertIn("Tsukihime-Android/Tsukihime/arc.nsa", names)
        self.assertIn("Tsukihime-Android/Tsukihime/default.ttf", names)
        self.assertIn("Tsukihime-Android/manifest.json", names)

    def test_requires_rights(self) -> None:
        with self.assertRaises(StagingError):
            self._stage(self.base / "out2", rights_ok=False)

    def test_refuses_output_inside_source(self) -> None:
        with self.assertRaises(StagingError):
            self._stage(self.root / "android-out", rights_ok=True)

    def test_source_is_unchanged(self) -> None:
        self._stage(self.base / "out3", rights_ok=True)
        self.assertTrue((self.root / "Tsukihime.exe").exists())
        self.assertTrue((self.root / "pref.json").exists())
        self.assertFalse((self.root / "default.ttf").exists())

    def test_kirikiri_stage_excludes_dll(self) -> None:
        from galport.staging import stage_kirikiri

        kiri_root = make_game(
            self.base / "KiriGame",
            {
                "data.xp3": b"xp3",
                "patch.xp3": b"patch",
                "startup.tjs": "start",
                "scenario/first.ks": "first",
                "plugin/foo.dll": b"dll",
                "plugin/bar.so": b"so",
                "Game.exe": b"KiriKiri",
                "save1.dat": b"save",
                "readme.txt": "readme",
                "font.ttf": b"font",
            },
        )
        resolved = resolve_input(kiri_root)
        detection = detect_game(resolved)
        plan = build_plan(resolved, detection)
        result = stage_kirikiri(
            resolved,
            detection,
            plan,
            self.base / "kiri-out",
            rights_ok=True,
        )
        game_dir = Path(result.game_dir)
        self.assertEqual(result.engine, "kirikiri")
        self.assertTrue((game_dir / "data.xp3").exists())
        self.assertTrue((game_dir / "patch.xp3").exists())
        self.assertTrue((game_dir / "startup.tjs").exists())
        self.assertTrue((game_dir / "scenario" / "first.ks").exists())
        self.assertTrue((game_dir / "plugin" / "bar.so").exists())
        self.assertTrue((game_dir / "default.ttf").exists())
        self.assertFalse((game_dir / "plugin" / "foo.dll").exists())
        self.assertFalse((game_dir / "Game.exe").exists())
        self.assertFalse((game_dir / "save1.dat").exists())
        self.assertFalse((game_dir / "readme.txt").exists())


if __name__ == "__main__":
    unittest.main()
