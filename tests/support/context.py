"""Context and filesystem helpers for tests."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from release_doctor.domain.enums import HostOS, TargetSource
from release_doctor.domain.models import HostInfo, ProjectProfile, TargetSpec
from release_doctor.engine.context import AuditOptions, Deadline, DiagnosticContext
from release_doctor.io.limits import Limits
from release_doctor.io.redaction import PatternRedactor


def make_context(
    project_root: Path,
    *,
    capabilities: dict[str, bool] | None = None,
    target: TargetSpec | None = None,
    timeout_seconds: float = 30.0,
    host_os: HostOS = HostOS.LINUX,
    arch: str = "x86_64",
    artifact_root: Path | None = None,
    installer_path: Path | None = None,
) -> DiagnosticContext:
    default_capabilities = {
        "HOST_LINUX": host_os is HostOS.LINUX,
        "HOST_WINDOWS": host_os is HostOS.WINDOWS,
        "HOST_MACOS": host_os is HostOS.MACOS,
        "SIGNTOOL": False,
        "WINVERIFYTRUST": host_os is HostOS.WINDOWS,
        "MSITOOLS": False,
        "SEVENZIP": False,
        "PE_PARSER": True,
    }
    host = HostInfo(
        os=host_os,
        arch=arch,
        python_version="3.11.9",
        capabilities=capabilities or default_capabilities,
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
        redactor=PatternRedactor(),
        artifact_root=artifact_root,
        installer_path=installer_path,
    )


def snapshot_tree(root: Path) -> Sequence[tuple[str, int]]:
    return tuple(
        sorted(
            (str(path.relative_to(root)), path.stat().st_size)
            for path in root.rglob("*")
            if path.is_file()
        )
    )
