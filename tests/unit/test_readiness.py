"""Readiness algorithm tests."""

from __future__ import annotations

from tests.support.modules import make_finding

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    Confidence,
    FindingStatus,
    ReadinessStatus,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import (
    Ambiguity,
    CheckResult,
    Completeness,
    SkippedCheck,
)
from release_doctor.engine.readiness import evaluate_readiness


def complete() -> Completeness:
    return Completeness(status=CompletenessStatus.COMPLETE)


def passed_check() -> CheckResult:
    return CheckResult(
        check_id="TST-001",
        module_id="test",
        status=CheckStatus.PASSED,
        title="Pass",
    )


def test_complete_audit_with_no_findings_is_ready() -> None:
    readiness = evaluate_readiness(
        findings=(),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION
    assert any("clean-machine" in reason for reason in readiness.reasons)


def test_critical_high_confidence_blocks() -> None:
    finding = make_finding(severity=Severity.CRITICAL, confidence=Confidence.HIGH).with_finding_id(
        "F-0001"
    )
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.BLOCKED
    assert readiness.blocking_finding_ids == ("F-0001",)


def test_high_finding_requires_review() -> None:
    finding = make_finding(severity=Severity.HIGH).with_finding_id("F-0001")
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_critical_low_confidence_requires_review() -> None:
    finding = make_finding(
        severity=Severity.CRITICAL,
        confidence=Confidence.MEDIUM,
    ).with_finding_id("F-0001")
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_high_warning_requires_review() -> None:
    finding = make_finding(
        severity=Severity.HIGH,
        status=FindingStatus.WARNING,
        confidence=Confidence.MEDIUM,
    ).with_finding_id("F-0001")
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_medium_failure_passes_with_warnings() -> None:
    finding = make_finding(
        severity=Severity.MEDIUM,
        confidence=Confidence.MEDIUM,
    ).with_finding_id("F-0001")
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.PASS_WITH_WARNINGS


def test_skipped_check_is_a_coverage_gap() -> None:
    skipped = CheckResult(
        check_id="TST-002",
        module_id="test",
        status=CheckStatus.SKIPPED,
        title="Skip",
        skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
    )
    readiness = evaluate_readiness(
        findings=(),
        checks=(skipped,),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any("TST-002" in gap for gap in readiness.coverage_gaps)


def test_zero_modules_is_review_required() -> None:
    readiness = evaluate_readiness(
        findings=(),
        checks=(),
        completeness=complete(),
        modules_executed=0,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_ambiguity_is_a_coverage_gap() -> None:
    readiness = evaluate_readiness(
        findings=(),
        checks=(passed_check(),),
        completeness=complete(),
        ambiguities=(Ambiguity(field="framework", candidates=("PySide6", "PyQt6"), detail="both"),),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert "ambiguous framework" in readiness.coverage_gaps


def test_info_finding_does_not_block() -> None:
    finding = make_finding(
        severity=Severity.INFO,
        status=FindingStatus.INFO,
        confidence=Confidence.HIGH,
    ).with_finding_id("F-0001")
    readiness = evaluate_readiness(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION


def test_partial_completeness_prevents_ready() -> None:
    completeness = Completeness(
        status=CompletenessStatus.PARTIAL,
        skipped_checks=(
            SkippedCheck(
                check_id="TST-002",
                reason=SkipReason.INPUT_NOT_PROVIDED,
                detail="artifact missing",
            ),
        ),
    )
    readiness = evaluate_readiness(
        findings=(),
        checks=(passed_check(),),
        completeness=completeness,
        modules_executed=1,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_target_coverage_gap_is_visible_and_prevents_ready() -> None:
    reason = "target linux-x64 is outside validated release coverage (Windows targets only)"
    readiness = evaluate_readiness(
        findings=(),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
        target_coverage_gap=reason,
    )
    assert readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert reason in readiness.coverage_gaps


def test_windows_target_has_no_target_coverage_gap() -> None:
    readiness = evaluate_readiness(
        findings=(),
        checks=(passed_check(),),
        completeness=complete(),
        modules_executed=1,
        target_coverage_gap=None,
    )
    assert readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION
    assert not any("validated release coverage" in gap for gap in readiness.coverage_gaps)
