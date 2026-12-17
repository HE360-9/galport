"""Locate the external tools used by standalone APK packaging."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from .errors import BuildError


def _first_value(*values: str | os.PathLike[str] | None) -> str | None:
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return None


def _version_key(name: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", name)
    return tuple(int(n) for n in numbers) if numbers else (0,)


@dataclass(frozen=True)
class AndroidToolchain:
    """Paths to JDK, Android build-tools and apktool."""

    jdk: Path
    java: Path
    keytool: Path
    apktool_jar: Path
    android_sdk: Path
    build_tools: Path
    apksigner_jar: Path
    zipalign: Path

    def to_dict(self) -> dict:
        return {
            "jdk": str(self.jdk),
            "java": str(self.java),
            "keytool": str(self.keytool),
            "apktool_jar": str(self.apktool_jar),
            "android_sdk": str(self.android_sdk),
            "build_tools": str(self.build_tools),
            "apksigner_jar": str(self.apksigner_jar),
            "zipalign": str(self.zipalign),
        }


def _resolve_jdk(value: str | None) -> Path:
    if not value:
        raise BuildError(
            "未指定 JDK。请使用 --jdk <JDK目录>，或设置 GALPORT_JDK / JAVA_HOME。"
        )
    jdk = Path(value).expanduser().resolve()
    if jdk.is_file() and jdk.name.lower() in {"java.exe", "java"}:
        jdk = jdk.parent.parent
    if not jdk.is_dir():
        raise BuildError(f"JDK 目录不存在: {jdk}")
    java_name = "java.exe" if os.name == "nt" else "java"
    keytool_name = "keytool.exe" if os.name == "nt" else "keytool"
    if not (jdk / "bin" / java_name).is_file():
        raise BuildError(f"JDK 中找不到 bin/{java_name}: {jdk}")
    if not (jdk / "bin" / keytool_name).is_file():
        raise BuildError(f"JDK 中找不到 bin/{keytool_name}: {jdk}")
    return jdk


def _resolve_apktool(value: str | None) -> Path:
    if not value:
        raise BuildError(
            "未指定 apktool。请使用 --apktool <apktool.jar>，或设置 GALPORT_APKTOOL。"
        )
    apktool = Path(value).expanduser().resolve()
    if apktool.is_dir():
        candidate = apktool / "apktool.jar"
        if candidate.is_file():
            apktool = candidate
        else:
            candidates = sorted(apktool.glob("apktool*.jar"))
            if candidates:
                apktool = candidates[0]
    if not apktool.is_file():
        raise BuildError(f"找不到 apktool jar: {apktool}")
    if apktool.suffix.lower() != ".jar":
        raise BuildError(f"apktool 路径不是 jar: {apktool}")
    return apktool


def _resolve_build_tools(sdk: Path, value: str | None) -> Path:
    if value:
        build_tools = Path(value).expanduser().resolve()
        if not build_tools.is_dir():
            raise BuildError(f"build-tools 目录不存在: {build_tools}")
        return build_tools
    root = sdk / "build-tools"
    if not root.is_dir():
        raise BuildError(f"Android SDK 中找不到 build-tools 目录: {root}")
    candidates = [
        path
        for path in root.iterdir()
        if path.is_dir()
        and (path / "lib" / "apksigner.jar").is_file()
        and (path / ("zipalign.exe" if os.name == "nt" else "zipalign")).is_file()
    ]
    if not candidates:
        raise BuildError(
            "Android SDK build-tools 中没有可用的 apksigner/zipalign；"
            "请安装 build-tools（例如 build-tools;36.0.0）。"
        )
    return max(candidates, key=lambda path: _version_key(path.name))


def discover_toolchain(
    *,
    jdk: str | None = None,
    android_sdk: str | None = None,
    build_tools: str | None = None,
    apktool: str | None = None,
) -> AndroidToolchain:
    """Resolve external tool paths from arguments or environment variables."""

    jdk_value = _first_value(jdk, os.environ.get("GALPORT_JDK"), os.environ.get("JAVA_HOME"))
    sdk_value = _first_value(
        android_sdk,
        os.environ.get("GALPORT_ANDROID_SDK"),
        os.environ.get("ANDROID_HOME"),
        os.environ.get("ANDROID_SDK_ROOT"),
    )
    if not sdk_value:
        raise BuildError(
            "未指定 Android SDK。请使用 --android-sdk <SDK目录>，"
            "或设置 GALPORT_ANDROID_SDK / ANDROID_HOME。"
        )
    sdk = Path(sdk_value).expanduser().resolve()
    if not sdk.is_dir():
        raise BuildError(f"Android SDK 目录不存在: {sdk}")

    tools = _resolve_build_tools(
        sdk,
        _first_value(build_tools, os.environ.get("GALPORT_BUILD_TOOLS")),
    )
    apksigner_jar = tools / "lib" / "apksigner.jar"
    zipalign = tools / ("zipalign.exe" if os.name == "nt" else "zipalign")
    if not apksigner_jar.is_file() or not zipalign.is_file():
        raise BuildError(f"build-tools 不完整: {tools}")
    jdk_path = _resolve_jdk(jdk_value)
    java_name = "java.exe" if os.name == "nt" else "java"
    keytool_name = "keytool.exe" if os.name == "nt" else "keytool"
    return AndroidToolchain(
        jdk=jdk_path,
        java=jdk_path / "bin" / java_name,
        keytool=jdk_path / "bin" / keytool_name,
        apktool_jar=_resolve_apktool(apktool or os.environ.get("GALPORT_APKTOOL")),
        android_sdk=sdk,
        build_tools=tools,
        apksigner_jar=apksigner_jar,
        zipalign=zipalign,
    )
