"""Map a detected engine to a practical Android route and next steps."""

from __future__ import annotations

from pathlib import Path

from .detector import FONT_SUFFIXES
from .models import DetectionResult, PortPlan
from .runtime_catalog import TYRANOR_ENGINES, tyranor_hint
from .shortcut import ResolvedInput


COMMON_WARNINGS = [
    "请确认你拥有该游戏的版权或移植授权。GalPort 不会替你取得游戏、汉化、字体、音乐或语音的授权。",
    "GalPort 只做本地识别和打包编排，不绕过 DRM/加密，不提供游戏下载，也不上传游戏文件。",
    "公开分发 APK 前，需要同时处理游戏本体、汉化文本、字体和运行时许可证。",
]


def _top_level_fonts(root: Path) -> list[Path]:
    return sorted(
        (
            p
            for p in root.iterdir()
            if p.is_file() and p.suffix.lower() in FONT_SUFFIXES
        ),
        key=lambda p: p.name.lower(),
    )


def _plugin_files(root: Path, suffix: str) -> list[Path]:
    found: set[Path] = set()
    try:
        for path in root.iterdir():
            if path.is_file() and path.suffix.lower() == suffix:
                found.add(path)
    except OSError:
        pass
    for directory_name in ("plugin", "plugins", "system"):
        directory = root / directory_name
        if not directory.is_dir():
            continue
        try:
            for path in directory.rglob(f"*{suffix}"):
                if path.is_file():
                    found.add(path)
        except OSError:
            pass
    return sorted(found, key=lambda p: str(p).lower())


def _font_warning(root: Path) -> str | None:
    try:
        names = {p.name.lower() for p in root.iterdir()}
    except OSError:
        names = set()
    if "default.ttf" in names:
        return None
    fonts = _top_level_fonts(root)
    if fonts:
        return (
            "未发现 default.ttf；生成安卓数据包时会把 "
            f"{fonts[0].name} 复制为 default.ttf。"
        )
    return "未发现字体文件；Android 运行时可能需要 default.ttf，否则中文可能显示为方框。"


def _renpy_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    root = resolved.root
    warnings = list(COMMON_WARNINGS)
    game_dir = root / "game"
    if game_dir.is_dir():
        try:
            has_rpy = next(game_dir.rglob("*.rpy"), None) is not None
            has_rpyc = next(game_dir.rglob("*.rpyc"), None) is not None
            if has_rpyc and not has_rpy:
                warnings.append(
                    "game/ 下只有编译后的 .rpyc，没有 .rpy 源码；后续改 UI、字体和文本会比较困难。"
                )
        except OSError:
            pass
    warnings.append(
        "老 Ren'Py 7 项目先评估升级到 8.x；Python 2→3 和老插件迁移可能比 Android 适配更花时间。"
    )
    return PortPlan(
        route_id="renpy-official",
        title="Ren'Py 官方 Android 构建",
        runtime="Ren'Py 8.x（官方 Android 后端）",
        summary=(
            "这是 Ren'Py 工程。走官方 Android 构建最省事，能得到 APK/AAB；"
            "需要本机安装 Ren'Py SDK、JDK 和 Android SDK。"
        ),
        effort="低",
        build_support="command",
        standalone="支持（APK/AAB）",
        can_stage=False,
        required_tools=[
            "Ren'Py SDK（用当前稳定版）",
            "对应版本的 JDK",
            "Android SDK",
            "Android 真机或模拟器",
        ],
        steps=[
            "在 Ren'Py Launcher 的 Android 页面完成 Install SDK、Generate Keys、Configure。",
            "确认包名、versionCode、方向、图标、字体和触控布局；先锁横屏和一个基准分辨率。",
            "运行 galport build（或 SDK 里的 android_build）生成 APK/AAB 到指定目录；先用 --dry-run 检查命令。",
            "用真机测试启动、存读档、后台恢复、音频、输入和低端设备性能。",
            "需要上架时再处理签名、隐私政策、内容分级和商店 target API 要求。",
        ],
        warnings=warnings,
    )


