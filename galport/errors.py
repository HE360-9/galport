"""Exceptions used by GalPort."""

from __future__ import annotations


class GalPortError(Exception):
    """Base class for expected, user-facing errors."""


class InputError(GalPortError):
    """The input path is missing or cannot be resolved."""


class StagingError(GalPortError):
    """The game data cannot be staged safely."""


class BuildError(GalPortError):
    """An Android build could not be started or completed."""
