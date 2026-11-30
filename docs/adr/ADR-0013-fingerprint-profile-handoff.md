# ADR-0013 — Fingerprint Profile Handoff Through ModuleResult

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Engineer
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#43-module-result), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md)

## Context

Phase 0 specifies that `DiagnosticContext.profile` is produced by the fingerprint module and consumed by later modules and the report. The Phase 1 `ModuleResult` only carried checks, findings, errors, duration, notes, and a skip reason. The engine had no way to replace the empty profile with the profile discovered by `fingerprint`.

Options were:

1. Mutate `DiagnosticContext.profile` from the module.
2. Add a dedicated engine state object.
3. Add an optional `ProjectProfile` to `ModuleResult` and have the engine update the context between modules.
4. Special-case the `fingerprint` module ID in the engine.

## Decision

Add `project_profile: ProjectProfile | None = None` to `ModuleResult`.

- The fingerprint module returns its discovered profile in this field.
- After each module result, the engine replaces `current_context.profile` with `result.project_profile` when present.
- Subsequent modules receive the updated context.
- The final `DoctorReport.project` uses the updated context.
- Other modules leave the field `None`; they must not replace the profile.
- No report-schema change is required because `ProjectProfile` is internal to `ModuleResult`; the report already has a project object.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Mutating `context.profile` | Violates the read-only context contract and makes module behavior non-obvious |
| Separate mutable `EngineState` | More machinery than needed; only one module produces the profile |
| Special-case `module_id == "fingerprint"` | Couples the engine to a module name; future profile producers would need engine edits |
| Put profile in `notes`/metadata | Untyped and not validated |

## Consequences

**Positive**
- The engine stays generic: any module may publish a profile, but fingerprint is the only current producer.
- Later modules see a typed, validated profile.
- The report uses the same profile object without reparsing.

**Negative**
- `ModuleResult` has one internal field that is not serialized.
- A misbehaving module could overwrite the profile; this is prevented by convention and tests.
- Profile handoff must remain ordered: fingerprint must run before its dependents. The registry already enforces `requires=("fingerprint",)`.

## Compliance

- `AuditEngine.run` updates the current context after each result.
- `DependencyModule.requires = ("fingerprint",)`.
- Tests cover fingerprint-first ordering and report profile population.
- No module other than `FingerprintModule` sets `project_profile`.
