"""Diagnostic module contract and deterministic registry."""

from __future__ import annotations

from collections.abc import Collection
from typing import Protocol, runtime_checkable

from release_doctor.domain.errors import RegistryError
from release_doctor.domain.ids import validate_module_id
from release_doctor.domain.models import ModuleResult
from release_doctor.engine.context import DiagnosticContext

MODULE_PRIORITY: tuple[str, ...] = (
    "fingerprint",
    "dependencies",
    "resources",
    "framework",
    "artifacts",
    "installer",
    "security",
)


@runtime_checkable
class DiagnosticModule(Protocol):
    """Contract every static diagnostic module must satisfy."""

    module_id: str
    module_name: str
    requires: Collection[str]
    required_capabilities: Collection[str]
    applies_to: Collection[str]

    def run(self, context: DiagnosticContext) -> ModuleResult:
        """Inspect the project and return a standardized result."""
        ...


class ModuleRegistry:
    """Explicit, duplicate-safe registry with deterministic ordering."""

    def __init__(self) -> None:
        self._modules: dict[str, DiagnosticModule] = {}

    def register(self, module: DiagnosticModule) -> None:
        validate_module(module)
        if module.module_id in self._modules:
            raise RegistryError(f"duplicate module id: {module.module_id}")
        self._modules[module.module_id] = module

    def get(self, module_id: str) -> DiagnosticModule:
        try:
            return self._modules[module_id]
        except KeyError as exc:
            raise RegistryError(f"unknown module id: {module_id}") from exc

    def list_modules(self) -> tuple[DiagnosticModule, ...]:
        return tuple(sorted(self._modules.values(), key=_priority_key))

    def ordered_modules(self) -> tuple[DiagnosticModule, ...]:
        """Return modules in dependency order with a stable tie-break."""
        module_ids = set(self._modules)
        dependencies = {
            module_id: set(module.requires) for module_id, module in self._modules.items()
        }
        for module_id, requires in dependencies.items():
            unknown = requires - module_ids
            if unknown:
                raise RegistryError(
                    f"module {module_id!r} requires unknown module(s): "
                    + ", ".join(sorted(unknown))
                )

        remaining = set(module_ids)
        ordered: list[DiagnosticModule] = []
        while remaining:
            ready = sorted(
                (module_id for module_id in remaining if not dependencies[module_id]),
                key=lambda module_id: _priority_key(self._modules[module_id]),
            )
            if not ready:
                raise RegistryError("module dependency cycle: " + ", ".join(sorted(remaining)))
            for module_id in ready:
                ordered.append(self._modules[module_id])
                remaining.remove(module_id)
                for other in remaining:
                    dependencies[other].discard(module_id)
        return tuple(ordered)

    def module_ids(self) -> tuple[str, ...]:
        return tuple(module.module_id for module in self.list_modules())

    def __len__(self) -> int:
        return len(self._modules)

    def __contains__(self, module_id: object) -> bool:
        return module_id in self._modules


def validate_module(module: object) -> None:
    """Validate a candidate module without executing it."""
    if not isinstance(module, DiagnosticModule):
        raise RegistryError("module does not implement the DiagnosticModule protocol")
    if not isinstance(module.module_id, str):
        raise RegistryError("module_id must be a string")
    try:
        validate_module_id(module.module_id)
    except ValueError as exc:
        raise RegistryError(str(exc)) from exc
    if not isinstance(module.module_name, str) or not module.module_name.strip():
        raise RegistryError("module_name must be a non-empty string")
    if not callable(module.run):
        raise RegistryError("module run() must be callable")
    for attribute in ("requires", "required_capabilities", "applies_to"):
        value = getattr(module, attribute)
        if isinstance(value, str) or not isinstance(value, Collection):
            raise RegistryError(f"{attribute} must be a collection of strings")
        if any(not isinstance(item, str) or not item for item in value):
            raise RegistryError(f"{attribute} must contain non-empty strings")


def _priority_key(module: DiagnosticModule) -> tuple[int, str]:
    try:
        index = MODULE_PRIORITY.index(module.module_id)
    except ValueError:
        index = len(MODULE_PRIORITY)
    return (index, module.module_id)
