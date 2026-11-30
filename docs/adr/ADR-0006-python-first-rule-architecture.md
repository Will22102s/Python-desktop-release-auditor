# ADR-0006 — Python-First Rule Architecture

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#6-rule-architecture), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md)

## Context

The original proposal included `rules/*.json` (common, pyinstaller, tkinter, pyside6, pyqt6, flet, windows). The intent was configuration-driven diagnostics.

Real checks involve:
- AST traversal and scope analysis;
- cross-file correlation (imports vs declared dependencies vs artifact contents);
- PE header parsing;
- capability-dependent branching;
- evidence construction and redaction;
- multi-step reasoning that is awkward or impossible to express declaratively.

A JSON rule engine capable of these checks would become a programming language with no type checking, poor testability, and a large maintenance burden.

## Decision

Implement diagnostic logic in **typed Python check functions/classes**. Use a central Python `RuleDefinition` catalog for metadata.

- Rule metadata: ID, module, category, title, default severity, allowed confidence, evidence requirements, remediation, references, applicability, capabilities, version.
- Check logic lives with its module.
- JSON may be used for **selection/overrides** in a future config file (enable/disable, severity within allowed bounds), but never for new logic.
- Rule IDs are permanent; retired rules remain in the catalog.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| All-JSON rules | Cannot express AST/PE/cross-file logic safely; becomes an untyped DSL |
| YAML rules with embedded scripts | Executes configuration; security risk |
| Hybrid JSON + `eval` expressions | Injection and untestability |
| Third-party rule engine (OPA/Rego, etc.) | Extra runtime dependency and conceptual mismatch for file/AST analysis |
| No catalog, only code | Loses consistent metadata, evidence requirements, and report generation |

## Consequences

**Positive**
- Checks are unit-testable and type-checked.
- Evidence and redaction are constructed in one place.
- No parser/interpreter for a custom rule language.
- Rule metadata still supports listing, filtering, and future config overrides.

**Negative**
- Adding a rule requires code, not a config edit.
- Non-developers cannot author rules.
- The catalog and implementation must be kept in sync (enforced by tests).

## Compliance

- `rules/definitions/*.py` contains metadata only.
- No `eval`/`exec` of rule expressions.
- Every implemented rule has a catalog entry and tests.
- Config overrides cannot invent rules or change logic.
