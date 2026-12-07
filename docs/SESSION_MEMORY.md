# Session Memory — Phase 8 Completion and Handoff

- **Date:** 2026-12-07
- **Phase:** Phase 8 complete; V1 feature-complete
- **Next phase:** none scheduled. Phase 7 (runtime smoke test) remains deferred to V1.1.
- **Repository:** `Will22102s/Python-desktop-release-auditor`
- **Local path:** local checkout (absolute path intentionally omitted)
- **Git state:** Phase 2–8 work through `1a14dc0`; the product rebranding and the engine
  regression fixes are committed through `d39dd98`. The offline bundle, manifest, verifier,
  sanitizer, and provisioning-hardening changes are committed locally on `main` and not yet
  pushed; the pinned public revision does not contain them.

This note is the durable handoff for a fresh session. It records what changed, what was
verified, what is still uncertain, and where the phase prompts are archived.

## Offline bundle and provisioning hardening (2026-12-07, committed locally)

`SKILL.md` is canonical and pins the immutable full commit
`d39dd988efdc314234e1d329e03ffc9346fadc8a` (the current public `main`). The multi-file
bundle is now the preferred restricted/offline path; standalone provisioning is the
network-dependent fallback.

- `engine-manifest.json` (`manifest_version` `1`) records the product, engine version, full
  Git revision, `source_tree` (`clean`/`modified`), required files, and a SHA-256 hash and
  byte size for every other bundle file. The manifest excludes itself. It is an integrity
  and consistency record, not a signature or publisher authentication.
- `scripts/verify_engine.py` checks the manifest format, product, pinned revision, required
  files, every hash, the verifier hash, and rejects unlisted, symlinked, special, escaping,
  or non-regular entries. The same verifier is embedded byte-for-byte in the Bash and
  PowerShell bootstraps.
- Bundle discovery uses `AUDITOR_BUNDLE_DIR`, `<auditor-home>/bundle`, and the documented
  per-user Agensi/Claude/OpenCode/Codex skill roots. It never searches the inspected
  project or the current working directory and never executes a project `doctor.py`.
- The generated runner re-verifies the manifest, revision, hashes, verifier hash,
  interpreter, and launcher version before every audit. A failed check is
  `ENGINE_INVALID code=20`.
- `scripts/sanitize_git_error.py` is the canonical fail-closed sanitizer, embedded
  byte-for-byte in both bootstraps. It masks URL credentials, redacts authorization and
  token/password/secret assignments, removes known token shapes, replaces the home
  directory with `~`, strips control characters, and truncates the line. If it fails, the
  detail is empty and only the generic classification is reported; raw Git output is never
  printed.
- POSIX staging uses `mktemp -d`; Windows uses an exclusive random GUID directory. The
  bootstrap never pre-deletes a guessed path and removes only the directory it created. The
  temporary Git error log is removed on success and failure.
- The POSIX block requires Bash 3.2+ and fails with `PROVISION_FAILED code=17` under `sh`.
  Provisioning codes are `10`–`17`; runner failures are `20`.
- Tests: `tests/integration/test_skill_bootstrap.py` covers the pinned clone, offline cache
  reuse, unrelated/modified/different-revision/unexpected-origin caches, missing Git,
  unreachable repository, missing revision, valid bundle with no Git call, a real offline
  bundle audit that writes a JSON report through the actual engine, DNS failure with no
  report, tampered/unlisted/missing-manifest/wrong-revision bundles, verifier and bundle
  tampering after provisioning, fail-closed sanitization, a separate-shell runner
  invocation, a pre-existing predictable temporary directory, and pin/sanitizer/verifier
  consistency. The full suite is 626 passed, 1 skipped (`pwsh` clone test), 92% coverage.
  `test_release_packaging.py` builds the real bundle, checks every manifest hash, and runs
  the verifier.
- A relative `--output` path is resolved against the audited project root, not the current
  working directory. This is existing Phase 6 behavior; it is documented in `docs/CLI.md`,
  `docs/CI.md`, `docs/REPORT_SCHEMA.md`, `docs/ARCHITECTURE.md`, and `README.md`, with a
  regression test in `tests/integration/test_phase6_reporting.py`. Use an absolute path when
  reports must go elsewhere.
- The local verification bundle was built from the committed tree; its manifest records
  `source_tree: "clean"` and `engine_revision` `d39dd98`. It is not a tagged release
  artifact.
- Windows PowerShell is statically checked on this Linux host; the PowerShell clone test
  runs when `pwsh` is present. Do not claim local Windows execution from this host.

## Engine regression fixes (2026-12-06, committed in `d39dd98`)

- `INST-002` now checks `[Dirs]` and `[Files]` destinations with case-insensitive,
  separator-normalized user-data segments (`userdata`, `user_data`, `user-data`, `appdata`,
  `saves`, and related names).
- `INST-004` detects whole-`{app}` uninstall deletion only when user-data paths exist and
  includes them in evidence.
