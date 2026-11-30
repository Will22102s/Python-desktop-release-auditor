"""Release policy evaluator tests."""

from __future__ import annotations

from tests.support.modules import make_finding

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    Confidence,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import CheckResult, Completeness
from release_doctor.engine.policy import evaluate_policy


def complete() -> Completeness:
    return Completeness(status=CompletenessStatus.COMPLETE)


def passed_check() -> CheckResult:
    return CheckResult(
        check_id="TST-001",
        module_id="test",
        status=CheckStatus.PASSED,
        title="Pass",
    )


def test_high_finding_fails_default_policy() -> None:
    finding = make_finding(severity=Severity.HIGH).with_finding_id("F-0001")
    policy = evaluate_policy(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
    )
    assert policy.result.value == "FAIL"
    assert policy.blocking_finding_ids == ("F-0001",)


def test_medium_finding_passes_high_threshold() -> None:
    finding = make_finding(
        severity=Severity.MEDIUM,
        confidence=Confidence.MEDIUM,
    ).with_finding_id("F-0001")
    policy = evaluate_policy(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
    )
    assert policy.result.value == "PASS"


def test_critical_threshold_ignores_high() -> None:
    finding = make_finding(severity=Severity.HIGH).with_finding_id("F-0001")
    policy = evaluate_policy(
        findings=(finding,),
        checks=(passed_check(),),
        completeness=complete(),
        fail_on=Severity.CRITICAL,
    )
    assert policy.result.value == "PASS"


def test_required_check_missing_fails() -> None:
    policy = evaluate_policy(
        findings=(),
        checks=(passed_check(),),
        completeness=complete(),
        required_checks=("TST-999",),
    )
    assert policy.result.value == "FAIL"
    assert "not executed" in policy.reasons[0]


def test_required_check_failed_fails() -> None:
    failed = CheckResult(
        check_id="TST-002",
        module_id="test",
        status=CheckStatus.FAILED,
        title="Fail",
        severity=Severity.MEDIUM,
        confidence=Confidence.HIGH,
    )
    policy = evaluate_policy(
        findings=(),
        checks=(failed,),
        completeness=complete(),
        required_checks=("TST-002",),
    )
    assert policy.result.value == "FAIL"


def test_incomplete_audit_fails_by_default() -> None:
    completeness = Completeness(status=CompletenessStatus.PARTIAL)
    policy = evaluate_policy(
        findings=(),
        checks=(passed_check(),),
        completeness=completeness,
    )
    assert policy.result.value == "FAIL"


def test_incomplete_audit_can_be_allowed_explicitly() -> None:
    completeness = Completeness(status=CompletenessStatus.PARTIAL)
    policy = evaluate_policy(
        findings=(),
        checks=(passed_check(),),
        completeness=completeness,
        allow_incomplete=True,
    )
    assert policy.result.value == "PASS"


def test_skipped_required_check_fails() -> None:
    skipped = CheckResult(
        check_id="TST-003",
        module_id="test",
        status=CheckStatus.SKIPPED,
        title="Skip",
        skip_reason=SkipReason.INPUT_NOT_PROVIDED,
    )
    policy = evaluate_policy(
        findings=(),
        checks=(skipped,),
        completeness=complete(),
        required_checks=("TST-003",),
    )
    assert policy.result.value == "FAIL"
