# Session State — Resume Here

- **Snapshot date:** 2026-11-30
- **Current phase:** Phase 2 complete
- **Next phase:** Phase 3 — Static Analysis Engine (Resources & Paths)
- **Repository:** `/home/rin9111/Documents/Project_Python App Doctor`
- **Branch:** `main`
- **Commit:** none yet; all project files are untracked

## One-paragraph state

Python Desktop Release Doctor is a static-only diagnostic CLI for Python desktop
applications. Phases 0–2 are complete. The package has an engine, module registry,
readiness/policy evaluators, CLI, project fingerprinting, and dependency inspection.
The production registry contains exactly `fingerprint` and `dependencies`. There are no
report writers yet (Phase 6), no CI flags, no runtime execution, and no `SKILL.md`.

## Last verified results

```text
.venv/bin/python -m pytest -q
159 passed

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL  2372 statements  208 missed  91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
88 files already formatted

.venv/bin/mypy src
Success: no issues found in 41 source files
```

Python used locally: 3.13.15 in `.venv` (created with `uv`). Python 3.11/3.12 have not
been run locally; they remain a CI matrix item.

## What is implemented

- Installable `python-desktop-release-doctor` package, `doctor` entry point,
  `python -m release_doctor`.
- Immutable domain models, stable enums, deterministic finding fingerprints/IDs.
- `DiagnosticModule` protocol, duplicate-safe registry, deterministic runner, isolation.
- Readiness and release-policy evaluators (policy is tested but not applied by the CLI).
- Fingerprint module: framework, packager/mode, dependency manager, build backend,
  Python requirement, entry points, target ambiguity.
- Dependency module: declared vs imported deps, dynamic imports, PyInstaller hidden-import
  candidates, platform markers, dev leakage, unpinned deps, metadata inconsistencies,
  native-extension notices.
- Static parsers: `tomllib`, `configparser`, requirements, Python `ast`, `setup.py` literal
  extraction, PyInstaller spec AST.
- CLI: `--help`, `--version`, `inspect`, `audit`, `rules list`, `rules show`.
- 159 tests, 91% coverage, Ruff and Mypy clean.
- No runtime third-party dependencies.

## Key architecture decisions

- Python 3.11+; stdlib only (ADR-0001, ADR-0011).
- Static inspection only; never import/execute target code, specs, installers, or apps
  (ADR-0003).
- Severity + confidence + status; coverage-aware four-state readiness (ADR-0004).
- JSON report schema `1.0`; no writers until Phase 6 (ADR-0005, ADR-0012).
- Python-first rules, no JSON diagnostic DSL (ADR-0006).
- Host ≠ target; missing capability ⇒ `SKIPPED`, never `PASSED` (ADR-0007).
- Exit codes `0` pass, `1` policy failure, `2` input, `3` engine failure (ADR-0008).
- Runtime testing deferred to V1.1 (ADR-0009).
- V1 scope: PyInstaller primary, Tkinter/PySide6/PyQt6 defined coverage, Flet partial,
  Nuitka/pyside6-deploy detection-only (ADR-0010).
- Fingerprint publishes `ProjectProfile` via `ModuleResult`; engine updates later modules
  and the report (ADR-0013).

## Important limitations

- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not resolved.
- Import-name overrides are a maintained allowlist.
- Framework/dependency source scans exclude tests/docs/scripts.
- Version-specifier comparison is textual, not full PEP 440 equivalence.
- No JSON/Markdown/HTML report files, no `--ci`/`--fail-on`, no runtime testing.
- No Windows execution was performed locally.
- The local Graphify graph is a Phase 0 documentation snapshot; the cloud repo is not
  connected. Run `graphify . --update` to refresh.

## Next action: Phase 3

Implement resource and path inspection:

1. Read Phase 3 in `docs/PHASE_ROADMAP.md` and `RES-*` in `docs/DIAGNOSTIC_RULES.md`.
2. Add literal/dynamic resource-reference extraction from Python AST and config files.
3. Implement missing-resource checks and working-directory assumptions.
4. Implement one-file temporary-path semantics.
5. Compare referenced resources with PyInstaller `datas`/`binaries`.
6. Add resource fixtures and tests.
7. Register a `resources` module in `build_default_registry()`.
8. Keep all inspection static; never import or execute target code.

Do not implement framework, artifact, installer, security, reporting, or runtime work in
Phase 3.

## Fresh-session commands

```bash
cd "/home/rin9111/Documents/Project_Python App Doctor"
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target windows-x64
```

Read next:

- `AGENTS.md`
- `docs/agent-context.md`
- `docs/ARCHITECTURE.md`
- `docs/PHASE_ROADMAP.md`
- `docs/adr/ADR-0013-fingerprint-profile-handoff.md`
