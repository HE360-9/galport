from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from galport import library


class LibraryTests(unittest.TestCase):
    def test_env_override(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "library"
            with patch.dict(os.environ, {"GALPORT_LIBRARY": str(target)}):
                self.assertEqual(library.load_library_dir(), target)

    def test_ensure_library_dir_writes_probe(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "library"
            self.assertTrue(library.ensure_library_dir(target))
            self.assertTrue(target.is_dir())
            self.assertFalse((target / ".galport-write-test").exists())

    def test_settings_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            target = base / "custom-library"
            settings = base / "settings.json"
            with (
                patch.dict(os.environ, {"GALPORT_LIBRARY": ""}),
                patch.object(library, "settings_path", return_value=settings),
            ):
                self.assertTrue(library.save_library_dir(target))
                self.assertEqual(library.load_library_dir(), target)


if __name__ == "__main__":
    unittest.main()
