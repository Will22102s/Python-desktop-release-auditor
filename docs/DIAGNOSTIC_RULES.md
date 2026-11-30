# Diagnostic Rules — Python Desktop Release Doctor

- **Status:** Phase 0 baseline (authoritative for finding semantics)
- **Version:** 0.1
- **Date:** 2026-11-30
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [SECURITY_MODEL.md](SECURITY_MODEL.md)

> This document is the authoritative source for **severity, confidence, status, rule identifiers, evidence requirements, and readiness calculation**.
> The wire format is defined in [REPORT_SCHEMA.md](REPORT_SCHEMA.md). If the two disagree, the schema wins for field names and this document wins for meaning.

---

## 1. Severity

Severity describes **impact if the finding is real**.

| Value | Meaning | Typical consequence |
|---|---|---|
| `CRITICAL` | Confirmed serious release or security problem | Data loss, credential exposure, application cannot start, signature invalid |
| `HIGH` | Strong evidence of a problem likely to cause release failure | Missing required runtime component, missing bundled resource, unsigned Windows release |
| `MEDIUM` | Potential reliability, compatibility, or upgrade problem | Path assumptions, plugin uncertainty, dev dependency leakage |
| `LOW` | Recommended improvement | Missing version metadata, unnecessary files, weak hygiene |
| `INFO` | Informational observation | Detection result, manifest detail, unsupported-but-expected configuration |

Severity is **not** a probability. A `HIGH` finding with `LOW` confidence is still high impact, but uncertain. Readiness uses both dimensions.

### Severity inflation is forbidden
A finding must not be raised to `CRITICAL` merely because the category sounds serious. A missing Qt plugin is `HIGH` only when the artifact was inspected and the plugin is required and absent. Otherwise it is at most a `WARNING` with `MEDIUM`/`LOW` confidence.

---

## 2. Confidence

Confidence describes **how strongly the available evidence supports the finding**.

| Value | Meaning | Evidence standard |
|---|---|---|
| `HIGH` | Direct, deterministic evidence | A file required at a known path is absent; a parsed configuration explicitly contradicts a requirement; a signature verification API returned invalid |
| `MEDIUM` | Strong inference with incomplete context | An import is used but not declared; a resource is referenced but not found in a parsed packaging list; a plugin is likely required |
| `LOW` | Heuristic observation requiring human verification | A string looks like a path; a dynamic import pattern exists; an entropy-based secret candidate |

Rules:
- A heuristic observation must never be reported as a confirmed defect.
- `confidence=HIGH` requires evidence that does not depend on guessing intent.
- When context is incomplete (no artifact provided, framework ambiguous), confidence must be lowered or the check must be `SKIPPED`.

### Evidence requirements by finding class

| Class | Status | Minimum evidence | Example |
|---|---|---|---|
| Confirmed defect | `FAILED` | Direct deterministic fact + affected location | Literal `assets/logo.png` referenced and file absent |
| Probable defect | `FAILED` | Deterministic fact, but intent/context inferred | Import used in source, absent from all declared dependencies |
| Heuristic warning | `WARNING` | Pattern match only | `importlib.import_module(name)` with non-literal name |
| Informational | `PASSED`/`INFO` | Observation, no violation claimed | Detected `pysidedeploy.spec`; deep checks unsupported |
| Unverifiable | `NOT_APPLICABLE` | Capability or API unavailable | SmartScreen reputation cannot be calculated locally |

A finding with `status=FAILED` and `confidence=LOW` is allowed only for rules explicitly designed that way (for example, a high-impact secret heuristic), and must carry a `WARNING`-style remediation ("verify manually"). Default to `WARNING` instead.

---

## 3. Diagnostic status

Status describes **what happened to the check**, not how bad the problem is.

| Value | Meaning | Is it a coverage gap? |
|---|---|---|
| `PASSED` | Check executed; no violation found | No |
| `FAILED` | Check executed; evidence of a violation exists | No (it is a finding) |
| `WARNING` | Check executed; concern or heuristic evidence, not a confirmed defect | No |
| `SKIPPED` | Check did not run because a prerequisite was unavailable | **Yes**, unless the rule is optional |
| `ERROR` | Check could not complete because input was malformed/unreadable or the check itself failed | **Yes** |
| `NOT_APPLICABLE` | Check does not apply to this project/target by design | No |

