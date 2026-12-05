"""Static resource and path reference analysis.

This module parses Python source with :mod:`ast` and evaluates a deliberately
small subset of path expressions. It never imports, executes, or resolves
values through the inspected project.

Resolution bases are explicit so diagnostics can distinguish a path that is
relative to the project root from one that depends on the process working
directory, the source file, ``sys._MEIPASS``, or an absolute path.
"""

from __future__ import annotations

import ast
import posixpath
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath

from release_doctor.io.safe_fs import read_text_bounded

RESOURCE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".avi",
        ".bin",
        ".bmp",
        ".cfg",
        ".conf",
        ".css",
        ".csv",
        ".dat",
        ".db",
        ".flac",
        ".gif",
        ".h5",
        ".htm",
        ".html",
        ".ico",
        ".ini",
        ".j2",
        ".jinja",
        ".jinja2",
        ".joblib",
        ".jpeg",
        ".jpg",
        ".js",
        ".json",
        ".log",
        ".md",
        ".mkv",
        ".mo",
        ".model",
        ".mp3",
        ".mp4",
        ".npy",
        ".npz",
        ".ogg",
        ".onnx",
        ".otf",
        ".pak",
        ".pdf",
        ".pkl",
        ".png",
        ".po",
        ".pt",
        ".pth",
        ".qml",
        ".qm",
        ".qrc",
        ".qss",
        ".sqlite",
        ".sqlite3",
        ".svg",
        ".toml",
        ".ts",
        ".ttf",
        ".txt",
        ".ui",
        ".wasm",
        ".wav",
        ".webm",
        ".webp",
        ".woff",
        ".woff2",
        ".xml",
        ".yaml",
        ".yml",
        ".zip",
    }
)
CONFIG_EXTENSIONS: frozenset[str] = frozenset(
    {".cfg", ".conf", ".env", ".ini", ".json", ".toml", ".yaml", ".yml"}
)
CODE_EXTENSIONS: frozenset[str] = frozenset(
    {".bat", ".dll", ".dylib", ".exe", ".ps1", ".py", ".pyc", ".pyd", ".pyi", ".pyw", ".sh", ".so"}
)
_CONFIG_NAMES: frozenset[str] = frozenset(
    {".env", "config", "configuration", "settings", "preferences"}
)
_WRITE_METHODS = frozenset({"write_bytes", "write_text"})
_READ_METHODS = frozenset({"read_bytes", "read_text"})
_PATH_PRODUCERS = frozenset(
    {
        "Path",
        "pathlib.Path",
        "pathlib.PurePath",
        "PurePath",
        "os.path.abspath",
        "os.path.join",
        "os.path.normpath",
        "os.path.realpath",
    }
)


@dataclass(frozen=True, slots=True)
class _Consumer:
    arg_index: int | None = 0
    keyword: str | None = None
    intent: str = "read"
    write_mode_index: int | None = None


_CONSUMERS: dict[str, _Consumer] = {
    "open": _Consumer(0, "file", "read", 1),
    "io.open": _Consumer(0, "file", "read", 1),
    "codecs.open": _Consumer(0, "file", "read", 1),
    "Image.open": _Consumer(0, None, "read"),
    "PIL.Image.open": _Consumer(0, None, "read"),
    "QPixmap": _Consumer(0, None, "read"),
    "QIcon": _Consumer(0, None, "read"),
    "QFile": _Consumer(0, None, "read"),
    "QMovie": _Consumer(0, None, "read"),
    "QSound": _Consumer(0, None, "read"),
    "QFontDatabase.addApplicationFont": _Consumer(0, None, "read"),
    "loadUi": _Consumer(0, None, "read"),
    "pygame.image.load": _Consumer(0, None, "read"),
    "pygame.mixer.Sound": _Consumer(0, None, "read"),
    "pygame.mixer.music.load": _Consumer(0, None, "read"),
    "PhotoImage": _Consumer(0, "file", "read"),
    "tk.PhotoImage": _Consumer(0, "file", "read"),
    "tkinter.PhotoImage": _Consumer(0, "file", "read"),
    "sqlite3.connect": _Consumer(0, None, "write"),
}


@dataclass(frozen=True, slots=True)
class PathExpression:
    """A partially evaluated path expression."""

    base: str = "dynamic"
    parts: tuple[str, ...] = ()
    absolute: str | None = None
    dynamic: bool = False
    expression: str = ""

    @property
    def text(self) -> str:
        if self.absolute is not None:
            return self.absolute
        return "/".join(part for part in self.parts if part) or self.expression


