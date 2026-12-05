"""Deterministic artifact manifest construction.

Phase 4 defined the manifest format and writer; Phase 6 wires it into report
output when an artifact is supplied. This module never executes or extracts
artifact content.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.limits import Limits
from release_doctor.parsing.artifact import scan_artifact

MANIFEST_SCHEMA_VERSION = "1.0"
_HASH_CHUNK = 1024 * 1024


@dataclass(frozen=True, slots=True)
class ManifestEntry:
    path: str
    size: int
    sha256: str


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    release_root: str
    entries: tuple[ManifestEntry, ...]
    total_bytes: int
    complete: bool
    warnings: tuple[str, ...] = ()
    schema_version: str = MANIFEST_SCHEMA_VERSION

    @property
    def file_count(self) -> int:
        return len(self.entries)

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "release_root": self.release_root,
            "file_count": self.file_count,
            "total_bytes": self.total_bytes,
            "complete": self.complete,
            "warnings": list(self.warnings),
            "files": [
                {"path": entry.path, "size": entry.size, "sha256": entry.sha256}
                for entry in self.entries
            ],
        }


def build_artifact_manifest(
    root: Path,
    *,
    release_root: str | None = None,
    limits: Limits | None = None,
    max_files: int | None = None,
    max_total_bytes: int | None = None,
) -> ArtifactManifest:
    """Build a sorted, hashed manifest for a release directory."""
    active = limits or Limits()
    inventory = scan_artifact(
        root,
        max_files=max_files or active.max_files,
        max_depth=active.max_depth,
        max_total_bytes=max_total_bytes or active.max_total_bytes,
    )
    warnings = list(inventory.warnings)
    entries: list[ManifestEntry] = []
    complete = inventory.complete and inventory.error is None
    if inventory.error is not None:
        warnings.append(inventory.error)
    if inventory.skipped_dirs:
        complete = False
        warnings.append(
            "artifact inventory skipped development directories: "
            + ", ".join(inventory.skipped_dirs)
        )

    for item in inventory.files:
        digest = _hash_file(inventory.root / item.path)
        if digest is None:
            complete = False
            warnings.append(f"cannot hash file {item.path}")
            continue
        entries.append(ManifestEntry(path=item.path, size=item.size, sha256=digest))

    return ArtifactManifest(
        release_root=release_root or inventory.root.name,
        entries=tuple(sorted(entries, key=lambda entry: entry.path)),
        total_bytes=sum(entry.size for entry in entries),
        complete=complete,
        warnings=tuple(sorted(set(warnings))),
    )


def write_artifact_manifest(path: Path, manifest: ArtifactManifest) -> None:
    """Write a manifest atomically as deterministic JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    payload = json.dumps(manifest.as_dict(), indent=2, sort_keys=True) + "\n"
    temporary.write_text(payload, encoding="utf-8")
    os.replace(temporary, path)


def _hash_file(path: Path) -> str | None:
    digest = hashlib.sha256()
    try:
        if path.is_symlink() or not path.is_file():
            return None
        with path.open("rb") as handle:
            while True:
                chunk = handle.read(_HASH_CHUNK)
                if not chunk:
                    break
                digest.update(chunk)
    except OSError:
        return None
    return digest.hexdigest()
