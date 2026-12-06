"""``doctor rules`` implementation for engine rule metadata."""

from __future__ import annotations

import argparse

from release_doctor.domain.errors import InputError
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog


def run_rules(args: argparse.Namespace) -> int:
    catalog = build_default_catalog()
    if args.rules_command == "list":
        return _list_rules(catalog)
    if args.rules_command == "show":
        return _show_rule(catalog, args.rule_id)
    raise InputError("rules requires a subcommand: list or show")


def _list_rules(catalog: RuleCatalog) -> int:
    print("RULE ID   SEVERITY  MODULE    TITLE")
    print("--------  --------  --------  ----------------------------------------")
    for rule in catalog.list_rules():
        print(
            f"{rule.rule_id:<8}  {rule.default_severity.value:<8}  "
            f"{rule.module_id:<8}  {rule.title}"
        )
    print()
    print(f"Rule catalog version: {catalog.version}")
    return 0


def _show_rule(catalog: RuleCatalog, rule_id: str) -> int:
    try:
        rule = catalog.get(rule_id)
    except KeyError as exc:
        raise InputError(f"unknown rule id: {rule_id}") from exc
    print(f"Rule: {rule.rule_id}")
    print(f"Module: {rule.module_id}")
    print(f"Category: {rule.category.value}")
    print(f"Title: {rule.title}")
    print(f"Default severity: {rule.default_severity.value}")
    print(f"Default confidence: {rule.default_confidence.value}")
    print(f"Description: {rule.description}")
    print(f"Recommendation: {rule.remediation}")
    print(f"Applies to: {', '.join(rule.applies_to)}")
    if rule.required_capabilities:
        print(f"Required capabilities: {', '.join(rule.required_capabilities)}")
    return 0
