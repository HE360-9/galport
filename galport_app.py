"""Entry point for the packaged GalPort desktop application."""

from __future__ import annotations

import os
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
        library_ok = True
        library_path = ""
        if os.environ.get("GALPORT_LIBRARY"):
            resolved_library = app._ensure_library(show_error=False)
            library_ok = resolved_library is not None
            library_path = str(resolved_library or "")
            if resolved_library is not None:
                try:
                    (resolved_library / ".galport-smoke-ok").write_text(
                        __version__, encoding="utf-8"
                    )
                except OSError:
                    library_ok = False
        print(
            f"SMOKE_OK version={__version__} dnd={TkinterDnD is not None} "
            f"catalog={'Tyranor-Next' in app.catalog_textbox.get('1.0', 'end')} "
            f"standalone_data={data_ok} dex={LAUNCHER_DEX} "
            f"library={library_path}"
        )
        root.destroy()
        return 0 if data_ok and library_ok else 1
    launch_gui()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
