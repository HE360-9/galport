"""Entry point for the packaged GalPort desktop application."""

from __future__ import annotations

import sys

import customtkinter as ctk

from galport import __version__
from galport.gui_touch import GalPortFApp, launch_gui
from galport.standalone import LAUNCHER_DEX, MANIFEST_TEMPLATE

try:
    from tkinterdnd2 import TkinterDnD
except ImportError:
    TkinterDnD = None


def main() -> int:
    if "--smoke-test" in sys.argv:
        root = ctk.CTk()
        root.withdraw()
        app = GalPortFApp(root)
        app.show_page("catalog")
        root.update_idletasks()
        data_ok = LAUNCHER_DEX.is_file() and MANIFEST_TEMPLATE.is_file()
        print(
            f"SMOKE_OK version={__version__} dnd={TkinterDnD is not None} "
            f"catalog={'Tyranor-Next' in app.catalog_textbox.get('1.0', 'end')} "
            f"standalone_data={data_ok} dex={LAUNCHER_DEX}"
        )
        root.destroy()
        return 0 if data_ok else 1
    launch_gui()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
