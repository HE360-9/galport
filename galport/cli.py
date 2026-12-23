"""Command-line entry point for GalPort."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .backends import BackendContext, get_backend
from .detector import detect_game
from .errors import BuildError, GalPortError, StagingError
from .formatting import (
    engine_matrix,
    format_build,
    format_scan,
    format_stage,
    format_standalone,
)
from .models import BuildOptions
from .planner import build_plan
from .service import scan_game
from .shortcut import resolve_input
from .standalone import build_standalone_nscripter
from .toolchain import discover_toolchain


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _cmd_scan(args: argparse.Namespace) -> int:
    result = scan_game(args.path)
    if args.save_plan:
        destination = Path(args.save_plan).expanduser().resolve()
        _write_json(destination, result.to_dict())
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_scan(result))
        if args.save_plan:
            print(f"\n计划已保存: {Path(args.save_plan).expanduser().resolve()}")
    return 0


def _cmd_prepare(args: argparse.Namespace) -> int:
    resolved = resolve_input(args.path)
    detection = detect_game(resolved)
    plan = build_plan(resolved, detection)
    backend = get_backend(detection.engine)
    if backend is None or not backend.can_stage:
        raise StagingError(
            f"{detection.label} 目前没有运行时数据打包后端；"
            "目前支持 NScripter、KiriKiri 以及 Tyranor-Next 支持列表中的引擎。"
        )
    context = BackendContext(resolved=resolved, detection=detection, plan=plan)
    result = backend.prepare(
        context,
        args.output,
        name=args.name,
        rights_ok=args.ack_rights,
        zip_output=args.zip_output,
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_stage(result))
    return 0


def _cmd_build(args: argparse.Namespace) -> int:
    resolved = resolve_input(args.path)
    detection = detect_game(resolved)
    plan = build_plan(resolved, detection)
    backend = get_backend(detection.engine)
    if backend is None or not backend.can_build:
        message = f"{detection.label} 目前没有单 APK/AAB 构建后端。"
        if backend is not None and backend.can_stage:
            message += " 请使用 galport prepare 生成运行时数据目录。"
        raise BuildError(message)
    options = BuildOptions(
        output_dir=args.output,
        renpy_sdk=args.renpy_sdk,
        bundle=args.bundle,
        install=args.install,
        launch=args.launch,
        dry_run=args.dry_run,
        rights_ok=args.ack_rights,
    )
    context = BackendContext(resolved=resolved, detection=detection, plan=plan)
    result = backend.build(context, options)
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_build(result))
    return 0 if result.success else 1


def _cmd_standalone(args: argparse.Namespace) -> int:
    resolved = resolve_input(args.path)
    detection = detect_game(resolved)
    plan = build_plan(resolved, detection)
    tools = discover_toolchain(
        jdk=args.jdk,
        android_sdk=args.android_sdk,
        build_tools=args.build_tools,
        apktool=args.apktool,
    )
    runtime = args.runtime_apk or os.environ.get("GALPORT_ONSYURI_APK")
    if not runtime:
        raise BuildError(
            "未指定 OnscripterYuri 运行时 APK。请使用 --runtime-apk，"
            "或设置 GALPORT_ONSYURI_APK。"
        )
    result = build_standalone_nscripter(
        resolved,
        detection,
        plan,
        tools,
        runtime,
        args.output,
        name=args.name,
        label=args.label,
        encoding=args.encoding,
        package_name=args.package_name,
        font_path=args.font,
        rights_ok=args.ack_rights,
    )
    if args.json:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_standalone(result))
    return 0


def _cmd_gui(_: argparse.Namespace) -> int:
    try:
        from .gui_touch import launch_gui
    except ImportError:
        from .gui import launch_gui

    launch_gui()
    return 0


def _cmd_engines(_: argparse.Namespace) -> int:
    print(engine_matrix())
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="galport",
        description=(
            "识别 PC Galgame 引擎并规划/准备 Android 移植。"
            "只处理你有权移植的游戏；不绕过 DRM，不下载游戏内容。"
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"GalPort {__version__}",
    )
    sub = parser.add_subparsers(dest="command")

    scan_parser = sub.add_parser(
        "scan",
        help="分析游戏目录、exe 或 .lnk 快捷方式",
        description="识别引擎并给出 Android 路线；不会修改游戏文件。",
    )
    scan_parser.add_argument("path", help="游戏目录、exe 或 .lnk")
    scan_parser.add_argument("--json", action="store_true", help="输出 JSON")
    scan_parser.add_argument(
        "--save-plan",
        metavar="FILE",
        help="把完整分析结果保存为 JSON",
    )
    scan_parser.set_defaults(func=_cmd_scan)

    prepare_parser = sub.add_parser(
        "prepare",
        help="生成 NScripter / KiriKiri / Tyranor-Next 运行时数据包",
        description=(
            "为 NScripter 生成 OnscripterYuri 可读的数据目录，"
            "为 KiriKiri 生成 Krkr2 可读的数据目录，"
            "或为 Tyranor-Next 支持的引擎生成 Tyranor 数据包。"
            "这不会生成单游戏 APK，也不会修改源目录。"
        ),
    )
    prepare_parser.add_argument("path", help="游戏目录、exe 或 .lnk")
    prepare_parser.add_argument(
        "--output",
        default="galport-out",
        help="输出根目录（默认: ./galport-out）",
    )
    prepare_parser.add_argument("--name", help="覆盖输出游戏文件夹名")
    prepare_parser.add_argument(
        "--zip",
        dest="zip_output",
        action="store_true",
        help="同时生成 <游戏名>-Android.zip 或 <游戏名>-Tyranor.zip，以及 .sha256 校验文件",
    )
    prepare_parser.add_argument(
        "--ack-rights",
        action="store_true",
        help="确认你拥有该游戏的移植/分发授权",
    )
    prepare_parser.add_argument("--json", action="store_true", help="输出 JSON")
    prepare_parser.set_defaults(func=_cmd_prepare)

    build_parser = sub.add_parser(
        "build",
        help="执行 Ren'Py 官方 Android APK/AAB 构建",
        description=(
            "调用本机 Ren'Py SDK 的 android_build。需要 SDK 中已安装 RAPT，"
            "并且项目已经通过 Launcher 的 Android 页面完成 Configure。"
            "默认会先跑 lint；加 --dry-run 只检查并打印命令。"
        ),
    )
    build_parser.add_argument("path", help="Ren'Py 游戏目录、exe 或 .lnk")
    build_parser.add_argument(
        "--output",
        default="galport-build-out",
        help="输出目录（默认: ./galport-build-out）",
    )
    build_parser.add_argument(
        "--renpy-sdk",
        help="Ren'Py SDK 根目录；也可用环境变量 GALPORT_RENPY_SDK",
    )
    build_parser.add_argument(
        "--bundle",
        action="store_true",
        help="构建 Android App Bundle (.aab) 而不是通用 APK",
    )
    build_parser.add_argument("--install", action="store_true", help="构建后安装到已连接设备")
    build_parser.add_argument(
        "--launch",
        action="store_true",
        help="构建、安装并启动（通常隐含 --install）",
    )
    build_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只做配置检查并打印命令，不执行构建",
    )
    build_parser.add_argument(
        "--ack-rights",
        action="store_true",
        help="确认你拥有该游戏的移植/分发授权",
    )
    build_parser.add_argument("--json", action="store_true", help="输出 JSON")
    build_parser.set_defaults(func=_cmd_build)

    standalone_parser = sub.add_parser(
        "standalone",
        help="把 NScripter 游戏封装成独立 APK（OnscripterYuri 引擎）",
        description=(
            "从 OnscripterYuri 运行时 APK 生成一个单游戏 APK。"
            "首次启动会从 APK assets 解压游戏数据并启动引擎。"
            "需要本机 JDK、Android build-tools 和 apktool。"
        ),
    )
    standalone_parser.add_argument("path", help="游戏目录、exe 或 .lnk")
    standalone_parser.add_argument(
        "--runtime-apk",
        help="OnscripterYuri 运行时 APK；也可用环境变量 GALPORT_ONSYURI_APK",
    )
    standalone_parser.add_argument(
        "--output",
        default="galport-standalone-out",
        help="输出目录（默认: ./galport-standalone-out）",
    )
    standalone_parser.add_argument("--name", help="输出 APK/应用内部名称")
    standalone_parser.add_argument("--label", help="Android 桌面显示的应用名")
    standalone_parser.add_argument(
        "--encoding",
        default="gbk",
        choices=["gbk", "sjis", "utf8"],
        help="NScripter 脚本编码（默认: gbk）",
    )
    standalone_parser.add_argument("--package-name", help="Android 包名（默认 com.galport.<slug>）")
    standalone_parser.add_argument(
        "--font",
        help="覆盖 default.ttf 的 Unicode 字体（旧式非 Unicode 中文字体可能显示为方框）",
    )
    standalone_parser.add_argument("--jdk", help="JDK 根目录；也可用 GALPORT_JDK / JAVA_HOME")
    standalone_parser.add_argument(
        "--android-sdk",
        help="Android SDK 根目录；也可用 GALPORT_ANDROID_SDK / ANDROID_HOME",
    )
    standalone_parser.add_argument(
        "--build-tools",
        help="指定 build-tools 目录；也可用 GALPORT_BUILD_TOOLS",
    )
    standalone_parser.add_argument("--apktool", help="apktool.jar；也可用 GALPORT_APKTOOL")
    standalone_parser.add_argument(
        "--ack-rights",
        action="store_true",
        help="确认你拥有该游戏的移植/分发授权",
    )
    standalone_parser.add_argument("--json", action="store_true", help="输出 JSON")
    standalone_parser.set_defaults(func=_cmd_standalone)

    gui_parser = sub.add_parser("gui", help="打开 Tkinter 图形界面")
    gui_parser.set_defaults(func=_cmd_gui)

    engines_parser = sub.add_parser("engines", help="查看引擎和安卓路线矩阵")
    engines_parser.set_defaults(func=_cmd_engines)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 0
    try:
        return args.func(args)
    except GalPortError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
