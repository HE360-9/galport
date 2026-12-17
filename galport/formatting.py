"""Plain-text renderers used by the CLI and the Tk GUI."""

from __future__ import annotations

import os
import shlex
import subprocess

from .models import BuildResult, ScanResult, StageResult, StandaloneResult

_BUILD_SUPPORT_LABELS = {
    "command": "命令",
    "runtime": "运行时",
    "planned": "规划中",
    "source-required": "需源码",
    "unsupported": "不支持",
}


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            result.append(item)
    return result


def format_scan(result: ScanResult) -> str:
    detection = result.detection
    plan = result.plan
    lines: list[str] = [
        "GalPort - PC Galgame 安卓路线分析",
        "=" * 56,
        f"输入: {result.input_path}",
    ]
    if result.resolved_target and result.resolved_target != result.input_path:
        lines.append(f"目标: {result.resolved_target}")
    lines.append(f"根目录: {result.root}")
    lines.append("")
    variant = detection.variant or "未识别版本"
    lines.append(
        f"引擎: {detection.label}  |  版本/分支: {variant}  |  置信度: {detection.confidence:.2f}"
    )
    if detection.ambiguous:
        lines.append("注意: 候选引擎特征接近，建议人工确认。")
    lines.append("")
    lines.append("候选引擎:")
    for candidate in detection.candidates:
        candidate_variant = f" ({candidate.variant})" if candidate.variant else ""
        lines.append(
            f"  - {candidate.label}  {candidate.score:.2f}{candidate_variant}"
        )
    if detection.evidence:
        lines.append("")
        lines.append("命中证据:")
        for evidence in detection.evidence:
            lines.append(f"  +{evidence.weight:.2f}  {evidence.detail}")
    lines.append("")
    lines.append(f"推荐路线: {plan.title}")
    lines.append(f"运行时: {plan.runtime}")
    lines.append(f"摘要: {plan.summary}")
    lines.append(
        "工作量: "
        + plan.effort
        + "  |  构建支持: "
        + _BUILD_SUPPORT_LABELS.get(plan.build_support, plan.build_support)
        + "  |  单游戏 APK: "
        + plan.standalone
    )
    if plan.required_tools:
        lines.append("所需工具: " + "、".join(plan.required_tools))
    if plan.steps:
        lines.append("")
        lines.append("执行步骤:")
        for index, step in enumerate(plan.steps, start=1):
            lines.append(f"  {index}. {step}")
    warnings = _unique(list(detection.warnings) + list(plan.warnings))
    if warnings:
        lines.append("")
        lines.append("警告:")
        for warning in warnings:
            lines.append(f"  ! {warning}")
    if plan.can_stage:
        lines.append("")
        lines.append("下一步（生成安卓数据目录）:")
        lines.append(
            f'  galport prepare "{result.input_path}" '
            '--output "<输出目录>" --ack-rights'
        )
    return "\n".join(lines)


def format_stage(result: StageResult) -> str:
    lines = [
        "GalPort - 安卓数据目录已生成",
        "=" * 56,
        f"游戏名: {result.name}",
        f"输出根目录: {result.output_root}",
        f"安卓游戏目录: {result.game_dir}",
        f"引擎: {result.engine}",
        f"路线: {result.route_id}",
        f"已复制文件: {result.copied_files}",
        f"已复制体积: {result.copied_bytes / (1024 * 1024):.1f} MB",
    ]
    if result.font_source:
        lines.append(f"字体来源: {result.font_source}")
    if result.font_target:
        lines.append(f"安卓字体: {result.font_target}")
    if result.archive_path:
        archive_size = (result.archive_bytes or 0) / (1024 * 1024)
        lines.append(f"ZIP 压缩包: {result.archive_path}")
        lines.append(f"ZIP 大小: {archive_size:.1f} MB")
        if result.archive_sha256:
            lines.append(f"ZIP SHA256: {result.archive_sha256}")
    if result.warnings:
        lines.append("")
        lines.append("警告:")
        for warning in result.warnings:
            lines.append(f"  ! {warning}")
    lines.append("")
    if result.engine == "nscripter":
        lines.append("下一步: 安装 OnscripterYuri，把上面的安卓游戏目录复制到手机后测试。")
    elif result.engine == "kirikiri":
        lines.append("下一步: 安装 Krkr2，把上面的安卓游戏目录复制到手机后测试。")
    else:
        lines.append("下一步: 把上面的安卓游戏目录复制到手机后测试。")
    return "\n".join(lines)


def _format_command(command: list[str]) -> str:
    if os.name == "nt":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


def format_build(result: BuildResult) -> str:
    lines = [
        "GalPort - Android 构建结果",
        "=" * 56,
        f"引擎: {result.engine}",
        f"路线: {result.route_id}",
        f"状态: {'成功' if result.success else '失败'}"
        + ("（dry run）" if result.dry_run else ""),
        f"输出目录: {result.output_dir}",
    ]
    if result.message:
        lines.append(f"说明: {result.message}")
    if result.commands:
        lines.append("")
        lines.append("命令:")
        for command in result.commands:
            lines.append(f"  $ {_format_command(command)}")
    if result.log_path:
        lines.append("")
        lines.append(f"构建日志: {result.log_path}")
    if result.artifacts:
        lines.append("")
        lines.append("构建产物:")
        for artifact in result.artifacts:
            lines.append(
                f"  - {artifact.path}  "
                f"({artifact.size_bytes / (1024 * 1024):.1f} MB, {artifact.kind.upper()})"
            )
            lines.append(f"    SHA256: {artifact.sha256}")
    return "\n".join(lines)


def format_standalone(result: StandaloneResult) -> str:
    lines = [
        "GalPort - 单游戏 APK 已生成",
        "=" * 56,
        f"引擎: {result.engine}",
        f"APK: {result.apk_path}",
        f"大小: {result.apk_bytes / (1024 * 1024):.1f} MB",
        f"包名: {result.package_name}",
        f"应用名: {result.label}",
        f"SHA256: {result.apk_sha256}",
        f"构建日志: {result.log_path}",
    ]
    if result.runtime_apk:
        lines.append(f"运行时: {result.runtime_apk}")
    if result.warnings:
        lines.append("")
        lines.append("警告:")
        for warning in result.warnings:
            lines.append(f"  ! {warning}")
    return "\n".join(lines)


def engine_matrix() -> str:
    rows = [
        ("Ren'Py", "Ren'Py 官方 Android 构建", "稳定", "自动命令"),
        ("NScripter", "OnscripterYuri 运行时", "可用", "数据目录 / 单 APK"),
        ("KiriKiri", "Krkr2 运行时", "可用", "生成安卓数据目录"),
        ("TyranoScript", "Capacitor/WebView", "规划中", "封装"),
        ("Unity", "Unity Android Build Support", "需源码", "手动/命令"),
        ("RPG Maker MV/MZ", "WebView/Capacitor", "规划中", "封装"),
    ]
    lines = [
        "引擎识别与安卓路线",
        "=" * 56,
        f"{'引擎':<16}{'安卓路线':<28}{'状态':<8}后续",
        "-" * 56,
    ]
    for engine, route, status, next_step in rows:
        lines.append(f"{engine:<16}{route:<28}{status:<8}{next_step}")
    return "\n".join(lines)
