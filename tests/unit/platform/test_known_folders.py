"""Known-folder resolver tests (host-independent behavior)."""

from __future__ import annotations

import os

import pytest

from release_doctor.platform import known_folders


@pytest.mark.skipif(os.name == "nt", reason="non-Windows behavior")
def test_known_folder_paths_is_empty_on_non_windows() -> None:
    assert known_folders.known_folder_paths() == {}


@pytest.mark.skipif(os.name == "nt", reason="non-Windows behavior")
def test_resolve_known_folder_returns_none_on_non_windows() -> None:
    assert known_folders.resolve_known_folder(known_folders.FOLDER_ID_PROGRAM_FILES) is None


def test_documented_folder_ids_are_valid_uuids() -> None:
    import uuid

    assert uuid.UUID(known_folders.FOLDER_ID_PROGRAM_FILES)
    assert uuid.UUID(known_folders.FOLDER_ID_PROGRAM_FILES_X86)


def test_known_folder_paths_keeps_both_names_for_wow64(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A 32-bit process can resolve both names to Program Files (x86)."""
    from pathlib import Path

    monkeypatch.setattr(
        known_folders,
        "resolve_known_folder",
        lambda folder_id: Path("C:/Program Files (x86)"),
    )
    values = known_folders.known_folder_paths()
    assert values["ProgramFiles"] == Path("C:/Program Files (x86)")
    assert values["ProgramFilesX86"] == Path("C:/Program Files (x86)")
