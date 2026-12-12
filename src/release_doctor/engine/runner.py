"""Deterministic diagnostic execution engine."""

from __future__ import annotations

import logging
import time
import uuid
from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from datetime import UTC, datetime

from release_doctor.domain.enums import (
    AuditMode,
    Category,
    CheckStatus,
    CompletenessStatus,
    EngineStatus,
    FindingStatus,
    Severity,
    SkipReason,
    TargetSource,
)
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.domain.ids import format_finding_id
from release_doctor.domain.models import (
    AuditMetadata,
    AuditSummary,
    CheckResult,
    CiInfo,
    Completeness,
    DoctorReport,
    Evidence,
    Finding,
    ModuleError,
    ModuleResult,
    Readiness,
    ReleasePolicy,
    SkippedCheck,
    ToolInfo,
)
from release_doctor.engine.context import DiagnosticContext
from release_doctor.engine.policy import evaluate_policy
from release_doctor.engine.readiness import evaluate_readiness
from release_doctor.engine.registry import DiagnosticModule, ModuleRegistry
from release_doctor.platform.capabilities import missing_capabilities
from release_doctor.platform.targets import target_coverage_gap, target_matches
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog
from release_doctor.version import __version__

LOGGER = logging.getLogger(__name__)
_MAX_ERROR_MESSAGE = 500


