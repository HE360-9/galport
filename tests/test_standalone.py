from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from pathlib import Path

from galport.standalone import (
    LAUNCHER_DEX,
    MANIFEST_TEMPLATE,
    _append_launcher_dex,
    _default_package,
    _font_has_unicode_cmap,
    _property_value,
    _validate_package,
    _validate_runtime,
    build_standalone_nscripter,
)
from galport.detector import detect_game
from galport.errors import BuildError
from galport.planner import build_plan
from galport.shortcut import resolve_input
from tests.helpers import make_game


class StandaloneHelperTests(unittest.TestCase):
    def test_package_generation(self) -> None:
        self.assertEqual(_default_package("Tsukihime"), "com.galport.tsukihime")
        self.assertEqual(_default_package("月姫"), "com.galport.game" + _default_package("月姫")[-8:])
        self.assertEqual(_validate_package("com.example.game"), "com.example.game")

    def test_invalid_package(self) -> None:
        for package in ("game", "com.1example.game", "com.example-game"):
            with self.assertRaises(BuildError):
                _validate_package(package)

    def test_property_escaping(self) -> None:
        self.assertEqual(_property_value("a\\b\nc"), "a\\\\b\\nc")

    def test_manifest_template_placeholders(self) -> None:
        self.assertTrue(MANIFEST_TEMPLATE.is_file())
        text = MANIFEST_TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("{{PACKAGE}}", text)
        self.assertIn("{{LABEL}}", text)
        self.assertIn("com.yuri.onscripter.GalPortLauncher", text)

    def test_font_unicode_cmap_detection(self) -> None:
        old_font_env = os.environ.get("GALPORT_TEST_OLD_FONT")
        if old_font_env:
            old_font = Path(old_font_env)
            if old_font.is_file():
                self.assertFalse(_font_has_unicode_cmap(old_font))
        unicode_font_env = os.environ.get(
            "GALPORT_TEST_UNICODE_FONT", r"C:\Windows\Fonts\simkai.ttf"
        )
        unicode_font = Path(unicode_font_env)
        if unicode_font.is_file():
            self.assertTrue(_font_has_unicode_cmap(unicode_font))

    def test_launcher_dex(self) -> None:
        self.assertTrue(LAUNCHER_DEX.is_file())
        self.assertGreater(LAUNCHER_DEX.stat().st_size, 1000)

    def test_runtime_validation(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            apk = Path(temp) / "runtime.apk"
            with zipfile.ZipFile(apk, "w") as zf:
                zf.writestr("classes.dex", b"dex")
                zf.writestr("lib/arm64-v8a/libonsyuri.so", b"lib")
            digest, warnings = _validate_runtime(apk)
            self.assertEqual(len(digest), 64)
            self.assertTrue(any("SHA256" in warning for warning in warnings))

    def test_output_inside_source_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            game = make_game(
                base / "Tsukihime",
                {
                    "arc.nsa": b"nsa",
                    "0.txt": "script",
                    "Tsukihime.exe": b"NScripter Version 2.61",
                },
            )
            runtime = base / "runtime.apk"
            with zipfile.ZipFile(runtime, "w") as zf:
                zf.writestr("classes.dex", b"dex")
                zf.writestr("lib/arm64-v8a/libonsyuri.so", b"lib")
            resolved = resolve_input(game)
            detection = detect_game(resolved)
            plan = build_plan(resolved, detection)
            self.assertEqual(detection.engine, "nscripter")
            with self.assertRaises(BuildError):
                build_standalone_nscripter(
                    resolved,
                    detection,
                    plan,
                    None,
                    runtime,
                    game / "out",
                    rights_ok=True,
                )
            self.assertFalse((game / "out").exists())

    def test_append_launcher_dex(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            apk = Path(temp) / "app.apk"
            with zipfile.ZipFile(apk, "w") as zf:
                zf.writestr("classes.dex", b"original")
                zf.writestr("classes2.dex", b"existing")
            log_path = Path(temp) / "log.txt"
            with log_path.open("w", encoding="utf-8") as log:
                target = _append_launcher_dex(apk, LAUNCHER_DEX, log)
            self.assertEqual(target, "classes3.dex")
            with zipfile.ZipFile(apk) as zf:
                self.assertIn("classes3.dex", zf.namelist())


if __name__ == "__main__":
    unittest.main()
