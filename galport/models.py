"""Data models shared by the detector, planner, CLI and GUI."""

from __future__ import annotations

from dataclasses import dataclass, field


ENGINE_LABELS: dict[str, str] = {
    "renpy": "Ren'Py",
    "nscripter": "NScripter / ONScripter",
    "kirikiri": "KiriKiri",
    "tyrano": "TyranoScript",
    "unity": "Unity",
    "rpgmaker": "RPG Maker MV/MZ",
    "artemis": "Artemis",
    "siglus": "SiglusEngine / RealLive / AVG32",
    "fvp": "FVP",
    "cmvs": "CMVS",
    "system35": "AliceSoft System35",
    "system4": "AliceSoft System4",
    "systemnnn": "SystemNNN",
    "bgi": "Ethornell / BGI",
    "yuris": "YU-RIS",
    "catsystem2": "CatSystem2",
    "minori": "Minori",
    "shiinario": "ShiinaRio",
    "age": "AGE",
    "livemaker": "LiveMaker",
    "unknown": "未知引擎",
}

ENGINE_ORDER: tuple[str, ...] = (
    "renpy",
    "nscripter",
    "kirikiri",
    "tyrano",
    "unity",
    "rpgmaker",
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
    "livemaker",
)


@dataclass(frozen=True)
class EngineEvidence:
    """One piece of evidence that contributed to an engine score."""

    code: str
    label: str
    weight: float
    detail: str
    kind: str = "file"

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "label": self.label,
            "weight": round(self.weight, 2),
            "detail": self.detail,
            "kind": self.kind,
        }


@dataclass
class EngineCandidate:
    """A scored engine hypothesis."""

    engine: str
    score: float
    evidence: list[EngineEvidence] = field(default_factory=list)
    variant: str | None = None

    @property
    def label(self) -> str:
        return ENGINE_LABELS.get(self.engine, self.engine)

    def to_dict(self) -> dict:
        return {
            "engine": self.engine,
            "label": self.label,
            "confidence": round(self.score, 2),
            "variant": self.variant,
            "evidence": [e.to_dict() for e in self.evidence],
        }


@dataclass
class DetectionResult:
    """Result of scanning a game directory."""

    input_path: str
    root: str
    engine: str
    variant: str | None
    confidence: float
    evidence: list[EngineEvidence] = field(default_factory=list)
    candidates: list[EngineCandidate] = field(default_factory=list)
    ambiguous: bool = False
    warnings: list[str] = field(default_factory=list)

    @property
    def label(self) -> str:
        return ENGINE_LABELS.get(self.engine, self.engine)

    def to_dict(self) -> dict:
        return {
            "input": self.input_path,
            "root": self.root,
            "engine": self.engine,
            "label": self.label,
            "variant": self.variant,
            "confidence": round(self.confidence, 2),
            "ambiguous": self.ambiguous,
            "warnings": list(self.warnings),
            "evidence": [e.to_dict() for e in self.evidence],
            "candidates": [c.to_dict() for c in self.candidates],
        }


@dataclass
class PortPlan:
    """Human-readable and machine-readable Android route for a game."""

    route_id: str
    title: str
    runtime: str
    summary: str
    effort: str
    build_support: str
    standalone: str
    can_stage: bool
    steps: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    required_tools: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "route_id": self.route_id,
            "title": self.title,
            "runtime": self.runtime,
            "summary": self.summary,
            "effort": self.effort,
            "build_support": self.build_support,
            "standalone": self.standalone,
            "can_stage": self.can_stage,
            "required_tools": list(self.required_tools),
            "steps": list(self.steps),
            "warnings": list(self.warnings),
        }


@dataclass
class ScanResult:
    """Everything produced by scanning one input path."""

    input_path: str
    resolved_target: str
    root: str
    detection: DetectionResult
    plan: PortPlan

    def to_dict(self) -> dict:
        return {
            "input": self.input_path,
            "resolved_target": self.resolved_target,
            "root": self.root,
            "detection": self.detection.to_dict(),
            "plan": self.plan.to_dict(),
        }


@dataclass
class StageResult:
    """Result of creating an Android-friendly data directory."""

    name: str
    output_root: str
    game_dir: str
    engine: str
    route_id: str
    copied_files: int
    copied_bytes: int
    font_source: str | None
    font_target: str | None
    archive_path: str | None = None
    archive_bytes: int | None = None
    archive_sha256: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "output_root": self.output_root,
            "game_dir": self.game_dir,
            "engine": self.engine,
            "route_id": self.route_id,
            "copied_files": self.copied_files,
            "copied_bytes": self.copied_bytes,
            "font_source": self.font_source,
            "font_target": self.font_target,
            "archive_path": self.archive_path,
            "archive_bytes": self.archive_bytes,
            "archive_sha256": self.archive_sha256,
            "warnings": list(self.warnings),
        }


@dataclass
class BuildOptions:
    """Options shared by build-capable backends."""

    output_dir: str
    renpy_sdk: str | None = None
    bundle: bool = False
    install: bool = False
    launch: bool = False
    dry_run: bool = False
    rights_ok: bool = False


@dataclass
class BuildArtifact:
    """One APK/AAB artifact produced by an official build tool."""

    path: str
    kind: str
    size_bytes: int
    sha256: str

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "kind": self.kind,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
        }


@dataclass
class StandaloneResult:
    """Result of building a standalone single-game APK."""

    engine: str
    route_id: str
    success: bool
    package_name: str
    label: str
    apk_path: str
    apk_bytes: int
    apk_sha256: str
    log_path: str
    runtime_apk: str | None = None
    runtime_sha256: str | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "engine": self.engine,
            "route_id": self.route_id,
            "success": self.success,
            "package_name": self.package_name,
            "label": self.label,
            "apk_path": self.apk_path,
            "apk_bytes": self.apk_bytes,
            "apk_sha256": self.apk_sha256,
            "log_path": self.log_path,
            "runtime_apk": self.runtime_apk,
            "runtime_sha256": self.runtime_sha256,
            "warnings": list(self.warnings),
        }


@dataclass
class BuildResult:
    """Result of an engine-specific Android build attempt."""

    engine: str
    route_id: str
    success: bool
    dry_run: bool
    output_dir: str
    commands: list[list[str]] = field(default_factory=list)
    log_path: str | None = None
    artifacts: list[BuildArtifact] = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict:
        return {
            "engine": self.engine,
            "route_id": self.route_id,
            "success": self.success,
            "dry_run": self.dry_run,
            "output_dir": self.output_dir,
            "commands": [list(command) for command in self.commands],
            "log_path": self.log_path,
            "artifacts": [artifact.to_dict() for artifact in self.artifacts],
            "message": self.message,
        }
