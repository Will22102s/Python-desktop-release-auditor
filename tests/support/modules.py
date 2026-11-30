"""Test-only diagnostic modules.

These modules exist solely to exercise the registry and engine. They are never
registered in the production registry and never appear in a user audit.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from release_doctor.domain.enums import (
    Category,
    CheckStatus,
    Confidence,
    FindingStatus,
    Severity,
    SkipReason,
)
from release_doctor.domain.errors import DiagnosticModuleError
from release_doctor.domain.models import (
    CheckResult,
    Evidence,
    Finding,
    ModuleResult,
)
from release_doctor.engine.context import DiagnosticContext


def make_finding(
    *,
    rule_id: str = "TST-002",
    module_id: str = "test",
    severity: Severity = Severity.HIGH,
    confidence: Confidence = Confidence.HIGH,
    status: FindingStatus = FindingStatus.FAILED,
    title: str = "Test finding",
) -> Finding:
    return Finding(
        rule_id=rule_id,
        module_id=module_id,
        category=Category.ENGINE,
        severity=severity,
        confidence=confidence,
        status=status,
        title=title,
        description="Synthetic test finding.",
        impact="Used only to verify engine aggregation.",
        recommendation="No action; this is a test fixture.",
        evidence=(Evidence(kind="TEST", summary="synthetic evidence"),),
    )


def make_check(
    *,
    check_id: str = "TST-002",
    module_id: str = "test",
    status: CheckStatus = CheckStatus.FAILED,
    severity: Severity | None = Severity.HIGH,
    confidence: Confidence | None = Confidence.HIGH,
    skip_reason: SkipReason | None = None,
) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        module_id=module_id,
        status=status,
        title="Synthetic check",
        severity=severity,
        confidence=confidence,
        skip_reason=skip_reason,
    )


@dataclass
class RecordingModule:
    module_id: str
    module_name: str
    status: CheckStatus = CheckStatus.PASSED
    checks: tuple[CheckResult, ...] = ()
    findings: tuple[Finding, ...] = ()
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)
    calls: int = 0

    def run(self, context: DiagnosticContext) -> ModuleResult:
        self.calls += 1
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=self.status,
            checks=self.checks,
            findings=self.findings,
            skip_reason=(
                None if self.status is not CheckStatus.SKIPPED else SkipReason.INPUT_NOT_PROVIDED
            ),
        )


class PassingModule:
    module_id = "test_passing"
    module_name = "Passing test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
            checks=(
                CheckResult(
                    check_id="TST-001",
                    module_id=self.module_id,
                    status=CheckStatus.PASSED,
                    title="Passing test check",
                ),
            ),
        )


class HighFindingModule:
    module_id = "test_high"
    module_name = "High finding test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        finding = make_finding(module_id=self.module_id)
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.FAILED,
            checks=(
                CheckResult(
                    check_id="TST-002",
                    module_id=self.module_id,
                    status=CheckStatus.FAILED,
                    title="High test check",
                    severity=Severity.HIGH,
                    confidence=Confidence.HIGH,
                ),
            ),
            findings=(finding,),
        )


class InfoModule:
    module_id = "test_info"
    module_name = "Info test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        finding = make_finding(
            module_id=self.module_id,
            rule_id="TST-003",
            severity=Severity.INFO,
            status=FindingStatus.INFO,
            title="Informational test finding",
        )
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
            checks=(
                CheckResult(
                    check_id="TST-003",
                    module_id=self.module_id,
                    status=CheckStatus.PASSED,
                    title="Info test check",
                    severity=Severity.INFO,
                    confidence=Confidence.HIGH,
                ),
            ),
            findings=(finding,),
        )


class SkippedModule:
    module_id = "test_skipped"
    module_name = "Skipped test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.SKIPPED,
            skip_reason=SkipReason.INPUT_NOT_PROVIDED,
            checks=(
                CheckResult(
                    check_id="TST-007",
                    module_id=self.module_id,
                    status=CheckStatus.SKIPPED,
                    title="Skipped test check",
                    skip_reason=SkipReason.INPUT_NOT_PROVIDED,
                    detail="artifact not provided",
                ),
            ),
        )


class ControlledErrorModule:
    module_id = "test_controlled"
    module_name = "Controlled error test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        raise DiagnosticModuleError("controlled failure", module_id=self.module_id)


class CrashModule:
    module_id = "test_crash"
    module_name = "Crash test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        raise RuntimeError("unexpected boom")


class BadResultModule:
    module_id = "test_bad_result"
    module_name = "Bad result test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> object:
        return object()


class WrongIdModule:
    module_id = "test_wrong_id"
    module_name = "Wrong id test module"
    requires: Collection[str] = ()
    required_capabilities: Collection[str] = ()
    applies_to: Collection[str] = ("*",)

    def run(self, context: DiagnosticContext) -> ModuleResult:
        return ModuleResult(
            module_id="other_module",
            module_name="Other module",
            status=CheckStatus.PASSED,
        )
