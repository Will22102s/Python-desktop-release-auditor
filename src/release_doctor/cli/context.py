"""Shared CLI context construction."""

from __future__ import annotations

from pathlib import Path

from release_doctor.domain.errors import InputError
from release_doctor.domain.models import ProjectProfile
from release_doctor.engine.context import AuditOptions, Deadline, DiagnosticContext
from release_doctor.io.limits import Limits
from release_doctor.io.redaction import NoopRedactor
from release_doctor.platform.capabilities import detect_host
from release_doctor.platform.targets import parse_target


def create_context(
    *,
    root: Path,
    target_raw: str | None,
    artifact_root: Path | None = None,
    installer_path: Path | None = None,
    verbose: bool = False,
) -> DiagnosticContext:
    try:
        target = parse_target(target_raw)
    except ValueError as exc:
        raise InputError(str(exc)) from exc
    limits = Limits()
    return DiagnosticContext(
        project_root=root,
        profile=ProjectProfile(project_root=".", name=root.name),
        host=detect_host(),
        target=target,
        limits=limits,
        options=AuditOptions(verbose=verbose),
        deadline=Deadline(limits.audit_timeout_seconds),
        redactor=NoopRedactor(),
        artifact_root=artifact_root,
        installer_path=installer_path,
    )
