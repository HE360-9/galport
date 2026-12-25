"""Ren'Py official Android build backend."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..errors import BuildError, StagingError
from ..models import (
    BuildArtifact,
    BuildOptions,
    BuildResult,
    StageResult,
)
from .base import Backend, BackendContext


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_sdk(options: BuildOptions) -> Path:
    value = options.renpy_sdk or os.environ.get("GALPORT_RENPY_SDK")
    if not value:
        raise BuildError(
            "未指定 Ren'Py SDK。请使用 --renpy-sdk <SDK目录>，"
            "或设置环境变量 GALPORT_RENPY_SDK。"
        )
    sdk = Path(value).expanduser()
    if not sdk.is_absolute():
        sdk = (Path.cwd() / sdk).resolve()
    else:
        sdk = sdk.resolve()
    if not sdk.is_dir():
        raise BuildError(f"Ren'Py SDK 目录不存在: {sdk}")
    return sdk


def _executable(sdk: Path) -> Path:
    names = ("renpy.exe",) if os.name == "nt" else ("renpy.sh",)
    for name in names:
        candidate = sdk / name
        if candidate.is_file():
            return candidate
    raise BuildError(
        f"在 {sdk} 中没有找到 {' / '.join(names)}；"
        "请确认这是 Ren'Py SDK 根目录，而不是游戏发行目录。"
    )


def _preflight(context: BackendContext, sdk: Path) -> Path:
    root = context.resolved.root
    if not (root / "game").is_dir():
        raise BuildError(f"项目目录下没有 game/：{root}")
    if not (sdk / "launcher").is_dir():
        raise BuildError(
            f"{sdk} 缺少 launcher/ 目录，不像是完整的 Ren'Py SDK。"
        )
    if not (sdk / "rapt").is_dir():
        raise BuildError(
            "Ren'Py SDK 中没有 rapt/ 目录，Android 打包工具尚未安装。"
            "请先打开 Ren'Py Launcher → Android → Install SDK / 获取 RAPT。"
        )
    if not any(
        (root / name).is_file() for name in ("android.json", ".android.json")
    ):
        raise BuildError(
            "这个 Ren'Py 项目还没有 Android 配置（android.json / .android.json）。"
            "请先在 Launcher 的 Android 页面点击 Configure，设置包名和版本。"
        )
    return root


def _artifact_snapshot(output_dir: Path) -> dict[Path, tuple[int, int]]:
    snapshot: dict[Path, tuple[int, int]] = {}
    if not output_dir.is_dir():
        return snapshot
    for path in output_dir.iterdir():
        if path.is_file() and path.suffix.lower() in {".apk", ".aab"}:
            stat = path.stat()
            snapshot[path] = (stat.st_mtime_ns, stat.st_size)
    return snapshot


def _artifacts(
    output_dir: Path, before: dict[Path, tuple[int, int]] | None = None
) -> list[BuildArtifact]:
    result: list[BuildArtifact] = []
    for path in sorted(output_dir.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file() or path.suffix.lower() not in {".apk", ".aab"}:
            continue
        stat = path.stat()
        if before is not None and before.get(path) == (stat.st_mtime_ns, stat.st_size):
            # Old artifact from a previous build; do not present it as new.
            continue
        result.append(
            BuildArtifact(
                path=str(path),
                kind=path.suffix.lower().lstrip("."),
                size_bytes=stat.st_size,
                sha256=_sha256(path),
            )
        )
    return result


class RenPyBackend(Backend):
    engine = "renpy"
    route_id = "renpy-official"
    display_name = "Ren'Py"
    can_stage = False
    can_build = True

    def prepare(
        self,
        context: BackendContext,
        output_root: str | Path,
        *,
        name: str | None = None,
        rights_ok: bool = False,
        zip_output: bool = False,
    ) -> StageResult:
        raise StagingError(
            "Ren'Py 项目不需要 Android 运行时数据目录；请直接构建 APK/AAB。"
        )

    def build(self, context: BackendContext, options: BuildOptions) -> BuildResult:
        if not options.rights_ok:
            raise BuildError(
                "需要确认移植授权：请加上 --ack-rights，并确认你有权移植这个游戏。"
            )
        sdk = _resolve_sdk(options)
        executable = _executable(sdk)
        root = _preflight(context, sdk)

        output_dir = Path(options.output_dir).expanduser()
        if not output_dir.is_absolute():
            output_dir = (Path.cwd() / output_dir).resolve()
        else:
            output_dir = output_dir.resolve()
        if output_dir == root or root in output_dir.parents:
            raise BuildError("输出目录不能位于 Ren'Py 项目目录内。")
        if output_dir.exists() and not output_dir.is_dir():
            raise BuildError(f"输出路径不是目录: {output_dir}")

        def build_commands(project_root: Path) -> list[list[str]]:
            commands: list[list[str]] = [
                [str(executable), str(project_root), "lint", "--error-code"],
                [
                    str(executable),
                    "launcher",
                    "android_build",
                    str(project_root),
                    "--destination",
                    str(output_dir),
                ],
            ]
            if options.bundle:
                commands[1].append("--bundle")
            if options.install or options.launch:
                commands[1].append("--install")
            if options.launch:
                commands[1].append("--launch")
            return commands

        commands = build_commands(root)

        if options.dry_run:
            return BuildResult(
                engine=self.engine,
                route_id=self.route_id,
                success=True,
                dry_run=True,
                output_dir=str(output_dir),
                commands=commands,
                log_path=None,
                artifacts=[],
                message=(
                    "Dry run：只检查配置并打印 Ren'Py 命令，没有执行构建。"
                    "正式构建会先复制到临时目录，源项目不会被修改。"
                ),
            )

        try:
            output_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise BuildError(f"无法创建输出目录: {exc}") from exc
        before_artifacts = _artifact_snapshot(output_dir)
        log_path = output_dir / "galport-renpy-build.log"

        with tempfile.TemporaryDirectory(
            prefix="galport-renpy-", ignore_cleanup_errors=True
        ) as temp:
            copy_root = Path(temp) / root.name
            try:
                # Ren'Py lint/build may create .rpyc, cache or build files. Run it
                # on a disposable copy so the user's project stays read-only.
                shutil.copytree(root, copy_root)
            except OSError as exc:
                raise BuildError(f"无法创建 Ren'Py 临时构建副本: {exc}") from exc
            commands = build_commands(copy_root)

            try:
                with log_path.open("w", encoding="utf-8", errors="replace") as log:
                    log.write(f"source project: {root}\n")
                    log.write(f"temporary build copy: {copy_root}\n")
                    for index, command in enumerate(commands):
                        log.write("$ " + " ".join(command) + "\n")
                        log.flush()
                        try:
                            proc = subprocess.run(
                                command,
                                cwd=str(sdk),
                                capture_output=True,
                                text=True,
                                encoding="utf-8",
                                errors="replace",
                            )
                        except OSError as exc:
                            log.write(f"ERROR: {exc}\n")
                            return BuildResult(
                                engine=self.engine,
                                route_id=self.route_id,
                                success=False,
                                dry_run=False,
                                output_dir=str(output_dir),
                                commands=commands[: index + 1],
                                log_path=str(log_path),
                                message=f"启动 Ren'Py 失败: {exc}",
                            )
                        if proc.stdout:
                            log.write(proc.stdout)
                        if proc.stderr:
                            log.write(proc.stderr)
                        log.write(f"\n[exit code: {proc.returncode}]\n\n")
                        log.flush()
                        if proc.returncode != 0:
                            stage = "lint" if index == 0 else "android_build"
                            return BuildResult(
                                engine=self.engine,
                                route_id=self.route_id,
                                success=False,
                                dry_run=False,
                                output_dir=str(output_dir),
                                commands=commands[: index + 1],
                                log_path=str(log_path),
                                message=f"Ren'Py {stage} 失败，退出码 {proc.returncode}。",
                            )
            except OSError as exc:
                raise BuildError(f"写入构建日志失败: {exc}") from exc

        artifacts = _artifacts(output_dir, before_artifacts)
        if not artifacts:
            return BuildResult(
                engine=self.engine,
                route_id=self.route_id,
                success=False,
                dry_run=False,
                output_dir=str(output_dir),
                commands=commands,
                log_path=str(log_path),
                message=(
                    "Ren'Py 命令成功退出，但输出目录中没有找到 .apk/.aab。"
                    "构建是在临时副本上执行的，源项目未被修改。"
                ),
            )

        return BuildResult(
            engine=self.engine,
            route_id=self.route_id,
            success=True,
            dry_run=False,
            output_dir=str(output_dir),
            commands=commands,
            log_path=str(log_path),
            artifacts=artifacts,
            message=(
                f"Ren'Py Android 构建完成，共生成 {len(artifacts)} 个产物。"
                "构建在临时副本上执行，源项目未被修改。"
            ),
        )
