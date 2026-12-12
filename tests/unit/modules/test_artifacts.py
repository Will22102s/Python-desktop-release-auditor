"""Release artifact module tests."""

from __future__ import annotations

import os
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from tests.support.context import make_context
from tests.support.pe_builder import build_pe

from release_doctor.domain.enums import (
    CheckStatus,
    Confidence,
    FindingStatus,
    HostOS,
    PackagerMode,
    Severity,
    SkipReason,
)
from release_doctor.domain.models import ProjectProfile
from release_doctor.io.limits import Limits
from release_doctor.modules.artifacts import ArtifactsModule
from release_doctor.platform.targets import parse_target
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"


def run_artifacts(
    project_root: Path,
    artifact_root: Path | None,
    *,
    target: str = "windows-x64",
    host_os: HostOS = HostOS.WINDOWS,
    packager: str = "PyInstaller",
    mode: PackagerMode = PackagerMode.ONEDIR,
    name: str | None = None,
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
        packager=packager,
        packager_mode=mode,
    )
    context = replace(context, profile=profile)
    return ArtifactsModule(build_default_catalog()).run(context)


def checks_by_id(result):
    return {check.check_id: check for check in result.checks}


def findings_by_rule(result, rule_id: str):
    return [finding for finding in result.findings if finding.rule_id == rule_id]


def test_no_artifact_skips_all_artifact_checks() -> None:
    result = run_artifacts(FIXTURES / "artifact_wrong_arch", None)
    assert result.status is CheckStatus.SKIPPED
    assert result.skip_reason is SkipReason.INPUT_NOT_PROVIDED
    assert all(check.status is CheckStatus.SKIPPED for check in result.checks)


def test_missing_expected_executable_is_critical(tmp_path: Path) -> None:
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", tmp_path / "Other1.exe")
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", tmp_path / "Other2.exe")
    result = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        tmp_path,
        name="WrongArch",
    )
    findings = findings_by_rule(result, "ART-001")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.CRITICAL
    assert findings[0].confidence is Confidence.HIGH


def test_single_differently_named_executable_is_used(tmp_path: Path) -> None:
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", tmp_path / "Actual.exe")
    result = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        tmp_path,
        name="WrongArch",
    )
    assert not findings_by_rule(result, "ART-001")
    assert any("expected executable name" in note for note in result.notes)


def test_wrong_architecture_is_failed_high() -> None:
    result = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        ARTIFACTS / "artifact_wrong_arch",
        name="WrongArch",
    )
    findings = findings_by_rule(result, "ART-002")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.HIGH
    assert "x86" in findings[0].evidence[0].summary


def test_missing_runtime_dll_is_warning(tmp_path: Path) -> None:
    shutil.copy(ARTIFACTS / "artifact_wrong_arch" / "WrongArch.exe", tmp_path / "WrongArch.exe")
    result = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        tmp_path,
        name="WrongArch",
        mode=PackagerMode.ONEDIR,
    )
    findings = findings_by_rule(result, "ART-003")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.HIGH
    assert findings[0].confidence is Confidence.MEDIUM


def _onedir_artifact(tmp_path: Path) -> tuple[Path, Path]:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\n"
        "exe = EXE(a.scripts, name='App')\n"
        "coll = COLLECT(exe, a.binaries, a.datas)\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    return project, artifact


def test_valid_versioned_runtime_dll_passes(tmp_path: Path) -> None:
    project, artifact = _onedir_artifact(tmp_path)
    (artifact / "python311.dll").write_bytes(build_pe(is_dll=True, has_version_info=False))
    result = run_artifacts(project, artifact, name="App")
    assert checks_by_id(result)["ART-003"].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "ART-003")


def test_stable_abi_runtime_dll_passes(tmp_path: Path) -> None:
    project, artifact = _onedir_artifact(tmp_path)
    (artifact / "python3.dll").write_bytes(build_pe(is_dll=True, has_version_info=False))
    result = run_artifacts(project, artifact, name="App")
    assert checks_by_id(result)["ART-003"].status is CheckStatus.PASSED
    assert not findings_by_rule(result, "ART-003")


