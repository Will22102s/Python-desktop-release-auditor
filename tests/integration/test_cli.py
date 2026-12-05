"""CLI integration tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from release_doctor.cli.app import main
from release_doctor.version import __version__


def test_help_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--help"])
    assert exc.value.code == 0
    assert "usage:" in capsys.readouterr().out


def test_version_flag_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def test_no_command_returns_input_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().out


def test_invalid_command_exits_two() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["not-a-command"])
    assert exc.value.code == 2


def test_missing_path_exits_two() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["inspect"])
    assert exc.value.code == 2


def test_nonexistent_path_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["inspect", str(tmp_path / "missing")]) == 2
    assert "does not exist" in capsys.readouterr().err


def test_file_path_returns_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("data", encoding="utf-8")
    assert main(["inspect", str(file_path)]) == 2
    assert "not a directory" in capsys.readouterr().err


def test_inspect_valid_directory(project_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["inspect", str(project_dir)]) == 0
    output = capsys.readouterr().out
    assert "Path validation: OK" in output
    assert "Framework:" in output
    assert "Fingerprint findings:" in output


def test_inspect_target(project_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["inspect", str(project_dir), "--target", "windows-x64"]) == 0
    assert "windows-x64" in capsys.readouterr().out


def test_audit_runs_production_modules(
    project_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["audit", str(project_dir)]) == 1
    output = capsys.readouterr().out
    assert "7 registered" in output
    assert "Audit status:" in output
    assert "Project release readiness:" in output
    assert "Release policy: FAIL" in output
    assert "Static audit only" in output


def test_audit_accepts_artifact_and_installer(
    project_dir: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    artifact = tmp_path / "dist"
    artifact.mkdir()
    installer = tmp_path / "setup.iss"
    installer.write_text("[Setup]\n", encoding="utf-8")
    assert (
        main(
            [
                "audit",
                str(project_dir),
                "--artifact",
                str(artifact),
                "--installer",
                str(installer),
            ]
        )
        == 1
    )
    assert "Project release readiness:" in capsys.readouterr().out


def test_audit_invalid_target_returns_two(
    project_dir: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["audit", str(project_dir), "--target", "solaris-sparc"]) == 2
    assert "target" in capsys.readouterr().err


def test_rules_list(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "list"]) == 0
    output = capsys.readouterr().out
    assert "SYS-001" in output
    assert "SYS-005" in output


def test_rules_show(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "show", "SYS-002"]) == 0
    assert "Diagnostic module crashed" in capsys.readouterr().out


def test_rules_show_unknown_returns_two(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rules", "show", "NOPE-999"]) == 2
    assert "unknown rule" in capsys.readouterr().err


def test_rules_without_action_returns_two() -> None:
    assert main(["rules"]) == 2


def test_version_subcommand(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    assert __version__ in capsys.readouterr().out


def test_module_entrypoint() -> None:
    root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src")
    result = subprocess.run(
        [sys.executable, "-m", "release_doctor", "--version"],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert __version__ in result.stdout
