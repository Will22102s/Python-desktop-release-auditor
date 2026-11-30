# ADR-0008 — CI Exit Codes and Release Policy

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#10-cicd-integration-architecture), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md#12-policy-and-ci)

## Context

CI systems need an unambiguous process result. The original proposal suggested four exit codes (`0`–`3`) and `--fail-on high`. The risk is conflating:

- findings count;
- policy blockers;
- readiness status;
- audit completeness;
- engine failure.

A tool that returns `0` for an incomplete audit is dangerous. A tool that returns `1` for a broken config wastes CI debugging time.

## Decision

Use exactly four exit codes:

| Code | Meaning |
|---|---|
| `0` | Audit completed and configured release policy passed |
| `1` | Audit completed, release policy failed |
| `2` | Invalid input, arguments, or configuration |
| `3` | Internal diagnostic execution failure |

### Policy model
- `--fail-on <severity>` sets the minimum blocking finding severity.
- `--required-check <ID>` (repeatable) marks checks that must not fail/skip/error.
- Incomplete audits fail by default.
- `--allow-incomplete` is an explicit opt-in to pass an incomplete audit (still reported as incomplete and never `READY`).
- `readiness.status` is reported separately and is not the exit code.

### Evaluation
1. Finding with `status=FAILED` and severity ≥ `fail_on` ⇒ `FAIL`.
2. Required check not `PASSED`/`NOT_APPLICABLE` ⇒ `FAIL`.
3. `completeness.status != COMPLETE` and not `allow_incomplete` ⇒ `FAIL`.
4. Otherwise `PASS`.

Exit `3` is reserved for registry/invariant failures and unrecoverable engine errors. A single diagnostic module crashing is `ERROR`/`PARTIAL`, produces a report, and fails policy (exit `1`) by default.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| `0`/`1` only | Cannot distinguish user error from tool failure |
| Exit code = number of findings | Shell limits (0–255), unstable, meaningless |
| Exit `2` for policy failure | Conflicts with conventional usage errors |
| Exit `0` on incomplete audit | False reassurance; worst failure mode |
| Readiness directly controls exit code | Couples policy to presentation; `REVIEW_REQUIRED` may still pass a lenient policy |
| No `--allow-incomplete` | Some users need best-effort reports; explicit opt-in preserves honesty |

## Consequences

**Positive**
- CI behavior is predictable and documented.
- Incomplete audits cannot silently pass.
- Policy and readiness are independently consumable.
- A lenient policy (`--fail-on critical`) can still return `0` while the report says `REVIEW_REQUIRED`.

**Negative**
- Users must understand the difference between readiness and policy.
- Windows-target audits on Linux may fail CI by default due to skipped signature checks; users must either run on Windows or set policy explicitly.
- `--allow-incomplete` can be misused; the report still records the gap.

## Compliance

- Exit codes are computed only in `cli`.
- Reports record `policy.result` and `ci.exit_code`.
- Tests cover the full matrix, including incomplete + `--allow-incomplete`.
- No code path returns `0` when `completeness.status=FAILED`.
