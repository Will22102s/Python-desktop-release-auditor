"""CLI fingerprinting output and environment inference tests."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from release_doctor.cli.app import main
from release_doctor.cli.context import create_context
from release_doctor.domain.enums import TargetSource
from release_doctor.engine.runner import AuditEngine
from release_doctor.modules import build_default_registry
from release_doctor.rules.definitions import build_default_catalog

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "projects"
SCHEMA = json.loads((ROOT / "schemas" / "report.schema.json").read_text(encoding="utf-8"))


def test_inspect_prints_full_fingerprint_sections(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["inspect", str(FIXTURES / "healthy_pyside6"), "--target", "windows-x64"]) == 0
    output = capsys.readouterr().out
    for heading in (
        "PROJECT",
        "PYTHON",
        "DEPENDENCY MANAGEMENT",
        "BUILD BACKEND",
        "DESKTOP PACKAGING",
        "GUI FRAMEWORK",
        "ENTRY POINTS",
        "ENVIRONMENT",
        "FINGERPRINT RESULT",
    ):
        assert heading in output
    assert "Version: 1.0.0" in output
    assert "Scan status: COMPLETE" in output
    assert "Files inspected:" in output
    assert "Conflicts: 0" in output


def test_inspect_verbose_shows_evidence_detail(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        main(
            [
                "inspect",
                str(FIXTURES / "healthy_pyside6"),
                "--target",
                "windows-x64",
                "--verbose",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "static import of PySide6.QtWidgets" in output
    assert "build backend = Hatchling" in output


def test_inspect_infers_target_from_classifier(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["inspect", str(FIXTURES / "windows_classifier")]) == 0
    output = capsys.readouterr().out
    assert "windows-unknown (INFERRED)" in output
    assert "Target evidence: project classifiers" in output


@pytest.mark.parametrize(
    ("fixture", "packager"),
    [
        ("packager_cxfreeze_setup", "cx_Freeze"),
        ("packager_py2exe_setup", "py2exe"),
    ],
)
def test_inspect_setup_py_packager_is_detected(
    fixture: str,
    packager: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["inspect", str(FIXTURES / fixture), "--target", "windows-x64"]) == 0
    output = capsys.readouterr().out
    assert f"Detected: {packager}" in output


def test_inspect_exclude_skips_selected_directory(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        "[project]\nname = 'ExcludeApp'\nversion = '1.0.0'\nrequires-python = '>=3.11'\n",
        encoding="utf-8",
    )
    (tmp_path / "main.py").write_text("import tkinter\n", encoding="utf-8")
    generated = tmp_path / "generated"
    generated.mkdir()
    (generated / "gui.py").write_text("import PySide6\n", encoding="utf-8")

    assert main(["inspect", str(tmp_path), "--target", "windows-x64"]) == 0
    without_exclude = capsys.readouterr().out
    assert "Primary candidate: ambiguous" in without_exclude

    assert (
        main(
            [
                "inspect",
                str(tmp_path),
                "--target",
                "windows-x64",
                "--exclude",
                "generated",
            ]
        )
        == 0
    )
    with_exclude = capsys.readouterr().out
    assert "Primary candidate: Tkinter" in with_exclude


def test_inspect_malformed_metadata_is_honest_about_incomplete_scan(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        main(
            [
                "inspect",
                str(FIXTURES / "malformed_pyproject"),
                "--target",
                "windows-x64",
            ]
        )
        == 0
    )
    output = capsys.readouterr().out
    assert "Name: unknown (fingerprinting did not complete)" in output
    assert "Scan status: INCOMPLETE" in output
    assert "SYS-003" in output


def test_audit_uses_inferred_target_and_validates_schema() -> None:
    context = create_context(root=FIXTURES / "windows_classifier", target_raw=None)
    catalog = build_default_catalog()
    report = AuditEngine(build_default_registry(catalog), catalog=catalog).run(context)
    assert report.target.source is TargetSource.INFERRED
    assert report.target.id == "windows-unknown"
    assert not any(finding.rule_id == "PROJ-009" for finding in report.findings)
    jsonschema.validate(report.as_dict(), SCHEMA)
