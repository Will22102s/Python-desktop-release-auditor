"""Static PyInstaller spec inspection.

Spec files are executable Python. This module parses their AST and never
executes them.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from release_doctor.domain.enums import PackagerMode
from release_doctor.io.safe_fs import iter_files, read_text_bounded


class SpecParseError(Exception):
    """A PyInstaller spec file could not be parsed."""


@dataclass(frozen=True, slots=True)
class SpecInfo:
    path: str
    uses_collect: bool
    uses_exe: bool
    hiddenimports: tuple[str, ...]
    datas: tuple[str, ...]
    binaries: tuple[str, ...]

    @property
    def mode(self) -> PackagerMode:
        if self.uses_collect:
            return PackagerMode.ONEDIR
        if self.uses_exe:
            return PackagerMode.ONEFILE
        return PackagerMode.UNKNOWN


def find_spec_files(root: Path) -> tuple[Path, ...]:
    files = iter_files(root, max_depth=3)
    return tuple(
        path for path in files if path.suffix == ".spec" and path.name != "pysidedeploy.spec"
    )


def parse_spec(path: Path, *, root: Path) -> SpecInfo:
    try:
        text = read_text_bounded(path, label="PyInstaller spec")
        tree = ast.parse(text, filename=str(path))
    except (OSError, SyntaxError) as exc:
        raise SpecParseError(f"cannot parse spec {path}: {exc}") from exc

    uses_collect = False
    uses_exe = False
    hiddenimports: list[str] = []
    datas: list[str] = []
    binaries: list[str] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func)
        if name == "COLLECT":
            uses_collect = True
        elif name == "EXE":
            uses_exe = True
        elif name == "Analysis":
            for keyword in node.keywords:
                if keyword.arg == "hiddenimports":
                    hiddenimports.extend(_literal_strings(keyword.value))
                elif keyword.arg == "datas":
                    datas.extend(_literal_pairs(keyword.value))
                elif keyword.arg == "binaries":
                    binaries.extend(_literal_pairs(keyword.value))

    return SpecInfo(
        path=str(path.relative_to(root)),
        uses_collect=uses_collect,
        uses_exe=uses_exe,
        hiddenimports=tuple(sorted(set(hiddenimports))),
        datas=tuple(sorted(set(datas))),
        binaries=tuple(sorted(set(binaries))),
    )


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _literal_strings(node: ast.AST) -> tuple[str, ...]:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ()
    if not isinstance(value, (list, tuple)):
        return ()
    return tuple(item for item in value if isinstance(item, str))


def _literal_pairs(node: ast.AST) -> tuple[str, ...]:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return ()
    if not isinstance(value, (list, tuple)):
        return ()
    result: list[str] = []
    for item in value:
        if isinstance(item, (list, tuple)) and item and isinstance(item[0], str):
            result.append(item[0])
    return tuple(result)
