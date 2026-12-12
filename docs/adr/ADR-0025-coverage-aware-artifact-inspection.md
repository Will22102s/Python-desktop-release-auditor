# ADR-0025 — Coverage-Aware Artifact Inspection with a No-Follow Boundary

- **Status:** Accepted (2026-12-11)
- **Date:** 2026-12-10 (proposed); 2026-12-11 (accepted)
- **Deciders:** Lead Architect, Product
- **Related:** [V1_1_ROADMAP.md](../phases/V1_1_ROADMAP.md), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [TEST_STRATEGY.md](../TEST_STRATEGY.md), [ADR-0003](ADR-0003-static-inspection-by-default.md), [ADR-0007](ADR-0007-host-target-capability-model.md), [ADR-0016](ADR-0016-framework-and-artifact-inspection-boundaries.md), [ADR-0017](ADR-0017-security-and-installer-inspection-boundaries.md), [ADR-0021](ADR-0021-posix-project-relative-paths.md)

> This record was accepted by the product owner on 2026-12-11 and authorizes the Phase 3
> production changes described below. Any later change to the decision must update the
> affected sections and the Phase 3 acceptance criteria first.

## Context

V1.1 Phase 0 reproduced F-01: one symlink in an otherwise healthy PySide6 artifact
(`Qt6Core_link.dll -> Qt6Core.dll`) turned every `ART-001`–`ART-008` check into
`SKIPPED`/`CAPABILITY_UNAVAILABLE` and raised a module-level `SYS-003` `ERROR`. The
same incomplete-inventory flag also skipped `SEC-004`/`SEC-005` and the Authenticode
checks (`SEC-006`–`SEC-010`) without inspecting the visible main executable.

The boundary itself is intentional and must stay:

- `scan_artifact()` walks with `os.walk(followlinks=False)`, skips symlinked files and
  directories, and marks the inventory incomplete. It never opens a link target.
- The explicit artifact root is resolved once; every reported path stays relative to
  that root.
- [SECURITY_MODEL.md](../SECURITY_MODEL.md) §4.3 requires symlinks and Windows
  junctions/reparse points to be treated as skipped, not followed.

The defect is the all-or-nothing response, not the no-follow rule. The current artifact
module returns `_artifact_error_module(...)` for `inventory.error is not None` **or**
`not inventory.complete`, so one skipped link disables checks over every visible regular
file. That is fail-closed but over-broad: it hides real findings and makes a coverage
limitation look like an engine failure.

The product still requires:

- no false reassurance: an incomplete audit cannot reach
  `READY_FOR_MANUAL_VALIDATION`;
- no false clean pass: absence-based conclusions cannot be `PASSED` while skipped
  entries could invalidate them;
- positive evidence from visible regular files remains useful;
- report schema `1.0`, existing rule IDs, statuses, severities, confidences, and skip
  reasons stay stable;
- no target execution, dependency installation, or symlink following.

## Decision

### 1. Inventory states and the security boundary

`scan_artifact()` keeps the current no-follow behavior and distinguishes three states:

| State | Meaning | Module response |
|---|---|---|
| **Fatal error** | The artifact root cannot be resolved, is not a directory, or the walk cannot produce a usable inventory | `SYS-003` `ERROR`, no partial claims |
| **Incomplete / partial** | The root is readable and visible regular files were inventoried, but at least one entry was skipped (symlink, unreadable entry, depth/count/size limit) | Evaluate visible files; absence checks become `SKIPPED`; no module-level failure solely for a skipped link |
| **Complete** | Every entry under the root was visited within the configured bounds | Existing behavior, including clean `PASSED` results |

- Symlinked files and directories, and Windows junctions/reparse points, are **never**
  opened, followed, resolved to a target, or traversed. An external target is never read
  even to decide whether it is inside the root.
- The inventory keeps `complete=False` for a partial result and exposes the skipped
  entries and a stable human-readable incomplete reason. Internal model fields may be
  added for this; no report field or schema change is authorized.
- A skipped symlink remains visible in the module `notes` (for example,
  `skipped symlinked file <relative path>`) and in the `detail` of every check whose
  absence conclusion it invalidates. It is not silently dropped and it is not converted
  into a pass.
- A deliberate symlink skip does **not** raise `SYS-003` by itself. `SYS-003` means an
  input could not be read or parsed (`ERROR`); a boundary choice is a coverage
  limitation, not an engine error. Genuine read errors, malformed PE data, and exhausted
  scan limits keep their existing `SYS-003`/`ERROR` treatment. The `PARTIAL` completeness
  and skipped checks keep the audit visible and non-ready.
