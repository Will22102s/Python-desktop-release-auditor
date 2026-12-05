"""Immutable domain models for diagnostics and audit reports.

The field names and serialized values follow ``docs/REPORT_SCHEMA.md`` and
``schemas/report.schema.json``. Models validate their own invariants so a
malformed module result cannot silently corrupt an audit.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import PurePosixPath, PureWindowsPath

from release_doctor.domain.enums import (
    AuditMode,
    Category,
    CheckStatus,
    CompletenessStatus,
    Confidence,
    EngineStatus,
    FindingStatus,
    HostOS,
    PackagerMode,
    PolicyResult,
    ReadinessStatus,
    Severity,
    SkipReason,
    TargetSource,
)
from release_doctor.domain.errors import ReportError
from release_doctor.domain.ids import (
    compute_finding_fingerprint,
    validate_finding_id,
    validate_module_id,
    validate_rule_id,
)

_FINGERPRINT_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_SCHEMA_VERSION_PATTERN = re.compile(r"^[0-9]+\.[0-9]+$")


def _require_text(value: str, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")


def _validate_relative_path(value: str, field: str) -> None:
    if "\x00" in value:
        raise ValueError(f"{field} contains a NUL byte")
    if PurePosixPath(value).is_absolute() or PureWindowsPath(value).is_absolute():
        raise ValueError(f"{field} must be relative, got {value!r}")


@dataclass(frozen=True, slots=True)
class Location:
    line: int | None = None
    column: int | None = None

    def __post_init__(self) -> None:
        if self.line is not None and self.line < 1:
            raise ValueError("line must be >= 1")
        if self.column is not None and self.column < 1:
            raise ValueError("column must be >= 1")
        if self.column is not None and self.line is None:
            raise ValueError("column requires line")

    def as_dict(self) -> dict[str, int | None]:
        return {"line": self.line, "column": self.column}


@dataclass(frozen=True, slots=True)
class Evidence:
    kind: str
    summary: str
    redacted: bool = False
    excerpt: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.kind, "evidence.kind")
        _require_text(self.summary, "evidence.summary")

    def as_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "summary": self.summary,
            "redacted": self.redacted,
            "excerpt": self.excerpt,
        }


@dataclass(frozen=True, slots=True)
class Finding:
    rule_id: str
    module_id: str
    category: Category
    severity: Severity
    confidence: Confidence
    status: FindingStatus
    title: str
    description: str
    impact: str
    recommendation: str
    evidence: tuple[Evidence, ...]
    file: str | None = None
    location: Location | None = None
    references: tuple[str, ...] = ()
    finding_id: str = ""
    fingerprint: str = ""

    def __post_init__(self) -> None:
        validate_rule_id(self.rule_id)
        validate_module_id(self.module_id)
        for field_name in ("title", "description", "impact", "recommendation"):
            _require_text(getattr(self, field_name), f"finding.{field_name}")
        if not self.evidence:
            raise ValueError("finding must contain at least one evidence entry")
        if self.file is not None:
            _validate_relative_path(self.file, "finding.file")
        if self.finding_id:
            validate_finding_id(self.finding_id)
        if self.fingerprint:
            if not _FINGERPRINT_PATTERN.fullmatch(self.fingerprint):
                raise ValueError(f"invalid finding fingerprint: {self.fingerprint!r}")
        else:
            object.__setattr__(
                self,
                "fingerprint",
                compute_finding_fingerprint(
                    self.rule_id,
                    file=self.file,
                    line=None if self.location is None else self.location.line,
                    column=None if self.location is None else self.location.column,
                    title=self.title,
                ),
            )

    def with_finding_id(self, finding_id: str) -> Finding:
        validate_finding_id(finding_id)
        return replace(self, finding_id=finding_id)

    def as_dict(self) -> dict[str, object]:
        return {
            "finding_id": self.finding_id,
            "rule_id": self.rule_id,
            "module_id": self.module_id,
            "category": self.category.value,
            "severity": self.severity.value,
            "confidence": self.confidence.value,
            "status": self.status.value,
            "title": self.title,
            "description": self.description,
            "file": self.file,
            "location": None if self.location is None else self.location.as_dict(),
            "evidence": [item.as_dict() for item in self.evidence],
            "impact": self.impact,
            "recommendation": self.recommendation,
            "references": list(self.references),
            "fingerprint": self.fingerprint,
        }


@dataclass(frozen=True, slots=True)
class CheckResult:
    check_id: str
    module_id: str
    status: CheckStatus
    title: str
    severity: Severity | None = None
    confidence: Confidence | None = None
    finding_ids: tuple[str, ...] = ()
    skip_reason: SkipReason | None = None
    detail: str | None = None
    duration_ms: int = 0

    def __post_init__(self) -> None:
        validate_rule_id(self.check_id)
        validate_module_id(self.module_id)
        _require_text(self.title, "check.title")
        if self.duration_ms < 0:
            raise ValueError("check.duration_ms must be >= 0")
        if self.status is CheckStatus.SKIPPED and self.skip_reason is None:
            raise ValueError("skipped checks require a skip_reason")
        if self.status in (CheckStatus.FAILED, CheckStatus.WARNING) and (
            self.severity is None or self.confidence is None
        ):
            raise ValueError("failed/warning checks require severity and confidence")
        for finding_id in self.finding_ids:
            validate_finding_id(finding_id)

    def with_finding_ids(self, finding_ids: tuple[str, ...]) -> CheckResult:
        for finding_id in finding_ids:
            validate_finding_id(finding_id)
        return replace(self, finding_ids=finding_ids)

    def as_dict(self) -> dict[str, object]:
        return {
            "check_id": self.check_id,
            "module_id": self.module_id,
            "status": self.status.value,
            "severity": None if self.severity is None else self.severity.value,
            "confidence": None if self.confidence is None else self.confidence.value,
            "title": self.title,
            "finding_ids": list(self.finding_ids),
            "skip_reason": None if self.skip_reason is None else self.skip_reason.value,
            "detail": self.detail,
            "duration_ms": self.duration_ms,
        }


@dataclass(frozen=True, slots=True)
class ModuleError:
    code: str
    message: str
    module_id: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.code, "module_error.code")
        _require_text(self.message, "module_error.message")
        if self.module_id is not None:
            validate_module_id(self.module_id)

    def as_dict(self) -> dict[str, object]:
        return {"module_id": self.module_id, "code": self.code, "message": self.message}


@dataclass(frozen=True, slots=True)
class ModuleResult:
    module_id: str
    module_name: str
    status: CheckStatus
    checks: tuple[CheckResult, ...] = ()
    findings: tuple[Finding, ...] = ()
    errors: tuple[ModuleError, ...] = ()
    duration_ms: int = 0
    notes: tuple[str, ...] = ()
    skip_reason: SkipReason | None = None
    project_profile: ProjectProfile | None = None

    def __post_init__(self) -> None:
        validate_module_id(self.module_id)
        _require_text(self.module_name, "module_result.module_name")
        if self.duration_ms < 0:
            raise ValueError("module_result.duration_ms must be >= 0")
        if self.status is CheckStatus.ERROR and not self.errors:
            raise ValueError("ERROR module results require at least one error")
        if self.status is CheckStatus.SKIPPED and self.skip_reason is None:
            raise ValueError("SKIPPED module results require a skip_reason")
        for check in self.checks:
            if check.module_id != self.module_id:
                raise ValueError(
                    f"check {check.check_id} belongs to {check.module_id!r}, not {self.module_id!r}"
                )
        for finding in self.findings:
            if finding.module_id != self.module_id:
                raise ValueError(
                    f"finding {finding.rule_id} belongs to {finding.module_id!r}, "
                    f"not {self.module_id!r}"
                )


@dataclass(frozen=True, slots=True)
class Ambiguity:
    field: str
    candidates: tuple[str, ...]
    detail: str

    def __post_init__(self) -> None:
        _require_text(self.field, "ambiguity.field")
        _require_text(self.detail, "ambiguity.detail")

    def as_dict(self) -> dict[str, object]:
        return {
            "field": self.field,
            "candidates": list(self.candidates),
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class DetectionEvidence:
    """One source that supports a fingerprinting conclusion."""

    source: str
    detail: str
    line: int | None = None

    def __post_init__(self) -> None:
        _require_text(self.source, "detection_evidence.source")
        _require_text(self.detail, "detection_evidence.detail")
        if self.line is not None and self.line < 1:
            raise ValueError("detection_evidence.line must be >= 1")

    def as_dict(self) -> dict[str, object]:
        return {"source": self.source, "detail": self.detail, "line": self.line}


@dataclass(frozen=True, slots=True)
class Detection:
    """An evidence-backed project discovery result."""

    kind: str
    value: str
    confidence: Confidence
    evidence: tuple[DetectionEvidence, ...]
    alternatives: tuple[str, ...] = ()
    detail: str | None = None

    def __post_init__(self) -> None:
        _require_text(self.kind, "detection.kind")
        _require_text(self.value, "detection.value")
        if not self.evidence:
            raise ValueError("detection must contain at least one evidence entry")

    def as_dict(self) -> dict[str, object]:
        return {
            "kind": self.kind,
            "value": self.value,
            "confidence": self.confidence.value,
            "evidence": [item.as_dict() for item in self.evidence],
            "alternatives": list(self.alternatives),
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class EntryPointCandidate:
    """A possible application entry point and the reason it was ranked."""

    path: str
    source: str
    confidence: Confidence
    detail: str

    def __post_init__(self) -> None:
        _validate_relative_path(self.path, "entry_point.path")
        _require_text(self.source, "entry_point.source")
        _require_text(self.detail, "entry_point.detail")

    def as_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "source": self.source,
            "confidence": self.confidence.value,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class ScanMetadata:
    """Bounds and completeness of a fingerprinting scan."""

    files_inspected: int = 0
    files_skipped: int = 0
    complete: bool = True
    warnings: tuple[str, ...] = ()
    parse_errors: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.files_inspected < 0 or self.files_skipped < 0:
            raise ValueError("scan counts must be >= 0")

    def as_dict(self) -> dict[str, object]:
        return {
            "files_inspected": self.files_inspected,
            "files_skipped": self.files_skipped,
            "complete": self.complete,
            "warnings": list(self.warnings),
            "parse_errors": list(self.parse_errors),
        }


@dataclass(frozen=True, slots=True)
class ProjectProfile:
    project_root: str = "."
    name: str | None = None
    version: str | None = None
    framework: str | None = None
    framework_confidence: Confidence | None = None
    frameworks: tuple[str, ...] = ()
    packager: str | None = None
    packager_mode: PackagerMode | None = None
    packager_confidence: Confidence | None = None
    dependency_manager: str | None = None
    dependency_manager_confidence: Confidence | None = None
    build_backend: str | None = None
    build_backend_confidence: Confidence | None = None
    python_requires: str | None = None
    python_version: str | None = None
    entry_points: tuple[str, ...] = ()
    entry_point_candidates: tuple[EntryPointCandidate, ...] = ()
    detections: tuple[Detection, ...] = ()
    conflicts: tuple[str, ...] = ()
    scan: ScanMetadata = field(default_factory=ScanMetadata)
    ambiguities: tuple[Ambiguity, ...] = ()
    target: TargetSpec | None = None

    def __post_init__(self) -> None:
        _validate_relative_path(self.project_root, "project.project_root")
        if self.name is not None:
            _require_text(self.name, "project.name")
        if self.version is not None:
            _require_text(self.version, "project.version")
        for entry_point in self.entry_points:
            _validate_relative_path(entry_point, "project.entry_point")

    def as_dict(self) -> dict[str, object]:
        return {
            "root": self.project_root,
            "name": self.name,
            "fingerprint": {
                "version": self.version,
                "framework": self.framework,
                "framework_confidence": (
                    None if self.framework_confidence is None else self.framework_confidence.value
                ),
                "frameworks": list(self.frameworks),
                "packager": self.packager,
                "packager_mode": (None if self.packager_mode is None else self.packager_mode.value),
                "packager_confidence": (
                    None if self.packager_confidence is None else self.packager_confidence.value
                ),
                "dependency_manager": self.dependency_manager,
                "dependency_manager_confidence": (
                    None
                    if self.dependency_manager_confidence is None
                    else self.dependency_manager_confidence.value
                ),
                "build_backend": self.build_backend,
                "build_backend_confidence": (
                    None
                    if self.build_backend_confidence is None
                    else self.build_backend_confidence.value
                ),
                "python_requires": self.python_requires,
                "python_version": self.python_version,
                "entry_points": list(self.entry_points),
                "entry_point_candidates": [item.as_dict() for item in self.entry_point_candidates],
                "detections": [item.as_dict() for item in self.detections],
                "conflicts": list(self.conflicts),
                "scan": self.scan.as_dict(),
                "ambiguities": [item.as_dict() for item in self.ambiguities],
            },
        }


@dataclass(frozen=True, slots=True)
class HostInfo:
    os: HostOS
    arch: str
    python_version: str
    capabilities: Mapping[str, bool]

    def __post_init__(self) -> None:
        _require_text(self.arch, "host.arch")
        _require_text(self.python_version, "host.python_version")
        if not self.capabilities:
            raise ValueError("host.capabilities must not be empty")

    def as_dict(self) -> dict[str, object]:
        return {
            "os": self.os.value,
            "arch": self.arch,
            "python_version": self.python_version,
            "capabilities": dict(self.capabilities),
        }


@dataclass(frozen=True, slots=True)
class TargetSpec:
    id: str
    os: HostOS
    arch: str
    source: TargetSource

    def __post_init__(self) -> None:
        _require_text(self.id, "target.id")
        _require_text(self.arch, "target.arch")

    def as_dict(self) -> dict[str, str]:
        return {
            "id": self.id,
            "os": self.os.value,
            "arch": self.arch,
            "source": self.source.value,
        }


@dataclass(frozen=True, slots=True)
class SkippedCheck:
    check_id: str
    reason: SkipReason
    detail: str

    def __post_init__(self) -> None:
        _require_text(self.check_id, "skipped_check.check_id")
        _require_text(self.detail, "skipped_check.detail")

    def as_dict(self) -> dict[str, str]:
        return {
            "check_id": self.check_id,
            "reason": self.reason.value,
            "detail": self.detail,
        }


@dataclass(frozen=True, slots=True)
class Completeness:
    status: CompletenessStatus
    required_modules: tuple[str, ...] = ()
    completed_modules: tuple[str, ...] = ()
    skipped_checks: tuple[SkippedCheck, ...] = ()
    errors: tuple[ModuleError, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "required_modules": list(self.required_modules),
            "completed_modules": list(self.completed_modules),
            "skipped_checks": [item.as_dict() for item in self.skipped_checks],
            "errors": [item.as_dict() for item in self.errors],
        }


@dataclass(frozen=True, slots=True)
class Readiness:
    status: ReadinessStatus
    reasons: tuple[str, ...] = ()
    blocking_finding_ids: tuple[str, ...] = ()
    coverage_gaps: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "status": self.status.value,
            "reasons": list(self.reasons),
            "blocking_finding_ids": list(self.blocking_finding_ids),
            "coverage_gaps": list(self.coverage_gaps),
        }


@dataclass(frozen=True, slots=True)
class ReleasePolicy:
    profile: str
    fail_on: Severity
    required_checks: tuple[str, ...]
    allow_incomplete: bool
    result: PolicyResult
    blocking_finding_ids: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "profile": self.profile,
            "fail_on": self.fail_on.value,
            "required_checks": list(self.required_checks),
            "allow_incomplete": self.allow_incomplete,
            "result": self.result.value,
            "blocking_finding_ids": list(self.blocking_finding_ids),
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True, slots=True)
class CiInfo:
    enabled: bool = False
    exit_code: int = 0

    def __post_init__(self) -> None:
        if self.exit_code not in (0, 1, 2, 3):
            raise ValueError("ci.exit_code must be one of 0, 1, 2, 3")

    def as_dict(self) -> dict[str, object]:
        return {"enabled": self.enabled, "exit_code": self.exit_code}


@dataclass(frozen=True, slots=True)
class ArtifactsInfo:
    release_root: str
    manifest_path: str
    file_count: int
    total_bytes: int

    def __post_init__(self) -> None:
        _validate_relative_path(self.release_root, "artifacts.release_root")
        _validate_relative_path(self.manifest_path, "artifacts.manifest_path")
        if self.file_count < 0 or self.total_bytes < 0:
            raise ValueError("artifact counts must be >= 0")

    def as_dict(self) -> dict[str, object]:
        return {
            "release_root": self.release_root,
            "manifest_path": self.manifest_path,
            "file_count": self.file_count,
            "total_bytes": self.total_bytes,
        }


@dataclass(frozen=True, slots=True)
class ToolInfo:
    name: str
    version: str
    rule_catalog_version: str

    def as_dict(self) -> dict[str, str]:
        return {
            "name": self.name,
            "version": self.version,
            "rule_catalog_version": self.rule_catalog_version,
        }


@dataclass(frozen=True, slots=True)
class AuditMetadata:
    audit_id: str
    mode: AuditMode
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    command: str
    engine_status: EngineStatus

    def __post_init__(self) -> None:
        _require_text(self.audit_id, "audit.audit_id")
        if self.duration_ms < 0:
            raise ValueError("audit.duration_ms must be >= 0")
        if self.completed_at < self.started_at:
            raise ValueError("audit.completed_at precedes started_at")

    def as_dict(self) -> dict[str, object]:
        return {
            "audit_id": self.audit_id,
            "mode": self.mode.value,
            "started_at": _isoformat_utc(self.started_at),
            "completed_at": _isoformat_utc(self.completed_at),
            "duration_ms": self.duration_ms,
            "command": self.command,
            "engine_status": self.engine_status.value,
        }


def _isoformat_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


@dataclass(frozen=True, slots=True)
class AuditSummary:
    modules_registered: int
    modules_executed: int
    completed_modules: int
    failed_modules: int
    errored_modules: int
    skipped_modules: int
    findings_total: int
    severity_counts: Mapping[Severity, int]
    checks_total: int
    status_counts: Mapping[CheckStatus, int]
    completeness: CompletenessStatus

    def __post_init__(self) -> None:
        counts = (
            self.modules_registered,
            self.modules_executed,
            self.completed_modules,
            self.failed_modules,
            self.errored_modules,
            self.skipped_modules,
            self.findings_total,
            self.checks_total,
        )
        if any(value < 0 for value in counts):
            raise ValueError("summary counts must be >= 0")
        if sum(self.severity_counts.values()) != self.findings_total:
            raise ValueError("severity counts do not match findings_total")
        if sum(self.status_counts.values()) != self.checks_total:
            raise ValueError("status counts do not match checks_total")

    def as_dict(self) -> dict[str, object]:
        return {
            "findings_total": self.findings_total,
            "checks_total": self.checks_total,
            "severity_counts": {
                severity.value: int(self.severity_counts.get(severity, 0))
                for severity in Severity.ordered()
            },
            "status_counts": {
                status.value: int(self.status_counts.get(status, 0)) for status in CheckStatus
            },
            "modules_registered": self.modules_registered,
            "modules_executed": self.modules_executed,
            "completed_modules": self.completed_modules,
            "failed_modules": self.failed_modules,
            "errored_modules": self.errored_modules,
            "skipped_modules": self.skipped_modules,
        }


@dataclass(frozen=True, slots=True)
class DoctorReport:
    tool: ToolInfo
    audit: AuditMetadata
    project: ProjectProfile
    host: HostInfo
    target: TargetSpec
    completeness: Completeness
    summary: AuditSummary
    checks: tuple[CheckResult, ...]
    findings: tuple[Finding, ...]
    ci: CiInfo
    schema_version: str = "1.0"
    readiness: Readiness | None = None
    policy: ReleasePolicy | None = None
    artifacts: ArtifactsInfo | None = None

    def __post_init__(self) -> None:
        if not _SCHEMA_VERSION_PATTERN.fullmatch(self.schema_version):
            raise ValueError("schema_version must be MAJOR.MINOR")

    def as_dict(self) -> dict[str, object]:
        """Serialize an evaluated report.

        The JSON writer and schema tests reuse this serialization. Writing files
        is handled by ``release_doctor.reporting``.
        """
        if self.readiness is None or self.policy is None:
            raise ReportError("report is not evaluated; readiness and policy are required")
        document: dict[str, object] = {
            "schema_version": self.schema_version,
            "tool": self.tool.as_dict(),
            "audit": self.audit.as_dict(),
            "project": self.project.as_dict(),
            "host": self.host.as_dict(),
            "target": self.target.as_dict(),
            "completeness": self.completeness.as_dict(),
            "readiness": self.readiness.as_dict(),
            "summary": self.summary.as_dict(),
            "checks": [item.as_dict() for item in self.checks],
            "findings": [item.as_dict() for item in self.findings],
            "policy": self.policy.as_dict(),
            "ci": self.ci.as_dict(),
        }
        if self.artifacts is not None:
            document["artifacts"] = self.artifacts.as_dict()
        return document
