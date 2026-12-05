# Phase 1 — Core Engine & CLI

- **Status:** ✅ Complete (2026-11-30)
- **Canonical specification:** [[PHASE_ROADMAP]] → “Phase 1 — Core Engine & CLI”
- **Related:** [[ARCHITECTURE]], [[TEST_STRATEGY]], [[adr/ADR-0012-empty-phase1-production-registry|ADR-0012]]

## Objective

Build the deterministic execution skeleton and CLI without implementing diagnostic
domains.

## Delivered

- `pyproject.toml` with Hatchling, `requires-python = ">=3.11"`, zero runtime dependencies,
  and dev extras.
- `src/release_doctor/` package, `doctor` console script, and `python -m release_doctor`.
- Domain enums and immutable models with validation invariants, deterministic finding
  fingerprints, and stable `F-####` IDs.
- `DiagnosticContext`, `Limits`, `Deadline`, and `Redactor`.
- `DiagnosticModule` protocol, duplicate-safe `ModuleRegistry`, deterministic ordering,
  error isolation, aggregation, and deduplication.
- Readiness and release-policy evaluators with tests.
- Rule catalog with `SYS-001`–`SYS-005`, `doctor rules list`, and `doctor rules show`.
- CLI: `--version`, `version`, `--help`, `inspect`, `audit`, `rules`.
- Exit-code mapping: `0` success, `1` reserved for policy failure, `2` input, `3`
  engine/registry failure.
- `DoctorReport.as_dict()` for model/schema validation only; no report files written.
- Unit, integration, security, and schema tests.
- Production registry intentionally empty; real modules begin in Phase 2 (ADR-0012).

## Acceptance evidence

- [x] Editable install succeeds with both `uv` (Python 3.13) and standard `pip` (Python
      3.14).
- [x] `doctor --version`, `doctor version`, and `doctor --help` work.
- [x] `doctor inspect` validates and reports the selected project path.
- [x] `doctor audit` with zero production modules exits `0`, reports `INCOMPLETE`, and
      reports `NOT EVALUATED` readiness; it never claims `READY`.
- [x] `doctor rules list` and `doctor rules show SYS-002` work.
- [x] Invalid path/target/usage returns `2`.
- [x] 108 tests pass.
- [x] Evaluated report model validates against `schemas/report.schema.json`.
- [x] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [x] No target code is imported or executed; no shell commands run.
- [x] No report files are written.

## Out of scope

- Real fingerprinting, dependency/resource/framework/artifact/installer/security logic.
- JSON/Markdown/HTML report writers and `--format`.
- `--ci`, `--fail-on`, and `--allow-incomplete`.
- Runtime execution.
- `SKILL.md`.

## Notes

A normal module exception is not an engine-fatal error. It becomes `SYS-002`, `ERROR`,
`PARTIAL` completeness, and the audit continues. Exit `3` is reserved for registry/engine
invariant failures. The CLI does not apply a release policy in Phase 1; exit `1` is
reserved for Phase 6.
