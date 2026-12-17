"""Security module tests for Phase 5."""

from __future__ import annotations

import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path

from tests.support.context import make_context
from tests.support.pe_builder import build_pe

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import ModuleResult, ProjectProfile
from release_doctor.engine.registry import ModuleRegistry
from release_doctor.engine.runner import AuditEngine
from release_doctor.io.limits import Limits
from release_doctor.modules.artifacts import ArtifactsModule
from release_doctor.modules.security import SecurityModule
from release_doctor.parsing.authenticode import (
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_INVALID,
    STATE_UNSIGNED,
    STATE_UNVERIFIED,
    STATE_VALID,
    SignatureInfo,
    SigntoolVerifier,
)
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
_FAKE_TOKEN = "sk-proj-FAKE000000000000000000000000000000000000000000"


class FakeVerifier:
    def __init__(self, info: SignatureInfo) -> None:
        self.info = info
        self.calls: list[Path] = []

    def verify(self, path: Path) -> SignatureInfo:
        self.calls.append(path)
        return self.info


def run_security(
    project_root: Path,
    artifact_root: Path | None = None,
    *,
    target: str = "windows-x64",
    host_os: HostOS = HostOS.WINDOWS,
    name: str | None = None,
    verifier: FakeVerifier | None = None,
):
    context = make_context(
        project_root,
        host_os=host_os,
        target=parse_target(target),
        artifact_root=artifact_root,
    )
    profile = ProjectProfile(
        project_root=".",
        name=name or project_root.name,
        packager="PyInstaller",
    )
    context = replace(context, profile=profile)
    return SecurityModule(build_default_catalog(), verifier=verifier).run(context)


def checks_by_id(result):
    return {check.check_id: check for check in result.checks}


def findings_by_rule(result, rule_id: str):
    return [finding for finding in result.findings if finding.rule_id == rule_id]


def test_secret_leak_reports_environment_file_and_token() -> None:
    result = run_security(FIXTURES / "secret_leak")
    rule_ids = {finding.rule_id for finding in result.findings}
    assert {"SEC-002", "SEC-003"} <= rule_ids
    sec_002 = findings_by_rule(result, "SEC-002")[0]
    assert sec_002.status is FindingStatus.FAILED
    assert sec_002.severity is Severity.CRITICAL
    assert sec_002.confidence is Confidence.HIGH
    sec_003 = findings_by_rule(result, "SEC-003")[0]
    assert sec_003.status is FindingStatus.FAILED
    assert sec_003.severity is Severity.HIGH


def test_secret_value_never_appears_in_findings() -> None:
    result = run_security(FIXTURES / "secret_leak")
    payload = json.dumps([finding.as_dict() for finding in result.findings])
    assert _FAKE_TOKEN not in payload
    assert "fixture-password-9f3a2b1c7d" not in payload


def test_private_key_file_is_reported_as_key_material(tmp_path: Path) -> None:
    (tmp_path / "id_rsa").write_text(
        "-----BEGIN RSA PRIVATE KEY-----\n"
        "MIIEowIBAAKCAQEAfixturefixturefixturefixture\n"
        "-----END RSA PRIVATE KEY-----\n",
        encoding="utf-8",
    )
    result = run_security(tmp_path)
    rule_ids = {finding.rule_id for finding in result.findings}
    assert {"SEC-001", "SEC-002"} <= rule_ids
    sec_001 = findings_by_rule(result, "SEC-001")[0]
    assert sec_001.severity is Severity.CRITICAL
    assert sec_001.confidence is Confidence.HIGH


