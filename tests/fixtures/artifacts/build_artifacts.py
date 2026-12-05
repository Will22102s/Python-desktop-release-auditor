"""Generate the synthetic release-artifact fixtures.

Run from the repository root:

    .venv/bin/python tests/fixtures/artifacts/build_artifacts.py

The PE files contain no executable code. They are regenerated deterministically
from :mod:`tests.support.pe_builder`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[2]))

from tests.support.pe_builder import build_pe  # noqa: E402


def write(path: Path, data: bytes | str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_bytes(data)


def main() -> None:
    pe_x64 = build_pe(machine=0x8664, has_signature=True)
    pe_x86 = build_pe(machine=0x014C, has_signature=True)
    dll_x64 = build_pe(machine=0x8664, is_dll=True)
    no_version = build_pe(machine=0x8664, has_version_info=False, has_signature=True)
    unsigned_x64 = build_pe(machine=0x8664, has_signature=False)

    write(ROOT / "healthy_pyside6" / "AcmeNotes.exe", pe_x64)
    write(ROOT / "healthy_pyside6" / "PySide6" / "Qt6Core.dll", dll_x64)
    write(ROOT / "healthy_pyside6" / "PySide6" / "plugins" / "platforms" / "qwindows.dll", dll_x64)
    write(ROOT / "healthy_pyside6" / "PySide6" / "plugins" / "imageformats" / "qjpeg.dll", dll_x64)
    write(ROOT / "healthy_pyside6" / "python311.dll", dll_x64)

    write(ROOT / "broken_pyside6" / "BrokenNotes.exe", pe_x64)
    write(ROOT / "broken_pyside6" / "PySide6" / "Qt6Core.dll", dll_x64)
    write(ROOT / "broken_pyside6" / "PySide6" / "plugins" / "imageformats" / "qjpeg.dll", dll_x64)
    write(ROOT / "broken_pyside6" / "python311.dll", dll_x64)

    write(ROOT / "healthy_pyqt6" / "PyQtApp.exe", pe_x64)
    write(ROOT / "healthy_pyqt6" / "PyQt6" / "Qt6Core.dll", dll_x64)
    write(ROOT / "healthy_pyqt6" / "PyQt6" / "Qt6" / "plugins" / "platforms" / "qwindows.dll", dll_x64)
    write(ROOT / "healthy_pyqt6" / "python311.dll", dll_x64)

    write(ROOT / "broken_pyqt6" / "BrokenPyQt6.exe", pe_x64)
    write(ROOT / "broken_pyqt6" / "PyQt6" / "Qt6Core.dll", dll_x64)
    write(ROOT / "broken_pyqt6" / "PyQt6" / "Qt6" / "plugins" / "platforms" / "qwindows.dll", dll_x64)
    write(ROOT / "broken_pyqt6" / "PyQt6" / "Qt6" / "plugins" / "imageformats" / "qjpeg.dll", dll_x64)
    write(ROOT / "broken_pyqt6" / "python311.dll", dll_x64)

    write(ROOT / "healthy_tkinter" / "TkNotes.exe", pe_x64)
    write(ROOT / "healthy_tkinter" / "tcl" / "tk8.6" / "init.tcl", "# synthetic Tcl data\n")
    write(ROOT / "healthy_tkinter" / "assets" / "app.ico", "fixture ico bytes\n")
    write(ROOT / "healthy_tkinter" / "python311.dll", dll_x64)

    write(ROOT / "broken_tkinter" / "TkBroken.exe", pe_x64)
    write(ROOT / "broken_tkinter" / "python311.dll", dll_x64)

    write(ROOT / "healthy_resources" / "HealthyResources.exe", pe_x64)
    write(ROOT / "healthy_resources" / "python311.dll", dll_x64)

    write(ROOT / "artifact_wrong_arch" / "WrongArch.exe", pe_x86)
    write(ROOT / "artifact_wrong_arch" / "python311.dll", dll_x64)

    write(ROOT / "unsigned_windows_artifact" / "UnsignedApp.exe", unsigned_x64)
    write(ROOT / "unsigned_windows_artifact" / "python311.dll", dll_x64)

    # Structural signature placeholder for verifier-injection tests.
    write(ROOT / "signed_windows_artifact" / "SignedApp.exe", pe_x64)
    write(ROOT / "signed_windows_artifact" / "python311.dll", dll_x64)
    write(ROOT / "expired_certificate" / "SignedApp.exe", pe_x64)
    write(ROOT / "expired_certificate" / "python311.dll", dll_x64)

    # Keep one fixture without version metadata for ART-007 tests.
    write(ROOT / "no_version_info" / "NoVersion.exe", no_version)


if __name__ == "__main__":
    main()
