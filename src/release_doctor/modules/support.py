"""Shared helpers for building findings and checks from rule metadata."""

from __future__ import annotations

from release_doctor.domain.enums import CheckStatus, Confidence, FindingStatus, Severity, SkipReason
from release_doctor.domain.models import CheckResult, Evidence, Finding, Location
from release_doctor.rules.catalog import RuleCatalog


def make_finding(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    module_id: str,
    status: FindingStatus,
    evidence: tuple[Evidence, ...],
    file: str | None = None,
    location: Location | None = None,
    description: str | None = None,
    impact: str | None = None,
    severity: Severity | None = None,
    confidence: Confidence | None = None,
) -> Finding:
    rule = catalog.get(rule_id)
    return Finding(
        rule_id=rule_id,
        module_id=module_id,
        category=rule.category,
        severity=severity or rule.default_severity,
        confidence=confidence or rule.default_confidence,
        status=status,
        title=rule.title,
        description=description or rule.description,
        impact=impact or _default_impact(rule.default_severity),
        recommendation=rule.remediation,
        evidence=evidence,
        file=file,
        location=location,
        references=rule.references,
    )


def make_check(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    module_id: str,
    status: CheckStatus,
    finding_ids: tuple[str, ...] = (),
    detail: str | None = None,
    skip_reason: SkipReason | None = None,
    severity: Severity | None = None,
    confidence: Confidence | None = None,
) -> CheckResult:
    rule = catalog.get(rule_id)
    return CheckResult(
        check_id=rule_id,
        module_id=module_id,
        status=status,
        title=rule.title,
        severity=severity,
        confidence=confidence,
        finding_ids=finding_ids,
        skip_reason=skip_reason,
        detail=detail,
    )


def _default_impact(severity: Severity) -> str:
    if severity in (Severity.CRITICAL, Severity.HIGH):
        return "This may cause a release failure or a significant distribution problem."
    if severity is Severity.MEDIUM:
        return "This may cause a reliability or compatibility problem after distribution."
    if severity is Severity.LOW:
        return "This is a recommended improvement for release quality."
    return "This is an informational observation."
