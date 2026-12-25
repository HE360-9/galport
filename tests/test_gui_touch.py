from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

try:
    import customtkinter as ctk
except ImportError:  # optional GUI dependency
    ctk = None

from tests.helpers import make_game


@unittest.skipIf(ctk is None, "customtkinter is not installed")
@unittest.skipIf(
    os.name != "nt" and not os.environ.get("DISPLAY"),
    "no display available",
)
class TouchGalGuiSmokeTests(unittest.TestCase):
    def test_app_constructs_and_analyzes(self) -> None:
        from galport.gui_touch import GalPortFApp

        with tempfile.TemporaryDirectory() as temp:
            root = make_game(
                Path(temp) / "ArtemisGame",
                {"system.ini": "[Artemis]", "data.pfs": b"pfs"},
            )
            ui_root = ctk.CTk()
            ui_root.withdraw()
            try:
                app = GalPortFApp(ui_root)
                app.path_var.set(str(root))
                app.analyze()
                ui_root.update_idletasks()
                self.assertEqual(app._scan.detection.engine, "artemis")
                self.assertEqual(app.primary_button.cget("text"), "生成数据包")
                self.assertEqual(app.secondary_button.cget("text"), "分析详情")
                self.assertIn("artemis", app.catalog_textbox.get("1.0", "end").lower())
            finally:
                ui_root.destroy()

    def test_library_page_creates_env_library(self) -> None:
        from galport.gui_touch import GalPortFApp

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "library"
            ui_root = ctk.CTk()
            ui_root.withdraw()
            try:
                with patch.dict(os.environ, {"GALPORT_LIBRARY": str(target)}):
                    app = GalPortFApp(ui_root)
                    app.show_page("library")
                    ui_root.update_idletasks()
                self.assertEqual(app.library_var.get(), str(target))
                self.assertTrue(target.is_dir())
            finally:
                ui_root.destroy()

    @unittest.skipIf(os.name != "nt", "Windows explorer test")
    def test_open_library_prefers_direct_explorer(self) -> None:
        from galport.gui_touch import GalPortFApp

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "library"
            target.mkdir()
            ui_root = ctk.CTk()
            ui_root.withdraw()
            try:
                app = GalPortFApp(ui_root)
                with patch("galport.gui_touch.subprocess.Popen") as popen:
                    app._open_library(target)
                self.assertEqual(popen.call_args.args[0][0], "explorer.exe")
                self.assertEqual(popen.call_args.args[0][1], str(target))
            finally:
                ui_root.destroy()

    def test_folder_button_opens_picker_and_analyzes(self) -> None:
        from galport.gui_touch import GalPortFApp

        with tempfile.TemporaryDirectory() as temp:
            root = make_game(
                Path(temp) / "ArtemisGame",
                {"system.ini": "[Artemis]", "data.pfs": b"pfs"},
            )
            ui_root = ctk.CTk()
            ui_root.withdraw()
            try:
                app = GalPortFApp(ui_root)
                with patch(
                    "galport.gui_touch.filedialog.askdirectory",
                    return_value=str(root),
                ) as picker:
                    app.folder_button.invoke()
                picker.assert_called_once()
                self.assertEqual(app.path_var.get(), str(root))
                self.assertIsNotNone(app._scan)
                self.assertEqual(app._scan.detection.engine, "artemis")
            finally:
                ui_root.destroy()


if __name__ == "__main__":
    unittest.main()