- `DEP-006` flags a maintained catalog of development tools (`pytest`, `mypy`, `black`,
  `ruff`, `coverage`, and related tools) declared for production and imported by
  first-party source or listed as PyInstaller hidden imports. A declaration alone is not a
  finding.
- `summary.failed_modules` counts completed modules with at least one failed check; it is
  not an engine-error count. A dedicated engine test covers this.
- These fixes are in the pinned public revision; the standalone pin and the bundle include
  them.

## Product rebranding (2026-12-05)

The public identity is **Python Desktop Release Auditor** (short name **Release Auditor**),
with the tagline "Audit your Python desktop application before it reaches your users" and
the positioning "Security. Dependencies. Packaging. Release readiness."

- Updated the README, `SKILL.md`, active product documentation, CLI banners, report display
  strings, schema titles, package display metadata, and the Agensi bundle directory.
- Stable identifiers remain `python-desktop-release-doctor` (distribution), `doctor` (CLI),
  `release_doctor` (import), `release-doctor.toml` (config), the report filenames, rule
  IDs, report schema `1.0`, schema `$id`, and `tool.name` (ADR-0022).
- Licensing: the owner adopted the MIT License; the root `LICENSE` is authoritative and
  the package metadata, README, and docs agree (ADR-0023).
- Historical ADRs, phase records, and prompt archives keep the previous name where it is
  historically accurate.
- Rebranding-pass verification (2026-12-05): 578 tests, 92% coverage, Ruff check/format
  clean (194 files), Mypy clean (69 source files), security invariants OK, `doctor 1.0.0`,
  sdist/wheel `twine check` PASSED, clean wheel install works, and the 121-file bundle
  launcher runs without bytecode caches. Current counts are in the canonical-state table in
  §2 (`626 passed, 1 skipped`).

## Windows CI path normalization (2026-12-05)

Windows matrix jobs failed because some producers stored project-relative paths with
`str(path.relative_to(root))` (backslashes on Windows) while others used `.as_posix()`.
The same file could appear twice, for example `src/acme_notes/main.py` from a declared
entry point and `src\acme_notes\main.py` from the source scan, so deduplication and sorting
differed from Linux.

- Added `src/release_doctor/io/paths.py` with `relative_posix_path()` and
  `normalize_relative_path()`; absolute POSIX, drive, and UNC paths are preserved.
- Normalized fingerprint entry points/source scans, nested projects, `files_present`,
  requirement sources, spec/Inno Setup/archive file labels, artifact inventory, scan
  warnings, parse-error labels, and framework/Flet configuration warnings before
  deduplication, sorting, or storage.
- Consolidated the duplicated `_relative(...).as_posix()` helpers in security, installer,
  framework usage, and artifact parsing onto the shared utility.
- `ast.parse` receives the POSIX relative filename, so syntax-error text cannot leak a
  host-native absolute path into `parse_errors`/`spec_errors`.
- Installer directive text such as `Source: dist\Demo.exe` is unchanged; only the `.iss`
  file label is normalized.
- Recorded in [ADR-0021](adr/ADR-0021-posix-project-relative-paths.md),
  [ARCHITECTURE.md](ARCHITECTURE.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), and
  [TEST_STRATEGY.md](TEST_STRATEGY.md).

Verification on Linux: `567 passed`; Ruff check clean; 189 files formatted;
Mypy clean (69 source files); security invariants OK (69 source files). Windows host
execution remains CI evidence; the local host is Linux.

> **2026-12-05 V1 release preparation:** The repository is prepared for the first V1 release
> at version `1.0.0`. The sdist is now a curated allowlist, `CHANGELOG.md` exists, the Agensi
> bundle is built by `scripts/build_agensi_bundle.py`, GitHub Actions are pinned to commit
> SHAs, release tooling is declared in the `release` extra, and `.obsidian/plugins/` is
> gitignored. The `v1.0.0` tag has not been created. Start with
> [RELEASING.md](RELEASING.md), [CHANGELOG.md](../CHANGELOG.md),
> [status/CURRENT_STATUS.md](status/CURRENT_STATUS.md), and
> [ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md).
>
> **2026-12-05 blocker remediation:** private local paths and the Graphify workspace URL
> were removed from this note; internal session/status/phase/prompt/agent-workflow docs are
> excluded from the sdist and bundle; `.opencode/` is local and gitignored; bundle
> verification uses `PYTHONDONTWRITEBYTECODE=1`; the release workflow now has a quality
> gate. The project is now MIT licensed (ADR-0023); marketplace distribution still
> requires owner approval.

> **2026-12-05 update:** Phase 8 is complete. The production registry contains
> `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`, `installer`, and
> `security`; 538 tests pass; coverage is 91%; Ruff and Mypy are clean. Phase 8 adds the
> Agensi `SKILL.md`, a bundled launcher, cross-platform CI/release workflows, user
> documentation, a security review, and a performance harness. Start with
> [CURRENT_STATUS.md](status/CURRENT_STATUS.md), [NEXT_STEPS.md](status/NEXT_STEPS.md),
> [phases/PHASE_08.md](phases/PHASE_08.md), and [RELEASING.md](RELEASING.md).

