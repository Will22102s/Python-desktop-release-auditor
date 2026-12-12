# ADR-0026 — Target Coverage Gaps and Unknown-Target Policy

- **Status:** Accepted
- **Date:** 2026-12-11
- **Deciders:** Project owner
- **Related:** [ADR-0007](ADR-0007-host-target-capability-model.md),
  [ADR-0008](ADR-0008-ci-exit-codes-and-policy.md),
  [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md),
  [SECURITY_MODEL.md](../SECURITY_MODEL.md),
  [REPORT_SCHEMA.md](../REPORT_SCHEMA.md)

## Context

The V1.1 Phase 0 evidence recorded two connected defects:

- **F-07.** On a healthy Windows-first PySide6 fixture, `--target linux-x64` makes every
  Windows-first artifact/framework check `NOT_APPLICABLE`, the audit becomes `COMPLETE`,
  readiness becomes `READY_FOR_MANUAL_VALIDATION`, the default policy passes, and the CLI
  exits `0`. The report implies that a target outside the validated release coverage has
  been validated.
- **F-08.** With no target, the report is `REVIEW_REQUIRED` because of `PROJ-009` and the
  `target` ambiguity, but completeness stays `COMPLETE`, the default policy passes, and the
  CLI exits `0`. CI can succeed while the report says review is required.

[ADR-0007](ADR-0007-host-target-capability-model.md) established the host/target
capability model and stated that a rule-level target mismatch is `NOT_APPLICABLE`, not a
coverage gap. The readiness algorithm in [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md) §8.3
implements that rule-level behavior. Neither document distinguishes a single inapplicable
rule from a target whose entire validated coverage is absent.

V1/V1.1 artifact, framework, and signature coverage is Windows-first. Source, dependency,
resource, and secret inspection still work for other targets, but the release-readiness
claim does not.

## Decision

**Validated release coverage is the set of Windows targets.** A target whose operating
system is outside that set — or a target that cannot be identified at all — is an
**audit-level target-coverage gap**, not a clean audit.

1. **Known non-Windows target (explicit or inferred).** When the effective target OS is
   Linux or macOS:
   - the audit completeness is `PARTIAL`;
   - readiness is `REVIEW_REQUIRED` with a visible `readiness.coverage_gaps` entry;
   - the default release policy fails and the CLI exits `1`;
   - `--allow-incomplete` may let the policy pass, but readiness is never
     `READY_FOR_MANUAL_VALIDATION`;
   - `PROJ-012` (`HIGH` / `WARNING` / confidence `HIGH`) reports that the target is
     outside validated release coverage.
2. **Unknown target.** When no target was supplied and none could be inferred:
   - the audit completeness is `PARTIAL`;
   - readiness remains `REVIEW_REQUIRED` with an explicit coverage-gap reason;
   - the default release policy fails and the CLI exits `1`;
   - `--allow-incomplete` may let the policy pass, but readiness is never
     `READY_FOR_MANUAL_VALIDATION`;
   - `PROJ-009` (`MEDIUM` / `WARNING`) remains the visible finding; no `PROJ-012` is
     emitted because no known OS was selected.
3. **Windows target.** Behavior is unchanged: a complete Windows audit with no
   review-level findings may remain `READY_FOR_MANUAL_VALIDATION`, policy `PASS`, exit `0`.
4. **Rule-level target mismatch is unchanged.** A rule or module whose applicability does
   not include the selected target is still `NOT_APPLICABLE`. This ADR changes only the
   audit-level interpretation: when the selected target has no validated coverage, the
   aggregate audit cannot be treated as clean.
5. **No argument rejection.** `--target linux-x64` and `--target macos-arm64` remain valid.
   The engine still performs cross-platform source, dependency, resource, and secret
   inspection; the result is source-level evidence, not release validation.
6. **Stable contracts.** Report schema `1.0`, package/CLI version, exit-code meanings,
   `--allow-incomplete` semantics, existing rule IDs/severities/confidences, and the
   default `fail_on` value do not change. `PROJ-012` is the only new rule; the rule catalog
   becomes `2026.12.5`. `readiness.coverage_gaps` already accepts arbitrary strings, so the
   wire format is unchanged.
7. **Policy mechanism.** The default policy already fails an incomplete audit unless
   `--allow-incomplete` is set. This ADR uses that existing mechanism instead of adding a
   target-specific policy switch.

### Normative case table

| Effective target | Completeness | Readiness | Default policy / exit | `--allow-incomplete` policy |
|---|---|---|---|---|
| Windows, complete audit | `COMPLETE` | by findings (unchanged) | by findings | unchanged |
| Windows, skipped required checks | `PARTIAL` | `REVIEW_REQUIRED` (unchanged) | FAIL / 1 | PASS unless findings fail |
| Linux/macOS, explicit or inferred | `PARTIAL` | `REVIEW_REQUIRED` + `PROJ-012` | FAIL / 1 | PASS unless findings fail |
| Unknown | `PARTIAL` | `REVIEW_REQUIRED` + `PROJ-009` | FAIL / 1 | PASS unless findings fail |

`--allow-incomplete` never raises readiness; it only relaxes the completeness reason in
the policy result, exactly as before.

## Consequences

- **CI-visible breaking change.** Existing target-less or non-Windows audits now exit `1`
  by default even with no failing finding. Release gates must pass `--target windows-x64`
  (or intentionally use `--allow-incomplete` for source-level checks).
- A non-Windows audit no longer claims release validation; it remains useful for source and
  security evidence.
- The ADR-0007 rule-level `NOT_APPLICABLE` rule stays in force. This ADR amends only the
  audit-level claim that a target mismatch can never be a coverage gap.
- The report exposes the reason through `readiness.coverage_gaps` and, for known
  non-Windows targets, `PROJ-012`; Markdown and HTML render the same model.
- The rule catalog version moves to `2026.12.5`; report schema remains `1.0`.

## Alternatives considered

- **Readiness gap only, policy unchanged** (the question's option 2). It would still allow
  CI to pass an audit that cannot validate the target, leaving F-08 partly open.
- **Reject non-Windows or missing targets at argument parsing.** This would discard valid
  cross-platform source/security inspection and break target-less usage; rejected.
- **Document current behavior only** (option 4). It would leave both false-reassurance
  paths in place; rejected.
- **Change the default `fail_on` severity.** That would alter unrelated policy semantics;
  rejected in favor of the existing incomplete-audit rule.

## Implementation notes

- `platform/targets.py` owns the validated-coverage set and the coverage-gap reason.
- `engine/runner.py` marks completeness `PARTIAL` and passes the reason to
  `engine/readiness.py`; `engine/policy.py` is unchanged.
- `modules/fingerprint/module.py` emits `PROJ-012` for explicit or inferred non-Windows
  targets.
- No target code, installer, or artifact is executed; the static-only boundary is
  unchanged.
