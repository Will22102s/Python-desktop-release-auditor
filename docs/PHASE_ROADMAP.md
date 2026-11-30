# Phase Roadmap — Python Desktop Release Doctor

- **Status:** Phases 0–2 complete; Phase 3 next
- **Version:** 0.1
- **Date:** 2026-11-30
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [TEST_STRATEGY.md](TEST_STRATEGY.md)

> This document is the authoritative source for **phase order, scope boundaries, deliverables, and acceptance criteria**.
> A phase may not begin until its dependencies' acceptance criteria are met and documented.

---

## Phase 0 — Project Foundation & Architecture

**Status:** ✅ Complete (2026-11-30)

### Objectives
- Inspect the repository and environment.
- Establish product, architecture, rule, report, security, and test baselines.
- Prepare a consistent blueprint for implementation.

### Deliverables
- `docs/PRODUCT_SPEC.md`
- `docs/ARCHITECTURE.md`
- `docs/DIAGNOSTIC_RULES.md`
- `docs/REPORT_SCHEMA.md`
- `docs/SECURITY_MODEL.md`
- `docs/TEST_STRATEGY.md`
- `docs/PHASE_ROADMAP.md`
- `docs/adr/` decision records
- `schemas/report.schema.json`
- `docs/examples/report.example.json`
- `AGENTS.md`, `docs/agent-context.md`, `docs/Home.md`
- Obsidian vault configuration
- Repository `.gitignore` and `opencode.json`

### Acceptance criteria
- [x] All required documents exist.
- [x] Documents are read back and checked for conflicting decisions.
- [x] Roadmap agrees with architecture.
- [x] Report schema agrees with the finding model.
- [x] Security boundaries appear consistently.
- [x] Phase 1 has enough detail to begin implementation.
- [x] No diagnostic engine implementation was introduced.
- [x] Example report validates against the schema.

### Out of scope
- Any Python package, CLI, parser, rule implementation, report generator, or test fixture.
- `SKILL.md`.
- Dependency installation.

---

## Phase 1 — Core Engine & CLI

**Status:** ✅ Complete (2026-11-30)

### Objectives
Build the deterministic execution skeleton and CLI without implementing diagnostic domains.

### Dependencies
Phase 0.

### Implemented scope
1. **Packaging**
   - `pyproject.toml` with Hatchling, `requires-python = ">=3.11"`, zero runtime dependencies,
     dev extras (`pytest`, `pytest-cov`, `jsonschema`, `ruff`, `mypy`).
   - `src/release_doctor/` package, `doctor` console script, `python -m release_doctor`.
2. **Domain model**
   - `Severity`, `Confidence`, `CheckStatus`, `FindingStatus`, `ReadinessStatus`,
     `SkipReason`, `Category`, `AuditMode`, `EngineStatus`, `CompletenessStatus`,
     `TargetSource`, `PolicyResult`, `ExitCode`.
   - `ProjectProfile`, `Finding`, `CheckResult`, `ModuleResult`, `AuditSummary`,
     `Completeness`, `Readiness`, `ReleasePolicy`, `DoctorReport`.
   - Validation invariants, deterministic finding fingerprints, stable `F-####` IDs.
3. **Engine**
   - `DiagnosticContext`, `Limits`, `Deadline`, `Redactor`.
   - `DiagnosticModule` protocol, duplicate-safe `ModuleRegistry`, deterministic
     topological ordering, error isolation, aggregation, deduplication.
   - Readiness evaluator and release-policy evaluator with tests.
4. **Rule catalog**
   - `RuleDefinition` model and `RuleCatalog`.
   - `SYS-001`–`SYS-005` engine rules.
   - `doctor rules list` / `doctor rules show <id>`.
5. **Production registry**
   - Intentionally **empty** in Phase 1. Real modules begin in Phase 2.
   - See [ADR-0012](adr/ADR-0012-empty-phase1-production-registry.md).
6. **CLI**
   - `doctor --version`, `doctor version`, `doctor --help`.
   - `doctor inspect <path> [--target]`.
   - `doctor audit <path> [--artifact] [--installer] [--target] [--verbose]`.
   - `doctor rules list|show`.
   - Exit-code mapping: `0` success, `1` reserved for policy failure, `2` input,
     `3` engine/registry failure.