> **2026-12-05 release audit:** A pre-release audit re-ran the full verification set,
> exercised the CLI against the fixtures, reviewed the security boundary, and reviewed
> `SKILL.md`. Result: READY for the release checklist, with non-blocking items recorded in
> [CURRENT_STATUS.md](status/CURRENT_STATUS.md) and [NEXT_STEPS.md](status/NEXT_STEPS.md).
> Documentation fixes aligned `INST-002`/`INST-003` confidence, the `SKILL.md` readiness
> definitions and bundle layout, the `ARCHITECTURE.md` status/layout, and the report summary
> documentation. No application code or diagnostic rule changed.

## Phase 8 completion (2026-12-05)

### What changed

- Added `SKILL.md`: the Agensi orchestration contract. It runs the CLI and interprets the
  authoritative JSON report; it does not reimplement checks or invent findings.
- Added `scripts/doctor.py` (bundled launcher), `scripts/check_security_invariants.py`
  (static release gate), and `scripts/benchmark_large_project.py` (deterministic
  performance harness).
- Added `.github/workflows/ci.yml` (Linux + Windows, Python 3.11–3.13, lint/format/type
  check/tests/security/smoke/clean-install) and `.github/workflows/release.yml`
  (tag-triggered sdist/wheel build, verification, and GitHub release publication).
- Added `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`,
  `docs/RELEASING.md`, and `docs/security/PHASE_8_SECURITY_REVIEW.md`.
- Added ADR-0019 (Agensi bundle layout and CLI orchestration).
- Added `tests/integration/test_phase8_packaging.py` and updated the vault, status,
  roadmap, test strategy, architecture, product spec, and agent context.
- No diagnostic rule, report schema, or runtime-execution change.

### Verification evidence

```text
.venv/bin/python -m pytest -q
538 passed in 2.70s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
194 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (68 source files; subprocess allowlist: parsing/authenticode.py)
```

Clean install and packaging:

- Fresh `python3 -m venv` + `pip install .`: `doctor 0.1.0`; a static audit exits `0` and
  writes `release-doctor-report.json`.
- `python -m build` + `twine check`: `PASSED` wheel and `PASSED` sdist.
- Workflow YAML parsed: `ci.yml` jobs `package`, `quality`, `security`; `release.yml` jobs
  `build`, `publish`, `verify`.

Performance:

- 500 modules / 200 resources / 3 repeats: wall median `0.796s`; reported audit `633 ms`.
- 2000 modules / 500 resources / 2 repeats: wall median `2.228s`; reported audit `2002 ms`.

### Phase 8 decisions a fresh session must not silently change

- `SKILL.md` orchestrates the CLI; it does not reimplement checks or upgrade findings.
- The bundle contains `SKILL.md`, `src/`, `scripts/`, and the linked docs; the installed
  `doctor` entry point remains primary and `scripts/doctor.py` is a fallback.
- Runtime execution remains deferred to V1.1; ADR-0009 is still in force.
- The Phase 8 version was `0.1.0`; the V1 release preparation sets `1.0.0` and the release
  manager creates the tag (see the top of this note).
- Windows/3.11/3.12 are CI evidence, not local claims.

### Known Phase 8 limitations

- Windows execution and Python 3.11/3.12 were not run on this Linux host.
- The Agensi layout is an assumption until a real marketplace upload confirms it.
- The performance harness is synthetic.
- The `expected.json` fixture-consolidation format is not applied to every fixture; tests
  use inline assertions.
- A tagged V1 release has not been created from this commit.

## Phase 6 completion (2026-12-05)

### What changed

- Added `reporting/json_report.py`, `markdown_report.py`, and `html_report.py`; all three
  render the same evaluated `DoctorReport`. JSON is authoritative.
- Added `reporting/output.py`: fixed filenames, format selection, atomic writes, and an
  overwrite guard. Added `reporting/sanitize.py` for recursive redaction.
- Integrated the artifact manifest: `artifact-manifest.json` is written and
  `report.artifacts` is populated when an artifact is supplied and output is enabled.
- Added `cli/config.py`: strict `release-doctor.toml` parsing for `[policy]`, `[scan]`,
  and `[scan.limits]`; CLI > config > defaults precedence.
- Extended `AuditEngine` with policy parameters and added `--ci`, `--fail-on`,
  `--required-check`, `--allow-incomplete`, `--output`, `--format`, `--force`, `--config`,
  and `--exclude` to `doctor audit`; `--config` was also added to `doctor inspect`.
- Policy is now applied to every audit. Exit codes: `0` pass, `1` policy fail, `2`
  input/config/output error, `3` engine failure.
- Report writing is opt-in; a plain audit remains read-only. Existing files require
  `--force`. `--ci` writes JSON only and disables HTML.
