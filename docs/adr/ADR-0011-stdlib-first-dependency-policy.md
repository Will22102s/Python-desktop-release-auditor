# ADR-0011 — Stdlib-First Dependency Policy

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#7-dependency-boundaries), [PRODUCT_SPEC.md](../PRODUCT_SPEC.md#8-product-limitations-must-be-stated-in-reports)

## Context

A diagnostic tool is distributed to developers and bundled into an Agensi skill. Every runtime dependency adds:
- install friction;
- supply-chain risk;
- version conflicts with the audited project's environment (if not isolated);
- maintenance burden;
- a larger attack surface for a tool that inspects untrusted input.

The original proposal suggested "the exact dependency set should remain small" and standard-library-first.

## Decision

**V1 runtime dependencies: none.** Use only the Python standard library.

- TOML: `tomllib` (3.11+).
- INI: `configparser`.
- Python/spec parsing: `ast`.
- CLI: `argparse`.
- Paths: `pathlib`, `os`.
- Hashing: `hashlib`.
- PE headers: a small `struct`-based parser.
- HTML: escaped string templates (no Jinja2).
- HTTP: none.

Development-only dependencies: `pytest`, `pytest-cov`, `jsonschema`, `ruff`, `mypy`.

### Adding a dependency
A new runtime dependency requires:
1. a superseding/companion ADR with the reason and fallback;
2. a security and license review;
3. confirmation that the standard library cannot reasonably do the job;
4. an optional-extra design if the feature is not core.

Optional extras are allowed only when the core audit works without them.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| `pefile` | Useful, but header-level architecture/subsystem parsing is small and stdlib-only; avoid a runtime dep for V1 |
| `click`/`typer` | `argparse` is sufficient; fewer deps |
| `rich` | Nice output, not required; ANSI can be optional |
| `pydantic` | Dataclasses + explicit validation are enough; avoids a large dependency |
| `jinja2` | HTML can be generated with escaped templates; no need for a template engine |
| `tomli` | Not needed on 3.11+ |
| `pyinstaller` as a library | Executes analysis/hooks and adds a heavy dependency; the tool inspects artifacts, it does not build them |

## Consequences

**Positive**
- Install is trivial and works offline.
- No dependency conflicts with the audited project.
- Smaller supply-chain and security surface.
- Predictable behavior across environments.
- Easier Agensi bundling.

**Negative**
- More custom parsing code (PE, Inno Setup, requirements).
- Less rich CLI formatting unless implemented.
- Some edge cases (complex PE version resources, exotic TOML) may be deferred.
- Optional integrations may need extras later.

## Compliance

- `pyproject.toml` has `dependencies = []` in V1.
- No import of a third-party package in `src/release_doctor/` (enforced by a test/CI check).
- Any exception is documented in an ADR and listed in the report's limitations.