7. **Serialization**
   - `DoctorReport.as_dict()` for model/schema validation only.
   - No JSON, Markdown, or HTML files are written in Phase 1 (Phase 6).
8. **Tests**
   - Unit: enums, models, registry, engine, readiness, policy, paths.
   - Integration: CLI commands, exit codes, `python -m release_doctor`.
   - Security: no target import/execution, no shell, no project modification.
   - Schema: evaluated model serialization validates against `schemas/report.schema.json`.

### Deliverables
- Working package, CLI, engine, registry, models, and tests.
- `tests/support/` test-only modules (never registered in production).
- Updated README, ARCHITECTURE, TEST_STRATEGY, AGENTS.md, and agent context.
- ADR-0012 for the empty registry and deferred report writers.

### Acceptance criteria (verified)
- [x] Editable install succeeds with both `uv` (Python 3.13) and standard `pip` (Python 3.14).
- [x] `doctor --version`, `doctor version`, `doctor --help` work.
- [x] `doctor inspect` validates and reports the selected project path.
- [x] `doctor audit` with zero production modules (the Phase 1 state) exits `0`, reports
      `INCOMPLETE`, and reports `NOT EVALUATED` readiness. It never claims `READY`.
- [x] `doctor rules list` and `doctor rules show SYS-002` work.
- [x] Invalid path/target/usage returns `2`.
- [x] 108 tests pass.
- [x] Evaluated report model validates against `schemas/report.schema.json`.
- [x] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [x] No target code is imported or executed; no shell commands run.
- [x] No report files are written.

### Out of scope
- Real fingerprinting, dependency/resource/framework/artifact/installer/security logic.
- JSON/Markdown/HTML report writers and `--format`.
- `--ci`, `--fail-on`, `--allow-incomplete` flags.
- Runtime execution.
- `SKILL.md`.

### Phase 1 implementation notes
- A normal module exception is not an engine-fatal error. It becomes `SYS-002`, `ERROR`,
  `PARTIAL` completeness, and the audit continues.
- Exit `3` is reserved for registry/engine invariant failures.
- The CLI does not apply a release policy in Phase 1; exit `1` is reserved for Phase 6.
- The report model is complete enough to validate, but no artifact is written until Phase 6.
- Only Python 3.13 was available locally; the metadata and CI plan support 3.11–3.13.

---

## Phase 2 — Project Fingerprinting & Dependency Inspection

**Status:** ✅ Complete (2026-11-30)

### Objectives
Understand the project and identify dependency-level release risks.

### Dependencies
Phase 1.

### Implemented scope
- **Parsing:** bounded `tomllib`, `configparser`, requirements, Python `ast`, setup.py
  literal extraction, Pipfile, and PyInstaller spec AST parsing. No target execution.
- **Fingerprint module:** project name, Python requirement, framework + confidence,
  packager and mode, dependency manager, build backend, entry points, target ambiguity,
  multiple-framework/manager detection, custom backend, virtualenv presence.
- **Dependency module:** declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform-marker checks, dev-dependency leakage, unpinned
  dependencies, metadata inconsistencies, native-extension notices.
- **Rules:** `PROJ-001`–`PROJ-011`, `DEP-001`–`DEP-009`, plus `SYS-005` unsupported-packager
  coverage.
- **Profile handoff:** `fingerprint` publishes `ProjectProfile` through `ModuleResult`;
  the engine updates the context for later modules and the report (ADR-0013).
- **CLI:** `doctor inspect` now prints the detected profile; `doctor audit` runs both
  production modules and lists findings.

### Deliverables
- `parsing/` package with requirements, AST, spec, and metadata parsers.
- `modules/fingerprint/` and `modules/dependencies/`.
- Updated rule catalog and `doctor rules list|show`.
- Committed fixtures: healthy PySide6, healthy Tkinter, ambiguous frameworks, dynamic
  import, dependency mismatch, Nuitka, malformed metadata.
