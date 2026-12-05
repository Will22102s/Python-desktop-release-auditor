"""Resource path expression tests."""

from __future__ import annotations

import pytest

from release_doctor.parsing.resource_paths import (
    ResourceParseError,
    analyze_source_resources,
)


def references(source: str, file: str = "src/app/main.py"):
    return analyze_source_resources(source, file=file)


def test_literal_open_reference() -> None:
    found = references('open("assets/logo.png", "rb")\n')
    assert len(found) == 1
    reference = found[0]
    assert reference.path == "assets/logo.png"
    assert reference.base == "relative"
    assert reference.intent == "read"
    assert reference.resource_like is True
    assert reference.is_config is False


def test_write_mode_is_recorded() -> None:
    found = references('open("assets/logo.png", "w")\n')
    assert found[0].intent == "write"


def test_dynamic_mode_is_not_assumed_to_be_write() -> None:
    found = references('open("assets/logo.png", mode)\n')
    assert found[0].intent == "read"


def test_source_file_relative_resolution() -> None:
    found = references('(Path(__file__).parent / "assets" / "logo.png").read_bytes()\n')
    assert found[0].base == "source_dir"
    assert found[0].path == "src/app/assets/logo.png"


def test_resolved_source_file_parent() -> None:
    found = references('(Path(__file__).resolve().parent / "assets" / "logo.png").read_bytes()\n')
    assert found[0].base == "source_dir"
    assert found[0].path == "src/app/assets/logo.png"


def test_cwd_expression_is_flagged_as_cwd() -> None:
    found = references('Path.cwd() / "config.json"\n')
    assert found[0].base == "cwd"
    assert found[0].is_config is True


def test_meipass_expression() -> None:
    found = references('Path(sys._MEIPASS) / "cache" / "data.bin"\n')
    assert found[0].base == "meipass"
    assert found[0].path == "cache/data.bin"


def test_dynamic_fstring() -> None:
    found = references('open(f"assets/{name}.png", "rb")\n')
    assert found[0].dynamic is True
    assert found[0].path is None


def test_constant_folding() -> None:
    found = references('ASSETS = "assets"\nopen(ASSETS + "/logo.png", "rb")\n')
    assert found[0].path == "assets/logo.png"


def test_reassigned_constant_is_not_trusted() -> None:
    found = references(
        'ASSETS = "assets"\nASSETS = get_assets()\nopen(ASSETS + "/logo.png", "rb")\n'
    )
    assert found[0].dynamic is True


def test_absolute_windows_path() -> None:
    found = references('open("C:/dev/app/assets/logo.png", "rb")\n')
    assert found[0].base == "absolute"
    assert found[0].path is None
    assert found[0].raw == "C:/dev/app/assets/logo.png"


def test_parent_traversal_is_recorded() -> None:
    found = references('open("../config.json", "rb")\n')
    assert found[0].escapes_root is True
    assert found[0].is_config is True


def test_nested_path_call_is_not_duplicated() -> None:
    found = references('open(Path("assets/logo.png"), "rb")\n')
    assert len(found) == 1
    assert found[0].api == "open"
    assert found[0].path == "assets/logo.png"


def test_source_file_itself_is_not_a_resource() -> None:
    assert references("open(__file__, encoding='utf-8')\n") == ()


def test_plain_string_literal_is_not_a_resource() -> None:
    assert references('LOGO = "assets/logo.png"\n') == ()


def test_photoimage_keyword() -> None:
    found = references('tk.PhotoImage(file="assets/icon.png")\n')
    assert found[0].path == "assets/icon.png"


def test_home_path_is_not_flagged() -> None:
    assert references('Path.home() / ".config" / "app.json"\n') == ()


def test_syntax_error_raises() -> None:
    with pytest.raises(ResourceParseError):
        references("def broken(:\n")


def test_qualified_qt_loader() -> None:
    found = references('QtGui.QPixmap("assets/logo.png")\n')
    assert found[0].path == "assets/logo.png"
    assert found[0].api == "QtGui.QPixmap"


def test_load_ui_loader() -> None:
    found = references('loadUi("ui/main_window.ui", self)\n')
    assert found[0].path == "ui/main_window.ui"


def test_sqlite_connect_is_a_write_target() -> None:
    found = references('sqlite3.connect("data/app.db")\n')
    assert found[0].intent == "write"
    assert found[0].path == "data/app.db"


def test_path_write_text_is_a_write() -> None:
    found = references('(Path(__file__).parent / "settings.json").write_text("{}")\n')
    assert found[0].intent == "write"
    assert found[0].path == "src/app/settings.json"


def test_os_path_dirname_of_file() -> None:
    found = references('os.path.join(os.path.dirname(__file__), "assets", "logo.png")\n')
    assert found[0].base == "source_dir"
    assert found[0].path == "src/app/assets/logo.png"


def test_os_path_abspath_of_relative_path_is_cwd() -> None:
    found = references('open(os.path.abspath("assets/logo.png"), "rb")\n')
    assert found[0].base == "cwd"


def test_expanduser_is_home_and_not_flagged() -> None:
    assert references('open(os.path.expanduser("~/.config/app.json"))\n') == ()


def test_posix_absolute_path() -> None:
    found = references('open("/opt/app/assets/logo.png", "rb")\n')
    assert found[0].base == "absolute"
    assert found[0].raw == "/opt/app/assets/logo.png"


def test_unc_absolute_path() -> None:
    found = references('open("\\\\\\\\server\\\\share\\\\logo.png", "rb")\n')
    assert found[0].base == "absolute"


def test_path_joinpath() -> None:
    found = references('(Path(__file__).parent.joinpath("assets", "logo.png")).read_bytes()\n')
    assert found[0].path == "src/app/assets/logo.png"


def test_source_dir_escape_is_recorded() -> None:
    found = references('(Path(__file__).parent / ".." / ".." / ".." / "config.json").read_text()\n')
    assert found[0].escapes_root is True


def test_extensionless_resource_with_separator() -> None:
    found = references('open("assets/logo", "rb")\n')
    assert found[0].path == "assets/logo"


def test_code_file_is_not_a_resource() -> None:
    assert references('open("src/app/main.py", "rb")\n') == ()
