# ADR-0012 — Empty Phase 1 Production Registry and Deferred Report Writers

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Engineer
- **Related:** [PHASE_ROADMAP.md](../PHASE_ROADMAP.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md)

## Context

The Phase 0 roadmap proposed two Phase 1 behaviors that conflict with the Phase 1 implementation brief:

1. Register seven production modules as stubs returning `SKIPPED`/`NOT_IMPLEMENTED`.
2. Implement JSON and Markdown report writers.

The Phase 1 brief instead states:

- the default production registry may legitimately contain **zero** modules;
- do not create placeholder diagnostics that imply coverage;
- do not implement final JSON/Markdown report generation in Phase 1;
- an audit with zero modules must be explicitly **INCOMPLETE**, not a success.

Both approaches are honest if implemented carefully, but registering seven stubs would create a large amount of placeholder code and make the CLI imply that seven diagnostic domains exist before any logic does. Report writers are also Phase 6 work.

## Decision

- Phase 1 ships an **empty production registry** (`build_default_registry()` returns an empty `ModuleRegistry`).
- The registry, module protocol, engine, aggregation, readiness, and policy evaluators are fully implemented and tested with **test-only modules** under `tests/support/`.
- `DoctorReport.as_dict()` exists for model serialization and schema validation only. Phase 1 writes **no** JSON, Markdown, or HTML files and exposes no `--format` flag.
- A valid zero-module audit exits `0`, reports `Audit status: INCOMPLETE`, and reports `Project release readiness: NOT EVALUATED`.
- Real modules arrive in Phases 2–5; report writers arrive in Phase 6.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Seven `NOT_IMPLEMENTED` stubs | Adds placeholder code, implies seven domains exist, and complicates readiness/CLI output for no user value |
| One fake demo module in production | Violates "no fake production diagnostics" and could mislead users |
| Ship JSON/Markdown writers now | Out of scope for Phase 1; creates output-contract work before diagnostics exist |
| Mark zero-module audit as policy failure | The brief says exit `1` is for genuine policy failures, not unimplemented diagnostics |

## Consequences

**Positive**
- The CLI is honest: no checks exist, so readiness is not evaluated.
- Phase 1 stays small and reviewable.
- The engine is exercised by real tests without shipping fake checks.
- Phase 2 can add the first real module without deleting placeholder code.

**Negative**
- The Phase 0 roadmap's Phase 1 scope is adjusted; the roadmap is updated to match.
- Users cannot see a report file until Phase 6.
- The schema is validated through model serialization rather than a written artifact until Phase 6.

## Compliance

- `src/release_doctor/modules/__init__.py` returns an empty registry.
- No `reporting/` package or CLI report-file flags exist in Phase 1.
- Tests use only `tests/support/modules.py` modules.
- `docs/PHASE_ROADMAP.md` records the adjustment.
