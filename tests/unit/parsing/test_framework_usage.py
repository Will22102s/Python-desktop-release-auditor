"""Static framework usage parser tests."""

from __future__ import annotations

from pathlib import Path

from release_doctor.parsing.framework_usage import scan_framework_usage


def write(root: Path, relative: str, text: str) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_detects_qt_image_qml_translation_and_plugin_path(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.py",
        """
from PySide6.QtGui import QPixmap
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtCore import QCoreApplication, QTranslator

pixmap = QPixmap("assets/logo.png")
engine = QQmlApplicationEngine()
engine.load("ui/main.qml")
translator = QTranslator()
translator.load("app_fr")
QCoreApplication.addLibraryPath("plugins")
""",
    )
    scan = scan_framework_usage(tmp_path)
    kinds = {reference.kind for reference in scan.references}
    assert {"qt_image", "qt_qml", "qt_translation_locale", "qt_plugin_path"} <= kinds


def test_detects_tk_icon_and_theme_on_instance(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.py",
        """
import tkinter as tk
from tkinter import ttk

root = tk.Tk()
root.iconbitmap("assets/app.ico")
style = ttk.Style()
style.theme_use("clam")
""",
    )
    scan = scan_framework_usage(tmp_path)
    paths = {(reference.kind, reference.path) for reference in scan.references}
    assert ("tk_icon", "assets/app.ico") in paths
    assert ("tk_theme", "clam") in paths


def test_detects_flet_asset_and_declaration(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.py",
        """
import flet as ft

def main(page):
    page.add(ft.Image(src="assets/logo.png"))

ft.app(target=main, assets_dir="assets")
""",
    )
    scan = scan_framework_usage(tmp_path)
    kinds = {reference.kind for reference in scan.references}
    assert "flet_asset" in kinds
    assert "flet_asset_declaration" in kinds


def test_detects_flet_build_and_extensions(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pyproject.toml",
        """
[project]
name = "FletBuildApp"
dependencies = ["flet>=0.24", "flet-audio>=0.1"]
[tool.flet]
product = "FletBuildApp"
assets = ["assets"]
""",
    )
    write(tmp_path, "main.py", "import flet as ft\nimport flet_audio\n")
    scan = scan_framework_usage(tmp_path)
    assert scan.flet_build is True
    assert "flet_audio" in scan.extension_packages


def test_pil_image_is_not_a_flet_asset(tmp_path: Path) -> None:
    write(
        tmp_path,
        "main.py",
        """
from PIL import Image

image = Image.open("assets/logo.png")
""",
    )
    scan = scan_framework_usage(tmp_path)
    assert not [reference for reference in scan.references if reference.framework == "Flet"]


def test_parse_error_is_recorded_not_raised(tmp_path: Path) -> None:
    write(tmp_path, "pkg/main.py", "import flet as ft\n\ndef broken(:\n")
    scan = scan_framework_usage(tmp_path)
    assert scan.parse_errors
    assert scan.parse_errors[0].startswith("pkg/main.py:")
    assert all("\\" not in error for error in scan.parse_errors)


def test_flet_config_warning_uses_posix_relative_path(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_bytes(b"\xff\xfe\x00")
    scan = scan_framework_usage(tmp_path)
    assert scan.warnings
    assert all(str(tmp_path) not in warning for warning in scan.warnings)
    assert all("\\" not in warning for warning in scan.warnings)


def test_detects_flet_pack_evidence(tmp_path: Path) -> None:
    write(
        tmp_path,
        "pyproject.toml",
        """
[project]
name = "PackedFlet"
dependencies = ["flet>=0.24", "PyInstaller>=6.0"]
""",
    )
    write(tmp_path, "main.py", "import flet as ft\n")
    scan = scan_framework_usage(tmp_path)
    assert scan.flet_pack_evidence is True
    assert scan.flet_build is False
