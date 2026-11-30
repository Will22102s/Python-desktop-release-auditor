"""Registry contract tests."""

from __future__ import annotations

import pytest
from tests.support.modules import PassingModule, RecordingModule

from release_doctor.domain.errors import RegistryError
from release_doctor.engine.registry import ModuleRegistry


def test_register_and_get_module() -> None:
    registry = ModuleRegistry()
    module = PassingModule()
    registry.register(module)
    assert registry.get("test_passing") is module
    assert "test_passing" in registry
    assert len(registry) == 1
    assert registry.module_ids() == ("test_passing",)


def test_duplicate_registration_is_rejected() -> None:
    registry = ModuleRegistry()
    registry.register(PassingModule())
    with pytest.raises(RegistryError, match="duplicate"):
        registry.register(PassingModule())


def test_unknown_module_retrieval_is_rejected() -> None:
    registry = ModuleRegistry()
    with pytest.raises(RegistryError, match="unknown"):
        registry.get("missing")


def test_invalid_module_object_is_rejected() -> None:
    registry = ModuleRegistry()
    with pytest.raises(RegistryError, match="protocol"):
        registry.register(object())  # type: ignore[arg-type]


def test_invalid_module_id_is_rejected() -> None:
    class BadIdModule(PassingModule):
        module_id = "Bad-ID"

    registry = ModuleRegistry()
    with pytest.raises(RegistryError, match="module id"):
        registry.register(BadIdModule())


def test_dependency_order_is_deterministic() -> None:
    registry = ModuleRegistry()
    beta = RecordingModule("test_beta", "Beta", requires=("test_alpha",))
    alpha = RecordingModule("test_alpha", "Alpha")
    registry.register(beta)
    registry.register(alpha)
    assert [module.module_id for module in registry.ordered_modules()] == [
        "test_alpha",
        "test_beta",
    ]


def test_priority_order_for_known_modules() -> None:
    registry = ModuleRegistry()
    security = RecordingModule("security", "Security")
    fingerprint = RecordingModule("fingerprint", "Fingerprint")
    registry.register(security)
    registry.register(fingerprint)
    assert [module.module_id for module in registry.ordered_modules()] == [
        "fingerprint",
        "security",
    ]


def test_unknown_dependency_is_rejected() -> None:
    registry = ModuleRegistry()
    registry.register(RecordingModule("test_a", "A", requires=("missing",)))
    with pytest.raises(RegistryError, match="unknown module"):
        registry.ordered_modules()


def test_dependency_cycle_is_rejected() -> None:
    registry = ModuleRegistry()
    registry.register(RecordingModule("test_a", "A", requires=("test_b",)))
    registry.register(RecordingModule("test_b", "B", requires=("test_a",)))
    with pytest.raises(RegistryError, match="cycle"):
        registry.ordered_modules()


def test_listing_is_sorted() -> None:
    registry = ModuleRegistry()
    registry.register(RecordingModule("test_z", "Z"))
    registry.register(RecordingModule("test_a", "A"))
    assert [module.module_id for module in registry.list_modules()] == [
        "test_a",
        "test_z",
    ]
