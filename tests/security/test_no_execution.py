"""Security boundary tests for Phase 1 commands."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests.support.context import make_context, snapshot_tree

from release_doctor.cli.app import main


def test_audit_does_not_import_or_execute_target(project_dir: Path, tmp_path: Path) -> None:
    sentinel = tmp_path / "imported.txt"
    (project_dir / "evil.py").write_text(
        f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n",
        encoding="utf-8",
    )
    assert main(["audit", str(project_dir)]) == 0
    assert not sentinel.exists()
    assert "evil" not in sys.modules


def test_audit_does_not_modify_project(project_dir: Path) -> None:
    before = snapshot_tree(project_dir)
    assert main(["audit", str(project_dir)]) == 0
    assert snapshot_tree(project_dir) == before


def test_audit_does_not_invoke_shell(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("subprocess or shell execution is forbidden")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    assert main(["audit", str(project_dir)]) == 0


def test_context_creation_does_not_execute_target(project_dir: Path, tmp_path: Path) -> None:
    sentinel = tmp_path / "context-imported.txt"
    (project_dir / "evil.py").write_text(
        f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n",
        encoding="utf-8",
    )
    make_context(project_dir)
    assert not sentinel.exists()


def test_cli_error_does_not_echo_file_contents(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("SUPER_SECRET_TOKEN_VALUE", encoding="utf-8")
    assert main(["inspect", str(secret)]) == 2
    captured = capsys.readouterr()
    assert "SUPER_SECRET_TOKEN_VALUE" not in captured.out
    assert "SUPER_SECRET_TOKEN_VALUE" not in captured.err
