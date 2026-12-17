# Architecture — Python Desktop Release Auditor

- **Status:** Phase 8 implemented (authoritative for technical structure); V1.1 Phase 1,
  Phase 3, and ADR-0027 Increment 1 refinements applied; ADR-0027 Amendment 1 ACL inheritance
  accepted; Increment 2 blocked
- **Version:** 0.7
- **Date:** 2026-12-05 (V1.1 Phase 1 note added 2026-12-09; V1.1 Phase 3 note added
  2026-12-11; ADR-0027 Increment 1 added 2026-12-12; ADR-0027 Amendment 1 accepted
  2026-12-13)
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [SECURITY_MODEL.md](SECURITY_MODEL.md), [PHASE_ROADMAP.md](PHASE_ROADMAP.md)

> Public identity: **Python Desktop Release Auditor**. The `doctor` CLI, `release_doctor`
> import package, distribution name, configuration, and report contract remain stable
> technical identifiers (ADR-0022).

> This document is the authoritative source for **package layout, module boundaries, interfaces, execution lifecycle, and dependency direction**.
> Finding semantics live in [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md); wire format lives in [REPORT_SCHEMA.md](REPORT_SCHEMA.md).

---

## 1. System overview

The product is a Python CLI application with a deterministic in-process diagnostic engine. It reads project files and release artifacts, never imports or executes target code, and emits a structured report.

```mermaid
flowchart TB
    subgraph Interface
        CLI["CLI (doctor)"]
        CFG["Config loader"]
    end

    subgraph Engine
        REG["Module registry"]
        RUN["Audit runner"]
        CTX["Diagnostic context"]
        READY["Readiness evaluator"]
        POLICY["Release policy evaluator"]
    end

    subgraph Modules["Diagnostic modules (static)"]
        FP["fingerprint"]
        DEP["dependencies"]
        RES["resources"]
        FW["framework"]
        ART["artifacts"]
        INST["installer"]
        SEC["security"]
    end

    subgraph Support
        FS["safe_fs / limits"]
        PARSE["parsers (AST, TOML, INI, PE, ISS)"]
        RED["redaction"]
        CAP["host capabilities"]
        RULES["rule catalog"]
    end

    subgraph Output
        JSON["JSON report"]
        MD["Markdown checklist"]
        HTML["HTML report (later)"]
        MAN["artifact manifest"]
    end

    CLI --> CFG
    CLI --> RUN
    RUN --> REG
    REG --> CTX
    CTX --> CAP
    CTX --> FS
    CTX --> RED
    RUN --> Modules
    FP --> PARSE
    DEP --> PARSE
    RES --> PARSE
    FW --> PARSE
    ART --> PARSE
    INST --> PARSE
    SEC --> PARSE
    Modules --> RULES
    Modules --> READY
    READY --> POLICY
    POLICY --> JSON
    Modules --> JSON
    Modules --> MD
    Modules --> HTML
    ART --> MAN
```

### Design principles

1. **Static by default.** No target imports, no `exec`, no `eval`, no build commands.
2. **Deterministic core.** Same inputs + tool version + rule catalog + host capabilities ⇒ equivalent findings.
3. **Evidence over assertion.** Every finding carries evidence and a confidence level.
4. **Capability honesty.** Missing host capability yields `SKIPPED`, never `PASSED`.
5. **Module isolation.** One module failure cannot crash the audit.
6. **Stdlib-first.** Zero required runtime third-party dependencies in V1.
7. **Thin CLI, rich engine.** The CLI parses arguments and renders; it contains no diagnostic logic.

### Phase 1 implementation status

Phase 1 implements the following, verified by tests:

- package `release_doctor`, `doctor` console script, `python -m release_doctor`;
- immutable domain models and stable enums;
- `DiagnosticModule` protocol, duplicate-safe `ModuleRegistry`, deterministic ordering;
- `AuditEngine` with isolation, finding deduplication, stable IDs, aggregation;
- readiness and release-policy evaluators;
- `doctor inspect`, `doctor audit`, `doctor rules list|show`, `version`;
- safe path validation, host capability detection, target parsing;
- no report writers and **zero production modules at the end of Phase 1** (ADR-0012).

The CLI audit reports `INCOMPLETE` and `NOT EVALUATED` until real modules exist. A valid
zero-module audit exits `0`; it is not a release audit.

### Phase 2 implementation status

Phase 2 adds the first production diagnostics:

- `fingerprint` module: project name, version, Python requirement, local project
  interpreter, framework + confidence + alternatives, packager/mode/confidence,
  dependency manager/confidence, build backend/confidence, ranked entry-point candidates,
  target inference, detection evidence, scan metadata, and ambiguity reporting. Multiple
  high-confidence managers or packagers leave the primary field `None` instead of guessing;
- `dependencies` module: declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform markers, dev-dependency leakage, unpinned
  dependencies, metadata inconsistencies, native-extension notices;
- static parsers: `tomllib`, `ast`, `configparser`, requirements, PyInstaller specs,
  project structure discovery;
- profile handoff from `fingerprint` to later modules and the report (ADR-0013), including
  inferred targets (ADR-0014);
- `PROJ-001`–`PROJ-011` and `DEP-001`–`DEP-009` rule implementations;
- committed fixtures for setuptools, Poetry, uv, Hatchling, Flit, PDM, Tkinter, PySide6,
  PyQt6, Flet, PyInstaller, ambiguity, monorepo, false-positive, and empty projects;
- 196 tests at the end of Phase 2.

At the end of Phase 2 the production registry contained two modules. Phase 3 adds the
`resources` module; Phase 6 adds the report writers.

V1.1 Phase 1 refines the existing boundaries without adding a module or changing the
registry. Dependency support distributions are split between the `DEP-001` provider map and
the `DEP-002` support-family map; the `setup.py` parser adds bounded AST packager evidence
for `cx_Freeze`/`py2exe`; and the artifact module validates the CPython runtime DLL by name,
size, and PE header. See [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md) for semantics and
[phases/V1_1_ROADMAP.md](phases/V1_1_ROADMAP.md) for the completion record.

V1.1 Phase 3 keeps the no-follow artifact boundary and makes partial inventories usable.
`parsing/artifact.py` exposes the skipped entries and scan errors separately from a fatal
root error, and the artifact and security modules evaluate visible regular files while
turning absence-based conclusions into `SKIPPED`/`CAPABILITY_UNAVAILABLE`. A benign
symlink no longer raises `SYS-003`; genuine read errors and exhausted scan limits still do.
The artifact module no longer aborts on a non-fatal incomplete inventory, and the security
module restricts `SEC-006`–`SEC-010` to a positively identified visible main executable.
Readiness and policy are unchanged: a partial audit stays `PARTIAL`/`REVIEW_REQUIRED` and
the default policy fails. See
[ADR-0025](adr/ADR-0025-coverage-aware-artifact-inspection.md) and
[DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md) §5.5.2 and §5.7.1.

