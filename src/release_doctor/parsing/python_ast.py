"""Static Python AST analysis.

Only ``ast.parse`` is used. Target modules are never imported or executed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.safe_fs import SOURCE_EXCLUDED_DIRS, iter_files, read_text_bounded

_PLATFORM_MARKERS = ("sys.platform", "platform.system", "os.name", "platform.platform")
_IMPORT_GUARD_NAMES = {"ImportError", "ModuleNotFoundError", "Exception", "BaseException"}


class PythonParseError(Exception):
    """A Python source or spec file could not be parsed."""


@dataclass(frozen=True, slots=True)
class ImportRecord:
    module: str
    root: str
    line: int
    column: int
    guarded: bool
    type_checking: bool
    platform_condition: str | None


@dataclass(frozen=True, slots=True)
class DynamicImportRecord:
    module: str | None
    line: int
    column: int
    guarded: bool
    type_checking: bool
    platform_condition: str | None


@dataclass(frozen=True, slots=True)
class SourceAnalysis:
    imports: tuple[ImportRecord, ...]
    dynamic_imports: tuple[DynamicImportRecord, ...]
    main_guard: bool = False
    main_calls: tuple[str, ...] = ()
    module_functions: tuple[str, ...] = ()


def analyze_file(
    path: Path,
    *,
    max_bytes: int = 5 * 1024 * 1024,
    filename: str | None = None,
) -> SourceAnalysis:
    text = read_text_bounded(path, max_bytes=max_bytes, label="Python source")
    return analyze_source(text, filename=filename or str(path))


def analyze_source(text: str, *, filename: str = "<unknown>") -> SourceAnalysis:
    try:
        tree = ast.parse(text, filename=filename)
    except SyntaxError as exc:
        raise PythonParseError(f"{filename}:{exc.lineno}: {exc.msg}") from exc
    collector = _ImportCollector()
    collector.visit(tree)
    return SourceAnalysis(
        imports=tuple(collector.imports),
        dynamic_imports=tuple(collector.dynamic_imports),
        main_guard=collector.main_guard,
        main_calls=tuple(sorted(set(collector.main_calls))),
        module_functions=tuple(sorted(set(collector.module_functions))),
    )


def iter_python_files(root: Path) -> tuple[Path, ...]:
    return tuple(
        path
        for path in iter_files(root, excluded_dirs=SOURCE_EXCLUDED_DIRS)
        if path.suffix == ".py" and path.name not in {"setup.py", "conftest.py"}
    )


def _platform_condition(node: ast.AST) -> str | None:
    try:
        text = ast.unparse(node)
    except Exception:
        return None
    if any(marker in text for marker in _PLATFORM_MARKERS):
        return text
    return None


def _is_type_checking(node: ast.AST) -> bool:
    try:
        text = ast.unparse(node)
    except Exception:
        return False
    return "TYPE_CHECKING" in text


def _is_main_guard(node: ast.AST) -> bool:
    if not isinstance(node, ast.Compare):
        return False
    if len(node.ops) != 1 or len(node.comparators) != 1:
        return False
    left = node.left
    right = node.comparators[0]
    if not isinstance(node.ops[0], ast.Eq):
        return False
    return (
        isinstance(left, ast.Name)
        and left.id == "__name__"
        and isinstance(right, ast.Constant)
        and right.value == "__main__"
    ) or (
        isinstance(right, ast.Name)
        and right.id == "__name__"
        and isinstance(left, ast.Constant)
        and left.value == "__main__"
    )


def _try_guards_imports(node: ast.Try) -> bool:
    for handler in node.handlers:
        if handler.type is None:
            return True
        names: list[str] = []
        if isinstance(handler.type, ast.Name):
            names = [handler.type.id]
        elif isinstance(handler.type, ast.Tuple):
            names = [item.id for item in handler.type.elts if isinstance(item, ast.Name)]
        if any(name in _IMPORT_GUARD_NAMES for name in names):
            return True
    return False


class _ImportCollector(ast.NodeVisitor):
    def __init__(self) -> None:
        self.imports: list[ImportRecord] = []
        self.dynamic_imports: list[DynamicImportRecord] = []
        self.main_guard = False
        self.main_calls: list[str] = []
        self.module_functions: list[str] = []
        self._guarded = 0
        self._type_checking = 0
        self._platform: list[str] = []
        self._main_guard = 0
        self._function_depth = 0

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if self._function_depth == 0:
            self.module_functions.append(node.name)
        self._function_depth += 1
        try:
            self.generic_visit(node)
        finally:
            self._function_depth -= 1

    def visit_Try(self, node: ast.Try) -> None:
        guarded = _try_guards_imports(node)
        self._guarded += int(guarded)
        try:
            self.generic_visit(node)
        finally:
            self._guarded -= int(guarded)

    def visit_If(self, node: ast.If) -> None:
        platform = _platform_condition(node.test)
        type_checking = _is_type_checking(node.test)
        main_guard = _is_main_guard(node.test)
        if platform is not None:
            self._platform.append(platform)
        self._type_checking += int(type_checking)
        self._main_guard += int(main_guard)
        self.main_guard = self.main_guard or main_guard
        try:
            self.generic_visit(node)
        finally:
            self._main_guard -= int(main_guard)
            self._type_checking -= int(type_checking)
            if platform is not None:
                self._platform.pop()

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self._record_import(alias.name, node)
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.level == 0 and node.module:
            self._record_import(node.module, node)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if self._main_guard:
            if isinstance(node.func, ast.Name):
                self.main_calls.append(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                self.main_calls.append(node.func.attr)
        dynamic = self._dynamic_module(node)
        if dynamic is not None:
            self.dynamic_imports.append(
                DynamicImportRecord(
                    module=dynamic,
                    line=node.lineno,
                    column=node.col_offset + 1,
                    guarded=self._guarded > 0,
                    type_checking=self._type_checking > 0,
                    platform_condition=self._platform[-1] if self._platform else None,
                )
            )
        self.generic_visit(node)

    def _record_import(self, module: str, node: ast.AST) -> None:
        root = module.split(".", 1)[0]
        if not root:
            return
        self.imports.append(
            ImportRecord(
                module=module,
                root=root,
                line=getattr(node, "lineno", 0),
                column=getattr(node, "col_offset", 0) + 1,
                guarded=self._guarded > 0,
                type_checking=self._type_checking > 0,
                platform_condition=self._platform[-1] if self._platform else None,
            )
        )

    @staticmethod
    def _dynamic_module(node: ast.Call) -> str | None:
        is_import_module = (
            isinstance(node.func, ast.Attribute)
            and node.func.attr == "import_module"
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "importlib"
        )
        is_dunder_import = isinstance(node.func, ast.Name) and node.func.id == "__import__"
        if not (is_import_module or is_dunder_import):
            return None
        if (
            node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            return node.args[0].value
        return ""
