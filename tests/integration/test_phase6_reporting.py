"""Phase 6 end-to-end reporting, configuration, and CI tests."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import jsonschema
import pytest

from release_doctor.cli.app import main

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
ARTIFACTS = ROOT / "tests" / "fixtures" / "artifacts"
REPORT_SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))
MANIFEST_SCHEMA = json.loads(
    (ROOT / "schemas" / "artifact-manifest.schema.json").read_text(encoding="utf-8")
)
_FAKE_TOKEN = "sk-proj-FAKE000000000000000000000000000000000000000000"
_FAKE_PASSWORD = "fixture-password-9f3a2b1c7d"


def audit(*args: str) -> int:
    return main(["audit", *args])


def test_output_writes_all_formats_and_valid_json(tmp_path: Path) -> None:
    output = tmp_path / "reports"
    code = audit(
        str(FIXTURES / "missing_literal_resource"),
        "--target",
        "windows-x64",
        "--output",
        str(output),
        "--format",
        "all",
    )
    assert code == 1
    json_path = output / "release-doctor-report.json"
    assert json_path.is_file()
    assert (output / "release-checklist.md").is_file()
    assert (output / "release-doctor-report.html").is_file()
    assert not (output / "artifact-manifest.json").exists()

    document = json.loads(json_path.read_text(encoding="utf-8"))
    jsonschema.validate(document, REPORT_SCHEMA)
    assert document["ci"] == {"enabled": False, "exit_code": 1}
    assert "artifacts" not in document


def test_output_without_format_writes_all_formats(tmp_path: Path) -> None:
    output = tmp_path / "default-formats"
    assert (
        audit(
            str(FIXTURES / "missing_literal_resource"),
            "--target",
            "windows-x64",
            "--output",
            str(output),
        )
        == 1
    )
    assert (output / "release-doctor-report.json").is_file()
    assert (output / "release-checklist.md").is_file()
    assert (output / "release-doctor-report.html").is_file()


def test_plain_audit_does_not_write_output(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    output = project / "release-doctor-output"
    assert not output.exists()
    assert audit(str(project), "--target", "windows-x64") == 1
    assert not output.exists()


def test_default_output_directory_is_project_relative(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    assert audit(str(project), "--target", "windows-x64", "--ci") == 1
    output = project / "release-doctor-output"
    assert (output / "release-doctor-report.json").is_file()
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["ci"]["enabled"] is True


def test_relative_output_directory_is_project_relative(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    monkeypatch.chdir(elsewhere)

    assert audit(str(project), "--target", "windows-x64", "--ci", "--output", "reports") == 1

    assert (project / "reports" / "release-doctor-report.json").is_file()
    assert not (elsewhere / "reports").exists()
    document = json.loads(
        (project / "reports" / "release-doctor-report.json").read_text(encoding="utf-8")
    )
    assert "--output reports" in document["audit"]["command"]


def test_format_without_output_uses_default_directory(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    assert (
        audit(
            str(project),
            "--target",
            "windows-x64",
            "--format",
            "markdown",
        )
        == 1
    )
    output = project / "release-doctor-output"
    assert (output / "release-checklist.md").is_file()
    assert not (output / "release-doctor-report.json").exists()


def test_output_path_that_is_a_file_exits_two(tmp_path: Path) -> None:
    output = tmp_path / "not-a-directory"
    output.write_text("x", encoding="utf-8")
    assert (
        audit(
            str(FIXTURES / "missing_literal_resource"),
            "--target",
            "windows-x64",
            "--output",
            str(output),
        )
        == 2
    )


def test_ci_writes_json_only(tmp_path: Path) -> None:
    output = tmp_path / "ci"
    code = audit(
        str(FIXTURES / "missing_literal_resource"),
        "--target",
        "windows-x64",
        "--ci",
        "--output",
        str(output),
    )
    assert code == 1
    assert (output / "release-doctor-report.json").is_file()
    assert not (output / "release-checklist.md").exists()
    assert not (output / "release-doctor-report.html").exists()
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["ci"] == {"enabled": True, "exit_code": 1}


def test_ci_rejects_html_generation(tmp_path: Path) -> None:
    output = tmp_path / "ci-html"
    assert (
        audit(
            str(FIXTURES / "missing_literal_resource"),
            "--ci",
            "--format",
            "html",
            "--output",
            str(output),
        )
        == 2
    )
    assert not output.exists()


def test_ci_with_markdown_writes_json_and_markdown(tmp_path: Path) -> None:
    output = tmp_path / "ci-md"
    assert (
        audit(
            str(FIXTURES / "missing_literal_resource"),
            "--target",
            "windows-x64",
            "--ci",
            "--format",
            "markdown",
            "--output",
            str(output),
        )
        == 1
    )
    assert (output / "release-doctor-report.json").is_file()
    assert (output / "release-checklist.md").is_file()
    assert not (output / "release-doctor-report.html").exists()


def test_artifact_manifest_is_written_and_summary_populated(tmp_path: Path) -> None:
    output = tmp_path / "artifact"
    code = audit(
        str(FIXTURES / "unsigned_windows_artifact"),
        "--artifact",
        str(ARTIFACTS / "unsigned_windows_artifact"),
        "--target",
        "windows-x64",
        "--output",
        str(output),
        "--format",
        "json",
    )
    assert code == 1
    manifest_path = output / "artifact-manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    jsonschema.validate(manifest, MANIFEST_SCHEMA)

    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    jsonschema.validate(document, REPORT_SCHEMA)
    artifacts = document["artifacts"]
    assert artifacts["file_count"] == manifest["file_count"]
    assert artifacts["total_bytes"] == manifest["total_bytes"]
    assert artifacts["manifest_path"].endswith("artifact-manifest.json")
    assert not Path(artifacts["manifest_path"]).is_absolute()


def test_output_refuses_overwrite_then_force(tmp_path: Path) -> None:
    output = tmp_path / "overwrite"
    args = [
        str(FIXTURES / "missing_literal_resource"),
        "--target",
        "windows-x64",
        "--output",
        str(output),
        "--format",
        "json",
    ]
    assert audit(*args) == 1
    before = (output / "release-doctor-report.json").read_bytes()
    assert audit(*args) == 2
    assert (output / "release-doctor-report.json").read_bytes() == before
    assert audit(*args, "--force") == 1
    assert (output / "release-doctor-report.json").read_bytes() != before


def test_invalid_config_exits_two_without_output(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project / "release-doctor.toml").write_text("[policy\n", encoding="utf-8")
    output = tmp_path / "out"
    assert audit(str(project), "--output", str(output)) == 2
    assert not output.exists()


def test_unknown_required_check_in_config_exits_two(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project / "release-doctor.toml").write_text(
        '[policy]\nrequired-checks = ["SEC-999"]\n',
        encoding="utf-8",
    )
    assert audit(str(project), "--output", str(tmp_path / "out")) == 2


def test_config_allow_incomplete_can_pass_incomplete_audit(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "healthy_resources", project)
    (project / "release-doctor.toml").write_text(
        "[policy]\nallow-incomplete = true\n",
        encoding="utf-8",
    )
    output = tmp_path / "out"
    assert (
        audit(
            str(project),
            "--target",
            "windows-x64",
            "--output",
            str(output),
            "--format",
            "json",
        )
        == 0
    )
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["policy"]["allow_incomplete"] is True
    assert document["policy"]["result"] == "PASS"
    assert document["completeness"]["status"] != "COMPLETE"


def test_cli_fail_on_overrides_config(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    (project / "release-doctor.toml").write_text(
        '[policy]\nfail-on = "critical"\nallow-incomplete = true\n',
        encoding="utf-8",
    )
    output = tmp_path / "out"
    base = [
        str(project),
        "--target",
        "windows-x64",
        "--output",
        str(output),
        "--format",
        "json",
    ]
    assert audit(*base) == 0
    assert audit(*base, "--fail-on", "high", "--force") == 1


def test_cli_required_check_replaces_configured_list(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "healthy_resources", project)
    (project / "release-doctor.toml").write_text(
        '[policy]\nrequired-checks = ["SEC-999"]\nallow-incomplete = true\n',
        encoding="utf-8",
    )
    output = tmp_path / "out"
    assert (
        audit(
            str(project),
            "--target",
            "windows-x64",
            "--required-check",
            "RES-001",
            "--output",
            str(output),
            "--format",
            "json",
        )
        == 0
    )


def test_required_check_failure_fails_policy(tmp_path: Path) -> None:
    project = tmp_path / "project"
    shutil.copytree(FIXTURES / "missing_literal_resource", project)
    (project / "release-doctor.toml").write_text(
        '[policy]\nrequired-checks = ["RES-001"]\nallow-incomplete = true\nfail-on = "critical"\n',
        encoding="utf-8",
    )
    output = tmp_path / "out"
    assert (
        audit(
            str(project),
            "--target",
            "windows-x64",
            "--output",
            str(output),
            "--format",
            "json",
        )
        == 1
    )
    document = json.loads((output / "release-doctor-report.json").read_text(encoding="utf-8"))
    assert document["policy"]["result"] == "FAIL"
    assert any("RES-001" in reason for reason in document["policy"]["reasons"])


def test_secret_redaction_across_all_formats(tmp_path: Path) -> None:
    output = tmp_path / "secrets"
    assert (
        audit(
            str(FIXTURES / "secret_leak"),
            "--target",
            "windows-x64",
            "--output",
            str(output),
            "--format",
            "all",
        )
        == 1
    )
    for name in (
        "release-doctor-report.json",
        "release-checklist.md",
        "release-doctor-report.html",
    ):
        text = (output / name).read_text(encoding="utf-8")
        assert _FAKE_TOKEN not in text
        assert _FAKE_PASSWORD not in text
        assert "[REDACTED" in text


def test_report_does_not_contain_absolute_project_paths(tmp_path: Path) -> None:
    output = tmp_path / "paths"
    project = (FIXTURES / "missing_literal_resource").resolve()
    assert (
        audit(
            str(project),
            "--target",
            "windows-x64",
            "--output",
            str(output),
            "--format",
            "json",
        )
        == 1
    )
    payload = (output / "release-doctor-report.json").read_text(encoding="utf-8")
    assert str(project) not in payload
    assert str(ROOT) not in payload


def test_exit_code_matrix(tmp_path: Path) -> None:
    output = tmp_path / "matrix"
    base = [
        str(FIXTURES / "missing_literal_resource"),
        "--target",
        "windows-x64",
        "--output",
        str(output),
        "--format",
        "json",
    ]
    assert audit(*base, "--allow-incomplete", "--fail-on", "critical") == 0
    assert audit(*base, "--allow-incomplete", "--fail-on", "high", "--force") == 1
    assert (
        audit(
            str(FIXTURES / "secret_leak"),
            "--target",
            "windows-x64",
            "--output",
            str(output),
            "--format",
            "json",
            "--allow-incomplete",
            "--fail-on",
            "critical",
            "--force",
        )
        == 1
    )
    assert audit(str(tmp_path / "missing-project")) == 2


def test_inspect_missing_config_returns_two(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    assert (
        main(
            [
                "inspect",
                str(project),
                "--config",
                str(tmp_path / "missing.toml"),
            ]
        )
        == 2
    )


def test_engine_failure_returns_three(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from release_doctor.cli import audit as audit_module
    from release_doctor.domain.errors import RegistryError

    def fail(*args: object, **kwargs: object) -> None:
        raise RegistryError("registry invariant failed")

    monkeypatch.setattr(audit_module, "build_default_registry", fail)
    assert audit(str(FIXTURES / "missing_literal_resource")) == 3