V1.1 Phase 4 makes target coverage part of the same claim. `platform/targets.py` owns the
validated-coverage set (Windows) and the gap reason; `engine/runner.py` marks completeness
`PARTIAL` and forwards the reason to `engine/readiness.py`; the fingerprint module emits
`PROJ-012` for a known non-Windows target; an unknown target keeps `PROJ-009`. Windows
behavior and rule-level `NOT_APPLICABLE` are unchanged. See
[ADR-0026](adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md).

#### Fingerprinting subsystem

```text
doctor inspect / doctor audit
        |
        v
FingerprintModule
        |
        +-- project_structure.detect_project_structure
        +-- project_metadata.load_project_metadata
        +-- python_ast.analyze_file (first-party source only)
        +-- safe_fs.scan_files (bounded, symlink-safe)
        |
        v
Detection / DetectionEvidence / EntryPointCandidate
        |
        v
ProjectProfile + ScanMetadata + Ambiguity[]
        |
        v
ModuleResult.project_profile -> engine context -> report
```

Detector responsibilities:

| Detector | Input | Output |
|---|---|---|
| Structure | root directory, bounded walk | source/test/build/dist dirs, config files, nested projects |
| Metadata | `pyproject.toml`, `setup.py`, `setup.cfg`, `Pipfile`, requirements | name, version, classifiers, dependencies, scripts, warnings |
| Python version | metadata, `.python-version`, `.tool-versions` | declared requirement and local project interpreter |
| Dependency manager | lockfiles, tool tables, requirements | manager candidates, evidence, confidence |
| Build backend | `[build-system]`, setup files | backend value, source, confidence |
| Packager | specs, tool tables, dependency names | packager candidates, mode, evidence, confidence |
| Framework | declared dependencies + static imports | candidates, primary (or `None`), confidence, evidence |
| Entry points | script metadata + AST main guards | ranked candidates with source and confidence |
| Environment | host info + project classifiers | host facts, target or explicit unknown |

Scan policy: only the supplied project root is traversed; symlinks are skipped; the shared
excluded-directory set removes VCS, virtual environments, build output, caches, tests,
docs, examples, scripts, and vendored trees; file count, depth, and file size are bounded.
A limit or unreadable file yields `ScanMetadata.complete=False` with warnings, never a
crash and never a silent truncation. See ADR-0014.

### Phase 3 implementation status

Phase 3 adds static resource and path inspection:

- `resources` module: extracts resource references from first-party Python AST, resolves
  a deliberately small subset of path expressions, checks literal files, detects
  working-directory assumptions, compares referenced resources with PyInstaller `datas`,
  and detects one-file `sys._MEIPASS` writes;
- `parsing/resource_paths.py`: AST-based reference detection with explicit resolution
  bases (`relative`, `cwd`, `source_dir`, `meipass`, `absolute`, `home`, `executable`);
- `parsing/pyinstaller_spec.py`: static `Analysis`, `EXE`, `COLLECT`, `datas`, `binaries`,
  `hiddenimports`, `pathex`, hooks, excludes, and collection-call extraction, with
  unresolved expressions recorded instead of executed;
- `parsing/archive.py`: bounded archive listing (ZIP/TAR) that never extracts and marks
  traversal, absolute, and symlink entries unsafe;
- `parsing/iss.py`: Inno Setup section/parameter parser used by the installer module;
- `RES-001`–`RES-007` rule implementations and fixtures;
- three production modules in the registry.

Path resolution rules are documented in ADR-0015. Spec files are parsed with `ast` and
`ast.literal_eval` only; no spec is imported, executed, or evaluated by PyInstaller.

### Phase 4 implementation status

Phase 4 adds framework deployment and release-artifact inspection:

- `framework` module: Qt platform/core/image plugin checks, explicit plugin paths, QML,
  translations, Tkinter Tcl/Tk data, icons and themes, and Flet build/pack, asset, and
  extension checks (`QT-001`–`QT-006`, `TK-001`–`TK-003`, `FLET-001`–`FLET-003`);
- `artifacts` module: bounded release-tree inventory, expected executable, PE machine
  type, runtime DLL, development artifacts, empty directories, large files, Windows
  version resources, and layout checks (`ART-001`–`ART-008`);
- `parsing/framework_usage.py`: AST-based framework API detection with import aliases and
  simple instance-type tracking, Flet build/asset configuration, extension detection;
- `parsing/artifact.py`: symlink-safe, bounded artifact inventory that records development
  directories without traversing them;
- `parsing/pe.py`: read-only PE header and resource-directory parsing with `struct`;
- `reporting/artifact_manifest.py` and `schemas/artifact-manifest.schema.json`: sorted
  SHA-256 manifest with explicit completeness;
- `parsing/pyinstaller_spec.py` now extracts `EXE`/`COLLECT` names for expected-executable
  resolution;
- five production modules in the registry.

Artifact-dependent checks skip without an artifact. Qt/Tk artifact checks are Windows-first
and `ART-007` is a Windows-host capability, so a Linux host cannot grant readiness for a
Windows artifact. Phase 6 adds report writers and `report.artifacts` population.
See ADR-0016.

### Phase 5 implementation status

Phase 5 adds security, redaction, and installer inspection:

- `security` module: bounded secret scanning of project and artifact trees
  (`SEC-001`–`SEC-003`), release-only database/log checks (`SEC-004`, `SEC-005`),
  Authenticode facts for the main Windows executable (`SEC-006`–`SEC-010`), and
  SmartScreen guidance (`SEC-011`);
- `installer` module: static Inno Setup checks (`INST-001`–`INST-007`) and NSIS/WiX/MSI
  detection (`INST-008`);
- `io/redaction.py`: `PatternRedactor` and shared secret patterns; evidence carries only
  the path, line, pattern class, and length;
- `parsing/secrets.py`: secret file classification and bounded text scanning;
- `parsing/authenticode.py`: static certificate-table inspection, OS-anchored SignTool
  discovery, reparse/containment validation, and the capability-gated `SigntoolVerifier`;
- `platform/known_folders.py`: OS-reported Program Files anchors (never environment
  variables);
- `platform/windows_trust.py`: the ACL/volume/file-identity evaluator and its `ctypes`
  Windows backend;
