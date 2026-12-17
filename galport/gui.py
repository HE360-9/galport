"""Small Tkinter front-end for GalPort (standard library only)."""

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
from .formatting import format_build, format_scan, format_stage
from .models import BuildOptions
from .planner import build_plan
from .service import scan_game
from .shortcut import resolve_input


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
        self.status_var = tk.StringVar(value="选择一个游戏目录、exe 或 .lnk 快捷方式。")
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

        input_frame = ttk.LabelFrame(body, text="游戏输入", padding=10)
        input_frame.pack(fill="x")
        entry = ttk.Entry(input_frame, textvariable=self.path_var)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        entry.bind("<Return>", lambda _event: self.analyze())
        ttk.Button(input_frame, text="选择文件夹", command=self.choose_folder).pack(side="left")
        ttk.Button(input_frame, text="选择 exe / .lnk", command=self.choose_file).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(input_frame, text="分析", command=self.analyze).pack(side="left", padx=(6, 0))

        action_frame = ttk.Frame(body, padding=(0, 8, 0, 6))
        action_frame.pack(fill="x")
        self.stage_button = ttk.Button(
            action_frame,
            text="生成安卓数据包",
            command=self.stage,
            state="disabled",
        )
        self.stage_button.pack(side="left")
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
        if self._busy or self._scan is None:
            stage_state = "disabled"
            build_state = "disabled"
        else:
            if not self._scan.plan.can_stage:
                stage_state = "disabled"
            backend = get_backend(self._scan.detection.engine)
            if (
                self._scan.detection.engine != "renpy"
                or backend is None
                or not backend.can_build
            ):
                build_state = "disabled"
        self.stage_button.configure(state=stage_state)
        self.build_button.configure(state=build_state)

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


def launch_gui() -> None:
    root = tk.Tk()
    GalPortApp(root)
    root.mainloop()
