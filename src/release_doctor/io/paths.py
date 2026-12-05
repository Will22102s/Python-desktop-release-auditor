"""Canonical project-relative path normalization.

Diagnostic models and reports describe project-relative paths with POSIX
separators on every host so an equivalent project tree produces the same
values on Windows, macOS, and Linux. Native filesystem access continues to use
``pathlib.Path`` objects; this module only canonicalizes path text.
"""

from __future__ import annotations

import posixpath
from pathlib import Path, PurePosixPath, PureWindowsPath


def normalize_relative_path(value: str) -> str:
    """Return ``value`` with POSIX separators and no redundant components.

    Backslashes are treated as separators. Absolute paths (POSIX, Windows
    drive, or UNC) are returned unchanged so callers never lose an absolute
    path or reinterpret a user-configured location.
    """
    if not value:
        return value
    normalized = value.replace("\\", "/")
    if PurePosixPath(normalized).is_absolute() or PureWindowsPath(value).is_absolute():
        return value
    return posixpath.normpath(normalized)


def relative_posix_path(path: Path, root: Path, *, resolve: bool = False) -> str:
    """Return ``path`` relative to ``root`` using POSIX separators.

    When ``resolve`` is true both paths are resolved first. A path outside
    ``root`` falls back to its final name, matching the existing diagnostic
    behavior for paths that cannot be expressed relative to the project.
    """
    try:
        candidate = path.resolve() if resolve else path
        base = root.resolve() if resolve else root
        return candidate.relative_to(base).as_posix()
    except (OSError, RuntimeError, ValueError):
        return path.name


def relative_error_text(error: BaseException, root: Path) -> str:
    """Render an exception message with ``root`` replaced by ``.``.

    When the message mentions ``root``, its separators are normalized to POSIX
    so a root-relative label in a parse error or warning is host-independent.
    Messages that do not mention ``root`` are returned unchanged.
    """
    text = str(error)
    root_text = str(root)
    if root_text not in text:
        return text
    return text.replace(root_text, ".").replace("\\", "/")
