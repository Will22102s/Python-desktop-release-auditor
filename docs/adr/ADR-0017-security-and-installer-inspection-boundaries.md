# ADR-0017 — Security and Installer Inspection Boundaries

- **Status:** Accepted
- **Date:** 2026-12-04
- **Deciders:** Lead Architect, Product
- **Related:** [PHASE_ROADMAP.md](../PHASE_ROADMAP.md#phase-5--security--distribution-inspector), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [ARCHITECTURE.md](../ARCHITECTURE.md), [ADR-0003](ADR-0003-static-inspection-by-default.md), [ADR-0016](ADR-0016-framework-and-artifact-inspection-boundaries.md)

## Context

Phase 5 adds secret detection, redaction, Authenticode facts, and installer inspection.
These checks introduce new risks:

- a secret could leak through evidence, logs, stdout, or a report;
- a signature verifier is an external process;
- an installer script is executable by design and must never be run;
- a Windows-only check may run on Linux;
- installer heuristics can produce false alarms if treated as proof.

The project must add these checks without weakening the static-only security model or
granting readiness when coverage is incomplete.

## Decision

### Secret scanning and redaction

- `security` scans project files and, when supplied, artifact files with the shared size,
  count, and depth limits. Symlinks are never followed. Binary files are not decoded.
- Patterns are shared between `parsing/secrets.py` and `io/redaction.py`.
- Evidence records the relative path, line, pattern class, and value length only. Values
  are never copied, hashed, or partially printed.
- `SEC-001` is a PEM/OpenSSH private-key block (`CRITICAL`/`HIGH`).
- `SEC-002` is a credential file name; documentation templates such as `.env.example` are
  excluded.
- `SEC-003` distinguishes reserved provider prefixes (`HIGH`/`MEDIUM`) from
  credential-shaped assignments (`MEDIUM`/`LOW`). Placeholders, paths, URLs, e-mail
  addresses, and code expressions are not reported.
- `SEC-004`/`SEC-005` inspect the artifact only and are `SKIPPED`/`INPUT_NOT_PROVIDED`
  without `--artifact`.

### Authenticode

- The PE parser exposes the certificate-table directory size. An empty table is
  `SEC-006` `FAILED`/`HIGH`/`HIGH`; catalog signing is documented as undetected.
- A present certificate table without a verifier is `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- When `SIGNTOOL` is available, the module runs
  `signtool verify /pa /all <file>` with `shell=False`, a fixed argument array, a
  15-second timeout, and a 1 MiB output cap. It never signs, timestamps, or launches the
  file.
- Verifier results map to `SEC-006`–`SEC-010`; unrecognized output is `UNVERIFIED`, not a
  pass.
- `SEC-011` is always `NOT_APPLICABLE` and is guidance only.

### Installer

- Only Inno Setup is parsed deeply. `.iss` files are read as bounded text and split into
  sections and parameters. `[Run]`, `[UninstallRun]`, and `[Code]` are never executed or
  compiled.
- Constants such as `{app}`, `{pf}`, and `{autopf}` are compared as text, not evaluated.
  Heuristic findings use `MEDIUM` or `LOW` confidence.
- No installer input makes the module `NOT_APPLICABLE`; it is not a coverage gap.
- NSIS, WiX, and MSI are detected by suffix and reported as
  `SKIPPED`/`UNSUPPORTED_PACKAGER` with an `INFO` finding.
- `INST-003` is `CRITICAL`/`MEDIUM`: an overwrite is plausible, not confirmed.
- `INST-002` and `INST-004` are `WARNING`/`HIGH`/`MEDIUM`.

### Integration

- `installer` and `security` are registered after `artifacts` in the production registry.
- `modules/support.py` owns expected-executable and main-executable selection so the
  artifact and security modules cannot drift.
- `RULE_CATALOG_VERSION` becomes `2026.12.2`.

## Consequences

**Positive**

- Secrets cannot become a leak vector through findings or logs.
- Signature presence and signature validity are distinct; missing capability is honest.
- Installer scripts remain inert data.
- Unsupported installer formats are coverage gaps, not silent passes.
- The shared executable-selection helper removes duplication between Phase 4 and 5.

**Negative**

- A healthy Windows artifact cannot reach `READY_FOR_MANUAL_VALIDATION` on a host without
  SignTool. This is intentional.
- Catalog-signed executables are reported as unsigned by `SEC-006`.
- Installer heuristics may require human review; confidence reflects that.
- Secret detection can miss a secret, and generic assignments are low confidence.

## Follow-up

- Phase 6 adds report writers and CI policy integration; redaction must run in every
  format.
- Phase 8 revisits Windows CI, catalog signing, and installer-format depth.
- A future ADR may add WinVerifyTrust as an alternative verifier.