- `parsing/iss.py`: section, directive, and quote-aware parameter helpers;
- `parsing/pe.py`: exposes the certificate-table directory size and `has_signature`;
- `modules/support.py`: shared expected-executable and main-executable selection, reused
  by the artifact and security modules;
- seven production modules in the registry.

A missing installer input makes the installer module `NOT_APPLICABLE`, not a coverage
gap. A detected NSIS/WiX/MSI input or a missing signature verifier is a coverage gap. The
security module never runs an inspected file. Under ADR-0027, SignTool discovery validates
the OS-known Program Files anchor, the ACL/volume, every path component's reparse status,
containment, and the PE/architecture facts. ACL evaluation is inheritance-aware per ADR-0027
Amendment 1: each object (anchor, `Windows Kits`, SDK major, `bin`, version, architecture,
executable) is checked on its own owner and effective DACL; an inherit-only ACE is evaluated
on the child where it becomes effective; `CREATOR OWNER`/`OWNER RIGHTS` are never trusted or
blanket-exempt. `OWNER RIGHTS` (`S-1-3-4`) is resolved contextually to the object's
already-validated owner, so an effective ACE naming it is redundant but can never make an
untrusted owner pass; `CREATOR OWNER` (`S-1-3-0`) remains unresolved and fail-closed.
**Increment 1 is implemented; Increment 2
(publisher identity) is blocked because the expected Microsoft publisher identity has not
been established from reliable evidence.** Until both increments pass, `SIGNTOOL` is false,
the audit never launches SignTool, and `SEC-006`–`SEC-010` remain
`SKIPPED`/`CAPABILITY_UNAVAILABLE` when an embedded signature is present.

---

## 2. Proposed repository structure

Phase 0 creates only documentation, schemas, and repository configuration. Phases 1–2 create the implemented package below.

```text
python-desktop-release-auditor/
├── AGENTS.md
├── README.md
├── SKILL.md                        # Agensi orchestration contract (Phase 8)
├── opencode.json
├── pyproject.toml                  # Phase 1
├── .gitignore
├── .github/
│   └── workflows/
│       ├── ci.yml                  # Linux + Windows, Python 3.11–3.13
│       └── release.yml             # tag-triggered build and verification
├── scripts/
│   ├── doctor.py                   # bundled launcher (no install required)
│   ├── verify_engine.py            # bundle manifest/revision/hash verifier
│   ├── sanitize_git_error.py       # fail-closed Git-error sanitizer
│   ├── build_agensi_bundle.py      # reproducible marketplace bundle + manifest
│   ├── check_security_invariants.py
│   └── benchmark_large_project.py
├── docs/
│   ├── Home.md                     # Obsidian vault index
│   ├── agent-context.md            # persistent agent brief
│   ├── PRODUCT_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── DIAGNOSTIC_RULES.md
│   ├── REPORT_SCHEMA.md
│   ├── SECURITY_MODEL.md
│   ├── TEST_STRATEGY.md
│   ├── PHASE_ROADMAP.md
│   ├── CLI.md
│   ├── TROUBLESHOOTING.md
│   ├── LIMITATIONS.md
│   ├── RELEASING.md
│   ├── security/
│   │   └── PHASE_8_SECURITY_REVIEW.md
│   ├── examples/
│   │   └── report.example.json
│   ├── prompts/                    # archived phase prompts
│   │   ├── README.md
│   │   └── PHASE-2-MASTER-PROMPT.md
│   └── adr/
│       ├── README.md
│       └── ADR-0001..0024
├── schemas/
│   ├── report.schema.json          # authoritative machine contract
│   ├── artifact-manifest.schema.json
│   └── engine-manifest.schema.json # skill bundle integrity contract
├── src/
│   └── release_doctor/
│       ├── __init__.py             # version only
│       ├── __main__.py             # python -m release_doctor
│       ├── cli/
│       │   ├── app.py              # argparse tree, exit-code mapping
│       │   ├── config.py           # release-doctor.toml parsing
│       │   ├── audit.py
│       │   ├── inspect.py
│       │   └── rules.py
│       ├── domain/
│       │   ├── enums.py            # Severity, Confidence, CheckStatus, Readiness
│       │   ├── models.py           # Finding, CheckResult, ModuleResult, AuditReport
│       │   ├── ids.py              # rule/finding id generation
│       │   └── errors.py           # typed engine errors
│       ├── engine/
│       │   ├── context.py          # DiagnosticContext (immutable-ish)
│       │   ├── registry.py         # module registration + ordering
│       │   ├── runner.py           # lifecycle, isolation, aggregation
│       │   ├── readiness.py        # readiness algorithm
│       │   └── policy.py           # CI release policy
│       ├── modules/
│       │   ├── fingerprint/
│       │   ├── dependencies/
│       │   ├── resources/
│       │   ├── framework/
│       │   ├── artifacts/
│       │   ├── installer/
│       │   └── security/
│       ├── parsing/
│       │   ├── python_ast.py       # ast.parse only; never compile/exec
│       │   ├── toml_files.py       # tomllib
│       │   ├── ini_files.py        # configparser
│       │   ├── requirements.py
│       │   ├── pe.py               # minimal PE header parser (struct)
│       │   ├── iss.py              # Inno Setup static parser
│       │   └── archives.py         # read-only listing, no extraction
│       ├── io/
│       │   ├── safe_fs.py          # root-bounded reads, symlink policy
│       │   ├── limits.py           # size/time/count limits
│       │   ├── redaction.py        # secret masking
│       │   └── hashing.py
│       ├── platform/
│       │   ├── capabilities.py     # host capability probe
│       │   ├── known_folders.py    # OS-known Program Files anchors
│       │   ├── windows_trust.py    # ACL/volume/file-identity trust checks
│       │   └── targets.py          # TargetSpec parsing
│       ├── rules/
│       │   ├── catalog.py          # RuleDefinition registry
│       │   └── definitions/        # Python rule metadata by domain
│       ├── reporting/
│       │   ├── json_report.py      # authoritative JSON
│       │   ├── markdown_report.py  # release checklist
│       │   ├── html_report.py      # self-contained executive report
│       │   ├── artifact_manifest.py
│       │   ├── output.py           # format selection + atomic writes
│       │   └── sanitize.py         # recursive redaction
│       └── runtime/
│           └── smoke.py            # V1.1 only; separate command
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   ├── determinism/
│   ├── schema/
│   └── fixtures/projects/          # synthetic projects (see TEST_STRATEGY.md)
└── graphify-out/                   # local knowledge graph (gitignored, regenerable)
```

### Why `src/` layout
- Prevents accidental imports from the repository root during tests.
- Makes installed-package behavior match development behavior.
- Keeps test fixtures from being importable as product code.

