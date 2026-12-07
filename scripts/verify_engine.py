#!/usr/bin/env python3
"""Verify a multi-file skill bundle against its engine manifest.

This is the canonical verifier embedded in the skill bootstrap. It is also shipped in
the bundle and re-run by the generated runner before every audit. It checks the manifest
format, product name, pinned revision, required files, every SHA-256 hash, and rejects
unlisted or non-regular files.

It is an integrity and consistency check, not a signature and not a publisher
authentication mechanism. Anyone who can rewrite the bundle can also rewrite the manifest.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
from pathlib import Path

MAX_FILES = 2000
MAX_BYTES = 64 * 1024 * 1024
PRODUCT = "Python Desktop Release Auditor"
REQUIRED = (
    "SKILL.md",
    "scripts/doctor.py",
    "scripts/verify_engine.py",
    "src/release_doctor/cli/app.py",
    "src/release_doctor/version.py",
    "pyproject.toml",
    "schemas/report.schema.json",
    "schemas/engine-manifest.schema.json",
)


def fail(message: str) -> None:
    sys.stderr.write("ENGINE_INVALID: " + message + "\n")
    raise SystemExit(1)


def safe_path(root: Path, relative: object) -> Path:
    if not isinstance(relative, str) or not relative:
        fail("manifest contains an unsafe path")
    if relative.startswith("/") or "\\" in relative:
        fail("manifest contains an unsafe path")
    parts = relative.split("/")
    if any(part in ("", ".", "..") for part in parts):
        fail("manifest contains an unsafe path")
    path = root.joinpath(*parts)
    try:
        path.resolve(strict=False).relative_to(root)
    except (OSError, ValueError):
        fail("manifest path escapes the bundle")
    return path


def _sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify(root: Path, expected_revision: str) -> dict[str, str]:
    manifest_path = root / "engine-manifest.json"
    try:
        manifest_info = os.lstat(manifest_path)
    except OSError:
        fail("engine-manifest.json is missing")
    if not stat.S_ISREG(manifest_info.st_mode):
        fail("engine-manifest.json is not a regular file")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        fail("engine-manifest.json is unreadable")
    if not isinstance(manifest, dict):
        fail("engine-manifest.json is not an object")
    if manifest.get("manifest_version") != 1:
        fail("unsupported manifest format")
    if manifest.get("product") != PRODUCT:
        fail("unexpected product name")
    if manifest.get("engine_revision") != expected_revision:
        fail("engine revision does not match the pinned revision")
    version = manifest.get("engine_version")
    if not isinstance(version, str) or not version:
        fail("engine version is missing")
    required = manifest.get("required_files")
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        fail("required_files is invalid")
    for item in REQUIRED:
        if item not in required:
            fail("required file is not declared: " + item)
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        fail("files is invalid")
    if len(files) > MAX_FILES:
        fail("manifest lists too many files")

    seen: set[str] = set()
    total = 0
    verifier_digest = ""
    for entry in files:
        if not isinstance(entry, dict):
            fail("manifest file entry is invalid")
        relative = entry.get("path")
        digest = entry.get("sha256")
        size = entry.get("size")
        if not isinstance(relative, str) or not relative:
            fail("manifest contains an unsafe path")
        if not isinstance(digest, str) or len(digest) != 64:
            fail("manifest hash is invalid")
        if any(character not in "0123456789abcdef" for character in digest):
            fail("manifest hash is invalid")
        if not isinstance(size, int) or isinstance(size, bool) or size < 0:
            fail("manifest size is invalid")
        if relative in seen:
            fail("manifest lists a file twice")
        seen.add(relative)
        path = safe_path(root, relative)
        try:
            file_info = os.lstat(path)
        except OSError:
            fail("bundle file is missing: " + relative)
        if not stat.S_ISREG(file_info.st_mode):
            fail("bundle entry is not a regular file: " + relative)
        if file_info.st_size != size:
            fail("bundle file size changed: " + relative)
        total += size
        if total > MAX_BYTES:
            fail("bundle is too large")
        try:
            actual = _sha256(path)
        except OSError:
            fail("bundle file is unreadable: " + relative)
        if actual != digest:
            fail("bundle file hash mismatch: " + relative)
        if relative == "scripts/verify_engine.py":
            verifier_digest = digest

    for item in required:
        if item not in seen:
            fail("required file is not hashed: " + item)
    for item in REQUIRED:
        if not safe_path(root, item).is_file():
            fail("required file is missing: " + item)

    try:
        entries = list(root.rglob("*"))
    except OSError:
        fail("bundle directory is unreadable")
    for path in entries:
        try:
            file_info = os.lstat(path)
        except OSError:
            fail("bundle entry is unreadable")
        try:
            relative = path.relative_to(root).as_posix()
        except ValueError:
            fail("bundle entry escapes the bundle")
        if stat.S_ISLNK(file_info.st_mode):
            fail("bundle contains a symlink: " + relative)
        if stat.S_ISDIR(file_info.st_mode):
            continue
        if not stat.S_ISREG(file_info.st_mode):
            fail("bundle contains a special file: " + relative)
        if relative != "engine-manifest.json" and relative not in seen:
            fail("bundle contains an unlisted file: " + relative)

    if not verifier_digest:
        fail("the manifest does not hash scripts/verify_engine.py")
    return {
        "engine_version": version,
        "engine_revision": expected_revision,
        "verifier_sha256": verifier_digest,
    }


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 2:
        sys.stderr.write("usage: verify_engine.py BUNDLE_ROOT EXPECTED_REVISION\n")
        return 2
    result = verify(Path(arguments[0]).resolve(), arguments[1])
    print("ENGINE_VERSION=" + result["engine_version"])
    print("ENGINE_REVISION=" + result["engine_revision"])
    print("ENGINE_VERIFIER_SHA256=" + result["verifier_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
