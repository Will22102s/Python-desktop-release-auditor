# ADR-0019 — Agensi Skill Packaging and CLI Orchestration

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Product, Lead Architect
- **Related:** [PRODUCT_SPEC.md](../PRODUCT_SPEC.md#7-commercial-positioning), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md#phase-8--testing-documentation--skillmd), [ADR-0003](ADR-0003-static-inspection-by-default.md), [ADR-0009](ADR-0009-runtime-test-separation.md), [ADR-0018](ADR-0018-reporting-configuration-and-ci-boundaries.md)

## Context

Phase 8 must ship the product as an Agensi `SKILL.md` product with bundled Python
utilities. Two questions were open:

1. Does Agensi require a single-file script, or can it bundle a `src/` package?
2. How does the skill relate to the deterministic engine and the CLI?

The product specification is explicit that the engine performs the checks and the LLM only
interprets findings. The risk is a skill that reimplements checks, invents findings, or
presents a heuristic as a confirmed defect. A second risk is packaging that duplicates the
engine or makes the CLI and the skill disagree.

## Decision

- **The CLI is the only diagnostic interface.** `SKILL.md` orchestrates `doctor` and reads
  the authoritative JSON report. It does not implement, duplicate, or override a rule.
- **Bundle the typed package.** The Agensi bundle contains `SKILL.md`, `LICENSE`, the
  `src/release_doctor/` package, the `scripts/` directory, and the documentation needed to
  operate the tool. A thin `scripts/doctor.py` launcher adds `src/` to `sys.path` and calls
  the existing CLI `main()` so the skill works from a bundle without installation.
- **Keep the installed entry point.** `pip install .` remains the primary path and provides
  the `doctor` console script. The launcher is a fallback, not a second implementation.
- **Never execute the target.** The skill and the launcher inherit ADR-0003 and ADR-0009.
  They do not launch packaged executables, installers, specs, build backends, or target
  code. Runtime smoke testing remains V1.1 and is not part of this bundle.
- **Interpret, do not invent.** The skill must quote finding IDs, severities, confidence,
  and remediation from the report. It must not add findings, upgrade `LOW`/`MEDIUM`
  evidence, or claim clean-machine validation.
- **Versioning is explicit.** `src/release_doctor/version.py` is the single source of the
  application version. The release checklist bumps it and tags the release. The report
  schema version is independent.
- **CI is the cross-platform authority.** Linux and Windows, Python 3.11–3.13, are verified
  in CI. A local Linux run is not evidence for Windows behavior.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Single-file `scripts/doctor.py` containing the engine | Duplicates the package, loses typed models, and drifts from the CLI |
| A skill that reimplements checks in prompt logic | Violates the product contract; non-deterministic and unverifiable |
| A skill that calls the engine directly instead of the CLI | Couples the marketplace surface to internal APIs and bypasses the report contract |
| Require installation before the skill can run | Fragile in a bundle sandbox; the launcher is a small, auditable fallback |
| Add runtime execution to make the skill more useful | Reverses ADR-0009 without a V1.1 decision and expands the security surface |

## Consequences

**Positive**
- One engine, one report contract, and one set of findings across the CLI and the skill.
- The bundle works with or without installation.
- The security boundary stays static-only and auditable.
- The release checklist and version policy are explicit.
- The skill can run from a standalone `SKILL.md` upload by provisioning the engine into a
  user cache directory (ADR-0024).

**Negative**
- The bundle must keep `src/` and `scripts/` in sync; the launcher adds a small maintenance
  surface.
- The Agensi layout remains a documented assumption until a real upload confirms it.
- The skill cannot answer runtime questions that only a smoke test could answer.

## Compliance

- `scripts/doctor.py` only bootstraps `src/` and calls `release_doctor.cli.app.main`.
- `SKILL.md` references `doctor audit`, the report filenames, and the exit codes; it does
  not contain rule implementations.
- `tests/integration/test_phase8_packaging.py` verifies the launcher, the skill structure,
  the release documents, and the static security invariants.
- Any change to the bundle layout or the skill's diagnostic role requires a superseding
  ADR.