### Why not one script per module
The original proposal used `scripts/*.py`. A package with typed models and a registry is required for deterministic aggregation, testing, and future packaging as a bundled skill. The CLI remains a thin entry point. Phase 8 adds a single `scripts/doctor.py` launcher for the Agensi bundle; it only adds `src/` to `sys.path` and calls the existing CLI. It is not a second implementation.

### Agensi skill orchestration
`SKILL.md` is the marketplace contract and the canonical skill source. It runs `doctor
audit` (or the launcher), reads the authoritative JSON report, and explains the findings.
It must not implement a rule, invent a finding, upgrade a heuristic, or claim clean-machine
validation. The installed `doctor` entry point is primary; the launcher is a fallback for a
bundle sandbox. Agensi supports multi-file bundles, and the bundle builder copies the
canonical `SKILL.md` byte-for-byte and verifies the identity. The bundle carries
`engine-manifest.json` (revision, version, source-tree state, required files, and a SHA-256
hash for every other file) and `scripts/verify_engine.py`; the same verifier is embedded
byte-for-byte in both bootstrap blocks and is re-hashed by the generated runner before each
audit. The manifest is an integrity record, not a signature. When the marketplace receives
only `SKILL.md`, the skill provisions an immutable pinned full commit SHA into a
per-revision user cache using Bash 3.2+ on Linux/macOS or PowerShell 5.1+ on Windows, then
always calls the verified runner. A valid cached checkout works offline. Git errors are
reduced to one fail-closed sanitized line by `scripts/sanitize_git_error.py`; raw output is
never printed. See
[ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md) and
[ADR-0024](adr/ADR-0024-skill-self-provisioning.md).

### Distribution packaging
The wheel contains only `src/release_doctor` and its metadata. The sdist is an explicit
allowlist: `src/`, `tests/`, the public product docs, `schemas/`, `scripts/`, `SKILL.md`,
`README.md`, `CHANGELOG.md`, `LICENSE`, and `pyproject.toml`. Internal session notes, status pages,
phase completion records, prompt archives, agent workflow notes, local vault/AI tooling, and
generated output are excluded. The Agensi bundle is built reproducibly by
`scripts/build_agensi_bundle.py` from the same public roots; it never includes internal
notes or caches. Release tooling (`build`, `twine`) lives in the `release` extra and never
becomes a runtime dependency. See
[ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md) and
[RELEASING.md](RELEASING.md).

### Actual layout (Phase 8)

```text
src/release_doctor/
├── __init__.py / __main__.py / version.py
├── cli/
│   ├── app.py          # argparse tree, exit-code mapping, error boundary
│   ├── config.py       # release-doctor.toml parsing and precedence inputs
│   ├── context.py      # shared context construction
│   ├── audit.py        # doctor audit, reporting, policy exit codes
│   ├── inspect.py      # doctor inspect (fingerprinting)
│   └── rules.py        # doctor rules
├── domain/
│   ├── enums.py        # stable classifications
│   ├── models.py       # immutable models + as_dict()
│   ├── ids.py          # rule/finding id validation and fingerprints
│   └── errors.py       # typed exceptions
├── engine/
│   ├── context.py      # DiagnosticContext, Deadline, AuditOptions
│   ├── registry.py     # DiagnosticModule protocol + ModuleRegistry
│   ├── runner.py       # AuditEngine
│   ├── readiness.py    # four-state readiness
│   └── policy.py       # release policy evaluator
├── io/
│   ├── limits.py
│   ├── paths.py        # POSIX project-relative path normalization
│   ├── redaction.py
│   └── safe_fs.py      # bounded reads + deterministic traversal
├── modules/
│   ├── __init__.py     # build_default_registry()
│   ├── support.py      # finding/check construction from rule metadata
│   ├── fingerprint/
│   ├── dependencies/
│   ├── resources/
│   ├── framework/      # Qt/Tkinter/Flet checks
│   ├── artifacts/      # release artifact checks
│   ├── installer/      # Inno Setup checks + NSIS/WiX/MSI detection
│   └── security/       # secrets, release hygiene, Authenticode facts
├── parsing/
│   ├── requirements.py
│   ├── python_ast.py
│   ├── project_structure.py
│   ├── pyinstaller_spec.py
│   ├── resource_paths.py
│   ├── framework_usage.py
│   ├── artifact.py
│   ├── pe.py
│   ├── archive.py
│   ├── iss.py
│   ├── secrets.py
│   ├── authenticode.py
│   └── project_metadata.py
├── platform/
│   ├── capabilities.py
│   ├── known_folders.py
│   ├── windows_trust.py
│   └── targets.py
├── reporting/
│   ├── artifact_manifest.py
│   ├── html_report.py
│   ├── json_report.py
│   ├── markdown_report.py
│   ├── output.py
│   └── sanitize.py
└── rules/
    ├── catalog.py
    └── definitions.py  # SYS + PROJ + DEP + RES + QT + TK + FLET + ART + SEC + INST rules
```

`reporting/` provides the artifact manifest, JSON/Markdown/HTML writers, recursive
redaction, and atomic output selection. The `runtime/` package remains V1.1-only and is not
present in V1. `DoctorReport.as_dict()` remains the authoritative serialization used by the
JSON writer and schema tests. `SKILL.md` and `scripts/doctor.py` orchestrate the CLI; they
do not contain diagnostics.

---

## 3. Component responsibilities

| Component | Owns | Must not |
|---|---|---|
| `cli` | Argument parsing, config merge, exit codes, human rendering | Contain diagnostics |
| `engine.runner` | Module ordering, execution, isolation, aggregation | Know framework details |
| `engine.readiness` | Readiness computation | Read files |
| `engine.policy` | CI policy evaluation | Change findings |
| `engine.context` | Project profile, limits, capabilities, redactor, deadline | Allow unrestricted filesystem access |
| `modules.*` | One diagnostic domain each | Import other modules directly; execute target code |
| `modules.framework` | Qt/Tkinter/Flet deployment checks | Claim a plugin is missing without an artifact |
| `modules.artifacts` | Release-tree inventory, expected files, PE facts, layout | Launch the executable or extract archives |
| `parsing.*` | Safe parsing of one format | Decide severity |
| `parsing.resource_paths` | Static path-expression evaluation and resource detection | Read or execute target files |
| `parsing.pyinstaller_spec` | Static spec AST extraction | Execute or import a spec |
| `parsing.framework_usage` | Static Qt/Tk/Flet API and config detection | Import or execute framework code |
| `parsing.artifact` | Bounded, symlink-safe artifact inventory | Follow symlinks or traverse development dirs |
| `parsing.pe` | Read-only PE header/resource parsing | Load, map, or execute the executable |
| `parsing.archive` | Bounded archive listing | Extract archive members |
| `io.safe_fs` | Root-bounded reads, symlink/size checks | Follow links outside root |
| `io.paths` | POSIX project-relative path normalization for models and reports | Change absolute paths or perform filesystem access |
| `io.redaction` | Mask secrets before evidence/report/logging | Retain raw secret values |
| `platform.capabilities` | Detect host tools/OS features | Assume Windows on non-Windows |
| `rules.catalog` | Rule metadata, IDs, default severity/confidence policy | Implement check logic |
| `reporting.artifact_manifest` | Deterministic artifact manifest and writer | Execute artifact content |
| `reporting.*` | Serialize models; schema versioning | Recompute findings |

