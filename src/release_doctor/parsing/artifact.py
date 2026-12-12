"""Bounded, read-only release-artifact inventory.

The inventory is built with :func:`os.walk` and never follows symlinks. Large
development directories (VCS metadata, virtual environments, caches) are
recorded but not traversed so a release tree cannot make the audit unbounded.
No file is imported, executed, extracted, or modified.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from release_doctor.io.paths import relative_posix_path

_SKIP_TRAVERSAL = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        "__pycache__",
        ".mypy_cache",
        ".pytest_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
    }
)


@dataclass(frozen=True, slots=True)
class ArtifactFile:
    path: str
    size: int
    is_executable: bool = False

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def suffix(self) -> str:
        return PurePosixPath(self.path).suffix.lower()


@dataclass(frozen=True, slots=True)
class ArtifactInventory:
    root: Path
    files: tuple[ArtifactFile, ...]
    dirs: tuple[str, ...]
    total_bytes: int
    complete: bool
    warnings: tuple[str, ...] = ()
    skipped_dirs: tuple[str, ...] = ()
    error: str | None = None
    # Symlinked files and directories that were deliberately not followed. They are
    # a coverage limitation, not an engine error, and are exposed for diagnostics.
    skipped_entries: tuple[str, ...] = ()
    # Genuine read/stat failures and exhausted scan limits. These keep the existing
    # SYS-003/ERROR treatment and are distinct from a benign skipped symlink.
    scan_errors: tuple[str, ...] = ()

    @property
    def partial(self) -> bool:
        """True when the root was readable but coverage is incomplete."""
        return self.error is None and not self.complete

    @property
    def incomplete_reason(self) -> str | None:
        """Stable human-readable reason why the inventory is incomplete."""
        if self.complete:
            return None
        parts: list[str] = []
        if self.skipped_entries:
            parts.append("skipped entries: " + _summarize(self.skipped_entries))
        if self.scan_errors:
            parts.append("scan errors: " + _summarize(self.scan_errors))
        return "; ".join(parts) or "the artifact inventory is incomplete"

    def by_name(self, name: str) -> tuple[ArtifactFile, ...]:
        lowered = name.lower()
        return tuple(item for item in self.files if item.name.lower() == lowered)

    def by_suffix(self, suffix: str) -> tuple[ArtifactFile, ...]:
        lowered = suffix.lower()
        return tuple(item for item in self.files if item.suffix == lowered)

    def executables(self) -> tuple[ArtifactFile, ...]:
        return tuple(item for item in self.files if item.is_executable)

    def contains_path(self, relative: str) -> bool:
        normalized = relative.replace("\\", "/").lstrip("./")
        if not normalized:
            return False
        return any(
            item.path == normalized or item.path.endswith("/" + normalized) for item in self.files
        )

    def contains_name(self, name: str) -> bool:
        return bool(self.by_name(name))


def scan_artifact(
    root: Path,
    *,
    max_files: int = 50_000,
    max_depth: int = 32,
    max_total_bytes: int = 512 * 1024 * 1024,
) -> ArtifactInventory:
    """Return a bounded inventory of a release directory.

    Symlinks are never followed. When a limit is reached the inventory is marked
    incomplete instead of silently truncating the result.
    """
    try:
        root = root.resolve(strict=True)
    except OSError as exc:
        return ArtifactInventory(
            root=root,
            files=(),
            dirs=(),
            total_bytes=0,
            complete=False,
            error=(f"cannot resolve artifact root: {exc.strerror or exc.__class__.__name__}"),
        )
    if not root.is_dir():
        return ArtifactInventory(
            root=root,
            files=(),
            dirs=(),
            total_bytes=0,
            complete=False,
            error="artifact root is not a directory",
        )

    files: list[ArtifactFile] = []
    dirs: list[str] = []
    skipped_dirs: list[str] = []
    skipped_entries: list[str] = []
    scan_errors: list[str] = []
    warnings: list[str] = []
    complete = True
    total_bytes = 0

    def on_error(error: OSError) -> None:
        nonlocal complete
        complete = False
        label = _relative(Path(error.filename), root) if error.filename else "unknown directory"
        reason = error.strerror or error.__class__.__name__
        message = f"cannot read directory {label}: {reason}"
        warnings.append(message)
        scan_errors.append(message)

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=on_error):
        current = Path(dirpath)
        try:
            depth = len(current.relative_to(root).parts)
        except ValueError:
            continue
        relative_dir = _relative(current, root)
        if relative_dir and relative_dir != ".":
            dirs.append(relative_dir)

        allowed: list[str] = []
        for name in sorted(dirnames):
            candidate = current / name
            if candidate.is_symlink():
                relative_link = _relative(candidate, root)
                warnings.append(f"skipped symlinked directory {relative_link}")
                skipped_entries.append(relative_link)
                complete = False
                continue
            if name in _SKIP_TRAVERSAL:
                relative_skipped = _relative(candidate, root)
                dirs.append(relative_skipped)
                skipped_dirs.append(relative_skipped)
                continue
            allowed.append(name)
        dirnames[:] = allowed

        if depth >= max_depth:
            if dirnames:
                complete = False
                message = f"maximum directory depth {max_depth} reached at {relative_dir or '.'}"
                warnings.append(message)
                scan_errors.append(message)
            dirnames[:] = []

        for name in sorted(filenames):
            candidate = current / name
            relative = _relative(candidate, root)
            if candidate.is_symlink():
                warnings.append(f"skipped symlinked file {relative}")
                skipped_entries.append(relative)
                complete = False
                continue
            try:
                if not candidate.is_file():
                    continue
                size = candidate.stat().st_size
            except OSError as exc:
                message = f"cannot stat file {relative}: {exc.strerror or exc.__class__.__name__}"
                warnings.append(message)
                scan_errors.append(message)
                complete = False
                continue
            if len(files) >= max_files:
                complete = False
                message = f"maximum artifact file count {max_files} reached"
                warnings.append(message)
                scan_errors.append(message)
                break
            if total_bytes + size > max_total_bytes:
                complete = False
                message = f"maximum artifact size {max_total_bytes} bytes reached"
                warnings.append(message)
                scan_errors.append(message)
                break
            total_bytes += size
            files.append(
                ArtifactFile(
                    path=relative,
                    size=size,
                    is_executable=_is_executable(candidate),
                )
            )
        if not complete and len(files) >= max_files:
            break

    return ArtifactInventory(
        root=root,
        files=tuple(sorted(files, key=lambda item: item.path)),
        dirs=tuple(sorted(set(dirs))),
        total_bytes=total_bytes,
        complete=complete,
        warnings=tuple(sorted(set(warnings))),
        skipped_dirs=tuple(sorted(set(skipped_dirs))),
        skipped_entries=tuple(sorted(set(skipped_entries))),
        scan_errors=tuple(sorted(set(scan_errors))),
    )


def empty_directories(inventory: ArtifactInventory) -> tuple[str, ...]:
    """Return directories with no descendant file in the inventory."""
    non_empty: set[str] = set()
    for item in inventory.files:
        parts = PurePosixPath(item.path).parts
        for index in range(1, len(parts)):
            non_empty.add("/".join(parts[:index]))
    return tuple(
        directory
        for directory in inventory.dirs
        if directory not in non_empty
        and not directory.endswith("/")
        and directory != "."
        and PurePosixPath(directory).name not in _SKIP_TRAVERSAL
    )


def _relative(path: Path, root: Path) -> str:
    return relative_posix_path(path, root)


def _summarize(items: tuple[str, ...], limit: int = 5) -> str:
    selected = items[:limit]
    joined = ", ".join(selected)
    if len(items) > limit:
        joined += f", and {len(items) - limit} more"
    return joined


def _is_executable(path: Path) -> bool:
    suffix = path.suffix.lower()
    if suffix in {".exe", ".com", ".bat", ".cmd", ".app"}:
        return True
    try:
        return os.access(path, os.X_OK) and path.is_file()
    except OSError:
        return False
