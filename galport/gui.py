"""Tkinter front-end for GalPort; drag-and-drop is optional."""

from __future__ import annotations

import json
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from . import __version__
from .backends import BackendContext, get_backend
from .detector import detect_game
from .errors import GalPortError
from .formatting import format_build, format_scan, format_stage, format_standalone
from .models import BuildOptions
from .planner import build_plan
from .runtime_catalog import catalog_text
from .service import scan_game
from .shortcut import normalize_input_text, resolve_input
from .standalone import build_standalone_nscripter
from .toolchain import discover_toolchain

try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
except ImportError:  # drag-and-drop is optional for source installs
    DND_FILES = None
    TkinterDnD = None


class GalPortApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"GalPort {__version__} - PC Galgame 安卓路线助手")
        self.root.geometry("1160x900")
        self.root.minsize(900, 680)

        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass

        self.path_var = tk.StringVar()
        self.status_var = tk.StringVar(
            value="粘贴或拖入游戏路径，也可以选择游戏目录、exe 或 .lnk 快捷方式。"
        )
        self.sdk_var = tk.StringVar(value=os.environ.get("GALPORT_RENPY_SDK", ""))
        self.build_output_var = tk.StringVar(
            value=str(Path.cwd() / "galport-build-out")
        )
        self.bundle_var = tk.BooleanVar(value=False)
        self.install_var = tk.BooleanVar(value=False)
        self.launch_var = tk.BooleanVar(value=False)
        self.dry_run_var = tk.BooleanVar(value=False)
        self.zip_var = tk.BooleanVar(value=False)

        self._scan = None
        self._busy = False

        self._build_ui()
        self._build_menu()
        self._register_drop()

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        tools = tk.Menu(menubar, tearoff=0)
        tools.add_command(label="运行时目录", command=self.show_catalog)
        tools.add_separator()
        tools.add_command(label="退出", command=self.root.destroy)
        menubar.add_cascade(label="工具", menu=tools)
        self.root.config(menu=menubar)

    def show_catalog(self) -> None:
        self._append_text("\n\n" + catalog_text())

    def _register_drop(self) -> None:
        if DND_FILES is None:
            return
        try:
            self.root.drop_target_register(DND_FILES)
            self.root.dnd_bind("<<Drop>>", self._on_drop)
        except (AttributeError, tk.TclError):
            pass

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

    def paste_path(self) -> None:
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            messagebox.showinfo("剪贴板为空", "请先从资源管理器复制游戏目录、exe 或 .lnk 路径。")
            return
        value = normalize_input_text(text)
        if not value:
            messagebox.showinfo("剪贴板为空", "剪贴板里没有可用的路径。")
            return
        self.path_var.set(value)
        self.analyze()

    def _build_ui(self) -> None:
        header = ttk.Frame(self.root, padding=(14, 12, 14, 6))
        header.pack(fill="x")
        ttk.Label(
            header,
            text="GalPort",
            font=("Microsoft YaHei UI", 20, "bold"),
        ).pack(side="left")
        ttk.Label(
            header,
            text=f"  v{__version__}  ·  引擎识别 + Android 路线 + 构建",
            foreground="#555555",
        ).pack(side="left", padx=(6, 0), pady=(10, 0))

        notice = ttk.Label(
            self.root,
            text="仅处理你有版权或已获移植授权的游戏；不要公开分发未授权游戏数据。",
            foreground="#8a4b00",
            padding=(14, 0, 14, 8),
        )
        notice.pack(fill="x")

        body = ttk.Frame(self.root, padding=(14, 0, 14, 10))
        body.pack(fill="both", expand=True)

        input_frame = ttk.LabelFrame(
            body,
            text="游戏输入（可粘贴路径；安装拖拽支持后也可直接拖入文件/文件夹）",
            padding=10,
        )
        input_frame.pack(fill="x")
        entry = ttk.Entry(input_frame, textvariable=self.path_var)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry.bind("<Return>", lambda _event: self.analyze())
        ttk.Button(input_frame, text="粘贴地址", command=self.paste_path).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(input_frame, text="选择文件夹", command=self.choose_folder).pack(side="left")
        ttk.Button(input_frame, text="选择 exe / .lnk", command=self.choose_file).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(input_frame, text="分析", command=self.analyze).pack(side="left", padx=(6, 0))

        action_frame = ttk.Frame(body, padding=(0, 8, 0, 6))
        action_frame.pack(fill="x")
        self.stage_button = ttk.Button(
            action_frame,
            text="生成运行时数据包",
            command=self.stage,
            state="disabled",
        )
        self.stage_button.pack(side="left")
        self.standalone_button = ttk.Button(
            action_frame,
            text="单游戏 APK…",
            command=self.open_standalone,
            state="disabled",
        )
        self.standalone_button.pack(side="left", padx=(6, 0))
        ttk.Checkbutton(
            action_frame,
            text="同时生成 ZIP",
            variable=self.zip_var,
        ).pack(side="left", padx=(8, 0))
        ttk.Button(action_frame, text="保存分析 JSON", command=self.save_json).pack(
            side="left", padx=(8, 0)
        )
        ttk.Button(action_frame, text="清空", command=self.clear).pack(side="left", padx=(6, 0))

        build_frame = ttk.LabelFrame(
            body,
            text="Ren'Py Android 构建（需 SDK / RAPT / 项目已 Configure）",
            padding=8,
        )
        build_frame.pack(fill="x", pady=(0, 6))

        sdk_row = ttk.Frame(build_frame)
        sdk_row.pack(fill="x", pady=(0, 5))
        ttk.Label(sdk_row, text="SDK 目录", width=10).pack(side="left")
        sdk_entry = ttk.Entry(sdk_row, textvariable=self.sdk_var)
        sdk_entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        sdk_entry.bind("<Return>", lambda _event: self.build_renpy())
        ttk.Button(sdk_row, text="选择 SDK", command=self.choose_sdk).pack(side="left")

        out_row = ttk.Frame(build_frame)
        out_row.pack(fill="x", pady=(0, 5))
        ttk.Label(out_row, text="输出目录", width=10).pack(side="left")
        ttk.Entry(out_row, textvariable=self.build_output_var).pack(
            side="left", fill="x", expand=True, padx=(0, 6)
        )
        ttk.Button(out_row, text="选择输出", command=self.choose_build_output).pack(side="left")

        options_row = ttk.Frame(build_frame)
        options_row.pack(fill="x")
        ttk.Checkbutton(options_row, text="AAB", variable=self.bundle_var).pack(side="left")
        ttk.Checkbutton(options_row, text="构建后安装", variable=self.install_var).pack(
            side="left", padx=(10, 0)
        )
        ttk.Checkbutton(options_row, text="启动", variable=self.launch_var).pack(
            side="left", padx=(10, 0)
        )
        ttk.Checkbutton(options_row, text="Dry run", variable=self.dry_run_var).pack(
            side="left", padx=(10, 0)
        )
        self.build_button = ttk.Button(
            options_row,
            text="开始构建 Ren'Py",
            command=self.build_renpy,
            state="disabled",
        )
        self.build_button.pack(side="right")

        self.output = ScrolledText(
            body,
            wrap="word",
            font=("Microsoft YaHei UI", 10),
            state="disabled",
            borderwidth=1,
            relief="solid",
        )
        self.output.pack(fill="both", expand=True)

        footer = ttk.Frame(self.root, padding=(14, 0, 14, 10))
        footer.pack(fill="x")
        ttk.Label(footer, textvariable=self.status_var, foreground="#333333").pack(
            side="left", fill="x", expand=True
        )
        ttk.Label(
            footer,
            text="不绕过 DRM · 不下载游戏 · 不上传文件",
            foreground="#666666",
        ).pack(side="right")

    def _set_text(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.configure(state="disabled")

    def _append_text(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", text)
        self.output.configure(state="disabled")
        self.output.see("end")

    def _refresh_buttons(self) -> None:
        stage_state = "normal"
        build_state = "normal"
        standalone_state = "normal"
        if self._busy or self._scan is None:
            stage_state = "disabled"
            build_state = "disabled"
            standalone_state = "disabled"
        else:
            if not self._scan.plan.can_stage:
                stage_state = "disabled"
            if self._scan.detection.engine != "nscripter":
                standalone_state = "disabled"
            backend = get_backend(self._scan.detection.engine)
            if (
                self._scan.detection.engine != "renpy"
                or backend is None
                or not backend.can_build
            ):
                build_state = "disabled"
        self.stage_button.configure(state=stage_state)
        self.build_button.configure(state=build_state)
        self.standalone_button.configure(state=standalone_state)

    def choose_folder(self) -> None:
        directory = filedialog.askdirectory(title="选择游戏目录")
        if directory:
            self.path_var.set(directory)

    def choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="选择 exe 或快捷方式",
            filetypes=[
                ("快捷方式或程序", "*.lnk *.exe"),
                ("所有文件", "*.*"),
            ],
        )
        if path:
            self.path_var.set(path)

    def choose_sdk(self) -> None:
        directory = filedialog.askdirectory(title="选择 Ren'Py SDK 根目录")
        if directory:
            self.sdk_var.set(directory)

    def choose_build_output(self) -> None:
        directory = filedialog.askdirectory(title="选择构建输出目录")
        if directory:
            self.build_output_var.set(directory)

    def analyze(self) -> None:
        if self._busy:
            return
        path = self.path_var.get().strip()
        if not path:
            messagebox.showinfo("提示", "请先选择游戏目录、exe 或快捷方式。")
            return
        self.status_var.set("正在识别引擎...")
        self.root.update_idletasks()
        try:
            result = scan_game(path)
        except GalPortError as exc:
            self._scan = None
            self._refresh_buttons()
            self._set_text("")
            self.status_var.set("分析失败")
            messagebox.showerror("分析失败", str(exc))
            return
        except Exception as exc:  # keep the GUI usable
            self._scan = None
            self._refresh_buttons()
            self._set_text("")
            self.status_var.set("分析失败")
            messagebox.showerror("分析失败", f"{type(exc).__name__}: {exc}")
            return

        self._scan = result
        self._set_text(format_scan(result))
        self._refresh_buttons()
        if result.detection.engine == "renpy":
            self.status_var.set(
                f"已识别: {result.detection.label}；可在下方填写 SDK 并构建 APK/AAB。"
            )
        elif result.plan.can_stage:
            self.status_var.set(
                f"已识别: {result.detection.label}；可以生成安卓数据目录。"
            )
        else:
            self.status_var.set(f"已识别: {result.detection.label}。")

    def _ensure_scan(self):
        if self._scan is None:
            messagebox.showinfo("提示", "请先分析一个游戏。")
            return None
        return self._scan

    def save_json(self) -> None:
        result = self._ensure_scan()
        if result is None:
            return
        destination = filedialog.asksaveasfilename(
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
            messagebox.showerror("保存失败", str(exc))
            return
        self.status_var.set(f"分析结果已保存: {destination}")

    def clear(self) -> None:
        if self._busy:
            return
        self.path_var.set("")
        self._scan = None
        self._refresh_buttons()
        self._set_text("")
        self.status_var.set("选择一个游戏目录、exe 或 .lnk 快捷方式。")

    def _confirm_rights(self) -> bool:
        return messagebox.askyesno(
            "确认授权",
            "请确认你拥有这个游戏的移植/分发授权，并且只用于你本人有权使用的游戏。\n\n继续吗？",
        )

    def stage(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if not result.plan.can_stage:
            messagebox.showinfo("提示", "当前引擎暂不支持生成安卓数据包。")
            return
        if not self._confirm_rights():
            return
        output = filedialog.askdirectory(title="选择输出根目录")
        if not output:
            return
        self._busy = True
        self._refresh_buttons()
        self.status_var.set("正在复制游戏数据，请稍候...")
        self.root.update_idletasks()
        thread = threading.Thread(
            target=self._stage_worker,
            args=(
                self.path_var.get().strip(),
                output,
                self.zip_var.get(),
            ),
            daemon=True,
        )
        thread.start()

    def _stage_worker(self, source_path: str, output: str, zip_output: bool) -> None:
        try:
            resolved = resolve_input(source_path)
            detection = detect_game(resolved)
            plan = build_plan(resolved, detection)
            backend = get_backend(detection.engine)
            if backend is None or not backend.can_stage:
                raise GalPortError(
                    f"{detection.label} 目前没有运行时数据打包后端。"
                )
            context = BackendContext(
                resolved=resolved,
                detection=detection,
                plan=plan,
            )
            result = backend.prepare(
                context,
                output,
                rights_ok=True,
                zip_output=zip_output,
            )
        except Exception as exc:
            self.root.after(0, self._stage_failed, exc)
            return
        self.root.after(0, self._stage_done, result)

    def _stage_done(self, result) -> None:
        self._busy = False
        self._refresh_buttons()
        self.status_var.set(f"安卓数据目录已生成: {result.game_dir}")
        self._append_text("\n\n" + "=" * 56 + "\n" + format_stage(result))
        messagebox.showinfo("完成", f"安卓数据目录已生成:\n{result.game_dir}")

    def _stage_failed(self, exc: Exception) -> None:
        self._busy = False
        self._refresh_buttons()
        self.status_var.set("生成失败")
        if isinstance(exc, GalPortError):
            messagebox.showerror("生成失败", str(exc))
        else:
            messagebox.showerror("生成失败", f"{type(exc).__name__}: {exc}")

    def open_standalone(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if result.detection.engine != "nscripter":
            messagebox.showinfo(
                "提示", "单游戏 APK 目前只支持 NScripter / OnscripterYuri。"
            )
            return
        StandaloneDialog(
            self.root,
            result,
            self.path_var.get().strip(),
            self._standalone_done,
        )

    def _standalone_done(self, result) -> None:
        self._append_text("\n\n" + "=" * 56 + "\n" + format_standalone(result))
        self.status_var.set(f"单游戏 APK 已生成: {result.apk_path}")
        messagebox.showinfo(
            "完成",
            f"单游戏 APK 已生成:\n{result.apk_path}\n\n包名: {result.package_name}",
        )

    def build_renpy(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if result.detection.engine != "renpy":
            messagebox.showinfo("提示", "当前游戏不是 Ren'Py 工程。")
            return
        sdk = self.sdk_var.get().strip()
        if not sdk:
            messagebox.showinfo("提示", "请先选择 Ren'Py SDK 根目录。")
            return
        output = self.build_output_var.get().strip()
        if not output:
            output = str(Path.cwd() / "galport-build-out")
            self.build_output_var.set(output)
        if not self._confirm_rights():
            return
        self._busy = True
        self._refresh_buttons()
        self.status_var.set("正在运行 Ren'Py lint / 构建，请稍候...")
        self.root.update_idletasks()
        thread = threading.Thread(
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
        )
        thread.start()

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
                raise GalPortError(f"{detection.label} 目前没有 Android 构建后端。")
            context = BackendContext(
                resolved=resolved,
                detection=detection,
                plan=plan,
            )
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
        self._append_text("\n\n" + "=" * 56 + "\n" + format_build(result))
        if result.success:
            self.status_var.set(
                "Ren'Py dry run 完成。" if result.dry_run else "Ren'Py 构建完成。"
            )
            messagebox.showinfo("构建完成", result.message)
        else:
            self.status_var.set("Ren'Py 构建失败。")
            messagebox.showerror("构建失败", result.message)

    def _build_failed(self, exc: Exception) -> None:
        self._busy = False
        self._refresh_buttons()
        self.status_var.set("Ren'Py 构建失败")
        if isinstance(exc, GalPortError):
            messagebox.showerror("构建失败", str(exc))
        else:
            messagebox.showerror("构建失败", f"{type(exc).__name__}: {exc}")


class StandaloneDialog(tk.Toplevel):
    """Modal dialog for packaging a single-game NScripter APK."""

    def __init__(self, parent, scan, source_path, on_success) -> None:
        super().__init__(parent)
        self.parent = parent
        self.scan = scan
        self.source_path = source_path
        self.on_success = on_success
        self._busy = False

        self.title("生成单游戏 APK（OnscripterYuri）")
        self.transient(parent)
        self.geometry("820x560")
        self.minsize(720, 500)
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self.runtime_var = tk.StringVar(value=os.environ.get("GALPORT_ONSYURI_APK", ""))
        self.jdk_var = tk.StringVar(
            value=os.environ.get("GALPORT_JDK", os.environ.get("JAVA_HOME", ""))
        )
        self.android_var = tk.StringVar(
            value=os.environ.get(
                "GALPORT_ANDROID_SDK",
                os.environ.get("ANDROID_HOME", os.environ.get("ANDROID_SDK_ROOT", "")),
            )
        )
        self.apktool_var = tk.StringVar(value=os.environ.get("GALPORT_APKTOOL", ""))
        self.output_var = tk.StringVar(
            value=str(Path.cwd() / "galport-standalone-out")
        )
        self.label_var = tk.StringVar(value=Path(scan.root).name)
        self.encoding_var = tk.StringVar(value="gbk")
        self.font_var = tk.StringVar()
        self.package_var = tk.StringVar()
        self.status_var = tk.StringVar(
            value="需要 JDK、Android build-tools（apksigner/zipalign）、apktool 和 OnscripterYuri APK。"
        )

        self._build_ui()
        self.grab_set()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        ttk.Label(
            frame,
            text="工具路径",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self._path_row(frame, 1, "运行时 APK", self.runtime_var, "file", [("APK", "*.apk")])
        self._path_row(frame, 2, "JDK 目录", self.jdk_var, "dir")
        self._path_row(frame, 3, "Android SDK", self.android_var, "dir")
        self._path_row(frame, 4, "apktool.jar", self.apktool_var, "file", [("JAR", "*.jar")])

        ttk.Label(
            frame,
            text="输出与文本",
            font=("Microsoft YaHei UI", 11, "bold"),
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(12, 6))
        self._path_row(frame, 6, "输出目录", self.output_var, "dir")
        self._entry_row(frame, 7, "应用名", self.label_var)
        ttk.Label(frame, text="脚本编码").grid(row=8, column=0, sticky="w", pady=3)
        ttk.Combobox(
            frame,
            textvariable=self.encoding_var,
            values=("gbk", "sjis", "utf8"),
            state="readonly",
            width=18,
        ).grid(row=8, column=1, sticky="w", pady=3)
        self._path_row(
            frame,
            9,
            "字体（可选）",
            self.font_var,
            "file",
            [("字体", "*.ttf *.otf *.ttc")],
        )
        self._entry_row(frame, 10, "包名（可选）", self.package_var)

        ttk.Label(
            frame,
            text=(
                "旧式 GBK 字体在 Android 上可能显示为方框；可在字体栏指定 Unicode "
                "中文字体（如 simkai.ttf 或 Noto Sans SC）。"
            ),
            foreground="#8a4b00",
            wraplength=760,
        ).grid(row=11, column=0, columnspan=3, sticky="w", pady=(6, 0))

        buttons = ttk.Frame(frame)
        buttons.grid(row=12, column=0, columnspan=3, sticky="ew", pady=(14, 0))
        self.generate_button = ttk.Button(buttons, text="生成 APK", command=self.generate)
        self.generate_button.pack(side="left")
        ttk.Button(buttons, text="取消", command=self.cancel).pack(side="left", padx=(8, 0))
        ttk.Label(frame, textvariable=self.status_var, foreground="#555555").grid(
            row=13, column=0, columnspan=3, sticky="w", pady=(10, 0)
        )

    def _path_row(self, frame, row, label, variable, kind, filetypes=None) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=variable).grid(
            row=row, column=1, sticky="ew", pady=3, padx=(6, 6)
        )
        ttk.Button(
            frame,
            text="浏览",
            command=lambda v=variable, k=kind, t=filetypes: self._choose(v, k, t),
        ).grid(row=row, column=2, sticky="w", pady=3)

    def _entry_row(self, frame, row, label, variable) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=variable).grid(
            row=row, column=1, sticky="ew", pady=3, padx=(6, 6)
        )

    def _choose(self, variable, kind, filetypes=None) -> None:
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
        self.status_var.set("正在生成 APK，可能需要几分钟…" if busy else self.status_var.get())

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
            messagebox.showinfo("缺少参数", "请填写: " + "、".join(missing))
            return
        if not messagebox.askyesno(
            "确认授权",
            "请确认你拥有这个游戏的移植/分发授权，并且只用于你本人有权使用的游戏。\n\n继续生成吗？",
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
            messagebox.showerror("生成失败", f"{type(exc).__name__}: {exc}", parent=self)

    def cancel(self) -> None:
        if self._busy:
            messagebox.showinfo("提示", "正在生成 APK，请等待完成。", parent=self)
            return
        self.destroy()


def launch_gui() -> None:
    root = TkinterDnD.Tk() if TkinterDnD is not None else tk.Tk()
    GalPortApp(root)
    root.mainloop()
