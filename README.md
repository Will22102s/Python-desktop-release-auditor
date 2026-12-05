# Python Desktop Release Doctor

> Audit your Python desktop application before release. Find packaging failures, missing
> dependencies, resource problems, security risks, and distribution issues before they
> reach your users.

**Status:** Phase 8 (Testing, Documentation & `SKILL.md`) complete; V1 is
feature-complete. The audit detects project metadata and version, local interpreter,
framework, packager, dependency manager, build backend, ranked entry points, imports,
dynamic imports, dev-dependency leakage, metadata inconsistencies, missing resources,
working-directory assumptions, PyInstaller `datas` coverage, one-file `sys._MEIPASS` writes,
Qt/Tkinter/Flet deployment problems, release-artifact layout, PE architecture,
development-artifact, runtime-file issues, secret material, credential files, unsigned or
invalid Authenticode signatures, and Inno Setup installer risks. It writes authoritative
JSON, Markdown, and HTML reports, integrates the artifact manifest, reads
`release-doctor.toml`, and applies a CI release policy. It ships an Agensi `SKILL.md`
orchestrator, a bundled launcher, cross-platform CI/release workflows, and user
documentation. Runtime smoke testing remains V1.1 and is not implemented.

## What works now

- Installable `python-desktop-release-doctor` package.
- `doctor` console script and `python -m release_doctor` entry point.
- Stable severity, confidence, status, readiness, and exit-code enums.
- Immutable domain models with validation.
- Diagnostic module protocol and duplicate-safe registry with deterministic ordering.
- Execution engine with module isolation, error handling, deterministic finding IDs,
  aggregation, readiness evaluation, and policy evaluation.
- **Project fingerprinting:** name, version, Python requirement, local interpreter,
  framework + alternatives, packager/mode, dependency manager, build backend, ranked
  entry points, target inference, evidence, confidence, conflicts, and scan metadata.
- **Dependency inspection:** declared vs imported dependencies, dynamic imports,
  PyInstaller hidden-import candidates, platform markers, dev-dependency leakage,
  unpinned dependencies, metadata inconsistencies, and native-extension notices.
- **Resource/path inspection:** literal missing resources, working-directory assumptions,
  PyInstaller `datas` coverage, one-file temporary-path writes, external config escapes,
  absolute development paths, and dynamic path observations (`RES-001`–`RES-007`).
- **Framework deployment inspection:** Qt platform/core/image plugins, plugin paths, QML,
  translations, Tkinter Tcl/Tk data, icons, themes, Flet build/pack detection, assets, and
  extension warnings (`QT-001`–`QT-006`, `TK-001`–`TK-003`, `FLET-001`–`FLET-003`).
- **Release-artifact inspection:** expected executable, PE machine/subsystem, runtime DLL,
  development artifacts, empty directories, large files, Windows version metadata, and
  layout (`ART-001`–`ART-008`).
- **Security inspection:** private-key blocks, credential/environment files, provider
  tokens and credential-shaped assignments, release databases and debug artifacts, static
  certificate-table inspection, capability-gated Authenticode verification, signer and
  timestamp checks, and SmartScreen guidance (`SEC-001`–`SEC-011`).
- **Installer inspection:** Inno Setup protected-location, user-data, overwrite, uninstall,
  version, and privilege-mode checks; NSIS/WiX/MSI detection (`INST-001`–`INST-008`).
- **Redaction:** private-key blocks, provider tokens, and credential-shaped assignments are
  replaced with fixed markers; secrets are never echoed or hashed.
- **Artifact manifest:** deterministic sorted paths, sizes, SHA-256, and explicit
  completeness; schema included. Written as `artifact-manifest.json` when an artifact is
  supplied and output is enabled.
- **Reporting:** authoritative JSON, Markdown release checklist, and self-contained HTML
  executive report. JSON, Markdown, and HTML render the same evaluated report; redaction
  applies to every format.
- **Configuration:** `release-doctor.toml` policy, scan excludes, and bounded-scan limits,
  with CLI > config > defaults precedence.