- Unit tests for parsing, fingerprint, and dependencies; Phase 2 end-to-end audit tests.
- Updated README, ARCHITECTURE, TEST_STRATEGY, AGENTS.md, agent context, and ADR-0013.

### Acceptance criteria (verified)
- [x] Healthy PySide6 fixture with explicit target is `READY_FOR_MANUAL_VALIDATION`.
- [x] Healthy Tkinter fixture with explicit target is `READY_FOR_MANUAL_VALIDATION`.
- [x] Ambiguous PySide6/PyQt6 project produces `PROJ-006` and `REVIEW_REQUIRED`.
- [x] Dependency mismatch produces `DEP-001`, `DEP-006`, and `DEP-008`.
- [x] Dynamic imports produce `DEP-003`/`DEP-004` warnings, not confirmed missing deps.
- [x] Nuitka project produces `SYS-005` skipped and `REVIEW_REQUIRED`.
- [x] Malformed `pyproject.toml` produces `SYS-003`, `PARTIAL`, and no crash.
- [x] No target code is imported or executed; no shell commands run.
- [x] 159 tests pass; coverage is 91%.
- [x] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [x] Evaluated Phase 2 reports validate against `schemas/report.schema.json`.

### Out of scope
- Resource/path analysis, framework-specific checks, artifact inspection, installer
  inspection, security/signature inspection.
- JSON/Markdown/HTML report writers and CI flags.
- Runtime execution and `SKILL.md`.

### Phase 2 implementation notes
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

---

## Phase 3 — Static Analysis Engine (Resources & Paths)

**Status:** ⬜ Next

### Objectives
Find packaging-sensitive resource references and path assumptions.

### Dependencies
Phase 2.

### Scope
- Extract literal and dynamic resource references from Python AST and common config files.
- Resolve literal paths relative to the project root; report missing files.
- Detect `Path.cwd()`, relative `open()`, `os.getcwd()`, and similar working-directory assumptions.
- Parse PyInstaller spec AST for `datas`, `binaries`, `hiddenimports`, `pathex`, `COLLECT`/`EXE` modes.
- Compare referenced resources with declared `datas`.
- Detect one-file temporary-directory write semantics.
- Implement `RES-001`–`RES-007`.
- Add safe archive listing (no extraction) for artifact inspection groundwork.

### Deliverables
- `modules/resources/`, `parsing/iss.py` (Inno groundwork), PyInstaller spec parser.
- Fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, `broken_pyqt6` (resource portion).
- Resource rule tests.

### Acceptance criteria
- Literal missing resource → `RES-001` `FAILED`/`HIGH`.
- Dynamic path → `RES-007` `WARNING`/`LOW`, never `FAILED`.
- One-file write semantics → `RES-004`.
- Spec file is parsed, never executed (sentinel test).
- No false positives on healthy fixtures.
- Determinism and schema tests pass.

### Out of scope
- Qt/Tkinter/Flet-specific rules (Phase 4).
- Artifact manifest and PE parsing (Phase 4).
- Installer parsing (Phase 5).

---

## Phase 4 — Framework & Artifact Inspector

**Status:** ⬜ Not started

### Objectives
Validate framework-specific packaging and the actual release output.

### Dependencies
Phase 3.

### Scope
- Tkinter: Tcl/Tk data, icons, themes, asset references (`TK-001`–`TK-003`).
- PySide6/PyQt6: platform plugins, core libraries, image plugins, plugin paths, QML, translations (`QT-001`–`QT-006`).
- Flet: `flet pack` vs `flet build` detection, assets, extension warnings (`FLET-001`–`FLET-003`).
- Artifact traversal, file manifest, SHA-256, PE header parsing (machine/subsystem), expected file checks, development artifact detection (`ART-001`–`ART-008`).
- Artifact manifest writer.
- Capability-aware behavior on Linux hosts for Windows artifacts.

### Deliverables
- `modules/framework/`, `modules/artifacts/`, `parsing/pe.py`, `reporting/artifact_manifest.py`.
- All 8 framework fixtures plus `artifact_wrong_arch`, `unsigned_windows_artifact` (artifact portion).
- Framework/artifact rule tests on Windows and Linux.

