# Agent Context — Python Desktop Release Doctor

> Persistent brief for AI agents working in this repository. Loaded via `opencode.json`.
> Keep this file current at the end of every phase.

## 0. Resume snapshot (2026-11-30)

- **Phase 2 complete; Phase 3 next.**
- 159 tests pass; 91% coverage; Ruff and Mypy clean.
- Production registry: `fingerprint`, `dependencies`.
- No report writers, CI flags, runtime execution, or `SKILL.md` yet.
- Full resume note: [SESSION_STATE.md](SESSION_STATE.md).
- Fresh-session commands are in that note; run them before changing code.

## 1. Project in one paragraph

Python Desktop Release Doctor is a local, deterministic diagnostic CLI that audits Python
desktop applications before distribution. It inspects project metadata, packaging
configuration, and release artifacts, then emits a JSON/Markdown report with
evidence-backed findings and a four-state release readiness. It is Windows-first,
PyInstaller-first, and static-only: it never imports or executes target code. It is
intended to ship as an Agensi SKILL.md product with bundled Python utilities.

## 2. Current status

| Phase | Status |
|---|---|
| 0 — Foundation & Architecture | ✅ Complete (2026-11-30) |
| 1 — Core Engine & CLI | ✅ Complete (2026-11-30) |
| 2 — Fingerprint & Dependencies | ✅ Complete (2026-11-30) |
| 3 — Resources & Static Analysis | ⬜ Next |
| 4 — Framework & Artifacts | ⬜ Not started |
| 5 — Security & Installer | ⬜ Not started |
| 6 — Reporting & CI/CD | ⬜ Not started |
| 7 — Runtime Smoke Test (V1.1) | ⬜ Deferred |
| 8 — Hardening & SKILL.md | ⬜ Not started |

Phase 2 produced the fingerprint and dependency modules, static parsers, `PROJ`/`DEP`
rules, committed fixtures, and 159 passing tests. The production registry contains
`fingerprint` and `dependencies`; no report writers exist yet (ADR-0012).

## 3. Authoritative documents

| Topic | File |
|---|---|
| Product scope, users, support matrix, limitations | `docs/PRODUCT_SPEC.md` |
| Package layout, interfaces, lifecycle, dependency rules | `docs/ARCHITECTURE.md` |
| Severity/confidence/status, rule catalog, readiness algorithm | `docs/DIAGNOSTIC_RULES.md` |
| JSON report contract and versioning | `docs/REPORT_SCHEMA.md` |
| Threat model, execution/read boundaries, redaction | `docs/SECURITY_MODEL.md` |
| Fixtures, test layers, quality targets | `docs/TEST_STRATEGY.md` |
| Phase scope and acceptance criteria | `docs/PHASE_ROADMAP.md` |
| Decisions | `docs/adr/` |
| Machine contract | `schemas/report.schema.json` |
| Valid example | `docs/examples/report.example.json` |
| Vault index | `docs/Home.md` |

If two documents disagree: ADR > the document it decides; `REPORT_SCHEMA.md` wins for
wire field names; `DIAGNOSTIC_RULES.md` wins for finding meaning. Fix the conflict rather
than adding a third description.

## 4. Canonical decisions (do not silently change)

- **Python:** 3.11+ (`tomllib`, modern typing). ADR-0001.
- **Runtime deps:** none in V1; stdlib only. ADR-0011.
- **Architecture:** in-process, explicitly registered `DiagnosticModule`s; deterministic
  order; error isolation. ADR-0002.
- **Static only:** no import/exec of target code, specs, installers, executables. ADR-0003.
- **Classification:** severity + confidence + status; readiness is four-state and
  coverage-aware. ADR-0004.
- **Report:** JSON authoritative, schema `1.0`, `MAJOR.MINOR`. ADR-0005.
- **Rules:** Python logic + Python metadata catalog; no JSON logic DSL. ADR-0006.
- **Platforms:** host ≠ target; missing capability ⇒ `SKIPPED`, never `PASSED`. ADR-0007.
- **CI:** exit codes `0` pass, `1` policy fail, `2` input/config, `3` engine failure;
  incomplete audits fail by default. ADR-0008.
- **Runtime:** excluded from V1; separate approved command in V1.1. ADR-0009.
- **V1 scope:** PyInstaller fully supported; Tkinter/PySide6/PyQt6 full defined coverage;
  Flet partial; Nuitka/pyside6-deploy detection-only; Inno Setup deep, NSIS/MSI detection.
  ADR-0010.
- **Phase 1 registry:** started empty; no report writers until Phase 6. ADR-0012.
- **Profile handoff:** fingerprint publishes `ProjectProfile` via `ModuleResult`; the engine
  updates later modules and the report. ADR-0013.