- No new report field, `CheckStatus`, `SkipReason`, `CompletenessStatus`, or
  `ReadinessStatus` value is introduced in schema `1.0`.

### 2. Per-check evidence model

Every artifact check is evaluated in one of three modes:

1. **Positive evidence** — a finding is derived from a visible regular file. Emit the
   finding with the rule's existing status, severity, and confidence. This is valid on a
   partial inventory because it describes what was actually inspected.
2. **Absence conclusion (complete inventory only)** — no finding was produced and the
   inventory is complete. Emit `PASSED` with the existing passed detail.
3. **Unknown (partial inventory)** — no finding was produced and the inventory is
   incomplete. Emit `SKIPPED` with `SkipReason.CAPABILITY_UNAVAILABLE` and a detail that
   names the incomplete reason and states that absence cannot be proven. Never emit
   `PASSED`.

`NOT_APPLICABLE` remains reserved for a check that genuinely does not apply (no main
executable on a complete inventory, non-Windows target, one-file build, unsupported
packager). On a partial inventory, "the main executable was not visible" is **unknown**,
not `NOT_APPLICABLE`.

### 3. Artifact checks (`ART-001`–`ART-008`)

| Check | Partial-inventory behavior |
|---|---|
| `ART-001` | Expected executable visible → normal `PASSED`. Expected executable not visible → `SKIPPED` (absence not proven), not `FAILED`. No expected name and no visible executable → `SKIPPED`, not `FAILED`. No expected name and multiple visible executables → existing `SKIPPED`/`PROFILE_AMBIGUOUS`. |
| `ART-002` | Main executable visible and parseable → normal `PASSED`/`FAILED`/`ERROR` from PE facts. Main not visible → `SKIPPED`; `NOT_APPLICABLE` is only used on a complete inventory. |
| `ART-003` | A valid visible runtime DLL → `PASSED`. A visible invalid candidate (zero-byte, malformed, wrong name) → existing `WARNING`. No valid candidate visible and partial → `SKIPPED`; a complete inventory keeps the existing missing-DLL `WARNING`. Main not visible → `SKIPPED` on a partial inventory. |
| `ART-004` | Visible development artifact → existing `FAILED` findings. No visible finding and partial → `SKIPPED`. Complete → existing `PASSED`. |
| `ART-005` | Requires a complete inventory even for positive `INFO` findings. A skipped symlink can make a directory look empty, so partial → `SKIPPED`; no empty-directory claim is made from a partial inventory. |
| `ART-006` | Visible large file → existing `WARNING` finding. No visible finding and partial → `SKIPPED`. Complete → existing `PASSED`. |
| `ART-007` | Main executable visible and Windows host → normal `PASSED`/`WARNING`/`ERROR` (a missing version resource is a fact about that visible file). Main not visible → `SKIPPED` on a partial inventory; the existing host-capability `SKIPPED` is unchanged. |
| `ART-008` | Visible nested executable or visible nested `dist/`/`build/` → existing `WARNING`. No visible layout finding and partial → `SKIPPED`. Main not visible → `SKIPPED` on a partial inventory. |

### 4. Security checks (`SEC-001`–`SEC-011`)

| Check | Partial-inventory behavior |
|---|---|
| `SEC-001`, `SEC-002`, `SEC-003` | Visible project and artifact files are still scanned; any private key, credential file, token, or credential-shaped assignment is reported with its existing status/severity/confidence. A clean result requires both the project scan and the artifact inventory to be complete. If either is incomplete, the clean check is `SKIPPED`/`CAPABILITY_UNAVAILABLE`; it never becomes `PASSED`. |
| `SEC-004` | Visible development database → existing `FAILED`. No visible finding and partial → `SKIPPED`. Complete → existing `PASSED`. |
| `SEC-005` | Visible debug log or crash dump → existing `FAILED`. No visible finding and partial → `SKIPPED`. Complete → existing `PASSED`. |
| `SEC-006`–`SEC-010` | Run only when the main executable is positively identified and visible. On a partial inventory, the "only visible executable" fallback is not sufficient; the expected/declared name or an exact declared path must identify the main file. If it is not positively visible → `SKIPPED`/`CAPABILITY_UNAVAILABLE`. If it is visible, signature presence/absence, verifier results, timestamp, and signer facts are evaluated normally; an unsigned visible main still produces `SEC-006` `FAILED`. `SEC-007`–`SEC-010` stay `NOT_APPLICABLE` when there is no embedded signature. |
| `SEC-011` | Always `NOT_APPLICABLE`; unchanged. |

