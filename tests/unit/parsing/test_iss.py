"""Inno Setup groundwork parser tests."""

from __future__ import annotations

from pathlib import Path

from release_doctor.parsing.iss import parse_iss, parse_iss_text


def test_parses_setup_and_files() -> None:
    info = parse_iss_text(
        "; installer fixture\n"
        "[Setup]\n"
        "AppName=Demo\n"
        "AppVersion=1.0\n"
        "\n"
        "[Files]\n"
        'Source: "dist\\Demo.exe"; DestDir: "{app}"\n'
        'Source: "assets\\logo.png"; DestDir: "{app}\\assets"\n'
    )
    assert [(entry.key, entry.value) for entry in info.setup] == [
        ("AppName", "Demo"),
        ("AppVersion", "1.0"),
    ]
    assert info.source_paths == ("dist\\Demo.exe", "assets\\logo.png")


def test_ignores_unknown_sections_and_comments() -> None:
    info = parse_iss_text(
        "[Code]\nprocedure InitializeWizard();\nbegin\nend;\n[Files]\n; comment\nSource: app.exe\n"
    )
    assert len(info.files) == 1
    assert info.files[0].key == "Source"


def test_malformed_line_is_reported() -> None:
    info = parse_iss_text("[Setup]\nthis line has no separator\n")
    assert info.entries == ()
    assert info.warnings


def test_parse_iss_file(tmp_path: Path) -> None:
    script = tmp_path / "installer.iss"
    script.write_text(
        "[Setup]\nAppName=Demo\n[Files]\nSource: app.exe\n",
        encoding="utf-8",
    )
    info = parse_iss(script, root=tmp_path)
    assert info.path == "installer.iss"
    assert info.setup[0].value == "Demo"
    assert info.source_paths == ("app.exe",)


def test_nested_iss_path_is_posix(tmp_path: Path) -> None:
    installer = tmp_path / "packaging" / "windows"
    installer.mkdir(parents=True)
    script = installer / "setup.iss"
    script.write_text("[Setup]\nAppName=Demo\n", encoding="utf-8")
    info = parse_iss(script, root=tmp_path)
    assert info.path == "packaging/windows/setup.iss"