def _nscripter_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    warnings = list(COMMON_WARNINGS)
    font_warning = _font_warning(resolved.root)
    if font_warning:
        warnings.append(font_warning)
    warnings.append(
        "Android ONScripter 不是 Windows 模拟器，不能调用外部 exe、Windows DLL 或系统 shell。"
    )
    warnings.append(
        "旧式 GBK 字体可能没有 Unicode cmap（Android 上会显示方框）；"
        "单 APK 封装时可用 --font 指定 Unicode 中文字体。"
    )
    return PortPlan(
        route_id="onscripter-yuri",
        title="OnscripterYuri 运行时",
        runtime="OnscripterYuri（Android 原生 ONScripter）",
        summary=(
            "这是 NScripter 游戏。不要按 KiriKiri 处理；Android 端用 OnscripterYuri 运行时，"
            "把资源、脚本和字体整理成干净的安卓数据目录即可。"
        ),
        effort="低",
        build_support="runtime",
        standalone="支持（OnscripterYuri 单游戏 APK）",
        can_stage=True,
        required_tools=[
            "OnscripterYuri Android APK",
            "手机和文件传输方式（USB / adb / 云盘均可）",
            "可选：一台低端 Android 真机做回归",
            "单 APK：JDK、Android build-tools、apktool",
        ],
        steps=[
            "先运行 galport prepare 生成清理过的安卓数据目录（不改源目录）。",
            "可选：运行 galport standalone 生成单游戏 APK；需要 JDK、Android build-tools、apktool 和 OnscripterYuri APK。",
            "在手机安装 OnscripterYuri（或在手机上直接安装 standalone APK）。",
            "把生成的游戏文件夹复制到手机 Download/ONS 下的一个子目录。",
            "打开 OnscripterYuri，用 SAF 选择游戏文件夹的上一级，再点游戏图标启动。",
            "应用内编码选 GBK；本作是 4:3，建议关闭拉伸全屏；开启 scoped savedir。",
            "测试中文显示、BGM、存读档、选项、后台恢复和退出；PC 存档先备份，不要直接覆盖。",
        ],
        warnings=warnings,
    )


def _kirikiri_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    warnings = list(COMMON_WARNINGS)
    root = resolved.root
    dlls = _plugin_files(root, ".dll")
    so_files = _plugin_files(root, ".so")
    try:
        xp3s = sorted(
            (p.name for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".xp3"),
            key=str.lower,
        )
    except OSError:
        xp3s = []

    if dlls:
        names = []
        for path in dlls[:8]:
            try:
                names.append(str(path.relative_to(root)))
            except ValueError:
                names.append(path.name)
        suffix = f" 等 {len(dlls)} 个" if len(dlls) > 8 else ""
        warnings.append(
            f"发现 {len(dlls)} 个 Windows DLL 插件："
            + ", ".join(names)
            + suffix
            + "。Krkr2 不能直接加载 Windows DLL；依赖自定义插件的功能可能缺失，"
            "需要 Android 替代实现或确认 Krkr2 内置插件已覆盖。"
        )
    if so_files:
        warnings.append(
            f"发现 {len(so_files)} 个 .so 插件。它们可能是 Android 兼容插件，"
            "仍需核对 arm64-v8a/armeabi-v7a 架构和 Krkr2 版本。"
        )
    if not xp3s:
        warnings.append(
            "没有在根目录发现 .xp3 资源包；Krkr2 可能无法读取散装资源，"
            "请确认游戏完整或补丁是否需要重打包。"
        )
    elif not any(name.lower() == "data.xp3" for name in xp3s):
        warnings.append(
            "根目录没有 data.xp3 主包；如果启动失败，请确认主资源包的名称或补丁布局。"
        )
    warnings.append(
        "Krkr2 只适用于 KiriKiri 系游戏；不能读取 NScripter 的 0.txt/arc.nsa。"
    )
    return PortPlan(
        route_id="krkr2-runtime",
        title="Krkr2 运行时",
        runtime="Krkr2（Android KiriKiri2/Z 运行时）",
        summary=(
            "这是 KiriKiri 游戏。先用 Krkr2 运行原版数据，验证插件、字体、编码和触摸；"
            "需要单游戏 APK 时再 fork 运行时并内嵌数据。"
        ),
        effort="中",
        build_support="runtime",
        standalone="需额外封装（规划中）",
        can_stage=True,
        required_tools=[
            "Krkr2 Android APK",
            "Android 真机",
            "可选：Android SDK/NDK（做单 APK 时需要）",
        ],
        steps=[
            "先运行 galport prepare 生成清理过的 Krkr2 数据目录（Windows DLL 会被排除）。",
            "在手机安装 Krkr2，把含 data.xp3 的游戏目录放进去。",
            "用 Krkr2 选择游戏运行，优先核对编码、字体、插件、视频和存档。",
            "检查 Windows 插件 DLL 是否有 Android 替代；没有替代时记录为兼容阻塞。",
            "确认能跑通后，再做单 APK：fork 运行时、内嵌数据、处理首次解压和自动启动。",
        ],
        warnings=warnings,
    )


