"""Context and filesystem helpers for tests."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from release_doctor.domain.enums import HostOS, TargetSource
from release_doctor.domain.models import HostInfo, ProjectProfile, TargetSpec
from release_doctor.engine.context import AuditOptions, Deadline, DiagnosticContext
from release_doctor.io.limits import Limits
from release_doctor.io.redaction import NoopRedactor


def make_context(
    project_root: Path,
    *,
    capabilities: dict[str, bool] | None = None,
    target: TargetSpec | None = None,
    timeout_seconds: float = 30.0,
) -> DiagnosticContext:
    host = HostInfo(
        os=HostOS.LINUX,
        arch="x86_64",
        python_version="3.11.9",
        capabilities=capabilities
        or {
            "HOST_LINUX": True,
            "HOST_WINDOWS": False,
            "HOST_MACOS": False,
            "SIGNTOOL": False,
            "WINVERIFYTRUST": False,
            "MSITOOLS": False,
            "SEVENZIP": False,
            "PE_PARSER": True,
        },
    )
    return DiagnosticContext(
        project_root=project_root,
        profile=ProjectProfile(project_root=".", name=project_root.name),
        host=host,
        target=target
        or TargetSpec(
            id="unknown",
            os=HostOS.UNKNOWN,
            arch="unknown",
            source=TargetSource.UNKNOWN,
        ),
        limits=Limits(),
        options=AuditOptions(),
        deadline=Deadline(timeout_seconds),
        redactor=NoopRedactor(),
    )


def snapshot_tree(root: Path) -> Sequence[tuple[str, int]]:
    return tuple(
        sorted(
            (str(path.relative_to(root)), path.stat().st_size)
            for path in root.rglob("*")
            if path.is_file()
        )
    )