Secret values are never copied into a finding, note, detail, log, or report. A partial
inventory detail names paths and the reason, never content.

### 5. Module, completeness, readiness, and policy

- A partial inventory alone does **not** make the `artifacts` or `security` module
  `ERROR` or `SKIPPED`. Both modules evaluate visible files and return their normal
  `PASSED` status unless a genuine error occurred.
- A genuine scan/parse error or exhausted limit keeps `SYS-003`/`ERROR`. The module may
  still report positive checks collected before the limit, but the module status remains
  `ERROR`.
- At least one `SKIPPED` absence check makes `completeness.status = PARTIAL`. The engine
  already treats any skipped check or module error as `PARTIAL`.
- `readiness.status = REVIEW_REQUIRED` is mandatory for a partial inventory. The existing
  readiness algorithm treats non-`COMPLETE` completeness and every skipped required
  check as coverage gaps, so `READY_FOR_MANUAL_VALIDATION` and `PASS_WITH_WARNINGS` are
  impossible for that audit. No readiness change is needed.
- The default CI policy continues to fail on incomplete audits. `--allow-incomplete`
  keeps its existing meaning: it can suppress the completeness policy failure only when
  no blocking or required check fails; it does not turn skipped checks into passes.
- The report remains schema `1.0`. The partial state is represented by the existing
  `completeness.status = PARTIAL`, `CheckStatus.SKIPPED`, and
  `SkipReason.CAPABILITY_UNAVAILABLE` values. Check details and module notes carry the
  human-readable reason.

### 6. Symlink diagnostics and `SYS-003`

The existing symlink evidence is preserved in a different, accurate place:

- the inventory `warnings`/notes include every skipped symlinked file and directory;
- each affected check's `detail` states that the inventory is partial and why;
- `completeness.skipped_checks` lists every `SKIPPED` rule with the reason and detail;
- the report still cannot say `READY` because completeness is `PARTIAL`.

`SYS-003` is not raised solely because a benign link was skipped. It remains the
diagnostic for a root that cannot be read, a directory/file that cannot be statted or
read, malformed PE data, and an exhausted scan bound. This distinction is deliberate:
calling a boundary choice an engine error obscures what happened and was the source of
the original generic failure. If the owner prefers a dedicated visible diagnostic for a
partial inventory, that is a separate rule/schema decision and is not part of this ADR.

### 7. Framework (`QT-*`, `TK-*`) scope

Phase 3 is limited to `ART-*` and `SEC-*`. The framework module already skips
artifact-dependent Qt/Tk checks with `SKIPPED`/`CAPABILITY_UNAVAILABLE` when the
inventory is incomplete. That is conservative and satisfies the no-false-pass rule:
missing plugins/libraries/data are never claimed from a partial inventory. Positive
plugin evidence from a partial inventory is not required by Phase 3 and remains a
follow-up if the owner wants it; changing it would broaden this ADR and its test matrix.

### 8. Alternatives rejected

- **Keep the all-or-nothing abort.** Rejected: one benign link disables checks over every
  visible file and reports a generic engine error.
- **Follow symlinks that resolve inside the root.** Rejected: the boundary is
  path-based and no-follow by policy; resolving or opening a target enables
  link-race/escape behavior and contradicts [SECURITY_MODEL.md](../SECURITY_MODEL.md).
- **Follow only external links after a realpath check.** Rejected: it reads through the
  link and requires resolving a hostile target.
- **Treat partial as complete for absence checks.** Rejected: a clean pass could hide a
  missing executable, runtime DLL, plugin, secret, or development artifact.
- **Add a new `SkipReason` (`INVENTORY_PARTIAL`) or a new report field.** Rejected for
  schema `1.0`; `CAPABILITY_UNAVAILABLE` plus an explicit detail is sufficient and keeps
  wire compatibility. A future schema minor version may add one if consumers need it.
- **Add a new `SYS-*` rule for partial inventories.** Not needed for correctness; it
  would require catalog/version and report review. The skipped checks and notes already
  make the limitation visible.

## Consequences

**Positive**

- Visible positive findings survive an unrelated symlink: unsigned/wrong-architecture
  executables, secrets, development databases, debug artifacts, and invalid runtime
  DLLs are still reported.
- Absence-based claims become `SKIPPED` instead of false passes.
- The no-follow boundary and path containment are unchanged.
- The report remains schema `1.0`; no rule ID, severity, confidence, status, or skip
  reason changes.
- A partial audit is visibly `PARTIAL`/`REVIEW_REQUIRED` and still fails the default CI
  policy.

