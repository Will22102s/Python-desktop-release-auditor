"""Static Inno Setup script parsing.

The parser reads a deliberately small, common subset of the installer script as
text. It never compiles, executes, or runs the installer, and it never evaluates
Inno Setup constants or expressions. Phase 3 added groundwork; Phase 5 adds the
section and parameter helpers used by the installer diagnostics.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.paths import relative_error_text, relative_posix_path
from release_doctor.io.safe_fs import read_text_bounded

_INTERESTING_SECTIONS = frozenset(
    {
        "Dirs",
        "Files",
        "Icons",
        "Registry",
        "Run",
        "Setup",
        "Tasks",
        "UninstallDelete",
        "UninstallRun",
    }
)


class IssParseError(Exception):
    """An Inno Setup script could not be read."""


@dataclass(frozen=True, slots=True)
class IssEntry:
    section: str
    key: str
    value: str
    line: int

    def as_dict(self) -> dict[str, object]:
        return {
            "section": self.section,
            "key": self.key,
            "value": self.value,
            "line": self.line,
        }

    @property
    def parameters(self) -> dict[str, str]:
        """Return ``;``-separated ``Name: value`` parameters, lower-cased keys."""
        return split_parameters(self.value)


@dataclass(frozen=True, slots=True)
class IssInfo:
    path: str
    entries: tuple[IssEntry, ...]
    warnings: tuple[str, ...] = ()

    @property
    def setup(self) -> tuple[IssEntry, ...]:
        return self.section("Setup")

    @property
    def files(self) -> tuple[IssEntry, ...]:
        return self.section("Files")

    @property
    def source_paths(self) -> tuple[str, ...]:
        return tuple(
            entry.value.split(";", 1)[0].strip().strip('"')
            for entry in self.files
            if entry.key.lower() == "source"
        )

    def section(self, name: str) -> tuple[IssEntry, ...]:
        return tuple(entry for entry in self.entries if entry.section.lower() == name.lower())

    def directives(self, name: str) -> dict[str, str]:
        """Return the last value for each key in a directive section."""
        values: dict[str, str] = {}
        for entry in self.section(name):
            values[entry.key.strip().lower()] = entry.value.strip()
        return values

    def setup_directive(self, key: str) -> str | None:
        return self.directives("Setup").get(key.lower())


def parse_iss(path: Path, *, root: Path, max_bytes: int = 5 * 1024 * 1024) -> IssInfo:
    """Parse an Inno Setup script as text. It is never executed."""
    relative = relative_posix_path(path, root)
    try:
        text = read_text_bounded(path, max_bytes=max_bytes, label="Inno Setup script")
    except OSError as exc:
        raise IssParseError(
            f"cannot read Inno Setup script {relative}: {relative_error_text(exc, root)}"
        ) from exc
    return parse_iss_text(text, path=relative)


def parse_iss_text(text: str, *, path: str = "<memory>") -> IssInfo:
    entries: list[IssEntry] = []
    warnings: list[str] = []
    section: str | None = None
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith(";") or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if section is None or section not in _INTERESTING_SECTIONS:
            continue
        if "=" in line:
            key, value = line.split("=", 1)
        elif ":" in line:
            key, value = line.split(":", 1)
        else:
            warnings.append(f"{path}:{number}: ignored line without '=' or ':'")
            continue
        entries.append(
            IssEntry(
                section=section,
                key=key.strip(),
                value=value.strip(),
                line=number,
            )
        )
    return IssInfo(
        path=path,
        entries=tuple(entries),
        warnings=tuple(sorted(set(warnings))),
    )


def split_parameters(value: str) -> dict[str, str]:
    """Split an Inno Setup entry value on ``;`` outside quotes.

    Each named part is expected to look like ``Name: value``. A first part
    without a colon is kept as the positional value (for example the ``Source``
    of a ``[Files]`` entry). The parser does not attempt to evaluate constants.
    """
    parts: list[str] = []
    current: list[str] = []
    in_quotes = False
    for character in value:
        if character == '"':
            in_quotes = not in_quotes
            current.append(character)
        elif character == ";" and not in_quotes:
            parts.append("".join(current))
            current = []
        else:
            current.append(character)
    parts.append("".join(current))

    parameters: dict[str, str] = {}
    for part in parts:
        if ":" not in part:
            stripped = part.strip().strip('"')
            if stripped and "" not in parameters:
                parameters[""] = stripped
            continue
        name, raw_value = part.split(":", 1)
        parameters[name.strip().lower()] = raw_value.strip().strip('"')
    return parameters


def first_parameter(entry: IssEntry, name: str) -> str | None:
    """Return a named parameter from an entry, or the bare value for a directive."""
    parameters = entry.parameters
    if name.lower() in parameters:
        return parameters[name.lower()]
    if entry.key.lower() == name.lower():
        if "" in parameters:
            return parameters[""]
        return entry.value.strip().strip('"')
    if "" in parameters and name.lower() in {"source", "name", "filename"}:
        return parameters[""]
    return None
