"""Build a single-game NScripter APK from an OnscripterYuri runtime.

The runtime is used as the engine. A small launcher activity is injected as a
second dex; on first run it copies the bundled game data out of assets and
starts the runtime's ONScripter activity. The game data stays local and is
never uploaded.
"""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import shutil
import struct
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from .errors import BuildError, StagingError
from .models import DetectionResult, PortPlan, StandaloneResult
from .shortcut import ResolvedInput
from .staging import stage_game
from .toolchain import AndroidToolchain


ONSYURI_TESTED_SHA256 = (
    "cc88fa0efd3ff47b8e7b564b14ad210d724ca494ea6a914e5bc8330b925dad9c"
)
ONSYURI_VERSION = "0.7.7beta"
DEFAULT_KEY_PASSWORD = "galport"
LAUNCHER_DEX = Path(__file__).with_name("data") / "galport_launcher.dex"
MANIFEST_TEMPLATE = Path(__file__).with_name("data") / "wrapper_manifest.xml"

_PACKAGE_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_]*(?:\.[a-zA-Z][a-zA-Z0-9_]*)+$")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _xml_attr(value: str) -> str:
    return escape(value, {'"': "&quot;", "'": "&apos;"})


def _property_value(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _android_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "", name.lower())
    if not slug:
        slug = "game" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    if slug[0].isdigit():
        slug = "g" + slug
    return slug[:40]


def _default_package(name: str) -> str:
    return "com.galport." + _android_slug(name)


def _font_has_unicode_cmap(path: Path) -> bool | None:
    """Return whether a TTF/OTF has a Windows/Unicode cmap subtable.

    Old NScripter fonts sometimes use a format-2 GBK cmap. FreeType/ONScripter
    can load the file but cannot map Unicode text through it, so Chinese text
    becomes tofu. This is a lightweight header check, not a full font parser.
    """

    try:
        data = path.read_bytes()
        if len(data) < 12:
            return None
        if data[:4] == b"ttcf":
            num_fonts = struct.unpack_from(">I", data, 8)[0]
            if num_fonts == 0:
                return None
            offset = struct.unpack_from(">I", data, 12)[0]
        else:
            offset = 0
        if offset + 12 > len(data):
            return None
        num_tables = struct.unpack_from(">H", data, offset + 4)[0]
        cmap_offset = None
        for index in range(num_tables):
            record = offset + 12 + index * 16
            if record + 16 > len(data):
                break
            if data[record : record + 4] == b"cmap":
                cmap_offset = struct.unpack_from(">I", data, record + 8)[0]
                break
        if cmap_offset is None or cmap_offset + 4 > len(data):
            return None
        num_subtables = struct.unpack_from(">H", data, cmap_offset + 2)[0]
        for index in range(num_subtables):
            record = cmap_offset + 4 + index * 8
            if record + 8 > len(data):
                break
            platform, encoding = struct.unpack_from(">HH", data, record)
            if platform == 0 or (platform == 3 and encoding in (1, 10)):
                return True
        return False
    except (OSError, struct.error):
        return None


def _validate_package(package: str) -> str:
    package = package.strip()
    if not _PACKAGE_RE.match(package):
        raise BuildError(
            "包名不合法，必须形如 com.example.game，只包含字母、数字、下划线和点，"
            "且每段不能以数字开头。"
        )
    return package


def _make_work_dir() -> Path:
    base = Path(tempfile.gettempdir())
    if not str(base).isascii():
        base = Path("C:/galport-work")
        base.mkdir(parents=True, exist_ok=True)
    return Path(tempfile.mkdtemp(prefix="galport-", dir=str(base)))


def _run(command: list[str], cwd: Path, log, description: str) -> None:
    log.write("\n$ " + subprocess.list2cmdline(command) + "\n")
    log.flush()
    try:
        proc = subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        log.write(f"ERROR: {exc}\n")
        raise BuildError(f"{description} 启动失败: {exc}") from exc
    if proc.stdout:
        log.write(proc.stdout)
    if proc.stderr:
        log.write(proc.stderr)
    log.write(f"\n[exit code: {proc.returncode}]\n")
    log.flush()
    if proc.returncode != 0:
        raise BuildError(f"{description} 失败（退出码 {proc.returncode}）。详情见构建日志。")