@dataclass(frozen=True, slots=True)
class ResourceReference:
    """A statically detected reference to an external resource."""

    file: str
    line: int
    column: int
    expression: str
    api: str
    intent: str
    path: str | None
    raw: str
    base: str
    dynamic: bool
    resource_like: bool
    is_config: bool
    escapes_root: bool


def analyze_source_resources(
    text: str,
    *,
    file: str,
    filename: str | None = None,
) -> tuple[ResourceReference, ...]:
    """Return resource references found in ``text`` without executing it."""
    try:
        tree = ast.parse(text, filename=filename or file)
    except SyntaxError as exc:
        raise ResourceParseError(f"{filename or file}:{exc.lineno}: {exc.msg}") from exc
    constants = _module_constants(tree)
    collector = _ResourceCollector(file=file, constants=constants)
    collector.visit(tree)
    return tuple(
        sorted(
            collector.references,
            key=lambda item: (item.file, item.line, item.column, item.expression),
        )
    )


def analyze_file_resources(
    path: Path,
    *,
    file: str,
    max_bytes: int = 5 * 1024 * 1024,
) -> tuple[ResourceReference, ...]:
    """Read and analyze one source file, bounded and without following symlinks."""
    text = read_text_bounded(path, max_bytes=max_bytes, label="Python source")
    return analyze_source_resources(text, file=file, filename=str(path))


class ResourceParseError(Exception):
    """A Python source file could not be parsed for resource references."""


class _ResourceCollector(ast.NodeVisitor):
    def __init__(self, *, file: str, constants: dict[str, str]) -> None:
        self.file = file
        self.constants = constants
        self.references: list[ResourceReference] = []
        self._consumed: set[int] = set()

    def visit_Call(self, node: ast.Call) -> None:
        if id(node) in self._consumed:
            return
        name = _call_name(node.func) or ""
        consumer = _CONSUMERS.get(name) or _CONSUMERS.get(name.rsplit(".", 1)[-1])
        if consumer is not None:
            argument = _consumer_argument(node, consumer)
            if argument is not None:
                intent = _consumer_intent(node, consumer)
                self._add_reference(node, argument, name, intent)
                self._mark_consumed(argument)
            self.generic_visit(node)
            return

        if isinstance(node.func, ast.Attribute) and node.func.attr in (
            _READ_METHODS | _WRITE_METHODS
        ):
            if id(node.func.value) not in self._consumed:
                intent = "write" if node.func.attr in _WRITE_METHODS else "read"
                self._add_reference(node, node.func.value, f"Path.{node.func.attr}", intent)
                self._mark_consumed(node.func.value)
            self.generic_visit(node)
            return

        if name in _PATH_PRODUCERS:
            expression = _evaluate(node, self.constants)
            if expression.base not in {"dynamic", "executable", "home"} and _is_resource_like(
                expression, name
            ):
                self._add_reference(node, node, name, "unknown")
        self.generic_visit(node)

    def visit_BinOp(self, node: ast.BinOp) -> None:
        if id(node) not in self._consumed and isinstance(node.op, (ast.Add, ast.Div)):
            expression = _evaluate(node, self.constants)
            if (
                not expression.dynamic
                and expression.base in {"cwd", "meipass", "relative", "source_dir"}
                and _is_resource_like(expression, "path")
            ):
                self._add_reference(node, node, "path", "unknown")
                self._mark_consumed(node)
        self.generic_visit(node)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        if id(node) not in self._consumed:
            expression = _evaluate(node, self.constants)
            if (
                not expression.dynamic
                and expression.base in {"cwd", "meipass", "relative", "source_dir"}
                and _is_resource_like(expression, "path")
            ):
                self._add_reference(node, node, "path", "unknown")
        self.generic_visit(node)

    def _add_reference(
        self,
        node: ast.Call | ast.BinOp | ast.JoinedStr,
        argument: ast.AST,
        api: str,
        intent: str,
    ) -> None:
        expression = _evaluate(argument, self.constants)
        if expression.dynamic:
            if api not in _CONSUMERS and api != "path":
                return
            self.references.append(
                ResourceReference(
                    file=self.file,
                    line=getattr(node, "lineno", 0),
                    column=getattr(node, "col_offset", 0) + 1,
                    expression=_bounded_unparse(argument),
                    api=api,
                    intent=intent,
                    path=None,
                    raw=_bounded_unparse(argument),
                    base="dynamic",
                    dynamic=True,
                    resource_like=True,
                    is_config=False,
                    escapes_root=False,
                )
            )
            return
        if not _is_resource_like(expression, api):
            return
        path = _project_path(expression, self.file)
        self.references.append(
            ResourceReference(
                file=self.file,
                line=getattr(node, "lineno", 0),
                column=getattr(node, "col_offset", 0) + 1,
                expression=_bounded_unparse(node),
                api=api,
                intent=intent,
                path=path,
                raw=expression.text,
                base=expression.base,
                dynamic=False,
                resource_like=True,
                is_config=_is_config(expression),
                escapes_root=path is not None and _escapes_root(path),
            )
        )

    def _mark_consumed(self, node: ast.AST) -> None:
        for child in ast.walk(node):
            self._consumed.add(id(child))