- **CI integration:** `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`,
  `--output`, `--format`, `--force`, and `--config`; policy is applied to every audit and
  exit codes follow `0|1|2|3`.
- **Static PyInstaller configuration:** entry scripts, `datas`, `binaries`,
  `hiddenimports`, `pathex`, hooks, excludes, collection calls, `EXE`/`COLLECT` names, and
  unresolved expressions; spec files are parsed, never executed.
- **Safe archive groundwork:** bounded ZIP/TAR listing without extraction; Inno Setup text
  parsing groundwork.
- CLI: `--help`, `--version`, `inspect` (`--target`, `--exclude`, `--config`,
  `--verbose`), `audit` (`--artifact`, `--installer`, `--target`, `--verbose`, `--ci`,
  `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`, `--format`,
  `--force`, `--exclude`, `--config`), `rules list`, `rules show`.
- **Agensi skill:** `SKILL.md` orchestrates the CLI and interprets the authoritative JSON
  report; it does not reimplement checks. A bundled `scripts/doctor.py` launcher works
  without installation. See [SKILL.md](SKILL.md).
- **Cross-platform CI and release:** `.github/workflows/ci.yml` covers Linux + Windows,
  Python 3.11–3.13, lint, format, type checking, tests, security invariants, smoke tests,
  and a clean-install package job. `.github/workflows/release.yml` builds and verifies the
  wheel/sdist on a tag.
- **Release tooling:** `scripts/check_security_invariants.py` (static release gate),
  `scripts/benchmark_large_project.py` (deterministic performance harness), and
  `scripts/build_agensi_bundle.py` (curated marketplace bundle).
- Safe path validation and bounded static parsing (`tomllib`, `ast`, `configparser`,
  PE headers).
- 548 unit, integration, security, schema, and packaging tests.
- No runtime third-party dependencies.

## What does not work yet

- Runtime smoke testing (V1.1, Phase 7; ADR-0009).
- A tagged V1 release. The version is `1.0.0` and the release is prepared; the release
  manager creates the `v1.0.0` tag. See [docs/RELEASING.md](docs/RELEASING.md) and
  [CHANGELOG.md](CHANGELOG.md).
- macOS deep artifact checks and V2/V3 platform support.

The production registry contains seven modules: `fingerprint`, `dependencies`, `resources`,
`framework`, `artifacts`, `installer`, and `security`.

### Known limitations

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for the complete list. Highlights:

- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not fully resolved.
- Import-name overrides are a maintained allowlist; unusual packages may need an entry.
- Framework/dependency/resource detection scans first-party source and excludes
  tests/docs/scripts, virtualenvs, build output, caches, and vendored trees.
- Metadata inconsistency checks compare specifier text, not full PEP 440 equivalence.
- Target inference only uses a single OS classifier; architecture stays `unknown` unless
  `--target` supplies it. The host is never treated as the target.
- Resource coverage cannot see custom PyInstaller hooks, build-backend package data, or
  resources generated during the build; unresolved spec expressions lower confidence.
- Extensionless resources are recognized only through a recognized loader API and a path
  separator.
- Scan limits and unreadable files produce `INCOMPLETE`, not a silent truncation.
- Artifact checks are Windows-first; macOS/Linux artifact deep checks are out of V1 scope.
- `ART-007` (Windows version metadata) is Windows-host-only; a Linux host cannot grant
  `READY_FOR_MANUAL_VALIDATION` for a Windows artifact.
- Flet `flet build` is detection-only; `flet pack` diagnostics are partial.
- Qt/Tk plugin/theme layouts vary across packager versions; checks may lower confidence or
  skip when the layout is ambiguous.
- Artifact inventory records development directories without traversing them; the manifest
  marks that inventory incomplete.
- Report writing is opt-in; a plain audit is read-only. Existing files require `--force`.
- `--ci` writes JSON only and disables HTML; use a separate non-CI invocation for HTML.
- `--allow-incomplete` can be enabled from the CLI but cannot override a configured `true`.
- HTML is a self-contained executive rendering, not a hosted dashboard; JSON remains the
  authoritative evidence format.

