# ADR-0016 — Framework and Artifact Inspection Boundaries

- **Status:** Accepted
- **Date:** 2026-12-03
- **Deciders:** Lead Architect, Product
- **Related:** [PHASE_ROADMAP.md](../PHASE_ROADMAP.md#phase-4--framework--artifact-inspector), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [ARCHITECTURE.md](../ARCHITECTURE.md)

## Context

Phase 4 adds framework deployment checks and release-artifact inspection. These checks
need more context than Phase 2/3 static source inspection:

- Qt and Tkinter failures are only provable when the packaged artifact is available.
- Flet has two toolchains with different capabilities (`flet pack` and `flet build`).
- Windows executables require PE header inspection, but the audit may run on Linux.
- A release directory is untrusted input and may contain symlinks, VCS metadata,
  virtual environments, or huge files.
- The report writers and CI integration were delivered in Phase 6 (ADR-0018).

The project must add these checks without weakening the static-only security model or
granting readiness when coverage is incomplete.

## Decision

### Framework module

- `framework` runs for every project and reuses the fingerprint profile.
- Framework-specific checks are `NOT_APPLICABLE` when the framework is not detected.
- Artifact-dependent checks are `SKIPPED`/`INPUT_NOT_PROVIDED` when no artifact is
  supplied. They never produce a missing-plugin or missing-library finding without an
  artifact.
- Qt artifact checks require a first-party Qt import. A declared-only Qt dependency is
  `SKIPPED`/`PROFILE_AMBIGUOUS`; it is not a missing-plugin finding.
- Qt and Tkinter artifact checks are Windows-first in V1. A non-Windows target makes those
  checks `NOT_APPLICABLE`; they are not silently passed.
- Ambiguous framework evidence runs the relevant checks with `MEDIUM` confidence. The
  existing `PROJ-006` ambiguity remains a coverage gap.
- Flet `flet build` is detected and reported as `FLET-001`
  `SKIPPED`/`UNSUPPORTED_PACKAGER`; its Flutter/native internals are not inspected.
- Flet `flet pack` is partial: extension and asset declarations are checked, but the
  PyInstaller hook behavior is not reimplemented.
- Tkinter built-in themes are not treated as missing custom theme data.

### Artifact module

- `artifacts` runs only when `--artifact` is supplied. Without an artifact every `ART-*`
  check is `SKIPPED`/`INPUT_NOT_PROVIDED`, which is a coverage gap.
- Artifact traversal is bounded by the shared limits. Symlinks are never followed.
  Known development directories (`.git`, `.venv`, caches, and similar) are recorded but
  not traversed, so they can be reported without an unbounded walk.
- PE inspection reads the DOS/COFF/optional headers, section table, and the resource
  directory with `struct`. It never loads, maps, imports, or executes the file.
- `ART-007` executable version-resource inspection is a Windows-host capability in V1.
  On Linux/macOS it is `SKIPPED`/`CAPABILITY_UNAVAILABLE`, so a Windows artifact audit
  cannot be `READY_FOR_MANUAL_VALIDATION` on a non-Windows host.
- One-file builds do not require a separate Python runtime DLL; `ART-003` is
  `NOT_APPLICABLE` for one-file builds and `SKIPPED`/`PROFILE_AMBIGUOUS` when the mode is
  unknown.
- Expected executable names come from the PyInstaller spec `EXE(name=...)` or
  `COLLECT(name=...)`, then the project name, then the first entry-point stem. If the
  expected name is absent but the artifact contains exactly one executable, that
  executable is used and a note records the name mismatch; if multiple executables exist,
  `ART-001` is `SKIPPED`/`PROFILE_AMBIGUOUS`.

### Manifest and reporting

- Phase 4 defines `schemas/artifact-manifest.schema.json` and
  `reporting/artifact_manifest.py`.
- The manifest is sorted by relative path and contains size and SHA-256 for each file.
  It is marked incomplete when the artifact scan was limited or a development directory
  was intentionally not traversed.
- The audit does not write report or manifest files yet. Phase 6 wires the manifest into
  the output directory and populates the optional `artifacts` report summary.
- `RULE_CATALOG_VERSION` becomes `2026.12.1`.

## Consequences

**Positive**

- Missing artifact evidence cannot become a false Qt/Tk finding.
- A Linux host cannot grant readiness for a Windows-only version-metadata check.
- Artifact traversal is bounded and symlink-safe.
- The manifest is deterministic and reviewable before Phase 6 adds file output.

**Negative**

- Every audit without `--artifact` is now at most `REVIEW_REQUIRED`, even for a healthy
  project. This is intentional: Phase 4 defines release-artifact coverage as required.
- Linux-host audits of Windows artifacts remain `REVIEW_REQUIRED` until the version
  metadata check is available on that host or Phase 5 signature checks define the
  Windows-only boundary.
- Flet `flet build` users get detection and guidance, not deep diagnostics.

## Follow-up

- Phase 5 adds Authenticode and installer checks; signature checks remain
  Windows-capability-gated.
- Phase 6 integrates the artifact manifest and populates `report.artifacts`.
- Phase 8 revisits Flet depth and Windows CI.