### Failed vs error — the critical distinction

- `FAILED` means **the check ran and found a problem**. Example: the expected `qwindows.dll` is absent from the inspected artifact.
- `ERROR` means **the check did not produce a trustworthy answer**. Example: `pyproject.toml` is malformed, the file is unreadable, or the parser raised an exception.

An `ERROR` must never be rendered as a failure of the application, and a `FAILED` must never be hidden as an operational error. Both affect readiness differently: `FAILED` can block; `ERROR` creates a coverage gap that prevents `READY`.

### Skip reasons (closed vocabulary)

| Reason | Meaning |
|---|---|
| `CAPABILITY_UNAVAILABLE` | Host lacks a required OS feature or tool |
| `INPUT_NOT_PROVIDED` | Optional input (artifact, installer) was not supplied |
| `TARGET_MISMATCH` | Rule does not apply to the selected target |
| `UNSUPPORTED_PACKAGER` | Packager detected but deep diagnostics are not implemented |
| `DISABLED_BY_CONFIG` | Explicitly disabled by configuration |
| `PROFILE_AMBIGUOUS` | Framework/packager could not be determined reliably |
| `NOT_IMPLEMENTED` | Rule/module exists but its diagnostic logic is not implemented in this build |

`SKIPPED` checks always carry a `skip_reason` and a human-readable `detail`. They are listed in `completeness.skipped_checks`.

### Finding statuses
Findings use a restricted set: `FAILED`, `WARNING`, `ERROR`, `INFO`.
- `FAILED` — evidence of a violation.
- `WARNING` — concern or heuristic, not a confirmed defect.
- `ERROR` — operational failure represented as a finding.
- `INFO` — informational observation; never affects readiness or policy.

`PASSED`, `SKIPPED`, and `NOT_APPLICABLE` are **check-only** states and must not appear as finding statuses.

---

## 4. Rule identifiers

Format: `<PREFIX>-<three digits>`.

| Prefix | Domain | Module |
|---|---|---|
| `PROJ` | Project fingerprinting and metadata | `fingerprint` |
| `DEP` | Dependency metadata and imports | `dependencies` |
| `RES` | Resources and path assumptions | `resources` |
| `QT` | PySide6/PyQt6 shared Qt checks | `framework` |
| `TK` | Tkinter checks | `framework` |
| `FLET` | Flet checks | `framework` |
| `ART` | Release artifact checks | `artifacts` |
| `INST` | Installer/upgrade checks | `installer` |
| `SEC` | Security and distribution checks | `security` |
| `RUN` | Runtime smoke test (V1.1) | `runtime` |
| `SYS` | Engine/system diagnostics | engine |

Rules:
- IDs are permanent. Never reuse or renumber a retired rule.
- New rules take the next free number in their prefix.
- Rule metadata lives in `rules/definitions/` as Python (see [ADR-0006](adr/ADR-0006-python-first-rule-architecture.md)).
- Every `CheckResult.check_id` references a catalog rule.
- Every `Finding.rule_id` references the same rule.

### Categories

`project`, `dependencies`, `resources`, `framework`, `artifact`, `installer`, `security`, `distribution`, `engine`, `runtime`.

Category is used for grouping in reports. It is not a severity signal.

---

## 5. Rule catalog (V1 target)

This is the planned V1 catalog. Phase 2 implements the `PROJ` and `DEP` rules; later phases implement the remaining rows. Implementation phases are noted.

Legend: **P2** fingerprint/dependencies, **P3** resources/static analysis, **P4** framework/artifacts, **P5** security/installer, **P7** runtime (V1.1).