---

## 4. Diagnostic module interface contract

Phase 1 implements this contract. Names below are normative.

### 4.1 Protocol

```python
# Conceptual contract — implemented in Phase 1, not Phase 0.
from typing import Protocol, FrozenSet


class DiagnosticModule(Protocol):
    module_id: str  # "fingerprint", "dependencies", ...
    module_name: str  # human-readable
    requires: Collection[str]  # module_ids that must run first
    required_capabilities: Collection[str]  # e.g. {"HOST_WINDOWS", "SIGNTOOL"}
    applies_to: Collection[str]  # target ids, or {"*"}

    def run(self, ctx: "DiagnosticContext") -> "ModuleResult": ...
```

Phase 1 implements this protocol without `module_version`; rule-set versioning lives in the
rule catalog. `Collection[str]` accepts tuples, lists, sets, and frozensets.

### 4.2 Context

`DiagnosticContext` is constructed once per audit and passed read-only to modules. It exposes:

- `project_root: Path` — resolved, root-bounded.
- `artifact_root: Path | None` — explicit release directory.
- `installer_path: Path | None`.
- `profile: ProjectProfile` — empty before fingerprint runs, then populated from the
  fingerprint module's result (ADR-0013).
- `host: HostInfo` — OS, arch, Python version, capability set.
- `target: TargetSpec` — target OS/arch/id and whether explicit or inferred.
- `limits: Limits` — file size/count/time limits.
- `redactor: Redactor`.
- `deadline: Deadline` — cooperative cancellation.
- `options: AuditOptions` — verbosity and future include/exclude configuration.

Phase 1 does not implement a context logger; modules use module-local loggers and must
redact before logging. Modules must not mutate the context. Derived data is returned in
`ModuleResult`. In Phase 2 the engine replaces `current_context.profile` after a module
returns a non-null `project_profile`; only `fingerprint` does so.

### 4.3 Module result

```python
@dataclass(frozen=True)
class ModuleResult:
    module_id: str
    module_name: str
    status: CheckStatus  # PASSED / FAILED / WARNING / SKIPPED / ERROR / NOT_APPLICABLE
    checks: tuple[CheckResult, ...]
    findings: tuple[Finding, ...]
    errors: tuple[ModuleError, ...]
    duration_ms: int
    notes: tuple[str, ...]
    skip_reason: SkipReason | None
    project_profile: ProjectProfile | None  # set only by fingerprint (ADR-0013)
```

A module returns one `CheckResult` per rule it evaluated, even when the rule passes. This makes coverage auditable.

**Module status aggregation:** `ERROR` if any check errored; else `FAILED` if any check failed; else `WARNING` if any check warned; else `SKIPPED` if all applicable checks were skipped; else `NOT_APPLICABLE` if all checks were not applicable; else `PASSED`.

### 4.4 Check result

```python
@dataclass(frozen=True)
class CheckResult:
    check_id: str  # rule id, e.g. "QT-001"
    module_id: str
    status: CheckStatus
    severity: Severity | None  # None for NOT_APPLICABLE/SKIPPED
    confidence: Confidence | None
    title: str
    finding_ids: tuple[str, ...]
    skip_reason: str | None  # CAPABILITY_UNAVAILABLE, TARGET_MISMATCH, ...
    detail: str | None  # short, redacted
```

### 4.5 Finding