- Added `docs/CI.md`, ADR-0018, and updated the schema, architecture, rules, security,
  test, roadmap, status, and vault documents.
- Added `tests/unit/test_config.py`, `tests/unit/reporting/test_report_writers.py`, and
  `tests/integration/test_phase6_reporting.py`; updated Phase 0–5 tests for policy exit
  codes and the new CLI output.

### Verification evidence

```text
.venv/bin/python -m pytest -q
511 passed in 2.43s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
179 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `missing_literal_resource --output ... --format all`: JSON/Markdown/HTML written;
  `REVIEW_REQUIRED`; policy FAIL; exit `1`.
- `unsigned_windows_artifact --artifact ... --output ... --format json`: `SEC-006` HIGH;
  `artifact-manifest.json` written; exit `1`.
- `healthy_resources --ci`: JSON only; incomplete coverage; policy FAIL; exit `1`.
- `missing_literal_resource --allow-incomplete --fail-on critical --ci`: policy PASS;
  exit `0`; readiness still `REVIEW_REQUIRED`.
- `secret_leak --output ... --format all`: secrets absent from all three formats;
  `BLOCKED`; exit `1`.

### Phase 6 decisions a fresh session must not silently change

- A plain audit is read-only. Writing requires `--output`, `--format`, or `--ci`.
- Existing output files are never overwritten without `--force`.
- JSON is authoritative; Markdown/HTML must not recompute findings or counts.
- `--ci` writes JSON and disables HTML; `--ci --format html|all` exits `2`.
- Policy is evaluated for every audit; `--ci` changes output/interaction only.
- Config precedence is CLI > config > defaults. Unknown keys exit `2`.
- HTML is self-contained, escaped, and uses inline CSS plus a restrictive CSP.
- No new diagnostic rules were added; the rule catalog version is unchanged.

## Phase 5 completion (2026-12-04)

### Scope resolution

`docs/phases/PHASE_05.md` describes a “Build Artifact & Release Validation” phase with
`ART-001`–`ART-010`. It conflicts with the canonical roadmap and Phase 4: the roadmap
defines Phase 5 as Security & Distribution Inspector (`SEC-*`, `INST-*`), and Phase 4
already implemented `ART-001`–`ART-008` with different meanings. The canonical roadmap was
followed. `PHASE_05.md` remains an unimplemented proposal.

### What changed

- Added `modules/security/` with `SecurityModule`: bounded project/artifact secret
  scanning (`SEC-001`–`SEC-003`), release-only database/debug checks (`SEC-004`,
  `SEC-005`), static PE certificate-table inspection and capability-gated `signtool verify`
  (`SEC-006`–`SEC-010`), and SmartScreen guidance (`SEC-011`).
- Added `modules/installer/` with `InstallerModule`: Inno Setup checks
  (`INST-001`–`INST-007`), NSIS/WiX/MSI detection (`INST-008`), and `.iss` auto-discovery.
- Added `io/redaction.py`: `PatternRedactor` and shared secret patterns.
- Added `parsing/secrets.py`: credential file classification and redacted text scanning.
- Added `parsing/authenticode.py`: `SignatureInfo`, `SigntoolVerifier`, and conservative
  output parsing.
- Extended `parsing/iss.py` with quote-aware parameters, positional `Source`, and
  section/directive helpers.
- Extended `parsing/pe.py` with certificate-table size and `has_signature`.
- Added shared executable selection to `modules/support.py`; the artifact module reuses it.
- Registered `installer` and `security`; seven production modules run in deterministic
  order.
- Added `SEC-*`/`INST-*` rule metadata; `RULE_CATALOG_VERSION` is `2026.12.2`.
- Added fixtures: `secret_leak`, `installer_overwrite`, `signed_valid_artifact`,
  `expired_certificate`, `nsis_project`, and signature artifact placeholders.
- Added unit, integration, and security tests.
- Added ADR-0017 and updated the architecture, rules, security, test, roadmap, status,
  agent-context, and vault documents.

### Verification evidence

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
- `signed_valid_artifact` + artifact on Linux: 0 findings, `REVIEW_REQUIRED` because
  SignTool is unavailable.

### Phase 5 decisions a fresh session must not silently change

- Static inspection only; never execute an executable, installer, or packaged app.
- The only subprocess is `signtool verify /pa /all <file>` with fixed arguments,
  `shell=False`, a timeout, and an output cap. Missing capability is `SKIPPED`, never a
  pass.
- Secrets are never copied into evidence, logs, stdout, stderr, or a report. Evidence
  records path, line, pattern class, and length only.
- `SEC-006` reports an absent certificate table; a present signature without a verifier is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`. Catalog signing is not detected.
- `SEC-011` is guidance only; it never reports trust or reputation.
- Inno Setup is parsed as text; `[Run]`, `[UninstallRun]`, and `[Code]` are never executed.
  Constants are compared as text, not evaluated.
