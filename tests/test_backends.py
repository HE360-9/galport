from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from galport.backends import BackendContext, all_backends, get_backend
from galport.detector import detect_game
from galport.errors import BuildError
from galport.models import BuildOptions
from galport.planner import build_plan
from galport.shortcut import resolve_input
from tests.helpers import make_game


def _make_renpy_project(base: Path) -> tuple[Path, Path]:
    sdk = base / "renpy-sdk"
    (sdk / "launcher").mkdir(parents=True)
    (sdk / "rapt").mkdir(parents=True)
    (sdk / "renpy.exe").write_bytes(b"fake renpy")
    (sdk / "renpy.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    project = make_game(
        base / "project",
        {
            "game/script.rpy": "label start:\n    return\n",
            ".android.json": "{}",
        },
    )
    return sdk, project


class BackendRegistryTests(unittest.TestCase):
    def test_expected_backends(self) -> None:
        self.assertTrue(get_backend("renpy").can_build)
        self.assertTrue(get_backend("nscripter").can_stage)
        self.assertTrue(get_backend("kirikiri").can_stage)
        self.assertTrue(get_backend("artemis").can_stage)
        self.assertEqual(get_backend("artemis").route_id, "tyranor-next")
        self.assertIsNone(get_backend("unknown"))
        self.assertTrue(
            {"renpy", "nscripter", "kirikiri", "siglus", "catsystem2"}
            <= set(all_backends())
        )


class RenPyBackendTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.base = Path(self._temp.name)
        self.sdk, self.project = _make_renpy_project(self.base)
        resolved = resolve_input(self.project)
        detection = detect_game(resolved)
        plan = build_plan(resolved, detection)
        self.context = BackendContext(resolved, detection, plan)
        self.backend = get_backend("renpy")

    def _options(self, **overrides) -> BuildOptions:
        options = {
            "output_dir": str(self.base / "dist"),
            "renpy_sdk": str(self.sdk),
            "rights_ok": True,
        }
        options.update(overrides)
        return BuildOptions(**options)

    def test_dry_run_commands(self) -> None:
        result = self.backend.build(
            self.context,
            self._options(dry_run=True, bundle=True, install=True, launch=True),
        )
        self.assertTrue(result.success)
        self.assertTrue(result.dry_run)
        self.assertFalse((self.base / "dist").exists())
        self.assertEqual(len(result.commands), 2)
        self.assertIn("lint", result.commands[0])
        self.assertNotIn("--error-code", result.commands[0])
        self.assertIn("android_build", result.commands[1])
        self.assertIn("--bundle", result.commands[1])
        self.assertIn("--install", result.commands[1])
        self.assertIn("--launch", result.commands[1])

    def test_requires_rights(self) -> None:
        with self.assertRaises(BuildError):
            self.backend.build(self.context, self._options(rights_ok=False, dry_run=True))

    def test_missing_rapt(self) -> None:
        (self.sdk / "rapt").rmdir()
        with self.assertRaises(BuildError):
            self.backend.build(self.context, self._options(dry_run=True))

    def test_missing_android_config(self) -> None:
        (self.project / ".android.json").unlink()
        with self.assertRaises(BuildError):
            self.backend.build(self.context, self._options(dry_run=True))

    def test_output_inside_project_is_rejected(self) -> None:
        with self.assertRaises(BuildError):
            self.backend.build(
                self.context,
                self._options(dry_run=True, output_dir=str(self.project / "dist")),
            )

    def test_build_execution_with_mock(self) -> None:
        output = self.base / "dist"
        calls: list[list[str]] = []

        def fake_run(command, **kwargs):
            calls.append(command)
            if "lint" in command:
                return subprocess.CompletedProcess(command, 0, "lint ok\n", "")
            output.mkdir(parents=True, exist_ok=True)
            (output / "MyGame-1.0.aab").write_bytes(b"fake aab")
            return subprocess.CompletedProcess(command, 0, "build ok\n", "")

        with mock.patch("galport.backends.renpy.subprocess.run", side_effect=fake_run):
            result = self.backend.build(
                self.context,
                self._options(bundle=True),
            )
        self.assertTrue(result.success)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(result.artifacts), 1)
        self.assertEqual(result.artifacts[0].kind, "aab")
        self.assertEqual(len(result.artifacts[0].sha256), 64)
        self.assertTrue(Path(result.log_path).exists())
        self.assertIn("build ok", Path(result.log_path).read_text(encoding="utf-8"))

    def test_lint_failure_stops_build(self) -> None:
        def fake_run(command, **kwargs):
            return subprocess.CompletedProcess(command, 1, "", "lint failed\n")

        with mock.patch("galport.backends.renpy.subprocess.run", side_effect=fake_run):
            result = self.backend.build(self.context, self._options())
        self.assertFalse(result.success)
        self.assertEqual(len(result.commands), 1)
        self.assertIn("lint", result.message.lower())

    def test_build_runs_on_temporary_copy_and_keeps_source(self) -> None:
        output = self.base / "dist"
        seen_projects: list[Path] = []

        def fake_run(command, **kwargs):
            if "android_build" in command:
                project = Path(command[3])
            else:
                project = Path(command[1])
            seen_projects.append(project)
            # Simulate Ren'Py creating .rpyc/cache/build files in the project.
            (project / "tool_touched.txt").write_text("tool side effect", encoding="utf-8")
            if "android_build" in command:
                output.mkdir(parents=True, exist_ok=True)
                (output / "MyGame-1.0.apk").write_bytes(b"fake apk")
            return subprocess.CompletedProcess(command, 0, "ok\n", "")

        source_before = {
            str(path.relative_to(self.project)): path.read_bytes()
            for path in self.project.rglob("*")
            if path.is_file()
        }
        with mock.patch("galport.backends.renpy.subprocess.run", side_effect=fake_run):
            result = self.backend.build(self.context, self._options())
        self.assertTrue(result.success)
        self.assertEqual(len(seen_projects), 2)
        self.assertEqual(seen_projects[0], seen_projects[1])
        self.assertTrue(
            all(project != self.project for project in seen_projects),
            "Ren'Py must run on a temporary project copy",
        )
        self.assertFalse(any(project.exists() for project in seen_projects))
        self.assertFalse((self.project / "tool_touched.txt").exists())
        source_after = {
            str(path.relative_to(self.project)): path.read_bytes()
            for path in self.project.rglob("*")
            if path.is_file()
        }
        self.assertEqual(source_before, source_after)


if __name__ == "__main__":
    unittest.main()
