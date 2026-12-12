# Changelog

All notable changes to Python Desktop Release Auditor are recorded here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the
project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html) for the
application version. The report schema version and the rule catalog version are
independent contracts; see [docs/REPORT_SCHEMA.md](docs/REPORT_SCHEMA.md) and
[docs/DIAGNOSTIC_RULES.md](docs/DIAGNOSTIC_RULES.md).

## [Unreleased]

### Added

- `SKILL.md` can run from a standalone marketplace upload without an installed `doctor` or a
  repository bundle. It verifies Python 3.11+ and Git, reuses a verified checkout of the
  immutable full commit `d39dd988efdc314234e1d329e03ffc9346fadc8a` in a per-revision user
  cache, or fetches that exact revision from the fixed repository URL. Bash (Linux/macOS)
  and PowerShell (Windows) bootstrap blocks validate `HEAD`, `origin`, the required engine
  files, and a clean tree, use atomic staging, report `PROVISION_FAILED`/`ENGINE_INVALID`
  with sanitized Git classifications, and write a verified `run-doctor`/`run-doctor.ps1`
  runner. A valid cached checkout works offline; unrelated or modified directories are
  refused and left untouched (ADR-0024).
- The Agensi bundle builder copies the canonical `SKILL.md` byte-for-byte and fails on
  drift; packaging tests assert identity.
- The multi-file bundle now carries `engine-manifest.json` (`manifest_version` `1`) with
  the product, engine version, full Git revision, source-tree state, required files, and a
  SHA-256 hash and byte size for every other bundle file. The manifest excludes itself and
  is an integrity record, not a signature or publisher-authentication mechanism. The builder
  records the `SKILL.md` pin as the engine revision; a clean bundle may be built from a skill
  commit newer than the engine when the bundled engine files match the pin.
- `scripts/verify_engine.py` verifies the manifest format, product, pinned revision,
  required files, every hash and size, the verifier hash, and rejects unlisted, symlinked,
  special, escaping, or non-regular entries. The same verifier is embedded byte-for-byte in
  both bootstraps and is re-hashed by the generated runner before every audit.
- The bundle bootstrap discovers the engine from `AUDITOR_BUNDLE_DIR`, the auditor-home
  `bundle/` directory, or documented per-user Agensi/Claude/OpenCode/Codex skill roots. It
  never searches the inspected project or the current working directory and never executes
  a `doctor.py` found in the inspected project. Bundle mode needs no Git and no network.
- `scripts/sanitize_git_error.py` is the canonical fail-closed Git-error sanitizer. It masks
  URL credentials, redacts authorization values and token/password/secret assignments,
  removes known token shapes, replaces the home directory with `~`, strips control
  characters, and truncates the line. If sanitization fails, only the generic
  classification is reported; raw Git output is never printed.
- Provisioning staging uses `mktemp -d` on POSIX and an exclusive random GUID directory on
  Windows. It never pre-deletes a guessed path and removes only the directory it created.
  The temporary Git error log is removed on success and failure.
- The POSIX bootstrap explicitly requires Bash 3.2+ and reports
  `PROVISION_FAILED code=17` under POSIX `sh`; provisioning codes now run `10`–`18`.
- Provisioning validates the cache location before writing: absolute `XDG_CACHE_HOME` or
  `HOME` on POSIX and absolute `LOCALAPPDATA` or `USERPROFILE` on Windows, with empty values
  treated as unset and relative, project-local, non-directory, or unwritable locations
  refused as `PROVISION_FAILED code=18`. The cache is never resolved against the current
  directory.
- The Python prerequisite failure (`code=11`) now reports every candidate name, readable
  version, resolved path, support status, and whether `AUDITOR_PYTHON` was supplied and
  rejected. It never executes project files or installs a dependency.
