"""Stable machine-readable classifications used across the tool."""

from __future__ import annotations

from enum import IntEnum, StrEnum


class Severity(StrEnum):
    """Impact of a finding if it is real."""

    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INFO = "INFO"

    @property
    def rank(self) -> int:
        """Lower rank means higher impact."""
        return _SEVERITY_RANK[self]

    @classmethod
    def ordered(cls) -> tuple[Severity, ...]:
        return tuple(sorted(cls, key=lambda item: item.rank))


_SEVERITY_RANK: dict[Severity, int] = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
    Severity.INFO: 4,
}


class Confidence(StrEnum):
    """Strength of the evidence behind a finding."""

    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"

    @property
    def rank(self) -> int:
        return _CONFIDENCE_RANK[self]

    @classmethod
    def ordered(cls) -> tuple[Confidence, ...]:
        return tuple(sorted(cls, key=lambda item: item.rank))


_CONFIDENCE_RANK: dict[Confidence, int] = {
    Confidence.HIGH: 0,
    Confidence.MEDIUM: 1,
    Confidence.LOW: 2,
}


class CheckStatus(StrEnum):
    """What happened when a diagnostic check was attempted."""

    PASSED = "PASSED"
    FAILED = "FAILED"
    WARNING = "WARNING"
    SKIPPED = "SKIPPED"
    ERROR = "ERROR"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class FindingStatus(StrEnum):
    """Finding-only statuses. Check-only states are not valid here."""

    FAILED = "FAILED"
    WARNING = "WARNING"
    ERROR = "ERROR"
    INFO = "INFO"


class ReadinessStatus(StrEnum):
    """Four-state release readiness. There is deliberately no PASS state."""

    BLOCKED = "BLOCKED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
    READY_FOR_MANUAL_VALIDATION = "READY_FOR_MANUAL_VALIDATION"


class SkipReason(StrEnum):
    """Closed vocabulary explaining why a check did not run."""

    CAPABILITY_UNAVAILABLE = "CAPABILITY_UNAVAILABLE"
    INPUT_NOT_PROVIDED = "INPUT_NOT_PROVIDED"
    TARGET_MISMATCH = "TARGET_MISMATCH"
    UNSUPPORTED_PACKAGER = "UNSUPPORTED_PACKAGER"
    DISABLED_BY_CONFIG = "DISABLED_BY_CONFIG"
    PROFILE_AMBIGUOUS = "PROFILE_AMBIGUOUS"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class Category(StrEnum):
    """Report grouping category."""

    PROJECT = "project"
    DEPENDENCIES = "dependencies"
    RESOURCES = "resources"
    FRAMEWORK = "framework"
    ARTIFACT = "artifact"
    INSTALLER = "installer"
    SECURITY = "security"
    DISTRIBUTION = "distribution"
    ENGINE = "engine"
    RUNTIME = "runtime"


class AuditMode(StrEnum):
    STATIC = "STATIC"
    SMOKE_TEST = "SMOKE_TEST"


class EngineStatus(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class CompletenessStatus(StrEnum):
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    FAILED = "FAILED"


class TargetSource(StrEnum):
    EXPLICIT = "EXPLICIT"
    INFERRED = "INFERRED"
    UNKNOWN = "UNKNOWN"


class PackagerMode(StrEnum):
    ONEFILE = "ONEFILE"
    ONEDIR = "ONEDIR"
    UNKNOWN = "UNKNOWN"


class HostOS(StrEnum):
    WINDOWS = "windows"
    LINUX = "linux"
    MACOS = "macos"
    UNKNOWN = "unknown"


class PolicyResult(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"


class ExitCode(IntEnum):
    """Process exit codes defined by Phase 0."""

    OK = 0
    POLICY_FAILURE = 1
    INPUT_ERROR = 2
    ENGINE_ERROR = 3