**Negative**

- More checks are `SKIPPED` on a partial inventory; users see review-required results
  instead of a misleading generic error or a false pass.
- A benign symlink no longer produces a `SYS-003` finding; its visibility moves to
  module notes, check details, and `completeness.skipped_checks`.
- `SEC-001`–`SEC-003` clean results require a complete artifact inventory; this is
  intentional because a skipped entry could conceal a secret.
- `SEC-006`–`SEC-010` cannot use the "only one visible executable" fallback on a partial
  inventory; users must provide a target/expected name for a positive signature result.
- `ART-005` cannot report empty directories from a partial inventory.
- Partial Qt/Tk positive evidence remains out of scope for Phase 3.

**Risks and mitigations**

- **False pass by accident.** A shared conclusion helper must force `SKIPPED` whenever a
  check produced no finding and `inventory.complete` is false. Tests assert the status,
  not only the finding list.
- **Link target read by a helper.** All file reads continue through inventoried relative
  paths under the resolved root; no helper resolves or opens a skipped link. Adversarial
  tests place a sentinel outside the root and assert it is never read.
- **Over-broad skips.** The classification table above is normative; a check that can
  produce positive evidence must still do so.
- **Symlink visibility lost.** Notes and check details must include the skipped entry.
  Tests assert that the skipped path appears in the report and that no `SYS-003` is
  raised solely for a benign link.

## Implementation plan after acceptance

1. `src/release_doctor/parsing/artifact.py`: keep `followlinks=False`; expose skipped
   entries and a stable incomplete reason; keep fatal errors distinct from partial
   inventories; add no report-schema field.
2. `src/release_doctor/modules/artifacts/module.py`: remove the early abort for a
   non-fatal incomplete inventory; add a per-check conclusion helper implementing the
   table in §3; preserve positive findings and existing `SYS-003` behavior for genuine
   errors/limits.
3. `src/release_doctor/modules/security/module.py`: run `SEC-004`/`SEC-005` positive
   scans on visible files; restrict `SEC-006`–`SEC-010` main selection on partial
   inventories; keep clean `SEC-001`–`SEC-003` `SKIPPED` when either scan is incomplete;
   preserve redaction.
4. Tests: at minimum the cases listed in the Phase 3 acceptance criteria — symlinked
   file, symlinked directory, external target, expected-executable symlink, visible
   secret plus symlink, signature-visible case, max-file and max-size limits, empty
   artifact, positive artifact finding, positive security finding, absence-based skips,
   clean artifact without symlinks, and adversarial proof that an external target is
   never opened.
5. Documentation after implementation: [SECURITY_MODEL.md](../SECURITY_MODEL.md),
   [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md), [ARCHITECTURE.md](../ARCHITECTURE.md),
   [TEST_STRATEGY.md](../TEST_STRATEGY.md), [LIMITATIONS.md](../LIMITATIONS.md),
   [TROUBLESHOOTING.md](../TROUBLESHOOTING.md), the Phase 3 record, and the status notes.

## Acceptance criteria for Phase 3 (normative)

- A symlinked file or directory in an otherwise healthy artifact no longer produces a
  module-level `SYS-003` solely for the symlink; the inventory is `PARTIAL` and readiness
  is `REVIEW_REQUIRED`.
- Visible positive evidence is still reported: an unsigned or wrong-architecture main
  executable, a secret in a visible file, a development database, and a debug artifact
  produce their normal findings.
- Absence-based checks do not pass on a partial inventory. At minimum, a missing expected
  executable, missing runtime DLL, missing plugin, and clean secret scan are `SKIPPED`
  (not `PASSED`) with a documented reason; the report never says `READY`.
- A symlink that points outside the artifact is still never followed; security tests
  prove no outside content is read.
- `completeness=PARTIAL`, default policy `FAIL`, and `--allow-incomplete` behavior are
  unchanged.
- Report JSON remains schema `1.0` valid; no new field or enum value is required.
- New tests cover the cases in §"Implementation plan after acceptance".
- Full suite, coverage (`>=92%`), Ruff, format, Mypy, and security invariants pass.
- Graphify refresh and query verification complete.

## Follow-up

- If the owner wants a dedicated `SYS-*` diagnostic or a new `SkipReason` for partial
  inventories, record that separately before changing schema or rule semantics.
- Extending positive-evidence evaluation to Qt/Tk artifact checks can be a later change
  once the ART/SEC behavior is verified; it is not part of Phase 3.
- No runtime execution, dependency installation, auto-fix, package-version change, or
  policy change is authorized by this ADR.
