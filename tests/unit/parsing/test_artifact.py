"""Release-artifact inventory tests."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from release_doctor.parsing.artifact import empty_directories, scan_artifact


def test_inventory_collects_files_dirs_and_sizes(tmp_path: Path) -> None:
    (tmp_path / "App.exe").write_bytes(b"x" * 10)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "data.txt").write_text("data", encoding="utf-8")
    inventory = scan_artifact(tmp_path)
    assert inventory.complete is True
    assert [item.path for item in inventory.files] == ["App.exe", "sub/data.txt"]
    assert inventory.total_bytes == 14
    assert "sub" in inventory.dirs
    assert inventory.executables()[0].path == "App.exe"


def test_skipped_development_directories_are_recorded_not_traversed(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("secret", encoding="utf-8")
    (tmp_path / "App.exe").write_bytes(b"x")
    inventory = scan_artifact(tmp_path)
    assert ".git" in inventory.dirs
    assert ".git" in inventory.skipped_dirs
    assert not any(item.path.startswith(".git/") for item in inventory.files)


def test_symlink_is_not_followed(tmp_path: Path) -> None:
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    os.symlink(outside, artifact / "linked.txt")
    inventory = scan_artifact(artifact)
    assert inventory.complete is False
    assert inventory.partial is True
    assert not inventory.files
    assert any("symlinked file" in warning for warning in inventory.warnings)
    assert inventory.skipped_entries == ("linked.txt",)
    assert inventory.scan_errors == ()
    assert inventory.incomplete_reason is not None
    assert "linked.txt" in inventory.incomplete_reason


def test_symlinked_entry_is_not_treated_as_a_scan_error(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    os.symlink(outside, artifact / "linked_dir")
    inventory = scan_artifact(artifact)
    assert inventory.partial is True
    assert inventory.scan_errors == ()
    assert inventory.skipped_entries == ("linked_dir",)
    assert any("symlinked directory" in warning for warning in inventory.warnings)


def test_empty_directories_are_detected(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()
    (tmp_path / "full").mkdir()
    (tmp_path / "full" / "file.txt").write_text("x", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    inventory = scan_artifact(tmp_path)
    assert empty_directories(inventory) == ("empty",)


def test_file_limit_marks_inventory_incomplete(tmp_path: Path) -> None:
    for index in range(3):
        (tmp_path / f"file{index}.txt").write_text("x", encoding="utf-8")
    inventory = scan_artifact(tmp_path, max_files=2)
    assert inventory.complete is False
    assert inventory.partial is True
    assert len(inventory.files) == 2
    assert any("maximum artifact file count" in warning for warning in inventory.warnings)
    # An exhausted bound is a genuine scan error, unlike a deliberate symlink skip.
    assert inventory.scan_errors
    assert any("maximum artifact file count" in error for error in inventory.scan_errors)


def test_missing_root_is_an_error(tmp_path: Path) -> None:
    inventory = scan_artifact(tmp_path / "missing")
    assert inventory.complete is False
    assert inventory.error is not None
    assert inventory.partial is False


def test_file_root_is_an_error(tmp_path: Path) -> None:
    target = tmp_path / "file.txt"
    target.write_text("x", encoding="utf-8")
    inventory = scan_artifact(target)
    assert inventory.complete is False
    assert inventory.error == "artifact root is not a directory"


def test_symlinked_directory_is_not_followed(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    artifact = tmp_path / "artifact"
    artifact.mkdir()
    os.symlink(outside, artifact / "linked")
    inventory = scan_artifact(artifact)
    assert inventory.complete is False
    assert any("symlinked directory" in warning for warning in inventory.warnings)


def test_max_depth_marks_inventory_incomplete(tmp_path: Path) -> None:
    deep = tmp_path / "a" / "b" / "c"
    deep.mkdir(parents=True)
    (deep / "file.txt").write_text("x", encoding="utf-8")
    inventory = scan_artifact(tmp_path, max_depth=1)
    assert inventory.complete is False
    assert any("maximum directory depth" in warning for warning in inventory.warnings)


def test_max_total_bytes_marks_inventory_incomplete(tmp_path: Path) -> None:
    (tmp_path / "large.bin").write_bytes(b"x" * 20)
    inventory = scan_artifact(tmp_path, max_total_bytes=10)
    assert inventory.complete is False
    assert any("maximum artifact size" in warning for warning in inventory.warnings)


def test_inventory_lookup_helpers(tmp_path: Path) -> None:
    (tmp_path / "App.exe").write_bytes(b"x")
    (tmp_path / "data.json").write_text("{}", encoding="utf-8")
    inventory = scan_artifact(tmp_path)
    assert inventory.by_name("app.exe")[0].path == "App.exe"
    assert inventory.by_suffix(".json")[0].path == "data.json"
    assert inventory.contains_path("data.json") is True
    assert inventory.contains_path("sub\\data.json") is False
    assert inventory.contains_name("App.exe") is True
    assert inventory.files[0].name in {"App.exe", "data.json"}
    assert inventory.files[0].suffix in {".exe", ".json"}


def test_executable_bit_without_suffix_is_detected(tmp_path: Path) -> None:
    target = tmp_path / "runme"
    target.write_text("#!/bin/sh\n", encoding="utf-8")
    target.chmod(0o755)
    inventory = scan_artifact(tmp_path)
    assert inventory.executables()[0].path == "runme"


def test_nested_empty_directories_are_detected(tmp_path: Path) -> None:
    (tmp_path / "outer" / "inner").mkdir(parents=True)
    inventory = scan_artifact(tmp_path)
    assert set(empty_directories(inventory)) == {"outer", "outer/inner"}


@pytest.mark.parametrize("name", ["App.exe", "app.EXE", "setup.exe"])
def test_executable_suffix_is_case_insensitive(tmp_path: Path, name: str) -> None:
    (tmp_path / name).write_bytes(b"x")
    inventory = scan_artifact(tmp_path)
    assert inventory.executables()[0].path == name