- `AUDITOR_PREFLIGHT=1` is a read-only, machine-readable environment report covering the
  OS/shell, Python candidates and selected interpreter, Git, cache validation, bundle
  availability, network requirement, and expected provisioning failure code. It exits `0`
  without cloning, fetching, writing the cache, or creating a report.
- `INST-002` detects user-data destinations in both `[Dirs]` and `[Files]` with
  case-insensitive, separator-normalized names (`userdata`, `user_data`, `user-data`,
  `appdata`, `saves`, and related names). `INST-004` reports whole-`{app}` uninstall
  deletion only when user-data paths exist and lists them as evidence.
- `DEP-006` detects a maintained catalog of development tools (`pytest`, `mypy`, `black`,
  `ruff`, `coverage`, and related tools) declared as production dependencies and imported
  by first-party source or listed as PyInstaller hidden imports. A declaration alone is not
  a finding; local modules and test-only imports are ignored.
- Tests cover the skill bootstrap (pinned clone, reuse, offline reuse, unrelated cache,
  wrong revision, unexpected origin, modified checkout, missing Git, unreachable repository,
  missing revision, bundle discovery and manifest verification, tampered/unlisted/missing-
  manifest/wrong-revision bundles, runner revalidation after tampering, fail-closed
  sanitization, safe temporary directories, separate-shell invocation, and Git error
  classification), the installer fixes, the dependency catalog, and `summary.failed_modules`
  semantics. A real offline bundle audit writes a schema-valid JSON report through the
  actual engine, and a DNS failure creates no report.

### Changed

- `SKILL.md` no longer requires `doctor` on `PATH` and no longer instructs `pip install .`.
  Every command runs through the verified repository launcher. The command reference,
  workflow, exit codes, troubleshooting, and safety rules describe the provisioned path;
  documentation now uses the report's `recommendation` field, the three
  `completeness.status` values, and honest source-only audit guidance.
- `doctor rules show` labels the field `Recommendation:` instead of `Remediation:`; the
  report field name is unchanged.
- Documented that a relative `--output` path is resolved against the audited project root,
  not the current working directory, and added a regression test for that behavior. This is
  existing CLI behavior, not a CLI change.
- This change set the rule catalog to `2026.12.4`; the target-coverage entry below raises it
  to `2026.12.5`. `summary.failed_modules` is
  documented and tested as the count of completed modules with at least one failed check,
  not an engine error count. The catalog version changed because the `RES-003`
  title/description now state the static-spec coverage limit; no rule ID, severity,
  confidence, schema field, or enum changed.
- Target coverage is now part of completeness. An unknown target, or an explicit/inferred
  Linux or macOS target, makes the audit `PARTIAL`, keeps readiness at
  `REVIEW_REQUIRED`, and fails the default policy with exit `1`; `--allow-incomplete` can
  pass the policy but cannot make the audit ready. `PROJ-012` (`HIGH`/`WARNING`) reports a
  known target outside validated release coverage. The rule catalog is now `2026.12.5`;
  report schema `1.0`, package/CLI `1.0.0`, exit-code meanings, and rule-level
  `NOT_APPLICABLE` behavior are unchanged (ADR-0026).

### Fixed

- Dependency inspection now understands Qt support distributions. `PySide6-Essentials`
  satisfies a `PySide6` import for `DEP-001`; `PyQt6-Qt6` and `PyQt6-sip` are treated as
  used by `DEP-002` only when first-party source imports `PyQt6`, and never satisfy a
  missing `PyQt6` binding. Unused support distributions still produce `DEP-002`, and each
  `DEP-002` finding carries the dependency name so same-line findings remain distinct.
- `ART-003` accepts only a nonzero, parseable PE DLL named `python3.dll`,
  `python3<digits>.dll`, or a debug variant such as `python311_d.dll`. A zero-byte,
  malformed, or unrelated `python*.dll` such as `pythoncom.dll` is a `WARNING`; the
  existing missing-DLL and one-file behavior is unchanged.