def _tyrano_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    return PortPlan(
        route_id="tyrano-capacitor",
        title="TyranoScript → Capacitor 封装（规划中）",
        runtime="Capacitor + Android WebView",
        summary=(
            "这是 HTML5/TyranoScript 项目。理论上是把网页包进 Android WebView，"
            "但要处理音频解锁、存档、安全区、返回键和资源加载。"
        ),
        effort="中",
        build_support="planned",
        standalone="支持（封装后）",
        can_stage=False,
        required_tools=["Node.js / npm", "Capacitor", "Android SDK", "Android 真机"],
        steps=[
            "先用本地 HTTP 服务确认游戏在桌面浏览器完整可玩。",
            "用 Capacitor 生成 Android 工程，配置全屏、横屏、安全区和返回键。",
            "处理 BGM 首次用户手势、localStorage/IndexedDB 存档和离线资源。",
            "真机测试长文本、触摸、音频后台切换和低端机 WebView 性能。",
        ],
        warnings=list(COMMON_WARNINGS) + ["WebView 音频和存档行为与桌面浏览器不同，需要真机回归。"],
    )


def _unity_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    return PortPlan(
        route_id="unity-source",
        title="Unity 源码 → Android Build Support",
        runtime="Unity Android",
        summary=(
            "这是已编译的 Unity 游戏。没有 Unity 工程源码时，不能可靠地重新打 Android 包；"
            "这条路需要源码和 Unity Editor，不是单纯的文件转换。"
        ),
        effort="高",
        build_support="source-required",
        standalone="支持（需源码）",
        can_stage=False,
        required_tools=["Unity Editor（带 Android Build Support）", "Android SDK/NDK", "Android 真机"],
        steps=[
            "确认你拿到了 Unity 工程源码，而不是只有 exe/UnityPlayer.dll。",
            "安装对应 Unity 版本和 Android Build Support（SDK/NDK/OpenJDK）。",
            "切换 Android 平台，处理输入、分辨率、纹理压缩、音频和 ARM64/IL2CPP。",
            "真机测试并构建 AAB/APK；没有源码就停止，不要尝试从成品反推工程。",
        ],
        warnings=list(COMMON_WARNINGS)
        + ["对已编译 Unity 游戏做“自动反编译再打包”不可靠，也可能涉及许可和版权问题。"],
    )


def _rpgmaker_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    return PortPlan(
        route_id="rpgmaker-web",
        title="RPG Maker MV/MZ → WebView（规划中）",
        runtime="Capacitor/WebView 或 RPG Maker 移动发布",
        summary=(
            "检测到 RPG Maker MV/MZ 的 HTML5 结构。可以按网页应用封装 Android，"
            "但 RPG Maker 的触摸操作、虚拟按键、音频和存档需要适配。"
        ),
        effort="中",
        build_support="planned",
        standalone="支持（封装后）",
        can_stage=False,
        required_tools=["Node.js / npm", "Capacitor 或 RPG Maker 的移动发布流程", "Android SDK", "Android 真机"],
        steps=[
            "确认是 MV/MZ（HTML5）还是更老的 VX Ace（Windows 运行时）。",
            "在桌面浏览器跑通后，封装为 Android WebView/Capacitor 工程。",
            "适配触控/虚拟方向键、全屏、安全区、返回键和音频解锁。",
            "测试存档读写、长会话内存和低端设备性能。",
        ],
        warnings=list(COMMON_WARNINGS)
        + ["老版 RPG Maker（VX Ace 等）不是 HTML5，本条自动路线不适用。"],
    )