def _module_constants(tree: ast.Module) -> dict[str, str]:
    constants: dict[str, str] = {}
    reassigned: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                value = _string_constant(node.value)
                if value is not None and target.id not in constants:
                    constants[target.id] = value
                elif target.id in constants:
                    reassigned.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            value = _string_constant(node.value) if node.value is not None else None
            if value is not None and node.target.id not in constants:
                constants[node.target.id] = value
        elif isinstance(node, ast.AugAssign) and isinstance(node.target, ast.Name):
            reassigned.add(node.target.id)
    for name in reassigned:
        constants.pop(name, None)
    return constants


def _consumer_argument(node: ast.Call, consumer: _Consumer) -> ast.AST | None:
    if consumer.arg_index is not None and consumer.arg_index < len(node.args):
        return node.args[consumer.arg_index]
    if consumer.keyword is not None:
        for keyword in node.keywords:
            if keyword.arg == consumer.keyword:
                return keyword.value
    return None


def _consumer_intent(node: ast.Call, consumer: _Consumer) -> str:
    if consumer.write_mode_index is None:
        return consumer.intent
    index = consumer.write_mode_index
    if index < len(node.args):
        mode = _string_constant(node.args[index])
    else:
        mode = None
        for keyword in node.keywords:
            if keyword.arg == "mode":
                mode = _string_constant(keyword.value)
    if mode is None:
        return consumer.intent
    return "write" if any(char in mode for char in "wax+") else "read"


def _evaluate(node: ast.AST, constants: dict[str, str]) -> PathExpression:
    expression = _bounded_unparse(node)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return _literal_expression(node.value, expression)
        return _dynamic(expression)
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                parts.append(value.value)
            else:
                return _dynamic(expression)
        return _literal_expression("".join(parts), expression)
    if isinstance(node, ast.Name):
        if node.id == "__file__":
            return PathExpression(base="source_file", expression=expression)
        if node.id in constants:
            return _literal_expression(constants[node.id], expression)
        return _dynamic(expression)
    if isinstance(node, ast.Attribute):
        if node.attr == "_MEIPASS" and isinstance(node.value, ast.Name) and node.value.id == "sys":
            return PathExpression(base="meipass", expression=expression)
        if (
            node.attr == "executable"
            and isinstance(node.value, ast.Name)
            and node.value.id == "sys"
        ):
            return PathExpression(base="executable", expression=expression)
        inner = _evaluate(node.value, constants)
        if node.attr in {"resolve", "absolute"}:
            if node.attr == "absolute" and inner.base == "relative":
                return PathExpression(
                    base="cwd", parts=inner.parts, expression=expression, dynamic=inner.dynamic
                )
            return PathExpression(
                base=inner.base,
                parts=inner.parts,
                absolute=inner.absolute,
                dynamic=inner.dynamic,
                expression=expression,
            )
        if node.attr == "parent":
            if inner.base in {"source_dir", "source_file"}:
                return PathExpression(base="source_dir", expression=expression)
            if inner.base == "relative" and inner.parts:
                return PathExpression(
                    base="relative",
                    parts=inner.parts[:-1],
                    expression=expression,
                )
            if inner.base == "absolute" and inner.absolute is not None:
                parent = posixpath.dirname(inner.absolute.replace("\\", "/"))
                return PathExpression(
                    base="absolute",
                    absolute=parent or "/",
                    expression=expression,
                )
            return PathExpression(
                base=inner.base, parts=inner.parts, expression=expression, dynamic=inner.dynamic
            )
        return _dynamic(expression)
    if isinstance(node, ast.BinOp):
        left = _evaluate(node.left, constants)
        right = _evaluate(node.right, constants)
        if left.dynamic or right.dynamic:
            return _dynamic(expression)
        return _combine(left, right, node.op, expression)
    if isinstance(node, ast.Call):
        return _evaluate_call(node, constants, expression)
    return _dynamic(expression)


