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
    assert main(["audit", str(project_dir)]) in (0, 1)
    assert not sentinel.exists()
    assert "evil" not in sys.modules


def test_audit_does_not_execute_pyinstaller_spec(project_dir: Path, tmp_path: Path) -> None:
    sentinel = tmp_path / "spec-executed.txt"
    (project_dir / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project_dir / "app.spec").write_text(
        f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n"
        "a = Analysis(['main.py'], datas=[])\n"
        "exe = EXE(a.scripts)\n",
        encoding="utf-8",
    )
    assert main(["audit", str(project_dir)]) in (0, 1)
    assert not sentinel.exists()


def test_audit_does_not_execute_release_artifact(project_dir: Path, tmp_path: Path) -> None:
    sentinel = tmp_path / "artifact-executed.txt"
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    executable = artifact / "App.exe"
    executable.write_text(
        f"#!/bin/sh\ntouch {sentinel}\n",
        encoding="utf-8",
    )
    executable.chmod(0o755)
    (project_dir / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project_dir / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=[])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    assert main(["audit", str(project_dir), "--artifact", str(artifact)]) in (0, 1)
    assert not sentinel.exists()


def test_audit_does_not_follow_artifact_symlink(
    project_dir: Path,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("OUTSIDE_SECRET_CONTENT", encoding="utf-8")
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    os.symlink(outside, artifact / "linked.txt")
    (project_dir / "main.py").write_text("def main():\n    pass\n", encoding="utf-8")
    (project_dir / "app.spec").write_text(
        "a = Analysis(['main.py'], datas=[])\nexe = EXE(a.scripts, name='App')\n",
        encoding="utf-8",
    )
    assert main(["audit", str(project_dir), "--artifact", str(artifact)]) in (0, 1)
    captured = capsys.readouterr()
    assert "OUTSIDE_SECRET_CONTENT" not in captured.out
    assert "OUTSIDE_SECRET_CONTENT" not in captured.err


def test_audit_does_not_modify_project(project_dir: Path) -> None:
    before = snapshot_tree(project_dir)
    assert main(["audit", str(project_dir)]) in (0, 1)
    assert snapshot_tree(project_dir) == before


def test_audit_does_not_invoke_shell(project_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        raise AssertionError("subprocess or shell execution is forbidden")

    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.setattr(subprocess, "Popen", forbidden)
    monkeypatch.setattr(os, "system", forbidden)
    assert main(["audit", str(project_dir)]) in (0, 1)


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