def test_no_artifact_skips_release_checks() -> None:
    result = run_security(FIXTURES / "secret_leak")
    checks = checks_by_id(result)
    for rule_id in ("SEC-004", "SEC-005", "SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.INPUT_NOT_PROVIDED


def test_unsigned_artifact_is_high() -> None:
    result = run_security(
        FIXTURES / "unsigned_windows_artifact",
        ARTIFACTS / "unsigned_windows_artifact",
    )
    findings = findings_by_rule(result, "SEC-006")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.HIGH
    checks = checks_by_id(result)
    for rule_id in ("SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.NOT_APPLICABLE


def test_signed_artifact_without_verifier_is_skipped() -> None:
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
    )
    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def test_valid_signature_passes_signature_checks() -> None:
    verifier = FakeVerifier(
        SignatureInfo(
            state=STATE_VALID,
            signer="Fixture Publisher",
            timestamped=True,
        )
    )
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.PASSED
    assert verifier.calls
    assert not findings_by_rule(result, "SEC-006")


def test_invalid_signature_is_critical() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_INVALID, detail="chain failure"))
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    findings = findings_by_rule(result, "SEC-007")
    assert len(findings) == 1
    assert findings[0].severity is Severity.CRITICAL
    assert findings[0].confidence is Confidence.HIGH


def test_expired_certificate_is_high() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_EXPIRED, detail="expired"))
    result = run_security(
        FIXTURES / "expired_certificate",
        ARTIFACTS / "expired_certificate",
        name="SignedApp",
        verifier=verifier,
    )
    findings = findings_by_rule(result, "SEC-008")
    assert len(findings) == 1
    assert findings[0].severity is Severity.HIGH
    assert not findings_by_rule(result, "SEC-007")


def test_missing_timestamp_is_warning() -> None:
    verifier = FakeVerifier(
        SignatureInfo(state=STATE_VALID, signer="Fixture Publisher", timestamped=False)
    )
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    findings = findings_by_rule(result, "SEC-009")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.MEDIUM


def test_signer_mismatch_is_warning() -> None:
    verifier = FakeVerifier(
        SignatureInfo(state=STATE_VALID, signer="Other Corporation", timestamped=True)
    )
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    findings = findings_by_rule(result, "SEC-010")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].confidence is Confidence.MEDIUM


def test_verifier_reports_unsigned() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_UNSIGNED))
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    assert len(findings_by_rule(result, "SEC-006")) == 1


def test_smartscreen_is_not_applicable() -> None:
    result = run_security(FIXTURES / "secret_leak")
    check = checks_by_id(result)["SEC-011"]
    assert check.status is CheckStatus.NOT_APPLICABLE
    assert "guidance" in (check.detail or "").lower()


def test_non_windows_target_skips_signature_checks() -> None:
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        target="linux-x64",
        host_os=HostOS.LINUX,
        name="SignedApp",
    )
    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.NOT_APPLICABLE


