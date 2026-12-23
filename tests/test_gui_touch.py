from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
