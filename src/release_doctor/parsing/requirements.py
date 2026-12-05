"""Requirements-file parsing without third-party packaging dependencies."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.paths import relative_posix_path
from release_doctor.io.safe_fs import read_text_bounded

_REQUIREMENT_RE = re.compile(
    r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)"
    r"(?P<extras>\[[^\]]*\])?"
    r"\s*(?P<rest>.*)$"
)
_DEV_GROUPS = {"dev", "develop", "development", "test", "tests", "lint", "docs", "typing"}


@dataclass(frozen=True, slots=True)
class RequirementRecord:
    name: str
    normalized_name: str
    specifier: str
    marker: str
    source: str
    line: int | None


def normalize_name(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name).lower()


def parse_requirement_line(
    line: str,
    *,
    source: str,
    line_number: int | None = None,
) -> RequirementRecord | None:
    """Parse one requirement line, returning ``None`` for comments/options."""
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith(("-", "--")) or stripped.startswith((".", "/")):
        return None
    if " #" in stripped:
        stripped = stripped.split(" #", 1)[0].strip()
    match = _REQUIREMENT_RE.match(stripped)
    if match is None:
        return None
    name = match.group("name")
    rest = match.group("rest").strip()
    marker = ""
    if ";" in rest:
        rest, marker = rest.split(";", 1)
        rest = rest.strip()
        marker = marker.strip()
    specifier = rest
    if specifier.startswith("(") and specifier.endswith(")"):
        specifier = specifier[1:-1].strip()
    return RequirementRecord(
        name=name,
        normalized_name=normalize_name(name),
        specifier=specifier,
        marker=marker,
        source=source,
        line=line_number,
    )


def parse_requirements_text(
    text: str,
    *,
    source: str,
) -> tuple[RequirementRecord, ...]:
    records: list[RequirementRecord] = []
    pending = ""
    start_line = 1
    for index, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.rstrip()
        if not pending:
            start_line = index
        if line.endswith("\\"):
            pending += line[:-1] + " "
            continue
        line = pending + line
        pending = ""
        record = parse_requirement_line(line, source=source, line_number=start_line)
        if record is not None:
            records.append(record)
    if pending.strip():
        record = parse_requirement_line(pending, source=source, line_number=start_line)
        if record is not None:
            records.append(record)
    return tuple(records)


def read_requirements_file(
    path: Path,
    *,
    root: Path,
    max_bytes: int = 5 * 1024 * 1024,
) -> tuple[RequirementRecord, ...]:
    source = relative_posix_path(path, root)
    text = read_text_bounded(path, max_bytes=max_bytes, label="requirements file")
    return parse_requirements_text(text, source=source)


def is_dev_requirements(source: str) -> bool:
    stem = Path(source).stem.lower()
    return any(group in stem for group in _DEV_GROUPS)
