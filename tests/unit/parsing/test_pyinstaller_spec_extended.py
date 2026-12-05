"""Extended PyInstaller spec parser tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from release_doctor.domain.enums import PackagerMode
from release_doctor.parsing.pyinstaller_spec import (
    SpecParseError,
    inspect_spec,
    parse_spec,
)


def write_spec(tmp_path: Path, text: str, name: str = "app.spec") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_extracts_static_configuration(tmp_path: Path) -> None:
    spec = write_spec(
        tmp_path,
        "a = Analysis(\n"
        "    ['main.py'],\n"
        "    pathex=['src'],\n"
        "    binaries=[('lib/native.dll', 'lib')],\n"
        "    datas=[('assets', 'assets')],\n"
        "    hiddenimports=['pkg.plugin'],\n"
        "    hookspath=['hooks'],\n"
        "    runtime_hooks=['hooks/runtime.py'],\n"
        "    excludes=['tkinter'],\n"
        ")\n"
        "pyz = PYZ(a.pure)\n"
        "exe = EXE(pyz, a.scripts, a.binaries, a.datas)\n"
        "coll = COLLECT(exe, a.binaries, a.datas)\n",
    )
    info = parse_spec(spec, root=tmp_path)
    assert info.entry_scripts == ("main.py",)
    assert info.pathex == ("src",)
    assert info.hiddenimports == ("pkg.plugin",)
    assert info.hookspath == ("hooks",)
    assert info.runtime_hooks == ("hooks/runtime.py",)
    assert info.excludes == ("tkinter",)
    assert info.datas == ("assets",)
    assert info.binaries == ("lib/native.dll",)
    assert info.data_entries[0].dest == "assets"
    assert info.mode is PackagerMode.ONEDIR
    assert info.parse_error is None


def test_nested_spec_path_is_posix(tmp_path: Path) -> None:
    packaging = tmp_path / "packaging"
    packaging.mkdir()
    spec = write_spec(packaging, "a = Analysis(['main.py'])\n")
    info = inspect_spec(spec, root=tmp_path)
    assert info.path == "packaging/app.spec"


def test_spec_parse_error_uses_posix_path(tmp_path: Path) -> None:
    packaging = tmp_path / "packaging"
    packaging.mkdir()
    spec = write_spec(packaging, "a = Analysis(['main.py']\n")
    info = inspect_spec(spec, root=tmp_path)
    assert info.parse_error is not None
    assert "packaging/app.spec" in info.parse_error
    assert "\\" not in info.parse_error


def test_unresolved_expressions_are_recorded(tmp_path: Path) -> None:
    spec = write_spec(
        tmp_path,
        "import glob\n"
        "a = Analysis(['main.py'], datas=glob.glob('assets/*'), hiddenimports=build_imports())\n",
    )
    info = inspect_spec(spec, root=tmp_path)
    fields = {item.field for item in info.unresolved}
    assert {"datas", "hiddenimports"} <= fields
    assert info.has_unresolved_resources is True


def test_glob_literal_is_kept_as_data_entry(tmp_path: Path) -> None:
    spec = write_spec(tmp_path, "a = Analysis(['main.py'], datas=['assets/*.png'])\n")
    info = inspect_spec(spec, root=tmp_path)
    assert info.data_entries[0].source == "assets/*.png"
    assert info.has_unresolved_resources is False


def test_collect_calls_are_recorded(tmp_path: Path) -> None:
    spec = write_spec(
        tmp_path,
        "from PyInstaller.utils.hooks import collect_data_files\n"
        "data = collect_data_files('pkg')\n"
        "a = Analysis(['main.py'], datas=data)\n",
    )
    info = inspect_spec(spec, root=tmp_path)
    assert any(item.startswith("collect_data_files") for item in info.collect_calls)
    assert info.has_unresolved_resources is True


def test_mode_detection(tmp_path: Path) -> None:
    onefile = inspect_spec(
        write_spec(tmp_path, "exe = EXE(pyz, a.scripts)\n", "onefile.spec"),
        root=tmp_path,
    )
    onedir = inspect_spec(
        write_spec(
            tmp_path,
            "exe = EXE(pyz, a.scripts)\ncoll = COLLECT(exe, a.binaries)\n",
            "onedir.spec",
        ),
        root=tmp_path,
    )
    unknown = inspect_spec(write_spec(tmp_path, "x = 1\n", "unknown.spec"), root=tmp_path)
    assert onefile.mode is PackagerMode.ONEFILE
    assert onedir.mode is PackagerMode.ONEDIR
    assert unknown.mode is PackagerMode.UNKNOWN


def test_malformed_spec_returns_controlled_error(tmp_path: Path) -> None:
    spec = write_spec(tmp_path, "a = Analysis([\n")
    info = inspect_spec(spec, root=tmp_path)
    assert info.parse_error is not None
    assert "cannot parse spec" in info.parse_error
    with pytest.raises(SpecParseError):
        parse_spec(spec, root=tmp_path)


def test_spec_is_never_executed(tmp_path: Path) -> None:
    sentinel = tmp_path / "executed.txt"
    spec = write_spec(
        tmp_path,
        f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n"
        "a = Analysis(['main.py'], datas=[])\n",
    )
    info = inspect_spec(spec, root=tmp_path)
    assert info.parse_error is None
    assert sentinel.exists() is False
