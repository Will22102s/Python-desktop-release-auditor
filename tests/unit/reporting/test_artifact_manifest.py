"""Artifact manifest determinism and schema tests."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from release_doctor.reporting.artifact_manifest import (
    build_artifact_manifest,
    write_artifact_manifest,
)

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = json.loads(
    (ROOT / "schemas" / "artifact-manifest.schema.json").read_text(encoding="utf-8")
)


def test_manifest_hashes_are_stable(tmp_path: Path) -> None:
    (tmp_path / "App.exe").write_bytes(b"executable bytes")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "config.json").write_text("{}", encoding="utf-8")

    first = build_artifact_manifest(tmp_path, release_root="dist/App")
    second = build_artifact_manifest(tmp_path, release_root="dist/App")

    assert first.as_dict() == second.as_dict()
    assert first.file_count == 2
    assert first.complete is True
    assert all(len(entry.sha256) == 64 for entry in first.entries)
    assert [entry.path for entry in first.entries] == ["App.exe", "data/config.json"]
    jsonschema.validate(first.as_dict(), SCHEMA)


def test_manifest_writer_is_atomic_and_deterministic(tmp_path: Path) -> None:
    (tmp_path / "artifact").mkdir()
    (tmp_path / "artifact" / "App.exe").write_bytes(b"executable bytes")
    manifest = build_artifact_manifest(tmp_path / "artifact", release_root="dist/App")
    output = tmp_path / "out" / "artifact-manifest.json"
    write_artifact_manifest(output, manifest)
    first = output.read_text(encoding="utf-8")
    write_artifact_manifest(output, manifest)
    second = output.read_text(encoding="utf-8")
    assert first == second
    assert not output.with_name(output.name + ".tmp").exists()
    jsonschema.validate(json.loads(first), SCHEMA)


def test_manifest_reports_missing_root(tmp_path: Path) -> None:
    manifest = build_artifact_manifest(tmp_path / "missing", release_root="dist/App")
    assert manifest.complete is False
    assert manifest.entries == ()
    assert manifest.warnings


def test_manifest_marks_skipped_development_dirs_incomplete(tmp_path: Path) -> None:
    (tmp_path / "App.exe").write_bytes(b"executable bytes")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    manifest = build_artifact_manifest(tmp_path, release_root="dist/App")
    assert manifest.complete is False
    assert any(".git" in warning for warning in manifest.warnings)
    assert [entry.path for entry in manifest.entries] == ["App.exe"]
