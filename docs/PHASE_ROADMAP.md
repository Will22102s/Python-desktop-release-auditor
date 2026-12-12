# Phase Roadmap — Python Desktop Release Auditor

- **Status:** Phases 0–6 and 8 complete; Phase 7 deferred (V1.1); V1.1 Phase 0 planning,
  Phases 1–4 complete
- **Version:** 0.6
- **Date:** 2026-12-05 (V1.1 planning note added 2026-12-08; Phase 1 record 2026-12-09;
  Phase 2 record 2026-12-10; Phase 3 record 2026-12-11; Phase 4 record 2026-12-12)
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [TEST_STRATEGY.md](TEST_STRATEGY.md)

> This document is the authoritative source for **phase order, scope boundaries, deliverables, and acceptance criteria**.
> A phase may not begin until its dependencies' acceptance criteria are met and documented.

> **V1.1 remediation:** The evidence-based V1.1 Phase 0 plan and the Phase 1/Phase 2/Phase 3/
> Phase 4 completion records are in [phases/V1_1_ROADMAP.md](phases/V1_1_ROADMAP.md). Phase 1
> correctness fixes, Phase 2 provisioning hardening, Phase 3 coverage-aware artifact
> inspection, and Phase 4 target coverage/policy are implemented. The plan does
> not change the V1 phase order or authorize Phase 7 runtime execution. Use its acceptance
> criteria alongside this roadmap.

> **Knowledge infrastructure:** `AGENTS.md`, the Obsidian vault navigation, and the
> project-scope Graphify integration were verified on 2026-12-01 and strengthened on
> 2026-12-05 to make Obsidian/Graphify synchronization mandatory. Phase 8 is complete;
> Phase 7 remains deferred to V1.1. See the repository status and development workflow
> notes for the current verified state.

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
- **Fingerprint module:** project name, version, Python requirement, local project
  interpreter, framework + confidence + alternatives, packager/mode/confidence,
  dependency manager/confidence, build backend/confidence, ranked entry-point candidates,
  target inference, detection evidence, bounded scan metadata, conflicts, ambiguities,
  multiple-framework/manager/packager detection, custom backend, virtualenv presence.
- **Dependency module:** declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform-marker checks, dev-dependency leakage, unpinned
  dependencies, metadata inconsistencies, native-extension notices.
- **Rules:** `PROJ-001`–`PROJ-011`, `DEP-001`–`DEP-009`, plus `SYS-005` unsupported-packager
  coverage.
- **Profile handoff:** `fingerprint` publishes `ProjectProfile` through `ModuleResult`;
  the engine updates the context for later modules and the report (ADR-0013).
- **CLI:** `doctor inspect` prints project, Python, dependency-management, build-backend,
  packaging, framework, entry-point, environment, and scan sections with confidence and
  evidence; `--verbose` shows evidence detail; `--exclude` skips named directories;
  `--target` overrides inference. `doctor audit` runs both production modules and lists
  findings.

### Deliverables
- `parsing/` package with requirements, AST, spec, and metadata parsers.
- `modules/fingerprint/` and `modules/dependencies/`.
- Updated rule catalog and `doctor rules list|show`.
- Committed fixtures: healthy PySide6, healthy Tkinter, ambiguous frameworks, dynamic
  import, dependency mismatch, Nuitka, malformed metadata, setuptools, Poetry, uv,
  Hatchling, Flit, PDM, PyQt6, Flet, dependency-only PyInstaller, OS classifier,
  nested projects, false-positive sources, empty project, and a conflicting
  managers/frameworks/entry-points project.
- Unit tests for parsing, structure, fingerprint, and dependencies; CLI fingerprinting
  output, evidence, target inference, exclusion, and scan-boundary tests; Phase 2
  end-to-end audit tests.
- Updated README, ARCHITECTURE, PRODUCT_SPEC, REPORT_SCHEMA, TEST_STRATEGY, AGENTS.md,
  agent context, ADR-0013, and ADR-0014.