def _tyranor_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    hint = tyranor_hint(detection.engine)
    external_module = detection.engine in {
        "yuris",
        "catsystem2",
        "minori",
        "shiinario",
        "age",
    }
    warnings = list(COMMON_WARNINGS) + [
        "Tyranor-Next 是外部 Android 应用（GPL-3.0），GalPort 不内置也不重新分发。",
        "Tyranor-Next 要求 Android 8+ / arm64；不是所有设备都能运行。",
        "GalPort 可以生成 Tyranor 数据包，但不会生成 APK；数据包仍需手动导入 Tyranor 并做真机测试。",
        hint,
    ]
    if detection.engine == "catsystem2":
        warnings.append(
            "CatSystem2 在 Tyranor-Next 中通过外置 Winlator 启动；不要删除游戏原始 exe/DLL。"
        )
    return PortPlan(
        route_id="tyranor-next",
        title="Tyranor-Next 多引擎运行时",
        runtime="Tyranor-Next（Android 8+ / arm64，外部应用）",
        summary=(
            f"检测到 {detection.label}。Tyranor-Next 已提供该引擎的 Android 运行环境；"
            "GalPort 可生成清理过的 Tyranor 数据包，但仍需外部 Tyranor 应用，不生成 APK。"
        ),
        effort="高" if external_module else "中",
        build_support="runtime",
        standalone="不支持（需 Tyranor-Next 外部运行时；可生成数据包）",
        can_stage=True,
        required_tools=[
            "Tyranor-Next Android APK（从上游安装）",
            "Android 8+ arm64 设备",
            "部分引擎需要外置宿主 APK 或 Winlator",
        ],
        steps=[
            "运行 galport prepare 生成 Tyranor 数据包；它会排除存档/备份，保留原始 exe/DLL 和顶层 txt。",
            "在设备上安装 Tyranor-Next（外部应用，不是 GalPort 产物）。",
            "把数据包里的游戏文件夹复制到设备可访问的位置，在 Tyranor-Next 中通过 SAF 添加目录。",
            "如果 Tyranor 提示需要外置宿主模块（YU-RIS / Minori / ShiinaRio / AGE 等）或 Winlator（CatSystem2），先安装对应模块。",
            "测试启动、中文/字体、音频、存读档、触摸和后台恢复；记录兼容性结果。",
            "只有确认兼容后才考虑长期保存；不要公开发布没有授权的游戏数据。",
        ],
        warnings=warnings,
    )


def _livemaker_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    return PortPlan(
        route_id="livemaker-manual",
        title="LiveMaker：暂无已验证 Android 路线",
        runtime="未验证（LiveMaker）",
        summary=(
            "这是 LiveMaker 游戏。Tyranor-Next 的项目描述提到 LiveMaker，"
            "但其当前文档化引擎表没有列出；不能把“提到”当作可用运行时。"
        ),
        effort="高",
        build_support="unsupported",
        standalone="不支持",
        can_stage=False,
        required_tools=["LiveMaker 格式分析工具", "可选：社区 Android 运行时", "真机测试设备"],
        steps=[
            "先确认游戏是自包含单 exe 还是外置 .dat/.ext 归档。",
            "核对 Tyranor-Next 最新版本是否实际提供 LiveMaker 运行时；不要只看项目简介。",
            "如果没有可用运行时，保留原始文件，不要删除 exe/DLL，也不要伪造转换结果。",
            "把结果记为“暂不支持”；后续如出现成熟运行时，再重新评估。",
        ],
        warnings=list(COMMON_WARNINGS)
        + [
            "LiveMaker 不是当前 GalPort 的自动路线；目前会明确报未验证，而不是生成可能无效的 APK。",
            "Tyranor-Next 的项目简介提到 LiveMaker，但当前 README 的引擎支持表未列入，需以实际版本验证为准。",
        ],
    )


def _unknown_plan(
    resolved: ResolvedInput, detection: DetectionResult
) -> PortPlan:
    return PortPlan(
        route_id="manual",
        title="未知引擎：先人工审计",
        runtime="未确定",
        summary=(
            "没有足够的引擎特征。先用资源格式、脚本后缀和主程序内容确认引擎；"
            "不要用“二进制转译”或“把 exe 包进安卓壳”冒充移植。"
        ),
        effort="高",
        build_support="unsupported",
        standalone="不支持自动判断",
        can_stage=False,
        required_tools=["文件格式检查工具", "引擎知识或原作者信息"],
        steps=[
            "检查主程序、脚本后缀、资源包和插件，确认引擎类型。",
            "确认是否有源码或可用的 Android 运行时。",
            "如果能识别到 NScripter/KiriKiri/Ren'Py，再重新运行 GalPort。",
            "如果只有成品 exe 且无源码，走兼容运行时或联系权利人，不要反编译发行。",
        ],
        warnings=list(COMMON_WARNINGS),
    )


def build_plan(resolved: ResolvedInput, detection: DetectionResult) -> PortPlan:
    """Choose the cheapest realistic Android route for the detected engine."""

    builders = {
        "renpy": _renpy_plan,
        "nscripter": _nscripter_plan,
        "kirikiri": _kirikiri_plan,
        "tyrano": _tyrano_plan,
        "unity": _unity_plan,
        "rpgmaker": _rpgmaker_plan,
        "livemaker": _livemaker_plan,
    }
    for engine in TYRANOR_ENGINES:
        builders[engine] = _tyranor_plan
    builder = builders.get(detection.engine, _unknown_plan)
    return builder(resolved, detection)
