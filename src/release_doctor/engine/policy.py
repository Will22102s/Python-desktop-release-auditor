"""Release policy evaluation for future CI integration.

Phase 1 exposes the evaluator and tests it, but the CLI does not apply a
release policy or expose CI flags. Those belong to Phase 6.
"""

from __future__ import annotations

from collections.abc import Iterable

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    FindingStatus,
    PolicyResult,
    Severity,
)
from release_doctor.domain.models import CheckResult, Completeness, Finding, ReleasePolicy


def evaluate_policy(
    *,
    findings: Iterable[Finding],
    checks: Iterable[CheckResult],
    completeness: Completeness,
    fail_on: Severity = Severity.HIGH,
    required_checks: Iterable[str] = (),
    allow_incomplete: bool = False,
    profile: str = "default",
) -> ReleasePolicy:
    """Evaluate findings and coverage against a release policy."""
    finding_list = tuple(findings)
    check_list = tuple(checks)
    required = tuple(required_checks)

    blocking = tuple(
        finding
        for finding in finding_list
        if finding.status is FindingStatus.FAILED and finding.severity.rank <= fail_on.rank
    )
    reasons: list[str] = []
    if blocking:
        reasons.append(
            f"{len(blocking)} finding(s) at or above the configured fail-on "
            f"severity ({fail_on.value})"
        )

    checks_by_id = {check.check_id: check for check in check_list}
    for check_id in required:
        check = checks_by_id.get(check_id)
        if check is None:
            reasons.append(f"required check {check_id} was not executed")
        elif check.status not in (CheckStatus.PASSED, CheckStatus.NOT_APPLICABLE):
            reasons.append(f"required check {check_id} has status {check.status.value}")

    if completeness.status is not CompletenessStatus.COMPLETE and not allow_incomplete:
        reasons.append(f"audit completeness is {completeness.status.value}")

    return ReleasePolicy(
        profile=profile,
        fail_on=fail_on,
        required_checks=required,
        allow_incomplete=allow_incomplete,
        result=PolicyResult.FAIL if reasons else PolicyResult.PASS,
        blocking_finding_ids=tuple(
            finding.finding_id or finding.fingerprint for finding in blocking
        ),
        reasons=tuple(reasons),
    )