- NSIS/WiX/MSI are detection-only and produce `SKIPPED`/`UNSUPPORTED_PACKAGER`.
- No installer input makes the installer module `NOT_APPLICABLE`, not a coverage gap.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 5 limitations

- Authenticode verification requires SignTool; Linux can detect an absent certificate table
  but cannot validate a present signature.
- Signtool output is localized; unrecognized output becomes `UNVERIFIED`.
- Committed signature fixtures contain a synthetic certificate table, not a real signature.
- Secret detection is probabilistic; generic assignments are `MEDIUM`/`LOW`.
- Inno Setup is the only deeply parsed installer format.
- Installer heuristics are warnings, not proof of data loss.
- The security module is at 93% coverage; a few defensive error branches remain untested.

## Phase 4 completion (2026-12-03)

### What changed

- Added `modules/framework/` with `FrameworkModule` and `QT-001`–`QT-006`,
  `TK-001`–`TK-003`, `FLET-001`–`FLET-003`.
- Added `modules/artifacts/` with `ArtifactsModule` and `ART-001`–`ART-008`.
- Added `parsing/framework_usage.py`: AST framework API detection with import aliases and
  simple instance-type tracking, Flet build/asset configuration, and extension detection.
- Added `parsing/artifact.py`: bounded, symlink-safe release inventory. Development
  directories are recorded but not traversed; empty-directory detection is provided.
- Added `parsing/pe.py`: read-only PE header, section, and resource-directory parsing with
  `struct`; machine/subsystem/DLL/version-resource facts only.
- Added `reporting/artifact_manifest.py` and `schemas/artifact-manifest.schema.json`:
  deterministic sorted SHA-256 manifest with explicit completeness.
- Extended `parsing/pyinstaller_spec.py` with `EXE(name=...)` and `COLLECT(name=...)`.
- Added `QT-*`, `TK-*`, `FLET-*`, and `ART-*` to the rule catalog and bumped
  `rule_catalog_version` to `2026.12.1`.
- Registered `framework` and `artifacts` in `build_default_registry()`.
- Added project fixtures: `broken_pyside6`, `healthy_pyqt6`, `broken_tkinter`,
  `healthy_flet`, `broken_flet`, `artifact_wrong_arch`, `unsigned_windows_artifact`.
- Added deterministic artifact fixtures under `tests/fixtures/artifacts/` generated by
  `build_artifacts.py` from `tests/support/pe_builder.py`.
- Added ADR-0016 and updated the architecture, rules, schema, security, test, roadmap,
  status, and agent-context documents.

### Verification evidence

