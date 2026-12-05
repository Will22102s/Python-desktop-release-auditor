"""Static framework API and configuration inspection.

This parser reads first-party Python source with :mod:`ast` and a bounded
``pyproject.toml``. It never imports, executes, or resolves values through the
inspected project. Only literal arguments are recorded as paths; computed
expressions are intentionally ignored.
"""

from __future__ import annotations

import ast
import tomllib
from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.paths import relative_error_text, relative_posix_path
from release_doctor.io.safe_fs import SOURCE_EXCLUDED_DIRS, read_text_bounded, scan_files
from release_doctor.parsing.project_metadata import (
    ProjectMetadata,
    ProjectMetadataError,
    load_project_metadata,
)
from release_doctor.parsing.pyinstaller_spec import find_spec_files

_QT_IMAGE_APIS = frozenset(
    {
        "QIcon",
        "QImage",
        "QMovie",
        "QPixmap",
        "QSound",
    }
)
_QT_QML_APIS = frozenset(
    {
        "QQmlApplicationEngine.load",
        "QQuickView.setSource",
        "QQuickWidget.setSource",
    }
)
_QT_TRANSLATION_APIS = frozenset({"QTranslator.load"})
_QT_PLUGIN_PATH_APIS = frozenset(
    {
        "QApplication.addLibraryPath",
        "QApplication.setLibraryPaths",
        "QCoreApplication.addLibraryPath",
        "QCoreApplication.setLibraryPaths",
    }
)
_TK_ICON_APIS = frozenset(
    {
        "PhotoImage",
        "iconbitmap",
        "iconphoto",
        "PIL.ImageTk.PhotoImage",
    }
)
_TK_THEME_APIS = frozenset({"Style.theme_use", "ttk.Style.theme_use"})
_FLET_ASSET_APIS = frozenset(
    {
        "flet.Audio",
        "flet.Container",
        "flet.Image",
        "flet.Video",
    }
)
_FLET_ASSET_KEYWORDS = frozenset({"image_src", "src"})
_FLET_BUILD_KEYS = frozenset(
    {
        "app_name",
        "assets",
        "build_number",
        "build_version",
        "company",
        "copyright",
        "description",
        "icon",
        "module_name",
        "org",
        "platform",
        "product",
        "splash",
        "template",
    }
)
_FLET_INTERNAL_MODULES = frozenset(
    {
        "flet",
        "flet_cli",
        "flet_core",
        "flet_desktop",
        "flet_runtime",
        "flet_web",
    }
)
_BUILTIN_TK_THEMES = frozenset({"alt", "classic", "clam", "default"})


@dataclass(frozen=True, slots=True)
class FrameworkReference:
    """One literal framework API reference found in source."""

    framework: str
    kind: str
    api: str
    expression: str
    path: str | None
    file: str
    line: int
    column: int


@dataclass(frozen=True, slots=True)
class FrameworkScan:
    references: tuple[FrameworkReference, ...]
    imports: tuple[str, ...]
    flet_build: bool
    flet_assets: tuple[str, ...]
    flet_pack_evidence: bool
    extension_packages: tuple[str, ...]
    parse_errors: tuple[str, ...]
    warnings: tuple[str, ...]


def scan_framework_usage(
    root: Path,
    *,
    max_files: int = 50_000,
    max_depth: int = 32,
    max_file_size: int = 5 * 1024 * 1024,
    excluded_dirs: frozenset[str] = SOURCE_EXCLUDED_DIRS,
) -> FrameworkScan:
    """Inspect first-party source and Flet build configuration statically."""
    scan = scan_files(
        root,
        max_files=max_files,
        max_depth=max_depth,
        excluded_dirs=excluded_dirs,
    )
    references: list[FrameworkReference] = []
    imports: set[str] = set()
    parse_errors: list[str] = []
    warnings: list[str] = list(scan.warnings)

    for path in scan.files:
        if path.suffix != ".py" or path.name in {"setup.py", "conftest.py"}:
            continue
        relative = _relative(path, root)
        try:
            text = read_text_bounded(path, max_bytes=max_file_size, label="Python source")
            tree = ast.parse(text, filename=relative)
        except (OSError, SyntaxError) as exc:
            parse_errors.append(f"{relative}: {relative_error_text(exc, root)}")
            continue
        aliases = _collect_aliases(tree)
        instance_types = _collect_instance_types(tree, aliases)
        imports.update(_collect_import_roots(tree))
        references.extend(
            _collect_references(
                tree,
                aliases,
                instance_types,
                file=relative,
            )
        )

    flet_build, flet_assets, config_warnings = _read_flet_config(root, max_file_size)
    warnings.extend(config_warnings)
    metadata = _load_metadata(root, max_file_size)
    pack_evidence = _has_flet_pack_evidence(root, metadata)
    extension_packages = _extension_packages(imports, metadata)
    if not scan.complete and not warnings:
        warnings.append("framework source scan did not complete within its configured bounds")

    return FrameworkScan(
        references=tuple(
            sorted(
                references,
                key=lambda item: (item.file, item.line, item.column, item.kind, item.expression),
            )
        ),
        imports=tuple(sorted(imports)),
        flet_build=flet_build,
        flet_assets=tuple(sorted(flet_assets)),
        flet_pack_evidence=pack_evidence,
        extension_packages=extension_packages,
        parse_errors=tuple(sorted(set(parse_errors))),
        warnings=tuple(sorted(set(warnings))),
    )


