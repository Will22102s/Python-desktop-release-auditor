"""Rule metadata catalog.

Diagnostic logic lives in modules; this catalog holds identity and defaults so
reports, CLI listings, and tests cannot drift.
"""

from __future__ import annotations

from dataclasses import dataclass

from release_doctor.domain.enums import Category, Confidence, Severity
from release_doctor.domain.errors import RegistryError
from release_doctor.domain.ids import validate_module_id, validate_rule_id

RULE_CATALOG_VERSION = "2026.12.3"


@dataclass(frozen=True, slots=True)
class RuleDefinition:
    rule_id: str
    module_id: str
    category: Category
    title: str
    description: str
    default_severity: Severity
    default_confidence: Confidence
    remediation: str
    references: tuple[str, ...] = ()
    applies_to: tuple[str, ...] = ("*",)
    required_capabilities: tuple[str, ...] = ()
    optional: bool = False

    def __post_init__(self) -> None:
        validate_rule_id(self.rule_id)
        validate_module_id(self.module_id)
        if not self.title.strip():
            raise ValueError("rule title must not be empty")
        if not self.description.strip():
            raise ValueError("rule description must not be empty")


class RuleCatalog:
    """Ordered, duplicate-safe rule metadata registry."""

    def __init__(self, *, version: str = RULE_CATALOG_VERSION) -> None:
        self._version = version
        self._rules: dict[str, RuleDefinition] = {}

    @property
    def version(self) -> str:
        return self._version

    def register(self, rule: RuleDefinition) -> None:
        if rule.rule_id in self._rules:
            raise RegistryError(f"duplicate rule id: {rule.rule_id}")
        self._rules[rule.rule_id] = rule

    def get(self, rule_id: str) -> RuleDefinition:
        try:
            return self._rules[rule_id]
        except KeyError as exc:
            raise KeyError(f"unknown rule id: {rule_id}") from exc

    def list_rules(self) -> tuple[RuleDefinition, ...]:
        return tuple(sorted(self._rules.values(), key=lambda rule: rule.rule_id))

    def __len__(self) -> int:
        return len(self._rules)

    def __contains__(self, rule_id: object) -> bool:
        return rule_id in self._rules
