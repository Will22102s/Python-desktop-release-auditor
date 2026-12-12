"""V1.1 Phase 4 target coverage and policy tests (F-07 and F-08)."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from release_doctor.cli.app import main
from release_doctor.cli.context import create_context
from release_doctor.domain.enums import (
    CompletenessStatus,
    FindingStatus,
    PolicyResult,
    ReadinessStatus,
)
from release_doctor.engine.runner import AuditEngine
from release_doctor.modules import build_default_registry
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))


def audit(*args: str) -> int:
    return main(["audit", *args])


def run_target_audit(target: str | None, *, artifact: bool = True):
    context = create_context(
        root=FIXTURES / "healthy_pyside6",
        target_raw=target,
        artifact_root=ARTIFACTS / "healthy_pyside6" if artifact else None,
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    return AuditEngine(registry, catalog=catalog).run(context)


def test_non_windows_target_is_incomplete_and_requires_review() -> None:
    report = run_target_audit("linux-x64")
    assert report.target.id == "linux-x64"
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any(
        "linux-x64 is outside validated release coverage" in gap
        for gap in report.readiness.coverage_gaps
    )
    finding = next(item for item in report.findings if item.rule_id == "PROJ-012")
    assert finding.status is FindingStatus.WARNING
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_windows_target_is_not_a_target_coverage_gap() -> None:
    report = run_target_audit("windows-x64")
    assert report.target.id == "windows-x64"
    assert report.readiness is not None
    assert not any("validated release coverage" in gap for gap in report.readiness.coverage_gaps)
    assert not any(item.rule_id == "PROJ-012" for item in report.findings)
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_unknown_target_is_incomplete_and_requires_review() -> None:
    report = run_target_audit(None)
    assert report.target.id == "unknown"
    assert report.completeness.status is CompletenessStatus.PARTIAL
    assert report.readiness is not None
    assert report.readiness.status is ReadinessStatus.REVIEW_REQUIRED
    assert any("target platform is unknown" in gap for gap in report.readiness.coverage_gaps)
    assert report.policy is not None
    assert report.policy.result is PolicyResult.FAIL
    jsonschema.validate(report.as_dict(), SCHEMA)


def test_non_windows_target_exits_one_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "non-windows"
    code = audit(
        str(FIXTURES / "healthy_pyside6"),
        "--artifact",
        str(ARTIFACTS / "healthy_pyside6"),
        "--target",
        "linux-x64",
        "--ci",
        "--output",
        str(output),
    )
    assert code == 1
    stdout = capsys.readouterr().out
    assert "Coverage gaps:" in stdout
    assert "outside validated release coverage" in stdout
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["completeness"]["status"] == "PARTIAL"
    assert document["readiness"]["status"] == "REVIEW_REQUIRED"
    assert document["policy"]["result"] == "FAIL"
    assert document["ci"]["exit_code"] == 1
    jsonschema.validate(document, SCHEMA)


def test_unknown_target_exits_one_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "unknown"
    code = audit(
        str(FIXTURES / "healthy_pyside6"),
        "--artifact",
        str(ARTIFACTS / "healthy_pyside6"),
        "--ci",
        "--output",
        str(output),
    )
    assert code == 1
    stdout = capsys.readouterr().out
    assert "target platform is unknown" in stdout
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["completeness"]["status"] == "PARTIAL"
    assert document["readiness"]["status"] == "REVIEW_REQUIRED"
    assert document["policy"]["result"] == "FAIL"
    jsonschema.validate(document, SCHEMA)


def test_allow_incomplete_passes_policy_but_never_readiness(tmp_path: Path) -> None:
    output = tmp_path / "allowed"
    code = audit(
        str(FIXTURES / "healthy_pyside6"),
        "--artifact",
        str(ARTIFACTS / "healthy_pyside6"),
        "--target",
        "linux-x64",
        "--allow-incomplete",
        "--fail-on",
        "critical",
        "--ci",
        "--output",
        str(output),
    )
    assert code == 0
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["policy"]["result"] == "PASS"
    assert document["policy"]["allow_incomplete"] is True
    assert document["completeness"]["status"] == "PARTIAL"
    assert document["readiness"]["status"] == "REVIEW_REQUIRED"
    jsonschema.validate(document, SCHEMA)


def test_windows_target_policy_behavior_is_unchanged(tmp_path: Path) -> None:
    output = tmp_path / "windows"
    code = audit(
        str(FIXTURES / "missing_literal_resource"),
        "--target",
        "windows-x64",
        "--allow-incomplete",
        "--fail-on",
        "critical",
        "--ci",
        "--output",
        str(output),
    )
    assert code == 0
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["policy"]["result"] == "PASS"
    assert not any(
        "validated release coverage" in gap for gap in document["readiness"]["coverage_gaps"]
    )
    jsonschema.validate(document, SCHEMA)


def test_report_schema_still_rejects_invalid_documents() -> None:
    document = run_target_audit("linux-x64").as_dict()
    document.pop("target")
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(document, SCHEMA)


@pytest.mark.parametrize("raw", ["not-a-target", "solaris-x64", "windows-amd"])
def test_malformed_or_unsupported_target_is_a_cli_input_error(raw: str, tmp_path: Path) -> None:
    output = tmp_path / "invalid"
    code = audit(
        str(FIXTURES / "healthy_pyside6"),
        "--target",
        raw,
        "--ci",
        "--output",
        str(output),
    )
    assert code == 2
    assert not (output / "release-doctor-report.json").exists()