def _collect_aliases(tree: ast.AST) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".", 1)[0]
                aliases[bound] = alias.name if alias.asname else alias.name.split(".", 1)[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            for alias in node.names:
                if alias.name == "*":
                    continue
                bound = alias.asname or alias.name
                aliases[bound] = f"{node.module}.{alias.name}"
    return aliases


def _collect_import_roots(tree: ast.AST) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".", 1)[0])
    return roots


def _collect_instance_types(tree: ast.AST, aliases: dict[str, str]) -> dict[str, str]:
    types: dict[str, str] = {}
    for node in ast.walk(tree):
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name) or not isinstance(node.value, ast.Call):
            continue
        resolved = _resolve_name(node.value.func, aliases, {})
        if resolved is None:
            continue
        terminal = resolved.rsplit(".", 1)[-1]
        if terminal in {
            "QApplication",
            "QCoreApplication",
            "QQmlApplicationEngine",
            "QQuickView",
            "QTranslator",
            "Style",
        }:
            types[target.id] = resolved
    return types


def _collect_references(
    tree: ast.AST,
    aliases: dict[str, str],
    instance_types: dict[str, str],
    *,
    file: str,
) -> list[FrameworkReference]:
    references: list[FrameworkReference] = []
    has_tk = any(value == "tkinter" or value.startswith("tkinter.") for value in aliases.values())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _resolve_name(node.func, aliases, instance_types)
        if name is None:
            continue
        terminal = name.rsplit(".", 1)[-1]
        line = getattr(node, "lineno", 0)
        column = getattr(node, "col_offset", 0) + 1

        if _is_qt(name):
            kind, path = _qt_reference(name, terminal, node)
            if kind is not None:
                references.append(
                    FrameworkReference(
                        framework="Qt",
                        kind=kind,
                        api=name,
                        expression=_expression(node),
                        path=path,
                        file=file,
                        line=line,
                        column=column,
                    )
                )
        elif _is_tk(name) or (has_tk and terminal in {"iconbitmap", "iconphoto", "theme_use"}):
            kind, path = _tk_reference(terminal, node)
            if kind is not None:
                references.append(
                    FrameworkReference(
                        framework="Tkinter",
                        kind=kind,
                        api=name,
                        expression=_expression(node),
                        path=path,
                        file=file,
                        line=line,
                        column=column,
                    )
                )
        elif _is_flet(name):
            if terminal == "app" and name.endswith("flet.app"):
                assets = _keyword_literal(node, "assets_dir")
                if assets:
                    references.append(
                        FrameworkReference(
                            framework="Flet",
                            kind="flet_asset_declaration",
                            api=name,
                            expression=_expression(node),
                            path=assets,
                            file=file,
                            line=line,
                            column=column,
                        )
                    )
                continue
            if name in _FLET_ASSET_APIS:
                path = _first_keyword_literal(node, _FLET_ASSET_KEYWORDS)
                if path:
                    references.append(
                        FrameworkReference(
                            framework="Flet",
                            kind="flet_asset",
                            api=name,
                            expression=_expression(node),
                            path=path,
                            file=file,
                            line=line,
                            column=column,
                        )
                    )
    return references


def _is_qt(name: str) -> bool:
    return name.startswith("PySide6.") or name.startswith("PyQt6.")


def _is_tk(name: str) -> bool:
    return name == "tkinter" or name.startswith("tkinter.") or name.startswith("PIL.ImageTk.")


def _is_flet(name: str) -> bool:
    return name == "flet" or name.startswith("flet.")


def _qt_reference(
    name: str,
    terminal: str,
    node: ast.Call,
) -> tuple[str | None, str | None]:
    if name.endswith("." + terminal) and any(name.endswith("." + api) for api in _QT_IMAGE_APIS):
        return "qt_image", _first_positional_or_keyword(node, "fileName", "file")
    if any(name.endswith("." + api) for api in _QT_QML_APIS):
        return "qt_qml", _first_positional_literal(node)
    if any(name.endswith("." + api) for api in _QT_TRANSLATION_APIS):
        value = _first_positional_literal(node)
        if value is None:
            return None, None
        if value.lower().endswith(".qm"):
            return "qt_translation", value
        if _looks_like_locale(value):
            return "qt_translation_locale", value
        return None, None
    if any(name.endswith("." + api) for api in _QT_PLUGIN_PATH_APIS):
        values = _all_positional_literals(node)
        if not values:
            return None, None
        return "qt_plugin_path", values[0]
    return None, None


