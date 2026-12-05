# Phase 2 — Project Fingerprinting & Dependency Inspection

- **Status:** ✅ Complete (2026-11-30)
- **Canonical specification:** [[PHASE_ROADMAP]] → “Phase 2 — Project Fingerprinting &
  Dependency Inspection”
- **Durable handoff:** [[SESSION_MEMORY]]
- **Related:** [[adr/ADR-0013-fingerprint-profile-handoff|ADR-0013]],
  [[adr/ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference|ADR-0014]]

## Objective

Understand the project and identify dependency-level release risks.

## Delivered

- **Parsing:** bounded `tomllib`, `configparser`, requirements, Python `ast`, `setup.py`
  literal extraction, Pipfile, and PyInstaller spec AST parsing. No target execution.
- **Fingerprint module:** project name, version, Python requirement, local project
  interpreter, framework + confidence + alternatives, packager/mode/confidence, dependency
  manager/confidence, build backend/confidence, ranked entry-point candidates, target
  inference, detection evidence, bounded scan metadata, conflicts, ambiguities, multiple
  framework/manager/packager detection, custom backend, and virtualenv presence.
- **Dependency module:** declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform-marker checks, dev-dependency leakage, unpinned
  dependencies, metadata inconsistencies, and native-extension notices.
- **Rules:** `PROJ-001`–`PROJ-011`, `DEP-001`–`DEP-009`, and `SYS-005` unsupported-packager
  coverage.
- **Profile handoff:** `fingerprint` publishes `ProjectProfile` through `ModuleResult`; the
  engine updates the context for later modules and the report (ADR-0013).
- **CLI:** `doctor inspect` prints project, Python, dependency-management, build-backend,
  packaging, framework, entry-point, environment, and scan sections with confidence and
  evidence. `--verbose` shows evidence detail; `--exclude` skips named directories;
  `--target` overrides inference. `doctor audit` runs both production modules.
- **Fixtures:** healthy PySide6, healthy Tkinter, ambiguous frameworks, dynamic import,
  dependency mismatch, Nuitka, malformed metadata, setuptools, Poetry, uv, Hatchling,
  Flit, PDM, PyQt6, Flet, dependency-only PyInstaller, OS classifier, nested projects,
  false-positive sources, empty project, and a conflicting managers/frameworks/entry-points
  project.
- **Tests:** unit tests for parsing, structure, fingerprint, and dependencies; CLI
  fingerprinting output, evidence, target inference, exclusion, and scan-boundary tests;
  Phase 2 end-to-end audit tests.

## Acceptance evidence

- [x] Healthy PySide6 fixture with explicit target is `READY_FOR_MANUAL_VALIDATION`.
- [x] Healthy Tkinter fixture with explicit target is `READY_FOR_MANUAL_VALIDATION`.
- [x] Ambiguous PySide6/PyQt6 project produces `PROJ-006` and `REVIEW_REQUIRED`.
- [x] Dependency mismatch produces `DEP-001`, `DEP-006`, and `DEP-008`.
- [x] Dynamic imports produce `DEP-003`/`DEP-004` warnings, not confirmed missing deps.
- [x] Nuitka project produces `SYS-005` skipped and `REVIEW_REQUIRED`.
- [x] Malformed `pyproject.toml` produces `SYS-003`, `PARTIAL`, and no crash.
- [x] No target code is imported or executed; no shell commands run.
- [x] `doctor inspect` reports project version, local interpreter, evidence, confidence,
      scan completeness, and inferred target when supported.
- [x] False-positive fixture ignores README, tests, virtualenv, and vendored mentions.
- [x] Conflicting Poetry/uv/pip, PySide6/PyQt6, and `main.py`/`app.py` evidence produces no
      primary manager or framework and keeps both entry-point candidates.
- [x] Symlinked source is skipped; invalid Python source is recorded, not fatal.
- [x] 196 tests pass; coverage measured at 91% in the completion report.
- [x] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [x] Evaluated Phase 2 reports validate against `schemas/report.schema.json`.

## Out of scope

- Resource/path analysis, framework-specific checks, artifact inspection, installer
  inspection, and security/signature inspection.
- JSON/Markdown/HTML report writers and CI flags.
- Runtime execution and `SKILL.md`.

## Notes and limitations

- Detection is evidence-based; ambiguous frameworks are not guessed.
- `PROJ-009` and a target ambiguity are recorded when no target is supplied.
- `DEP-001` treats guarded imports as warnings and unguarded imports as failures.
- Dynamic imports never become confirmed missing dependencies.
- `DEP-006` requires evidence from first-party source or PyInstaller hidden imports.
- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not fully resolved.
- Import-name overrides are a maintained allowlist; unusual packages may need an entry.
- Framework detection scans first-party source and excludes tests/docs/scripts.
- Only Python 3.13/3.14 were available locally; 3.11/3.12 remain a CI matrix item.
