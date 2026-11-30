"""Bounded resource limits for static inspection.

Phase 1 does not traverse project files, but the limits are defined now so
later phases cannot accidentally introduce unbounded reads.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Limits:
    max_file_size_bytes: int = 5 * 1024 * 1024
    max_total_bytes: int = 512 * 1024 * 1024
    max_files: int = 50_000
    max_depth: int = 32
    max_findings: int = 10_000
    max_evidence_items: int = 20
    max_line_length: int = 4_000
    max_ast_nodes: int = 500_000
    module_timeout_seconds: float = 30.0
    audit_timeout_seconds: float = 300.0

    def __post_init__(self) -> None:
        positive = (
            self.max_file_size_bytes,
            self.max_total_bytes,
            self.max_files,
            self.max_depth,
            self.max_findings,
            self.max_evidence_items,
            self.max_line_length,
            self.max_ast_nodes,
            self.module_timeout_seconds,
            self.audit_timeout_seconds,
        )
        if any(value <= 0 for value in positive):
            raise ValueError("all limits must be positive")