def _tk_reference(
    terminal: str,
    node: ast.Call,
) -> tuple[str | None, str | None]:
    if terminal in _TK_ICON_APIS:
        return "tk_icon", _first_positional_or_keyword(node, "file", "bitmap")
    if terminal == "theme_use":
        value = _first_positional_literal(node)
        if value:
            return "tk_theme", value
    return None, None


def _resolve_name(
    node: ast.AST,
    aliases: dict[str, str],
    instance_types: dict[str, str],
) -> str | None:
    if isinstance(node, ast.Name):
        return instance_types.get(node.id) or aliases.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        base = _resolve_name(node.value, aliases, instance_types)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Call):
        return _resolve_name(node.func, aliases, instance_types)
    return None


def _first_positional_literal(node: ast.Call) -> str | None:
    if not node.args:
        return None
    return _literal_str(node.args[0])


def _all_positional_literals(node: ast.Call) -> tuple[str, ...]:
    values: list[str] = []
    for arg in node.args:
        value = _literal_str(arg)
        if value is not None:
            values.append(value)
        elif isinstance(arg, (ast.List, ast.Tuple)):
            for item in arg.elts:
                item_value = _literal_str(item)
                if item_value is not None:
                    values.append(item_value)
    return tuple(values)


def _first_positional_or_keyword(node: ast.Call, *keywords: str) -> str | None:
    value = _first_positional_literal(node)
    if value is not None:
        return value
    for keyword in keywords:
        value = _keyword_literal(node, keyword)
        if value is not None:
            return value
    return None


def _first_keyword_literal(node: ast.Call, keywords: frozenset[str]) -> str | None:
    for keyword in keywords:
        value = _keyword_literal(node, keyword)
        if value is not None:
            return value
    return None


def _keyword_literal(node: ast.Call, keyword: str) -> str | None:
    for item in node.keywords:
        if item.arg == keyword:
            return _literal_str(item.value)
    return None


def _literal_str(node: ast.AST) -> str | None:
    try:
        value = ast.literal_eval(node)
    except (ValueError, SyntaxError):
        return None
    return value if isinstance(value, str) and value.strip() else None


def _expression(node: ast.AST) -> str:
    try:
        text = ast.unparse(node)
    except Exception:
        return f"<{type(node).__name__}>"
    collapsed = " ".join(text.split())
    return collapsed if len(collapsed) <= 200 else collapsed[:197] + "..."


def _looks_like_locale(value: str) -> bool:
    parts = value.replace("-", "_").split("_")
    return 1 <= len(parts) <= 3 and all(part.isalpha() and len(part) <= 8 for part in parts)


def _read_flet_config(
    root: Path,
    max_file_size: int,
) -> tuple[bool, tuple[str, ...], tuple[str, ...]]:
    path = root / "pyproject.toml"
    if not path.is_file():
        return False, (), ()
    try:
        text = read_text_bounded(path, max_bytes=max_file_size, label="pyproject.toml")
        data = tomllib.loads(text)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return False, (), (f"cannot read Flet configuration: {relative_error_text(exc, root)}",)
    tool = data.get("tool")
    if not isinstance(tool, dict):
        return False, (), ()
    flet = tool.get("flet")
    if not isinstance(flet, dict):
        return False, (), ()
    build = any(key in flet for key in _FLET_BUILD_KEYS)
    assets: list[str] = []
    raw_assets = flet.get("assets")
    if isinstance(raw_assets, str):
        assets.append(raw_assets)
    elif isinstance(raw_assets, list):
        assets.extend(item for item in raw_assets if isinstance(item, str))
    return build, tuple(assets), ()


def _load_metadata(root: Path, max_file_size: int) -> ProjectMetadata | None:
    try:
        return load_project_metadata(root, max_file_size=max_file_size)
    except ProjectMetadataError:
        return None


def _has_flet_pack_evidence(root: Path, metadata: ProjectMetadata | None) -> bool:
    if find_spec_files(root):
        return True
    return metadata is not None and "PyInstaller" in metadata.packagers


def _extension_packages(
    imports: set[str],
    metadata: ProjectMetadata | None,
) -> tuple[str, ...]:
    names: set[str] = {
        name for name in imports if name.startswith("flet_") and name not in _FLET_INTERNAL_MODULES
    }
    if metadata is None:
        return tuple(sorted(names))
    for dependency in metadata.dependencies:
        normalized = dependency.normalized_name
        raw = dependency.name.strip().lower().replace("_", "-")
        if raw.startswith("flet-") and normalized not in _FLET_INTERNAL_MODULES:
            names.add(normalized)
    return tuple(sorted(names))


def _relative(path: Path, root: Path) -> str:
    return relative_posix_path(path, root)


def is_builtin_tk_theme(name: str) -> bool:
    return name.lower() in _BUILTIN_TK_THEMES
