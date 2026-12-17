"""Backend plugin interface.

A backend is a small engine-specific adapter. Detection and planning stay in
the core; the backend knows how to prepare data or invoke a build tool.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from ..errors import BuildError, StagingError
from ..models import (
    BuildOptions,
    BuildResult,
    DetectionResult,
    PortPlan,
    StageResult,
)
from ..shortcut import ResolvedInput


@dataclass
class BackendContext:
    """Everything a backend needs for one analyzed game."""

    resolved: ResolvedInput
    detection: DetectionResult
    plan: PortPlan


class Backend(ABC):
    """Base class for a GalPort backend plugin."""

    engine: str
    route_id: str
    display_name: str
    can_stage: bool = False
    can_build: bool = False

    @abstractmethod
    def prepare(
        self,
        context: BackendContext,
        output_root: str | Path,
        *,
        name: str | None = None,
        rights_ok: bool = False,
        zip_output: bool = False,
    ) -> StageResult:
        """Create an Android runtime data directory."""

    @abstractmethod
    def build(self, context: BackendContext, options: BuildOptions) -> BuildResult:
        """Build an installable Android package (APK/AAB)."""


class UnsupportedBackend(Backend):
    """Convenience base for planned or manual engines."""

    can_stage = False
    can_build = False

    def prepare(
        self,
        context: BackendContext,
        output_root: str | Path,
        *,
        name: str | None = None,
        rights_ok: bool = False,
        zip_output: bool = False,
    ) -> StageResult:
        raise StagingError(f"{self.display_name} 还没有数据打包后端。")

    def build(self, context: BackendContext, options: BuildOptions) -> BuildResult:
        raise BuildError(f"{self.display_name} 还没有 Android 构建后端。")