### Acceptance criteria
- Missing `qwindows.dll` → `QT-001` `FAILED`/`HIGH` only when artifact is provided and imports require it.
- No Qt findings without an artifact; checks are `SKIPPED`/`INPUT_NOT_PROVIDED`.
- Tkinter missing Tcl/Tk data → `TK-001`.
- x86 executable against x64 target → `ART-002`.
- Artifact manifest hashes stable.
- Ready state is not granted on a Linux host for Windows-only checks.
- Determinism and schema tests pass.

### Out of scope
- Installer inspection and signature verification (Phase 5).
- Runtime launch.
- macOS/Linux artifact deep checks.

---

## Phase 5 — Security & Distribution Inspector

**Status:** ⬜ Not started

### Objectives
Prevent secret leakage and verify Windows distribution security facts.

### Dependencies
Phase 4.

### Scope
- Secret detection and redaction (`SEC-001`–`SEC-005`).
- Sensitive/development artifact detection in project and release.
- Authenticode verification via SignTool/WinVerifyTrust when available (`SEC-006`–`SEC-010`).
- Certificate validity, signer identity, timestamp checks.
- SmartScreen guidance (`SEC-011`, informational, never a pass/fail claim).
- Inno Setup static parser and installer checks (`INST-001`–`INST-008`).
- NSIS/MSI detection-only behavior.

### Deliverables
- `modules/security/`, `modules/installer/`, `io/redaction.py`, `parsing/iss.py`.
- Fixtures: `secret_leak`, `installer_overwrite`, `signed_valid_artifact`, `expired_certificate`, `unsigned_windows_artifact`.
- Redaction and signature test suites.

### Acceptance criteria
- No raw secret appears in JSON, Markdown, logs, or stderr.
- Private key → `SEC-001` `CRITICAL`/`HIGH`; API-key pattern → `SEC-003` `HIGH`/`MEDIUM`.
- Unsigned Windows exe → `SEC-006`; invalid signature → `SEC-007`.
- SignTool absent → `SKIPPED`/`CAPABILITY_UNAVAILABLE`; readiness ≤ `REVIEW_REQUIRED`.
- Inno Setup `[Run]` is never executed.
- SmartScreen is never reported as trusted/untrusted; only guidance.
- Security and schema tests pass.

### Out of scope
- Signing or timestamping.
- Installer compilation.
- Runtime execution.

---

## Phase 6 — Reporting & CI/CD Integration

**Status:** ⬜ Not started

### Objectives
Make the product usable in automation and present findings professionally.

### Dependencies
Phase 5.

### Scope
- Finalize JSON schema `1.0` (or bump if needed) and schema tests.
- Markdown release checklist.
- HTML executive report (self-contained, no external assets, escaped).
- `release-doctor.toml` configuration: fail-on, required checks, excludes, limits.
- `--ci` behavior, policy evaluation, exit codes.
- Artifact manifest integration.
- Report determinism and redaction across all formats.
- Optional GitHub Actions example (documentation only).

### Deliverables
- `reporting/json_report.py`, `markdown_report.py`, `html_report.py`.
- `docs/CI.md` (usage examples) and updated `REPORT_SCHEMA.md`.
- Policy/config tests and format-parity tests.

### Acceptance criteria
- All three formats agree on findings and counts.
- Every generated report validates against the schema.
- CI exit-code matrix passes.
- Incomplete audit fails by default; `--allow-incomplete` is explicit.
- HTML contains no unescaped project content and no external resources.
- Config precedence is documented and tested.

### Out of scope
- Runtime testing.
- SKILL.md.
- Hosted dashboards or telemetry.

---

## Phase 7 — Runtime Smoke Testing (Optional, V1.1)

**Status:** ⬜ Deferred (not V1)

### Objectives
Optionally verify that an approved executable starts on the current machine.

### Dependencies
Phase 6. Requires a separate go/no-go review because it introduces execution.

### Scope
- `doctor smoke-test <exe> --approve-execution`.
- Startup timeout, exit-code capture, bounded stdout/stderr, crash detection.
- Process-tree termination.
- Temporary working directory and sanitized environment.
- `RUN-001`–`RUN-004`.
- Report section that explicitly denies clean-machine claims.