```text
.venv/bin/python -m pytest -q
378 passed in 6.08s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 5324 statements, 493 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
151 files already formatted

.venv/bin/mypy src
Success: no issues found in 56 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `healthy_pyside6` + artifact, Linux host: 5 modules, 48 checks, `DEP-009` INFO,
  `REVIEW_REQUIRED` because `ART-007` is skipped.
- `broken_pyside6` + artifact: `QT-001` HIGH, `REVIEW_REQUIRED`.
- `broken_tkinter` + artifact: `TK-001` HIGH, `TK-002` MEDIUM, `REVIEW_REQUIRED`.
- `artifact_wrong_arch` + artifact: `ART-002` HIGH, `REVIEW_REQUIRED`.
- `broken_flet`: `FLET-002` MEDIUM, `FLET-003` MEDIUM, `REVIEW_REQUIRED`.

### Phase 4 decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers,
  or executables (ADR-0003).
- Artifact-dependent framework checks are `SKIPPED`/`INPUT_NOT_PROVIDED` without an
  artifact. No missing-plugin finding without an artifact.
- Qt/Tk artifact checks are Windows-first; non-Windows targets make them
  `NOT_APPLICABLE`.
- `ART-007` is Windows-host-only; Linux/macOS skip it with `CAPABILITY_UNAVAILABLE`.
- `flet build` is `SKIPPED`/`UNSUPPORTED_PACKAGER`; `flet pack` is partial.
- Artifact traversal never follows symlinks and records development directories without
  traversing them. The manifest marks such an inventory incomplete.
- PE parsing is read-only; no load, map, import, or execution.
- The report `artifacts` field remains `null` until Phase 6.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 4 limitations

- Artifact checks are Windows-first; macOS/Linux artifact deep checks are out of V1 scope.
- Qt/Tk plugin/theme layouts vary across packager versions; checks are evidence-based and
  may lower confidence or skip when the layout is ambiguous.
- `ART-007` requires a Windows host in V1.
- Flet `flet build` internals are not inspected.
- Artifact inventory intentionally excludes development-directory contents.
- Custom PyInstaller hooks and build-backend package data remain invisible to resource
  coverage.

## Phase 3 completion (2026-12-03)

### What changed

- Added `modules/resources/` with `ResourcesModule` and `RES-001`–`RES-007`.
- Added `parsing/resource_paths.py`: AST resource-reference detection with explicit bases
  (`relative`, `cwd`, `source_dir`, `meipass`, `absolute`, `home`, `executable`, `dynamic`).
- Extended `parsing/pyinstaller_spec.py`: entry scripts, `datas`/`binaries` entries,
  `hiddenimports`, `pathex`, `hookspath`, `runtime_hooks`, `excludes`, collection calls,
  mode detection, unresolved expressions, and controlled parse errors. Specs are never
  executed.
- Added `parsing/archive.py`: bounded ZIP/TAR listing without extraction; marks absolute,
  traversal, NUL, drive-letter, and symlink entries unsafe.
- Added `parsing/iss.py`: Inno Setup section parser groundwork for Phase 5.
- Added `RES-001`–`RES-007` to the rule catalog and bumped `rule_catalog_version` to
  `2026.12.0`.
- Registered `resources` in `build_default_registry()`.
- Added fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, `broken_pyqt6`,
  `healthy_resources`, `dynamic_resource_path`, `onefile_meipass_write`.
- Added ADR-0015 and updated the architecture, rules, security, test, roadmap, status, and
  agent-context documents.

### Verification evidence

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

- `healthy_resources`: 3 modules, 28 checks, 0 findings,
  `READY_FOR_MANUAL_VALIDATION`.
- `missing_literal_resource`: `RES-001` HIGH and `RES-002` MEDIUM, `REVIEW_REQUIRED`.
- `unlisted_pyinstaller_data`: `RES-003` HIGH, `REVIEW_REQUIRED`.
- `onefile_meipass_write`: `RES-004` MEDIUM, `PASS_WITH_WARNINGS`.

### Phase 3 decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers, or
  executables (ADR-0003).
- Only `relative`, `cwd`, and `source_dir` references are existence-checked. Absolute paths
  are `RES-006`, dynamic paths are `RES-007`, and `sys._MEIPASS` is compared with `datas`
  but not existence-checked (ADR-0015).
- A bare string literal is not a resource. Detection requires a recognized consumer API or
  a resource-like suffix.
- `RES-002` is a heuristic warning, never `FAILED`. `RES-007` is `LOW`/`LOW`, never
  `FAILED`.
- `RES-003` coverage is uncertain when the spec has unresolved resource expressions,
  collection calls, or unmatched globs; confidence drops to `LOW`.
- Malformed spec → `RES-003` `SKIPPED` (`INPUT_NOT_PROVIDED`); source parse errors →
  `SYS-003` `ERROR` without crashing other modules.
- The canonical rule prefixes remain `PROJ`/`DEP`/`RES`/`QT`/`TK`/`FLET`/`ART`/`INST`/
  `SEC`/`RUN`/`SYS`. The master prompt's `IMP`/`PYI` suggestions were mapped to existing
  prefixes (ADR-0015).
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 3 limitations

- Custom PyInstaller hooks and build-backend package data are not visible.
- Resources generated during the build may not exist in the source tree.
- Extensionless resources are recognized only through a recognized loader API and a path
  separator.
- The Inno Setup parser is groundwork only; installer findings belong to Phase 5.

### Prompt archives

- Phase 2: `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- Phase 3: `docs/phases/PHASE_03.md_O3.md`
- Phase 3 canonical record: `docs/phases/PHASE-3-RESOURCES-PATHS.md`

## Phase 2 record (historical)

Phase 2 already existed in the repository. Instead of rewriting it, I audited it against
the Phase 2 master prompt and closed the gaps:

- Added project version extraction and version-conflict reporting.
- Added local project interpreter detection from `.python-version`, `.tool-versions`,
  Pipfile, and uv configuration, kept separate from the inspection interpreter.
- Added detection evidence (`Detection`, `DetectionEvidence`) and confidence for
  dependency managers, build backends, packagers, frameworks, and entry points.
- Added ranked entry-point candidates from `[project.scripts]`, `[project.gui-scripts]`,
  Poetry scripts, `setup.cfg`/`setup.py` entry points, AST main guards, and conventional
  filenames.
- Added bounded scan metadata: files inspected/skipped, warnings, parse errors, and
  `complete=false` when a limit or unreadable source is encountered.
- Added conservative target inference from a single OS classifier; architecture remains
  `unknown` unless `--target` supplies it.
- Added framework alternatives and ambiguity for multi-framework projects.
- Added dependency-manager, packager, project-root, and target ambiguities.
- Added Poetry dependency parsing (including groups) so declared frameworks are evidence.
- Added `doctor inspect --verbose` and `doctor inspect --exclude`.
- Added an honest `INCOMPLETE` display when fingerprinting cannot parse metadata.
- Added ADR-0014 and updated the authoritative docs, schema, README, and agent context.
- Archived the Phase 2 master prompt under `docs/prompts/`.

## 2. Current canonical state

