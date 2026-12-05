"""Security-boundary tests for Phase 5 redaction and installer handling."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from tests.support.context import make_context

from release_doctor.cli.app import main
from release_doctor.domain.enums import HostOS
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.redaction import PatternRedactor
from release_doctor.modules import build_default_registry
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
_FAKE_TOKEN = "sk-proj-FAKE000000000000000000000000000000000000000000"


def test_cli_audit_never_prints_secret_values(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["audit", str(FIXTURES / "secret_leak")]) == 1
    captured = capsys.readouterr()
    assert _FAKE_TOKEN not in captured.out
    assert _FAKE_TOKEN not in captured.err
    assert "fixture-password-9f3a2b1c7d" not in captured.out


def test_report_dict_never_contains_secret_values() -> None:
    context = make_context(
        FIXTURES / "secret_leak",
        host_os=HostOS.LINUX,
        target=parse_target("windows-x64"),
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    report = AuditEngine(registry, catalog=catalog).run(context)
    payload = json.dumps(report.as_dict())
    assert _FAKE_TOKEN not in payload
    assert "fixture-password-9f3a2b1c7d" not in payload


def test_redactor_does_not_echo_secret_values() -> None:
    redactor = PatternRedactor()
    value = "ghp_FAKE000000000000000000000000000000"
    redacted = redactor.redact(f"token = {value}")
    assert value not in redacted
    assert "[REDACTED" in redacted


def test_security_scan_does_not_follow_symlink_outside_project(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    outside = tmp_path / "outside.env"
    outside.write_text(f"OPENAI_API_KEY={_FAKE_TOKEN}\n", encoding="utf-8")
    os.symlink(outside, project / "linked.env")

    context = make_context(
        project,
        host_os=HostOS.LINUX,
        target=parse_target("windows-x64"),
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    report = AuditEngine(registry, catalog=catalog).run(context)
    payload = json.dumps(report.as_dict())
    assert _FAKE_TOKEN not in payload
    assert not [finding for finding in report.findings if finding.rule_id == "SEC-003"]


def test_audit_does_not_run_installer_sections(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess

    sentinel = tmp_path / "installer-executed.txt"
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project / "installer.iss").write_text(
        "[Setup]\nAppName=Demo\nAppVersion=1.0\n"
        "[Run]\n"
        f'Filename: "cmd.exe"; Parameters: "/c echo x > {sentinel}"\n',
        encoding="utf-8",
    )

    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("installer execution is forbidden")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)

    context = make_context(
        project,
        host_os=HostOS.LINUX,
        target=parse_target("windows-x64"),
    )
    catalog = build_default_catalog()
    registry = build_default_registry(catalog)
    AuditEngine(registry, catalog=catalog).run(context)
    assert not sentinel.exists()