## Install for development

Requires Python 3.11+.

```bash
uv venv .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

Or with standard tooling:

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

## CLI usage

```bash
doctor --version
doctor --help
doctor inspect ./MyDesktopApp
doctor audit ./MyDesktopApp
doctor rules list
doctor rules show SYS-002
```

`inspect` runs fingerprinting only and prints an evidence-backed profile:

```text
PYTHON DESKTOP RELEASE DOCTOR
=============================

PROJECT
-------
Name: AcmeNotes
Version: 1.0.0
Root: .

PYTHON
------
Declared requirement: >=3.11
Local project interpreter: not declared
Inspection interpreter: 3.13.15

DEPENDENCY MANAGEMENT
---------------------
Detected: pip
Confidence: MEDIUM
Evidence: requirements.txt

BUILD BACKEND
-------------
Detected: Hatchling
Confidence: HIGH
Evidence: pyproject.toml [build-system]

DESKTOP PACKAGING
-----------------
Detected: PyInstaller
Mode: ONEDIR
Confidence: HIGH
Evidence: app.spec

GUI FRAMEWORK
-------------
Framework: PySide6
Primary candidate: PySide6
Confidence: HIGH
Additional frameworks: None

ENTRY POINTS
------------
src/acme_notes/main.py
  Confidence: HIGH
  Source: declared

ENVIRONMENT
-----------
Host: linux x86_64
Target: windows-x64 (EXPLICIT)
Target evidence: user-provided --target

FINGERPRINT RESULT
------------------
Scan status: COMPLETE
Files inspected: 6
Files skipped: 0
Conflicts: 0
Warnings: 0

Fingerprint findings: 0
```

`--verbose` adds evidence detail; `--exclude build,dist` skips named directories;
`--target windows-x64` overrides inferred target information. `audit` runs the full
production registry (fingerprinting, dependencies, resources, framework, artifacts,
installer, and security) and applies the release policy:

```text
Audit engine: Initialized
Production diagnostic modules: 7 registered
Modules executed: 7 of 7
Checks executed: 67

Audit status: INCOMPLETE
Project release readiness: REVIEW_REQUIRED
Release policy: FAIL
CI mode: disabled
Exit code: 1
```

A plain audit writes no files. To generate reports:

```bash
doctor audit . --target windows-x64 --output release-doctor-output --format all
doctor audit . --artifact dist/MyApp --target windows-x64 --ci --fail-on high
```

`--ci` writes JSON only and disables HTML. See [docs/CI.md](docs/CI.md) for the full
automation guide, configuration, and exit-code matrix.

Example findings from the committed fixtures:

```text
[HIGH] RES-001: Referenced resource file is missing (main.py)
[MEDIUM] RES-002: Resource path depends on the current working directory (main.py)
[HIGH] RES-003: Resource is not included in PyInstaller data configuration (main.py)
[MEDIUM] RES-004: One-file build writes to a temporary extracted resource (main.py)
[LOW] RES-007: Resource reference is dynamically constructed (main.py)
```

Readiness can be `READY_FOR_MANUAL_VALIDATION`, `PASS_WITH_WARNINGS`, `REVIEW_REQUIRED`, or
`BLOCKED`; it never claims clean-machine compatibility. Incomplete coverage fails the
default policy even when there are no findings.

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Audit completed and the release policy passed |
| `1` | Audit completed and the release policy failed |
| `2` | Invalid arguments, input, configuration, or output path |
| `3` | Internal engine/registry failure |

## Agensi skill

The repository ships [SKILL.md](SKILL.md) as the Agensi orchestration contract. The skill:

- Runs `doctor audit` (or the bundled `python scripts/doctor.py audit`) and reads the
  authoritative JSON report.
- Quotes rule IDs, severity, confidence, evidence, and remediation; it never invents a
  finding or upgrades a heuristic.
- States that a successful static audit is not clean-machine validation, not a runtime test,
  and not a sandbox.

The bundle layout is `SKILL.md` + `src/release_doctor/` + `scripts/` + `schemas/` + the
linked docs. Build it reproducibly with
`python scripts/build_agensi_bundle.py --output dist/agensi-bundle --force`. The installed
`doctor` entry point remains the primary path; the launcher is a fallback. See
[docs/RELEASING.md](docs/RELEASING.md) and
[ADR-0019](docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md).

## Development

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/python scripts/check_security_invariants.py
```