def test_development_database_and_debug_log_in_artifact(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    (artifact / "dev.db").write_text("synthetic", encoding="utf-8")
    (artifact / "app.log").write_text("synthetic", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    result = run_security(project, artifact, name="App")
    assert len(findings_by_rule(result, "SEC-004")) == 1
    assert len(findings_by_rule(result, "SEC-005")) == 1


def test_security_results_are_deterministic() -> None:
    first = run_security(FIXTURES / "secret_leak")
    second = run_security(FIXTURES / "secret_leak")
    assert [finding.as_dict() for finding in first.findings] == [
        finding.as_dict() for finding in second.findings
    ]


def test_unreadable_project_file_is_skipped_not_a_crash(tmp_path: Path) -> None:
    (tmp_path / "bad.env").write_bytes(b"\xff\xfe\x00broken")
    result = run_security(tmp_path)
    assert not findings_by_rule(result, "SEC-003")
    assert any("skipped unreadable" in note for note in result.notes)


def test_incomplete_artifact_scan_skips_release_checks(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    (artifact / "python311.dll").write_bytes(build_pe(is_dll=True))
    context = make_context(
        FIXTURES / "signed_valid_artifact",
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        profile=ProjectProfile(project_root=".", name="SignedApp", packager="PyInstaller"),
        limits=Limits(max_files=1),
    )
    result = SecurityModule(build_default_catalog()).run(context)
    checks = checks_by_id(result)
    for rule_id in ("SEC-004", "SEC-005", "SEC-006", "SEC-007"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def _partial_security_artifact(
    tmp_path: Path,
    *,
    executable_name: str = "App.exe",
    executable: bytes | None = None,
) -> tuple[Path, Path]:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / executable_name).write_bytes(executable or build_pe())
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    os.symlink(outside, artifact / "linked.txt")
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    return project, artifact


def test_partial_artifact_reports_visible_database_and_skips_clean_debug_check(
    tmp_path: Path,
) -> None:
    project, artifact = _partial_security_artifact(tmp_path)
    (artifact / "dev.db").write_text("synthetic", encoding="utf-8")
    result = run_security(project, artifact, name="App")
    assert len(findings_by_rule(result, "SEC-004")) == 1
    checks = checks_by_id(result)
    assert checks["SEC-005"].status is CheckStatus.SKIPPED
    assert checks["SEC-005"].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    # A clean secret scan cannot be claimed while the artifact is partial.
    assert checks["SEC-003"].status is CheckStatus.SKIPPED
    assert any("skipped symlinked file" in note for note in result.notes)


def test_partial_artifact_reports_visible_unsigned_executable(tmp_path: Path) -> None:
    project, artifact = _partial_security_artifact(
        tmp_path,
        executable=build_pe(has_signature=False),
    )
    result = run_security(project, artifact, name="App")
    findings = findings_by_rule(result, "SEC-006")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH


def test_partial_artifact_does_not_use_single_executable_fallback(tmp_path: Path) -> None:
    project, artifact = _partial_security_artifact(
        tmp_path,
        executable_name="Only.exe",
        executable=build_pe(has_signature=False),
    )
    result = run_security(project, artifact, name="App")
    check = checks_by_id(result)["SEC-006"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert not findings_by_rule(result, "SEC-006")


def test_partial_artifact_reports_visible_secret(tmp_path: Path) -> None:
    project, artifact = _partial_security_artifact(tmp_path)
    (artifact / "config.txt").write_text(
        f"OPENAI_API_KEY={_FAKE_TOKEN}\n",
        encoding="utf-8",
    )
    result = run_security(project, artifact, name="App")
    assert len(findings_by_rule(result, "SEC-003")) == 1
    payload = json.dumps([finding.as_dict() for finding in result.findings])
    assert _FAKE_TOKEN not in payload


def test_partial_artifact_skip_names_the_skipped_entry(tmp_path: Path) -> None:
    project, artifact = _partial_security_artifact(tmp_path)
    result = run_security(project, artifact, name="App")
    check = checks_by_id(result)["SEC-004"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    detail = check.detail or ""
    assert "skipped entries" in detail
    assert "bounds" not in detail


def test_partial_artifact_limit_is_named_not_called_bounds(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe())
    (artifact / "extra.txt").write_text("extra", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    context = make_context(
        project,
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        profile=ProjectProfile(project_root=".", name="App", packager="PyInstaller"),
        limits=Limits(max_files=1),
    )
    result = SecurityModule(build_default_catalog()).run(context)
    check = checks_by_id(result)["SEC-004"]
    assert check.status is CheckStatus.SKIPPED
    detail = check.detail or ""
    assert "maximum artifact file count" in detail
    assert "bounds" not in detail


def _removed_artifact_context(tmp_path: Path):
    """Build a valid context, then remove the artifact root to force a fatal error."""
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    context = make_context(
        project,
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        profile=ProjectProfile(project_root=".", name="App", packager="PyInstaller"),
    )
    artifact.rmdir()
    return context


def test_fatal_artifact_error_is_reported_as_an_error(tmp_path: Path) -> None:
    result = SecurityModule(build_default_catalog()).run(_removed_artifact_context(tmp_path))

    assert result.status is CheckStatus.ERROR
    checks = checks_by_id(result)
    for rule_id in ("SEC-004", "SEC-005", "SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.ERROR
        detail = checks[rule_id].detail or ""
        assert "could not be inspected" in detail
        assert "bounds" not in detail
    for rule_id in ("SEC-001", "SEC-002", "SEC-003"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        detail = checks[rule_id].detail or ""
        assert "could not be inspected" in detail
        assert "bounds" not in detail
    # The security module records the shared root error once; the engine collapses
    # the identical artifact-module record (see the next test).
    assert sum(error.code == "SYS-003" for error in result.errors) == 1


class _NoopFingerprint:
    module_id = "fingerprint"
    module_name = "Fingerprint"
    requires: tuple[str, ...] = ()
    required_capabilities: tuple[str, ...] = ()
    applies_to: tuple[str, ...] = ("*",)

    def run(self, context):  # type: ignore[no-untyped-def]
        return ModuleResult(
            module_id=self.module_id,
            module_name=self.module_name,
            status=CheckStatus.PASSED,
        )


def test_fatal_artifact_error_does_not_duplicate_sys_003(tmp_path: Path) -> None:
    context = _removed_artifact_context(tmp_path)
    catalog = build_default_catalog()
    registry = ModuleRegistry()
    registry.register(_NoopFingerprint())
    registry.register(ArtifactsModule(catalog))
    registry.register(SecurityModule(catalog))

    report = AuditEngine(registry).run(context)

    sys_errors = [error for error in report.completeness.errors if error.code == "SYS-003"]
    assert len(sys_errors) == 1


def test_planted_signtool_is_never_executed(
    tmp_path: Path,
    monkeypatch,
) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    marker = tmp_path / "marker"
    for directory in (project, project / "bin"):
        directory.mkdir(exist_ok=True)
        tool = directory / "signtool"
        tool.write_text(f"#!/bin/sh\ntouch '{marker}'\n", encoding="utf-8")
        tool.chmod(0o755)

    monkeypatch.chdir(project)
    monkeypatch.setenv("PATH", f"bin{os.pathsep}{os.environ.get('PATH', '')}")
    for name in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        monkeypatch.delenv(name, raising=False)

    context = make_context(
        project,
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        host=replace(
            context.host,
            capabilities={**context.host.capabilities, "SIGNTOOL": True},
        ),
        profile=ProjectProfile(project_root=".", name="App", packager="PyInstaller"),
    )
    result = SecurityModule(build_default_catalog()).run(context)

    assert not marker.exists()
    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def test_signtool_is_not_run_on_a_non_windows_host(
    tmp_path: Path,
    monkeypatch,
) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")

    calls: list[tuple[HostOS, dict[str, object]]] = []

    def fake_from_host(cls, host_os, **kwargs):  # type: ignore[no-untyped-def]
        calls.append((host_os, kwargs))
        return None

    monkeypatch.setattr(SigntoolVerifier, "from_host", classmethod(fake_from_host))

    context = make_context(
        project,
        host_os=HostOS.LINUX,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        host=replace(
            context.host,
            capabilities={**context.host.capabilities, "SIGNTOOL": True},
        ),
        profile=ProjectProfile(project_root=".", name="App", packager="PyInstaller"),
    )
    result = SecurityModule(build_default_catalog()).run(context)

    assert calls
    assert calls[0][0] is HostOS.LINUX
    assert calls[0][1]["excluded_roots"] == (project, artifact)
    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009", "SEC-010"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def test_external_artifact_symlink_target_is_never_scanned(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    outside = tmp_path / "outside.env"
    outside.write_text(f"OPENAI_API_KEY={_FAKE_TOKEN}\n", encoding="utf-8")
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe())
    os.symlink(outside, artifact / "linked.env")

    result = run_security(project, artifact, name="App")
    payload = json.dumps([finding.as_dict() for finding in result.findings])
    assert _FAKE_TOKEN not in payload
    assert not findings_by_rule(result, "SEC-002")
    assert not [
        finding for finding in findings_by_rule(result, "SEC-003") if finding.file == "linked.env"
    ]
    assert any("skipped symlinked file" in note for note in result.notes)


def test_ambiguous_main_executable_skips_signature_checks(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "One.exe").write_bytes(build_pe(has_signature=True))
    (artifact / "Two.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    result = run_security(project, artifact, name="App")
    checks = checks_by_id(result)
    assert checks["SEC-006"].status is CheckStatus.SKIPPED
    assert checks["SEC-006"].skip_reason is SkipReason.PROFILE_AMBIGUOUS


def test_non_pe_main_executable_is_not_applicable(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_text("not a PE", encoding="utf-8")
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    result = run_security(project, artifact, name="App")
    assert checks_by_id(result)["SEC-006"].status is CheckStatus.NOT_APPLICABLE


def test_malformed_pe_is_an_error_not_a_crash(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    data = bytearray(build_pe(has_signature=True))
    data[0x80 + 24 : 0x80 + 26] = b"\x00\x00"
    (artifact / "App.exe").write_bytes(bytes(data))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    result = run_security(project, artifact, name="App")
    assert result.status is CheckStatus.ERROR
    assert checks_by_id(result)["SEC-006"].status is CheckStatus.ERROR


def test_verifier_error_is_a_module_error() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_ERROR, detail="verifier crashed"))
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    assert result.status is CheckStatus.ERROR
    assert any(error.code == "SYS-003" for error in result.errors)


def test_unverified_signature_skips_sec_007() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_UNVERIFIED, detail="unrecognized"))
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    checks = checks_by_id(result)
    assert checks["SEC-007"].status is CheckStatus.SKIPPED
    assert checks["SEC-008"].status is CheckStatus.SKIPPED
    assert checks["SEC-006"].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "SEC-007")


def test_recognized_success_markers_pass_signature_checks(
    tmp_path: Path,
    monkeypatch,
) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    tool = tmp_path / "signtool.exe"
    tool.write_bytes(build_pe())

    def fake_run(args, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            args,
            0,
            "Issued to: Fixture Publisher\n"
            "Successfully verified: App.exe\n"
            "The signature is timestamped: 2026-01-01 00:00:00\n",
            "",
        )

    monkeypatch.setattr("release_doctor.parsing.authenticode.subprocess.run", fake_run)
    verifier = SigntoolVerifier(tool, trusted_root=tmp_path)
    result = run_security(project, artifact, name="App", verifier=verifier)

    checks = checks_by_id(result)
    for rule_id in ("SEC-006", "SEC-007", "SEC-008", "SEC-009"):
        assert checks[rule_id].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "SEC-007")


def test_recognized_rejection_marker_is_critical(
    tmp_path: Path,
    monkeypatch,
) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    tool = tmp_path / "signtool.exe"
    tool.write_bytes(build_pe())

    def fake_run(args, **kwargs):  # type: ignore[no-untyped-def]
        return subprocess.CompletedProcess(
            args,
            1,
            "SignTool Error: A certificate chain could not be built.",
            "",
        )

    monkeypatch.setattr("release_doctor.parsing.authenticode.subprocess.run", fake_run)
    verifier = SigntoolVerifier(tool, trusted_root=tmp_path)
    result = run_security(project, artifact, name="App", verifier=verifier)

    findings = findings_by_rule(result, "SEC-007")
    assert len(findings) == 1
    assert findings[0].severity is Severity.CRITICAL


def test_missing_declared_publisher_skips_sec_010(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    verifier = FakeVerifier(SignatureInfo(state=STATE_VALID, signer="Someone", timestamped=True))
    result = run_security(project, artifact, name="App", verifier=verifier)
    check = checks_by_id(result)["SEC-010"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.INPUT_NOT_PROVIDED


def test_missing_signer_skips_sec_010() -> None:
    verifier = FakeVerifier(SignatureInfo(state=STATE_VALID, signer=None, timestamped=True))
    result = run_security(
        FIXTURES / "signed_valid_artifact",
        ARTIFACTS / "signed_windows_artifact",
        name="SignedApp",
        verifier=verifier,
    )
    check = checks_by_id(result)["SEC-010"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def test_poetry_author_is_used_as_declared_publisher(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    (artifact / "App.exe").write_bytes(build_pe(has_signature=True))
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project / "pyproject.toml").write_text(
        '[tool.poetry]\nname = "App"\nversion = "1.0"\nauthors = ["Acme <dev@example.invalid>"]\n',
        encoding="utf-8",
    )
    verifier = FakeVerifier(SignatureInfo(state=STATE_VALID, signer="Acme", timestamped=True))
    result = run_security(project, artifact, name="App", verifier=verifier)
    assert checks_by_id(result)["SEC-010"].status is CheckStatus.PASSED
