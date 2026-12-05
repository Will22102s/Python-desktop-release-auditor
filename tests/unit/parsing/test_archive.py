"""Safe archive listing tests."""

from __future__ import annotations

import tarfile
import zipfile
from pathlib import Path

import pytest
from tests.support.context import snapshot_tree

from release_doctor.parsing.archive import list_archive


def test_lists_zip_entries_without_extracting(tmp_path: Path) -> None:
    archive_path = tmp_path / "app.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("app/data.json", "{}")
        archive.writestr("app/", "")
    before = snapshot_tree(tmp_path)
    listing = list_archive(archive_path, root=tmp_path)
    assert listing.format == "zip"
    assert listing.complete is True
    assert [entry.name for entry in listing.entries] == ["app/data.json", "app/"]
    assert listing.entries[0].size == 2
    assert snapshot_tree(tmp_path) == before
    assert not (tmp_path / "app").exists()


def test_nested_archive_path_is_posix(tmp_path: Path) -> None:
    release = tmp_path / "release" / "windows"
    release.mkdir(parents=True)
    archive_path = release / "app.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("app/data.json", "{}")
    listing = list_archive(archive_path, root=tmp_path)
    assert listing.path == "release/windows/app.zip"


def test_marks_unsafe_zip_entries(tmp_path: Path) -> None:
    archive_path = tmp_path / "unsafe.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("../../secret.txt", "secret")
        archive.writestr("/absolute.txt", "secret")
        info = zipfile.ZipInfo("link")
        info.external_attr = 0o120777 << 16
        archive.writestr(info, "target")
    listing = list_archive(archive_path, root=tmp_path)
    by_name = {entry.name: entry for entry in listing.entries}
    assert by_name["../../secret.txt"].unsafe is True
    assert by_name["../../secret.txt"].reason == "parent directory traversal"
    assert by_name["/absolute.txt"].unsafe is True
    assert by_name["link"].is_symlink is True


def test_lists_tar_entries_and_symlinks(tmp_path: Path) -> None:
    archive_path = tmp_path / "app.tar"
    source = tmp_path / "source.txt"
    source.write_text("data", encoding="utf-8")
    link = tmp_path / "link.txt"
    try:
        link.symlink_to(source)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable")
    with tarfile.open(archive_path, "w") as archive:
        archive.add(source, arcname="app/source.txt")
        archive.add(link, arcname="app/link.txt")
    listing = list_archive(archive_path, root=tmp_path)
    assert listing.format == "tar"
    by_name = {entry.name: entry for entry in listing.entries}
    assert by_name["app/source.txt"].is_symlink is False
    assert by_name["app/link.txt"].is_symlink is True


def test_entry_limit_marks_incomplete(tmp_path: Path) -> None:
    archive_path = tmp_path / "many.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        for index in range(3):
            archive.writestr(f"file{index}.txt", "x")
    listing = list_archive(archive_path, root=tmp_path, max_entries=1)
    assert listing.complete is False
    assert len(listing.entries) == 1
    assert listing.warnings


def test_archive_size_limit_is_reported(tmp_path: Path) -> None:
    archive_path = tmp_path / "app.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("file.txt", "x")
    listing = list_archive(archive_path, root=tmp_path, max_archive_bytes=1)
    assert listing.error is not None
    assert "size limit" in listing.error


def test_unsupported_archive_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "not-an-archive.bin"
    path.write_bytes(b"not an archive")
    listing = list_archive(path, root=tmp_path)
    assert listing.error == "unsupported archive format"
    assert listing.entries == ()


def test_total_uncompressed_limit_marks_incomplete(tmp_path: Path) -> None:
    archive_path = tmp_path / "big.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("one.txt", "12345")
        archive.writestr("two.txt", "12345")
    listing = list_archive(archive_path, root=tmp_path, max_total_uncompressed=6)
    assert listing.complete is False
    assert listing.warnings
    assert len(listing.entries) == 1


def test_symlinked_archive_is_refused(tmp_path: Path) -> None:
    target = tmp_path / "target.zip"
    with zipfile.ZipFile(target, "w") as archive:
        archive.writestr("file.txt", "x")
    link = tmp_path / "link.zip"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable")
    listing = list_archive(link, root=tmp_path)
    assert listing.error is not None
    assert "symlinked archive" in listing.error
