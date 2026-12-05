"""Phase 5 end-to-end audit tests for security and installer inspection."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
from tests.support.context import make_context

from release_doctor.domain.enums import (
    CheckStatus,
    HostOS,
    ReadinessStatus,
    SkipReason,
)
from release_doctor.engine.runner import AuditEngine
from release_doctor.modules import build_default_registry
from release_doctor.parsing.authenticode import STATE_VALID, SignatureInfo
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))
_FAKE_TOKEN = "sk-proj-FAKE000000000000000000000000000000000000000000"


class FakeVerifier:
    def __init__(self, info: SignatureInfo) -> None:
        self.info = info

    def verify(self, path: Path) -> SignatureInfo:
        return self.info


def run_audit(
    name: str,
    *,
    artifact: str | None = None,
    host_os: HostOS = HostOS.WINDOWS,
    verifier: FakeVerifier | None = None,
):
    context = make_context(
        FIXTURES / name,
        host_os=host_os,
        target=parse_target("windows-x64"),
        artifact_root=None if artifact is None else ARTIFACTS / artifact,
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog, signature_verifier=verifier)
    return AuditEngine(registry, catalog=catalog).run(context)


def checks_by_id(report):
    return {check.check_id: check for check in report.checks}


def findings_by_rule(report, rule_id: str):
    return [finding for finding in report.findings if finding.rule_id == rule_id]


def test_secret_leak_blocks_release() -> None:
    report = run_audit("secret_leak")
    assert len(findings_by_rule(report, "SEC-002")) == 1
    assert len(findings_by_rule(report, "SEC-003")) == 2
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.BLOCKED
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_secret_leak_report_never_contains_the_value() -> None:
    report = run_audit("secret_leak")
    payload = json.dumps(report.as_dict())
    assert _FAKE_TOKEN not in payload
    assert "fixture-password-9f3a2b1c7d" not in payload
    assert "[REDACTED" in payload


def test_unsigned_artifact_reports_sec_006() -> None:
    report = run_audit(
        "unsigned_windows_artifact",
        artifact="unsigned_windows_artifact",
    )
    findings = findings_by_rule(report, "SEC-006")
    assert len(findings) == 1
    assert findings[0].severity.value == "HIGH"
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_signed_artifact_with_valid_verifier_is_ready() -> None:
    verifier = FakeVerifier(
        SignatureInfo(
            state=STATE_VALID,
            signer="Fixture Publisher",
            timestamped=True,
        )
    )
    report = run_audit(
        "signed_valid_artifact",
        artifact="signed_windows_artifact",
        verifier=verifier,
    )
    assert not [finding for finding in report.findings if finding.rule_id.startswith("SEC-")]
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.READY_FOR_MANUAL_VALIDATION
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_signed_artifact_without_verifier_requires_review() -> None:
    report = run_audit(
        "signed_valid_artifact",
        artifact="signed_windows_artifact",
    )
    checks = checks_by_id(report)
    assert checks["SEC-006"].status is CheckStatus.SKIPPED
    assert checks["SEC-006"].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED


def test_installer_overwrite_audit_reports_installer_findings() -> None:
    report = run_audit("installer_overwrite")
    assert len(findings_by_rule(report, "INST-002")) == 1
    assert len(findings_by_rule(report, "INST-003")) == 1
    assert len(findings_by_rule(report, "INST-004")) == 1
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_nsis_project_reports_detection_only() -> None:
    report = run_audit("nsis_project")
    findings = findings_by_rule(report, "INST-008")
    assert len(findings) == 1
    assert findings[0].status.value == "INFO"
    check = checks_by_id(report)["INST-008"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.UNSUPPORTED_PACKAGER


def test_phase5_audit_is_deterministic() -> None:
    first = run_audit("installer_overwrite")
    second = run_audit("installer_overwrite")

    def projection(report):
        return [
            (finding.rule_id, finding.file, finding.severity.value, finding.confidence.value)
            for finding in report.findings
        ]

    assert projection(first) == projection(second)
    assert first.summary.findings_total == second.summary.findings_total


def test_phase5_report_has_no_absolute_fixture_paths() -> None:
    report = run_audit("installer_overwrite")
    assert str(FIXTURES) not in json.dumps(report.as_dict())
