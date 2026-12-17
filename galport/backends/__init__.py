"""Backend plugin registry.

Backends are keyed by engine id. Third-party code can call
``register_backend`` to add or replace an engine adapter without changing the
detector, planner or CLI.
"""

from __future__ import annotations

from ..models import ENGINE_LABELS
from ..runtime_catalog import TYRANOR_ENGINES
from .base import Backend, BackendContext, UnsupportedBackend
from .renpy import RenPyBackend
from .runtime import KiriKiriBackend, NScripterBackend, TyranorBackend

_BACKENDS: dict[str, Backend] = {}


def register_backend(backend: Backend, *, replace: bool = False) -> None:
    """Register a backend instance for its engine id."""

    if not backend.engine:
        raise ValueError("backend.engine must not be empty")
    if not backend.route_id:
        raise ValueError("backend.route_id must not be empty")
    if backend.engine in _BACKENDS and not replace:
        raise ValueError(f"backend already registered for {backend.engine}")
    _BACKENDS[backend.engine] = backend


def get_backend(engine: str) -> Backend | None:
    return _BACKENDS.get(engine)


def all_backends() -> dict[str, Backend]:
    return dict(_BACKENDS)


for _backend in (RenPyBackend(), NScripterBackend(), KiriKiriBackend()):
    register_backend(_backend)

for _engine in sorted(TYRANOR_ENGINES):
    register_backend(
        TyranorBackend(
            _engine,
            f"Tyranor-Next / {ENGINE_LABELS.get(_engine, _engine)}",
        )
    )


__all__ = [
    "Backend",
    "BackendContext",
    "UnsupportedBackend",
    "all_backends",
    "get_backend",
    "register_backend",
]
