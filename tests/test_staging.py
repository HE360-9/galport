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
from galport.staging import stage_nscripter, stage_tyranor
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
        def snapshot() -> dict[str, tuple[int, int, str]]:
            return {
                str(path.relative_to(self.root)): (
                    path.stat().st_size,
                    path.stat().st_mtime_ns,
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                )
                for path in self.root.rglob("*")
                if path.is_file()
            }

        before = snapshot()
        self._stage(self.base / "out3", rights_ok=True)
        self.assertEqual(snapshot(), before)
        self.assertTrue((self.root / "Tsukihime.exe").exists())
        self.assertTrue((self.root / "pref.json").exists())
        self.assertFalse((self.root / "default.ttf").exists())

    def test_tyranor_stage_preserves_windows_files_and_top_level_txt(self) -> None:
        tyranor_root = make_game(
            self.base / "ArtemisGame",
            {
                "system.ini": "[Artemis]",
                "data.pfs": b"pfs",
                "ArtemisGame.exe": b"Artemis runtime",
                "engine.dll": b"dll",
                "README.txt": "readme",
                "SEEN.TXT": "script",
                "save1.sav": b"save",
                "backup/old.dat": b"old",
                "data/sub.txt": "nested",
                "font.ttf": b"font",
            },
        )
        resolved = resolve_input(tyranor_root)
        detection = detect_game(resolved)
        plan = build_plan(resolved, detection)
        self.assertEqual(detection.engine, "artemis")
        self.assertTrue(plan.can_stage)
        result = stage_tyranor(
            resolved,
            detection,
            plan,
            self.base / "tyranor-out",
            rights_ok=True,
        )
        output_root = Path(result.output_root)
        game_dir = Path(result.game_dir)
        self.assertTrue((output_root / "ArtemisGame-Tyranor").is_dir())
        self.assertTrue((output_root / "ArtemisGame-Tyranor" / "README_TYRANOR.txt").is_file())
        self.assertFalse((output_root / "ArtemisGame-Android").exists())
        self.assertTrue((game_dir / "ArtemisGame.exe").exists())
        self.assertTrue((game_dir / "engine.dll").exists())
        self.assertTrue((game_dir / "README.txt").exists())
        self.assertTrue((game_dir / "SEEN.TXT").exists())
        self.assertTrue((game_dir / "data" / "sub.txt").exists())
        self.assertTrue((game_dir / "font.ttf").exists())
        self.assertFalse((game_dir / "default.ttf").exists())
        self.assertFalse((game_dir / "save1.sav").exists())
        self.assertFalse((game_dir / "backup").exists())
        manifest = json.loads(
            (output_root / "ArtemisGame-Tyranor" / "manifest.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(manifest["route_id"], "tyranor-next")
        self.assertTrue(manifest["rights_acknowledged"])

    def test_tyranor_zip_output(self) -> None:
        tyranor_root = make_game(
            self.base / "SiglusGame",
            {
                "Gameexe.dat": b"x",
                "Scene.pck": b"x",
                "SiglusGame.exe": b"SiglusEngine",
                "SEEN.TXT": "script",
                "save2.dat": b"save",
            },
        )
        resolved = resolve_input(tyranor_root)
        detection = detect_game(resolved)
        plan = build_plan(resolved, detection)
        result = stage_tyranor(
            resolved,
            detection,
            plan,
            self.base / "tyranor-zip-out",
            rights_ok=True,
            zip_output=True,
        )
        archive = Path(result.archive_path or "")
        self.assertTrue(archive.exists())
        self.assertTrue(archive.name.endswith("-Tyranor.zip"))
        self.assertTrue(archive.with_name(archive.name + ".sha256").exists())
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
        self.assertIn("SiglusGame-Tyranor/SiglusGame/Gameexe.dat", names)
        self.assertIn("SiglusGame-Tyranor/SiglusGame/SiglusGame.exe", names)
        self.assertNotIn("SiglusGame-Tyranor/SiglusGame/save2.dat", names)

    def test_tyranor_rejects_livemaker(self) -> None:
        root = make_game(
            self.base / "LiveMakerGame",
            {"live.lpb": b"x", "script.lsb": b"x", "live.dll": b"x"},
        )
        resolved = resolve_input(root)
        detection = detect_game(resolved)
        plan = build_plan(resolved, detection)
        self.assertEqual(detection.engine, "livemaker")
        with self.assertRaises(StagingError):
            stage_tyranor(resolved, detection, plan, self.base / "lm-out", rights_ok=True)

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
