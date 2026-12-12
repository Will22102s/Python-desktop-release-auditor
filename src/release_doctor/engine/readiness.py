"""Coverage-aware release readiness evaluation."""

from __future__ import annotations

from collections.abc import Iterable

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    Confidence,
    FindingStatus,
    ReadinessStatus,
    Severity,
)
from release_doctor.domain.models import Ambiguity, CheckResult, Completeness, Finding, Readiness


def evaluate_readiness(
    *,
    findings: Iterable[Finding],
    checks: Iterable[CheckResult],
    completeness: Completeness,
    ambiguities: Iterable[Ambiguity] = (),
    modules_executed: int,
    target_coverage_gap: str | None = None,
) -> Readiness:
    """Apply the normative Phase 0 readiness algorithm."""
    finding_list = tuple(findings)
    check_list = tuple(checks)
    ambiguity_list = tuple(ambiguities)

    blocking = tuple(
        finding
        for finding in finding_list
        if finding.status is FindingStatus.FAILED
        and finding.severity is Severity.CRITICAL
        and finding.confidence is Confidence.HIGH
    )
    review = tuple(
        finding
        for finding in finding_list
        if (
            finding.status is FindingStatus.FAILED
            and (
                finding.severity is Severity.HIGH
                or (
                    finding.severity is Severity.CRITICAL
                    and finding.confidence is not Confidence.HIGH
                )
            )
        )
        or (
            finding.status is FindingStatus.WARNING
            and finding.severity in (Severity.CRITICAL, Severity.HIGH)
        )
    )
    warnings = tuple(
        finding
        for finding in finding_list
        if (
            finding.status is FindingStatus.FAILED
            and finding.severity in (Severity.MEDIUM, Severity.LOW, Severity.INFO)
        )
        or (
            finding.status is FindingStatus.WARNING
            and finding.severity in (Severity.MEDIUM, Severity.LOW, Severity.INFO)
        )
    )

    coverage_gaps: list[str] = []
    if modules_executed == 0:
        coverage_gaps.append("no diagnostic modules executed")
    if completeness.status is not CompletenessStatus.COMPLETE:
        coverage_gaps.append(f"audit completeness is {completeness.status.value}")
    if target_coverage_gap is not None:
        coverage_gaps.append(target_coverage_gap)
    for check in check_list:
        if check.status is CheckStatus.SKIPPED:
            reason = "unknown" if check.skip_reason is None else check.skip_reason.value
            coverage_gaps.append(f"{check.check_id} skipped: {reason}")
    for ambiguity in ambiguity_list:
        coverage_gaps.append(f"ambiguous {ambiguity.field}")
    for error in completeness.errors:
        coverage_gaps.append(f"{error.code}: {error.message}")
    applicable_checks = [
        check for check in check_list if check.status is not CheckStatus.NOT_APPLICABLE
    ]
    if modules_executed > 0 and not applicable_checks:
        coverage_gaps.append("no applicable checks were executed")
    unique_gaps = tuple(dict.fromkeys(coverage_gaps))

    reasons: list[str] = []
    if blocking:
        reasons.append(f"{len(blocking)} confirmed release-blocking finding(s)")
    if review:
        reasons.append(f"{len(review)} finding(s) require review")
    if unique_gaps:
        reasons.append(f"audit coverage is incomplete ({len(unique_gaps)} gap(s))")
    if warnings:
        reasons.append(f"{len(warnings)} warning-level finding(s)")

    if blocking:
        status = ReadinessStatus.BLOCKED
    elif review or unique_gaps:
        status = ReadinessStatus.REVIEW_REQUIRED
    elif warnings:
        status = ReadinessStatus.PASS_WITH_WARNINGS
    else:
        status = ReadinessStatus.READY_FOR_MANUAL_VALIDATION

    if status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION:
        reasons.append("all required checks completed without findings above INFO")
        reasons.append("static audit does not prove clean-machine compatibility")

    return Readiness(
        status=status,
        reasons=tuple(reasons),
        blocking_finding_ids=tuple(
            finding.finding_id or finding.fingerprint for finding in blocking
        ),
        coverage_gaps=unique_gaps,
    )