| Item | Value |
|---|---|
| Public identity | **Python Desktop Release Auditor**; short name **Release Auditor** (ADR-0022) |
| Production modules | `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`, `installer`, `security` |
| Report writers | JSON, Markdown, HTML (Phase 6) |
| Artifact manifest | Written when an artifact is supplied and output is enabled |
| Configuration | `release-doctor.toml` policy/scan/limits (Phase 6) |
| CI policy | `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`; exit codes `0|1|2|3` |
| Cross-platform CI | Linux + Windows, Python 3.11–3.13; clean-install package job |
| Release workflow | Tag-triggered sdist/wheel build, `twine check`, wheel verification, GitHub release |
| Runtime execution | None (V1.1; ADR-0009) |
| `SKILL.md` | Canonical; pins full SHA `d39dd988efdc314234e1d329e03ffc9346fadc8a`; Bash 3.2+ and PowerShell 5.1+; bundle is byte-identical (ADR-0019, ADR-0024) |
| Bundle layout | `python-desktop-release-auditor/` containing `SKILL.md` + `src/` + `scripts/` + `schemas/` + `engine-manifest.json` + public docs; built by `scripts/build_agensi_bundle.py` (ADR-0020, ADR-0022) |
| Bundle integrity | `engine-manifest.json` (`manifest_version` 1) + `scripts/verify_engine.py`; embedded byte-for-byte in both bootstraps; integrity record, not a signature |
| Git-error handling | `scripts/sanitize_git_error.py`, fail-closed; raw Git output and credentials are never printed |
| Python baseline | 3.11+ |
| Runtime dependencies | None (stdlib only) |
| Tests | **626 passed, 1 skipped** |
| Coverage | **92%** (6784 statements, 574 missed) |
| Ruff | Clean |
| Mypy | Clean, 69 source files |
| CLI version | `doctor 1.0.0` (release prepared; tag not yet created) |

## 3. Implemented fingerprinting capabilities

- Project structure: source/test/build/dist dirs, config files, nested projects, monorepo
  candidates, bounded by `scan_files`.
- Metadata: name, version, Python requirement, classifiers, dependencies, scripts,
  warnings, conflicts.
- Python versions: declared requirement, local project interpreter, inspection
  interpreter.
- Dependency managers: Poetry, uv, PDM, Pipenv, pip/requirements, Setuptools legacy.
- Build backends: Setuptools, Hatchling, Flit, Poetry Core, PDM, uv, custom.
- Packagers: PyInstaller, Nuitka, Flet, pyside6-deploy, Briefcase, cx_Freeze, PyOxidizer,
  py2exe.
- Frameworks: Tkinter, PySide6, PyQt6, Flet, with primary/alternatives/ambiguity.
- Entry points: declared scripts HIGH, main guard + call MEDIUM, convention LOW.
- Environment: host facts from the audit host; target explicit or inferred from one OS
  classifier; unknown otherwise.

## 4. Key files

Created:

- `src/release_doctor/parsing/project_structure.py`
- `docs/adr/ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference.md`
- `docs/prompts/README.md`
- `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- Phase 2 fixtures under `tests/fixtures/projects/`:
  `standard_setuptools`, `poetry_project`, `uv_project`, `hatchling_project`,
  `flit_project`, `pdm_project`, `pyqt6_app`, `flet_app`,
  `pyinstaller_dependency_only`, `windows_classifier`, `nested_projects`,
  `false_positive`, `empty_project`, and `conflicting_managers_and_frameworks`.
- `tests/unit/parsing/test_project_metadata_extended.py`
- `tests/unit/modules/test_fingerprint_extended.py`
- `tests/unit/test_safe_fs_scan.py`
- `tests/integration/test_inspect_phase2.py`

Modified (high signal):

- `src/release_doctor/domain/models.py`
- `src/release_doctor/parsing/project_metadata.py`
- `src/release_doctor/parsing/python_ast.py`
- `src/release_doctor/modules/fingerprint/module.py`
- `src/release_doctor/io/safe_fs.py`
- `src/release_doctor/cli/inspect.py`
- `src/release_doctor/cli/app.py`
- `src/release_doctor/cli/context.py`
- `src/release_doctor/engine/context.py`
- `src/release_doctor/engine/runner.py`
- `schemas/report.schema.json`
- `README.md`, `AGENTS.md`, and the authoritative docs/ADR index.

## 5. Verification evidence

Run from the repository root:

```bash
.venv/bin/python -m pytest
# 196 passed

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
# TOTAL 3120 statements, 269 missed, 91%

.venv/bin/ruff check .
# All checks passed!

.venv/bin/ruff format --check .
# 97 files already formatted

.venv/bin/mypy src
# Success: no issues found in 42 source files

