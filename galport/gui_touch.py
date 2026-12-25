"""TouchGal-inspired front-end for GalPort.

The main window is built with CustomTkinter so the white/blue cards, rounded
corners and cover/game-card layout can match the selected F concept while
keeping the existing scan, staging, Ren'Py build and catalog functionality.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # source runs can still use paste/browse without drag-and-drop
    DND_FILES = None
    TkinterDnD = None

from . import __version__
from .backends import BackendContext, get_backend
from .detector import detect_game
from .errors import GalPortError
from .formatting import format_build, format_scan, format_stage, format_standalone
from .library import (
    default_library_dir,
    ensure_library_dir,
    fallback_library_dir,
    list_library_entries,
    load_library_dir,
    save_library_dir,
)
from .models import BuildOptions
from .planner import build_plan
from .runtime_catalog import catalog_text
from .service import scan_game
from .shortcut import normalize_input_text, resolve_input
from .standalone import build_standalone_nscripter
from .toolchain import discover_toolchain


DATA_DIR = Path(__file__).with_name("data")


class GalPortFApp:
    """Main window for the selected TouchGal-style layout."""

    NAV_ITEMS = (
        ("workbench", "工作台"),
        ("library", "文件库"),
        ("renpy", "Ren'Py 构建"),
        ("catalog", "运行时目录"),
        ("details", "分析详情"),
    )

    def __init__(self, root: ctk.CTk) -> None:
        self.root = root
        self.root.title(f"GalPort {__version__} - PC Galgame 安卓路线助手")
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        width = min(1360, max(1080, screen_w - 80))
        height = min(860, max(700, screen_h - 100))
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(1020, 680)
        self.root.configure(fg_color="#f5f9ff")
        self._set_icon()

        self.path_var = tk.StringVar()
        self.status_var = tk.StringVar(
            value="点击文件夹图标选择游戏，也可以拖入游戏目录、exe 或 .lnk。"
        )
        self.sdk_var = tk.StringVar(value=os.environ.get("GALPORT_RENPY_SDK", ""))
        self.library_var = tk.StringVar(value=str(load_library_dir()))
        self.build_output_var = tk.StringVar(value=self.library_var.get())
        self.bundle_var = tk.BooleanVar(value=False)
        self.install_var = tk.BooleanVar(value=False)
        self.launch_var = tk.BooleanVar(value=False)
        self.dry_run_var = tk.BooleanVar(value=False)

        self._scan = None
        self._busy = False
        self._primary_action = None
        self._secondary_action = None
        self._images: list[object] = []
        self._cover_photo = None
        self._pages: dict[str, ctk.CTkBaseClass] = {}
        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._current_page = "workbench"

        self._load_images()
        self._build_ui()
        self._register_drop()
        self._update_game_card()
        self._refresh_buttons()
        self._set_text("")
        self.show_page("workbench")

    # ------------------------------------------------------------------ assets
    def _set_icon(self) -> None:
        icon = DATA_DIR / "galport.ico"
        if icon.is_file():
            try:
                self.root.iconbitmap(default=str(icon))
            except tk.TclError:
                pass

    def _load_images(self) -> None:
        self.logo_image = self._load_ctk_image("galport_icon.png", (34, 34))
        self.banner_image = self._load_ctk_image("banner_art.png", (230, 150))
        cover = DATA_DIR / "game_cover_round.png"
        if cover.is_file():
            image = Image.open(cover).convert("RGBA").resize(
                (222, 304), Image.Resampling.LANCZOS
            )
            self._cover_photo = ImageTk.PhotoImage(image)

    def _load_ctk_image(self, name: str, size: tuple[int, int]):
        path = DATA_DIR / name
        if not path.is_file():
            return None
        try:
            image = Image.open(path)
            ctk_image = ctk.CTkImage(
                light_image=image,
                dark_image=image,
                size=size,
            )
            self._images.append(ctk_image)
            return ctk_image
        except OSError:
            return None

    # ------------------------------------------------------------------ layout
    def _build_ui(self) -> None:
        self._build_topbar()
        self._build_statusbar()
        self.page_container = ctk.CTkFrame(
            self.root, fg_color="#f5f9ff", corner_radius=0
        )
        self.page_container.pack(fill="both", expand=True)
        self._build_pages()

    def _build_topbar(self) -> None:
        self.topbar = ctk.CTkFrame(
            self.root, height=64, fg_color="#ffffff", corner_radius=0
        )
        self.topbar.pack(fill="x")
        self.topbar.pack_propagate(False)

        brand = ctk.CTkFrame(self.topbar, fg_color="transparent")
        brand.pack(side="left", padx=(32, 8), pady=10)
        if self.logo_image is not None:
            ctk.CTkLabel(
                brand, image=self.logo_image, text="", fg_color="transparent"
            ).pack(side="left", padx=(0, 8))
        text = ctk.CTkFrame(brand, fg_color="transparent")
        text.pack(side="left")
        ctk.CTkLabel(
            text,
            text="GalPort",
            font=("Microsoft YaHei UI", 17, "bold"),
            text_color="#1d2e44",
            height=22,
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            text,
            text="PC 游戏，带去手机",
            font=("Microsoft YaHei UI", 9),
            text_color="#96a4b5",
            height=14,
            anchor="w",
        ).pack(anchor="w")

        nav = ctk.CTkFrame(self.topbar, fg_color="transparent")
        nav.pack(side="left", padx=(26, 0))
        for key, label in self.NAV_ITEMS:
            button = ctk.CTkButton(
                nav,
                text=label,
                width=82,
                height=34,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#eef7ff",
                text_color="#60758b",
                font=("Microsoft YaHei UI", 11),
                border_width=0,
                command=lambda k=key: self.show_page(k),
            )
            button.pack(side="left", padx=(0, 2))
            self._nav_buttons[key] = button

        right = ctk.CTkFrame(self.topbar, fg_color="transparent")
        right.pack(side="right", padx=(0, 30))
        ctk.CTkLabel(
            right,
            text="本地处理",
            width=62,
            height=24,
            corner_radius=20,
            fg_color="#f1f8ff",
            text_color="#4d77a6",
            font=("Microsoft YaHei UI", 9),
        ).pack(side="left", padx=(0, 12))
        ctk.CTkLabel(
            right,
            text=f"v{__version__}",
            text_color="#9cabbb",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left")

    def _build_statusbar(self) -> None:
        bar = ctk.CTkFrame(
            self.root, height=32, fg_color="#ffffff", corner_radius=0
        )
        bar.pack(side="bottom", fill="x")
        bar.pack_propagate(False)
        ctk.CTkLabel(
            bar,
            textvariable=self.status_var,
            font=("Microsoft YaHei UI", 10),
            text_color="#7d8fa2",
            anchor="w",
        ).pack(side="left", padx=18)
        ctk.CTkLabel(
            bar,
            text="本地处理 · 不上传游戏 · 仅处理已获授权的游戏",
            font=("Microsoft YaHei UI", 9),
            text_color="#a0adbb",
        ).pack(side="right", padx=18)

    def _build_pages(self) -> None:
        self._pages["workbench"] = self._build_workbench_page()
        self._pages["library"] = self._build_library_page()
        self._pages["renpy"] = self._build_renpy_page()
        self._pages["catalog"] = self._build_catalog_page()
        self._pages["details"] = self._build_details_page()

    def _make_scroll_page(self):
        return ctk.CTkScrollableFrame(
            self.page_container,
            fg_color="#f5f9ff",
            corner_radius=0,
            scrollbar_button_color="#d8e6f5",
            scrollbar_button_hover_color="#bfd4ea",
        )

    def _build_workbench_page(self):
        page = self._make_scroll_page()
        inner = ctk.CTkFrame(page, fg_color="transparent")
        inner.pack(fill="x", padx=38, pady=(18, 22))

        self._build_banner(inner)
        self._build_game_section(inner)
        self._build_runtime_section(inner)
        return page

    def _build_banner(self, parent) -> None:
        self.banner_frame = ctk.CTkFrame(
            parent, height=170, fg_color="#eaf5ff", corner_radius=18
        )
        self.banner_frame.pack(fill="x", pady=(0, 16))
        self.banner_frame.grid_propagate(False)
        self.banner_frame.grid_columnconfigure(0, weight=1)
        self.banner_frame.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(self.banner_frame, fg_color="transparent")
        self.banner_left = left
        left.grid(row=0, column=0, sticky="nsew", padx=(28, 0), pady=17)
        title_row = ctk.CTkFrame(left, fg_color="transparent")
        title_row.pack(fill="x")
        title_font = ("Microsoft YaHei UI", 23, "bold")
        ctk.CTkLabel(
            title_row,
            text="把喜欢的 ",
            font=title_font,
            text_color="#1d2e44",
            height=32,
        ).pack(side="left")
        ctk.CTkLabel(
            title_row,
            text="Galgame",
            font=title_font,
            text_color="#0072e8",
            height=32,
        ).pack(side="left")
        ctk.CTkLabel(
            title_row,
            text="，带去手机上",
            font=title_font,
            text_color="#1d2e44",
            height=32,
        ).pack(side="left")
        ctk.CTkLabel(
            left,
            text="点路径栏左侧的文件夹图标选择游戏，识别引擎，看看它适合怎么移植。",
            font=("Microsoft YaHei UI", 11),
            text_color="#6f859b",
            height=20,
            anchor="w",
        ).pack(anchor="w", pady=(2, 10))

        self.search_frame = ctk.CTkFrame(
            left,
            fg_color="#ffffff",
            corner_radius=12,
            border_width=1,
            border_color="#d9eafb",
        )
        self.search_frame.pack(fill="x")
        self.folder_button = ctk.CTkButton(
            self.search_frame,
            text="📁",
            width=36,
            height=32,
            corner_radius=8,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#6f8fad",
            border_width=1,
            border_color="#d9e8f8",
            font=("Segoe UI Emoji", 14),
            command=self.choose_folder,
        )
        self.folder_button.pack(side="left", padx=(8, 2), pady=4)
        self.path_entry = ctk.CTkEntry(
            self.search_frame,
            textvariable=self.path_var,
            placeholder_text="点击左侧文件夹图标选择游戏，或拖入游戏目录",
            height=34,
            corner_radius=8,
            border_width=0,
            fg_color="#ffffff",
            text_color="#40566d",
            placeholder_text_color="#9aaabb",
            font=("Microsoft YaHei UI", 11),
        )
        self.path_entry.pack(side="left", fill="x", expand=True, padx=(0, 6), pady=4)
        self.path_entry.bind("<Return>", lambda _event: self.analyze())

        self.analyze_button = ctk.CTkButton(
            self.search_frame,
            text="分析",
            width=64,
            height=32,
            corner_radius=9,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 10, "bold"),
            command=self.analyze,
        )
        self.analyze_button.pack(side="right", padx=(4, 5), pady=4)
        self.browse_button = ctk.CTkButton(
            self.search_frame,
            text="浏览…",
            width=68,
            height=32,
            corner_radius=9,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self._show_browse_menu,
        )
        self.browse_button.pack(side="right", padx=(4, 0), pady=4)
        self.paste_button = ctk.CTkButton(
            self.search_frame,
            text="粘贴地址",
            width=84,
            height=32,
            corner_radius=9,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self.paste_path,
        )
        self.paste_button.pack(side="right", padx=(4, 0), pady=4)

        if self.banner_image is not None:
            self.banner_art_label = ctk.CTkLabel(
                self.banner_frame,
                image=self.banner_image,
                text="",
                fg_color="transparent",
            )
            self.banner_art_label.grid(
                row=0, column=1, sticky="e", padx=(8, 18), pady=10
            )

    def _build_game_section(self, parent) -> None:
        head = ctk.CTkFrame(parent, fg_color="transparent")
        head.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            head,
            text="当前游戏",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color="#1d2e44",
        ).pack(side="left")
        ctk.CTkLabel(
            head,
            text="从上面的路径开始",
            font=("Microsoft YaHei UI", 10),
            text_color="#91a2b4",
        ).pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            head,
            text="重新分析",
            width=76,
            height=28,
            corner_radius=8,
            fg_color="transparent",
            hover_color="#eaf5ff",
            text_color="#3f78b5",
            border_width=0,
            font=("Microsoft YaHei UI", 10),
            command=self.analyze,
        ).pack(side="right")

        self.game_card = ctk.CTkFrame(
            parent,
            fg_color="#ffffff",
            corner_radius=16,
            border_width=1,
            border_color="#e8f1fa",
        )
        self.game_card.pack(fill="x")
        self.game_card.grid_columnconfigure(1, weight=1)

        self.cover_canvas = tk.Canvas(
            self.game_card,
            width=222,
            height=304,
            highlightthickness=0,
            bd=0,
            bg="#ffffff",
        )
        self.cover_canvas.grid(row=0, column=0, sticky="nw", padx=16, pady=16)
        if self._cover_photo is not None:
            self.cover_canvas.create_image(
                0, 0, anchor="nw", image=self._cover_photo
            )
        self.cover_title_item = self.cover_canvas.create_text(
            15,
            268,
            anchor="sw",
            text="等待选择游戏",
            fill="#ffffff",
            font=("Microsoft YaHei UI", 13, "bold"),
            width=192,
        )
        self.cover_sub_item = self.cover_canvas.create_text(
            15,
            292,
            anchor="sw",
            text="从上面的路径开始",
            fill="#cbd7ec",
            font=("Microsoft YaHei UI", 9),
        )

        info = ctk.CTkFrame(self.game_card, fg_color="transparent")
        info.grid(row=0, column=1, sticky="nsew", padx=(2, 16), pady=14)
        self.game_name_label = ctk.CTkLabel(
            info,
            text="还没有选择游戏",
            font=("Microsoft YaHei UI", 20, "bold"),
            text_color="#1d2e44",
            anchor="w",
        )
        self.game_name_label.pack(fill="x")
        self.path_label = ctk.CTkLabel(
            info,
            text="从上面的路径开始",
            font=("Microsoft YaHei UI", 10),
            text_color="#8b9daf",
            anchor="w",
        )
        self.path_label.pack(fill="x", pady=(2, 8))

        self.tags_frame = ctk.CTkFrame(info, fg_color="transparent")
        self.tags_frame.pack(fill="x", pady=(0, 10))
        self.tag_labels: list[ctk.CTkLabel] = []
        for _ in range(4):
            tag = ctk.CTkLabel(
                self.tags_frame,
                text="",
                height=24,
                corner_radius=6,
                fg_color="#f4f9ff",
                text_color="#4f7ba9",
                font=("Microsoft YaHei UI", 9),
            )
            self.tag_labels.append(tag)

        engine_row = ctk.CTkFrame(info, fg_color="transparent")
        engine_row.pack(fill="x")
        self.engine_icon = ctk.CTkLabel(
            engine_row,
            text="?",
            width=36,
            height=36,
            corner_radius=10,
            fg_color="#f0edff",
            text_color="#6652c8",
            font=("Microsoft YaHei UI", 15, "bold"),
        )
        self.engine_icon.pack(side="left")
        self.engine_name_label = ctk.CTkLabel(
            engine_row,
            text="等待分析",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color="#1d2e44",
            anchor="w",
        )
        self.engine_name_label.pack(side="left", padx=(10, 0))
        self.engine_variant_label = ctk.CTkLabel(
            engine_row,
            text="",
            font=("Microsoft YaHei UI", 9),
            text_color="#98a8b9",
            anchor="w",
        )
        self.engine_variant_label.pack(side="left", padx=(8, 0))
        self.confidence_label = ctk.CTkLabel(
            engine_row,
            text="--",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color="#16805d",
        )
        self.confidence_label.pack(side="right")

        self.confidence_bar = ctk.CTkProgressBar(
            info,
            height=6,
            corner_radius=3,
            fg_color="#edf3fb",
            progress_color="#16805d",
        )
        self.confidence_bar.pack(fill="x", pady=(8, 12))
        self.confidence_bar.set(0)

        self.route_box = ctk.CTkFrame(
            info,
            fg_color="#f8fbff",
            corner_radius=12,
            border_width=1,
            border_color="#e3eef9",
        )
        self.route_box.pack(fill="x")
        route_copy = ctk.CTkFrame(self.route_box, fg_color="transparent")
        route_copy.pack(side="left", fill="x", expand=True, padx=(14, 8), pady=10)
        ctk.CTkLabel(
            route_copy,
            text="推荐路线",
            font=("Microsoft YaHei UI", 9),
            text_color="#96a6b8",
            anchor="w",
            height=16,
        ).pack(anchor="w")
        self.route_title_label = ctk.CTkLabel(
            route_copy,
            text="等待识别",
            font=("Microsoft YaHei UI", 13, "bold"),
            text_color="#1d2e44",
            anchor="w",
            height=20,
        )
        self.route_title_label.pack(anchor="w")
        self.route_desc_label = ctk.CTkLabel(
            route_copy,
            text="先选择一个游戏",
            font=("Microsoft YaHei UI", 9),
            text_color="#8194a8",
            anchor="w",
            justify="left",
            wraplength=470,
        )
        self.route_desc_label.pack(anchor="w", pady=(2, 0))

        route_actions = ctk.CTkFrame(self.route_box, fg_color="transparent")
        route_actions.pack(side="right", padx=(0, 10), pady=10)
        self.primary_button = ctk.CTkButton(
            route_actions,
            text="生成数据包",
            width=104,
            height=34,
            corner_radius=9,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 10, "bold"),
            command=self._on_primary,
        )
        self.primary_button.pack(fill="x", pady=(0, 6))
        self.secondary_button = ctk.CTkButton(
            route_actions,
            text="分析详情",
            width=104,
            height=32,
            corner_radius=9,
            fg_color="#ffffff",
            hover_color="#eaf5ff",
            text_color="#2d6ba5",
            border_width=1,
            border_color="#d8e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self._on_secondary,
        )
        self.secondary_button.pack(fill="x")

    def _build_runtime_section(self, parent) -> None:
        head = ctk.CTkFrame(parent, fg_color="transparent")
        head.pack(fill="x", pady=(18, 10))
        ctk.CTkLabel(
            head,
            text="运行时目录",
            font=("Microsoft YaHei UI", 14, "bold"),
            text_color="#1d2e44",
        ).pack(side="left")
        ctk.CTkLabel(
            head,
            text="点开可以看每个引擎的支持状态",
            font=("Microsoft YaHei UI", 10),
            text_color="#91a2b4",
        ).pack(side="left", padx=(8, 0))
        ctk.CTkButton(
            head,
            text="查看全部",
            width=72,
            height=28,
            corner_radius=8,
            fg_color="transparent",
            hover_color="#eaf5ff",
            text_color="#3f78b5",
            border_width=0,
            font=("Microsoft YaHei UI", 10),
            command=lambda: self.show_page("catalog"),
        ).pack(side="right")

        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x")
        items = (
            ("O", "OnscripterYuri", "NScripter · 已验证", "#e9f5ff", "#2781d0"),
            ("K", "Krkr2", "KiriKiri · 实验性", "#f1edff", "#6a55ca"),
            ("T", "Tyranor-Next", "多引擎 · 外部运行时", "#fff1f6", "#d76894"),
            ("R", "Ren'Py", "官方构建 · 已验证", "#eaf8f1", "#20845f"),
        )
        for index, (letter, name, sub, bg, fg) in enumerate(items):
            row.grid_columnconfigure(index, weight=1)
            card = ctk.CTkFrame(
                row,
                height=70,
                fg_color="#ffffff",
                corner_radius=14,
                border_width=1,
                border_color="#e8f1fa",
                cursor="hand2",
            )
            card.grid(
                row=0,
                column=index,
                sticky="ew",
                padx=(0 if index == 0 else 6, 0),
            )
            icon = ctk.CTkLabel(
                card,
                text=letter,
                width=36,
                height=36,
                corner_radius=10,
                fg_color=bg,
                text_color=fg,
                font=("Microsoft YaHei UI", 15, "bold"),
            )
            icon.pack(side="left", padx=(12, 9), pady=12)
            name_label = ctk.CTkLabel(
                card,
                text=name,
                font=("Microsoft YaHei UI", 11, "bold"),
                text_color="#1d2e44",
                anchor="w",
            )
            name_label.pack(side="left", anchor="n", pady=(12, 0))
            sub_label = ctk.CTkLabel(
                card,
                text=sub,
                font=("Microsoft YaHei UI", 9),
                text_color="#94a5b7",
                anchor="w",
            )
            sub_label.place(relx=0.0, rely=0.62, x=57)

            for widget in (card, icon, name_label, sub_label):
                widget.bind("<Button-1>", lambda _event: self.show_page("catalog"))

    def _build_library_page(self):
        page = ctk.CTkFrame(self.page_container, fg_color="#f5f9ff", corner_radius=0)
        inner = ctk.CTkFrame(page, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=38, pady=(18, 22))
        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x")
        title_box = ctk.CTkFrame(head, fg_color="transparent")
        title_box.pack(side="left", anchor="w")
        ctk.CTkLabel(
            title_box,
            text="文件库",
            font=("Microsoft YaHei UI", 20, "bold"),
            text_color="#1d2e44",
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text="生成的运行时数据包和 APK 都会保存到这里；需要时点开就能取出。若自动打开被安全软件拦截，可点“复制路径”后粘贴到资源管理器。",
            font=("Microsoft YaHei UI", 10),
            text_color="#7c8fa2",
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        actions = ctk.CTkFrame(head, fg_color="transparent")
        actions.pack(side="right", anchor="n")
        for label, command in (
            ("更改位置", self.choose_library),
            ("刷新", self.refresh_library),
            ("复制路径", self.copy_library_path),
        ):
            ctk.CTkButton(
                actions,
                text=label,
                width=78,
                height=30,
                corner_radius=8,
                fg_color="#f4faff",
                hover_color="#e4f2ff",
                text_color="#3d6fa8",
                border_width=1,
                border_color="#d9e8f8",
                font=("Microsoft YaHei UI", 10),
                command=command,
            ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions,
            text="打开文件夹",
            width=96,
            height=30,
            corner_radius=8,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 10, "bold"),
            command=self.open_library,
        ).pack(side="left")

        path_card = ctk.CTkFrame(
            inner,
            fg_color="#ffffff",
            corner_radius=14,
            border_width=1,
            border_color="#e8f1fa",
        )
        path_card.pack(fill="x", pady=(14, 10))
        ctk.CTkLabel(
            path_card,
            text="当前目录",
            font=("Microsoft YaHei UI", 9),
            text_color="#96a6b8",
            anchor="w",
        ).pack(anchor="w", padx=16, pady=(10, 0))
        self.library_path_label = ctk.CTkLabel(
            path_card,
            text=self.library_var.get(),
            font=("Microsoft YaHei UI", 11),
            text_color="#3f5a75",
            anchor="w",
            justify="left",
            wraplength=1050,
        )
        self.library_path_label.pack(anchor="w", padx=16, pady=(2, 12))

        self.library_list_frame = ctk.CTkScrollableFrame(
            inner,
            fg_color="#f5f9ff",
            corner_radius=0,
            scrollbar_button_color="#d8e6f5",
            scrollbar_button_hover_color="#bfd4ea",
        )
        self.library_list_frame.pack(fill="both", expand=True)
        return page

    def _library_path(self) -> Path:
        value = self.library_var.get().strip()
        return Path(value).expanduser() if value else default_library_dir()

    def _library_inside_current_source(self, path: Path) -> bool:
        if self._scan is None:
            return False
        root = Path(self._scan.root).resolve()
        candidate = path.expanduser().resolve()
        return candidate == root or root in candidate.parents

    def _set_library_path(self, path: Path, *, save: bool = True) -> None:
        old = self.library_var.get()
        new = str(Path(path).expanduser())
        self.library_var.set(new)
        if not self.build_output_var.get().strip() or self.build_output_var.get() == old:
            self.build_output_var.set(new)
        if hasattr(self, "library_path_label"):
            self.library_path_label.configure(text=new)
        if save:
            save_library_dir(Path(new))

    def _ensure_library(self, show_error: bool = True) -> Path | None:
        path = self._library_path()
        if self._library_inside_current_source(path):
            if show_error:
                messagebox.showerror(
                    "文件库位置无效",
                    "文件库不能放在当前游戏源目录内。\n"
                    "请到“文件库”页点击“更改位置”，选择一个游戏目录之外的位置。",
                    parent=self.root,
                )
            return None
        if ensure_library_dir(path):
            return path
        fallback = fallback_library_dir()
        if (
            fallback != path
            and not self._library_inside_current_source(fallback)
            and ensure_library_dir(fallback)
        ):
            self._set_library_path(fallback)
            self.status_var.set(f"默认文件库不可写，已切换到: {fallback}")
            return fallback
        if show_error:
            messagebox.showerror(
                "文件库不可写",
                "无法创建或写入文件库目录:\n"
                f"{path}\n\n"
                "请到“文件库”页点击“更改位置”，或检查 360/Defender 等安全软件是否阻止了 GalPort。",
                parent=self.root,
            )
        return None

    def refresh_library(self) -> None:
        self._refresh_library()

    def _refresh_library(self) -> None:
        if not hasattr(self, "library_list_frame"):
            return
        for child in self.library_list_frame.winfo_children():
            child.destroy()
        path = self._ensure_library(show_error=False)
        if path is None:
            self.library_path_label.configure(text=self.library_var.get())
            ctk.CTkLabel(
                self.library_list_frame,
                text="文件库不可用。请检查路径权限，或点击“更改位置”换一个目录。",
                font=("Microsoft YaHei UI", 11),
                text_color="#9a6a37",
                anchor="w",
            ).pack(fill="x", padx=12, pady=30)
            return
        self.library_path_label.configure(text=str(path))
        entries = list_library_entries(path)
        if not entries:
            ctk.CTkLabel(
                self.library_list_frame,
                text="文件库还是空的。生成数据包或 APK 后，这里会出现对应内容。",
                font=("Microsoft YaHei UI", 11),
                text_color="#91a2b4",
                anchor="w",
            ).pack(fill="x", padx=12, pady=30)
            return
        for entry in entries:
            self._add_library_row(entry)

    @staticmethod
    def _format_bytes(value: int) -> str:
        if value >= 1024**3:
            return f"{value / (1024**3):.2f} GB"
        if value >= 1024**2:
            return f"{value / (1024**2):.1f} MB"
        if value >= 1024:
            return f"{value / 1024:.1f} KB"
        return f"{value} B"

    def _add_library_row(self, entry: Path) -> None:
        try:
            stat = entry.stat()
            is_dir = entry.is_dir()
        except OSError:
            return
        if is_dir:
            badge = "DIR"
            bg = "#eaf5ff"
            fg = "#2a74b8"
            kind = "文件夹"
        else:
            suffix = entry.suffix.lower().lstrip(".").upper() or "FILE"
            badge = suffix[:4]
            bg = "#fff3f7"
            fg = "#d25f8b"
            kind = suffix or "文件"
        row = ctk.CTkFrame(
            self.library_list_frame,
            fg_color="#ffffff",
            corner_radius=12,
            border_width=1,
            border_color="#e8f1fa",
        )
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(
            row,
            text=badge,
            width=46,
            height=36,
            corner_radius=8,
            fg_color=bg,
            text_color=fg,
            font=("Microsoft YaHei UI", 9, "bold"),
        ).pack(side="left", padx=(12, 10), pady=10)
        text_box = ctk.CTkFrame(row, fg_color="transparent")
        text_box.pack(side="left", fill="x", expand=True, pady=8)
        ctk.CTkLabel(
            text_box,
            text=entry.name,
            font=("Microsoft YaHei UI", 11, "bold"),
            text_color="#1d2e44",
            anchor="w",
            wraplength=650,
        ).pack(anchor="w")
        meta = f"{kind} · {datetime.fromtimestamp(stat.st_mtime):%Y-%m-%d %H:%M}"
        if not is_dir:
            meta += f" · {self._format_bytes(stat.st_size)}"
        ctk.CTkLabel(
            text_box,
            text=meta,
            font=("Microsoft YaHei UI", 9),
            text_color="#91a2b4",
            anchor="w",
        ).pack(anchor="w")
        buttons = ctk.CTkFrame(row, fg_color="transparent")
        buttons.pack(side="right", padx=(8, 12))
        ctk.CTkButton(
            buttons,
            text="打开",
            width=58,
            height=28,
            corner_radius=8,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 9),
            command=lambda path=entry: self._open_library_entry(path),
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            buttons,
            text="删除",
            width=58,
            height=28,
            corner_radius=8,
            fg_color="#fff5f7",
            hover_color="#ffe7ed",
            text_color="#c04f78",
            border_width=1,
            border_color="#f3dce4",
            font=("Microsoft YaHei UI", 9),
            command=lambda path=entry: self._delete_library_entry(path),
        ).pack(side="left")

    def _copy_path_to_clipboard(self, path: Path) -> bool:
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(str(path))
            self.root.update_idletasks()
            return True
        except tk.TclError:
            return False

    def copy_library_path(self) -> None:
        path = self._library_path()
        if self._copy_path_to_clipboard(path):
            self.status_var.set(f"文件库路径已复制: {path}")

    def _open_library(self, path: Path) -> None:
        if os.name == "nt":
            try:
                # Prefer launching explorer.exe directly. os.startfile goes through
                # ShellExecute, which some security suites block for unsigned apps
                # even when the folder itself is writable.
                if path.is_file():
                    subprocess.Popen(["explorer.exe", "/select,", str(path)])
                else:
                    subprocess.Popen(["explorer.exe", str(path)])
                return
            except OSError as exc:
                try:
                    os.startfile(str(path))
                    return
                except OSError:
                    self._copy_path_to_clipboard(path)
                    messagebox.showinfo(
                        "无法打开",
                        f"Windows 拒绝从 GalPort 打开这个位置:\n{path}\n\n"
                        "已把路径复制到剪贴板。请按 Win+E 打开资源管理器，"
                        "粘贴到地址栏后回车。\n"
                        f"系统错误: {exc}",
                        parent=self.root,
                    )
                    return
        try:
            subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            self._copy_path_to_clipboard(path)
            messagebox.showinfo(
                "无法打开",
                f"无法打开这个位置:\n{path}\n\n路径已复制到剪贴板。\n{exc}",
                parent=self.root,
            )

    def _open_library_entry(self, path: Path) -> None:
        if not path.exists():
            self._refresh_library()
            return
        self._open_library(path)

    def _delete_library_entry(self, path: Path) -> None:
        if self._busy:
            return
        if not path.exists():
            self._refresh_library()
            return
        kind = "文件夹" if path.is_dir() else "文件"
        if not messagebox.askyesno(
            "删除" + kind,
            f"确定从文件库删除这个{kind}吗？\n\n{path.name}",
            parent=self.root,
        ):
            return
        try:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except OSError as exc:
            messagebox.showerror("删除失败", str(exc), parent=self.root)
            return
        self._refresh_library()
        self.status_var.set(f"已从文件库删除: {path.name}")

    def open_library(self) -> None:
        path = self._ensure_library()
        if path is not None:
            self._copy_path_to_clipboard(path)
            self.status_var.set(f"文件库路径已复制: {path}")
            self._open_library(path)

    def choose_library(self) -> None:
        current = self._library_path()
        initial = current if current.is_dir() else current.parent
        selected = filedialog.askdirectory(
            parent=self.root,
            title="选择文件库目录",
            initialdir=str(initial),
        )
        if not selected:
            return
        path = Path(selected).expanduser()
        if self._library_inside_current_source(path):
            messagebox.showerror(
                "文件库位置无效",
                "文件库不能放在当前游戏源目录内，请选择游戏目录之外的位置。",
                parent=self.root,
            )
            return
        if not ensure_library_dir(path):
            messagebox.showerror(
                "文件库不可写",
                f"无法创建或写入目标目录:\n{path}\n\n请换一个目录，或检查安全软件权限。",
                parent=self.root,
            )
            return
        self._set_library_path(path)
        self._refresh_library()
        self.status_var.set(f"文件库已切换到: {path}")

    def _build_renpy_page(self):
        page = self._make_scroll_page()
        inner = ctk.CTkFrame(page, fg_color="transparent")
        inner.pack(fill="x", padx=38, pady=(18, 24))

        ctk.CTkLabel(
            inner,
            text="Ren'Py Android 构建",
            font=("Microsoft YaHei UI", 20, "bold"),
            text_color="#1d2e44",
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner,
            text="使用 Ren'Py 官方 android_build 生成 APK/AAB。构建会先复制到临时目录，源项目不会被修改；需要本机 SDK、RAPT 和 Android SDK 已配置好。",
            font=("Microsoft YaHei UI", 11),
            text_color="#7c8fa2",
            anchor="w",
        ).pack(anchor="w", pady=(5, 16))

        card = ctk.CTkFrame(
            inner,
            fg_color="#ffffff",
            corner_radius=16,
            border_width=1,
            border_color="#e8f1fa",
        )
        card.pack(fill="x")
        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="x", padx=20, pady=18)

        sdk_row = ctk.CTkFrame(form, fg_color="transparent")
        sdk_row.pack(fill="x", pady=5)
        ctk.CTkLabel(
            sdk_row,
            text="Ren'Py SDK",
            width=110,
            anchor="w",
            font=("Microsoft YaHei UI", 11),
            text_color="#42566d",
        ).pack(side="left")
        ctk.CTkEntry(
            sdk_row,
            textvariable=self.sdk_var,
            height=34,
            corner_radius=9,
            border_width=1,
            border_color="#d9e8f8",
            fg_color="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            sdk_row,
            text="浏览…",
            width=68,
            height=32,
            corner_radius=9,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self.choose_sdk,
        ).pack(side="left")

        out_row = ctk.CTkFrame(form, fg_color="transparent")
        out_row.pack(fill="x", pady=5)
        ctk.CTkLabel(
            out_row,
            text="输出目录",
            width=110,
            anchor="w",
            font=("Microsoft YaHei UI", 11),
            text_color="#42566d",
        ).pack(side="left")
        ctk.CTkEntry(
            out_row,
            textvariable=self.build_output_var,
            height=34,
            corner_radius=9,
            border_width=1,
            border_color="#d9e8f8",
            fg_color="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            out_row,
            text="浏览…",
            width=68,
            height=32,
            corner_radius=9,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self.choose_build_output,
        ).pack(side="left")

        options = ctk.CTkFrame(form, fg_color="transparent")
        options.pack(fill="x", pady=(14, 12))
        for text, variable in (
            ("AAB", self.bundle_var),
            ("构建后安装", self.install_var),
            ("启动", self.launch_var),
            ("Dry run", self.dry_run_var),
        ):
            ctk.CTkCheckBox(
                options,
                text=text,
                variable=variable,
                font=("Microsoft YaHei UI", 10),
                text_color="#4b5f75",
                checkbox_width=18,
                checkbox_height=18,
                corner_radius=5,
                border_width=1,
                fg_color="#0072e8",
                hover_color="#005fc1",
            ).pack(side="left", padx=(0, 18))

        action_row = ctk.CTkFrame(form, fg_color="transparent")
        action_row.pack(fill="x", pady=(4, 0))
        self.build_button = ctk.CTkButton(
            action_row,
            text="开始构建",
            width=120,
            height=36,
            corner_radius=9,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 11, "bold"),
            command=self.build_renpy,
        )
        self.build_button.pack(side="right")
        ctk.CTkLabel(
            action_row,
            text="建议先勾选 Dry run，确认命令和 SDK 配置后再实际构建。",
            font=("Microsoft YaHei UI", 9),
            text_color="#95a5b5",
        ).pack(side="left")
        return page

    def _build_catalog_page(self):
        page = ctk.CTkFrame(self.page_container, fg_color="#f5f9ff", corner_radius=0)
        inner = ctk.CTkFrame(page, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=38, pady=(18, 22))
        ctk.CTkLabel(
            inner,
            text="运行时目录",
            font=("Microsoft YaHei UI", 20, "bold"),
            text_color="#1d2e44",
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner,
            text="每个引擎对应的 Android 路线、验证状态和打包方式。外部运行时不包含在 GalPort 内。",
            font=("Microsoft YaHei UI", 10),
            text_color="#7c8fa2",
            anchor="w",
        ).pack(anchor="w", pady=(4, 12))
        self.catalog_textbox = ctk.CTkTextbox(
            inner,
            fg_color="#ffffff",
            corner_radius=14,
            border_width=1,
            border_color="#e8f1fa",
            text_color="#4d6178",
            font=("Consolas", 10),
            wrap="none",
        )
        self.catalog_textbox.pack(fill="both", expand=True)
        self.catalog_textbox.insert("1.0", catalog_text())
        self.catalog_textbox.configure(state="disabled")
        return page

    def _build_details_page(self):
        page = ctk.CTkFrame(self.page_container, fg_color="#f5f9ff", corner_radius=0)
        inner = ctk.CTkFrame(page, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=38, pady=(18, 22))
        head = ctk.CTkFrame(inner, fg_color="transparent")
        head.pack(fill="x")
        title_box = ctk.CTkFrame(head, fg_color="transparent")
        title_box.pack(side="left", anchor="w")
        ctk.CTkLabel(
            title_box,
            text="分析详情",
            font=("Microsoft YaHei UI", 20, "bold"),
            text_color="#1d2e44",
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            title_box,
            text="引擎证据、候选结果、警告以及打包/构建日志。",
            font=("Microsoft YaHei UI", 10),
            text_color="#7c8fa2",
            anchor="w",
        ).pack(anchor="w", pady=(4, 0))
        actions = ctk.CTkFrame(head, fg_color="transparent")
        actions.pack(side="right", anchor="n")
        ctk.CTkButton(
            actions,
            text="清空",
            width=68,
            height=30,
            corner_radius=8,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self.clear,
        ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(
            actions,
            text="保存分析 JSON",
            width=112,
            height=30,
            corner_radius=8,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 10, "bold"),
            command=self.save_json,
        ).pack(side="left")
        self.output = ctk.CTkTextbox(
            inner,
            fg_color="#ffffff",
            corner_radius=14,
            border_width=1,
            border_color="#e8f1fa",
            text_color="#43566c",
            font=("Consolas", 10),
            wrap="word",
        )
        self.output.pack(fill="both", expand=True, pady=(14, 0))
        return page

    # --------------------------------------------------------------- navigation
    def show_page(self, key: str) -> None:
        if key not in self._pages:
            return
        for page in self._pages.values():
            page.pack_forget()
        self._pages[key].pack(fill="both", expand=True)
        self._current_page = key
        if key == "library":
            self._refresh_library()
        for name, button in self._nav_buttons.items():
            if name == key:
                button.configure(fg_color="#e7f3ff", text_color="#0072e8")
            else:
                button.configure(fg_color="transparent", text_color="#60758b")

    def _register_drop(self) -> None:
        if DND_FILES is None or TkinterDnD is None:
            return
        try:
            TkinterDnD.require(self.root)
        except Exception:
            return
        targets = [
            self.banner_frame,
            getattr(self, "banner_left", None),
            getattr(self, "banner_art_label", None),
            self.search_frame,
            self.folder_button,
            self.path_entry,
            self.paste_button,
            self.browse_button,
            self.analyze_button,
            self._pages.get("workbench"),
        ]
        for widget in targets:
            if widget is None:
                continue
            try:
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", self._on_drop)
            except Exception:
                continue

    def _on_drop(self, event):
        try:
            paths = self.root.tk.splitlist(event.data)
        except tk.TclError:
            paths = [event.data]
        if not paths:
            return getattr(event, "action", None)
        value = normalize_input_text(str(paths[0]))
        if value:
            self.path_var.set(value)
            self.analyze()
        return getattr(event, "action", None)

    # --------------------------------------------------------------- path input
    def paste_path(self) -> None:
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            messagebox.showinfo(
                "剪贴板为空",
                "请先从资源管理器复制游戏目录、exe 或 .lnk 路径。",
                parent=self.root,
            )
            return
        value = normalize_input_text(text)
        if not value:
            messagebox.showinfo(
                "剪贴板为空", "剪贴板里没有可用的路径。", parent=self.root
            )
            return
        self.path_var.set(value)
        self.analyze()

    def _show_browse_menu(self) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="选择游戏文件夹…", command=self.choose_folder)
        menu.add_command(label="选择 exe / .lnk…", command=self.choose_file)
        try:
            menu.tk_popup(
                self.browse_button.winfo_rootx(),
                self.browse_button.winfo_rooty()
                + self.browse_button.winfo_height(),
            )
        finally:
            menu.grab_release()

    def choose_folder(self) -> None:
        current = self.path_var.get().strip()
        options: dict[str, object] = {
            "parent": self.root,
            "title": "选择游戏文件夹",
        }
        if current:
            candidate = Path(current)
            if candidate.is_dir():
                options["initialdir"] = str(candidate)
            elif candidate.is_file():
                options["initialdir"] = str(candidate.parent)
        directory = filedialog.askdirectory(**options)
        if directory:
            self.path_var.set(directory)
            self.analyze()

    def choose_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="选择游戏 exe 或快捷方式",
            filetypes=[
                ("游戏程序或快捷方式", "*.exe *.lnk"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self.path_var.set(path)
            self.analyze()

    def choose_sdk(self) -> None:
        directory = filedialog.askdirectory(
            parent=self.root, title="选择 Ren'Py SDK 根目录"
        )
        if directory:
            self.sdk_var.set(directory)

    def choose_build_output(self) -> None:
        directory = filedialog.askdirectory(
            parent=self.root, title="选择构建输出目录"
        )
        if directory:
            self.build_output_var.set(directory)

    # ----------------------------------------------------------------- analysis
    def analyze(self) -> None:
        if self._busy:
            return
        path = self.path_var.get().strip()
        if not path:
            messagebox.showinfo(
                "提示",
                "请先粘贴或选择一个游戏目录、exe 或快捷方式。",
                parent=self.root,
            )
            return
        self.status_var.set("正在识别引擎...")
        self.root.update_idletasks()
        try:
            result = scan_game(path)
        except GalPortError as exc:
            self._scan = None
            self._set_text("")
            self._update_game_card()
            self._refresh_buttons()
            self.status_var.set("分析失败")
            messagebox.showerror("分析失败", str(exc), parent=self.root)
            return
        except Exception as exc:
            self._scan = None
            self._set_text("")
            self._update_game_card()
            self._refresh_buttons()
            self.status_var.set("分析失败")
            messagebox.showerror(
                "分析失败", f"{type(exc).__name__}: {exc}", parent=self.root
            )
            return

        self._scan = result
        self._set_text(format_scan(result))
        self._update_game_card()
        self._refresh_buttons()
        self.status_var.set(f"已识别: {result.detection.label}。")

    def _ensure_scan(self):
        if self._scan is None:
            messagebox.showinfo(
                "提示", "请先分析一个游戏路径。", parent=self.root
            )
            return None
        return self._scan

    def _on_primary(self) -> None:
        if not self._busy and self._primary_action is not None:
            self._primary_action()

    def _on_secondary(self) -> None:
        if not self._busy and self._secondary_action is not None:
            self._secondary_action()

    def _update_game_card(self) -> None:
        scan = self._scan
        if scan is None:
            self.cover_canvas.itemconfigure(self.cover_title_item, text="等待选择游戏")
            self.cover_canvas.itemconfigure(self.cover_sub_item, text="从上面的路径开始")
            self.game_name_label.configure(text="还没有选择游戏")
            self.path_label.configure(text="从上面的路径开始")
            self.engine_icon.configure(text="?")
            self.engine_name_label.configure(text="等待分析")
            self.engine_variant_label.configure(text="")
            self.confidence_label.configure(text="--")
            self.confidence_bar.set(0)
            self.route_title_label.configure(text="等待识别")
            self.route_desc_label.configure(text="先选择一个游戏")
            self._set_tags([])
            self._primary_action = None
            self._secondary_action = None
            self.primary_button.configure(text="生成数据包")
            self.secondary_button.configure(text="单游戏 APK")
            return

        detection = scan.detection
        plan = scan.plan
        game_name = Path(scan.root).name or scan.root
        confidence_text = f"{round(detection.confidence * 100)}%"
        cover_name = game_name if len(game_name) <= 24 else game_name[:22] + "…"
        self.cover_canvas.itemconfigure(self.cover_title_item, text=cover_name)
        self.cover_canvas.itemconfigure(
            self.cover_sub_item,
            text=detection.label if len(detection.label) <= 26 else detection.label[:24] + "…",
        )
        self.game_name_label.configure(text=game_name)
        self.path_label.configure(text=scan.root)
        self.engine_icon.configure(text=(detection.label or "?")[:1].upper())
        self.engine_name_label.configure(text=detection.label)
        self.engine_variant_label.configure(text=detection.variant or "")
        self.confidence_label.configure(text=confidence_text)
        self.confidence_bar.set(max(0.0, min(1.0, detection.confidence)))

        tags = [detection.label]
        if detection.variant and detection.variant != detection.label:
            tags.append(detection.variant)
        tags.append("本地")
        self._set_tags(tags)

        self.route_title_label.configure(text=plan.title)
        self.route_desc_label.configure(text=plan.summary)

        if detection.engine == "renpy":
            self._primary_action = lambda: self.show_page("renpy")
            self._secondary_action = lambda: self.show_page("details")
            self.primary_button.configure(text="Ren'Py 构建")
            self.secondary_button.configure(text="分析详情")
        elif plan.can_stage:
            self._primary_action = self.stage
            self._secondary_action = (
                self.open_standalone
                if detection.engine == "nscripter"
                else lambda: self.show_page("details")
            )
            self.primary_button.configure(text="生成数据包")
            self.secondary_button.configure(
                text="单游戏 APK" if detection.engine == "nscripter" else "分析详情"
            )
        else:
            self._primary_action = lambda: self.show_page("details")
            self._secondary_action = lambda: self.show_page("catalog")
            self.primary_button.configure(text="分析详情")
            self.secondary_button.configure(text="运行时目录")

    def _set_tags(self, tags: list[str]) -> None:
        for index, label in enumerate(self.tag_labels):
            if index < len(tags):
                text = tags[index]
                label.configure(
                    text=text,
                    width=max(58, len(text) * 9 + 18),
                )
                label.pack(side="left", padx=(0, 6))
            else:
                label.pack_forget()

    def _refresh_buttons(self) -> None:
        busy = self._busy
        state = "normal" if not busy and self._primary_action is not None else "disabled"
        self.primary_button.configure(state=state)
        state = "normal" if not busy and self._secondary_action is not None else "disabled"
        self.secondary_button.configure(state=state)
        build_ok = False
        if not busy and self._scan is not None:
            backend = get_backend(self._scan.detection.engine)
            build_ok = (
                self._scan.detection.engine == "renpy"
                and backend is not None
                and backend.can_build
            )
        self.build_button.configure(state="normal" if build_ok else "disabled")

    # ------------------------------------------------------------------ details
    def _set_text(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("end", text)
        self.output.configure(state="disabled")

    def _append_text(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", text)
        self.output.configure(state="disabled")
        try:
            self.output.see("end")
        except Exception:
            pass

    def save_json(self) -> None:
        result = self._ensure_scan()
        if result is None:
            return
        destination = filedialog.asksaveasfilename(
            parent=self.root,
            title="保存分析结果",
            defaultextension=".json",
            initialfile="galport-plan.json",
            filetypes=[("JSON", "*.json")],
        )
        if not destination:
            return
        try:
            Path(destination).write_text(
                json.dumps(result.to_dict(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc), parent=self.root)
            return
        self.status_var.set(f"分析结果已保存: {destination}")

    def clear(self) -> None:
        if self._busy:
            return
        self.path_var.set("")
        self._scan = None
        self._set_text("")
        self._update_game_card()
        self._refresh_buttons()
        self.status_var.set("粘贴或拖入游戏路径，开始一次新的识别。")

    def _confirm_rights(self) -> bool:
        return messagebox.askyesno(
            "确认授权",
            "请确认你拥有这个游戏的移植/分发授权，并且只用于你本人有权使用的游戏。\n\n继续吗？",
            parent=self.root,
        )

    # -------------------------------------------------------------------- stage
    def stage(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if not result.plan.can_stage:
            messagebox.showinfo(
                "提示", "当前引擎暂不支持生成运行时数据包。", parent=self.root
            )
            return
        if not self._confirm_rights():
            return
        library = self._ensure_library()
        if library is None:
            return
        output = str(library)
        self._busy = True
        self._refresh_buttons()
        self.status_var.set("正在复制游戏数据到文件库，请稍候...")
        self.root.update_idletasks()
        threading.Thread(
            target=self._stage_worker,
            args=(self.path_var.get().strip(), output),
            daemon=True,
        ).start()

    def _stage_worker(self, source_path: str, output: str) -> None:
        try:
            resolved = resolve_input(source_path)
            detection = detect_game(resolved)
            plan = build_plan(resolved, detection)
            backend = get_backend(detection.engine)
            if backend is None or not backend.can_stage:
                raise GalPortError(
                    f"{detection.label} 目前没有运行时数据打包后端。"
                )
            context = BackendContext(resolved, detection, plan)
            result = backend.prepare(
                context,
                output,
                rights_ok=True,
                zip_output=False,
            )
        except Exception as exc:
            self.root.after(0, self._stage_failed, exc)
            return
        self.root.after(0, self._stage_done, result)

    def _stage_done(self, result) -> None:
        self._busy = False
        self._refresh_buttons()
        self._refresh_library()
        self.status_var.set(f"运行时数据包已存入文件库: {result.game_dir}")
        self._append_text("\n\n" + "=" * 56 + "\n" + format_stage(result))
        messagebox.showinfo(
            "完成",
            f"运行时数据包已存入文件库:\n{result.game_dir}\n\n"
            "可在顶部“文件库”页打开或取出。\n源游戏目录未被修改。",
            parent=self.root,
        )

    def _stage_failed(self, exc: Exception) -> None:
        self._busy = False
        self._refresh_buttons()
        self.status_var.set("生成失败")
        if isinstance(exc, GalPortError):
            messagebox.showerror("生成失败", str(exc), parent=self.root)
        else:
            messagebox.showerror(
                "生成失败", f"{type(exc).__name__}: {exc}", parent=self.root
            )

    # ---------------------------------------------------------------- standalone
    def open_standalone(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if result.detection.engine != "nscripter":
            messagebox.showinfo(
                "提示",
                "单游戏 APK 目前只支持 NScripter / OnscripterYuri。",
                parent=self.root,
            )
            return
        library = self._ensure_library()
        if library is None:
            return
        StandaloneDialogF(
            self.root,
            result,
            self.path_var.get().strip(),
            self._standalone_done,
            output_dir=str(library),
        )

    def _standalone_done(self, result) -> None:
        self._append_text(
            "\n\n" + "=" * 56 + "\n" + format_standalone(result)
        )
        self._refresh_library()
        self.status_var.set(f"单游戏 APK 已存入文件库: {result.apk_path}")
        messagebox.showinfo(
            "完成",
            f"单游戏 APK 已存入文件库:\n{result.apk_path}\n\n"
            f"包名: {result.package_name}\n源游戏目录未被修改。",
            parent=self.root,
        )

    # ------------------------------------------------------------------- build
    def build_renpy(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if result.detection.engine != "renpy":
            messagebox.showinfo(
                "提示", "当前游戏不是 Ren'Py 工程。", parent=self.root
            )
            return
        sdk = self.sdk_var.get().strip()
        if not sdk:
            messagebox.showinfo(
                "提示", "请先选择 Ren'Py SDK 根目录。", parent=self.root
            )
            return
        output = self.build_output_var.get().strip()
        if not output:
            library = self._ensure_library()
            if library is None:
                return
            output = str(library)
            self.build_output_var.set(output)
        if not self._confirm_rights():
            return
        self._busy = True
        self._refresh_buttons()
        self.status_var.set("正在运行 Ren'Py lint / 构建，请稍候...")
        self.root.update_idletasks()
        threading.Thread(
            target=self._build_worker,
            args=(
                self.path_var.get().strip(),
                sdk,
                output,
                self.bundle_var.get(),
                self.install_var.get(),
                self.launch_var.get(),
                self.dry_run_var.get(),
            ),
            daemon=True,
        ).start()

    def _build_worker(
        self,
        source_path: str,
        sdk: str,
        output: str,
        bundle: bool,
        install: bool,
        launch: bool,
        dry_run: bool,
    ) -> None:
        try:
            resolved = resolve_input(source_path)
            detection = detect_game(resolved)
            plan = build_plan(resolved, detection)
            backend = get_backend(detection.engine)
            if backend is None or not backend.can_build:
                raise GalPortError(
                    f"{detection.label} 目前没有 Android 构建后端。"
                )
            context = BackendContext(resolved, detection, plan)
            options = BuildOptions(
                output_dir=output,
                renpy_sdk=sdk,
                bundle=bundle,
                install=install,
                launch=launch,
                dry_run=dry_run,
                rights_ok=True,
            )
            result = backend.build(context, options)
        except Exception as exc:
            self.root.after(0, self._build_failed, exc)
            return
        self.root.after(0, self._build_done, result)

    def _build_done(self, result) -> None:
        self._busy = False
        self._refresh_buttons()
        self._refresh_library()
        self._append_text("\n\n" + "=" * 56 + "\n" + format_build(result))
        if result.success:
            self.status_var.set(
                "Ren'Py dry run 完成。" if result.dry_run else "Ren'Py 构建完成。"
            )
            messagebox.showinfo("构建完成", result.message, parent=self.root)
        else:
            self.status_var.set("Ren'Py 构建失败。")
            messagebox.showerror("构建失败", result.message, parent=self.root)

    def _build_failed(self, exc: Exception) -> None:
        self._busy = False
        self._refresh_buttons()
        self.status_var.set("Ren'Py 构建失败")
        if isinstance(exc, GalPortError):
            messagebox.showerror("构建失败", str(exc), parent=self.root)
        else:
            messagebox.showerror(
                "构建失败", f"{type(exc).__name__}: {exc}", parent=self.root
            )


class StandaloneDialogF(ctk.CTkToplevel):
    """CTk-styled dialog for the NScripter single-game APK builder."""

    def __init__(self, parent, scan, source_path, on_success, output_dir=None) -> None:
        super().__init__(parent)
        self.parent = parent
        self.scan = scan
        self.source_path = source_path
        self.on_success = on_success
        self._busy = False

        self.title("生成单游戏 APK")
        self.configure(fg_color="#f5f9ff")
        self.transient(parent)
        self.protocol("WM_DELETE_WINDOW", self.cancel)
        self.runtime_var = tk.StringVar(
            value=os.environ.get("GALPORT_ONSYURI_APK", "")
        )
        self.jdk_var = tk.StringVar(
            value=os.environ.get("GALPORT_JDK", os.environ.get("JAVA_HOME", ""))
        )
        self.android_var = tk.StringVar(
            value=os.environ.get(
                "GALPORT_ANDROID_SDK",
                os.environ.get("ANDROID_HOME", os.environ.get("ANDROID_SDK_ROOT", "")),
            )
        )
        self.apktool_var = tk.StringVar(
            value=os.environ.get("GALPORT_APKTOOL", "")
        )
        self.output_var = tk.StringVar(
            value=output_dir or str(Path.cwd() / "galport-standalone-out")
        )
        self.label_var = tk.StringVar(value=Path(scan.root).name)
        self.encoding_var = tk.StringVar(value="gbk")
        self.font_var = tk.StringVar()
        self.package_var = tk.StringVar()
        self.status_var = tk.StringVar(
            value="需要 JDK、Android build-tools、apktool 和 OnscripterYuri APK。"
        )

        self._build_ui()
        self._center()
        self.grab_set()
        self.after(20, self.lift)
        self.after(20, self.focus_force)

    def _center(self) -> None:
        self.update_idletasks()
        width, height = 740, 640
        parent = self.parent
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = max(0, px + (pw - width) // 2)
        y = max(0, py + (ph - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _build_ui(self) -> None:
        header = ctk.CTkFrame(
            self, height=92, fg_color="#eaf5ff", corner_radius=0
        )
        header.pack(fill="x")
        header.pack_propagate(False)
        ctk.CTkLabel(
            header,
            text="生成单游戏 APK",
            font=("Microsoft YaHei UI", 19, "bold"),
            text_color="#1d2e44",
            anchor="w",
        ).pack(anchor="w", padx=24, pady=(17, 0))
        ctk.CTkLabel(
            header,
            text="以 OnscripterYuri 为引擎，把游戏数据放进 APK。首次启动会自动解压到应用目录。",
            font=("Microsoft YaHei UI", 10),
            text_color="#6e8399",
            anchor="w",
        ).pack(anchor="w", padx=24, pady=(4, 0))

        card = ctk.CTkFrame(
            self,
            fg_color="#ffffff",
            corner_radius=16,
            border_width=1,
            border_color="#e8f1fa",
        )
        card.pack(fill="both", expand=True, padx=22, pady=(15, 10))
        form = ctk.CTkFrame(card, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=18, pady=14)

        self._path_row(
            form, "运行时 APK", self.runtime_var, "file", [("APK", "*.apk")]
        )
        self._path_row(form, "JDK 目录", self.jdk_var, "dir")
        self._path_row(form, "Android SDK", self.android_var, "dir")
        self._path_row(
            form, "apktool.jar", self.apktool_var, "file", [("JAR", "*.jar")]
        )
        self._path_row(form, "输出目录", self.output_var, "dir")
        self._entry_row(form, "应用名", self.label_var)

        encoding_row = ctk.CTkFrame(form, fg_color="transparent")
        encoding_row.pack(fill="x", pady=4)
        ctk.CTkLabel(
            encoding_row,
            text="脚本编码",
            width=118,
            anchor="w",
            font=("Microsoft YaHei UI", 11),
            text_color="#42566d",
        ).pack(side="left")
        ctk.CTkOptionMenu(
            encoding_row,
            variable=self.encoding_var,
            values=["gbk", "sjis", "utf8"],
            width=120,
            height=32,
            corner_radius=8,
            fg_color="#f4faff",
            button_color="#dcebfa",
            button_hover_color="#c8dff5",
            text_color="#3d6fa8",
            dropdown_fg_color="#ffffff",
            dropdown_text_color="#42566d",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left")

        self._path_row(
            form,
            "字体（可选）",
            self.font_var,
            "file",
            [("字体", "*.ttf *.otf *.ttc")],
        )
        self._entry_row(form, "包名（可选）", self.package_var)

        ctk.CTkLabel(
            form,
            text="旧式 GBK 字体在 Android 上可能显示为方框。可在字体栏指定 Unicode 中文字体（如 simkai.ttf 或 Noto Sans SC）。",
            font=("Microsoft YaHei UI", 9),
            text_color="#9a6700",
            anchor="w",
            justify="left",
            wraplength=650,
        ).pack(anchor="w", pady=(8, 0))

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(fill="x", padx=22, pady=(0, 12))
        self.generate_button = ctk.CTkButton(
            buttons,
            text="生成 APK",
            width=110,
            height=36,
            corner_radius=9,
            fg_color="#0072e8",
            hover_color="#005fc1",
            text_color="#ffffff",
            font=("Microsoft YaHei UI", 11, "bold"),
            command=self.generate,
        )
        self.generate_button.pack(side="left")
        ctk.CTkButton(
            buttons,
            text="取消",
            width=74,
            height=36,
            corner_radius=9,
            fg_color="#ffffff",
            hover_color="#eaf5ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 10),
            command=self.cancel,
        ).pack(side="left", padx=(8, 0))
        ctk.CTkLabel(
            buttons,
            textvariable=self.status_var,
            font=("Microsoft YaHei UI", 9),
            text_color="#8a9caf",
            anchor="e",
        ).pack(side="right", padx=(12, 0))

    def _path_row(self, form, label, variable, kind, filetypes=None) -> None:
        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(
            row,
            text=label,
            width=118,
            anchor="w",
            font=("Microsoft YaHei UI", 11),
            text_color="#42566d",
        ).pack(side="left")
        ctk.CTkEntry(
            row,
            textvariable=variable,
            height=32,
            corner_radius=8,
            border_width=1,
            border_color="#d9e8f8",
            fg_color="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            row,
            text="浏览…",
            width=64,
            height=30,
            corner_radius=8,
            fg_color="#f4faff",
            hover_color="#e4f2ff",
            text_color="#3d6fa8",
            border_width=1,
            border_color="#d9e8f8",
            font=("Microsoft YaHei UI", 9),
            command=lambda v=variable, k=kind, t=filetypes: self._choose(v, k, t),
        ).pack(side="left")

    def _entry_row(self, form, label, variable) -> None:
        row = ctk.CTkFrame(form, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(
            row,
            text=label,
            width=118,
            anchor="w",
            font=("Microsoft YaHei UI", 11),
            text_color="#42566d",
        ).pack(side="left")
        ctk.CTkEntry(
            row,
            textvariable=variable,
            height=32,
            corner_radius=8,
            border_width=1,
            border_color="#d9e8f8",
            fg_color="#ffffff",
            font=("Microsoft YaHei UI", 10),
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

    def _choose(self, variable, kind, filetypes) -> None:
        if kind == "dir":
            selected = filedialog.askdirectory(parent=self)
        else:
            selected = filedialog.askopenfilename(
                parent=self,
                filetypes=filetypes or [("所有文件", "*.*")],
            )
        if selected:
            variable.set(selected)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.generate_button.configure(state="disabled" if busy else "normal")
        self.status_var.set(
            "正在生成 APK，可能需要几分钟…" if busy else self.status_var.get()
        )

    def generate(self) -> None:
        if self._busy:
            return
        required = {
            "运行时 APK": self.runtime_var.get().strip(),
            "JDK 目录": self.jdk_var.get().strip(),
            "Android SDK": self.android_var.get().strip(),
            "apktool.jar": self.apktool_var.get().strip(),
            "输出目录": self.output_var.get().strip(),
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            messagebox.showinfo(
                "缺少参数", "请填写: " + "、".join(missing), parent=self
            )
            return
        if not messagebox.askyesno(
            "确认授权",
            "请确认你拥有这个游戏的移植/分发授权，并且只用于你本人有权使用的游戏。\n\n继续生成吗？",
            parent=self,
        ):
            return
        options = {
            "runtime_apk": required["运行时 APK"],
            "jdk": required["JDK 目录"],
            "android_sdk": required["Android SDK"],
            "apktool": required["apktool.jar"],
            "output": required["输出目录"],
            "label": self.label_var.get().strip(),
            "encoding": self.encoding_var.get(),
            "font": self.font_var.get().strip(),
            "package": self.package_var.get().strip(),
        }
        self._set_busy(True)
        threading.Thread(target=self._worker, args=(options,), daemon=True).start()

    def _worker(self, options: dict) -> None:
        try:
            tools = discover_toolchain(
                jdk=options["jdk"],
                android_sdk=options["android_sdk"],
                apktool=options["apktool"],
            )
            resolved = resolve_input(self.source_path)
            result = build_standalone_nscripter(
                resolved,
                self.scan.detection,
                self.scan.plan,
                tools,
                options["runtime_apk"],
                options["output"],
                label=options["label"] or None,
                encoding=options["encoding"],
                package_name=options["package"] or None,
                font_path=options["font"] or None,
                rights_ok=True,
            )
        except Exception as exc:
            self.after(0, self._failed, exc)
            return
        self.after(0, self._succeeded, result)

    def _succeeded(self, result) -> None:
        self._busy = False
        self.destroy()
        self.on_success(result)

    def _failed(self, exc: Exception) -> None:
        self._busy = False
        self.generate_button.configure(state="normal")
        if isinstance(exc, GalPortError):
            messagebox.showerror("生成失败", str(exc), parent=self)
        else:
            messagebox.showerror(
                "生成失败", f"{type(exc).__name__}: {exc}", parent=self
            )

    def cancel(self) -> None:
        if self._busy:
            messagebox.showinfo(
                "提示", "正在生成 APK，请等待完成。", parent=self
            )
            return
        self.destroy()


def launch_gui() -> None:
    ctk.set_appearance_mode("light")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk()
    GalPortFApp(root)
    root.mainloop()