class AuditEngine:
    """Execute registered modules with isolation, ordering, and aggregation."""

    def __init__(
        self,
        registry: ModuleRegistry,
        *,
        catalog: RuleCatalog | None = None,
        fail_on: Severity = Severity.HIGH,
        required_checks: Iterable[str] = (),
        allow_incomplete: bool = False,
        policy_profile: str = "default",
    ) -> None:
        self._registry = registry
        self._catalog = catalog if catalog is not None else build_default_catalog()
        self._fail_on = fail_on
        self._required_checks = tuple(required_checks)
        self._allow_incomplete = allow_incomplete
        self._policy_profile = policy_profile

    def run(self, context: DiagnosticContext, *, command: str = "doctor audit") -> DoctorReport:
        started_at = datetime.now(UTC)
        started_clock = time.monotonic()
        results: list[ModuleResult] = []
        deadline_error: ModuleError | None = None
        current_context = context

        for module in self._registry.ordered_modules():
            if current_context.deadline.expired():
                deadline_error = ModuleError(
                    code="SYS-004",
                    message=(
                        f"audit deadline exceeded before module {module.module_id!r} could run"
                    ),
                    module_id=module.module_id,
                )
                break
            result = self._execute(module, current_context)
            results.append(result)
            if result.project_profile is not None:
                current_context = replace(current_context, profile=result.project_profile)
                inferred = result.project_profile.target
                if current_context.target.source is TargetSource.UNKNOWN and inferred is not None:
                    current_context = replace(current_context, target=inferred)

        duration_ms = int((time.monotonic() - started_clock) * 1000)
        completed_at = datetime.now(UTC)
        return self._aggregate(
            context=current_context,
            results=results,
            deadline_error=deadline_error,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            command=command,
        )

    def _execute(self, module: DiagnosticModule, context: DiagnosticContext) -> ModuleResult:
        if not target_matches(module.applies_to, context.target):
            return ModuleResult(
                module_id=module.module_id,
                module_name=module.module_name,
                status=CheckStatus.NOT_APPLICABLE,
                notes=(f"target {context.target.id} does not match module applicability",),
            )

        missing = missing_capabilities(context.host, module.required_capabilities)
        if missing:
            return ModuleResult(
                module_id=module.module_id,
                module_name=module.module_name,
                status=CheckStatus.SKIPPED,
                skip_reason=SkipReason.CAPABILITY_UNAVAILABLE,
                notes=("missing host capabilities: " + ", ".join(missing),),
            )

        started = time.perf_counter()
        try:
            result = module.run(context)
        except (KeyboardInterrupt, SystemExit):
            raise
        except DiagnosticModuleError as exc:
            duration_ms = _elapsed_ms(started)
            return self._error_result(
                module,
                code=exc.code,
                message=_safe_message(str(exc)),
                duration_ms=duration_ms,
            )
        except Exception as exc:
            duration_ms = _elapsed_ms(started)
            LOGGER.debug("module %s crashed", module.module_id, exc_info=True)
            return self._error_result(
                module,
                code="SYS-002",
                message=_safe_message(f"{type(exc).__name__}: {exc}"),
                duration_ms=duration_ms,
            )

        duration_ms = _elapsed_ms(started)
        if not isinstance(result, ModuleResult):
            return self._error_result(
                module,
                code="SYS-002",
                message=(f"module returned an invalid result type: {type(result).__name__}"),
                duration_ms=duration_ms,
            )
        if result.module_id != module.module_id:
            return self._error_result(
                module,
                code="SYS-002",
                message=(
                    f"module returned result for {result.module_id!r}, "
                    f"expected {module.module_id!r}"
                ),
                duration_ms=duration_ms,
            )

        try:
            normalized = _normalize_module_result(result)
            return replace(normalized, duration_ms=duration_ms)
        except Exception as exc:  # invalid result boundary
            return self._error_result(
                module,
                code="SYS-002",
                message=_safe_message(f"invalid module result: {type(exc).__name__}: {exc}"),
                duration_ms=duration_ms,
            )

    def _error_result(
        self,
        module: DiagnosticModule,
        *,
        code: str,
        message: str,
        duration_ms: int,
    ) -> ModuleResult:
        rule = self._catalog.get(code) if code in self._catalog else self._catalog.get("SYS-002")
        finding = Finding(
            rule_id=rule.rule_id,
            module_id=module.module_id,
            category=Category.ENGINE,
            severity=rule.default_severity,
            confidence=rule.default_confidence,
            status=FindingStatus.ERROR,
            title=rule.title,
            description=rule.description,
            impact="The audit could not obtain a trustworthy result from this module.",
            recommendation=rule.remediation,
            evidence=(
                Evidence(
                    kind="MODULE_ERROR",
                    summary=message,
                    redacted=False,
                ),
            ),
        )
        check = CheckResult(
            check_id=rule.rule_id,
            module_id=module.module_id,
            status=CheckStatus.ERROR,
            title=rule.title,
            severity=rule.default_severity,
            confidence=rule.default_confidence,
            detail=message,
            duration_ms=duration_ms,
        )
        error = ModuleError(code=rule.rule_id, message=message, module_id=module.module_id)
        return ModuleResult(
            module_id=module.module_id,
            module_name=module.module_name,
            status=CheckStatus.ERROR,
            checks=(check,),
            findings=(finding,),
            errors=(error,),
            duration_ms=duration_ms,
        )

    def _aggregate(
        self,
        *,
        context: DiagnosticContext,
        results: list[ModuleResult],
        deadline_error: ModuleError | None,
        started_at: datetime,
        completed_at: datetime,
        duration_ms: int,
        command: str,
    ) -> DoctorReport:
        all_checks = tuple(check for result in results for check in result.checks)
        raw_findings = tuple(finding for result in results for finding in result.findings)
        findings = _assign_finding_ids(_deduplicate_findings(raw_findings))
        checks = _link_findings(all_checks, findings)

        errors = _deduplicate_errors(tuple(error for result in results for error in result.errors))
        if deadline_error is not None:
            errors = (*errors, deadline_error)

        skipped_checks: list[SkippedCheck] = []
        for result in results:
            if result.status is CheckStatus.SKIPPED and result.skip_reason is not None:
                detail = "; ".join(result.notes) or "module skipped"
                skipped_checks.append(
                    SkippedCheck(
                        check_id=result.module_id,
                        reason=result.skip_reason,
                        detail=detail,
                    )
                )
        for check in checks:
            if check.status is CheckStatus.SKIPPED and check.skip_reason is not None:
                skipped_checks.append(
                    SkippedCheck(
                        check_id=check.check_id,
                        reason=check.skip_reason,
                        detail=check.detail or check.title,
                    )
                )

        target_gap = target_coverage_gap(context.target)

        if (
            errors
            or any(result.status is CheckStatus.ERROR for result in results)
            or any(result.status is CheckStatus.SKIPPED for result in results)
            or any(check.status is CheckStatus.SKIPPED for check in checks)
            or not results
            or target_gap is not None
        ):
            completeness_status = CompletenessStatus.PARTIAL
        else:
            completeness_status = CompletenessStatus.COMPLETE

        completeness = Completeness(
            status=completeness_status,
            required_modules=self._registry.module_ids(),
            completed_modules=tuple(
                result.module_id
                for result in results
                if result.status not in (CheckStatus.ERROR, CheckStatus.SKIPPED)
            ),
            skipped_checks=tuple(skipped_checks),
            errors=errors,
        )

        severity_counter = Counter(finding.severity for finding in findings)
        status_counter = Counter(check.status for check in checks)
        summary = AuditSummary(
            modules_registered=len(self._registry),
            modules_executed=len(results),
            completed_modules=sum(
                1
                for result in results
                if result.status
                in (
                    CheckStatus.PASSED,
                    CheckStatus.FAILED,
                    CheckStatus.WARNING,
                    CheckStatus.NOT_APPLICABLE,
                )
            ),
            failed_modules=sum(1 for result in results if result.status is CheckStatus.FAILED),
            errored_modules=sum(1 for result in results if result.status is CheckStatus.ERROR),
            skipped_modules=sum(1 for result in results if result.status is CheckStatus.SKIPPED),
            findings_total=len(findings),
            severity_counts={severity: severity_counter.get(severity, 0) for severity in Severity},
            checks_total=len(checks),
            status_counts={status: status_counter.get(status, 0) for status in CheckStatus},
            completeness=completeness_status,
        )

        readiness: Readiness | None = None
        policy: ReleasePolicy | None = None
        if results:
            readiness = evaluate_readiness(
                findings=findings,
                checks=checks,
                completeness=completeness,
                ambiguities=context.profile.ambiguities,
                modules_executed=len(results),
                target_coverage_gap=target_gap,
            )
            policy = evaluate_policy(
                findings=findings,
                checks=checks,
                completeness=completeness,
                fail_on=self._fail_on,
                required_checks=self._required_checks,
                allow_incomplete=self._allow_incomplete,
                profile=self._policy_profile,
            )

        engine_status = (
            EngineStatus.PARTIAL
            if errors or any(result.status is CheckStatus.ERROR for result in results)
            else EngineStatus.COMPLETE
        )

        return DoctorReport(
            tool=ToolInfo(
                name="python-desktop-release-doctor",
                version=__version__,
                rule_catalog_version=self._catalog.version,
            ),
            audit=AuditMetadata(
                audit_id=str(uuid.uuid4()),
                mode=AuditMode.STATIC,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                command=command,
                engine_status=engine_status,
            ),
            project=context.profile,
            host=context.host,
            target=context.target,
            completeness=completeness,
            summary=summary,
            checks=checks,
            findings=findings,
            ci=CiInfo(enabled=False, exit_code=0),
            readiness=readiness,
            policy=policy,
        )