def _evaluate_call(
    node: ast.Call,
    constants: dict[str, str],
    expression: str,
) -> PathExpression:
    if isinstance(node.func, ast.Attribute) and node.func.attr in {
        "absolute",
        "joinpath",
        "resolve",
    }:
        inner = _evaluate(node.func.value, constants)
        if inner.dynamic:
            return _dynamic(expression)
        if node.func.attr == "joinpath":
            result = inner
            for argument in node.args:
                value = _evaluate(argument, constants)
                if value.dynamic:
                    return _dynamic(expression)
                result = _combine(result, value, ast.Div(), expression)
            return PathExpression(
                base=result.base,
                parts=result.parts,
                absolute=result.absolute,
                expression=expression,
            )
        if node.func.attr == "absolute" and inner.base == "relative":
            return PathExpression(base="cwd", parts=inner.parts, expression=expression)
        return PathExpression(
            base=inner.base,
            parts=inner.parts,
            absolute=inner.absolute,
            expression=expression,
        )

    name = _call_name(node.func) or ""
    if name in {"Path", "pathlib.Path", "pathlib.PurePath", "PurePath"}:
        if not node.args:
            return PathExpression(base="relative", expression=expression)
        inner = _evaluate(node.args[0], constants)
        if inner.base == "dynamic":
            return _dynamic(expression)
        return PathExpression(
            base=inner.base,
            parts=inner.parts,
            absolute=inner.absolute,
            expression=expression,
        )
    if name in {"Path.cwd", "pathlib.Path.cwd", "os.getcwd"}:
        return PathExpression(base="cwd", expression=expression)
    if name in {"Path.home", "pathlib.Path.home"}:
        return PathExpression(base="home", expression=expression)
    if name in {"os.path.expanduser", "posixpath.expanduser"}:
        if node.args:
            literal = _string_constant(node.args[0])
            if literal is not None and literal.startswith("~"):
                remainder = literal[1:].lstrip("/\\")
                parts = (remainder,) if remainder else ()
                return PathExpression(base="home", parts=parts, expression=expression)
        return _dynamic(expression)
    if name in {"os.path.join", "posixpath.join", "ntpath.join"}:
        values = [_evaluate(argument, constants) for argument in node.args]
        if not values or any(value.dynamic for value in values):
            return _dynamic(expression)
        result = values[0]
        for value in values[1:]:
            result = _combine(result, value, ast.Div(), expression)
        return PathExpression(
            base=result.base,
            parts=result.parts,
            absolute=result.absolute,
            expression=expression,
        )
    if name in {"os.path.abspath", "os.path.realpath", "posixpath.abspath"}:
        if not node.args:
            return _dynamic(expression)
        inner = _evaluate(node.args[0], constants)
        if inner.base == "dynamic":
            return _dynamic(expression)
        base = "cwd" if inner.base == "relative" else inner.base
        return PathExpression(
            base=base,
            parts=inner.parts,
            absolute=inner.absolute,
            expression=expression,
        )
    if name in {"os.path.normpath", "posixpath.normpath"}:
        if not node.args:
            return _dynamic(expression)
        inner = _evaluate(node.args[0], constants)
        if inner.base == "dynamic":
            return _dynamic(expression)
        return PathExpression(
            base=inner.base,
            parts=inner.parts,
            absolute=inner.absolute,
            expression=expression,
        )
    if name in {"os.path.dirname", "posixpath.dirname"}:
        if not node.args:
            return _dynamic(expression)
        inner = _evaluate(node.args[0], constants)
        if inner.base in {"source_file", "source_dir"}:
            return PathExpression(base="source_dir", expression=expression)
        if inner.base == "relative" and inner.parts:
            return PathExpression(base="relative", parts=inner.parts[:-1], expression=expression)
        if inner.base == "absolute" and inner.absolute is not None:
            parent = posixpath.dirname(inner.absolute.replace("\\", "/"))
            return PathExpression(base="absolute", absolute=parent or "/", expression=expression)
        return _dynamic(expression)
    if name in {"str", "os.fspath", "os.path.expandvars"}:
        if name == "os.path.expandvars":
            return _dynamic(expression)
        if node.args:
            inner = _evaluate(node.args[0], constants)
            return PathExpression(
                base=inner.base,
                parts=inner.parts,
                absolute=inner.absolute,
                dynamic=inner.dynamic,
                expression=expression,
            )
    return _dynamic(expression)


