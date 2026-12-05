"""Bounded traversal tests for fingerprinting."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from release_doctor.io.safe_fs import scan_files


def test_scan_files_reports_file_count_limit(tmp_path: Path) -> None:
    for index in range(3):
        (tmp_path / f"file{index}.py").write_text("", encoding="utf-8")
    result = scan_files(tmp_path, max_files=2)
    assert result.complete is False
    assert len(result.files) == 2
    assert any("maximum file count" in warning for warning in result.warnings)


def test_scan_files_reports_depth_limit(tmp_path: Path) -> None:
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)
    (nested / "deep.py").write_text("", encoding="utf-8")
    result = scan_files(tmp_path, max_depth=1)
    assert result.complete is False
    assert any("maximum directory depth" in warning for warning in result.warnings)


def test_scan_warning_paths_are_posix(tmp_path: Path) -> None:
    nested = tmp_path / "a" / "b"
    nested.mkdir(parents=True)
    (nested / "deep.py").write_text("", encoding="utf-8")
    result = scan_files(tmp_path, max_depth=1)
    assert result.warnings
    assert all("\\" not in warning for warning in result.warnings)


def test_scan_files_excludes_directories(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "main.py").write_text("", encoding="utf-8")
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "generated.py").write_text("", encoding="utf-8")
    result = scan_files(tmp_path)
    names = {path.name for path in result.files}
    assert "main.py" in names
    assert "generated.py" not in names


def test_scan_files_skips_symlinks(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("symlink creation may require elevated privileges on Windows")
    target = tmp_path / "target.py"
    target.write_text("", encoding="utf-8")
    link = tmp_path / "link.py"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation is unavailable")
    result = scan_files(tmp_path)
    assert result.files == (target,)
    assert "link.py" in result.skipped


def test_scan_files_is_deterministic(tmp_path: Path) -> None:
    for name in ("z.py", "a.py", "m.py"):
        (tmp_path / name).write_text("", encoding="utf-8")
    first = scan_files(tmp_path)
    second = scan_files(tmp_path)
    assert first == second
