"""Redaction interface.

Phase 1 does not scan for secrets, so the default redactor is intentionally a
pass-through. Phase 5 replaces it with pattern-based redaction before any
secret-bearing evidence can reach a report or log.
"""

from __future__ import annotations

from typing import Protocol


class Redactor(Protocol):
    def redact(self, text: str) -> str:
        """Return text safe to place in evidence, logs, or reports."""
        ...


class NoopRedactor:
    """Phase 1 redactor: no secret-bearing content is collected yet."""

    def redact(self, text: str) -> str:
        return text