def _combine(
    left: PathExpression,
    right: PathExpression,
    operator: ast.operator,
    expression: str,
) -> PathExpression:
    if isinstance(operator, ast.Add):
        if left.base == "relative" and right.base == "relative":
            combined = "".join(("".join(left.parts), "".join(right.parts)))
            return _literal_expression(combined, expression)
        if left.base == "relative" and right.base == "absolute" and right.absolute is not None:
            combined = "".join(left.parts) + right.absolute
            return _literal_expression(combined, expression)
        if left.base == "absolute" and left.absolute is not None and right.base == "relative":
            return _literal_expression(left.absolute + "".join(right.parts), expression)
    if left.base == "absolute" and left.absolute is not None:
        joined = posixpath.join(left.absolute.replace("\\", "/"), *right.parts)
        return PathExpression(base="absolute", absolute=joined, expression=expression)
    return PathExpression(
        base=left.base,
        parts=left.parts + right.parts,
        absolute=left.absolute,
        expression=expression,
    )


def _literal_expression(value: str, expression: str) -> PathExpression:
    absolute = _absolute_path(value)
    if absolute is not None:
        return PathExpression(base="absolute", absolute=absolute, expression=expression)
    return PathExpression(base="relative", parts=(value,), expression=expression)


def _dynamic(expression: str) -> PathExpression:
    return PathExpression(base="dynamic", dynamic=True, expression=expression)


def _absolute_path(value: str) -> str | None:
    if PurePosixPath(value).is_absolute() or PureWindowsPath(value).is_absolute():
        return value
    return None


def _project_path(expression: PathExpression, file: str) -> str | None:
    parts = tuple(_to_posix(part) for part in expression.parts)
    if expression.base in {"relative", "cwd"}:
        return _normalize(parts)
    if expression.base == "source_dir":
        source_dir = str(PurePosixPath(file).parent)
        return _normalize((source_dir, *parts))
    if expression.base == "meipass":
        return _normalize(parts)
    return None


def _normalize(parts: tuple[str, ...]) -> str:
    joined = posixpath.join(*parts) if parts else "."
    return posixpath.normpath(joined.replace("\\", "/"))


def _to_posix(value: str) -> str:
    return value.replace("\\", "/")


def _escapes_root(path: str) -> bool:
    return path == ".." or path.startswith("../")


def _is_resource_like(expression: PathExpression, api: str) -> bool:
    if expression.base in {"executable", "home"}:
        return False
    if expression.base == "absolute":
        text = (expression.absolute or "").replace("\\", "/")
        name = PurePosixPath(text).name
    elif expression.parts:
        text = expression.parts[-1]
        name = PurePosixPath(text.replace("\\", "/")).name
    else:
        return False
    suffix = PurePosixPath(name).suffix.lower()
    if suffix in RESOURCE_EXTENSIONS:
        return True
    if suffix in CODE_EXTENSIONS:
        return False
    if api in _CONSUMERS:
        return suffix != "" or "/" in text
    return False


def _is_config(expression: PathExpression) -> bool:
    if expression.base == "absolute":
        name = PurePosixPath((expression.absolute or "").replace("\\", "/")).name
    elif expression.parts:
        name = PurePosixPath(expression.parts[-1].replace("\\", "/")).name
    else:
        return False
    return name.lower() in _CONFIG_NAMES or PurePosixPath(name).suffix.lower() in CONFIG_EXTENSIONS


def _string_constant(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _call_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = _call_name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return None


def _bounded_unparse(node: ast.AST) -> str:
    try:
        text = ast.unparse(node)
    except Exception:
        return f"<{type(node).__name__}>"
    collapsed = " ".join(text.split())
    return collapsed if len(collapsed) <= 200 else collapsed[:197] + "..."