Optional coverage:

```bash
.venv/bin/python -m pytest --cov=release_doctor --cov-report=term-missing
```

Release packaging uses the `release` extra:

```bash
python -m pip install -e ".[release]"
python -m build
python -m twine check dist/*
python scripts/build_agensi_bundle.py --output dist/agensi-bundle --force
```

See [docs/RELEASING.md](docs/RELEASING.md) for the full V1 procedure.

## Project layout

```text
SKILL.md                 # Agensi orchestration contract
scripts/
├── doctor.py            # bundled launcher (no install required)
├── check_security_invariants.py
└── benchmark_large_project.py
src/release_doctor/
├── cli/          # argparse entry point, context, command handlers
├── domain/       # enums, immutable models, ids, typed errors
├── engine/       # context, registry, runner, readiness, policy
├── io/           # limits, path validation, bounded file reading
├── modules/      # fingerprint, dependencies, resources, framework, artifacts,
│                 # installer, security, support
├── parsing/      # TOML, requirements, AST, resource paths, framework usage, artifacts,
│                 # PE, secrets, Authenticode, Inno Setup, archives
├── platform/     # host capabilities and target parsing
├── reporting/    # JSON/Markdown/HTML writers, artifact manifest, atomic output
└── rules/        # rule metadata catalog
```

## Design documents

| Document | Purpose |
|---|---|
| [Project overview](docs/PROJECT_OVERVIEW.md) | Orientation and core principles |
| [CLI reference](docs/CLI.md) | Commands, flags, targets, exit codes, examples |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common failures and false positives |
| [Limitations](docs/LIMITATIONS.md) | What the audit cannot prove |
| [Releasing](docs/RELEASING.md) | Versioning, release procedure, Agensi bundle |
| [Changelog](CHANGELOG.md) | Release notes and version history |
| [CI guide](docs/CI.md) | Commands, config, exit codes, workflow example |
| [Product spec](docs/PRODUCT_SPEC.md) | Vision, users, support matrix, V1 scope, limitations |
| [Architecture](docs/ARCHITECTURE.md) | Package layout, interfaces, lifecycle, CI |
| [Diagnostic rules](docs/DIAGNOSTIC_RULES.md) | Severity, confidence, status, rule catalog, readiness |
| [Report schema](docs/REPORT_SCHEMA.md) | JSON contract and versioning |
| [Security model](docs/SECURITY_MODEL.md) | Execution boundaries, file access, redaction |
| [Test strategy](docs/TEST_STRATEGY.md) | Fixtures, test layers, quality targets |
| [Phase roadmap](docs/PHASE_ROADMAP.md) | Phase scope and acceptance criteria |
| [Security review](docs/security/PHASE_8_SECURITY_REVIEW.md) | Phase 8 acceptance evidence |
| [Decisions](docs/DECISIONS.md) | Decision index |
| [ADRs](docs/adr/README.md) | Architectural decisions |

Internal session notes, status pages, phase completion records, and prompt archives are
kept in the repository for maintainers and are excluded from the published sdist and
Agensi bundle.

## Safety

- Never imports or executes target project code.
- Never executes PyInstaller `.spec` files, build backends, installers, or packaged apps.
- Never installs project dependencies.
- Does not modify the inspected project during a plain audit.
- Skips Windows-only checks on other hosts and reports them as skipped, not passed.
- The `SKILL.md` orchestrator runs the CLI; it does not add a second diagnostic engine.

See [SECURITY_MODEL.md](docs/SECURITY_MODEL.md) and
[PHASE_8_SECURITY_REVIEW.md](docs/security/PHASE_8_SECURITY_REVIEW.md).

## License

Proprietary. Distribution and pricing are undecided; see
[PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md#7-commercial-positioning).
