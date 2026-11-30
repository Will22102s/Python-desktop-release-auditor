"""Safe path resolution for CLI inputs.

Phase 1 validates explicit user-supplied roots only. It does not traverse the
project tree and it never executes or modifies inspected content.
"""

from __future__ import annotations

import os
from pathlib import Path

from release_doctor.domain.errors import InputError

DEFAULT_EXCLUDED_DIRS: frozenset[str] = frozenset(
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
        "site-packages",
        "build",
        "dist",
        ".idea",
        ".vscode",
    }
)

SOURCE_EXCLUDED_DIRS: frozenset[str] = DEFAULT_EXCLUDED_DIRS | {
    "tests",
    "test",
    "docs",
    "examples",
    "scripts",
}


def resolve_directory(raw: str, *, label: str = "project") -> Path:
    """Resolve an existing, readable directory or raise ``InputError``."""
    if not raw or not raw.strip():
        raise InputError(f"{label} path must not be empty")
    path = Path(raw).expanduser()
    try:
        resolved = path.resolve(strict=True)
    except FileNotFoundError as exc:
        raise InputError(f"{label} path does not exist: {raw}") from exc
    except OSError as exc:
        raise InputError(f"{label} path cannot be resolved: {raw} ({exc})") from exc
    if not resolved.is_dir():
        raise InputError(f"{label} path is not a directory: {raw}")
    if not os.access(resolved, os.R_OK | os.X_OK):
        raise InputError(f"{label} path is not readable: {raw}")
    return resolved


def resolve_file(raw: str, *, label: str = "file") -> Path:
    """Resolve an existing, readable regular file or raise ``InputError``."""
    if not raw or not raw.strip():
        raise InputError(f"{label} path must not be empty")
    path = Path(raw).expanduser()
    try:
        resolved = path.resolve(strict=True)
    except FileNotFoundError as exc:
        raise InputError(f"{label} path does not exist: {raw}") from exc
    except OSError as exc:
        raise InputError(f"{label} path cannot be resolved: {raw} ({exc})") from exc
    if not resolved.is_file():
        raise InputError(f"{label} path is not a file: {raw}")
    if not os.access(resolved, os.R_OK):
        raise InputError(f"{label} path is not readable: {raw}")
    return resolved


def resolve_optional_directory(raw: str | None, *, label: str) -> Path | None:
    if raw is None:
        return None
    return resolve_directory(raw, label=label)


def resolve_optional_file(raw: str | None, *, label: str) -> Path | None:
    if raw is None:
        return None
    return resolve_file(raw, label=label)


def is_relative_to(path: Path, root: Path) -> bool:
    """Return whether ``path`` is inside ``root`` after resolution."""
    try:
        path.resolve().relative_to(root.resolve())
    except (OSError, ValueError):
        return False
    return True


def read_text_bounded(
    path: Path,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    label: str = "file",
) -> str:
    """Read a regular UTF-8 text file without following symlinks or exceeding a limit."""
    if path.is_symlink():
        raise OSError(f"refusing to follow symlink: {path}")
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise OSError(f"cannot stat {label} {path}: {exc}") from exc
    if size > max_bytes:
        raise OSError(f"{label} exceeds size limit ({size} > {max_bytes} bytes): {path}")
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise OSError(f"cannot read {label} {path}: {exc}") from exc
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise OSError(f"{label} is not valid UTF-8: {path}") from exc


def iter_files(
    root: Path,
    *,
    max_files: int = 50_000,
    max_depth: int = 32,
    excluded_dirs: frozenset[str] = DEFAULT_EXCLUDED_DIRS,
) -> tuple[Path, ...]:
    """Return regular files under ``root`` in deterministic order.

    Symlinked files/directories are skipped. Traversal is bounded by depth and
    file count.
    """
    collected: list[Path] = []
    root = root.resolve()
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        current = Path(dirpath)
        try:
            depth = len(current.relative_to(root).parts)
        except ValueError:
            continue
        dirnames[:] = sorted(
            name
            for name in dirnames
            if name not in excluded_dirs and not (current / name).is_symlink()
        )
        if depth >= max_depth:
            dirnames[:] = []
        for name in sorted(filenames):
            candidate = current / name
            if candidate.is_symlink() or not candidate.is_file():
                continue
            collected.append(candidate)
            if len(collected) > max_files:
                raise OSError(f"file count exceeds limit ({max_files}) under {root}")
    return tuple(sorted(collected))