def _elapsed_ms(started: float) -> int:
    return int((time.perf_counter() - started) * 1000)


def _safe_message(message: str) -> str:
    collapsed = " ".join(message.split())
    if len(collapsed) > _MAX_ERROR_MESSAGE:
        return collapsed[: _MAX_ERROR_MESSAGE - 3] + "..."
    return collapsed or "unspecified module error"


def _normalize_module_result(result: ModuleResult) -> ModuleResult:
    statuses = {check.status for check in result.checks}
    if result.errors or CheckStatus.ERROR in statuses:
        status = CheckStatus.ERROR
    elif CheckStatus.FAILED in statuses:
        status = CheckStatus.FAILED
    elif CheckStatus.WARNING in statuses:
        status = CheckStatus.WARNING
    elif result.checks and statuses == {CheckStatus.SKIPPED}:
        status = CheckStatus.SKIPPED
    elif result.checks and statuses == {CheckStatus.NOT_APPLICABLE}:
        status = CheckStatus.NOT_APPLICABLE
    else:
        status = result.status

    skip_reason = result.skip_reason
    if status is CheckStatus.SKIPPED and skip_reason is None:
        skip_reason = next(
            (check.skip_reason for check in result.checks if check.skip_reason is not None),
            SkipReason.DISABLED_BY_CONFIG,
        )
    return replace(result, status=status, skip_reason=skip_reason)


def _deduplicate_errors(errors: Iterable[ModuleError]) -> tuple[ModuleError, ...]:
    """Collapse identical engine errors reported by more than one module.

    Two modules can inspect the same unreadable input and produce the same
    ``(code, message)``. Check-level results stay per-module; the completeness
    error list keeps the first record so the report does not repeat it.
    """
    seen: set[tuple[str, str]] = set()
    unique: list[ModuleError] = []
    for error in errors:
        key = (error.code, error.message)
        if key in seen:
            continue
        seen.add(key)
        unique.append(error)
    return tuple(unique)


def _deduplicate_findings(findings: Iterable[Finding]) -> tuple[Finding, ...]:
    ordered = sorted(findings, key=_finding_sort_key)
    seen: set[str] = set()
    unique: list[Finding] = []
    for finding in ordered:
        if finding.fingerprint in seen:
            continue
        seen.add(finding.fingerprint)
        unique.append(finding)
    return tuple(unique)


def _finding_sort_key(finding: Finding) -> tuple[int, str, str, int, int, str, str]:
    line = 0 if finding.location is None or finding.location.line is None else finding.location.line
    column = (
        0
        if finding.location is None or finding.location.column is None
        else finding.location.column
    )
    return (
        finding.severity.rank,
        finding.rule_id,
        finding.file or "",
        line,
        column,
        finding.title,
        finding.fingerprint,
    )


def _assign_finding_ids(findings: tuple[Finding, ...]) -> tuple[Finding, ...]:
    return tuple(
        finding.with_finding_id(format_finding_id(index))
        for index, finding in enumerate(findings, start=1)
    )


def _link_findings(
    checks: tuple[CheckResult, ...],
    findings: tuple[Finding, ...],
) -> tuple[CheckResult, ...]:
    by_rule: dict[tuple[str, str], list[str]] = {}
    for finding in findings:
        by_rule.setdefault((finding.rule_id, finding.module_id), []).append(finding.finding_id)
    linked: list[CheckResult] = []
    for check in checks:
        finding_ids = tuple(by_rule.get((check.check_id, check.module_id), ()))
        linked.append(check.with_finding_ids(finding_ids))
    return tuple(linked)