def _validate_runtime(runtime_apk: Path) -> tuple[str, list[str]]:
    if not runtime_apk.is_file():
        raise BuildError(f"运行时 APK 不存在: {runtime_apk}")
    warnings: list[str] = []
    if runtime_apk.suffix.lower() != ".apk":
        raise BuildError(f"运行时文件不是 APK: {runtime_apk}")
    try:
        with zipfile.ZipFile(runtime_apk) as zf:
            names = set(zf.namelist())
    except zipfile.BadZipFile as exc:
        raise BuildError(f"运行时 APK 不是有效 ZIP: {runtime_apk}") from exc
    if "classes.dex" not in names:
        raise BuildError("运行时 APK 缺 classes.dex，可能不是可用的 OnscripterYuri APK。")
    if not any(
        name.endswith("/libonsyuri.so") and name.startswith("lib/")
        for name in names
    ):
        raise BuildError("运行时 APK 缺 libonsyuri.so，无法作为 NScripter 引擎。")
    digest = _sha256_file(runtime_apk)
    if digest == ONSYURI_TESTED_SHA256:
        warnings.append(
            f"使用已验证的 OnscripterYuri {ONSYURI_VERSION} 运行时；请遵守 GPLv2。"
        )
    else:
        warnings.append(
            "运行时 APK 不是已验证的 OnscripterYuri "
            f"{ONSYURI_VERSION}（SHA256 不同）；可能仍可用，但需要真机回归。"
        )
    return digest, warnings


def _append_launcher_dex(apk: Path, dex: Path, log) -> str:
    with zipfile.ZipFile(apk) as zf:
        names = set(zf.namelist())
    index = 2
    while f"classes{index}.dex" in names:
        index += 1
    target = f"classes{index}.dex"
    log.write(f"\n+ 注入启动器 dex: {target}\n")
    with zipfile.ZipFile(apk, "a", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.write(dex, target)
    return target


def _ensure_keystore(tools: AndroidToolchain, keystore: Path, log, work: Path) -> None:
    if keystore.is_file():
        return
    keystore.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            str(tools.keytool),
            "-genkeypair",
            "-noprompt",
            "-keystore",
            str(keystore),
            "-alias",
            "galport",
            "-storepass",
            DEFAULT_KEY_PASSWORD,
            "-keypass",
            DEFAULT_KEY_PASSWORD,
            "-keyalg",
            "RSA",
            "-keysize",
            "2048",
            "-validity",
            "10000",
            "-dname",
            "CN=GalPort Standalone,O=GalPort,C=US",
        ],
        work,
        log,
        "生成本地调试签名密钥",
    )


def _sum_dir(directory: Path) -> tuple[int, int]:
    files = 0
    total = 0
    for path in directory.rglob("*"):
        if path.is_file():
            files += 1
            total += path.stat().st_size
    return files, total


def _write_config(
    decoded: Path,
    *,
    game_id: str,
    game_name: str,
    encoding: str,
    required_bytes: int,
    data_version: str,
) -> None:
    config_dir = decoded / "assets" / "galport"
    config_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        "game_id=" + _property_value(game_id),
        "game_name=" + _property_value(game_name),
        "encoding=" + _property_value(encoding),
        "required_bytes=" + str(required_bytes),
        "data_version=" + _property_value(data_version),
    ]
    (config_dir / "config.properties").write_text(
        "\n".join(lines) + "\n",
        encoding="utf-8",
    )


