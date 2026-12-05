# Phase 3 — Static Analysis Engine (Resources & Paths)

- **Status:** ✅ Complete (2026-12-03)
- **Canonical specification:** [[PHASE_ROADMAP]] → “Phase 3 — Static Analysis Engine
  (Resources & Paths)”
- **Depends on:** Phase 2 (complete)
- **Related:** [[DIAGNOSTIC_RULES]] (`RES-*`), [[SECURITY_MODEL]], [[NEXT_STEPS]],
  [[adr/ADR-0015-resource-path-resolution-and-static-pyinstaller-analysis|ADR-0015]]

## Objective

Find packaging-sensitive resource references and path assumptions that break after
freezing, especially under PyInstaller one-file and one-dir builds.

## Scope

- Extract literal and dynamic resource references from Python AST and common config files.
- Resolve literal paths relative to the project root; report missing files.
- Detect `Path.cwd()`, relative `open()`, `os.getcwd()`, and similar working-directory
  assumptions.
- Parse the PyInstaller spec AST for `datas`, `binaries`, `hiddenimports`, `pathex`, and
  `COLLECT`/`EXE` modes. Parse only; never execute the spec.
- Compare referenced resources with declared `datas`.
- Detect one-file temporary-directory write semantics.
- Implement `RES-001`–`RES-007`.
- Add safe archive listing (no extraction) as groundwork for artifact inspection.

## Deliverables

- `modules/resources/`
- `parsing/iss.py` (Inno groundwork)
- PyInstaller spec parser extensions as needed
- Fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, and the resource
  portion of `broken_pyqt6`
- Resource rule tests
- Registered `resources` module in `build_default_registry()`

## Acceptance criteria

- Literal missing resource → `RES-001` `FAILED` / `HIGH`.
- Dynamic path → `RES-007` `WARNING` / `LOW`; never `FAILED`.
- One-file write semantics → `RES-004`.
- The spec file is parsed, never executed (sentinel test).
- No false positives on healthy fixtures.
- Determinism and schema tests pass.
- No target code is imported or executed; no shell commands run.
- `pytest`, `ruff check`, `ruff format --check`, and `mypy src` pass.

## Out of scope

- Qt/Tkinter/Flet-specific rules (Phase 4).
- Artifact manifest and PE parsing (Phase 4).
- Installer parsing (Phase 5).
- Security/signature inspection (Phase 5).
- Report writers and CI flags (Phase 6).
- Runtime execution (V1.1).
- `SKILL.md` (Phase 8).

## Completion record

Implemented on 2026-12-03:

- `ResourcesModule` (`resources`) with `RES-001`–`RES-007` and seven rule checks.
- `parsing/resource_paths.py`: static reference detection for `open`, `Path`, common
  loaders, constant folding, `__file__`, `Path.cwd()`, `sys._MEIPASS`, absolute paths,
  write modes, and dynamic expressions.
- `parsing/pyinstaller_spec.py`: static extraction for `Analysis`/`EXE`/`COLLECT`, entry
  scripts, `datas`, `binaries`, `hiddenimports`, `pathex`, hooks, excludes, collection
  calls, and unresolved expressions. Spec files are never executed.
- `parsing/archive.py`: bounded ZIP/TAR listing with traversal, absolute, and symlink
  detection; no extraction.
- `parsing/iss.py`: Inno Setup section parser groundwork.
- Fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, `broken_pyqt6`,
  `healthy_resources`, `dynamic_resource_path`, `onefile_meipass_write`.
- Unit, integration, security, determinism, and schema tests added.

Verification evidence:

```text
.venv/bin/python -m pytest -q
282 passed in 0.95s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 4134 statements, 382 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
130 files already formatted

.venv/bin/mypy src
Success: no issues found in 47 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `healthy_resources`: 3 modules, 28 checks, 0 findings, `READY_FOR_MANUAL_VALIDATION`.
- `missing_literal_resource`: `RES-001` HIGH and `RES-002` MEDIUM, `REVIEW_REQUIRED`.
- `unlisted_pyinstaller_data`: `RES-003` HIGH, `REVIEW_REQUIRED`.
- `onefile_meipass_write`: `RES-004` MEDIUM, `PASS_WITH_WARNINGS`.

Known limitations: package data collected by custom hooks or build backends may not be
visible; generated resources may not exist in the source tree; extensionless resources are
recognized only through a recognized loader API and a path separator. See
[[adr/ADR-0015-resource-path-resolution-and-static-pyinstaller-analysis|ADR-0015]] and
[[DIAGNOSTIC_RULES]] §5.3.1.

## Master prompt archive

The Phase 3 master prompt supplied for this implementation is
`docs/phases/PHASE_03.md_O3.md`. The repository's canonical phase scope remains
[[PHASE_ROADMAP]]; the prompt's dependency-inspector work was already delivered by Phase 2
under `DEP-*`, and its suggested `IMP`/`PYI` rule prefixes were mapped to the existing
canonical prefixes rather than inventing new vocabulary (see ADR-0015).
