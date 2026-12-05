"""Static PyInstaller spec inspection.

Spec files are executable Python. This module parses their AST and never
executes them. Values that cannot be resolved from literals are recorded as
unresolved instead of being evaluated.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from release_doctor.domain.enums import PackagerMode
from release_doctor.io.paths import relative_error_text, relative_posix_path
from release_doctor.io.safe_fs import iter_files, read_text_bounded

_COLLECT_CALLS = frozenset(
    {
        "Tree",
        "collect_all",
        "collect_data_files",
        "collect_dynamic_libs",
        "collect_submodules",
        "copy_metadata",
        "glob",
    }
)


class SpecParseError(Exception):
    """A PyInstaller spec file could not be parsed."""


@dataclass(frozen=True, slots=True)
class SpecDataEntry:
    """One statically extracted ``datas`` or ``binaries`` entry."""

    source: str
    dest: str | None = None
    line: int = 0


@dataclass(frozen=True, slots=True)
class SpecUnresolved:
    """A spec expression that could not be resolved without executing it."""

    field: str
    expression: str
    line: int = 0


@dataclass(frozen=True, slots=True)
class SpecInfo:
    path: str
    uses_collect: bool
    uses_exe: bool
    hiddenimports: tuple[str, ...]
    datas: tuple[str, ...]
    binaries: tuple[str, ...]
    entry_scripts: tuple[str, ...] = ()
    entry_script_line: int = 0
    pathex: tuple[str, ...] = ()
    hookspath: tuple[str, ...] = ()
    runtime_hooks: tuple[str, ...] = ()
    excludes: tuple[str, ...] = ()
    data_entries: tuple[SpecDataEntry, ...] = ()
    binary_entries: tuple[SpecDataEntry, ...] = ()
    collect_calls: tuple[str, ...] = ()
    unresolved: tuple[SpecUnresolved, ...] = ()
    exe_name: str | None = None
    collection_name: str | None = None
    parse_error: str | None = None

    @property
    def mode(self) -> PackagerMode:
        if self.uses_collect:
            return PackagerMode.ONEDIR
        if self.uses_exe:
            return PackagerMode.ONEFILE
        return PackagerMode.UNKNOWN

    @property
    def has_unresolved_resources(self) -> bool:
        """Whether a resource-bearing field could not be resolved statically."""
        resource_fields = {"binaries", "datas", "entry_scripts", "runtime_hooks"}
        return any(item.field in resource_fields for item in self.unresolved)


def find_spec_files(root: Path) -> tuple[Path, ...]:
    files = iter_files(root, max_depth=3)
    return tuple(
        path for path in files if path.suffix == ".spec" and path.name != "pysidedeploy.spec"
    )


def inspect_spec(path: Path, *, root: Path) -> SpecInfo:
    """Parse a spec file and return a static model, including parse failures."""
    relative = relative_posix_path(path, root)
    try:
        text = read_text_bounded(path, label="PyInstaller spec")
        tree = ast.parse(text, filename=relative)
    except (OSError, SyntaxError) as exc:
        return _empty_spec(
            relative,
            parse_error=f"cannot parse spec {relative}: {relative_error_text(exc, root)}",
        )

    uses_collect = False
    uses_exe = False
    hiddenimports: list[str] = []
    entry_scripts: list[str] = []
    entry_script_line = 0
    pathex: list[str] = []
    hookspath: list[str] = []
    runtime_hooks: list[str] = []
    excludes: list[str] = []
    data_entries: list[SpecDataEntry] = []
    binary_entries: list[SpecDataEntry] = []
    collect_calls: list[str] = []
    unresolved: list[SpecUnresolved] = []
    exe_name: str | None = None
    collection_name: str | None = None

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node.func)
        if name == "COLLECT":
            uses_collect = True
            collection_name = collection_name or _keyword_literal(node, "name")
        elif name == "EXE":
            uses_exe = True
            exe_name = exe_name or _keyword_literal(node, "name")
        elif name == "Analysis":
            _inspect_analysis(
                node,
                entry_scripts=entry_scripts,
                pathex=pathex,
                hookspath=hookspath,
                runtime_hooks=runtime_hooks,
                excludes=excludes,
                hiddenimports=hiddenimports,
                data_entries=data_entries,
                binary_entries=binary_entries,
                unresolved=unresolved,
            )
            if node.args and not entry_script_line:
                entry_script_line = node.lineno
        elif name in _COLLECT_CALLS:
            collect_calls.append(_collect_label(node, name))

    return SpecInfo(
        path=relative,
        uses_collect=uses_collect,
        uses_exe=uses_exe,
        hiddenimports=tuple(sorted(set(hiddenimports))),
        datas=tuple(sorted({entry.source for entry in data_entries})),
        binaries=tuple(sorted({entry.source for entry in binary_entries})),
        entry_scripts=tuple(sorted(set(entry_scripts))),
        entry_script_line=entry_script_line,
        pathex=tuple(sorted(set(pathex))),
        hookspath=tuple(sorted(set(hookspath))),
        runtime_hooks=tuple(sorted(set(runtime_hooks))),
        excludes=tuple(sorted(set(excludes))),
        data_entries=tuple(sorted(data_entries, key=lambda item: (item.line, item.source))),
        binary_entries=tuple(sorted(binary_entries, key=lambda item: (item.line, item.source))),
        collect_calls=tuple(sorted(set(collect_calls))),
        unresolved=tuple(
            sorted(unresolved, key=lambda item: (item.field, item.line, item.expression))
        ),
        exe_name=exe_name,
        collection_name=collection_name,
    )


def parse_spec(path: Path, *, root: Path) -> SpecInfo:
    info = inspect_spec(path, root=root)
    if info.parse_error is not None:
        raise SpecParseError(info.parse_error)
    return info


def _empty_spec(path: str, *, parse_error: str | None = None) -> SpecInfo:
    return SpecInfo(
        path=path,
        uses_collect=False,
        uses_exe=False,
        hiddenimports=(),
        datas=(),
        binaries=(),
        parse_error=parse_error,
    )


def _inspect_analysis(
    node: ast.Call,
    *,
    entry_scripts: list[str],
    pathex: list[str],
    hookspath: list[str],
    runtime_hooks: list[str],
    excludes: list[str],
    hiddenimports: list[str],
    data_entries: list[SpecDataEntry],
    binary_entries: list[SpecDataEntry],
    unresolved: list[SpecUnresolved],
) -> None:
    if node.args:
        scripts = _literal_string_list(node.args[0])
        if scripts is None:
            unresolved.append(
                SpecUnresolved(
                    field="entry_scripts",
                    expression=_bounded_unparse(node.args[0]),
                    line=node.lineno,
                )
            )
        else:
            entry_scripts.extend(scripts)

    for keyword in node.keywords:
        if keyword.arg is None:
            continue
        if keyword.arg == "datas":
            entries = _literal_entries(keyword.value)
            if entries is None:
                _record_unresolved(unresolved, "datas", keyword.value)
            else:
                data_entries.extend(entries)
        elif keyword.arg == "binaries":
            entries = _literal_entries(keyword.value)
            if entries is None:
                _record_unresolved(unresolved, "binaries", keyword.value)
            else:
                binary_entries.extend(entries)
        elif keyword.arg == "hiddenimports":
            values = _literal_string_list(keyword.value)
            if values is None:
                _record_unresolved(unresolved, "hiddenimports", keyword.value)
            else:
                hiddenimports.extend(values)
        elif keyword.arg == "pathex":
            values = _literal_string_list(keyword.value)
            if values is None:
                _record_unresolved(unresolved, "pathex", keyword.value)
            else:
                pathex.extend(values)
        elif keyword.arg == "hookspath":
            values = _literal_string_list(keyword.value)
            if values is None:
                _record_unresolved(unresolved, "hookspath", keyword.value)
            else:
                hookspath.extend(values)
        elif keyword.arg == "runtime_hooks":
            values = _literal_string_list(keyword.value)
            if values is None:
                _record_unresolved(unresolved, "runtime_hooks", keyword.value)
            else:
                runtime_hooks.extend(values)
        elif keyword.arg == "excludes":
            values = _literal_string_list(keyword.value)
            if values is None:
                _record_unresolved(unresolved, "excludes", keyword.value)
            else:
                excludes.extend(values)


def _record_unresolved(
    unresolved: list[SpecUnresolved],
    field: str,
    node: ast.AST,
) -> None:
    unresolved.append(
        SpecUnresolved(
            field=field,
            expression=_bounded_unparse(node),
            line=getattr(node, "lineno", 0),
        )
    )


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _keyword_literal(node: ast.Call, keyword: str) -> str | None:
    for item in node.keywords:
        if item.arg != keyword:
            continue
        try:
            value = ast.literal_eval(item.value)
        except (ValueError, SyntaxError):
            return None
        return value if isinstance(value, str) and value.strip() else None
    return None


def _collect_label(node: ast.Call, name: str) -> str:
    arguments = ", ".join(_bounded_unparse(arg) for arg in node.args)
    return f"{name}({arguments})" if arguments else name


def _literal_string_list(node: ast.AST) -> tuple[str, ...] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None
    if isinstance(value, str):
        return (value,)
    if not isinstance(value, (list, tuple)):
        return None
    if any(not isinstance(item, str) for item in value):
        return None
    return tuple(value)


def _literal_entries(node: ast.AST) -> list[SpecDataEntry] | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None
    if isinstance(value, str):
        return [SpecDataEntry(value, None, getattr(node, "lineno", 0))]
    if not isinstance(value, (list, tuple)):
        return None
    entries: list[SpecDataEntry] = []
    line = getattr(node, "lineno", 0)
    for item in value:
        if isinstance(item, str):
            entries.append(SpecDataEntry(item, None, line))
            continue
        if not isinstance(item, (list, tuple)) or not item or not isinstance(item[0], str):
            return None
        dest = item[1] if len(item) > 1 and isinstance(item[1], str) else None
        entries.append(SpecDataEntry(item[0], dest, line))
    return entries


def _bounded_unparse(node: ast.AST) -> str:
    try:
        text = ast.unparse(node)
    except Exception:
        return f"<{type(node).__name__}>"
    collapsed = " ".join(text.split())
    return collapsed if len(collapsed) <= 200 else collapsed[:197] + "..."
