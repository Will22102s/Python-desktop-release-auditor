"""Shared helpers for building findings and checks from rule metadata."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import (
    CheckResult,
    Evidence,
    Finding,
    Location,
    ProjectProfile,
)
from release_doctor.parsing.artifact import ArtifactFile, ArtifactInventory
from release_doctor.parsing.pyinstaller_spec import SpecInfo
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
    title: str | None = None,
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
        title=title or rule.title,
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


def check_for_findings(
    catalog: RuleCatalog,
    rule_id: str,
    *,
    module_id: str,
    findings: tuple[Finding, ...],
    passed_detail: str,
) -> CheckResult:
    """Build a check whose status reflects the findings it owns."""
    if not findings:
        return make_check(
            catalog,
            rule_id,
            module_id=module_id,
            status=CheckStatus.PASSED,
            detail=passed_detail,
        )
    if any(finding.status is FindingStatus.ERROR for finding in findings):
        status = CheckStatus.ERROR
    elif any(finding.status is FindingStatus.FAILED for finding in findings):
        status = CheckStatus.FAILED
    elif any(finding.status is FindingStatus.WARNING for finding in findings):
        status = CheckStatus.WARNING
    else:
        status = CheckStatus.PASSED
    severity = min((finding.severity for finding in findings), key=lambda item: item.rank)
    confidence = min((finding.confidence for finding in findings), key=lambda item: item.rank)
    return make_check(
        catalog,
        rule_id,
        module_id=module_id,
        status=status,
        severity=severity,
        confidence=confidence,
        detail=f"{len(findings)} finding(s).",
    )


def _default_impact(severity: Severity) -> str:
    if severity in (Severity.CRITICAL, Severity.HIGH):
        return "This may cause a release failure or a significant distribution problem."
    if severity is Severity.MEDIUM:
        return "This may cause a reliability or compatibility problem after distribution."
    if severity is Severity.LOW:
        return "This is a recommended improvement for release quality."
    return "This is an informational observation."


def expected_executable_name(
    profile: ProjectProfile,
    specs: tuple[SpecInfo, ...],
) -> str | None:
    """Resolve the expected executable name from spec, project, or entry point."""
    for spec in specs:
        if spec.parse_error is not None:
            continue
        if spec.exe_name:
            return spec.exe_name
        if spec.collection_name:
            return spec.collection_name
    if profile.name:
        normalized = _normalize_name(profile.name)
        if normalized:
            return normalized
    if profile.entry_points:
        return PurePosixPath(profile.entry_points[0]).stem
    return None


def select_main_executable(
    inventory: ArtifactInventory,
    expected: str | None,
    target_os: HostOS,
    *,
    strict: bool = False,
) -> ArtifactFile | None:
    """Select the main executable without guessing between ambiguous candidates.

    ``strict`` is used for partial inventories: a single visible executable is only
    selected when it matches the expected name, because a skipped entry could hide a
    different main executable. The "only visible executable" fallback is disabled.
    """
    if expected:
        names = (
            (f"{expected}.exe", expected)
            if target_os is HostOS.WINDOWS
            else (expected, f"{expected}.exe")
        )
        for name in names:
            matches = inventory.by_name(name)
            if matches:
                return matches[0]
        if strict:
            return None
        # A single executable is stronger evidence than a guessed project name.
        executables = inventory.executables()
        if len(executables) == 1:
            return executables[0]
        return None
    executables = inventory.executables()
    if not strict and len(executables) == 1:
        return executables[0]
    return None


def _normalize_name(value: str) -> str | None:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "", value)
    return normalized or None
