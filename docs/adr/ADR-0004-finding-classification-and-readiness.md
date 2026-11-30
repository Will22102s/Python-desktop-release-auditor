# ADR-0004 — Finding Classification and Readiness

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md#8-readiness-calculation), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md#8-finding-object)

## Context

Release QA tools fail in two ways:

1. **False alarms** — heuristics reported as confirmed defects, eroding trust.
2. **False reassurance** — an incomplete audit reported as "ready", causing a bad release.

A single severity scale cannot express both impact and evidence strength. A binary pass/fail cannot express "we did not check" versus "we checked and it passed".

## Decision

Use three orthogonal dimensions plus a four-state readiness model.

### Dimensions
- **Severity** (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO`) — impact if true.
- **Confidence** (`HIGH`, `MEDIUM`, `LOW`) — evidence strength.
- **Status** (`PASSED`, `FAILED`, `WARNING`, `SKIPPED`, `ERROR`, `NOT_APPLICABLE`) — what happened to the check.

Findings use a restricted status set (`FAILED`, `WARNING`, `ERROR`, `INFO`); `PASSED`/`SKIPPED`/`NOT_APPLICABLE` are check states.

### Readiness states
- `BLOCKED` — confirmed `CRITICAL` + `HIGH` confidence failure.
- `REVIEW_REQUIRED` — high-impact findings needing review, or **any coverage gap**.
- `PASS_WITH_WARNINGS` — complete audit, only medium/low warnings.
- `READY_FOR_MANUAL_VALIDATION` — complete audit, no findings above `INFO`; still requires manual/clean-machine validation.

### Normative rules
- Coverage gaps (skipped required checks, errored modules, ambiguity, unknown packager, empty audit) floor readiness at `REVIEW_REQUIRED`.
- A heuristic (`WARNING`) never becomes `FAILED` without new deterministic evidence.
- `READY` is impossible when `completeness.status != COMPLETE`.
- Severity is never inflated for emphasis.

The full algorithm is in [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md#83-algorithm-normative).

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Single severity score | Cannot distinguish confirmed vs heuristic; encourages false precision |
| Numeric risk score (0–100) | Implies objectivity the tool does not have; hard to test |
| Binary pass/fail | No way to represent incomplete coverage |
| Green/yellow/red only | Too coarse; hides "not checked" |
| AI-determined readiness | Non-deterministic; violates the deterministic core principle |

## Consequences

**Positive**
- Incomplete audits cannot masquerade as successful.
- Users can see whether a finding is a fact or a hypothesis.
- Readiness is deterministic and unit-testable.
- CI policy can be independent of readiness.

**Negative**
- More fields and more explanation in reports.
- Some users will find `REVIEW_REQUIRED` conservative; this is intentional.
- A Windows target audited on Linux will often be `REVIEW_REQUIRED` because signature checks are skipped.

## Compliance

- Readiness is computed only by `engine/readiness.py`.
- Reports never contain a generic `PASS` readiness value.
- Tests cover every readiness transition and coverage-gap case.
