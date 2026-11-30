# Architecture — Python Desktop Release Doctor

- **Status:** Phase 2 implemented (authoritative for technical structure)
- **Version:** 0.1
- **Date:** 2026-11-30
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [SECURITY_MODEL.md](SECURITY_MODEL.md), [PHASE_ROADMAP.md](PHASE_ROADMAP.md)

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

- `fingerprint` module: project name, Python requirement, framework + confidence,
  packager/mode, dependency manager, build backend, entry points, target ambiguity;
- `dependencies` module: declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform markers, dev-dependency leakage, unpinned
  dependencies, metadata inconsistencies, native-extension notices;
- static parsers: `tomllib`, `ast`, `configparser`, requirements, PyInstaller specs;
- profile handoff from `fingerprint` to later modules and the report (ADR-0013);
- `PROJ-001`–`PROJ-011` and `DEP-001`–`DEP-009` rule implementations;
- committed fixtures and 159 tests.

The production registry now contains two modules. Report writers remain Phase 6.

---

## 2. Proposed repository structure

Phase 0 creates only documentation, schemas, and repository configuration. Phases 1–2 create the implemented package below.

```text
python-desktop-release-doctor/
├── AGENTS.md
├── README.md
├── opencode.json
├── pyproject.toml                  # Phase 1
├── .gitignore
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
│   ├── examples/
│   │   └── report.example.json
│   └── adr/
│       ├── README.md
│       └── ADR-0001..0013
├── schemas/
│   └── report.schema.json          # authoritative machine contract
├── src/
│   └── release_doctor/
│       ├── __init__.py             # version only
│       ├── __main__.py             # python -m release_doctor
│       ├── cli/
│       │   ├── app.py              # argparse tree, exit-code mapping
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
│       │   └── targets.py          # TargetSpec parsing
│       ├── rules/
│       │   ├── catalog.py          # RuleDefinition registry
│       │   └── definitions/        # Python rule metadata by domain
│       ├── reporting/
│       │   ├── json_report.py
│       │   ├── markdown_report.py
│       │   ├── artifact_manifest.py
│       │   └── html_report.py      # later phase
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
The original proposal used `scripts/*.py`. A package with typed models and a registry is required for deterministic aggregation, testing, and future packaging as a bundled skill. The CLI remains a thin entry point.

### Actual Phase 1/2 layout

```text
src/release_doctor/
├── __init__.py / __main__.py / version.py
├── cli/
│   ├── app.py          # argparse tree, exit-code mapping, error boundary
│   ├── context.py      # shared context construction
│   ├── audit.py        # doctor audit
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
│   ├── redaction.py
│   └── safe_fs.py      # bounded reads + deterministic traversal
├── modules/
│   ├── __init__.py     # build_default_registry()
│   ├── support.py      # finding/check construction from rule metadata
│   ├── fingerprint/
│   └── dependencies/
├── parsing/
│   ├── requirements.py
│   ├── python_ast.py
│   ├── pyinstaller_spec.py
│   └── project_metadata.py
├── platform/
│   ├── capabilities.py
│   └── targets.py
└── rules/
    ├── catalog.py
    └── definitions.py  # SYS + PROJ + DEP rules
```

`reporting/`, `runtime/`, and the resource/framework/artifact/installer/security module
packages are planned for later phases. `DoctorReport.as_dict()` exists for schema validation,
not file output.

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
| `parsing.*` | Safe parsing of one format | Decide severity |
| `io.safe_fs` | Root-bounded reads, symlink/size checks | Follow links outside root |
| `io.redaction` | Mask secrets before evidence/report/logging | Retain raw secret values |
| `platform.capabilities` | Detect host tools/OS features | Assume Windows on non-Windows |
| `rules.catalog` | Rule metadata, IDs, default severity/confidence policy | Implement check logic |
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
- Phase 2's `build_default_registry()` registers `fingerprint` and `dependencies`; later phases add the remaining modules.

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
- Phase 2 registers `fingerprint` and `dependencies`; the full graph is the target contract for Phases 3–5.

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
- Keyboard interrupt aborts cleanly with exit code `3`; Phases 1–2 write no partial report files.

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
7. **Render** — Phase 6 writes JSON/Markdown/HTML and the artifact manifest. Phases 1–2 stop after evaluation and print a terminal summary.
8. **Exit** — map policy/engine outcome to exit code `0`–`3`.

Phases 1–2 implement stages 1–6 and a terminal summary. A valid audit with zero modules
returns `0`, reports `INCOMPLETE`, and leaves readiness/policy unevaluated.

### Determinism rules

- Findings sorted by: severity rank (CRITICAL→INFO), rule_id, relative file path, line, column, title, fingerprint. `F-####` IDs are assigned after sorting.
- Paths in reports are relative to the project root or artifact root; never absolute.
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
- `reporting` imports `domain` and the schema version; it must not import `engine` or `modules`.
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
| Check-level error | Malformed `pyproject.toml` | `CheckResult.status=ERROR`, finding `SYS-003`, continue | `0` until policy flags exist |
| Module error | Unexpected exception in module | Module `ERROR`, completeness `PARTIAL`, continue | `0` unless engine-fatal |
| Engine error | Registry cycle, invariant violation | Abort audit; no success claim | `3` |
| Policy failure | Finding at/above threshold | `policy.result=FAIL`; no file written yet | `1` once CI flags exist (Phase 6) |
| Incomplete audit | Required check skipped/errored | Completeness `PARTIAL`; readiness ≤ `REVIEW_REQUIRED` | `0` until policy flags exist |
| Interrupted | Ctrl+C | Clean shutdown; no partial report file yet | `3` |

Rules:
- Never catch `KeyboardInterrupt` or `SystemExit` in module guards.
- Never convert an operational error into `PASSED`.
- Error findings use `SYS-###` rule IDs and `status=ERROR`.
- Exception messages in reports are redacted and truncated; tracebacks go to debug logs only, never to the JSON report.

---

## 9. Reporting architecture

**Phase 1–2 status:** no report writers and no output files. `DoctorReport.as_dict()` is the
model serialization used by schema tests; Phase 6 adds the writers.

- **JSON is authoritative.** Markdown and HTML are renderings of the same `DoctorReport` model.
- `schemas/report.schema.json` is the machine contract. Report writers validate against it in tests.
- `schema_version` uses `MAJOR.MINOR`; MAJOR changes are breaking, MINOR additions are backward-compatible. See [REPORT_SCHEMA.md](REPORT_SCHEMA.md#14-versioning-strategy).
- The report contains `checks` (coverage) separately from `findings` (problems). A consumer can detect incomplete coverage without parsing prose.
- Output directory default: `release-doctor-output/` relative to the project root, overridable with `--output`.
- File names are fixed:
  - `release-doctor-report.json`
  - `release-doctor-report.html` (later)
  - `release-checklist.md`
  - `artifact-manifest.json`
- Writing is atomic: write to a temporary file in the output directory, then replace.
- Existing output files are overwritten only with `--force`; otherwise the CLI chooses a timestamped suffix or fails with exit code `2` (decided in Phase 6).

---

## 10. CI/CD integration architecture

**Phase 1–2 status:** exit-code constants and the policy evaluator exist and are tested, but
the CLI does not expose `--ci`, `--fail-on`, `--allow-incomplete`, or report files. The
following describes the Phase 6 integration contract.

Command:

```bash
doctor audit ./project --artifact ./dist/MyApp --ci --fail-on high
```

### Noninteractive behavior
- `--ci` disables prompts, color, progress spinners, and HTML generation.
- Always writes JSON to the output directory.
- Never launches executables or installers.
- Missing required inputs are errors, not prompts.

### Policy model

```python
@dataclass(frozen=True)
class ReleasePolicy:
    fail_on: Severity = Severity.HIGH
    required_checks: tuple[str, ...] = ()
    allow_incomplete: bool = False
    fail_on_skipped_required: bool = True
```

Evaluation order:
1. Any finding with `status=FAILED` and severity ≥ `fail_on` ⇒ policy `FAIL`.
2. Any required check not `PASSED`/`NOT_APPLICABLE` ⇒ `FAIL`.
3. Completeness not `COMPLETE` and not `allow_incomplete` ⇒ `FAIL`.
4. Otherwise `PASS`.

`readiness` and `policy.result` are independent. A report can be `REVIEW_REQUIRED` while policy passes at `--fail-on critical`, but it can never be `READY` if coverage is incomplete.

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

Initial capability vocabulary:

| Capability | Meaning |
|---|---|
| `HOST_WINDOWS` | Running on Windows |
| `HOST_LINUX` | Running on Linux |
| `HOST_MACOS` | Running on macOS |
| `SIGNTOOL` | `signtool.exe` is available |
| `WINVERIFYTRUST` | WinVerifyTrust/API-based signature verification available |
| `MSITOOLS` | MSI database inspection tooling available |
| `SEVENZIP` | 7-Zip available for read-only archive listing |
| `PE_PARSER` | Built-in PE parser available (always true in V1) |

Full matrix: [ADR-0007](adr/ADR-0007-host-target-capability-model.md) and [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#9-platform-capability-handling).

---

## 12. Phase 1/2 implementation boundary

Phases 1 and 2 are **implemented and verified**.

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
- bounded static parsers for TOML, requirements, Python AST, setup metadata, and
  PyInstaller specs;
- profile handoff from `fingerprint` to later modules and the report (ADR-0013);
- committed fixtures and end-to-end Phase 2 audit tests.

Later phases add resources, framework checks, artifacts, installer/security inspection,
report writers, CI flags, and runtime execution. No report files are written yet.

Acceptance evidence is recorded in [PHASE_ROADMAP.md](PHASE_ROADMAP.md#phase-2--project-fingerprinting--dependency-inspection).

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

