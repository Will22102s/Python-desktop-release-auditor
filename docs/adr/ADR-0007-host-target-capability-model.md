# ADR-0007 — Host/Target Capability Model

- **Status:** Accepted; amended by
  [ADR-0026](ADR-0026-target-coverage-gaps-and-unknown-target-policy.md)
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#11-platform-capability-model), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md#9-platform-capability-handling)

> **Amendment (ADR-0026, 2026-12-11).** The rule-level statement below is unchanged: an
> individual check whose applicability excludes the selected target is `NOT_APPLICABLE`, not
> a coverage gap. ADR-0026 adds an **audit-level** interpretation: when the selected target
> has no validated release coverage at all (unknown, Linux, or macOS in V1/V1.1), the audit
> is a target-coverage gap with `PARTIAL` completeness and at most `REVIEW_REQUIRED`
> readiness. This does not change per-rule applicability.

## Context

The tool is Windows-first but must run on Linux and macOS. A Linux host can inspect a Windows release, but it cannot fully verify Authenticode chains, timestamping, or live Windows behavior.

The original proposal warned that a Linux host must not report Windows-specific checks as successful. That requires an explicit model, not ad-hoc `if sys.platform` branches.

## Decision

Separate four concepts:

1. **Host OS/architecture** — where the audit runs.
2. **Target OS/architecture** — what the release is for.
3. **Host capabilities** — detected OS features/tools.
4. **Check requirements** — capabilities and target applicability declared per rule.

Rules:
- Each rule declares `required_capabilities` and `applies_to`.
- Missing capability ⇒ `SKIPPED` with `CAPABILITY_UNAVAILABLE`, never `PASSED`.
- Target mismatch ⇒ `NOT_APPLICABLE` (not a coverage gap).
- Skipped required checks create a coverage gap ⇒ readiness ≤ `REVIEW_REQUIRED`.
- Built-in PE parsing (`PE_PARSER`) works on any host for header-level facts.
- Authenticode verification requires `SIGNTOOL` or `WINVERIFYTRUST` (Windows).
- MSI/archive deep inspection may require `MSITOOLS`/`SEVENZIP`.

Initial capability vocabulary is defined in [ARCHITECTURE.md](../ARCHITECTURE.md#11-platform-capability-model).

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Assume host == target | Wrong and dangerous for cross-platform inspection |
| Run everything and catch errors | Produces unreliable results and false passes |
| Shell out to PowerShell/WMI for all Windows checks | Not portable, hard to secure, unnecessary for PE header facts |
| Declare Windows checks "not supported" on Linux and skip silently | Hides coverage gaps |
| Require Windows for all audits | Blocks Linux/macOS developers and CI |

## Consequences

**Positive**
- Honest coverage reporting.
- Deterministic behavior across hosts.
- Clear path to macOS/Linux targets later.
- Prevents false `READY` on non-Windows hosts for Windows releases.

**Negative**
- Windows-target audits on Linux are often `REVIEW_REQUIRED`.
- More metadata per rule.
- Capability detection must be tested on each OS.

## Compliance

- `platform/capabilities.py` is the only detector.
- No module calls `sys.platform` directly for rule decisions.
- Reports record host capabilities and all skips.
- Tests assert skipped ≠ passed and readiness reflects gaps.