### Acceptance criteria (verified)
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
- [x] Conflicting Poetry/uv/pip, PySide6/PyQt6, and `main.py`/`app.py` evidence produces
      no primary manager or framework and keeps both entry-point candidates.
- [x] Symlinked source is skipped; invalid Python source is recorded, not fatal.
- [x] 196 tests pass; coverage is measured in the completion report.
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

**Status:** ✅ Complete (2026-12-03)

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

### Implemented (2026-12-03)
- `modules/resources/`: `ResourcesModule` with `RES-001`–`RES-007` checks.
- `parsing/resource_paths.py`: AST resource-reference detection and a bounded path
  evaluator with explicit bases.
- `parsing/pyinstaller_spec.py`: static `Analysis`/`EXE`/`COLLECT` extraction for entry
  scripts, `datas`, `binaries`, `hiddenimports`, `pathex`, hooks, excludes, collection
  calls, and unresolved expressions.
- `parsing/archive.py`: safe ZIP/TAR listing without extraction.
- `parsing/iss.py`: Inno Setup text groundwork.
- Fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, `broken_pyqt6`,
  `healthy_resources`, `dynamic_resource_path`, `onefile_meipass_write`.
- Registered `resources` in `build_default_registry()`.
- ADR-0015 documents path resolution and PyInstaller static-analysis decisions.

### Acceptance evidence
- Literal missing resource → `RES-001` `FAILED`/`HIGH`: verified by
  `test_missing_literal_resource_is_failed_high` and the `missing_literal_resource` audit.
- Dynamic path → `RES-007` `WARNING`/`LOW`, never `FAILED`: verified by
  `test_dynamic_path_is_warning_not_missing` and the `dynamic_resource_path` audit.
- One-file write semantics → `RES-004`: verified by `test_onefile_write_is_reported`.
- Spec file is parsed, never executed: verified by `test_spec_is_never_executed` and the
  security sentinel test.
- No false positives on healthy fixtures: `healthy_resources` has zero `RES-*` findings
  and is `READY_FOR_MANUAL_VALIDATION`.
- Determinism and schema tests pass: Phase 3 integration tests compare projections and
  validate `DoctorReport.as_dict()`.
- No target code is imported or executed; no shell commands run: existing no-execution
  tests plus the spec sentinel test.
- Verification on 2026-12-03: `282 passed`; coverage `91%` (4134 statements, 382 missed);
  `ruff check` and `ruff format --check` clean; `mypy src` clean (47 files);
  `doctor 0.1.0`.

---

## Phase 4 — Framework & Artifact Inspector

**Status:** ✅ Complete (2026-12-03)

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

### Implemented scope
- `modules/framework/`: `FrameworkModule` with `QT-001`–`QT-006`, `TK-001`–`TK-003`,
  and `FLET-001`–`FLET-003`.
- `modules/artifacts/`: `ArtifactsModule` with `ART-001`–`ART-008`, expected-executable
  resolution from PyInstaller `EXE(name=...)`/`COLLECT(name=...)`, PE machine/subsystem
  checks, runtime-DLL checks, development-artifact detection, empty-directory and
  large-file observations, Windows version-resource checks, and layout checks.
- `parsing/framework_usage.py`: AST-based Qt/Tk/Flet API and literal-path detection with
  import aliases and simple instance-type tracking; `pyproject.toml` Flet build and asset
  configuration; extension package detection; parse errors recorded without crashing.
- `parsing/artifact.py`: bounded, symlink-safe release-tree inventory; development
  directories are recorded but not traversed; empty-directory detection.
- `parsing/pe.py`: read-only PE header and resource-directory parsing with `struct`; no
  load, import, map, or execution.
- `reporting/artifact_manifest.py` and `schemas/artifact-manifest.schema.json`: sorted,
  SHA-256 manifest with explicit completeness and warnings.
- Extended `parsing/pyinstaller_spec.py` with `EXE`/`COLLECT` name extraction.
- Registered `framework` and `artifacts` in `build_default_registry()`; five production
  modules now run in deterministic order.
- Rule catalog version `2026.12.1`.

