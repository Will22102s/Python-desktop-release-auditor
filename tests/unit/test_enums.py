"""Enumeration stability tests."""

from __future__ import annotations

import json

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    ExitCode,
    FindingStatus,
    ReadinessStatus,
    Severity,
    SkipReason,
)


def test_severity_order_and_serialization() -> None:
    assert Severity.ordered() == (
        Severity.CRITICAL,
        Severity.HIGH,
        Severity.MEDIUM,
        Severity.LOW,
        Severity.INFO,
    )
    assert Severity.CRITICAL.rank < Severity.HIGH.rank < Severity.INFO.rank
    assert json.loads(json.dumps({"severity": Severity.HIGH})) == {"severity": "HIGH"}


def test_confidence_order() -> None:
    assert Confidence.ordered() == (Confidence.HIGH, Confidence.MEDIUM, Confidence.LOW)
    assert Confidence.HIGH.rank < Confidence.LOW.rank


def test_check_status_values_are_stable() -> None:
    assert {status.value for status in CheckStatus} == {
        "PASSED",
        "FAILED",
        "WARNING",
        "SKIPPED",
        "ERROR",
        "NOT_APPLICABLE",
    }


def test_finding_status_excludes_check_only_states() -> None:
    assert {status.value for status in FindingStatus} == {
        "FAILED",
        "WARNING",
        "ERROR",
        "INFO",
    }


def test_readiness_has_no_pass_state() -> None:
    values = {status.value for status in ReadinessStatus}
    assert values == {
        "BLOCKED",
        "REVIEW_REQUIRED",
        "PASS_WITH_WARNINGS",
        "READY_FOR_MANUAL_VALIDATION",
    }
    assert "PASS" not in values


def test_skip_reason_vocabulary() -> None:
    assert {reason.value for reason in SkipReason} == {
        "CAPABILITY_UNAVAILABLE",
        "INPUT_NOT_PROVIDED",
        "TARGET_MISMATCH",
        "UNSUPPORTED_PACKAGER",
        "DISABLED_BY_CONFIG",
        "PROFILE_AMBIGUOUS",
        "NOT_IMPLEMENTED",
    }


def test_exit_codes() -> None:
    assert int(ExitCode.OK) == 0
    assert int(ExitCode.POLICY_FAILURE) == 1
    assert int(ExitCode.INPUT_ERROR) == 2
    assert int(ExitCode.ENGINE_ERROR) == 3