### 5.1 Project fingerprinting (`PROJ`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `PROJ-001` | No recognized project metadata found | `MEDIUM` | `HIGH` | P2 |
| `PROJ-002` | Project metadata contains contradictory or incomplete fields | `MEDIUM` | `HIGH` | P2 |
| `PROJ-003` | Python requirement is missing | `LOW` | `HIGH` | P2 |
| `PROJ-004` | Python requirement is incompatible with detected code/target | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-005` | Multiple dependency managers detected | `LOW` | `HIGH` | P2 |
| `PROJ-006` | Multiple desktop frameworks detected | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-007` | No entry point could be identified | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-008` | No desktop packager detected | `HIGH` | `MEDIUM` | P2 |
| `PROJ-009` | Target platform could not be determined | `MEDIUM` | `HIGH` | P2 |
| `PROJ-010` | Custom build backend declared | `INFO` | `HIGH` | P2 |
| `PROJ-011` | Virtual environment found inside project tree | `INFO` | `HIGH` | P2 |

### 5.2 Dependency inspection (`DEP`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `DEP-001` | Imported module is not declared as a dependency | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-002` | Declared dependency is never imported | `INFO` | `MEDIUM` | P2 |
| `DEP-003` | Dynamic import detected | `LOW` | `MEDIUM` | P2 |
| `DEP-004` | Possible hidden import for PyInstaller | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-005` | Platform-specific import lacks an environment marker | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-006` | Development dependency included in production packaging configuration | `HIGH` | `MEDIUM` | P2 |
| `DEP-007` | Production dependency is unpinned | `LOW` | `HIGH` | P2 |
| `DEP-008` | Dependency metadata files disagree | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-009` | Native extension dependency requires platform-specific handling | `INFO` | `HIGH` | P2 |

### 5.3 Resource and path inspection (`RES`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `RES-001` | Referenced resource file is missing | `HIGH` | `HIGH` | P3 |
| `RES-002` | Resource path depends on the current working directory | `MEDIUM` | `MEDIUM` | P3 |
| `RES-003` | Resource is not included in PyInstaller data configuration | `HIGH` | `MEDIUM` | P3 |
| `RES-004` | One-file build writes to a temporary extracted resource | `MEDIUM` | `MEDIUM` | P3 |
| `RES-005` | External configuration file path is not robust after installation | `MEDIUM` | `MEDIUM` | P3 |
| `RES-006` | Absolute development path found in source or configuration | `MEDIUM` | `HIGH` | P3 |
| `RES-007` | Resource reference is dynamically constructed | `LOW` | `LOW` | P3 |

### 5.4 Framework inspection (`QT`, `TK`, `FLET`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `QT-001` | Required Qt platform plugin is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `QT-002` | Required Qt core library is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `QT-003` | Required Qt image-format plugin is missing | `MEDIUM` | `MEDIUM` | P4 |
| `QT-004` | Qt plugin path is inconsistent with the artifact layout | `MEDIUM` | `MEDIUM` | P4 |
| `QT-005` | Referenced QML module/resource is not bundled | `MEDIUM` | `MEDIUM` | P4 |
| `QT-006` | Qt translation files are missing for declared locales | `LOW` | `MEDIUM` | P4 |
| `TK-001` | Tcl/Tk runtime data is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `TK-002` | Application icon or image resource is missing | `MEDIUM` | `HIGH` | P4 |
| `TK-003` | Referenced Tk theme is missing | `LOW` | `MEDIUM` | P4 |
| `FLET-001` | `flet build` project detected; deep diagnostics unsupported | `INFO` | `HIGH` | P4 |
| `FLET-002` | Extension may be unsupported by `flet pack` | `MEDIUM` | `MEDIUM` | P4 |
| `FLET-003` | Flet asset is not declared for packaging | `MEDIUM` | `MEDIUM` | P4 |

### 5.5 Release artifact inspection (`ART`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `ART-001` | Expected executable is missing from the release directory | `CRITICAL` | `HIGH` | P4 |
| `ART-002` | Executable architecture does not match the target | `HIGH` | `HIGH` | P4 |
| `ART-003` | Expected runtime DLL/library is missing | `HIGH` | `MEDIUM` | P4 |
| `ART-004` | Development artifact found in the release directory | `HIGH` | `HIGH` | P4 |
| `ART-005` | Empty directory found in the release directory | `INFO` | `HIGH` | P4 |
| `ART-006` | Unexpectedly large file found in the release directory | `LOW` | `MEDIUM` | P4 |
| `ART-007` | Executable version metadata is missing | `LOW` | `HIGH` | P4 |
| `ART-008` | Release directory contains an unexpected top-level layout | `MEDIUM` | `MEDIUM` | P4 |

### 5.6 Installer and upgrade inspection (`INST`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `INST-001` | Installer writes to a protected location without elevation | `HIGH` | `HIGH` | P5 |
| `INST-002` | User data is stored under the installation directory | `HIGH` | `HIGH` | P5 |
| `INST-003` | Upgrade may overwrite user configuration or data | `CRITICAL` | `HIGH` | P5 |
| `INST-004` | Uninstaller may delete persistent user data | `HIGH` | `MEDIUM` | P5 |
| `INST-005` | Uninstaller is not configured | `MEDIUM` | `HIGH` | P5 |
| `INST-006` | Installer lacks application version metadata | `LOW` | `HIGH` | P5 |
| `INST-007` | Per-user/per-machine install modes are inconsistent | `MEDIUM` | `MEDIUM` | P5 |
| `INST-008` | NSIS/MSI project detected; deep inspection unsupported | `INFO` | `HIGH` | P5 |

### 5.7 Security and distribution inspection (`SEC`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `SEC-001` | Private key material found | `CRITICAL` | `HIGH` | P5 |
| `SEC-002` | Environment/secret file included in project or release | `CRITICAL` | `HIGH` | P5 |
| `SEC-003` | Likely API key or access token found | `HIGH` | `MEDIUM` | P5 |
| `SEC-004` | Development database found in release | `HIGH` | `HIGH` | P5 |
| `SEC-005` | Debug log or crash dump found in release | `MEDIUM` | `HIGH` | P5 |
| `SEC-006` | Windows executable is unsigned | `HIGH` | `HIGH` | P5 |
| `SEC-007` | Authenticode signature is invalid | `CRITICAL` | `HIGH` | P5 |
| `SEC-008` | Signing certificate is expired or not yet valid | `HIGH` | `HIGH` | P5 |
| `SEC-009` | Signature is not timestamped | `MEDIUM` | `HIGH` | P5 |
| `SEC-010` | Signer identity does not match declared publisher | `MEDIUM` | `MEDIUM` | P5 |
| `SEC-011` | SmartScreen reputation cannot be determined locally | `INFO` | `HIGH` | P5 |

### 5.8 Engine/system (`SYS`)

| Rule | Title | Status when raised | Phase |
|---|---|---|---|
| `SYS-001` | Module dependency cycle or registry invariant failure | `ERROR` | P1 |
| `SYS-002` | Diagnostic module crashed | `ERROR` | P1 |
| `SYS-003` | Input file could not be parsed or read | `ERROR` | P1 |
| `SYS-004` | Diagnostic module exceeded its time budget | `ERROR` | P1 |
| `SYS-005` | Packager is detected but not supported for deep diagnostics | `SKIPPED` / `UNSUPPORTED_PACKAGER` | P2 |

### 5.9 Runtime smoke test (`RUN`, V1.1 only)

| Rule | Title | Default severity | Phase |
|---|---|---|---|
| `RUN-001` | Approved executable failed to launch | `HIGH` | P7 |
| `RUN-002` | Application did not reach the startup deadline | `HIGH` | P7 |
| `RUN-003` | Application exited with a non-zero code | `HIGH` | P7 |
| `RUN-004` | Application produced crash output during startup | `HIGH` | P7 |

---

## 6. Evidence requirements per rule family

| Family | Required evidence | Forbidden inference |
|---|---|---|
| `PROJ` | Parsed metadata file, directory evidence, or explicit absence | Do not guess a framework from a single import in a test file |
| `DEP` | AST import nodes + parsed dependency declarations | Do not claim a hidden import merely because `importlib` is used |
| `RES` | Literal path/expression + filesystem check + packaging list | Do not claim a missing resource when the path is dynamic |
| `QT` | Import evidence + artifact manifest + expected plugin mapping | Do not claim a plugin is missing without inspecting an artifact |
| `TK` | Tkinter import + artifact Tcl/Tk data listing | Do not assume Tcl/Tk layout is identical across PyInstaller versions |
| `FLET` | Detected packaging command/config + declared assets | Do not claim `flet build` behavior from `flet pack` docs |
| `ART` | File manifest + PE header parse + expected profile | Do not claim runtime failure from static absence alone |
| `INST` | Parsed installer script/configuration | Do not execute or compile the installer |
| `SEC` | Redacted pattern match + file context; signature API result | Do not copy secret values; do not equate signature with SmartScreen trust |

### Evidence object rules
- Evidence entries are short, factual, and redacted.
- Never include full file contents, environment variables, private keys, tokens, or credentials.
- Include line numbers when the parser provides them.
- Include hashes only when useful (artifact manifest), never for secret evidence.

---

## 7. False-positive prevention

Mandatory controls:

1. **Artifact-dependent rules require an artifact.** `QT-001`, `ART-003`, and `TK-001` are `SKIPPED` (`INPUT_NOT_PROVIDED`) without `--artifact`.
2. **Framework ambiguity lowers confidence.** If both PySide6 and PyQt6 are detected, Qt rules run with `MEDIUM` confidence and a `PROJ-006` finding.
3. **Dynamic imports are candidates.** `DEP-003`/`DEP-004` are `WARNING` at most, never `FAILED`.
4. **Path literals are checked, not guessed.** Only statically resolvable paths produce `RES-001`; f-strings and variables produce `RES-007`.
5. **Development dependency leakage requires packaging evidence.** A dev dependency in `requirements-dev.txt` is normal; only inclusion in production packaging configuration triggers `DEP-006`.
6. **Secrets require context.** A high-entropy string in a test fixture is a `MEDIUM`/`LOW` warning unless it is a private key block or a known credential file.
7. **No severity inflation.** A `WARNING` cannot become `FAILED` without new deterministic evidence.
8. **Test/fixture paths are not automatically trusted or ignored.** Secret scanning includes them, but confidence reflects test context.
9. **Signature != SmartScreen.** `SEC-006`–`SEC-010` report signature facts only. `SEC-011` is informational and never a pass/fail check.
10. **Unsupported is not success.** Unknown packagers produce `SYS-005` (`SKIPPED`/`UNSUPPORTED_PACKAGER`) and prevent `READY`.

### Known false-positive sources
- Vendored modules that are intentionally not declared.
- Imports guarded by `try/except ImportError`.
- Resources generated at build time.
- Optional plugins loaded only on specific platforms.
- Monorepos with multiple applications.
- Test-only secrets and fixtures.
- Custom PyInstaller hooks that collect dependencies automatically.

Each must be reflected in rule confidence, not silently ignored.

---

## 8. Readiness calculation

Readiness is computed **after** aggregation, from findings, checks, and completeness. It is deterministic and independent of CI policy.

### 8.1 Inputs

- `findings[]` — status, severity, confidence.
- `checks[]` — status, rule optionality.
- `completeness` — `COMPLETE`, `PARTIAL`, or `FAILED`.
- `profile.ambiguities[]` — framework, packager, entry point, target.
- Audit mode — which modules/inputs were required.

### 8.2 Required coverage

| Audit input | Required modules |
|---|---|
| `doctor audit <project>` | `fingerprint`, `dependencies`, `resources`, `framework`, `security` |
| `+ --artifact` | adds `artifacts` |
| `+ --installer` | adds `installer` |
| `doctor inspect` | readiness not computed (fingerprint only) |

A required module that is `SKIPPED`, `ERROR`, or absent is a **coverage gap**. A module that is `NOT_APPLICABLE` by rule design is not a gap.

A rule is **optional** only when its catalog metadata sets `optional = true`. Optional rules do not create coverage gaps when skipped, but they are still listed in `completeness.skipped_checks`. In V1, runtime-only `RUN-*` rules are outside the static audit; all static rules are required when applicable.

### 8.3 Algorithm (normative)

```text
coverage_gap =
    completeness.status != COMPLETE
    OR any required module ERROR/SKIPPED
    OR any required check SKIPPED (except optional rules)
    OR profile.ambiguities contains framework, packager, entry_point, or target
    OR no applicable checks were executed

