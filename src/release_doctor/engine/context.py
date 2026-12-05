"""Controlled execution context passed to diagnostic modules."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from release_doctor.domain.models import HostInfo, ProjectProfile, TargetSpec
from release_doctor.io.limits import Limits
from release_doctor.io.redaction import Redactor


@dataclass(frozen=True, slots=True)
class AuditOptions:
    verbose: bool = False
    debug: bool = False
    exclude_globs: tuple[str, ...] = ()
    exclude_dirs: tuple[str, ...] = ()


class Deadline:
    """Cooperative audit deadline based on a monotonic clock."""

    __slots__ = ("_clock", "_started", "_timeout")

    def __init__(
        self,
        timeout_seconds: float,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        self._timeout = timeout_seconds
        self._clock = clock
        self._started = clock()

    @property
    def elapsed_seconds(self) -> float:
        return self._clock() - self._started

    @property
    def remaining_seconds(self) -> float:
        return max(0.0, self._timeout - self.elapsed_seconds)

    def expired(self) -> bool:
        return self.elapsed_seconds >= self._timeout


@dataclass(frozen=True, slots=True)
class DiagnosticContext:
    """Read-only inputs available to every diagnostic module.

    Creating a context performs no target-project execution and no file
    traversal. Paths are resolved by the CLI before construction.
    """

    project_root: Path
    profile: ProjectProfile
    host: HostInfo
    target: TargetSpec
    limits: Limits
    options: AuditOptions
    deadline: Deadline
    redactor: Redactor
    artifact_root: Path | None = None
    installer_path: Path | None = None

    def __post_init__(self) -> None:
        if not self.project_root.is_absolute():
            raise ValueError("project_root must be absolute")
        if not self.project_root.is_dir():
            raise ValueError("project_root must be an existing directory")
        if self.artifact_root is not None and (
            not self.artifact_root.is_absolute() or not self.artifact_root.is_dir()
        ):
            raise ValueError("artifact_root must be an absolute existing directory")
        if self.installer_path is not None and (
            not self.installer_path.is_absolute() or not self.installer_path.is_file()
        ):
            raise ValueError("installer_path must be an absolute existing file")
