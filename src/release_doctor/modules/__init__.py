"""Production diagnostic module registration.

Phase 2 registers project fingerprinting and dependency inspection. Later
phases add resource, framework, artifact, installer, and security modules.
"""

from release_doctor.engine.registry import ModuleRegistry
from release_doctor.modules.dependencies import DependencyModule
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog


def build_default_registry(catalog: RuleCatalog | None = None) -> ModuleRegistry:
    """Return the production registry for the current build."""
    rules = catalog if catalog is not None else build_default_catalog()
    registry = ModuleRegistry()
    registry.register(FingerprintModule(rules))
    registry.register(DependencyModule(rules))
    return registry
