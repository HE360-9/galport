"""Runtime-data backends for NScripter and KiriKiri."""

from __future__ import annotations

from pathlib import Path

from ..errors import BuildError
from ..models import BuildOptions, BuildResult, StageResult
from ..staging import stage_game, stage_tyranor
from .base import Backend, BackendContext


class RuntimeDataBackend(Backend):
    """A backend that produces data for an existing Android runtime app."""

    can_stage = True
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
        return stage_game(
            context.resolved,
            context.detection,
            context.plan,
            output_root,
            name=name,
            rights_ok=rights_ok,
            zip_output=zip_output,
        )

    def build(self, context: BackendContext, options: BuildOptions) -> BuildResult:
        raise BuildError(
            f"{self.display_name} 目前只支持生成运行时数据目录；"
            "单游戏 APK 需要后续的封装后端。"
        )


class NScripterBackend(RuntimeDataBackend):
    engine = "nscripter"
    route_id = "onscripter-yuri"
    display_name = "OnscripterYuri"


class KiriKiriBackend(RuntimeDataBackend):
    engine = "kirikiri"
    route_id = "krkr2-runtime"
    display_name = "Krkr2"


class TyranorBackend(RuntimeDataBackend):
    """Data packager for engines covered by the Tyranor-Next external app."""

    route_id = "tyranor-next"

    def __init__(self, engine_id: str, display_name: str) -> None:
        self.engine = engine_id
        self.display_name = display_name

    def prepare(
        self,
        context: BackendContext,
        output_root: str | Path,
        *,
        name: str | None = None,
        rights_ok: bool = False,
        zip_output: bool = False,
    ) -> StageResult:
        return stage_tyranor(
            context.resolved,
            context.detection,
            context.plan,
            output_root,
            name=name,
            rights_ok=rights_ok,
            zip_output=zip_output,
        )