### Deliverables
- `runtime/smoke.py`, CLI command, fixtures with intentionally crashing executables.
- Security review and approval tests.

### Acceptance criteria
- `doctor audit` never launches anything.
- Smoke test requires explicit approval; CI requires an explicit approval flag.
- Timeout kills the process tree.
- Captured output is redacted and bounded.
- Report states that a successful launch is not clean-machine validation.
- No sandbox claim.

### Out of scope
- VM orchestration, network isolation, registry isolation.
- Automated repair.

### Decision
Deferred to V1.1 per [ADR-0009](adr/ADR-0009-runtime-test-separation.md). V1 ships without runtime execution.

---

## Phase 8 — Testing, Documentation & SKILL.md

**Status:** ⬜ Not started

### Objectives
Harden the release and package it for Agensi distribution.

### Dependencies
Phases 1–6 (and Phase 7 if V1.1 is included).

### Scope
- Complete fixture matrix and regression suite.
- Cross-platform CI (Windows + Linux; Python 3.11–3.13).
- Performance pass on large projects.
- Security review against [SECURITY_MODEL.md](SECURITY_MODEL.md#11-security-acceptance-criteria).
- User documentation: README, CLI reference, troubleshooting, limitations.
- `SKILL.md` orchestrating the CLI (not reimplementing checks).
- Bundled scripts layout compatible with Agensi packaging.
- Versioning and release checklist.

### Deliverables
- `SKILL.md`.
- `README.md` finalized.
- `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`.
- Release workflow and artifacts.
- Final test report.

### Acceptance criteria
- Full test matrix green on Windows and Linux.
- Quality targets in [TEST_STRATEGY.md](TEST_STRATEGY.md#10-quality-targets) met or deviations documented.
- `SKILL.md` examples produce the documented output.
- No unsupported claim appears in marketing or docs.
- Install from a clean environment works.
- Security acceptance checklist complete.

### Out of scope
- New diagnostic domains.
- V2/V3 platform support.

---

## Cross-phase rules

1. **No phase skipping.** A later phase may add only the domains it owns.
2. **Docs are updated in the same phase as behavior.** A stale document is a defect.
3. **Rule IDs are permanent.** New rules are appended.
4. **Schema changes follow [REPORT_SCHEMA.md](REPORT_SCHEMA.md#14-versioning-strategy).**
5. **Every phase ends with:** tests, determinism check, schema validation, security check, docs update, and a short completion report.
6. **No phase may introduce target execution** except Phase 7, and only behind explicit approval.
7. **No phase may weaken readiness honesty** to make a fixture pass.

---

## Phase dependency graph

```mermaid
flowchart LR
    P0["Phase 0<br/>Foundation"] --> P1["Phase 1<br/>Engine & CLI"]
    P1 --> P2["Phase 2<br/>Fingerprint & Deps"]
    P2 --> P3["Phase 3<br/>Resources"]
    P3 --> P4["Phase 4<br/>Framework & Artifacts"]
    P4 --> P5["Phase 5<br/>Security & Installer"]
    P5 --> P6["Phase 6<br/>Reporting & CI"]
    P6 --> P7["Phase 7<br/>Runtime (V1.1 optional)"]
    P6 --> P8["Phase 8<br/>Hardening & SKILL.md"]
    P7 -. optional .-> P8
    P2 --> P8
    P3 --> P8
    P4 --> P8
    P5 --> P8
```

---

## Recommended next step

Begin **Phase 3 — Static Analysis Engine (Resources & Paths)**:

1. Read the Phase 3 scope and `RES-*` rules.
2. Add bounded source/config resource-reference extraction.
3. Implement literal path resolution and missing-resource checks.
4. Implement working-directory assumptions and one-file temporary-path checks.
5. Parse PyInstaller `datas`/`binaries` and compare with referenced resources.
6. Add resource fixtures and tests.
7. Register the `resources` module in `build_default_registry()`.

Do not implement framework, artifact, installer, security, reporting, or runtime features
in Phase 3.