def build_standalone_nscripter(
    resolved: ResolvedInput,
    detection: DetectionResult,
    plan: PortPlan,
    tools: AndroidToolchain,
    runtime_apk: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    *,
    name: str | None = None,
    label: str | None = None,
    encoding: str = "gbk",
    package_name: str | None = None,
    font_path: str | os.PathLike[str] | None = None,
    rights_ok: bool = False,
    keystore: str | os.PathLike[str] | None = None,
) -> StandaloneResult:
    """Build a signed standalone APK for an NScripter game."""

    if not rights_ok:
        raise BuildError(
            "需要确认移植授权：请加上 --ack-rights，并确认你有权移植这个游戏。"
        )
    if detection.engine != "nscripter" or not plan.can_stage:
        raise BuildError(
            f"当前引擎 {detection.label} 暂不支持单游戏 APK 封装；"
            "目前只支持 NScripter / OnscripterYuri。"
        )
    encoding = encoding.lower()
    if encoding not in {"gbk", "sjis", "utf8"}:
        raise BuildError("encoding 只能是 gbk、sjis 或 utf8。")
    runtime_path = Path(runtime_apk).expanduser().resolve()
    runtime_digest, warnings = _validate_runtime(runtime_path)

    output_path = Path(output_dir).expanduser()
    if not output_path.is_absolute():
        output_path = (Path.cwd() / output_path).resolve()
    else:
        output_path = output_path.resolve()
    if output_path == resolved.root or resolved.root in output_path.parents:
        raise BuildError("输出目录不能位于游戏源目录内。")
    if output_path.exists() and not output_path.is_dir():
        raise BuildError(f"输出路径不是目录: {output_path}")

    work = _make_work_dir()
    log = None
    try:
        stage_result = stage_game(
            resolved,
            detection,
            plan,
            work / "stage",
            name=name,
            rights_ok=True,
        )
        game_dir = Path(stage_result.game_dir)
        game_name = stage_result.name
        game_label = label or game_name
        package = _validate_package(package_name or _default_package(game_name))
        if font_path:
            source_font = Path(font_path).expanduser().resolve()
            if not source_font.is_file():
                raise BuildError(f"指定的字体不存在: {source_font}")
            if source_font.suffix.lower() not in {".ttf", ".otf", ".ttc"}:
                raise BuildError("--font 需要 .ttf/.otf/.ttc 字体文件。")
            shutil.copy2(source_font, game_dir / "default.ttf")
            warnings.append(
                f"已用指定字体覆盖 default.ttf: {source_font.name}；请确认字体授权。"
            )
        font_file = game_dir / "default.ttf"
        if font_file.is_file() and _font_has_unicode_cmap(font_file) is False:
            warnings.append(
                "default.ttf 没有 Unicode cmap（旧式 GBK 字体），Android 端可能显示为方框；"
                "请用 --font 指定 Unicode 中文字体。"
            )
        final_apk = output_path / f"{game_name}-standalone.apk"
        if final_apk.exists():
            raise BuildError(
                f"输出 APK 已存在: {final_apk}\n"
                "请换一个输出目录，或手动删除旧 APK 后重试。"
            )
        output_path.mkdir(parents=True, exist_ok=True)
        log_path = output_path / f"{game_name}-standalone.log"
        log = log_path.open("w", encoding="utf-8", errors="replace")

        file_count, required_bytes = _sum_dir(game_dir)
        log.write(f"GalPort standalone build log\n")
        log.write(f"game: {game_name}\n")
        log.write(f"label: {game_label}\n")
        log.write(f"package: {package}\n")
        log.write(f"encoding: {encoding}\n")
        log.write(f"files: {file_count}\n")
        log.write(f"bytes: {required_bytes}\n")
        log.write(f"runtime: {runtime_path}\n")
        log.write(f"runtime_sha256: {runtime_digest}\n")
        log.write(f"work: {work}\n")
        for warning in warnings:
            log.write(f"warning: {warning}\n")

        runtime_copy = work / "runtime.apk"
        shutil.copy2(runtime_path, runtime_copy)
        decoded = work / "decoded"
        frames = work / "frames"
        frames.mkdir(parents=True, exist_ok=True)

        java_base = [
            str(tools.java),
            f"-Djava.io.tmpdir={work}",
            "-jar",
            str(tools.apktool_jar),
        ]
        _run(
            java_base
            + [
                "d",
                str(runtime_copy),
                "-o",
                str(decoded),
                "-f",
                "--frame-path",
                str(frames),
            ],
            work,
            log,
            "解包 OnscripterYuri 运行时",
        )

        template = MANIFEST_TEMPLATE.read_text(encoding="utf-8")
        manifest = template.replace("{{PACKAGE}}", package).replace(
            "{{LABEL}}", _xml_attr(game_label)
        )
        (decoded / "AndroidManifest.xml").write_text(manifest, encoding="utf-8")

        assets_root = decoded / "assets"
        assets_root.mkdir(parents=True, exist_ok=True)
        target_galport = assets_root / "galport"
        if target_galport.exists():
            shutil.rmtree(target_galport)
        target_game = target_galport / "game"
        shutil.copytree(game_dir, target_game)

        data_version = datetime.now().strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(2)
        _write_config(
            decoded,
            game_id=package,
            game_name=game_label,
            encoding=encoding,
            required_bytes=required_bytes,
            data_version=data_version,
        )

        unsigned = work / "unsigned.apk"
        _run(
            java_base
            + [
                "b",
                str(decoded),
                "-o",
                str(unsigned),
                "--frame-path",
                str(frames),
            ],
            work,
            log,
            "重打包单游戏 APK",
        )
        _append_launcher_dex(unsigned, LAUNCHER_DEX, log)

        aligned = work / "aligned.apk"
        _run(
            [str(tools.zipalign), "-f", "4", str(unsigned), str(aligned)],
            work,
            log,
            "zipalign",
        )

        key_store = (
            Path(keystore).expanduser().resolve()
            if keystore
            else Path.home() / ".galport" / "standalone.keystore"
        )
        _ensure_keystore(tools, key_store, log, work)

        signed = work / "signed.apk"
        apksigner = [
            str(tools.java),
            f"-Djava.io.tmpdir={work}",
            "-jar",
            str(tools.apksigner_jar),
        ]
        _run(
            apksigner
            + [
                "sign",
                "--ks",
                str(key_store),
                "--ks-pass",
                "pass:" + DEFAULT_KEY_PASSWORD,
                "--key-pass",
                "pass:" + DEFAULT_KEY_PASSWORD,
                "--out",
                str(signed),
                str(aligned),
            ],
            work,
            log,
            "签名 APK",
        )
        _run(
            apksigner + ["verify", "--verbose", "--print-certs", str(signed)],
            work,
            log,
            "验证 APK 签名",
        )

        shutil.copy2(signed, final_apk)
        apk_bytes = final_apk.stat().st_size
        apk_sha256 = _sha256_file(final_apk)
        (final_apk.with_name(final_apk.name + ".sha256")).write_text(
            f"{apk_sha256}  {final_apk.name}\n",
            encoding="utf-8",
        )
        log.write(f"\nFINAL_APK: {final_apk}\n")
        log.write(f"FINAL_SHA256: {apk_sha256}\n")

        warnings.extend(
            [
                "APK 使用本地调试签名密钥，仅建议自用；公开分发前请换成正式签名并处理授权。",
                f"首次启动会把约 {required_bytes / (1024 * 1024):.1f} MB 游戏数据解压到应用专属目录，请预留空间。",
                "游戏数据来自原游戏目录；本工具不授予游戏、汉化、字体、音乐或语音的再分发权。",
            ]
        )
        if not font_path and not any("Unicode cmap" in warning for warning in warnings):
            warnings.append(
                "如果中文显示为方框，说明游戏原字体可能不是 Unicode cmap；"
                "请用 --font 指定一个可用的 Unicode 中文字体。"
            )
        return StandaloneResult(
            engine="nscripter",
            route_id="onscripter-yuri-standalone",
            success=True,
            package_name=package,
            label=game_label,
            apk_path=str(final_apk),
            apk_bytes=apk_bytes,
            apk_sha256=apk_sha256,
            log_path=str(log_path),
            runtime_apk=str(runtime_path),
            runtime_sha256=runtime_digest,
            warnings=warnings,
        )
    except (BuildError, StagingError):
        if log is not None:
            log.write("\n[BUILD FAILED]\n")
        raise
    except Exception as exc:
        if log is not None:
            log.write(f"\n[UNEXPECTED ERROR] {type(exc).__name__}: {exc}\n")
        raise
    finally:
        if log is not None:
            log.close()
        shutil.rmtree(work, ignore_errors=True)
