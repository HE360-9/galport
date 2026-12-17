"""Catalog of Android runtimes and the engines they cover.

The catalog is intentionally explicit about verification. A route listed here
does not mean it has been tested on hardware; it states whether GalPort has a
verified pipeline, an experimental pipeline, an external multi-engine runtime,
or no realistic runtime at all.
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import ENGINE_LABELS, ENGINE_ORDER


@dataclass(frozen=True)
class RuntimeProfile:
    id: str
    name: str
    status: str
    kind: str
    url: str
    license: str
    notes: str


@dataclass(frozen=True)
class EngineSupport:
    engine: str
    runtime: str
    packaging: str
    status: str
    notes: str


RUNTIMES: dict[str, RuntimeProfile] = {
    "renpy-official": RuntimeProfile(
        id="renpy-official",
        name="Ren'Py 官方 Android 构建",
        status="verified",
        kind="engine build",
        url="https://www.renpy.org/doc/html/android.html",
        license="Ren'Py / 项目自身许可",
        notes="由 Ren'Py SDK 的 android_build 直接生成 APK/AAB。",
    ),
    "onscripter-yuri": RuntimeProfile(
        id="onscripter-yuri",
        name="OnscripterYuri",
        status="verified",
        kind="runtime APK",
        url="https://github.com/YuriSizuku/OnscripterYuri",
        license="GPL-2.0",
        notes="NScripter / ONScripter 运行时；GalPort 已验证数据目录与单 APK 封装。",
    ),
    "krkr2": RuntimeProfile(
        id="krkr2",
        name="Krkr2",
        status="experimental",
        kind="runtime APK",
        url="https://github.com/2468785842/krkr2",
        license="见上游仓库",
        notes="KiriKiri 数据目录路线；单 APK 需要源码级 bootstrap。",
    ),
    "tyranor-next": RuntimeProfile(
        id="tyranor-next",
        name="Tyranor-Next",
        status="external",
        kind="multi-engine app",
        url="https://github.com/SIRENA-Core/Tyranor-Next",
        license="GPL-3.0",
        notes=(
            "多引擎视觉小说 Android 运行时，GalPort 不内置、不重新分发。"
            "要求 Android 8+ / arm64；部分引擎还需要外置宿主 APK 或 Winlator。"
            "GalPort v0.6 可生成供其导入的数据包，但不会自动安装或生成 APK。"
        ),
    ),
    "capacitor": RuntimeProfile(
        id="capacitor",
        name="Capacitor / Android WebView",
        status="planned",
        kind="web wrapper",
        url="https://capacitorjs.com/",
        license="MIT",
        notes="TyranoScript / RPG Maker MV/MZ 的封装规划，尚未实现。",
    ),
    "unity": RuntimeProfile(
        id="unity",
        name="Unity Android",
        status="source-required",
        kind="engine build",
        url="https://unity.com/",
        license="Unity 许可",
        notes="必须有 Unity 工程源码；成品 exe 不可可靠反推。",
    ),
    "manual": RuntimeProfile(
        id="manual",
        name="手动 / 未验证",
        status="unsupported",
        kind="manual",
        url="",
        license="",
        notes="没有 GalPort 已验证的 Android 自动路线。",
    ),
}


TYRANOR_ENGINES: frozenset[str] = frozenset(
    {
        "artemis",
        "siglus",
        "fvp",
        "cmvs",
        "system35",
        "system4",
        "systemnnn",
        "bgi",
        "yuris",
        "catsystem2",
        "minori",
        "shiinario",
        "age",
    }
)


TYRANOR_HINTS: dict[str, str] = {
    "artemis": "Tyranor-Next 内置 Artemis 运行时，仍需真机确认版本兼容性。",
    "siglus": "Tyranor-Next 内置 Siglus / RealLive / AVG32 运行时。",
    "fvp": "Tyranor-Next 内置 FVP 运行时。",
    "cmvs": "Tyranor-Next 内置 CMVS 运行时。",
    "system35": "Tyranor-Next 内置 AliceSoft System35 运行时。",
    "system4": "Tyranor-Next 内置 AliceSoft System4 运行时。",
    "systemnnn": "Tyranor-Next 内置 SystemNNN-Emberfall 运行时（ARM64）。",
    "bgi": "Tyranor-Next 内置 Ethornell / BGI 运行时。",
    "yuris": "需要 Tyranor-Next 的 YU-RIS 外置宿主 APK；不是单 APK。",
    "catsystem2": "Tyranor-Next 通过外置 Winlator 启动；需要保留原始 exe/DLL。",
    "minori": "需要 Tyranor-Next 的 Minori 外置宿主 APK。",
    "shiinario": "需要 Tyranor-Next 的 ShiinaRio 外置宿主 APK。",
    "age": "需要 Tyranor-Next 的 AGE / OpenMaidEngine 外置宿主 APK。",
}


ENGINE_SUPPORT: dict[str, EngineSupport] = {
    "renpy": EngineSupport(
        "renpy",
        "renpy-official",
        "官方 APK/AAB",
        "verified",
        "GalPort 可调用 Ren'Py android_build。",
    ),
    "nscripter": EngineSupport(
        "nscripter",
        "onscripter-yuri",
        "运行时数据目录 / 单游戏 APK",
        "verified",
        "Android 11 模拟器上实测过月姬单 APK。",
    ),
    "kirikiri": EngineSupport(
        "kirikiri",
        "krkr2",
        "运行时数据目录",
        "experimental",
        "数据目录已实现；单 APK 需要源码级 bootstrap。",
    ),
    "tyrano": EngineSupport(
        "tyrano",
        "capacitor",
        "WebView 封装（规划）",
        "planned",
        "尚未实现；Tyranor-Next 也支持 TyranoScript，可作为现实兜底。",
    ),
    "unity": EngineSupport(
        "unity",
        "unity",
        "Unity 源码构建",
        "source-required",
        "没有源码就不能可靠重打包。",
    ),
    "rpgmaker": EngineSupport(
        "rpgmaker",
        "capacitor",
        "WebView 封装（规划）",
        "planned",
        "MV/MZ 可规划 WebView；老版本 VX Ace 不走这条自动路线。",
    ),
    "livemaker": EngineSupport(
        "livemaker",
        "manual",
        "手动 / 未验证",
        "unsupported",
        "Tyranor-Next 的描述提到 LiveMaker，但当前文档化的引擎表未列出；不承诺 Android 路线。",
    ),
}

for _engine in TYRANOR_ENGINES:
    ENGINE_SUPPORT[_engine] = EngineSupport(
        engine=_engine,
        runtime="tyranor-next",
        packaging="Tyranor-Next 数据包（手动导入）",
        status="external",
        notes=TYRANOR_HINTS.get(_engine, "Tyranor-Next 外部运行时，兼容性需实测。"),
    )


STATUS_LABELS: dict[str, str] = {
    "verified": "已验证",
    "experimental": "实验性",
    "external": "外部运行时",
    "planned": "规划中",
    "source-required": "需源码",
    "unsupported": "未验证/不支持",
}


def support_for(engine: str) -> EngineSupport:
    return ENGINE_SUPPORT.get(
        engine,
        EngineSupport(
            engine=engine,
            runtime="manual",
            packaging="手动 / 未验证",
            status="unsupported",
            notes="没有可用的已验证 Android 路线。",
        ),
    )


def tyranor_hint(engine: str) -> str:
    return TYRANOR_HINTS.get(engine, "Tyranor-Next 外部运行时，兼容性需实测。")


def catalog_text() -> str:
    lines = [
        "GalPort 运行时目录",
        "=" * 72,
        f"{'引擎':<30} {'运行时':<30} {'状态':<10} 打包",
        "-" * 82,
    ]
    for engine in ENGINE_ORDER:
        support = support_for(engine)
        runtime = RUNTIMES.get(support.runtime)
        runtime_name = runtime.name if runtime else support.runtime
        status = STATUS_LABELS.get(support.status, support.status)
        lines.append(
            f"{ENGINE_LABELS.get(engine, engine):<30} "
            f"{runtime_name:<30} {status:<10} {support.packaging}"
        )
    lines.extend(
        [
            "",
            "运行时分发说明：",
            "- GalPort 不内置 Tyranor-Next、Krkr2、OnscripterYuri 或其他第三方运行时。",
            "- Tyranor-Next 采用 GPL-3.0，需要用户从上游安装；它不是 GalPort 的一部分。",
            "- Tyranor-Next 要求 Android 8+ / arm64；部分引擎需要外置宿主 APK 或 Winlator。",
            "- 外部运行时路线可以生成 Tyranor 数据包，但不会自动安装运行时或生成 APK。",
        ]
    )
    return "\n".join(lines)
