"""Path validation tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from release_doctor.domain.errors import InputError
from release_doctor.io.safe_fs import (
    is_relative_to,
    resolve_directory,
    resolve_file,
    resolve_optional_directory,
    resolve_optional_file,
)


def test_relative_path_is_resolved(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.chdir(tmp_path)
    assert resolve_directory("project") == root.resolve()


def test_absolute_path_with_spaces_and_unicode(tmp_path: Path) -> None:
    root = tmp_path / "My Project ü"
    root.mkdir()
    assert resolve_directory(str(root)) == root.resolve()


def test_missing_path_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InputError, match="does not exist"):
        resolve_directory(str(tmp_path / "missing"))


def test_file_is_rejected_as_directory(tmp_path: Path) -> None:
    file_path = tmp_path / "file.txt"
    file_path.write_text("data", encoding="utf-8")
    with pytest.raises(InputError, match="not a directory"):
        resolve_directory(str(file_path))


def test_file_resolution(tmp_path: Path) -> None:
    file_path = tmp_path / "installer.iss"
    file_path.write_text("data", encoding="utf-8")
    assert resolve_file(str(file_path)) == file_path.resolve()


def test_optional_paths(tmp_path: Path) -> None:
    assert resolve_optional_directory(None, label="artifact") is None
    assert resolve_optional_file(None, label="installer") is None
    root = tmp_path / "artifact"
    root.mkdir()
    assert resolve_optional_directory(str(root), label="artifact") == root.resolve()


def test_symlink_to_directory_is_resolved(tmp_path: Path) -> None:
    if os.name == "nt":
        pytest.skip("symlink creation may require elevated privileges on Windows")
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError:
        pytest.skip("symlink creation is unavailable")
    assert resolve_directory(str(link)) == target.resolve()


def test_inaccessible_directory_is_rejected(tmp_path: Path) -> None:
    if os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        pytest.skip("permission checks are not meaningful for this user")
    root = tmp_path / "locked"
    root.mkdir()
    root.chmod(0)
    try:
        with pytest.raises(InputError, match="not readable"):
            resolve_directory(str(root))
    finally:
        root.chmod(0o700)


def test_is_relative_to(tmp_path: Path) -> None:
    root = tmp_path / "root"
    child = root / "child"
    child.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    assert is_relative_to(child, root)
    assert not is_relative_to(outside, root)