blocking =
    any finding with status=FAILED AND severity=CRITICAL AND confidence=HIGH

review =
    any finding with status=FAILED AND (
        severity=HIGH
        OR (severity=CRITICAL AND confidence!=HIGH)
    )
    OR any finding with status=WARNING AND severity in {CRITICAL, HIGH}

warnings =
    any finding with status=FAILED AND severity in {MEDIUM, LOW, INFO}
    OR any finding with status=WARNING AND severity in {MEDIUM, LOW, INFO}

if blocking:                 BLOCKED
elif review or coverage_gap: REVIEW_REQUIRED
elif warnings:               PASS_WITH_WARNINGS
else:                        READY_FOR_MANUAL_VALIDATION
```

Precedence is strict: `BLOCKED` > `REVIEW_REQUIRED` > `PASS_WITH_WARNINGS` > `READY_FOR_MANUAL_VALIDATION`.

### 8.4 Rules that make readiness honest

- `READY_FOR_MANUAL_VALIDATION` never means "safe on every machine". It means automated checks completed and found no issues above `INFO`.
- A skipped Windows signature check on a Linux host is a coverage gap ⇒ at most `REVIEW_REQUIRED`.
- An unsupported packager is a coverage gap ⇒ at most `REVIEW_REQUIRED`.
- An empty audit (zero applicable checks) is a coverage gap ⇒ `REVIEW_REQUIRED`.
- `PASS_WITH_WARNINGS` requires `COMPLETE` coverage. Warnings plus gaps ⇒ `REVIEW_REQUIRED`.
- An audit engine crash ⇒ `completeness=FAILED` ⇒ `REVIEW_REQUIRED` (or `BLOCKED` if a blocking finding was already collected).

### 8.5 Examples

| Situation | Readiness |
|---|---|
| Complete audit; all checks pass; one `INFO` observation | `READY_FOR_MANUAL_VALIDATION` |
| Complete audit; one `LOW` `FAILED`; no gaps | `PASS_WITH_WARNINGS` |
| Complete audit; one `HIGH` `FAILED` with `HIGH` confidence | `REVIEW_REQUIRED` |
| Complete audit; one `CRITICAL` `FAILED` with `HIGH` confidence | `BLOCKED` |
| Complete audit; one `CRITICAL` `WARNING` with `MEDIUM` confidence | `REVIEW_REQUIRED` |
| Windows target; SignTool unavailable; everything else passes | `REVIEW_REQUIRED` (coverage gap) |
| Unknown packager; no other findings | `REVIEW_REQUIRED` (coverage gap) |
| Module crashed; no findings | `REVIEW_REQUIRED` (coverage gap) |
| Audit with artifact absent | `SKIPPED` artifact rules are a coverage gap ⇒ at most `REVIEW_REQUIRED` |

---

## 9. Platform capability handling

- Checks declare `required_capabilities`.
- Missing capability ⇒ `SKIPPED` / `CAPABILITY_UNAVAILABLE`, never `PASSED`.
- Target mismatch (e.g. Qt rule on a Tkinter project) ⇒ `NOT_APPLICABLE`, not a gap.
- A check that inspects Windows artifacts can run on Linux only for operations the built-in PE parser supports (machine type, subsystem, header fields). Signature-chain checks require `SIGNTOOL`/`WINVERIFYTRUST`.
- The report records `host.capabilities` and every skip so a consumer can audit coverage.

See [ADR-0007](adr/ADR-0007-host-target-capability-model.md) for the full matrix.

---

## 10. Rule lifecycle

1. **Proposed** — documented here, no code.
2. **Implemented** — catalog entry + check + tests + fixture.
3. **Stable** — covered by regression fixtures.
4. **Deprecated** — still emitted, marked deprecated, replacement rule referenced.
5. **Retired** — no longer emitted; ID never reused; catalog retains metadata.

A rule cannot move from Proposed to Implemented without:
- a catalog entry with evidence requirements;
- at least one positive and one negative fixture;
- a test asserting status/severity/confidence;
- a documentation reference.

---

## 11. Rule authoring checklist

- [ ] Rule ID is unique and permanent.
- [ ] Module, category, and target applicability are declared.
- [ ] Default severity and allowed confidence range are justified.
- [ ] Evidence is deterministic and redacted.
- [ ] The rule cannot pass when its prerequisite is missing.
- [ ] False-positive controls are documented.
- [ ] Positive and negative fixtures exist.
- [ ] `FAILED` vs `ERROR` behavior is tested.
- [ ] Report schema remains valid.
- [ ] Reference URL or explicit assumption is recorded.