.venv/bin/doctor --version
# doctor 0.1.0
```

Do not claim these results without rerunning them in the new session.

## 6. CLI examples

```bash
.venv/bin/doctor inspect tests/fixtures/projects/healthy_pyside6 --target windows-x64
.venv/bin/doctor inspect tests/fixtures/projects/healthy_pyside6 --target windows-x64 --verbose
.venv/bin/doctor inspect tests/fixtures/projects/ambiguous_frameworks --target windows-x64
.venv/bin/doctor inspect tests/fixtures/projects/windows_classifier
.venv/bin/doctor inspect tests/fixtures/projects/malformed_pyproject --target windows-x64
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target windows-x64
```

Expected highlights:

- Healthy PySide6: `Scan status: COMPLETE`, framework `PySide6`, packager `PyInstaller`,
  no fingerprint findings.
- Ambiguous: `Framework: ambiguous`, `Additional frameworks: PyQt6, PySide6`, `PROJ-006`.
- Windows classifier without `--target`: `Target: windows-unknown (INFERRED)`.
- Malformed TOML: `Name: unknown (fingerprinting did not complete)`,
  `Scan status: INCOMPLETE`, `SYS-003`.
- Healthy audit: `READY_FOR_MANUAL_VALIDATION`; the dependency module may emit INFO
  `DEP-009` for native Qt packages.

## 7. Decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers,
  or executables (ADR-0003).
- Host is not target. Explicit `--target` wins; inference only from one OS classifier;
  architecture stays `unknown` unless explicit (ADR-0014).
- Ambiguous frameworks keep `framework=None`, list all `frameworks`, and record an
  ambiguity. Do not guess a primary.
- Packager dependency evidence is MEDIUM; only configuration/spec evidence is HIGH.
- `requirements.txt` alone is MEDIUM manager evidence, not proof of the sole workflow.
- Multiple high-confidence managers (for example `poetry.lock` + `uv.lock`) leave
  `dependency_manager=None`. One high-confidence manager plus a requirements export may
  be the primary, but the alternative is still reported.
- The `conflicting_managers_and_frameworks` fixture verifies Poetry + uv + pip, PySide6 +
  PyQt6, and `main.py` + `app.py` produce candidates and ambiguity, not a guessed winner.
- Scan limits and unreadable source produce `INCOMPLETE` and warnings, not a crash or a
  silent pass.
- A skipped check is never a pass; incomplete coverage must not become
  `READY_FOR_MANUAL_VALIDATION` unless the rules explicitly allow it.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

## 8. Known limitations

- Dynamic dependency declarations and dynamic versions are reported, not resolved.
- Version-specifier comparison is textual, not full PEP 440 equivalence.
- Target architecture inference is not implemented; use `--target`.
- Custom build backends are detected but not deeply understood.
- Import-name overrides in dependency inspection are a maintained allowlist.
- Framework source scanning excludes tests, docs, scripts, virtualenvs, build output,
  caches, and vendored trees.
- Full Graphify document indexing needs an LLM API key; the local code graph is updated
  with `--code-only`. The Obsidian vault is the durable documentation store.

## 9. Fresh-session start

Read, in order:

1. `AGENTS.md`
2. `docs/agent-context.md`
3. `docs/SESSION_STATE.md`
4. This note
5. `docs/PHASE_ROADMAP.md` Phase 8
6. `docs/REPORT_SCHEMA.md`
7. `docs/SECURITY_MODEL.md`
8. `docs/CI.md`
9. `docs/phases/PHASE_08.md`
10. `docs/RELEASING.md`
11. `docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md`

Then run:

```bash
cd "<repository root>"
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/python scripts/check_security_invariants.py
```

Next action: V1 is feature-complete. Do not implement runtime execution without an explicit
V1.1 go/no-go decision and a superseding ADR to ADR-0009. Otherwise, work the maintenance
list in `docs/status/NEXT_STEPS.md` and keep `SKILL.md`, `docs/CLI.md`,
`docs/LIMITATIONS.md`, and `docs/RELEASING.md` synchronized.

## 10. Prompt archive

Phase prompts are preserved at:

- `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- `docs/phases/PHASE_03.md_O3.md`
- `docs/prompts/PHASE-4-MASTER-PROMPT.md`
- `docs/prompts/PHASE-5-MASTER-PROMPT.md`
- index: `docs/prompts/README.md`

They are linked from `docs/Home.md`. Do not re-paste them into a new session; read the
archive and the authoritative docs.

## 11. Graphify memory

Eight durable notes were saved to Graphify Memory for
`Will22102s/Python-desktop-release-auditor` covering status, architecture, scan/target
rules, CLI, documentation, tests, limitations, and the fresh-session start.

Graphify uses `review_required` publication for this workspace. The notes are queued as
pending turns and must be accepted in the workspace owner's local Graphify interface before
normal recall returns them. The private workspace URL and repository identifier are
intentionally not recorded here.

The local code graph was refreshed with:

```bash
graphify . --update --code-only
graphify cluster-only .
```

Full semantic indexing of the new Markdown notes requires an LLM API key, which is not
configured in this environment. The Obsidian vault is the durable documentation source;
Graphify Memory is the cross-session recall layer once the candidates are accepted.