Normative field list is in [REPORT_SCHEMA.md](REPORT_SCHEMA.md#8-finding-object). Modules construct findings only through the catalog metadata so severity/confidence defaults cannot drift.

### 4.6 Registration and ordering

- Registration is explicit: `registry.register(module_instance)` from `build_default_registry()`.
- No import-time side effects beyond registration.
- Execution order is deterministic:
  1. topological order by `requires`;
  2. tie-break by a fixed module priority: `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`, `installer`, `security`;
  3. stable alphabetical order for unknown modules.
- Cycles are a startup error (`SYS-001`), not a runtime surprise.
- Phase 6's `build_default_registry()` registers `fingerprint`, `dependencies`,
  `resources`, `framework`, `artifacts`, `installer`, and `security`.

### 4.7 Module dependencies (V1)

```mermaid
flowchart LR
    FP["fingerprint"] --> DEP["dependencies"]
    FP --> RES["resources"]
    FP --> FW["framework"]
    FP --> ART["artifacts"]
    FP --> INST["installer"]
    FP --> SEC["security"]
    FW --> ART
    ART --> INST
```

- `dependencies`, `resources`, `framework`, `security` require `fingerprint`.
- `artifacts` requires `fingerprint`; it also consumes framework profile when present.
- `installer` requires `fingerprint`; it consumes artifact layout when present.
- No module imports another module's Python code. Shared logic lives in `parsing/` or `io/`.
- Phase 2 registers `fingerprint` and `dependencies`; Phase 3 adds `resources`; Phase 4
  adds `framework` and `artifacts`; Phase 5 adds `installer` and `security`.

### 4.8 Error isolation and timeouts

- Each module runs inside a guard. An unhandled exception becomes:
  - module status `ERROR`;
  - a `SYS-002` check with status `ERROR`;
  - an `errors[]` entry in `completeness`;
  - audit completeness marked `PARTIAL`;
  - remaining modules continue.
- `DiagnosticModuleError` is the controlled equivalent; it also becomes `SYS-002` unless it carries a catalog code.
- Timeouts are cooperative: the engine checks `ctx.deadline.expired()` before each module. If the deadline expires, remaining modules do not run and `SYS-004` is recorded. In-process Python cannot be forcibly interrupted portably.
- Hard timeouts apply only to subprocesses in later phases, never to in-process Python code.
- Keyboard interrupt aborts cleanly with exit code `3`; no partial report files are written.

---

## 5. Diagnostic execution lifecycle

```mermaid
sequenceDiagram
    participant U as User
    participant C as CLI
    participant R as Runner
    participant F as Fingerprint
    participant M as Modules
    participant E as Readiness/Policy
    participant O as Reporters

    U->>C: doctor audit ./project --artifact ./dist/App --ci
    C->>C: parse args + config, validate paths
    C->>R: build context, run audit
    R->>F: run fingerprint first
    F-->>R: ProjectProfile + findings
    R->>M: run remaining modules in order
    M-->>R: ModuleResult per module
    R->>E: aggregate findings + completeness
    E-->>R: readiness + policy result + exit code
    R->>O: write JSON, Markdown, manifest
    O-->>C: output paths
    C-->>U: summary + exit code
```

### Lifecycle stages

1. **Validate** — resolve project/artifact/installer paths; reject missing roots, non-directories, and paths outside allowed boundaries. Invalid input ⇒ exit code `2`.
2. **Fingerprint** — detect project/framework/packager/target. Ambiguity is recorded, not resolved silently.
3. **Plan** — select modules by target and capabilities; compute skipped checks with reasons.
4. **Execute** — run modules in deterministic order with isolation and deadlines.
5. **Aggregate** — deduplicate findings by fingerprint, sort deterministically, compute counts and completeness.
6. **Evaluate** — compute readiness and CI policy independently.
7. **Render** — print the terminal summary. When output is enabled (`--output`,
   `--format`, or `--ci`), write JSON/Markdown/HTML and, with `--artifact`, the artifact
   manifest. A plain audit writes no files.
8. **Exit** — map policy/engine outcome to exit code `0`–`3`. Policy is evaluated for
   every audit, not only in `--ci` mode.

A valid audit with zero modules reports `INCOMPLETE` and leaves readiness/policy
unevaluated; the CLI treats that as an engine failure (`3`) rather than a success claim.

### Determinism rules

- Findings sorted by: severity rank (CRITICAL→INFO), rule_id, relative file path, line, column, title, fingerprint. `F-####` IDs are assigned after sorting.
- Paths in reports are relative to the project root or artifact root; never absolute.
- Project-relative paths use POSIX `/` separators on every host, including Windows. Normalize with `io.paths` before deduplication, sorting, or storage; see [ADR-0021](adr/ADR-0021-posix-project-relative-paths.md).
- Native `pathlib.Path` objects remain the only representation used for filesystem access; absolute and user-configured paths are not rewritten.
- Evidence strings are normalized (UTF-8, `\n` line endings, no timestamps).
- Report `audit_id`, timestamps, and durations are excluded from determinism comparison.
- No network access, no environment-dependent locale formatting, no unordered set iteration in output.
- File hashes use SHA-256.
- Rule catalog version is included in the report.

---

## 6. Rule architecture

**Decision:** diagnostic logic lives in Python; JSON is not used to express checks. See [ADR-0006](adr/ADR-0006-python-first-rule-architecture.md).

```python
@dataclass(frozen=True)
class RuleDefinition:
    rule_id: str  # "RES-003"
    module_id: str
    category: Category
    title: str
    description: str
    default_severity: Severity
    default_confidence: Confidence
    remediation: str
    references: tuple[str, ...]
    applies_to: tuple[str, ...]  # target ids or ("*",)
    required_capabilities: tuple[str, ...]
    optional: bool
```

- Rule metadata is centralized in `rules/definitions/*.py`.
- A rule ID is never reused or renumbered. Retired rules remain in the catalog with `status="retired"`.
- A check may emit zero findings on success; it still emits a `CheckResult`.
- JSON configuration may later select/enable rules or override severity within allowed bounds, but may not define new logic.

---

## 7. Dependency boundaries

```text
cli  ──▶ engine ──▶ modules ──▶ parsing / io / platform / rules
 │         │           │
 │         └──▶ domain ◀┘
 └──▶ reporting ──▶ domain
```

Rules:
- `domain` imports only the standard library. No I/O.
- `parsing` and `io` may import `domain`; they must not import `modules` or `cli`.
- `modules` may import `domain`, `parsing`, `io`, `platform`, `rules`.
- `engine` may import `domain`, `modules`, `rules`, `platform`; it must not import `reporting` or `cli`.
- `reporting` imports `domain`, `io.redaction`, and the schema version; it must not import
  `engine`, `modules`, or `cli`.
- `cli` is the only layer allowed to call `sys.exit` and print to stdout/stderr.
- `runtime` is isolated behind a separate CLI command and must not be imported by static audit code.

### Runtime dependencies
- V1 runtime: **Python standard library only**.
- Optional extras may be introduced only with an ADR and a documented fallback. See [ADR-0011](adr/ADR-0011-stdlib-first-dependency-policy.md).
- Development dependencies: `pytest`, `pytest-cov`, `jsonschema`, `ruff`, `mypy`.

---

## 8. Error handling strategy

| Error class | Example | Behavior | Exit code |
|---|---|---|---|
| Input error | Project path missing, bad `--target` | Print actionable message; no report | `2` |
| Configuration error | Invalid `release-doctor.toml` | Print path/line; no report | `2` |
| Check-level error | Malformed `pyproject.toml` | `CheckResult.status=ERROR`, finding `SYS-003`, continue | policy decides |
| Module error | Unexpected exception in module | Module `ERROR`, completeness `PARTIAL`, continue | policy decides (`1` by default) |
| Engine error | Registry cycle, invariant violation | Abort audit; no success claim | `3` |
| Policy failure | Finding at/above threshold or incomplete audit | `policy.result=FAIL`; report records the failure | `1` |
| Output error | Existing report file without `--force`, invalid output path | Nothing is written | `2` |
| Incomplete audit | Required check skipped/errored | Completeness `PARTIAL`; readiness ≤ `REVIEW_REQUIRED` | `1` unless `--allow-incomplete` |
| Interrupted | Ctrl+C | Clean shutdown; no partial report file | `3` |

Rules:
- Never catch `KeyboardInterrupt` or `SystemExit` in module guards.
- Never convert an operational error into `PASSED`.
- Error findings use `SYS-###` rule IDs and `status=ERROR`.
- Exception messages in reports are redacted and truncated; tracebacks go to debug logs only, never to the JSON report.

---

## 9. Reporting architecture

**Phase 6 status:** JSON, Markdown, and HTML writers are implemented, along with
`reporting/output.py` for format selection and atomic writes and `reporting/sanitize.py`
for recursive redaction. `reporting/artifact_manifest.py` writes the manifest when
`--artifact` is supplied and output is enabled.

- **JSON is authoritative.** Markdown and HTML are renderings of the same `DoctorReport` model.
- `schemas/report.schema.json` is the machine contract. Report writers validate against it in tests.
- `schema_version` uses `MAJOR.MINOR`; MAJOR changes are breaking, MINOR additions are backward-compatible. See [REPORT_SCHEMA.md](REPORT_SCHEMA.md#14-versioning-strategy).
- The report contains `checks` (coverage) separately from `findings` (problems). A consumer can detect incomplete coverage without parsing prose.
- Report writing is opt-in: `--output`, `--format`, or `--ci`. A plain audit is read-only.
- Output directory default: `release-doctor-output/` relative to the project root, overridable with `--output`. A relative `--output` path is also resolved against the project root, not the current working directory.
- File names are fixed:
  - `release-doctor-report.json`
  - `release-doctor-report.html`
  - `release-checklist.md`
  - `artifact-manifest.json`
- Writing is atomic per file: write to a temporary file in the output directory, then replace.
- Existing output files are not replaced unless `--force` is supplied; otherwise the CLI
  exits `2` before writing anything. No timestamped suffixes are generated.
- `--ci` writes JSON only and disables HTML. `--ci --format markdown` writes JSON and
  Markdown; `--ci --format html`/`all` exits `2`.
- Every format applies redaction before serialization. HTML escapes every dynamic value,
  uses inline CSS only, includes a restrictive Content-Security-Policy, and references no
  external scripts, stylesheets, images, or fonts.

---

## 10. CI/CD integration architecture

**Phase 6 status:** the CLI exposes `--ci`, `--fail-on`, `--required-check`,
`--allow-incomplete`, `--output`, `--format`, `--force`, and `--config`. Policy is applied
to every audit; `--ci` changes interaction and output behavior.

Command:

```bash
doctor audit ./project --artifact ./dist/MyApp --ci --fail-on high
```

### Noninteractive behavior
- `--ci` disables prompts, color, progress spinners, and HTML generation.
- Always writes JSON to the output directory.
- Never launches executables or installers.
- Missing required inputs are errors, not prompts.

### Configuration
`release-doctor.toml` is auto-discovered at the project root; `--config PATH` selects
another file. Precedence is CLI > config > defaults. Supported sections are `[policy]`
(`fail-on`, `required-checks`, `allow-incomplete`), `[scan]` (`exclude`), and
`[scan.limits]`. Unknown keys exit `2`. See [CI.md](CI.md).

### Policy model

```python
@dataclass(frozen=True)
class ReleasePolicy:
    profile: str
    fail_on: Severity
    required_checks: tuple[str, ...]
    allow_incomplete: bool
    result: PolicyResult
    blocking_finding_ids: tuple[str, ...]
    reasons: tuple[str, ...]
```

Evaluation order:
1. Any finding with `status=FAILED` and severity ≥ `fail_on` ⇒ policy `FAIL`.
2. Any required check not `PASSED`/`NOT_APPLICABLE` ⇒ `FAIL`.
3. Completeness not `COMPLETE` and not `allow_incomplete` ⇒ `FAIL`.
4. Otherwise `PASS`.

`readiness` and `policy.result` are independent. A report can be `REVIEW_REQUIRED` while policy passes at `--fail-on critical`, but it can never be `READY` if coverage is incomplete.

Target coverage is part of completeness: an unknown, Linux, or macOS target makes the audit
`PARTIAL` and readiness at most `REVIEW_REQUIRED`, so the default policy fails
([ADR-0026](adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md)). Rule-level
`NOT_APPLICABLE` behavior is unchanged.

### Exit codes (authoritative)

| Code | Meaning |
|---|---|
| `0` | Audit completed and configured release policy passed |
| `1` | Audit completed, release policy failed |
| `2` | Invalid input, arguments, or configuration |
| `3` | Internal diagnostic execution failure |

Exit code is computed by `cli`, not by modules. See [ADR-0008](adr/ADR-0008-ci-exit-codes-and-policy.md).

### Machine-readable output
The JSON report includes `policy`, `ci`, `completeness`, `checks`, and `findings`, so external systems can re-evaluate results without parsing HTML. See [REPORT_SCHEMA.md](REPORT_SCHEMA.md).

---

## 11. Platform capability model

A **capability** is a host feature a check needs. A **target** is what the release is for.

- `HostInfo.capabilities` is computed once by `platform.capabilities`.
- Each rule declares `required_capabilities`.
- If a capability is absent, the check is `SKIPPED` with `skip_reason="CAPABILITY_UNAVAILABLE"` and a human-readable `detail`.
- A skipped required check affects readiness and CI policy; it never becomes `PASSED`.
- A rule whose applicability excludes the selected target is `NOT_APPLICABLE`. That is
  rule-level behavior, not a coverage gap. At the audit level, a target with no validated
  release coverage (unknown, Linux, or macOS) is a coverage gap
  ([ADR-0026](adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md)).

Initial capability vocabulary:

| Capability | Meaning |
|---|---|
| `HOST_WINDOWS` | Running on Windows |
| `HOST_LINUX` | Running on Linux |
| `HOST_MACOS` | Running on macOS |
| `SIGNTOOL` | A publisher-verified Microsoft SignTool is available under ADR-0027. Discovery also requires an OS-known Program Files anchor, a fixed NTFS volume, ACL validation, reparse rejection, and containment. In this implementation Increment 2 is blocked, so the flag is false. |
| `WINVERIFYTRUST` | WinVerifyTrust/API-based signature verification available |
| `MSITOOLS` | MSI database inspection tooling available |
| `SEVENZIP` | 7-Zip available for read-only archive listing |
| `PE_PARSER` | Built-in PE parser available (always true in V1) |

Full matrix: [ADR-0007](adr/ADR-0007-host-target-capability-model.md) and [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#9-platform-capability-handling).

---

## 12. Phase 1–8 implementation boundary

Phases 1–6 and 8 are **implemented and verified**. Phase 7 (runtime smoke testing) remains
deferred to V1.1 by [ADR-0009](adr/ADR-0009-runtime-test-separation.md).

Phase 1 provides:
- package skeleton, `pyproject.toml`, `doctor` console script, `python -m release_doctor`;
- domain enums/models with validation and deterministic fingerprints;
- `DiagnosticContext`, limits, deadline, redactor interface;
- module protocol, duplicate-safe registry, deterministic runner, error isolation;
- readiness and policy evaluators;
- `DoctorReport.as_dict()` validated against `schemas/report.schema.json` in tests;
- exit-code mapping and no-execution security tests.

Phase 2 provides:
- `PROJ-001`–`PROJ-011` and `DEP-001`–`DEP-009` rule implementations;
- `fingerprint` and `dependencies` production modules;
- bounded static parsers for TOML, requirements, Python AST, setup metadata, project
  structure, and PyInstaller specs;
- detection evidence/confidence, ranked entry points, scan metadata, and target inference
  (ADR-0014);
- profile handoff from `fingerprint` to later modules and the report (ADR-0013);
- committed fixtures and end-to-end Phase 2 audit tests.

Phase 3 provides:
- `RES-001`–`RES-007` rule implementations and the `resources` production module;
- AST-based resource/path detection with explicit resolution bases (ADR-0015);
- static PyInstaller spec extraction for entry scripts, `datas`, `binaries`,
  `hiddenimports`, `pathex`, hooks, excludes, collection calls, and unresolved expressions;
- bounded ZIP/TAR listing without extraction and Inno Setup text groundwork;
- resource fixtures, unit/integration/security tests, and schema/determinism coverage.

Phase 4 provides:
- `QT-001`–`QT-006`, `TK-001`–`TK-003`, and `FLET-001`–`FLET-003` rule implementations and
  the `framework` production module;
- `ART-001`–`ART-008` rule implementations and the `artifacts` production module;
- read-only PE header/resource parsing and bounded, symlink-safe artifact inventory;
- deterministic artifact manifest construction and schema;
- framework/artifact fixtures, unit/integration/security tests, and schema/determinism
  coverage;
- ADR-0016 for artifact-dependent checks, Windows-first behavior, and manifest boundaries.

Phase 5 provides:
- `SEC-001`–`SEC-011` and `INST-001`–`INST-008` rule implementations and the `security`
  and `installer` production modules;
- pattern-based redaction, static secret scanning, static certificate-table inspection,
  capability-gated Authenticode verification, and Inno Setup text parsing (ADR-0017);
- ADR-0027 Increment 1 OS-root confinement, ACL/reparse validation, and process isolation.
  Increment 2 publisher identity is blocked; no SignTool execution is enabled.

Phase 6 provides:
- JSON, Markdown, and HTML report writers and recursive redaction;
- artifact-manifest integration and `report.artifacts` population;
- `release-doctor.toml` policy/scan/limit configuration and precedence;
- `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`, `--format`,
  `--force`, and `--config`;
- policy evaluation for every audit and exit codes `0|1|2|3` (ADR-0018).

Phase 8 provides:
- the Agensi `SKILL.md` orchestration contract and `scripts/doctor.py` launcher;
- cross-platform CI and release workflows;
- user documentation, a security review, and a performance harness;
- a static security-invariant release gate (ADR-0019).

Runtime execution remains V1.1/Phase 7 and is not implemented.

Acceptance evidence is recorded in [PHASE_ROADMAP.md](PHASE_ROADMAP.md#phase-8--testing-documentation--skillmd)
and the internal Phase 8 record.

---

## 13. Key risks and mitigations

| Risk | Mitigation |
|---|---|
| False positives erode trust | Confidence levels, evidence requirements, seeded fixtures, no severity inflation |
| Target code execution | AST parsing only; no import/exec; subprocess allowlist; security tests |
| Incomplete audits look successful | Coverage-aware readiness; CI fails incomplete audits |
| Platform assumptions | Host/target separation; capability-driven skips |
| Schema drift | JSON Schema + schema tests + versioning ADR |
| Framework complexity | Qt rules shared; Tkinter/Flet isolated; V1 scope narrowed |
| Over-engineering | Python-first rules; stdlib-only runtime; no plugin discovery |
| Maintainer burden | Rule catalog versioned; references recorded; tests per rule |

---

## 14. Architectural challenge review

The original proposal was challenged before adoption. The answers below are binding for V1.

| Question | Decision and rationale |
|---|---|
| 1. Is Tkinter + PySide6 + PyQt6 + Flet too ambitious for V1? | Yes if "support" means universal compatibility. V1 defines a finite rule set for Tkinter/PySide6/PyQt6 and keeps Flet partial. See [ADR-0010](adr/ADR-0010-v1-scope-narrowing.md). |
| 2. Should PyInstaller be the only fully supported packager? | Yes. It is the only packager with deep spec/artifact semantics implemented and tested in V1. Others are detection-only. |
| 3. Are the modules separated appropriately? | Yes: seven static domains plus a separate runtime command. `fingerprint` runs first; `artifacts` consumes the framework profile; `installer` consumes the artifact layout. Modules never import each other. |
| 4. Should runtime testing be excluded from V1? | Yes. Execution is the highest-risk operation and is deferred to V1.1 behind a separate approved command. See [ADR-0009](adr/ADR-0009-runtime-test-separation.md). |
| 5. Which diagnostics are actually deterministic? | File presence/absence, parsed metadata, AST facts, PE header fields, hashes, static Inno Setup sections, declared-vs-used dependencies. Runtime behavior, SmartScreen reputation, and remote certificate status are not deterministic. |
| 6. Which checks require native Windows functionality? | Authenticode chain validation, timestamp verification, WinVerifyTrust results, installer execution semantics, and SmartScreen behavior. PE header facts do not. |
| 7. Can useful artifact inspection be done from Linux? | Yes for file manifest, hashes, PE machine/subsystem, expected DLL/plugin presence, and development-artifact detection. Signature-chain checks are skipped, so readiness cannot be `READY`. |
| 8. Is JSON sufficient for configurable diagnostic rules? | No. JSON is used for report data and future selection/overrides only; check logic is Python. See [ADR-0006](adr/ADR-0006-python-first-rule-architecture.md). |
| 9. What are the biggest false-positive risks? | Dynamic imports, literal path assumptions, dev dependencies in non-production files, optional Qt plugins, monorepos, test fixtures that look like secrets, and custom PyInstaller hooks. Controls are in [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#7-false-positive-prevention). |
| 10. What should be postponed? | Runtime execution, Nuitka/pyside6-deploy deep diagnostics, `flet build` internals, NSIS/MSI deep inspection, macOS/Linux target deep checks, and automatic fixes. |

### Changes from the original proposal

| Change | Why | Affected phases |
|---|---|---|
| Package layout instead of `scripts/*.py` | Typed models, deterministic aggregation, testability | 1–8 |
| Python-first rules instead of JSON rule logic | Checks require AST/PE/cross-file logic | 2–5 |
| Flet limited to partial, not full | Different toolchain; avoids shallow claims | 4 |
| Runtime test deferred to V1.1 | Security surface; static engine must mature first | 7 |
| Report schema + coverage model added | CI and honest readiness require machine-readable coverage | 1, 6 |
| Installer scope limited to Inno Setup deep, NSIS/MSI detection | Static semantics differ; avoids overclaiming | 5 |
| Stdlib-only runtime | Install simplicity and supply-chain safety | 1–8 |

