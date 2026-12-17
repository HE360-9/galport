"""Stage NScripter game data for an Android ONScripter runtime."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

from . import __version__
from .detector import FONT_SUFFIXES
from .errors import StagingError
from .models import DetectionResult, PortPlan, StageResult
from .runtime_catalog import TYRANOR_ENGINES, tyranor_hint
from .shortcut import ResolvedInput


_EXCLUDED_DIR_HINTS = (
    "备份",
    "backup",
    "全cg",
    "screenshot",
    "截图",
    "save",
    "log",
    "cache",
    "temp",
    "tmp",
    "__pycache__",
    ".git",
)

_EXCLUDED_FILE_SUFFIXES = {
    ".exe",
    ".dll",
    ".lnk",
    ".pdb",
    ".ilk",
    ".obj",
    ".lib",
    ".log",
    ".sav",
    ".bat",
    ".cmd",
    ".ps1",
    ".msi",
    ".cab",
}

_EXCLUDED_FILE_NAMES = {
    "envdata",
    "gloval.sav",
    "nscrflog.dat",
    "pref.json",
    "thumbs.db",
    "desktop.ini",
}

_SAVE_FILE_RE = re.compile(r"^save\d*\.(?:dat|sav)$", re.IGNORECASE)


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def _is_excluded_dir(name: str) -> bool:
    lower = name.lower()
    return any(hint in lower for hint in _EXCLUDED_DIR_HINTS)


def _is_excluded_file(
    path: Path,
    *,
    top_level: bool,
    preserve_windows_files: bool = False,
    keep_top_level_txt: bool = False,
) -> bool:
    lower = path.name.lower()
    if lower in _EXCLUDED_FILE_NAMES:
        return True
    suffix = path.suffix.lower()
    if suffix in _EXCLUDED_FILE_SUFFIXES:
        preserve = preserve_windows_files and suffix in {".exe", ".dll", ".ocx", ".ax"}
        if not preserve:
            return True
    if _SAVE_FILE_RE.match(lower):
        return True
    # Top-level text files are almost always readmes; NScripter scripts are
    # 0.txt/00.txt. Text files inside data directories are kept.
    if (
        top_level
        and suffix == ".txt"
        and not keep_top_level_txt
        and lower not in {"0.txt", "00.txt"}
    ):
        return True
    return False


def _ignore_factory(
    *, preserve_windows_files: bool = False, keep_top_level_txt: bool = False
):
    def _ignore(directory: str, names: list[str]) -> set[str]:
        directory_path = Path(directory)
        ignored: set[str] = set()
        for name in names:
            path = directory_path / name
            if path.is_dir():
                if _is_excluded_dir(name):
                    ignored.add(name)
            elif path.is_file() and _is_excluded_file(
                path,
                top_level=False,
                preserve_windows_files=preserve_windows_files,
                keep_top_level_txt=keep_top_level_txt,
            ):
                ignored.add(name)
        return ignored

    return _ignore


def _sanitize_name(name: str) -> str:
    cleaned = "".join(
        "_" if ch in '<>:"/\\|?*' or ord(ch) < 32 else ch for ch in name
    ).strip(" .")
    return (cleaned[:80] or "game")


def _default_game_name(resolved: ResolvedInput) -> str:
    if resolved.launch_exe is not None:
        return _sanitize_name(resolved.launch_exe.stem)
    return _sanitize_name(resolved.root.name)


def _pick_font(root: Path) -> Path | None:
    try:
        top_files = sorted(
            (p for p in root.iterdir() if p.is_file() and p.suffix.lower() in FONT_SUFFIXES),
            key=lambda p: p.name.lower(),
        )
    except OSError:
        top_files = []
    for font in top_files:
        if font.name.lower() == "default.ttf":
            return font
    if top_files:
        return top_files[0]
    for directory_name in ("font", "fonts"):
        directory = root / directory_name
        if not directory.is_dir():
            continue
        try:
            nested = sorted(
                (
                    p
                    for p in directory.rglob("*")
                    if p.is_file() and p.suffix.lower() in FONT_SUFFIXES
                ),
                key=lambda p: str(p).lower(),
            )
        except OSError:
            nested = []
        if nested:
            return nested[0]
    return None


def _relative(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _nscripter_readme(
    name: str,
    detection: DetectionResult,
    plan: PortPlan,
    font_source: str | None,
    warnings: list[str],
) -> str:
    lines = [
        "GalPort Android 数据包",
        "======================",
        f"游戏: {name}",
        f"引擎: {detection.label}" + (f" ({detection.variant})" if detection.variant else ""),
        f"安卓路线: {plan.title}",
        "",
        "这个目录不是单游戏 APK，它包含给 Android 运行时使用的游戏数据。",
        "",
        "使用步骤:",
        "1. 在手机安装 OnscripterYuri。",
        "   https://github.com/YuriSizuku/OnscripterYuri/releases",
        "2. 把本目录中的游戏文件夹复制到手机 Download/ONS/ 下。",
        "3. 打开 OnscripterYuri，用 SAF 选择游戏文件夹的上一级 Download/ONS，再点游戏图标启动。",
        "4. 编码选 GBK；如果游戏是 4:3，关闭拉伸全屏；建议打开 scoped savedir。",
        "5. 长按或三指呼出菜单，四指跳过文字。",
        "",
        "测试清单:",
        "- 中文显示正常，没有乱码或方框",
        "- BGM、语音和音效",
        "- 标题、序章、选项、存读档、设置、返回、退出",
        "- Home 切后台再回来，音频和存档正常",
        "- 低端真机上的启动速度和稳定性",
        "",
        "说明:",
        "- 源目录没有被修改。",
        "- 已排除 Windows exe/DLL、存档、日志、旧偏好文件和备份目录。",
        "- PC 上的存档先单独备份，不要直接覆盖到 Android；兼容性需要单独测试。",
        "- 本数据包不包含 Windows 模拟器，也不是 KiriKiri 版本。",
        "- 320x200/640x480 等老分辨率会被放大，不会自动变成高清重制。",
    ]
    if font_source:
        lines.append(f"- 当前安卓字体来自: {font_source}")
    else:
        lines.append("- 未找到字体文件；请补充 default.ttf，否则中文可能无法显示。")
    if warnings:
        lines.append("")
        lines.append("警告:")
        for warning in warnings:
            lines.append(f"- {warning}")
    lines.extend(
        [
            "",
            "版权提示:",
            "- 本数据包只应用于你拥有版权或已获移植授权的游戏。",
            "- 公开分发前必须取得游戏、汉化文本、字体、音乐和语音的相应授权。",
            "- OnscripterYuri 是独立的 GPL 运行时，请遵守其许可证。",
            "",
        ]
    )
    return "\n".join(lines)


def _kirikiri_readme(
    name: str,
    detection: DetectionResult,
    plan: PortPlan,
    font_source: str | None,
    warnings: list[str],
) -> str:
    lines = [
        "GalPort Android 数据包",
        "======================",
        f"游戏: {name}",
        f"引擎: {detection.label}" + (f" ({detection.variant})" if detection.variant else ""),
        f"安卓路线: {plan.title}",
        "",
        "这个目录不是单游戏 APK，它包含给 Krkr2 运行时使用的 KiriKiri 游戏数据。",
        "",
        "使用步骤:",
        "1. 在手机安装 Krkr2。",
        "2. 把本目录中的游戏文件夹复制到手机可访问的位置，例如 Download/Krkr2/。",
        "3. 打开 Krkr2，选择包含 data.xp3 的游戏文件夹或 data.xp3 启动。",
        "4. 优先测试编码、字体、BGM、视频、存档和 Windows 插件相关功能。",
        "5. 如果游戏有自定义插件，先确认 Android 端是否有替代实现。",
        "",
        "说明:",
        "- 源目录没有被修改。",
        "- 已排除 Windows exe/DLL、存档、日志和备份目录。",
        "- Windows DLL 不能在 Android 上直接加载；被排除不代表游戏一定兼容。",
        "- data.xp3 / patch.xp3 和 loose 脚本会保留，便于 Krkr2 读取。",
        "- PC 存档先单独备份，不要直接覆盖到 Android；兼容性需要单独测试。",
        "- 本数据包不包含 Windows 模拟器，也不是 NScripter 版本。",
    ]
    if font_source:
        lines.append(f"- 当前安卓字体来自: {font_source}")
    else:
        lines.append("- 未找到字体文件；如果游戏依赖外部字体，可能需要补充字体。")
    if warnings:
        lines.append("")
        lines.append("警告:")
        for warning in warnings:
            lines.append(f"- {warning}")
    lines.extend(
        [
            "",
            "版权提示:",
            "- 本数据包只应用于你拥有版权或已获移植授权的游戏。",
            "- 公开分发前必须取得游戏、汉化文本、字体、音乐和语音的相应授权。",
            "- Krkr2/Kirikiroid2 是独立运行时，请遵守其各自的许可证。",
            "",
        ]
    )
    return "\n".join(lines)


def _tyranor_readme(
    name: str,
    detection: DetectionResult,
    plan: PortPlan,
    font_source: str | None,
    warnings: list[str],
) -> str:
    hint = tyranor_hint(detection.engine)
    lines = [
        "GalPort Tyranor-Next 数据包",
        "===========================",
        f"游戏: {name}",
        f"引擎: {detection.label}" + (f" ({detection.variant})" if detection.variant else ""),
        f"安卓路线: {plan.title}",
        "",
        "这个目录不是单游戏 APK。它包含给 Tyranor-Next 使用的游戏目录；",
        "GalPort 保留原始 Windows exe/DLL 和顶层引擎数据文件，避免破坏需要",
        "Winlator 或外置宿主模块的引擎路线。",
        "",
        "使用步骤:",
        "1. 从 https://github.com/SIRENA-Core/Tyranor-Next 安装 Tyranor-Next（GPL-3.0，外部应用）。",
        "2. 把本目录中的游戏文件夹复制到手机可访问的位置。",
        "3. 打开 Tyranor-Next，通过 SAF 添加这个游戏目录。",
        "4. 如果 Tyranor 提示安装外置宿主或 Winlator，按提示安装对应模块。",
        "5. 启动游戏并确认它识别为正确的引擎。",
        "",
        "本引擎提示:",
        f"- {hint}",
        "",
        "测试清单:",
        "- 启动、标题、序章、选项和退出",
        "- 中文/日文显示与字体",
        "- BGM、语音、音效和视频",
        "- 存读档、后台恢复和触摸输入",
        "- 低端设备上的启动速度和稳定性",
        "",
        "说明:",
        "- 源目录没有被修改。",
        "- 已排除存档、日志、旧偏好文件和备份目录。",
        "- 已保留原始 exe/DLL 和顶层 txt，以便 Winlator 或外置宿主路线继续工作。",
        "- 不会自动生成 Tyranor 宿主 APK、Winlator 或单游戏 APK。",
        "- 外部运行时的兼容性必须用真实游戏和真实设备测试。",
        "- 这个数据包不能替代游戏、字体、音乐、语音或汉化的授权。",
    ]
    if font_source:
        lines.append(f"- 未改动原字体；发现字体: {font_source}")
    else:
        lines.append("- 未自动生成 default.ttf；保留原游戏字体文件。")
    if warnings:
        lines.append("")
        lines.append("警告:")
        for warning in warnings:
            lines.append(f"- {warning}")
    lines.extend(
        [
            "",
            "版权提示:",
            "- 仅用于你拥有版权或已获移植授权的游戏。",
            "- 公开分发前必须取得游戏、汉化、字体、音乐和语音的相应授权。",
            "- Tyranor-Next 是独立的 GPL-3.0 上游项目，GalPort 不分发它。",
            "",
        ]
    )
    return "\n".join(lines)


def _stage_runtime_data(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    output_root: str | Path,
    *,
    name: str | None = None,
    readme_builder,
    zip_output: bool = False,
    package_suffix: str = "-Android",
    readme_name: str = "README_ANDROID.txt",
    preserve_windows_files: bool = False,
    keep_top_level_txt: bool = False,
    prepare_font: bool = True,
) -> StageResult:
    """Copy game data into a clean runtime folder.

    The source folder is read-only. The result is a runtime data folder, not a
    standalone signed APK. Authorization and engine dispatch happen in
    :func:`stage_game`.
    """

    root = resolved.root
    output_path = Path(output_root).expanduser()
    if not output_path.is_absolute():
        output_path = (Path.cwd() / output_path).resolve()
    else:
        output_path = output_path.resolve()
    if output_path == root or root in output_path.parents:
        raise StagingError("输出目录不能位于游戏源目录内，避免递归复制源文件。")
    if output_path.exists() and not output_path.is_dir():
        raise StagingError(f"输出路径不是目录: {output_path}")

    game_name = _sanitize_name(name) if name else _default_game_name(resolved)
    package_dir = output_path / f"{game_name}{package_suffix}"
    game_dir = package_dir / game_name
    archive_path = output_path / f"{game_name}{package_suffix}.zip"
    if package_dir.exists():
        raise StagingError(
            f"输出包已存在: {package_dir}\n"
            "请换一个输出目录，或手动删除这个生成的目录后重试。"
        )
    if zip_output and archive_path.exists():
        raise StagingError(
            f"输出压缩包已存在: {archive_path}\n"
            "请换一个输出目录，或手动删除旧压缩包后重试。"
        )

    package_dir.mkdir(parents=True)
    game_dir.mkdir(parents=True)

    font = _pick_font(root)
    skipped_dirs: list[str] = []
    stage_warnings: list[str] = []
    ignore = _ignore_factory(
        preserve_windows_files=preserve_windows_files,
        keep_top_level_txt=keep_top_level_txt,
    )

    try:
        for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_dir():
                if _is_excluded_dir(entry.name):
                    skipped_dirs.append(entry.name)
                    continue
                shutil.copytree(entry, game_dir / entry.name, ignore=ignore)
            elif entry.is_file():
                if _is_excluded_file(
                    entry,
                    top_level=True,
                    preserve_windows_files=preserve_windows_files,
                    keep_top_level_txt=keep_top_level_txt,
                ):
                    continue
                shutil.copy2(entry, game_dir / entry.name)
    except OSError as exc:
        raise StagingError(f"复制游戏数据失败: {exc}") from exc

    # NScripter/ONScripter wants a default.ttf. Other runtime routes may keep
    # the original font files untouched.
    target_has_default = any(
        p.name.lower() == "default.ttf" for p in game_dir.iterdir() if p.is_file()
    )
    font_source = _relative(font, root) if font is not None else None
    font_target: str | None = None
    if not prepare_font:
        pass
    elif font is not None:
        if not target_has_default:
            try:
                shutil.copy2(font, game_dir / "default.ttf")
            except OSError as exc:
                raise StagingError(f"写入 default.ttf 失败: {exc}") from exc
        font_target = "default.ttf"
    else:
        stage_warnings.append(
            "未找到字体文件，未生成 default.ttf；安卓端可能无法显示中文。"
        )

    copied_files = 0
    copied_bytes = 0
    for path in game_dir.rglob("*"):
        if path.is_file():
            copied_files += 1
            try:
                copied_bytes += path.stat().st_size
            except OSError:
                pass

    if skipped_dirs:
        stage_warnings.append(
            "已跳过备份/存档目录: " + "、".join(sorted(skipped_dirs))
        )

    warnings = _unique(list(plan.warnings) + stage_warnings)
    readme = readme_builder(game_name, detection, plan, font_source, warnings)
    (package_dir / readme_name).write_text(readme, encoding="utf-8")
    manifest = {
        "tool": "GalPort",
        "version": __version__,
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "game_name": game_name,
        "source": str(root),
        "engine": detection.engine,
        "variant": detection.variant,
        "route_id": plan.route_id,
        "output_game_dir": str(game_dir),
        "copied_files": copied_files,
        "copied_bytes": copied_bytes,
        "font_source": font_source,
        "font_target": font_target,
        "rights_acknowledged": True,
        "warnings": warnings,
    }
    (package_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    archive_result_path: str | None = None
    archive_bytes: int | None = None
    archive_sha256: str | None = None
    if zip_output:
        try:
            shutil.make_archive(
                str(archive_path.with_suffix("")),
                "zip",
                root_dir=str(output_path),
                base_dir=package_dir.name,
            )
        except OSError as exc:
            raise StagingError(f"生成 ZIP 压缩包失败: {exc}") from exc
        if not archive_path.exists():
            raise StagingError(f"ZIP 压缩包没有生成: {archive_path}")
        archive_result_path = str(archive_path)
        archive_bytes = archive_path.stat().st_size
        archive_sha256 = _sha256_file(archive_path)
        (archive_path.with_name(archive_path.name + ".sha256")).write_text(
            f"{archive_sha256}  {archive_path.name}\n",
            encoding="utf-8",
        )

    return StageResult(
        name=game_name,
        output_root=str(output_path),
        game_dir=str(game_dir),
        engine=detection.engine,
        route_id=plan.route_id,
        copied_files=copied_files,
        copied_bytes=copied_bytes,
        font_source=font_source,
        font_target=font_target,
        archive_path=archive_result_path,
        archive_bytes=archive_bytes,
        archive_sha256=archive_sha256,
        warnings=warnings,
    )


_README_BUILDERS = {
    "nscripter": _nscripter_readme,
    "kirikiri": _kirikiri_readme,
}


def stage_game(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    output_root: str | Path,
    *,
    name: str | None = None,
    rights_ok: bool = False,
    zip_output: bool = False,
) -> StageResult:
    """Stage data for any engine that has a runtime-data backend."""

    if not rights_ok:
        raise StagingError(
            "需要确认移植授权：请加上 --ack-rights，并确认你有权移植这个游戏。"
        )
    readme_builder = _README_BUILDERS.get(detection.engine)
    if readme_builder is None or not plan.can_stage:
        raise StagingError(
            f"当前引擎 {detection.label} 还没有可用的数据打包后端；"
            "NScripter/KiriKiri 走运行时数据目录，Tyranor-Next 引擎走对应的导出函数。"
        )
    return _stage_runtime_data(
        resolved,
        detection,
        plan,
        output_root,
        name=name,
        readme_builder=readme_builder,
        zip_output=zip_output,
    )


def stage_nscripter(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    output_root: str | Path,
    *,
    name: str | None = None,
    rights_ok: bool = False,
    zip_output: bool = False,
) -> StageResult:
    """Backward-compatible wrapper for NScripter staging."""

    if detection.engine != "nscripter":
        raise StagingError(f"这不是 NScripter 游戏: {detection.label}")
    return stage_game(
        resolved,
        detection,
        plan,
        output_root,
        name=name,
        rights_ok=rights_ok,
        zip_output=zip_output,
    )


def stage_tyranor(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    output_root: str | Path,
    *,
    name: str | None = None,
    rights_ok: bool = False,
    zip_output: bool = False,
) -> StageResult:
    """Create a Tyranor-Next import package.

    Windows exe/DLL and top-level engine data files are preserved because some
    Tyranor engines use Winlator or external host modules. Saves, backups and
    logs are still excluded. The package is a data folder, not an APK.
    """

    if not rights_ok:
        raise StagingError(
            "需要确认移植授权：请加上 --ack-rights，并确认你有权移植这个游戏。"
        )
    if detection.engine not in TYRANOR_ENGINES:
        raise StagingError(
            f"{detection.label} 没有 Tyranor-Next 数据包路线；"
            "请先确认它是否在该引擎的支持列表中。"
        )
    if not plan.can_stage:
        raise StagingError("当前路线没有可用的 Tyranor-Next 数据打包能力。")
    return _stage_runtime_data(
        resolved,
        detection,
        plan,
        output_root,
        name=name,
        readme_builder=_tyranor_readme,
        zip_output=zip_output,
        package_suffix="-Tyranor",
        readme_name="README_TYRANOR.txt",
        preserve_windows_files=True,
        keep_top_level_txt=True,
        prepare_font=False,
    )


def stage_kirikiri(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    output_root: str | Path,
    *,
    name: str | None = None,
    rights_ok: bool = False,
    zip_output: bool = False,
) -> StageResult:
    """Stage KiriKiri data for Krkr2."""

    if detection.engine != "kirikiri":
        raise StagingError(f"这不是 KiriKiri 游戏: {detection.label}")
    return stage_game(
        resolved,
        detection,
        plan,
        output_root,
        name=name,
        rights_ok=rights_ok,
        zip_output=zip_output,
    )