def test_zero_byte_runtime_dll_warns(tmp_path: Path) -> None:
    project, artifact = _onedir_artifact(tmp_path)
    (artifact / "python311.dll").write_bytes(b"")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-003")
    assert len(findings) == 1
    assert "zero-byte" in findings[0].evidence[0].summary
    assert checks_by_id(result)["ART-003"].status is CheckStatus.WARNING


def test_unrelated_python_dll_name_warns(tmp_path: Path) -> None:
    project, artifact = _onedir_artifact(tmp_path)
    (artifact / "pythoncom.dll").write_bytes(build_pe(is_dll=True, has_version_info=False))
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-003")
    assert len(findings) == 1
    assert "No python3.dll or python3<version>.dll" in findings[0].evidence[0].summary
    assert checks_by_id(result)["ART-003"].status is CheckStatus.WARNING


def test_malformed_runtime_dll_warns(tmp_path: Path) -> None:
    project, artifact = _onedir_artifact(tmp_path)
    (artifact / "python311.dll").write_bytes(b"not a PE file")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-003")
    assert len(findings) == 1
    assert "not a PE file" in findings[0].evidence[0].summary
    assert checks_by_id(result)["ART-003"].status is CheckStatus.WARNING


def test_onefile_build_skips_runtime_dll_check(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    result = run_artifacts(project, artifact, name="App", mode=PackagerMode.ONEFILE)
    assert checks_by_id(result)["ART-003"].status is CheckStatus.NOT_APPLICABLE


def test_non_pe_executable_is_architecture_mismatch(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    (artifact / "App.exe").write_text("not a PE file\n", encoding="utf-8")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-002")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert findings[0].severity is Severity.HIGH


def test_unknown_target_arch_skips_architecture_check() -> None:
    from release_doctor.domain.enums import TargetSource
    from release_doctor.domain.models import TargetSpec

    context = make_context(
        FIXTURES / "artifact_wrong_arch",
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=ARTIFACTS / "artifact_wrong_arch",
    )
    context = replace(
        context,
        target=TargetSpec(
            id="windows-unknown",
            os=HostOS.WINDOWS,
            arch="unknown",
            source=TargetSource.INFERRED,
        ),
        profile=ProjectProfile(
            project_root=".",
            name="WrongArch",
            packager="PyInstaller",
            packager_mode=PackagerMode.ONEDIR,
        ),
    )
    result = ArtifactsModule(build_default_catalog()).run(context)
    check = checks_by_id(result)["ART-002"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.TARGET_MISMATCH


def test_development_artifact_is_failed(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    (artifact / "main.py").write_text("print('source')\n", encoding="utf-8")
    (artifact / ".git").mkdir()
    (artifact / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-004")
    assert len(findings) >= 2
    assert all(finding.status is FindingStatus.FAILED for finding in findings)
    assert all(finding.severity is Severity.HIGH for finding in findings)


def test_empty_directory_is_info(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    (artifact / "empty").mkdir()
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-005")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.INFO
    assert findings[0].severity is Severity.INFO


def test_large_file_is_warning(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import release_doctor.modules.artifacts.module as artifacts_module

    monkeypatch.setattr(artifacts_module, "_LARGE_FILE_BYTES", 10)
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    (artifact / "big.bin").write_bytes(b"x" * 64)
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-006")
    assert any(finding.file == "big.bin" for finding in findings)
    assert all(finding.status is FindingStatus.WARNING for finding in findings)


def test_missing_version_info_is_warning_on_windows(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "no_version_info" / "NoVersion.exe", artifact / "App.exe")
    result = run_artifacts(project, artifact, name="App", host_os=HostOS.WINDOWS)
    findings = findings_by_rule(result, "ART-007")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.LOW
    assert findings[0].confidence is Confidence.HIGH


def test_version_info_check_skips_on_linux(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    result = run_artifacts(project, artifact, name="App", host_os=HostOS.LINUX)
    check = checks_by_id(result)["ART-007"]
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE


def test_nested_executable_is_unexpected_layout(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    nested = artifact / "wrapped"
    nested.mkdir()
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", nested / "App.exe")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-008")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert findings[0].severity is Severity.MEDIUM


def test_nested_dist_directory_is_unexpected_layout(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    shutil.copy(ARTIFACTS / "healthy_resources" / "HealthyResources.exe", artifact / "App.exe")
    (artifact / "dist").mkdir()
    (artifact / "dist" / "old.txt").write_text("old", encoding="utf-8")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-008")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING


def _partial_artifact(
    tmp_path: Path,
    *,
    executable: bytes | None = None,
) -> tuple[Path, Path]:
    """Build a one-folder artifact with a visible executable and one symlink."""
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\n"
        "exe = EXE(a.scripts, name='App')\n"
        "coll = COLLECT(exe, a.binaries, a.datas)\n",
        encoding="utf-8",
    )
    (artifact / "App.exe").write_bytes(executable or build_pe())
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    os.symlink(outside, artifact / "linked.txt")
    return project, artifact


def test_symlink_in_artifact_is_partial_not_a_module_error(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    result = run_artifacts(project, artifact, name="App")
    assert result.status is not CheckStatus.ERROR
    assert result.errors == ()
    assert not any(finding.rule_id == "SYS-003" for finding in result.findings)
    assert any("skipped symlinked file" in note for note in result.notes)
    checks = checks_by_id(result)
    # Positive evidence from the visible executable is still evaluated.
    assert checks["ART-001"].status is CheckStatus.PASSED
    assert checks["ART-002"].status is CheckStatus.PASSED
    # Absence-based claims are skipped on a partial inventory.
    for rule_id in ("ART-004", "ART-005", "ART-006", "ART-008"):
        assert checks[rule_id].status is CheckStatus.SKIPPED
        assert checks[rule_id].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
        assert "incomplete" in (checks[rule_id].detail or "")
    # No runtime DLL is visible, so the check is unknown rather than a warning.
    assert checks["ART-003"].status is CheckStatus.SKIPPED


def test_symlinked_directory_marks_artifact_partial(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    (artifact / "linked.txt").unlink()
    outside = tmp_path / "outside_dir"
    outside.mkdir()
    (outside / "secret.txt").write_text("outside", encoding="utf-8")
    os.symlink(outside, artifact / "linked")
    result = run_artifacts(project, artifact, name="App")
    assert not any(finding.rule_id == "SYS-003" for finding in result.findings)
    assert any("skipped symlinked directory" in note for note in result.notes)
    assert checks_by_id(result)["ART-001"].status is CheckStatus.PASSED


def test_expected_executable_symlink_is_unknown_not_missing(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    (artifact / "App.exe").unlink()
    outside_exe = tmp_path / "outside.exe"
    outside_exe.write_bytes(build_pe())
    os.symlink(outside_exe, artifact / "App.exe")
    result = run_artifacts(project, artifact, name="App")
    checks = checks_by_id(result)
    # The expected executable is not visible; absence cannot be proven.
    assert checks["ART-001"].status is CheckStatus.SKIPPED
    assert checks["ART-001"].skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert not findings_by_rule(result, "ART-001")
    assert not any(finding.rule_id == "SYS-003" for finding in result.findings)


def test_partial_inventory_does_not_report_empty_directories(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    (artifact / "empty").mkdir()
    result = run_artifacts(project, artifact, name="App")
    check = checks_by_id(result)["ART-005"]
    # A skipped entry could be the only content of the directory.
    assert check.status is CheckStatus.SKIPPED
    assert check.skip_reason is SkipReason.CAPABILITY_UNAVAILABLE
    assert not findings_by_rule(result, "ART-005")


def test_visible_nested_layout_finding_survives_a_symlink(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    (artifact / "App.exe").unlink()
    nested = artifact / "nested"
    nested.mkdir()
    (nested / "App.exe").write_bytes(build_pe())
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-008")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING


def test_positive_architecture_finding_survives_a_symlink(tmp_path: Path) -> None:
    # A partial inventory must not hide a real, visible mismatch.
    project, artifact = _partial_artifact(
        tmp_path,
        executable=build_pe(machine=0x8664),
    )
    result = run_artifacts(
        project,
        artifact,
        name="App",
        target="windows-x64",
    )
    assert result.status is not CheckStatus.ERROR
    assert not findings_by_rule(result, "ART-002")  # x64 matches the target

    # Now make the visible executable 32-bit while the target stays x64.
    (artifact / "App.exe").write_bytes(build_pe(machine=0x14C))
    result = run_artifacts(project, artifact, name="App", target="windows-x64")
    findings = findings_by_rule(result, "ART-002")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    assert not any(finding.rule_id == "SYS-003" for finding in result.findings)


def test_visible_invalid_runtime_dll_still_warns_on_partial_inventory(tmp_path: Path) -> None:
    project, artifact = _partial_artifact(tmp_path)
    (artifact / "python311.dll").write_bytes(b"")
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-003")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.WARNING
    assert checks_by_id(result)["ART-003"].status is CheckStatus.WARNING


def test_limit_exhaustion_keeps_sys_003_but_evaluates_visible_files(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    (artifact / "App.exe").write_bytes(build_pe())
    (artifact / "zeta.bin").write_bytes(b"x")
    context = make_context(
        project,
        host_os=HostOS.WINDOWS,
        target=parse_target("windows-x64"),
        artifact_root=artifact,
    )
    context = replace(
        context,
        profile=ProjectProfile(
            project_root=".",
            name="App",
            packager="PyInstaller",
            packager_mode=PackagerMode.ONEDIR,
        ),
        limits=Limits(max_files=1),
    )
    result = ArtifactsModule(build_default_catalog()).run(context)
    assert result.status is CheckStatus.ERROR
    assert any(finding.rule_id == "SYS-003" for finding in result.findings)
    assert checks_by_id(result)["ART-001"].status is CheckStatus.PASSED


def test_empty_artifact_on_complete_inventory_reports_missing_executable(tmp_path: Path) -> None:
    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    result = run_artifacts(project, artifact, name="App")
    findings = findings_by_rule(result, "ART-001")
    assert len(findings) == 1
    assert findings[0].status is FindingStatus.FAILED
    # Absence conclusions are allowed because the inventory is complete.
    assert checks_by_id(result)["ART-004"].status is CheckStatus.PASSED
    assert not any(check.status is CheckStatus.SKIPPED for check in result.checks)


def test_malformed_version_resource_is_an_error(tmp_path: Path) -> None:
    from tests.support.pe_builder import build_pe

    project = tmp_path / "project"
    artifact = tmp_path / "artifact"
    project.mkdir()
    artifact.mkdir()
    (project / "app.spec").write_text(
        "a = Analysis(['main.py'])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    data = bytearray(build_pe())
    data[0x200 + 14 : 0x200 + 16] = b"\xff\xff"
    (artifact / "App.exe").write_bytes(bytes(data))
    result = run_artifacts(project, artifact, name="App", host_os=HostOS.WINDOWS)
    check = checks_by_id(result)["ART-007"]
    assert check.status is CheckStatus.ERROR
    assert result.status is CheckStatus.ERROR
    assert result.errors


def test_artifact_results_are_deterministic() -> None:
    first = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        ARTIFACTS / "artifact_wrong_arch",
        name="WrongArch",
    )
    second = run_artifacts(
        FIXTURES / "artifact_wrong_arch",
        ARTIFACTS / "artifact_wrong_arch",
        name="WrongArch",
    )
    projection = lambda result: (  # noqa: E731
        [(finding.rule_id, finding.fingerprint) for finding in result.findings],
        [(check.check_id, check.status.value) for check in result.checks],
    )
    assert projection(first) == projection(second)
