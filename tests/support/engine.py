"""Engine helpers for tests."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from release_doctor.domain.models import DoctorReport
from release_doctor.engine.context import DiagnosticContext
from release_doctor.engine.registry import DiagnosticModule, ModuleRegistry
from release_doctor.engine.runner import AuditEngine
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog
from tests.support.context import make_context


def run_modules(
    project_root: Path,
    modules: Sequence[DiagnosticModule],
    *,
    context: DiagnosticContext | None = None,
    catalog: RuleCatalog | None = None,
) -> DoctorReport:
    registry = ModuleRegistry()
    for module in modules:
        registry.register(module)
    engine = AuditEngine(
        registry,
        catalog=catalog if catalog is not None else build_default_catalog(),
    )
    return engine.run(context if context is not None else make_context(project_root))