### Deliverables
- `modules/framework/`, `modules/artifacts/`, `parsing/pe.py`, `parsing/artifact.py`,
  `parsing/framework_usage.py`, `reporting/artifact_manifest.py`.
- Framework fixtures: `healthy_tkinter`, `broken_tkinter`, `healthy_pyside6`,
  `broken_pyside6`, `healthy_pyqt6`, `broken_pyqt6`, `healthy_flet`, `broken_flet`.
- Artifact fixtures: `healthy_pyside6`, `broken_pyside6`, `healthy_pyqt6`,
  `broken_pyqt6`, `healthy_tkinter`, `broken_tkinter`, `healthy_resources`,
  `artifact_wrong_arch`, `unsigned_windows_artifact`, and `no_version_info`.
- Unit, integration, security, determinism, manifest-schema, and CLI tests.
- ADR-0016 and updates to the architecture, rules, schema, security, test, status, and
  agent-context documents.

### Acceptance evidence
- Missing `qwindows.dll` → `QT-001` `FAILED`/`HIGH` only when an artifact is provided and
  imports require it: verified by `test_missing_platform_plugin_is_failed_high`,
  `test_broken_pyside6_missing_platform_plugin`, and the `broken_pyside6` audit.
- No Qt findings without an artifact; checks are `SKIPPED`/`INPUT_NOT_PROVIDED`: verified
  by `test_no_artifact_skips_qt_checks_without_findings` and
  `test_qt_project_without_artifact_skips_qt_checks`.
- Tkinter missing Tcl/Tk data → `TK-001`: verified by
  `test_missing_tcl_tk_data_and_icon_are_reported` and the `broken_tkinter` audit.
- x86 executable against x64 target → `ART-002`: verified by
  `test_wrong_architecture_is_failed_high` and the `artifact_wrong_arch` audit.
- Artifact manifest hashes stable: verified by `test_manifest_hashes_are_stable`,
  `test_manifest_writer_is_atomic_and_deterministic`, and the manifest schema test.
