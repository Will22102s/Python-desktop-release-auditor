"""Safe archive listing for release-artifact groundwork.

Phase 3 only lists archive entries. It never extracts, imports, or executes
archive content. Unsafe names are reported, not resolved.
"""

from __future__ import annotations

import os
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath


class ArchiveError(Exception):
    """An archive could not be listed safely."""


@dataclass(frozen=True, slots=True)
class ArchiveEntry:
    name: str
    size: int
    is_dir: bool
    is_symlink: bool
    unsafe: bool
    reason: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "size": self.size,
            "is_dir": self.is_dir,
            "is_symlink": self.is_symlink,
            "unsafe": self.unsafe,
            "reason": self.reason,
        }


@dataclass(frozen=True, slots=True)
class ArchiveListing:
    path: str
    format: str
    entries: tuple[ArchiveEntry, ...]
    complete: bool
    warnings: tuple[str, ...] = ()
    error: str | None = None

    @property
    def unsafe_entries(self) -> tuple[ArchiveEntry, ...]:
        return tuple(entry for entry in self.entries if entry.unsafe)


def list_archive(
    path: Path,
    *,
    root: Path,
    max_entries: int = 10_000,
    max_total_uncompressed: int = 1024 * 1024 * 1024,
    max_archive_bytes: int = 512 * 1024 * 1024,
) -> ArchiveListing:
    """List archive members without extracting them.

    The archive itself is read-only. Entries with absolute paths, parent
    traversal, NUL bytes, or drive prefixes are marked unsafe.
    """
    try:
        relative = str(path.relative_to(root))
    except ValueError:
        relative = path.name
    if path.is_symlink():
        return ArchiveListing(
            path=relative,
            format="unknown",
            entries=(),
            complete=False,
            error="refusing to open a symlinked archive",
        )
    try:
        size = path.stat().st_size
    except OSError as exc:
        return ArchiveListing(
            path=relative,
            format="unknown",
            entries=(),
            complete=False,
            error=f"cannot stat archive: {exc}",
        )
    if size > max_archive_bytes:
        return ArchiveListing(
            path=relative,
            format="unknown",
            entries=(),
            complete=False,
            error=f"archive exceeds size limit ({size} > {max_archive_bytes} bytes)",
        )

    try:
        if zipfile.is_zipfile(path):
            return _list_zip(
                path,
                relative=relative,
                max_entries=max_entries,
                max_total_uncompressed=max_total_uncompressed,
            )
        if tarfile.is_tarfile(path):
            return _list_tar(
                path,
                relative=relative,
                max_entries=max_entries,
                max_total_uncompressed=max_total_uncompressed,
            )
    except (OSError, tarfile.TarError, zipfile.BadZipFile) as exc:
        return ArchiveListing(
            path=relative,
            format="unknown",
            entries=(),
            complete=False,
            error=f"cannot list archive: {exc}",
        )
    return ArchiveListing(
        path=relative,
        format="unknown",
        entries=(),
        complete=False,
        error="unsupported archive format",
    )


def _list_zip(
    path: Path,
    *,
    relative: str,
    max_entries: int,
    max_total_uncompressed: int,
) -> ArchiveListing:
    entries: list[ArchiveEntry] = []
    warnings: list[str] = []
    complete = True
    total = 0
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            if len(entries) >= max_entries:
                complete = False
                warnings.append(f"maximum archive entry count {max_entries} reached")
                break
            total += info.file_size
            if total > max_total_uncompressed:
                complete = False
                warnings.append(f"maximum uncompressed size {max_total_uncompressed} reached")
                break
            unsafe, reason = _unsafe_name(info.filename)
            entries.append(
                ArchiveEntry(
                    name=info.filename,
                    size=info.file_size,
                    is_dir=info.is_dir(),
                    is_symlink=_zip_is_symlink(info),
                    unsafe=unsafe,
                    reason=reason,
                )
            )
    return ArchiveListing(
        path=relative,
        format="zip",
        entries=tuple(entries),
        complete=complete,
        warnings=tuple(warnings),
    )


def _list_tar(
    path: Path,
    *,
    relative: str,
    max_entries: int,
    max_total_uncompressed: int,
) -> ArchiveListing:
    entries: list[ArchiveEntry] = []
    warnings: list[str] = []
    complete = True
    total = 0
    with tarfile.open(path, mode="r:*") as archive:
        for member in archive:
            if len(entries) >= max_entries:
                complete = False
                warnings.append(f"maximum archive entry count {max_entries} reached")
                break
            total += member.size
            if total > max_total_uncompressed:
                complete = False
                warnings.append(f"maximum uncompressed size {max_total_uncompressed} reached")
                break
            unsafe, reason = _unsafe_name(member.name)
            entries.append(
                ArchiveEntry(
                    name=member.name,
                    size=member.size,
                    is_dir=member.isdir(),
                    is_symlink=member.issym() or member.islnk(),
                    unsafe=unsafe,
                    reason=reason,
                )
            )
    return ArchiveListing(
        path=relative,
        format="tar",
        entries=tuple(entries),
        complete=complete,
        warnings=tuple(warnings),
    )


def _zip_is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0o170000
    return mode == 0o120000


def _unsafe_name(name: str) -> tuple[bool, str | None]:
    if not name or "\x00" in name:
        return True, "empty name or NUL byte"
    normalized = name.replace("\\", "/")
    if PurePosixPath(normalized).is_absolute() or PureWindowsPath(name).is_absolute():
        return True, "absolute path"
    if os.path.isabs(name):
        return True, "absolute path"
    parts = PurePosixPath(normalized).parts
    if ".." in parts:
        return True, "parent directory traversal"
    if parts and len(parts[0]) == 2 and parts[0][1] == ":":
        return True, "drive-letter path"
    return False, None