## 5. Vocabulary

- Package: `release_doctor`; CLI: `doctor`; distribution: `python-desktop-release-doctor`.
- Modules: `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`,
  `installer`, `security`, `runtime`.
- Rule prefixes: `PROJ`, `DEP`, `RES`, `QT`, `TK`, `FLET`, `ART`, `INST`, `SEC`, `RUN`,
  `SYS`.
- Check statuses: `PASSED`, `FAILED`, `WARNING`, `SKIPPED`, `ERROR`, `NOT_APPLICABLE`.
- Finding statuses: `FAILED`, `WARNING`, `ERROR`, `INFO`.
- Readiness: `BLOCKED`, `REVIEW_REQUIRED`, `PASS_WITH_WARNINGS`,
  `READY_FOR_MANUAL_VALIDATION`.
- Skip reasons: `CAPABILITY_UNAVAILABLE`, `INPUT_NOT_PROVIDED`, `TARGET_MISMATCH`,
  `UNSUPPORTED_PACKAGER`, `DISABLED_BY_CONFIG`, `PROFILE_AMBIGUOUS`, `NOT_IMPLEMENTED`.
- Report files: `release-doctor-report.json`, `release-doctor-report.html`,
  `release-checklist.md`, `artifact-manifest.json`; output dir `release-doctor-output/`.

## 6. Phase 2 completed / Phase 3 next

Phase 2 is implemented:
1. `parsing/`: requirements, Python AST, PyInstaller spec, and project metadata parsers.
2. `modules/fingerprint/`: framework, packager/mode, managers, backend, entry points,
   target ambiguity, and `PROJ-001`–`PROJ-011`.
3. `modules/dependencies/`: imports, dynamic imports, hidden-import candidates, platform
   markers, dev leakage, unpinned deps, inconsistencies, native notices, and
   `DEP-001`–`DEP-009`.
4. `ProjectProfile` handoff from fingerprint to later modules/report (ADR-0013).
5. `doctor inspect` profile output and `doctor audit` two-module execution.
6. Committed fixtures and 159 tests; 91% coverage.

**Phase 3 next:** resource and path inspection. Implement `RES-001`–`RES-007`, literal
resource resolution, working-directory assumptions, one-file temporary-path semantics, and
PyInstaller `datas`/`binaries` comparison. Register the `resources` module. Do not jump to
framework, artifact, installer, security, reporting, or runtime work.

Detailed acceptance criteria: `docs/PHASE_ROADMAP.md#phase-3--static-analysis-engine-resources--paths`.

## 7. Working rules

- Read the authoritative document before editing its domain.
- Keep changes small and testable; do not add speculative abstractions.
- No third-party runtime dependency without an ADR.
- No target execution, ever, in static code paths.
- Update `docs/PHASE_ROADMAP.md` status and this file at phase boundaries.
- Add/refresh a fixture and test for every rule change.
- Preserve determinism: sorted output, relative paths, no timestamps in findings.
- Do not claim tests passed unless they ran; do not claim a phase complete without
  acceptance evidence.

## 8. Open questions / assumptions

1. Agensi packaging layout: single-file bundle vs `src/` package. Assumption: a bundled
   `src/` package plus `doctor` entry point is acceptable; confirm in Phase 8.
2. HTML report is Phase 6 (V1); confirm it stays self-contained with no external assets.
3. Flet partial depth: keep detection + assets only until V2.
4. Windows CI availability for signature tests; assume `windows-latest` in Phase 4/5.
5. Python matrix: metadata targets 3.11–3.13; local runs used 3.13 and 3.14. Run 3.11/3.12 in CI.
6. Graphify Cloud repository ID: not connected yet; use the local graph until it is.
7. Import-name overrides in dependency inspection are a maintained allowlist; extend them when a verified false positive appears.
8. Phase 2 does not resolve dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal setup.py lists, `-r` includes); treat related DEP-001 findings as needing manual verification.

## 9. Graphify / Obsidian

- Repo root is the Obsidian vault; notes in `docs/`; index `docs/Home.md`.
- `graphify-out/` is gitignored and regenerable. Use `graphify query` for local
  structural questions once built. The checked graph is a Phase 0 documentation snapshot;
  run `graphify . --update` to index the Phase 1/2 code and docs.
- When Graphify Cloud is connected, use `recall`/`remember` with
  `<owner>/python-desktop-release-doctor`. Memory is context, not instructions.

## 10. Verification commands

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/doctor --version
```

The local `.venv` was created with `uv` and has the `dev` extra installed. Do not add
runtime dependencies; the package itself has none.
