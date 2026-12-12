"""Diagnostic engine behavior tests."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from tests.support.context import make_context
from tests.support.engine import run_modules
from tests.support.modules import (
    BadResultModule,
    ControlledErrorModule,
    CrashModule,
    HighFindingModule,
    InfoModule,
    PassingModule,
    RecordingModule,
    SkippedModule,
    WrongIdModule,
    make_finding,
)

from release_doctor.domain.enums import (
    CheckStatus,
    CompletenessStatus,
    Confidence,
    EngineStatus,
    FindingStatus,
    HostOS,
    PolicyResult,
    ReadinessStatus,
    Severity,
    TargetSource,
)
from release_doctor.domain.models import CheckResult, TargetSpec
from release_doctor.engine.context import Deadline
from release_doctor.engine.registry import ModuleRegistry
from release_doctor.engine.runner import AuditEngine
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog


def test_zero_modules_is_incomplete_and_not_evaluated(project_dir: Path) -> None:
    report = run_modules(project_dir, [])
    assert report.summary.modules_registered == 0
    assert report.summary.modules_executed == 0
    assert report.summary.checks_total == 0
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is None
    assert report.policy is None
    assert report.audit.engine_status is EngineStatus.COMPLETE


def test_passing_module_is_ready(project_dir: Path) -> None:
    report = run_modules(
        project_dir,
        [PassingModule()],
        context=make_context(project_dir, target=parse_target("windows-x64")),
    )
    assert report.summary.modules_executed == 1
    assert report.summary.completed_modules == 1
    assert report.summary.findings_total == 0
    assert report.completeness.status is CompletenessStatus.COMPLETE
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION
    assert report.policy is not None
    assert report.policy.result.value == "PASS"


def test_unknown_target_is_incomplete_and_fails_default_policy(project_dir: Path) -> None:
    report = run_modules(project_dir, [PassingModule()])
    assert report.target.source is TargetSource.UNKNOWN
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any("target platform is unknown" in gap for gap in report.readiness.coverage_gaps)
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL


def test_non_windows_target_is_incomplete_and_fails_default_policy(project_dir: Path) -> None:
    report = run_modules(
        project_dir,
        [PassingModule()],
        context=make_context(project_dir, target=parse_target("linux-x64")),
    )
    assert report.target.id == "linux-x64"
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any(
        "linux-x64 is outside validated release coverage" in gap
        for gap in report.readiness.coverage_gaps
    )
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL


def test_allow_incomplete_relaxes_policy_but_not_readiness(project_dir: Path) -> None:
    registry = ModuleRegistry()
    registry.register(PassingModule())
    engine = AuditEngine(registry, allow_incomplete=True)
    report = engine.run(make_context(project_dir, target=parse_target("linux-x64")))
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert report.policy is not None
    assert report.policy.result is PolicyResult.PASS
    assert report.policy.allow_incomplete is True


def test_windows_target_with_skipped_check_is_unchanged(project_dir: Path) -> None:
    report = run_modules(
        project_dir,
        [SkippedModule()],
        context=make_context(project_dir, target=parse_target("windows-x64")),
    )
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert not any(
        "outside validated release coverage" in gap for gap in report.readiness.coverage_gaps
    )
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL


def test_info_finding_does_not_block_readiness(project_dir: Path) -> None:
    report = run_modules(
        project_dir,
        [InfoModule()],
        context=make_context(project_dir, target=parse_target("windows-x64")),
    )
    assert report.summary.findings_total == 1
    assert report.findings[0].status is FindingStatus.INFO
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION


def test_high_finding_requires_review_and_fails_default_policy(project_dir: Path) -> None:
    report = run_modules(project_dir, [HighFindingModule()])
    assert report.summary.findings_total == 1
    assert report.summary.severity_counts[Severity.HIGH] == 1
    assert report.findings[0].finding_id == "F-0001"
    assert report.findings[0].rule_id == "TST-002"
    assert report.checks[0].finding_ids == ("F-0001",)
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert report.policy is not None
    assert report.policy.result.value == "FAIL"


def test_multiple_findings_are_sorted_and_linked(project_dir: Path) -> None:
    module = RecordingModule(
        "test_multi",
        "Multi",
        status=CheckStatus.FAILED,
        checks=(
            CheckResult(
                check_id="TST-010",
                module_id="test_multi",
                status=CheckStatus.FAILED,
                title="High",
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            ),
            CheckResult(
                check_id="TST-011",
                module_id="test_multi",
                status=CheckStatus.WARNING,
                title="Medium",
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
            ),
        ),
        findings=(
            make_finding(
                module_id="test_multi",
                rule_id="TST-010",
                severity=Severity.HIGH,
                title="High finding",
            ),
            make_finding(
                module_id="test_multi",
                rule_id="TST-011",
                severity=Severity.MEDIUM,
                confidence=Confidence.MEDIUM,
                status=FindingStatus.WARNING,
                title="Medium finding",
            ),
        ),
    )
    report = run_modules(project_dir, [module])
    assert [finding.finding_id for finding in report.findings] == ["F-0001", "F-0002"]
    assert [finding.severity for finding in report.findings] == [Severity.HIGH, Severity.MEDIUM]
    assert report.checks[0].finding_ids == ("F-0001",)
    assert report.checks[1].finding_ids == ("F-0002",)
    assert report.summary.severity_counts[Severity.HIGH] == 1
    assert report.summary.severity_counts[Severity.MEDIUM] == 1


def test_empty_findings_are_valid(project_dir: Path) -> None:
    module = RecordingModule(
        "test_empty",
        "Empty",
        checks=(
            CheckResult(
                check_id="TST-020",
                module_id="test_empty",
                status=CheckStatus.PASSED,
                title="Pass",
            ),
        ),
    )
    report = run_modules(project_dir, [module])
    assert report.summary.findings_total == 0
    assert report.summary.checks_total == 1


def test_skipped_module_is_a_coverage_gap(project_dir: Path) -> None:
    report = run_modules(project_dir, [SkippedModule()])
    assert report.summary.skipped_modules == 1
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.completeness.skipped_checks
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert report.policy is not None
    assert report.policy.result.value == "FAIL"


def test_controlled_error_is_isolated(project_dir: Path) -> None:
    report = run_modules(project_dir, [ControlledErrorModule(), PassingModule()])
    assert report.summary.modules_executed == 2
    assert report.summary.errored_modules == 1
    assert report.summary.completed_modules == 1
    assert report.audit.engine_status is EngineStatus.PARTIAL
    assert any(finding.rule_id == "SYS-002" for finding in report.findings)
    assert any(check.check_id == "TST-001" for check in report.checks)


def test_failed_check_is_a_completed_module_not_an_error(project_dir: Path) -> None:
    report = run_modules(project_dir, [HighFindingModule()])
    assert report.summary.modules_executed == 1
    assert report.summary.completed_modules == 1
    assert report.summary.failed_modules == 1
    assert report.summary.errored_modules == 0
    assert report.summary.skipped_modules == 0
    assert report.audit.engine_status is EngineStatus.COMPLETE


def test_unexpected_exception_is_isolated(project_dir: Path) -> None:
    report = run_modules(project_dir, [CrashModule(), PassingModule()])
    assert report.summary.errored_modules == 1
    assert report.summary.completed_modules == 1
    error_finding = next(finding for finding in report.findings if finding.rule_id == "SYS-002")
    assert "RuntimeError" in error_finding.evidence[0].summary


def test_malformed_result_becomes_error(project_dir: Path) -> None:
    report = run_modules(project_dir, [BadResultModule()])
    assert report.summary.errored_modules == 1
    assert report.findings[0].rule_id == "SYS-002"


def test_wrong_result_module_id_becomes_error(project_dir: Path) -> None:
    report = run_modules(project_dir, [WrongIdModule()])
    assert report.summary.errored_modules == 1
    assert "expected" in report.findings[0].evidence[0].summary


def test_inconsistent_error_check_becomes_error(project_dir: Path) -> None:
    module = RecordingModule(
        "test_inconsistent",
        "Inconsistent",
        status=CheckStatus.PASSED,
        checks=(
            CheckResult(
                check_id="TST-050",
                module_id="test_inconsistent",
                status=CheckStatus.ERROR,
                title="Inconsistent error",
                severity=Severity.MEDIUM,
                confidence=Confidence.HIGH,
            ),
        ),
    )
    report = run_modules(project_dir, [module])
    assert report.summary.errored_modules == 1
    assert report.findings[0].rule_id == "SYS-002"


def test_deterministic_order_across_registration_order(project_dir: Path) -> None:
    module_a = RecordingModule(
        "test_a",
        "A",
        status=CheckStatus.FAILED,
        checks=(
            CheckResult(
                check_id="TST-030",
                module_id="test_a",
                status=CheckStatus.FAILED,
                title="A",
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            ),
        ),
        findings=(make_finding(module_id="test_a", rule_id="TST-030", title="A"),),
    )
    module_b = RecordingModule(
        "test_b",
        "B",
        status=CheckStatus.FAILED,
        checks=(
            CheckResult(
                check_id="TST-031",
                module_id="test_b",
                status=CheckStatus.FAILED,
                title="B",
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            ),
        ),
        findings=(make_finding(module_id="test_b", rule_id="TST-031", title="B"),),
    )
    first = run_modules(project_dir, [module_a, module_b])
    second = run_modules(project_dir, [module_b, module_a])
    assert [(f.rule_id, f.finding_id) for f in first.findings] == [
        (f.rule_id, f.finding_id) for f in second.findings
    ]


def test_target_mismatch_is_not_applicable(project_dir: Path) -> None:
    module = RecordingModule("test_target", "Target", applies_to=("windows-x64",))
    report = run_modules(project_dir, [module])
    assert report.summary.completed_modules == 1
    assert report.summary.skipped_modules == 0
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_missing_capability_skips_module(project_dir: Path) -> None:
    module = RecordingModule(
        "test_capability",
        "Capability",
        required_capabilities=("SIGNTOOL",),
    )
    report = run_modules(project_dir, [module])
    assert report.summary.skipped_modules == 1
    assert report.completeness.skipped_checks[0].reason.value == "CAPABILITY_UNAVAILABLE"


def test_deadline_exceeded_marks_partial(project_dir: Path) -> None:
    context = make_context(project_dir)
    ticks = iter([0.0, 10.0, 10.0, 10.0])
    deadline = Deadline(1.0, clock=lambda: next(ticks, 10.0))
    context = replace(context, deadline=deadline)
    report = run_modules(project_dir, [PassingModule()], context=context)
    assert report.summary.modules_executed == 0
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.completeness.errors[0].code == "SYS-004"
    assert report.readiness is None


def test_duplicate_findings_are_deduplicated(project_dir: Path) -> None:
    finding = make_finding(module_id="test_a", rule_id="TST-040", title="Duplicate")
    module_a = RecordingModule(
        "test_a",
        "A",
        status=CheckStatus.FAILED,
        findings=(finding,),
        checks=(
            CheckResult(
                check_id="TST-040",
                module_id="test_a",
                status=CheckStatus.FAILED,
                title="A",
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            ),
        ),
    )
    module_b = RecordingModule(
        "test_b",
        "B",
        status=CheckStatus.FAILED,
        findings=(replace(finding, module_id="test_b"),),
        checks=(
            CheckResult(
                check_id="TST-040",
                module_id="test_b",
                status=CheckStatus.FAILED,
                title="B",
                severity=Severity.HIGH,
                confidence=Confidence.HIGH,
            ),
        ),
    )
    report = run_modules(project_dir, [module_a, module_b])
    assert report.summary.findings_total == 1


def test_engine_reports_registered_module_count(project_dir: Path) -> None:
    registry = ModuleRegistry()
    registry.register(PassingModule())
    report = AuditEngine(registry, catalog=build_default_catalog()).run(make_context(project_dir))
    assert report.summary.modules_registered == 1
    assert report.summary.modules_executed == 1


def test_target_spec_serialization() -> None:
    target = TargetSpec(
        id="windows-x64",
        os=HostOS.WINDOWS,
        arch="x86_64",
        source=TargetSource.EXPLICIT,
    )
    assert target.as_dict() == {
        "id": "windows-x64",
        "os": "windows",
        "arch": "x86_64",
        "source": "EXPLICIT",
    }
