# Python Desktop Release Doctor

> Audit your Python desktop application before release. Find packaging failures, missing
> dependencies, resource problems, security risks, and distribution issues before they
> reach your users.

**Status:** Phase 2 (Project Fingerprinting & Dependency Inspection) complete. The audit
now detects project framework, packager, dependency manager, entry points, imports, dynamic
imports, dev-dependency leakage, and metadata inconsistencies. Resource, framework,
artifact, installer, security, reporting, and runtime phases remain.

## What works now

- Installable `python-desktop-release-doctor` package.
- `doctor` console script and `python -m release_doctor` entry point.
- Stable severity, confidence, status, readiness, and exit-code enums.
- Immutable domain models with validation.
- Diagnostic module protocol and duplicate-safe registry with deterministic ordering.
- Execution engine with module isolation, error handling, deterministic finding IDs,
  aggregation, readiness evaluation, and policy evaluation.
- **Project fingerprinting:** framework, packager/mode, dependency manager, build backend,
  Python requirement, entry points, target ambiguity.
- **Dependency inspection:** declared vs imported dependencies, dynamic imports,
  PyInstaller hidden-import candidates, platform markers, dev-dependency leakage,
  unpinned dependencies, metadata inconsistencies, and native-extension notices.
- CLI: `--help`, `--version`, `inspect`, `audit`, `rules list`, `rules show`.
- Safe path validation and bounded static parsing (`tomllib`, `ast`, `configparser`).
- 159 unit, integration, security, and schema tests.
- No runtime third-party dependencies.

## What does not work yet

- Resource/path, framework-specific, artifact, installer, and security checks (Phases 3–5).
- JSON/Markdown/HTML report files (Phase 6).
- CI flags such as `--ci` and `--fail-on` (Phase 6).
- Runtime smoke testing (V1.1).
- `SKILL.md` (Phase 8).

The production registry contains two modules: `fingerprint` and `dependencies`.

### Phase 2 limitations

- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not fully resolved.
- Import-name overrides are a maintained allowlist; unusual packages may need an entry.
- Framework detection scans first-party source and excludes tests/docs/scripts.
- Metadata inconsistency checks compare specifier text, not full PEP 440 equivalence.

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

`inspect` validates the project path and runs fingerprinting. `audit` runs the production
engine over fingerprinting and dependency inspection:

```text
Audit engine: Initialized
Production diagnostic modules: 2 registered
Modules executed: 2 of 2
Checks executed: 21

Audit status: COMPLETE
Project release readiness: REVIEW_REQUIRED
```

A valid audit exits `0`; exit `1` is reserved for a genuine release-policy failure in Phase 6.
Readiness can be `READY_FOR_MANUAL_VALIDATION`, `PASS_WITH_WARNINGS`, `REVIEW_REQUIRED`, or
`BLOCKED`; it never claims clean-machine compatibility.

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Command completed successfully (not a readiness claim) |
| `1` | Reserved for a genuine release-policy failure (Phase 6) |
| `2` | Invalid arguments, input, or configuration |
| `3` | Internal engine/registry failure |

## Development

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
```

Optional coverage:

```bash
.venv/bin/python -m pytest --cov=release_doctor --cov-report=term-missing
```

## Project layout

```text
src/release_doctor/
├── cli/          # argparse entry point, context, command handlers
├── domain/       # enums, immutable models, ids, typed errors
├── engine/       # context, registry, runner, readiness, policy
├── io/           # limits, path validation, bounded file reading
├── modules/      # fingerprint, dependencies, shared support
├── parsing/      # TOML, requirements, AST, PyInstaller spec parsers
├── platform/     # host capabilities and target parsing
└── rules/        # rule metadata catalog
```

## Design documents

| Document | Purpose |
|---|---|
| [Session state](docs/SESSION_STATE.md) | Fresh-session resume snapshot |
| [Product spec](docs/PRODUCT_SPEC.md) | Vision, users, support matrix, V1 scope, limitations |
| [Architecture](docs/ARCHITECTURE.md) | Package layout, interfaces, lifecycle, CI |
| [Diagnostic rules](docs/DIAGNOSTIC_RULES.md) | Severity, confidence, status, rule catalog, readiness |
| [Report schema](docs/REPORT_SCHEMA.md) | JSON contract and versioning |
| [Security model](docs/SECURITY_MODEL.md) | Execution boundaries, file access, redaction |
| [Test strategy](docs/TEST_STRATEGY.md) | Fixtures, test layers, quality targets |
| [Phase roadmap](docs/PHASE_ROADMAP.md) | Phase scope and acceptance criteria |
| [ADRs](docs/adr/README.md) | Architectural decisions |

## Safety

- Never imports or executes target project code.
- Never executes PyInstaller `.spec` files, build backends, installers, or packaged apps.
- Never installs project dependencies.
- Does not modify the inspected project.
- Skips Windows-only checks on other hosts and reports them as skipped, not passed.

See [SECURITY_MODEL.md](docs/SECURITY_MODEL.md).

## License

Proprietary. Distribution and pricing are undecided; see
[PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md#7-commercial-positioning).