- Packager detection reads bounded `setup.py` AST imports and canonical `cx_Freeze`/
  `py2exe` keywords without executing the file. Detected unsupported packagers produce
  `SYS-005`/`UNSUPPORTED_PACKAGER` and no false `PROJ-008`; a project without a recognized
  packager still reports `PROJ-008`.
- `RES-003` now says that a resource is not covered by statically visible PyInstaller
  `datas`, and its description states that `--add-data`, build scripts, and
  environment-driven build commands are not interpreted. The finding still fires for a
  static-spec miss; no build-command parsing was added.
- `docs/RELEASING.md` and `SKILL.md` explain that the bundle `engine_revision` is the
  pinned engine revision and that wrapper files are covered by their own manifest hashes.
- POSIX provisioning no longer fails with a raw `HOME: unbound variable` error when both
  `HOME` and `XDG_CACHE_HOME` are unavailable; it reports `PROVISION_FAILED code=18`.
  `XDG_CACHE_HOME`, `HOME`, `LOCALAPPDATA`, and `USERPROFILE` are never resolved relative
  to the current directory.
- PowerShell provisioning now prefers an absolute `LOCALAPPDATA` and falls back to
  `%USERPROFILE%\AppData\Local`, instead of mixing `LOCALAPPDATA` with a POSIX-style
  `$HOME/.local/share` path. An unresolvable or invalid cache is `PROVISION_FAILED code=18`
  before any directory is created.
- The PowerShell preflight test now runs from a project directory outside the
  `LOCALAPPDATA` cache tree, so it exercises the documented ready path instead of the
  project-local-cache guard. Test-only change; provisioning behavior is unchanged.


## [1.0.0] — 2026-12-05

First V1 release. Static-only release auditing for Python desktop applications on
Windows-first targets, with PyInstaller as the fully supported packager.

### Added

- Deterministic audit engine with an explicit `DiagnosticModule` registry, stable
  execution order, error isolation, four-state release readiness, and policy evaluation.
- Project fingerprinting: metadata, project and inspection interpreters, frameworks,
  packagers, dependency managers, build backends, ranked entry points, evidence,
  confidence, bounded scan metadata, conflicts, ambiguities, and conservative target
  inference.
- Dependency inspection: declared versus imported dependencies, dynamic imports,
  PyInstaller hidden-import candidates, platform markers, development-dependency leakage,
  unpinned dependencies, metadata inconsistencies, and native-extension notices.
- Resource and path inspection: AST resource references, explicit path-resolution bases,
  missing literal files, working-directory assumptions, PyInstaller `datas` coverage,
  one-file `sys._MEIPASS` writes, external configuration escapes, absolute development
  paths, and dynamic path observations (`RES-001`–`RES-007`).
- Framework deployment inspection for Qt, Tkinter, and Flet (`QT-001`–`QT-006`,
  `TK-001`–`TK-003`, `FLET-001`–`FLET-003`).
- Release-artifact inspection: expected executable, PE machine/subsystem, runtime DLLs,
  development artifacts, empty directories, large files, Windows version metadata, and
  layout checks (`ART-001`–`ART-008`).
- Security inspection: private keys, credential and environment files, provider tokens and
  credential-shaped assignments, release databases and debug artifacts, static certificate
  tables, capability-gated Authenticode verification, signer and timestamp checks, and
  SmartScreen guidance (`SEC-001`–`SEC-011`).
- Installer inspection for Inno Setup plus NSIS/WiX/MSI detection (`INST-001`–`INST-008`).
- Reporting: authoritative JSON (`release-doctor-report.json`, schema `1.0`), a Markdown
  release checklist (`release-checklist.md`), and a self-contained HTML executive report
  (`release-doctor-report.html`). JSON, Markdown, and HTML render the same evaluated
  report and never recompute findings.
- Deterministic artifact manifest (`artifact-manifest.json`) with sorted relative paths,
  sizes, SHA-256 digests, and explicit completeness.
