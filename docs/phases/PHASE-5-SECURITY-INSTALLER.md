# Phase 5 — Security & Distribution Inspector

- **Status:** ✅ Complete (2026-12-04)
- **Canonical scope:** [PHASE_ROADMAP](../PHASE_ROADMAP.md#phase-5--security--distribution-inspector)
- **Rules:** `SEC-001`–`SEC-011`, `INST-001`–`INST-008`
- **ADR:** [ADR-0017](../adr/ADR-0017-security-and-installer-inspection-boundaries.md)

## Scope resolution

A separate file, `docs/phases/PHASE_05.md`, describes a “Build Artifact & Release
Validation” phase using `ART-001`–`ART-010`. It conflicts with the canonical roadmap and
the existing Phase 4 rule catalog:

- the roadmap defines Phase 5 as **Security & Distribution Inspector** (`SEC-*`, `INST-*`);
- Phase 4 already implemented artifact discovery, bounded inventory, PE headers, and
  `ART-001`–`ART-008` with different meanings;
- reusing `ART-*` for new meanings would break backward compatibility and duplicate
  Phase 4 checks.

The canonical roadmap was followed. `docs/phases/PHASE_05.md` is left in place as an
unimplemented proposal; it is not a completion record.

## What changed

- Added `modules/security/` with `SecurityModule`:
  - bounded project and artifact secret scanning (`SEC-001`–`SEC-003`);
  - release-only database and debug-artifact checks (`SEC-004`, `SEC-005`);
  - static PE certificate-table inspection and capability-gated `signtool verify`
    (`SEC-006`–`SEC-010`);
  - SmartScreen guidance (`SEC-011`, `NOT_APPLICABLE`).
- Added `modules/installer/` with `InstallerModule`:
  - Inno Setup checks (`INST-001`–`INST-007`);
  - NSIS/WiX/MSI detection (`INST-008`);
  - auto-discovery of `.iss` under the project root.
- Added `io/redaction.py`: `PatternRedactor` and shared secret patterns.
- Added `parsing/secrets.py`: credential file classification and redacted text scanning.
- Added `parsing/authenticode.py`: `SignatureInfo`, `SigntoolVerifier`, and conservative
  output parsing.
- Extended `parsing/iss.py`: quote-aware parameters, positional `Source`, section and
  directive helpers.
- Extended `parsing/pe.py`: certificate-table directory size and `has_signature`.
- Added shared executable selection to `modules/support.py`; the artifact module now reuses
  it.
- Registered `installer` and `security`; seven production modules now run in deterministic
  order.
- Added `SEC-*` and `INST-*` rule metadata; `RULE_CATALOG_VERSION` is `2026.12.2`.
- Added fixtures: `secret_leak`, `installer_overwrite`, `signed_valid_artifact`,
  `expired_certificate`, `nsis_project`, and artifact placeholders
  `signed_windows_artifact`/`expired_certificate`.
- Added unit, integration, and security tests.

## Verification evidence

```text
.venv/bin/python -m pytest -q
454 passed in 1.78s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6113 statements, 544 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
168 files already formatted

.venv/bin/mypy src
Success: no issues found in 62 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `secret_leak`: `SEC-002` CRITICAL, two `SEC-003` (HIGH/MEDIUM), `BLOCKED`.
- `unsigned_windows_artifact` + artifact: `SEC-006` HIGH, `REVIEW_REQUIRED`.
- `installer_overwrite`: `INST-002` HIGH, `INST-003` CRITICAL, `INST-004` HIGH,
  `REVIEW_REQUIRED`.
- `nsis_project`: `INST-008` INFO, `REVIEW_REQUIRED`.
- `signed_valid_artifact` + artifact, Linux host: 0 findings, `REVIEW_REQUIRED` because
  SignTool is unavailable.

## Decisions a fresh session must not silently change

- Static inspection only. No executable, installer, or packaged application is launched.
- The only subprocess is `signtool verify /pa /all <file>` with fixed arguments,
  `shell=False`, a timeout, and an output cap. Missing capability is `SKIPPED`, never a
  pass.
- Secrets are never copied into evidence, logs, stdout, stderr, or a report. Evidence
  records path, line, pattern class, and length only.
- `SEC-006` may report an absent certificate table without a verifier. A present signature
  without a verifier is `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- Catalog signing is not detected; this is documented.
- `SEC-011` is guidance only and never reports trust or reputation.
- Inno Setup is parsed as text. `[Run]`, `[UninstallRun]`, and `[Code]` are never executed.
  Constants are compared as text, not evaluated.
- NSIS, WiX, and MSI are detection-only and produce `SKIPPED`/`UNSUPPORTED_PACKAGER`.
- No installer input makes the installer module `NOT_APPLICABLE`, not a coverage gap.
- Report writers, CI flags, runtime execution, and `SKILL.md` remain out of scope.

## Known limitations

- Authenticode verification requires SignTool; Linux can detect an absent certificate
  table but cannot validate a present signature.
- Signtool output is localized; unrecognized output becomes `UNVERIFIED`.
- The committed signature fixtures contain a synthetic certificate table, not a real
  signature. Tests inject a verifier.
- Secret detection is probabilistic. A generic assignment is `MEDIUM`/`LOW`.
- Installer heuristics use path and suffix hints; they are warnings, not proof of data
  loss.
- NSIS/WiX/MSI internals are not inspected.
- Security module coverage is 93%; a few defensive error branches remain untested.
