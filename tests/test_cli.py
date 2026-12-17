from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.helpers import make_game


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_build_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            sdk = base / "sdk"
            (sdk / "launcher").mkdir(parents=True)
            (sdk / "rapt").mkdir(parents=True)
            (sdk / "renpy.exe").write_bytes(b"fake")
            (sdk / "renpy.sh").write_text("#!/bin/sh\n", encoding="utf-8")
            project = make_game(
                base / "project",
                {
                    "game/script.rpy": "label start:\n    return\n",
                    ".android.json": "{}",
                },
            )
            output = base / "dist"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "galport",
                    "build",
                    str(project),
                    "--renpy-sdk",
                    str(sdk),
                    "--output",
                    str(output),
                    "--dry-run",
                    "--ack-rights",
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("android_build", proc.stdout)
            self.assertFalse(output.exists())

    def test_scan_json_and_prepare(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = make_game(
                base / "game",
                {
                    "arc.nsa": b"nsa",
                    "0.txt": "script",
                    "Tsukihime.exe": b"NScripter Version 2.61",
                    "微软简楷体.TTF": b"font",
                    "bgm/01.wav": b"wav",
                },
            )
            scan = subprocess.run(
                [sys.executable, "-m", "galport", "scan", str(root), "--json"],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(scan.returncode, 0, scan.stderr)
            payload = json.loads(scan.stdout)
            self.assertEqual(payload["detection"]["engine"], "nscripter")

            output = base / "out"
            prepare = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "galport",
                    "prepare",
                    str(root),
                    "--output",
                    str(output),
                    "--zip",
                    "--ack-rights",
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(prepare.returncode, 0, prepare.stderr)
            self.assertTrue((output / "Tsukihime-Android" / "Tsukihime" / "default.ttf").exists())
            self.assertTrue((output / "Tsukihime-Android.zip").exists())
            self.assertTrue((output / "Tsukihime-Android.zip.sha256").exists())

            refused = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "galport",
                    "prepare",
                    str(root),
                    "--output",
                    str(base / "out2"),
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(refused.returncode, 2)
            self.assertIn("ack-rights", refused.stderr)

    def test_tyranor_prepare(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root = make_game(
                base / "ArtemisGame",
                {
                    "system.ini": "[Artemis]",
                    "data.pfs": b"pfs",
                    "ArtemisGame.exe": b"Artemis",
                    "engine.dll": b"dll",
                    "SEEN.TXT": "script",
                    "save1.sav": b"save",
                },
            )
            output = base / "out"
            prepare = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "galport",
                    "prepare",
                    str(root),
                    "--output",
                    str(output),
                    "--ack-rights",
                ],
                cwd=PROJECT_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            self.assertEqual(prepare.returncode, 0, prepare.stderr)
            package = output / "ArtemisGame-Tyranor"
            self.assertTrue((package / "README_TYRANOR.txt").exists())
            game_dir = package / "ArtemisGame"
            self.assertTrue((game_dir / "ArtemisGame.exe").exists())
            self.assertTrue((game_dir / "engine.dll").exists())
            self.assertTrue((game_dir / "SEEN.TXT").exists())
            self.assertFalse((game_dir / "save1.sav").exists())
            self.assertIn("Tyranor-Next", prepare.stdout)


if __name__ == "__main__":
    unittest.main()