- Ready state is not granted on a Linux host for Windows-only checks: `ART-007` is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` on Linux, verified by
  `test_linux_host_does_not_grant_ready_for_windows_only_check`.
- Determinism and schema tests pass: Phase 4 integration tests compare projections and
  validate `DoctorReport.as_dict()`; manifest tests validate the manifest schema.
- No target code is imported or executed; no shell commands run: existing security tests
  plus `test_audit_does_not_execute_release_artifact` and the artifact symlink test.
- Verification on 2026-12-03: `378 passed`; coverage `91%` (5324 statements, 493 missed);
  `ruff check` and `ruff format --check` clean; `mypy src` clean (56 files);
  `doctor 0.1.0`.

### Out of scope
- Installer inspection and signature verification (Phase 5).
- Runtime launch.
- macOS/Linux artifact deep checks.
- JSON/Markdown/HTML report writers, report `artifacts` population, and CI flags
  (Phase 6).
- `SKILL.md` (Phase 8).

### Phase 4 implementation notes
- An audit without `--artifact` is now at most `REVIEW_REQUIRED`; artifact coverage is a
  required part of a release audit.
- Qt and Tkinter artifact checks are Windows-first. A non-Windows target makes them
  `NOT_APPLICABLE`, not passed.
- `ART-007` is Windows-host-only in V1; a Linux host cannot grant
  `READY_FOR_MANUAL_VALIDATION` for a Windows artifact.
- Flet `flet build` is detected and reported as `SKIPPED`/`UNSUPPORTED_PACKAGER`;
  `flet pack` is partial and checks declared assets and extension packages.
- Artifact traversal records `.git`, `.venv`, caches, and similar directories without
  descending into them; the manifest marks such an inventory incomplete.
- PE parsing reads headers and resource directories only. No executable is launched.
- The report `artifacts` field remains `null` until Phase 6 writes the manifest and
  populates the summary.

---

## Phase 5 — Security & Distribution Inspector

**Status:** ✅ Complete (2026-12-04)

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
- `modules/security/`, `modules/installer/`, `io/redaction.py`, `parsing/secrets.py`,
  `parsing/authenticode.py`, `parsing/iss.py`.
- Fixtures: `secret_leak`, `installer_overwrite`, `signed_valid_artifact`,
  `expired_certificate`, `nsis_project`, `unsigned_windows_artifact`, and the
  `signed_windows_artifact`/`expired_certificate` artifact placeholders.
- Redaction, signature, installer, determinism, and schema test suites.
- ADR-0017.

### Implemented scope
- `modules/security/`: bounded project and artifact secret scanning, release-only database
  and debug-artifact checks, static certificate-table inspection, capability-gated
  `signtool verify`, signer/timestamp checks, and SmartScreen guidance.
- `modules/installer/`: static Inno Setup checks `INST-001`–`INST-007`, NSIS/WiX/MSI
  detection `INST-008`, and auto-discovery of `.iss` under the project root.
- `io/redaction.py`: `PatternRedactor` and shared private-key/token/assignment patterns.
- `parsing/secrets.py`: credential file classification and redacted text scanning.
- `parsing/authenticode.py`: `SignatureInfo`, `SigntoolVerifier`, and conservative output
  parsing.
- `parsing/iss.py`: quote-aware parameters, positional `Source`, and section/directive
  helpers.
- `parsing/pe.py`: certificate-table directory size and `has_signature`.
- `modules/support.py`: shared executable selection used by the artifact and security
  modules.
- Seven production modules in the registry; rule catalog version `2026.12.2`.

### Acceptance evidence
- No raw secret appears in JSON, CLI stdout, or stderr: verified by
  `test_secret_leak_report_never_contains_the_value`,
  `test_cli_audit_never_prints_secret_values`, and
  `test_report_dict_never_contains_secret_values`.
- Private key → `SEC-001` `CRITICAL`/`HIGH`; provider token → `SEC-003` `HIGH`/`MEDIUM`:
  verified by `test_private_key_block_is_critical`,
  `test_provider_token_is_detected_without_value`, and the `secret_leak` audit.
- Unsigned Windows exe → `SEC-006`; invalid signature → `SEC-007`; expired certificate →
  `SEC-008`: verified by `test_unsigned_artifact_is_high`,
  `test_invalid_signature_is_critical`, `test_expired_certificate_is_high`, and the
  `unsigned_windows_artifact` audit.
- SignTool absent → `SKIPPED`/`CAPABILITY_UNAVAILABLE`; readiness ≤ `REVIEW_REQUIRED`:
  verified by `test_signed_artifact_without_verifier_is_skipped` and
  `test_signed_artifact_without_verifier_requires_review`.
- Inno Setup `[Run]` is never executed: verified by
  `test_installer_run_section_is_never_executed` and
  `test_audit_does_not_run_installer_sections`.
- SmartScreen is never reported as trusted/untrusted: verified by
  `test_smartscreen_is_not_applicable`.
- Unreadable installer → `SYS-003`/`ERROR`, not a crash: verified by
  `test_unreadable_installer_is_an_error_not_a_crash`.
- Determinism and schema tests pass: `test_phase5_audit_is_deterministic`,
  `test_security_results_are_deterministic`, and Phase 5 schema validation.
- Verification on 2026-12-04: `454 passed`; coverage `91%` (6113 statements, 544 missed);
  `ruff check` and `ruff format --check` clean; `mypy src` clean (62 files);
  `doctor 0.1.0`.

### Out of scope
- Signing or timestamping.
- Installer compilation.
- Runtime execution.
- Report writers and CI flags (Phase 6).

---

## Phase 6 — Reporting & CI/CD Integration

**Status:** ✅ Complete (2026-12-05)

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

### Implemented scope
- `reporting/json_report.py`, `markdown_report.py`, `html_report.py`: JSON is
  authoritative; Markdown and HTML render the same evaluated `DoctorReport`.
- `reporting/output.py`: fixed filenames, format selection, atomic writes, and overwrite
  refusal without `--force`.
- `reporting/sanitize.py`: recursive redaction before JSON serialization.
- Artifact manifest integration: `artifact-manifest.json` is written and
  `report.artifacts` is populated when an artifact is supplied and output is enabled.
- `cli/config.py`: `release-doctor.toml` policy, scan excludes, and limits with
  CLI > config > defaults precedence; unknown keys exit `2`.
- CLI: `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`,
  `--format`, `--force`, and `--config`. Policy is evaluated for every audit.
- `docs/CI.md`, updated `REPORT_SCHEMA.md`, `ARCHITECTURE.md`, `DIAGNOSTIC_RULES.md`,
  `SECURITY_MODEL.md`, and `TEST_STRATEGY.md`.
- ADR-0018 records output opt-in, overwrite policy, CI/HTML behavior, and config
  precedence.

### Acceptance evidence
- All three formats agree on findings and counts: verified by
  `test_all_formats_agree_on_findings` and `test_output_writes_all_formats_and_valid_json`.
- Every generated report validates against the schema: verified by
  `test_json_report_is_deterministic_and_schema_valid`,
  `test_output_writes_all_formats_and_valid_json`, and the artifact-manifest schema test.
- CI exit-code matrix passes: verified by `test_exit_code_matrix`,
  `test_config_allow_incomplete_can_pass_incomplete_audit`, and
  `test_required_check_failure_fails_policy`.
- Incomplete audit fails by default; `--allow-incomplete` is explicit: verified by policy
  unit tests and the Phase 6 integration matrix.
- HTML contains no unescaped project content and no external resources: verified by
  `test_html_report_is_self_contained_and_escaped` and
  `test_markdown_escapes_raw_html`.
- Config precedence is documented and tested: `test_cli_fail_on_overrides_config`,
  `test_cli_required_check_replaces_configured_list`, and config unit tests.
- No raw secret appears in any format: verified by
  `test_secret_redaction_across_all_formats` and writer-level redaction tests.
- Plain audit remains read-only: verified by `test_plain_audit_does_not_write_output` and
  the existing no-modification security test.
- Verification on 2026-12-05: `511 passed`; coverage `91%` (6704 statements, 587 missed);
  `ruff check` and `ruff format --check` clean; `mypy src` clean (68 files);
  `doctor 0.1.0`.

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

**Status:** ✅ Complete (2026-12-05)

### Objectives
Harden the release and package it for Agensi distribution.

### Dependencies
Phases 1–6 (and Phase 7 if V1.1 is included). Phase 7 remains deferred, so Phase 8 ships
the V1 static-only product.

### Scope
- Complete fixture matrix and regression suite.
- Cross-platform CI (Windows + Linux; Python 3.11–3.13).
- Performance pass on large projects.
- Security review against [SECURITY_MODEL.md](SECURITY_MODEL.md#11-security-acceptance-criteria).
- User documentation: README, CLI reference, troubleshooting, limitations.
- `SKILL.md` orchestrating the CLI (not reimplementing checks).
- Bundled scripts layout compatible with Agensi packaging.
- Versioning and release checklist.

### Implemented scope
- `.github/workflows/ci.yml`: Linux + Windows, Python 3.11–3.13, lint, format, type check,
  tests, security invariants, CLI smoke tests, a static audit smoke test, a security job,
  and a clean-install package job.
- `.github/workflows/release.yml`: tag-triggered sdist/wheel build, `twine check`,
  Windows/Linux wheel verification, and GitHub release publication.
- `scripts/doctor.py`: bundled launcher; `scripts/check_security_invariants.py`: static
  release gate; `scripts/benchmark_large_project.py`: deterministic performance harness.
- `SKILL.md`: Agensi orchestration contract that runs the CLI and interprets the
  authoritative JSON report.
- `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`, `docs/RELEASING.md`, and
  `docs/security/PHASE_8_SECURITY_REVIEW.md`.
- ADR-0019 records the bundle layout and the skill/CLI boundary.
- Phase 8 packaging tests cover the launcher, skill structure, workflow matrix, document
  links, security invariants, and the benchmark harness.

### Deliverables
- `SKILL.md`.
- `README.md` finalized.
- `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`, `docs/RELEASING.md`.
- Release workflow and artifacts.
- Final test report in the internal Phase 8 record.

### Acceptance evidence
- Full test matrix is committed for Windows and Linux, Python 3.11–3.13; the local Linux
  run is `538 passed`. Windows/3.11/3.12 remain CI evidence, not local claims.
- Quality targets are met or documented: 91% line coverage, 100% schema-valid generated
  reports, no unredacted secrets, no target execution, and a recorded performance pass
  (500 modules in ~0.80 s median wall; 2000 modules in ~2.23 s median wall).
- `SKILL.md` examples use the real CLI flags, report filenames, exit codes, and readiness
  vocabulary; the packaging test asserts the skill contains no rule implementation.
- No unsupported claim appears in the skill, README, or release documentation; the
  limitations are consolidated in [LIMITATIONS.md](LIMITATIONS.md).
- Clean install from a fresh virtual environment succeeds: `pip install .`,
  `doctor --version` (`doctor 0.1.0`), and a static audit with exit `0` and a written
  report. `python -m build` + `twine check` pass for the wheel and sdist.
- Security acceptance checklist is complete and mapped to evidence in
  [docs/security/PHASE_8_SECURITY_REVIEW.md](security/PHASE_8_SECURITY_REVIEW.md).
- Verification on 2026-12-05: `538 passed`; coverage `91%` (6704 statements, 587 missed);
  Ruff check/format clean; Mypy clean (68 files); `doctor 0.1.0`.
- Post-phase V1 release preparation (2026-12-05) set the application version to `1.0.0`,
  curated the distributions, and raised the suite to 548 tests; the Windows path
  normalization later raised it to 567; the product rebranding raised it to 571. See the
  internal status record,
  [ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md), and
  [ADR-0021](adr/ADR-0021-posix-project-relative-paths.md).

### Out of scope
- New diagnostic domains.
- V2/V3 platform support.
- Runtime execution (V1.1/Phase 7; ADR-0009 remains in force).

---

## Post-V1 — Product identity (2026-12-05)

The public product is **Python Desktop Release Auditor** (short name **Release Auditor**).
This is a branding and documentation change; the diagnostic scope, version `1.0.0`, CLI
`doctor`, import package `release_doctor`, rule IDs, configuration, and report contract are
unchanged. The distribution name is unchanged; the GitHub repository is now
`Will22102s/Python-desktop-release-auditor`. See
[ADR-0022](adr/ADR-0022-product-rebranding-and-stable-identifiers.md).

---

## Cross-phase rules

1. **No phase skipping.** A later phase may add only the domains it owns.
2. **Docs are updated in the same phase as behavior.** A stale document is a defect.
3. **Rule IDs are permanent.** New rules are appended.
4. **Schema changes follow [REPORT_SCHEMA.md](REPORT_SCHEMA.md#14-versioning-strategy).**
5. **Every phase ends with the `AGENTS.md` Phase completion checklist:** tests and
   verification, determinism/schema/security checks, architecture and Obsidian updates,
   ADRs where needed, Graphify refresh/verification when structure changed,
   `CURRENT_STATUS.md`, and an honest completion report.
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

V1 (Phases 0–6 and 8) is complete. Phase 7 remains deferred to V1.1 by
[ADR-0009](adr/ADR-0009-runtime-test-separation.md).

For V1.1, do not start runtime execution without:

1. An explicit go/no-go decision recorded in a superseding ADR.
2. The approval gates in [SECURITY_MODEL.md §7](SECURITY_MODEL.md#7-runtime-smoke-testing-v11-only).
3. Process-tree termination, sanitized environment, bounded redacted output, and
   no-clean-machine-claim tests.

Until then, the next work is maintenance: fix verified false positives with fixtures,
keep the dependency allowlist current, and keep the documentation synchronized.

Do not add new diagnostic domains or runtime execution without a phase decision.
