"""Deterministic identifiers and fingerprints for findings."""

from __future__ import annotations

import hashlib
import re

RULE_ID_PATTERN = re.compile(r"^[A-Z]+-[0-9]{3}$")
FINDING_ID_PATTERN = re.compile(r"^F-[0-9]{4,}$")
_MODULE_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


def validate_rule_id(rule_id: str) -> None:
    if not RULE_ID_PATTERN.fullmatch(rule_id):
        raise ValueError(f"invalid rule id: {rule_id!r}")


def validate_finding_id(finding_id: str) -> None:
    if not FINDING_ID_PATTERN.fullmatch(finding_id):
        raise ValueError(f"invalid finding id: {finding_id!r}")


def validate_module_id(module_id: str) -> None:
    if not _MODULE_ID_PATTERN.fullmatch(module_id):
        raise ValueError(f"invalid module id: {module_id!r}")


def format_finding_id(index: int) -> str:
    """Return a stable finding id for a 1-based index."""
    if index < 1:
        raise ValueError("finding index must be >= 1")
    return f"F-{index:04d}"


def compute_finding_fingerprint(
    rule_id: str,
    *,
    file: str | None,
    line: int | None,
    column: int | None,
    title: str,
) -> str:
    """Hash stable finding identity fields, never secret content.

    The fingerprint deliberately excludes evidence text, descriptions, and
    timestamps. It is used for deduplication and report diffs.
    """
    parts = (
        rule_id,
        file or "",
        "" if line is None else str(line),
        "" if column is None else str(column),
        title,
    )
    payload = "\x1f".join(parts).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()
