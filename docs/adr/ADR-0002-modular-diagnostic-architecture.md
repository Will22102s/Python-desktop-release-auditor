# ADR-0002 — Modular Diagnostic Architecture

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#4-diagnostic-module-interface-contract)

## Context

The product needs eight diagnostic domains (fingerprint, dependencies, resources, framework, artifacts, installer, security, runtime). The original proposal used one script per domain under `scripts/`.

Requirements:
- consistent result aggregation;
- deterministic execution order;
- error isolation;
- testability per domain;
- future packaging as an Agensi skill;
- no dynamic plugin discovery that could load untrusted code.

## Decision

Use an **in-process, explicitly registered module architecture**:

- Every static diagnostic domain implements a `DiagnosticModule` protocol.
- Modules are registered in code, not discovered from the filesystem or entry points.
- The engine executes modules in deterministic topological order with fixed tie-breaking.
- Modules return `ModuleResult` containing checks, findings, errors, and duration.
- One module failure becomes `ERROR`; the audit continues.
- Shared parsing and I/O live in `parsing/` and `io/`, not in modules.
- Runtime smoke testing is a separate command and is not registered in the static engine.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Single monolithic `doctor.py` | Untestable, merge conflicts, no isolation |
| One standalone script per module invoked as subprocesses | IPC/schema overhead, harder determinism, slower, more failure modes |
| Dynamic plugin discovery via entry points | Loads third-party code; violates static/security model; unnecessary for V1 |
| JSON-defined pipeline | Logic still needs Python; adds an untyped layer |
| Third-party plugin framework | Over-engineering; no V1 use case |

## Consequences

**Positive**
- Each domain is independently testable.
- Deterministic ordering and aggregation are centralized.
- A module crash cannot take down the audit.
- The same engine can be driven by the CLI or a future SKILL.md wrapper.

**Negative**
- Requires disciplined interface evolution.
- Modules cannot share private helpers directly; shared code must be promoted to `parsing/`/`io/`.
- Registration is manual; adding a module requires a code change (intentional).

## Compliance

- `engine/registry.py` is the only registration point.
- No `importlib`-based module discovery.
- Module dependency cycles fail at startup with `SYS-001`.
- Runtime code is not imported by the static audit path.
