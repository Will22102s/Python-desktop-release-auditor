"""Windows Known Folder resolution for trusted installation roots.

The auditor must not trust ``ProgramFiles``-style environment variables: a parent
process can set them for a child. The OS known-folder API returns the path the
system itself associates with the folder.

This module is importable on every host. On non-Windows hosts every resolver
returns ``None`` or an empty mapping. The Windows path is exercised only on a
Windows host; unit tests inject a mapping instead of calling the API.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
import uuid
from pathlib import Path
from typing import Any

# Documented FOLDERID values (KNOWNFOLDERID). See ADR-0027 §4.2 and §15.
FOLDER_ID_PROGRAM_FILES = "905e63b6-c1bf-494e-b29c-65b732d3d21a"
FOLDER_ID_PROGRAM_FILES_X86 = "7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E"


class _Guid(ctypes.Structure):
    _fields_ = [
        ("Data1", ctypes.c_uint32),
        ("Data2", ctypes.c_uint16),
        ("Data3", ctypes.c_uint16),
        ("Data4", ctypes.c_ubyte * 8),
    ]


def _guid(value: str) -> _Guid:
    parsed = uuid.UUID(value)
    return _Guid(
        Data1=parsed.time_low,
        Data2=parsed.time_mid,
        Data3=parsed.time_hi_version,
        Data4=(ctypes.c_ubyte * 8)(*parsed.bytes[8:]),
    )


def _windll() -> Any | None:
    if os.name != "nt":
        return None
    return getattr(ctypes, "windll", None)


def resolve_known_folder(folder_id: str) -> Path | None:
    """Return the OS-reported path for ``folder_id``, or ``None``.

    ``None`` means the host is not Windows, the API is unavailable, or the call
    failed. A caller must treat ``None`` as "no trusted anchor", never as an
    invitation to fall back to an environment variable.
    """
    windll = _windll()
    if windll is None:
        return None
    try:
        shell32 = windll.shell32
        ole32 = windll.ole32
        shell32.SHGetKnownFolderPath.argtypes = [
            ctypes.POINTER(_Guid),
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        shell32.SHGetKnownFolderPath.restype = ctypes.c_long
        ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole32.CoTaskMemFree.restype = None
    except (AttributeError, OSError):
        return None

    path_ptr = ctypes.c_wchar_p()
    guid = _guid(folder_id)
    try:
        result = shell32.SHGetKnownFolderPath(
            ctypes.byref(guid),
            0,
            None,
            ctypes.byref(path_ptr),
        )
    except (AttributeError, OSError):
        return None
    if result != 0:
        return None
    try:
        value = path_ptr.value
    finally:
        with contextlib.suppress(AttributeError, OSError):
            ole32.CoTaskMemFree(ctypes.cast(path_ptr, ctypes.c_void_p))
    if not value:
        return None
    return Path(value)


def known_folder_paths() -> dict[str, Path]:
    """Return the Program Files anchors the OS reports for this process.

    A 32-bit process on 64-bit Windows resolves ``ProgramFiles`` to
    ``Program Files (x86)``; both queries are returned and the caller
    deduplicates. ``FOLDERID_ProgramFilesX64`` is intentionally not queried
    because it is not supported for 32-bit applications.
    """
    values: dict[str, Path] = {}
    for name, folder_id in (
        ("ProgramFiles", FOLDER_ID_PROGRAM_FILES),
        ("ProgramFilesX86", FOLDER_ID_PROGRAM_FILES_X86),
    ):
        resolved = resolve_known_folder(folder_id)
        if resolved is not None:
            values[name] = resolved
    return values