- `release-doctor.toml` policy, scan excludes, and scan limits with CLI > config > defaults
  precedence.
- CI integration: `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`,
  `--output`, `--format`, `--force`, and `--config`; exit codes `0|1|2|3`.
- Agensi `SKILL.md` orchestration contract and a bundled `scripts/doctor.py` launcher that
  calls the same CLI. The skill interprets the authoritative report and does not reimplement
  checks.
- Cross-platform CI for Linux and Windows on Python 3.11–3.13, including lint, format, type
  checking, tests, security invariants, smoke tests, and a clean-install package job.
- Tag-triggered release workflow that builds the sdist and wheel, runs `twine check`,
  verifies a clean wheel install on Linux and Windows, and publishes the GitHub release.
- Release tooling: `scripts/check_security_invariants.py`,
  `scripts/benchmark_large_project.py`, and `scripts/build_agensi_bundle.py`.
- User documentation: `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`,
  `docs/RELEASING.md`, `docs/CI.md`, and `docs/security/PHASE_8_SECURITY_REVIEW.md`.

### Security

- Static inspection only: the tool never imports, executes, or evaluates target code,
  PyInstaller `.spec` files, build backends, installers, or packaged executables
  (ADR-0003).
- Secret values are redacted before JSON, Markdown, and HTML serialization; they are never
  echoed, logged, or hashed into evidence (ADR-0017).
- Authenticode verification is capability-gated; a missing verifier is `SKIPPED`, never a
  pass. SmartScreen output is guidance only.
- Runtime execution is excluded from V1 (ADR-0009).

### Changed

- Renamed the public product to **Python Desktop Release Auditor** (short name
  **Release Auditor**) with the positioning "Security. Dependencies. Packaging. Release
  readiness." The `doctor` CLI, `release_doctor` import package, distribution name,
  configuration and report filenames, rule IDs, and report schema remain unchanged
  (ADR-0022). The Agensi bundle directory is now
  `python-desktop-release-auditor/`.
- The project is licensed under the **MIT License**. The root `LICENSE` is authoritative;
  `pyproject.toml` and the README now agree with it (ADR-0023).
- The application version is `1.0.0`.
- The source distribution is now a curated subset of the working tree: package source,
  tests, public product documentation, schemas, scripts, `SKILL.md`, `README.md`, and this
  changelog. Internal session notes, status pages, phase records, prompt archives, agent
  workflow notes, Obsidian/OpenCode/Graphify tooling, GitHub workflow files, and local
  tooling are excluded (ADR-0020).
- The Agensi bundle is built from public product docs only; internal notes are excluded.
  Verification uses `PYTHONDONTWRITEBYTECODE=1` and the final bundle contains no Python
  bytecode caches.
- The release workflow runs tests, security tests, security invariants, lint, format, and
  type checking in a quality job before building; publishing requires the quality, build,
  and verify jobs to pass and remains tag-gated.
- GitHub Actions are pinned to full commit SHAs. Update a pin deliberately and record the
  reviewed version in the workflow comment.
- Release tooling is declared in the `release` optional-dependency group (`build`, `twine`)
  and is not a runtime dependency.
- The optional Graphify development tooling is kept local and gitignored; the external
  `graphifyy` package is Apache-2.0 and is not redistributed.

### Fixed

- Project-relative paths in models and reports use POSIX `/` separators on every host.
  Entry points, nested projects, `files_present`, requirement sources, spec/installer
  labels, archive paths, parse diagnostics, and framework warnings no longer depend on the
  host OS, and equivalent paths deduplicate before sorting (ADR-0021).

### Deferred

- Runtime smoke testing is deferred to V1.1 (Phase 7; ADR-0009). V1 remains static-only.

[Unreleased]: https://github.com/Will22102s/Python-desktop-release-auditor/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/Will22102s/Python-desktop-release-auditor/releases/tag/v1.0.0
