"""Domain model invariant tests."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from tests.support.modules import make_finding

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    Confidence,
    FindingStatus,
    Severity,
    SkipReason,
)
from release_doctor.domain.errors import ReportError
from release_doctor.domain.models import (
    AuditSummary,
    CheckResult,
    Completeness,
    Evidence,
    Location,
    ModuleError,
    ModuleResult,
)


def test_finding_computes_stable_fingerprint() -> None:
    first = make_finding()
    second = make_finding()
    assert first.fingerprint == second.fingerprint
    assert first.fingerprint.startswith("sha256:")
    changed = make_finding(title="Different title")
    assert changed.fingerprint != first.fingerprint


def test_finding_accepts_multiple_evidence_entries() -> None:
    finding = replace(
        make_finding(),
        evidence=(
            Evidence(kind="IMPORT", summary="first"),
            Evidence(kind="FILE_MISSING", summary="second", redacted=True),
        ),
    )
    assert len(finding.evidence) == 2
    assert finding.evidence[1].redacted is True


def test_finding_requires_evidence() -> None:
    with pytest.raises(ValueError, match="evidence"):
        replace(make_finding(), evidence=())


def test_finding_rejects_invalid_rule_id() -> None:
    with pytest.raises(ValueError, match="rule id"):
        make_finding(rule_id="bad")


def test_finding_rejects_absolute_file() -> None:
    with pytest.raises(ValueError, match="relative"):
        replace(make_finding(), file="/etc/passwd")


def test_finding_rejects_invalid_finding_id() -> None:
    with pytest.raises(ValueError, match="finding id"):
        replace(make_finding(), finding_id="F-1")


def test_finding_can_hold_location() -> None:
    finding = replace(make_finding(), location=Location(line=4, column=2))
    assert finding.location is not None
    assert finding.location.line == 4
    with pytest.raises(ValueError):
        Location(line=0)


def test_check_skipped_requires_reason() -> None:
    with pytest.raises(ValueError, match="skip_reason"):
        CheckResult(
            check_id="TST-001",
            module_id="test",
            status=CheckStatus.SKIPPED,
            title="Skipped",
        )


def test_check_failed_requires_severity_and_confidence() -> None:
    with pytest.raises(ValueError, match="severity"):
        CheckResult(
            check_id="TST-001",
            module_id="test",
            status=CheckStatus.FAILED,
            title="Failed",
        )


def test_module_error_result_requires_error_entry() -> None:
    with pytest.raises(ValueError, match="error"):
        ModuleResult(
            module_id="test",
            module_name="Test",
            status=CheckStatus.ERROR,
        )


def test_module_skipped_result_requires_reason() -> None:
    with pytest.raises(ValueError, match="skip_reason"):
        ModuleResult(
            module_id="test",
            module_name="Test",
            status=CheckStatus.SKIPPED,
        )


def test_module_result_rejects_mismatched_finding_module() -> None:
    with pytest.raises(ValueError, match="belongs to"):
        ModuleResult(
            module_id="test",
            module_name="Test",
            status=CheckStatus.FAILED,
            findings=(make_finding(module_id="other"),),
        )


def test_module_result_error_entry() -> None:
    error = ModuleError(code="SYS-002", message="boom", module_id="test")
    result = ModuleResult(
        module_id="test",
        module_name="Test",
        status=CheckStatus.ERROR,
        errors=(error,),
    )
    assert result.errors[0].code == "SYS-002"


def test_summary_rejects_mismatched_counts() -> None:
    with pytest.raises(ValueError, match="severity"):
        AuditSummary(
            modules_registered=1,
            modules_executed=1,
            completed_modules=1,
            failed_modules=0,
            errored_modules=0,
            skipped_modules=0,
            findings_total=2,
            severity_counts={Severity.HIGH: 1},
            checks_total=0,
            status_counts={},
            completeness=CompletenessStatus.COMPLETE,
        )


def test_completeness_serialization() -> None:
    completeness = Completeness(
        status=CompletenessStatus.PARTIAL,
        required_modules=("test",),
        skipped_checks=(),
        errors=(),
    )
    assert completeness.as_dict()["status"] == "PARTIAL"


def test_info_finding_is_supported() -> None:
    finding = make_finding(
        severity=Severity.INFO,
        status=FindingStatus.INFO,
        confidence=Confidence.HIGH,
    )
    assert finding.status is FindingStatus.INFO
    assert finding.severity is Severity.INFO


def test_report_without_readiness_cannot_serialize(project_dir: Path) -> None:
    from tests.support.engine import run_modules

    report = run_modules(project_dir, [])
    with pytest.raises(ReportError):
        report.as_dict()


def test_skip_reason_enum_is_used() -> None:
    check = CheckResult(
        check_id="TST-001",
        module_id="test",
        status=CheckStatus.SKIPPED,
        title="Skipped",
        skip_reason=SkipReason.INPUT_NOT_PROVIDED,
    )
    assert check.as_dict()["skip_reason"] == "INPUT_NOT_PROVIDED"
