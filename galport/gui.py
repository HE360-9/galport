"""Small Tkinter front-end for GalPort (standard library only)."""

from __future__ import annotations

import json
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from . import __version__
from .backends import BackendContext, get_backend
from .detector import detect_game
from .errors import GalPortError
from .formatting import format_scan, format_stage
from .planner import build_plan
from .service import scan_game
from .shortcut import resolve_input


class GalPortApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"GalPort {__version__} - PC Galgame 安卓路线助手")
        self.root.geometry("1080x780")
        self.root.minsize(820, 600)

        try:
            ttk.Style().theme_use("vista")
        except tk.TclError:
            pass

        self.path_var = tk.StringVar()
        self.status_var = tk.StringVar(value="选择一个游戏目录、exe 或 .lnk 快捷方式。")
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
            text=f"  v{__version__}  ·  引擎识别 + Android 路线",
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
        ttk.Button(action_frame, text="保存分析 JSON", command=self.save_json).pack(
            side="left", padx=(6, 0)
        )
        ttk.Button(action_frame, text="清空", command=self.clear).pack(side="left", padx=(6, 0))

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
            self.stage_button.configure(state="disabled")
            self._set_text("")
            self.status_var.set("分析失败")
            messagebox.showerror("分析失败", str(exc))
            return
        except Exception as exc:  # keep the GUI usable
            self._scan = None
            self.stage_button.configure(state="disabled")
            self._set_text("")
            self.status_var.set("分析失败")
            messagebox.showerror("分析失败", f"{type(exc).__name__}: {exc}")
            return

        self._scan = result
        self._set_text(format_scan(result))
        if result.plan.can_stage:
            self.stage_button.configure(state="normal")
            self.status_var.set(
                f"已识别: {result.detection.label}；可以生成安卓数据目录。"
            )
        else:
            self.stage_button.configure(state="disabled")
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
        self.stage_button.configure(state="disabled")
        self._set_text("")
        self.status_var.set("选择一个游戏目录、exe 或 .lnk 快捷方式。")

    def stage(self) -> None:
        result = self._ensure_scan()
        if result is None or self._busy:
            return
        if not result.plan.can_stage:
            messagebox.showinfo("提示", "当前引擎暂不支持生成安卓数据包。")
            return
        if not messagebox.askyesno(
            "确认授权",
            "请确认你拥有这个游戏的移植/分发授权，并且只用于你本人有权使用的游戏。\n\n继续生成吗？",
        ):
            return
        output = filedialog.askdirectory(title="选择输出根目录")
        if not output:
            return
        self._busy = True
        self.stage_button.configure(state="disabled")
        self.status_var.set("正在复制游戏数据，请稍候...")
        self.root.update_idletasks()
        source_path = self.path_var.get().strip()
        thread = threading.Thread(
            target=self._stage_worker,
            args=(source_path, output),
            daemon=True,
        )
        thread.start()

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
            context = BackendContext(
                resolved=resolved,
                detection=detection,
                plan=plan,
            )
            result = backend.prepare(context, output, rights_ok=True)
        except Exception as exc:
            self.root.after(0, self._stage_failed, exc)
            return
        self.root.after(0, self._stage_done, result)

    def _stage_done(self, result) -> None:
        self._busy = False
        self.stage_button.configure(state="normal")
        self.status_var.set(f"安卓数据目录已生成: {result.game_dir}")
        self._append_text("\n\n" + "=" * 56 + "\n" + format_stage(result))
        messagebox.showinfo("完成", f"安卓数据目录已生成:\n{result.game_dir}")

    def _stage_failed(self, exc: Exception) -> None:
        self._busy = False
        self.stage_button.configure(state="normal")
        self.status_var.set("生成失败")
        if isinstance(exc, GalPortError):
            messagebox.showerror("生成失败", str(exc))
        else:
            messagebox.showerror("生成失败", f"{type(exc).__name__}: {exc}")


def launch_gui() -> None:
    root = tk.Tk()
    GalPortApp(root)
    root.mainloop()
