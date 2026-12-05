"""Inno Setup parsing helpers used by the installer module."""

from __future__ import annotations

from release_doctor.parsing.iss import (
    first_parameter,
    parse_iss_text,
    split_parameters,
)

_SCRIPT = """
[Setup]
AppName=Demo
AppVersion=1.2.3
DefaultDirName={autopf}\\Demo
PrivilegesRequired=admin

[Files]
Source: "dist\\Demo.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "config\\settings.json"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
Name: "{app}\\data"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\\data"
"""


def test_quote_aware_parameter_split() -> None:
    parameters = split_parameters('"dist\\Demo.exe"; DestDir: "{app}"; Flags: ignoreversion')
    assert parameters[""] == "dist\\Demo.exe"
    assert parameters["destdir"] == "{app}"
    assert parameters["flags"] == "ignoreversion"


def test_directives_and_sections() -> None:
    info = parse_iss_text(_SCRIPT)
    assert info.setup_directive("AppName") == "Demo"
    assert info.setup_directive("appversion") == "1.2.3"
    assert len(info.section("Dirs")) == 1
    assert len(info.section("UninstallDelete")) == 1


def test_positional_source_is_exposed() -> None:
    info = parse_iss_text(_SCRIPT)
    files = info.section("Files")
    assert first_parameter(files[0], "source") == "dist\\Demo.exe"
    assert first_parameter(files[1], "source") == "config\\settings.json"


def test_named_parameter_wins_over_positional() -> None:
    info = parse_iss_text('[Files]\nSource: "a.exe"; DestDir: "{app}"\n')
    entry = info.section("Files")[0]
    assert first_parameter(entry, "destdir") == "{app}"
    assert first_parameter(entry, "source") == "a.exe"


def test_malformed_line_is_reported_without_crashing() -> None:
    info = parse_iss_text("[Setup]\nthis line has no separator\n")
    assert info.entries == ()
    assert info.warnings
