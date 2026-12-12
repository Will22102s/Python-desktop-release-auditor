# Diagnostic Rules — Python Desktop Release Auditor

- **Status:** Phase 6 implemented; V1.1 Phase 1 correctness fixes, Phase 3
  coverage-aware artifact semantics, and Phase 4 target-coverage semantics applied
- **Version:** 0.6
- **Date:** 2026-12-11 (V1.1 Phase 3 partial-inventory semantics added 2026-12-11;
  Phase 4 target coverage added 2026-12-12)
- **Rule catalog:** `2026.12.5`
- **Related:** [PRODUCT_SPEC.md](PRODUCT_SPEC.md), [ARCHITECTURE.md](ARCHITECTURE.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [SECURITY_MODEL.md](SECURITY_MODEL.md)

> This document is the authoritative source for **severity, confidence, status, rule identifiers, evidence requirements, and readiness calculation**.
> The wire format is defined in [REPORT_SCHEMA.md](REPORT_SCHEMA.md). If the two disagree, the schema wins for field names and this document wins for meaning.

---

## 1. Severity

Severity describes **impact if the finding is real**.

| Value | Meaning | Typical consequence |
|---|---|---|
| `CRITICAL` | Confirmed serious release or security problem | Data loss, credential exposure, application cannot start, signature invalid |
| `HIGH` | Strong evidence of a problem likely to cause release failure | Missing required runtime component, missing bundled resource, unsigned Windows release |
| `MEDIUM` | Potential reliability, compatibility, or upgrade problem | Path assumptions, plugin uncertainty, dev dependency leakage |
| `LOW` | Recommended improvement | Missing version metadata, unnecessary files, weak hygiene |
| `INFO` | Informational observation | Detection result, manifest detail, unsupported-but-expected configuration |

Severity is **not** a probability. A `HIGH` finding with `LOW` confidence is still high impact, but uncertain. Readiness uses both dimensions.

### Severity inflation is forbidden
A finding must not be raised to `CRITICAL` merely because the category sounds serious. A missing Qt plugin is `HIGH` only when the artifact was inspected and the plugin is required and absent. Otherwise it is at most a `WARNING` with `MEDIUM`/`LOW` confidence.

---

## 2. Confidence

Confidence describes **how strongly the available evidence supports the finding**.

| Value | Meaning | Evidence standard |
|---|---|---|
| `HIGH` | Direct, deterministic evidence | A file required at a known path is absent; a parsed configuration explicitly contradicts a requirement; a signature verification API returned invalid |
| `MEDIUM` | Strong inference with incomplete context | An import is used but not declared; a resource is referenced but not found in a parsed packaging list; a plugin is likely required |
| `LOW` | Heuristic observation requiring human verification | A string looks like a path; a dynamic import pattern exists; an entropy-based secret candidate |

Rules:
- A heuristic observation must never be reported as a confirmed defect.
- `confidence=HIGH` requires evidence that does not depend on guessing intent.
- When context is incomplete (no artifact provided, framework ambiguous), confidence must be lowered or the check must be `SKIPPED`.

### Evidence requirements by finding class

| Class | Status | Minimum evidence | Example |
|---|---|---|---|
| Confirmed defect | `FAILED` | Direct deterministic fact + affected location | Literal `assets/logo.png` referenced and file absent |
| Probable defect | `FAILED` | Deterministic fact, but intent/context inferred | Import used in source, absent from all declared dependencies |
| Heuristic warning | `WARNING` | Pattern match only | `importlib.import_module(name)` with non-literal name |
| Informational | `PASSED`/`INFO` | Observation, no violation claimed | Detected `pysidedeploy.spec`; deep checks unsupported |
| Unverifiable | `NOT_APPLICABLE` | Capability or API unavailable | SmartScreen reputation cannot be calculated locally |

A finding with `status=FAILED` and `confidence=LOW` is allowed only for rules explicitly designed that way (for example, a high-impact secret heuristic), and must carry a `WARNING`-style recommendation ("verify manually"). Default to `WARNING` instead.

---

## 3. Diagnostic status

Status describes **what happened to the check**, not how bad the problem is.

| Value | Meaning | Is it a coverage gap? |
|---|---|---|
| `PASSED` | Check executed; no violation found | No |
| `FAILED` | Check executed; evidence of a violation exists | No (it is a finding) |
| `WARNING` | Check executed; concern or heuristic evidence, not a confirmed defect | No |
| `SKIPPED` | Check did not run because a prerequisite was unavailable | **Yes**, unless the rule is optional |
| `ERROR` | Check could not complete because input was malformed/unreadable or the check itself failed | **Yes** |
| `NOT_APPLICABLE` | Check does not apply to this project/target by design | No |

### Failed vs error — the critical distinction

- `FAILED` means **the check ran and found a problem**. Example: the expected `qwindows.dll` is absent from the inspected artifact.
- `ERROR` means **the check did not produce a trustworthy answer**. Example: `pyproject.toml` is malformed, the file is unreadable, or the parser raised an exception.

An `ERROR` must never be rendered as a failure of the application, and a `FAILED` must never be hidden as an operational error. Both affect readiness differently: `FAILED` can block; `ERROR` creates a coverage gap that prevents `READY`.

### Skip reasons (closed vocabulary)

| Reason | Meaning |
|---|---|
| `CAPABILITY_UNAVAILABLE` | Host lacks a required OS feature or tool |
| `INPUT_NOT_PROVIDED` | Optional input (artifact, installer) was not supplied |
| `TARGET_MISMATCH` | Rule does not apply to the selected target |
| `UNSUPPORTED_PACKAGER` | Packager detected but deep diagnostics are not implemented |
| `DISABLED_BY_CONFIG` | Explicitly disabled by configuration |
| `PROFILE_AMBIGUOUS` | Framework/packager could not be determined reliably |
| `NOT_IMPLEMENTED` | Rule/module exists but its diagnostic logic is not implemented in this build |

`SKIPPED` checks always carry a `skip_reason` and a human-readable `detail`. They are listed in `completeness.skipped_checks`.

### Finding statuses
Findings use a restricted set: `FAILED`, `WARNING`, `ERROR`, `INFO`.
- `FAILED` — evidence of a violation.
- `WARNING` — concern or heuristic, not a confirmed defect.
- `ERROR` — operational failure represented as a finding.
- `INFO` — informational observation; never affects readiness or policy.

`PASSED`, `SKIPPED`, and `NOT_APPLICABLE` are **check-only** states and must not appear as finding statuses.

---

## 4. Rule identifiers

Format: `<PREFIX>-<three digits>`.

| Prefix | Domain | Module |
|---|---|---|
| `PROJ` | Project fingerprinting and metadata | `fingerprint` |
| `DEP` | Dependency metadata and imports | `dependencies` |
| `RES` | Resources and path assumptions | `resources` |
| `QT` | PySide6/PyQt6 shared Qt checks | `framework` |
| `TK` | Tkinter checks | `framework` |
| `FLET` | Flet checks | `framework` |
| `ART` | Release artifact checks | `artifacts` |
| `INST` | Installer/upgrade checks | `installer` |
| `SEC` | Security and distribution checks | `security` |
| `RUN` | Runtime smoke test (V1.1) | `runtime` |
| `SYS` | Engine/system diagnostics | engine |

Rules:
- IDs are permanent. Never reuse or renumber a retired rule.
- New rules take the next free number in their prefix.
- Rule metadata lives in `rules/definitions/` as Python (see [ADR-0006](adr/ADR-0006-python-first-rule-architecture.md)).
- Every `CheckResult.check_id` references a catalog rule.
- Every `Finding.rule_id` references the same rule.

### Categories

`project`, `dependencies`, `resources`, `framework`, `artifact`, `installer`, `security`, `distribution`, `engine`, `runtime`.

Category is used for grouping in reports. It is not a severity signal.

---

## 5. Rule catalog (V1 target)

This is the planned V1 catalog. Phase 2 implements the `PROJ` and `DEP` rules; later phases implement the remaining rows. Implementation phases are noted.

Legend: **P2** fingerprint/dependencies, **P3** resources/static analysis, **P4** framework/artifacts, **P5** security/installer, **P7** runtime (V1.1).

### 5.1 Project fingerprinting (`PROJ`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `PROJ-001` | No recognized project metadata found | `MEDIUM` | `HIGH` | P2 |
| `PROJ-002` | Project metadata contains contradictory or incomplete fields | `MEDIUM` | `HIGH` | P2 |
| `PROJ-003` | Python requirement is missing | `LOW` | `HIGH` | P2 |
| `PROJ-004` | Python requirement is incompatible with detected code/target | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-005` | Multiple dependency managers detected | `LOW` | `HIGH` | P2 |
| `PROJ-006` | Multiple desktop frameworks detected | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-007` | No entry point could be identified | `MEDIUM` | `MEDIUM` | P2 |
| `PROJ-008` | No desktop packager detected | `HIGH` | `MEDIUM` | P2 |
| `PROJ-009` | Target platform could not be determined | `MEDIUM` | `HIGH` | P2 |
| `PROJ-010` | Custom build backend declared | `INFO` | `HIGH` | P2 |
| `PROJ-011` | Virtual environment found inside project tree | `INFO` | `HIGH` | P2 |
| `PROJ-012` | Target is outside validated release coverage | `HIGH` | `HIGH` | V1.1 |

### 5.2 Dependency inspection (`DEP`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `DEP-001` | Imported module is not declared as a dependency | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-002` | Declared dependency is never imported | `INFO` | `MEDIUM` | P2 |
| `DEP-003` | Dynamic import detected | `LOW` | `MEDIUM` | P2 |
| `DEP-004` | Possible hidden import for PyInstaller | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-005` | Platform-specific import lacks an environment marker | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-006` | Development dependency included in production configuration | `HIGH` | `MEDIUM` | P2 |
| `DEP-007` | Production dependency is unpinned | `LOW` | `HIGH` | P2 |
| `DEP-008` | Dependency metadata files disagree | `MEDIUM` | `MEDIUM` | P2 |
| `DEP-009` | Native extension dependency requires platform-specific handling | `INFO` | `HIGH` | P2 |

#### 5.2.1 Support distributions

Some distributions ship runtime libraries or bindings for a base package without
providing that base package's importable modules.

- `PySide6-Essentials` provides the `PySide6` import package, so it satisfies a `PySide6`
  import for `DEP-001`. `pyside6-addons` is treated as part of the `PySide6` family for
  `DEP-002` but is not yet a verified `DEP-001` provider.
- `PyQt6-Qt6` and `PyQt6-sip` provide the Qt runtime and sip bindings. They do **not**
  provide the `PyQt6` Python modules, so they never satisfy a `PyQt6` import for `DEP-001`.
  When `PyQt6` is imported, they are treated as used by `DEP-002`; when it is not, they
  remain eligible for `DEP-002`.
- A support distribution is never hidden merely because it declares a related name. The
  base import must actually be used by first-party source.
- Each `DEP-002` finding carries the dependency name in its finding title so multiple
  unused declarations do not collapse into one fingerprint.

#### 5.2.2 DEP-006 semantics

- **Two independent triggers.** `DEP-006` reports either (a) a dependency declared only as a
  development dependency that is imported by first-party application source, or (b) a
  known development-only tool declared as a production dependency *and* imported by
  first-party source or listed as a PyInstaller hidden import.
- **A declaration alone is not a finding.** `pytest`, `mypy`, `black`, `ruff`, `coverage`,
  `flake8`, `isort`, `hypothesis`, `nox`, `tox`, and `pytest-cov` are only reported when
  the code or packaging configuration actually references them. A dev dependency in
  `requirements-dev.txt` that the application never imports is normal.
- **Test-only imports are not application imports.** The source scan excludes test
  directories, and `TYPE_CHECKING` imports are ignored. An import that exists only in
  tests does not trigger the rule.
- **Local modules win.** A local module or package with the same root name is not treated
  as a third-party development tool.
- **Legitimate runtime use.** If an application genuinely uses a tool such as `coverage`
  at runtime, the finding describes that possibility instead of asserting misuse. Document
  and test the runtime use, or move the package to a development dependency. The finding
  is `MEDIUM` confidence, not proof of a packaging defect.
- **Hidden imports count.** A PyInstaller `hiddenimports` entry for a known development
  tool declared as production is also evidence, because it pulls the tool into the bundle.

### 5.3 Resource and path inspection (`RES`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `RES-001` | Referenced resource file is missing | `HIGH` | `HIGH` | P3 |
| `RES-002` | Resource path depends on the current working directory | `MEDIUM` | `MEDIUM` | P3 |
| `RES-003` | Resource is not covered by statically visible PyInstaller datas | `HIGH` | `MEDIUM` | P3 |
| `RES-004` | One-file build writes to a temporary extracted resource | `MEDIUM` | `MEDIUM` | P3 |
| `RES-005` | External configuration file path is not robust after installation | `MEDIUM` | `MEDIUM` | P3 |
| `RES-006` | Absolute development path found in source or configuration | `MEDIUM` | `HIGH` | P3 |
| `RES-007` | Resource reference is dynamically constructed | `LOW` | `LOW` | P3 |

#### 5.3.1 RES rule semantics (Phase 3)

- **Resolution bases are explicit.** A reference is classified as relative to the project
  root, the process working directory, the source file, `sys._MEIPASS`, the user home, the
  interpreter executable, an absolute path, or dynamic. Only `relative`, `cwd`, and
  `source_dir` references are checked for existence.
- **`RES-001` requires a statically resolvable path.** A literal (or constant-folded) path
  is resolved and checked. Absolute paths are never reported as missing because the target
  machine is unknown; they are `RES-006` instead. Dynamic expressions are `RES-007`.
- **Resource-like is narrower than “any string”.** A path must use a recognized
  resource-loading API (`open`, `Path`, `Image.open`, Qt/Tk/pygame loaders, and similar) or
  a resource/config suffix. A bare string literal is not a resource reference.
- **`RES-002` is a heuristic warning.** Relative literals and `Path.cwd()` expressions may
  work when the application is launched from the project directory and fail from a
  shortcut or another working directory. `RES-002` is never `FAILED`.
- **`RES-003` compares against statically visible `datas`.** A directory entry covers its
  descendants; a glob or unresolved expression lowers confidence. `collect_*`, `Tree`, and
  `glob` calls make coverage uncertain rather than proving absence. The rule does not
  interpret `--add-data`, build scripts, `Makefile`s, environment-driven commands, or CI
  arguments; a resource added there can still be reported. The finding therefore means
  "not covered by the statically inspectable spec `datas`", not "absent from the final
  build".
- **`RES-004` only applies to one-file builds.** A write to a `sys._MEIPASS` path in a
  one-folder build is not reported. Unknown mode is `SKIPPED` (`PROFILE_AMBIGUOUS`).
- **`RES-005` is an external config escape.** A configuration-like path that resolves
  outside the project root (for example `../config.json`) is reported; a normal
  per-user configuration path such as `Path.home()/...` is not.
- **`RES-006` covers source and spec configuration.** Absolute `pathex`, `datas`,
  `binaries`, entry scripts, runtime hooks, and source paths are reported. It never
  becomes `RES-001`.
- **`RES-007` is informational.** A computed path is recorded; no missing-file conclusion
  is reached. It is never `FAILED`.

Evidence requirements: file, line/column where available, the expression, the resolution
base, the resolved project-relative path, and the relevant PyInstaller spec path. Spec
expressions are bounded and never copied from a whole file.

Known limitations: package data collected by custom hooks or build backends may not be
visible; generated resources may not exist in the source tree; extensionless resources are
recognized only through a recognized loader API and a path separator.

### 5.4 Framework inspection (`QT`, `TK`, `FLET`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `QT-001` | Required Qt platform plugin is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `QT-002` | Required Qt core library is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `QT-003` | Required Qt image-format plugin is missing | `MEDIUM` | `MEDIUM` | P4 |
| `QT-004` | Qt plugin path is inconsistent with the artifact layout | `MEDIUM` | `MEDIUM` | P4 |
| `QT-005` | Referenced QML module/resource is not bundled | `MEDIUM` | `MEDIUM` | P4 |
| `QT-006` | Qt translation files are missing for declared locales | `LOW` | `MEDIUM` | P4 |
| `TK-001` | Tcl/Tk runtime data is missing from the artifact | `HIGH` | `HIGH` | P4 |
| `TK-002` | Application icon or image resource is missing | `MEDIUM` | `HIGH` | P4 |
| `TK-003` | Referenced Tk theme is missing | `LOW` | `MEDIUM` | P4 |
| `FLET-001` | `flet build` project detected; deep diagnostics unsupported | `INFO` | `HIGH` | P4 |
| `FLET-002` | Extension may be unsupported by `flet pack` | `MEDIUM` | `MEDIUM` | P4 |
| `FLET-003` | Flet asset is not declared for packaging | `MEDIUM` | `MEDIUM` | P4 |

#### 5.4.1 QT/TK/FLET rule semantics (Phase 4)

- **Framework applicability.** Checks run only for a detected framework. An ambiguous
  framework profile runs the relevant checks with `MEDIUM` confidence; the `PROJ-006`
  ambiguity remains a coverage gap. No framework means `NOT_APPLICABLE`, not `PASSED`.
- **Artifact dependency.** `QT-*` and `TK-*` checks require an inspected artifact. Without
  `--artifact` they are `SKIPPED`/`INPUT_NOT_PROVIDED` and produce no missing-plugin or
  missing-library finding.
- **Windows-first.** V1 Qt and Tkinter artifact checks are defined for Windows targets. A
  non-Windows target makes them `NOT_APPLICABLE`; they are not silently passed. Because the
  target then has no validated artifact/framework coverage, the audit-level target-coverage
  gap also prevents `READY_FOR_MANUAL_VALIDATION` (ADR-0026).
- **QT-001** requires the platform plugin for the selected Windows target
  (`qwindows.dll`/`qwindowsd.dll`). It is `FAILED`/`HIGH` only with an artifact, an
  applicable Qt framework, and a first-party Qt import. A declared-only Qt dependency is
  `SKIPPED`/`PROFILE_AMBIGUOUS`, not a missing-plugin finding.
- **QT-002** requires a Qt core library (`Qt5Core.dll`/`Qt6Core.dll`). It is
  `FAILED`/`HIGH` only with an artifact, an applicable Qt framework, and a first-party Qt
  import.
- **QT-003** is `NOT_APPLICABLE` when source has no literal Qt image-loading API. With
  image usage and an artifact, a missing imageformats directory or common image plugin is
  a `WARNING`/`MEDIUM`, not a confirmed failure.
- **QT-004** checks literal `addLibraryPath`/`setLibraryPaths` values against the artifact.
  Absolute development paths are a warning; they are never treated as a missing plugin.
- **QT-005** checks literal QML loads. A QML file may be matched by relative path or
  basename; absence is a `WARNING`/`MEDIUM`.
- **QT-006** checks literal `.qm` files and locale-style `QTranslator.load` values. No
  translation reference means `NOT_APPLICABLE`; absence is `WARNING`/`LOW`.
- **TK-001** looks for Tcl/Tk data directories or shared libraries. Missing data is
  `FAILED`/`HIGH`.
- **TK-002** checks literal icon/photo references against the artifact. Missing files are
  `FAILED`/`MEDIUM`; missing source files are already `RES-001`.
- **TK-003** treats built-in Tk themes (`alt`, `classic`, `clam`, `default`) as available.
  A custom theme with no matching artifact data is `WARNING`/`LOW`.
- **FLET-001** is `SKIPPED`/`UNSUPPORTED_PACKAGER` when `flet build` configuration is
  detected. It carries an `INFO` observation, not a pass claim.
- **FLET-002** is relevant only to `flet pack`. It warns when a Flet extension package is
  detected and `flet pack` evidence exists; it is `SKIPPED`/`PROFILE_AMBIGUOUS` when the
  packaging method cannot be determined.
- **FLET-003** compares literal Flet asset references with declared assets
  (`ft.app(assets_dir=...)` or `[tool.flet] assets`). Missing source files are `RES-001`,
  not `FLET-003`; only an existing undeclared asset is reported.

### 5.5 Release artifact inspection (`ART`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `ART-001` | Expected executable is missing from the release directory | `CRITICAL` | `HIGH` | P4 |
| `ART-002` | Executable architecture does not match the target | `HIGH` | `HIGH` | P4 |
| `ART-003` | Expected runtime DLL/library is missing | `HIGH` | `MEDIUM` | P4 |
| `ART-004` | Development artifact found in the release directory | `HIGH` | `HIGH` | P4 |
| `ART-005` | Empty directory found in the release directory | `INFO` | `HIGH` | P4 |
| `ART-006` | Unexpectedly large file found in the release directory | `LOW` | `MEDIUM` | P4 |
| `ART-007` | Executable version metadata is missing | `LOW` | `HIGH` | P4 |
| `ART-008` | Release directory contains an unexpected top-level layout | `MEDIUM` | `MEDIUM` | P4 |

#### 5.5.1 ART rule semantics (Phase 4)

- **Artifact required.** Without `--artifact`, every `ART-*` check is
  `SKIPPED`/`INPUT_NOT_PROVIDED` and the audit is a coverage gap. No artifact rule can
  pass without an artifact.
- **Expected executable.** The expected name comes from PyInstaller `EXE(name=...)` or
  `COLLECT(name=...)`, then the project name, then the first entry-point stem. If the
  expected name is absent but exactly one executable exists, that executable is used and a
  note records the name mismatch; multiple executables produce
  `SKIPPED`/`PROFILE_AMBIGUOUS`.
- **ART-001** is `FAILED`/`CRITICAL`/`HIGH` when an expected executable is known and
  absent, or when the artifact contains no executable at all.
- **ART-002** parses the PE machine type and compares it with the target architecture. A
  non-PE main executable is a `FAILED`/`HIGH` mismatch for a Windows target. An unknown
  target architecture is `SKIPPED`/`TARGET_MISMATCH`.
- **ART-003** applies to one-folder Windows PyInstaller/Flet builds. One-file builds are
  `NOT_APPLICABLE`; unknown modes are `SKIPPED`/`PROFILE_AMBIGUOUS`; a missing Python
  runtime DLL is a `WARNING`/`HIGH`/`MEDIUM`. A passing artifact must contain a nonzero,
  parseable PE DLL whose name is `python3.dll`, `python3<digits>.dll`, or a debug variant
  such as `python311_d.dll`. Unrelated names such as `pythoncom.dll` are not the runtime and
  do not pass the check.
- **ART-004** reports source files, VCS metadata, virtual environments, caches, debug
  symbols, installer metadata, and similar development artifacts as `FAILED`/`HIGH`.
  Known development directories are recorded without traversing their contents.
- **ART-005** reports empty directories as `INFO`; it never affects readiness.
- **ART-006** reports files above the 200 MiB review threshold as `WARNING`/`LOW`.
- **ART-007** requires a Windows host in V1. On Linux/macOS it is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`; a missing PE version resource is
  `WARNING`/`LOW`/`HIGH`.
- **ART-008** warns when the executable is nested, when the artifact contains a nested
  `dist/` or `build/` directory, or when the release is wrapped in an extra directory.
- **PE parsing is read-only.** The parser reads DOS/COFF/optional headers, section
  headers, and the resource directory with `struct`. It never loads, maps, imports, or
  executes the file.

#### 5.5.2 Partial artifact inventories (V1.1 Phase 3)

The artifact walk never follows symlinks, junctions, or reparse points. A skipped
symlink, an unreadable entry, or an exhausted depth/count/size bound makes the inventory
`PARTIAL`. It does not, by itself, make the artifact module a generic engine error. A
fatal root error (unresolvable or not a directory) remains `SYS-003`/`ERROR`.

- **Positive evidence is still reported.** A conclusion drawn from a visible regular file
  (wrong architecture, non-PE executable, invalid runtime DLL, development artifact,
  large file, nested layout, visible secret/database/debug file, or unsigned visible main
  executable) keeps its normal finding.
- **Absence is not proven.** When a check would otherwise pass and the inventory is
  partial, it becomes `SKIPPED`/`CAPABILITY_UNAVAILABLE` with a detail naming the
  incomplete reason. A missing expected executable, missing runtime DLL, clean
  development-artifact/large-file/layout result, and `ART-005` empty-directory result are
  never `PASSED` on a partial inventory. `ART-005` requires a complete inventory even for
  positive `INFO` findings.
- **`SYS-003` stays for genuine failures.** A root that cannot be read, an entry that
  cannot be statted or read, malformed PE data, and an exhausted scan bound keep
  `SYS-003`/`ERROR`. A deliberately skipped symlink does not.
- **Module status and readiness.** The artifact module still evaluates visible files and
  returns its normal status; a genuine scan failure keeps `ERROR`. Any skipped check
  makes `completeness.status = PARTIAL` and readiness `REVIEW_REQUIRED`; the default
  policy still fails. The report schema stays `1.0`.
- **Security module coverage.** The security module distinguishes the same cases. A fatal
  artifact root error makes its artifact-dependent checks `ERROR` with the actual root
  error, not a generic bound description, and records a `SYS-003` with the same message.
  The engine collapses identical `(code, message)` records, so the artifact module and the
  security module produce one `SYS-003` in `completeness.errors` rather than a duplicate.
  A bounded partial inventory (skipped symlink entries or exhausted scan limits) keeps
  absence-based `SEC-*` conclusions `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the specific
  reason, while visible positive evidence is still reported.

### 5.6 Installer and upgrade inspection (`INST`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `INST-001` | Installer writes to a protected location without elevation | `HIGH` | `HIGH` | P5 |
| `INST-002` | User data is stored under the installation directory | `HIGH` | `MEDIUM` | P5 |
| `INST-003` | Upgrade may overwrite user configuration or data | `CRITICAL` | `MEDIUM` | P5 |
| `INST-004` | Uninstaller may delete persistent user data | `HIGH` | `MEDIUM` | P5 |
| `INST-005` | Uninstaller is not configured | `MEDIUM` | `HIGH` | P5 |
| `INST-006` | Installer lacks application version metadata | `LOW` | `HIGH` | P5 |
| `INST-007` | Per-user/per-machine install modes are inconsistent | `MEDIUM` | `MEDIUM` | P5 |
| `INST-008` | NSIS/MSI project detected; deep inspection unsupported | `INFO` | `HIGH` | P5 |

#### 5.6.1 INST rule semantics (Phase 5)

- **Inno Setup only.** `.iss` scripts are parsed as text. They are never compiled,
  executed, or evaluated. `[Run]`, `[UninstallRun]`, and `[Code]` content is not run.
- **No installer input.** When no `.iss`, `.nsi`, `.wxs`, or `.msi` input exists, the
  installer module is `NOT_APPLICABLE`; this is not a coverage gap. An unsupported format
  is `SKIPPED`/`UNSUPPORTED_PACKAGER` and is a coverage gap.
- **INST-001** requires an explicit `PrivilegesRequired=lowest` (or `none`) together with a
  `[Files]`/`[Dirs]` destination under a protected token such as `{pf}`, `{commonpf}`,
  `{commonappdata}`, `{win}`, or `{sys}`.
- **INST-002** requires a `[Dirs]` or `[Files]` destination under `{app}` whose normalized
  path contains a user-data segment. Normalization is case-insensitive, treats `/` and `\`
  as separators, and collapses repeated separators. Recognized segments include `data`,
  `config`, `settings`, `user`, `logs`, `userdata`, `user_data`, `user-data`, `appdata`,
  `saves`, and related names; user-data file suffixes such as `.ini`, `.json`, `.sqlite`,
  and `.log` also count. It is `WARNING`/`HIGH`/`MEDIUM`, not a confirmed failure.
- **INST-003** requires a `[Files]` entry under `{app}` whose destination looks like
  configuration or data and whose `Flags` do not contain `onlyifdoesntexist` or
  `uninsneveruninstall`. It is `FAILED`/`CRITICAL`/`MEDIUM`; the `MEDIUM` confidence
  reflects the possibility that the file is a default rather than user data.
- **INST-004** has two forms. An `[UninstallDelete]` entry whose name directly contains a
  user-data hint is reported. A whole-`{app}` deletion is reported only when the installer
  also creates user-data paths under `{app}` (the same evidence used by `INST-002`); the
  evidence lists those paths. A whole-`{app}` deletion without any apparent user-data path
  is not reported.
- **INST-005** is raised only for `Uninstallable=no`.
- **INST-006** is raised when `[Setup] AppVersion` is missing or empty.
- **INST-007** compares `PrivilegesRequired` with `DefaultDirName`: `lowest`/`none` with a
  machine-wide default directory, or `admin`/`poweruser` with a per-user default.
- **INST-008** is an `INFO` finding plus a `SKIPPED`/`UNSUPPORTED_PACKAGER` check for NSIS,
  WiX, or MSI input. Detection is not a pass.

### 5.7 Security and distribution inspection (`SEC`)

| Rule | Title | Default severity | Default confidence | Phase |
|---|---|---|---|---|
| `SEC-001` | Private key material found | `CRITICAL` | `HIGH` | P5 |
| `SEC-002` | Environment/secret file included in project or release | `CRITICAL` | `HIGH` | P5 |
| `SEC-003` | Likely API key or access token found | `HIGH` | `MEDIUM` | P5 |
| `SEC-004` | Development database found in release | `HIGH` | `HIGH` | P5 |
| `SEC-005` | Debug log or crash dump found in release | `MEDIUM` | `HIGH` | P5 |
| `SEC-006` | Windows executable is unsigned | `HIGH` | `HIGH` | P5 |
| `SEC-007` | Authenticode signature is invalid | `CRITICAL` | `HIGH` | P5 |
| `SEC-008` | Signing certificate is expired or not yet valid | `HIGH` | `HIGH` | P5 |
| `SEC-009` | Signature is not timestamped | `MEDIUM` | `HIGH` | P5 |
| `SEC-010` | Signer identity does not match declared publisher | `MEDIUM` | `MEDIUM` | P5 |
| `SEC-011` | SmartScreen reputation cannot be determined locally | `INFO` | `HIGH` | P5 |

#### 5.7.1 SEC rule semantics (Phase 5)

- **Secrets are never echoed.** Evidence records the relative path, line, pattern class,
  and value length. A value is never copied into a finding, log, stdout, stderr, or report.
  `SEC-001` and `SEC-003` evidence is marked `redacted=true`.
- **SEC-001** matches a PEM/OpenSSH private-key block. It is `FAILED`/`CRITICAL`/`HIGH`.
- **SEC-002** matches credential file names: `.env`, non-example `.env.*`, `.netrc`,
  `.pgpass`, `credentials.json`, `secrets.json`, `id_rsa`, `id_dsa`, `id_ecdsa`,
  `id_ed25519`, `.pfx`, `.p12`, `.key`, `.jks`, `.keystore`, and `.ppk`. Documentation
  templates such as `.env.example`, `.env.sample`, and `.env.template` are excluded.
  Public `*.pem`/`*.crt` files are not `SEC-002`; a private-key block inside them is
  `SEC-001`.
- **SEC-003** matches reserved provider token prefixes (`sk-`, `ghp_`, `github_pat_`,
  `xox[baprs]-`, `AKIA`, `AIza`, `glpat-`, `npm_`) at `HIGH`/`MEDIUM`, and
  credential-shaped assignments at `MEDIUM`/`LOW`. Placeholders, code expressions, paths,
  URLs, and e-mail addresses are not reported.
- **SEC-004/SEC-005** inspect the release artifact only. Without `--artifact` they are
  `SKIPPED`/`INPUT_NOT_PROVIDED`. A database suffix or a log/crash-dump suffix is
  required; the checks do not inspect file contents.
- **SEC-001–SEC-005 on a partial inventory.** Visible hits are still reported. A clean
  result requires the relevant scan to be complete: `SEC-001`–`SEC-003` need both the
  project scan and the artifact inventory complete, and `SEC-004`/`SEC-005` need the
  artifact inventory complete. Otherwise the clean check is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the specific incompleteness reason. A fatal
  artifact root error instead makes those checks `ERROR` with the root error and records a
  `SYS-003`; the engine collapses the identical artifact-module record into one. `SEC-006`–`SEC-010` run only when the main
  executable is positively identified and visible; on a partial inventory the "only
  visible executable" fallback is disabled, so an unnamed single executable leaves the
  signature checks `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- **SEC-006** is raised as `FAILED`/`HIGH`/`HIGH` when the main Windows PE has no embedded
  certificate table. A non-empty certificate table means a signature blob exists; without
  a publisher-verified verifier the signature checks are `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
  Under ADR-0027 the verifier is Microsoft SignTool discovered only under an OS-known
  Program Files anchor on a Windows host, after fixed-volume/NTFS, ACL, reparse, and
  containment checks. `ProgramFiles*` environment variables, `PATH`, the current working
  directory, relative `PATH` entries, the project, and the artifact are never searched.
  **Increment 1 is implemented; Increment 2 (publisher identity) is blocked, so `SIGNTOOL`
  is false and no SignTool execution occurs.** Catalog signing is not ruled out by an empty
  table and is documented as a limitation.
- **SEC-007** is `FAILED`/`CRITICAL`/`HIGH` only when a verifier reports a recognized
  rejection marker. Unrecognized or localized output is `UNVERIFIED`, which leaves
  `SEC-007`/`SEC-008` `SKIPPED`/`CAPABILITY_UNAVAILABLE` rather than asserting an invalid
  signature.
- **SEC-008** is `FAILED`/`HIGH`/`HIGH` only when a verifier reports an expired or
  not-yet-valid certificate.
- **SEC-009** is `WARNING`/`MEDIUM`/`HIGH` when the signature is valid but not timestamped.
- **SEC-010** compares the verifier's signer name with the declared publisher from
  `[project].authors` or Poetry authors. It is `SKIPPED`/`INPUT_NOT_PROVIDED` without a
  declared publisher and `SKIPPED`/`CAPABILITY_UNAVAILABLE` without a signer name.
- **SEC-011** is always `NOT_APPLICABLE` and carries guidance only. It never reports trust,
  distrust, or reputation.

### 5.8 Engine/system (`SYS`)

| Rule | Title | Status when raised | Phase |
|---|---|---|---|
| `SYS-001` | Module dependency cycle or registry invariant failure | `ERROR` | P1 |
| `SYS-002` | Diagnostic module crashed | `ERROR` | P1 |
| `SYS-003` | Input file could not be parsed or read | `ERROR` | P1 |
| `SYS-004` | Diagnostic module exceeded its time budget | `ERROR` | P1 |
| `SYS-005` | Packager is detected but not supported for deep diagnostics | `SKIPPED` / `UNSUPPORTED_PACKAGER` | P2 |

Packager detection inspects specs, `[tool.*]` tables, known dependency names, canonical
`cx_Freeze`/`py2exe` imports and `setup()` options in `setup.py` (including the
`setuptools.setup(...)`/`distutils.core.setup(...)` attribute form), `pysidedeploy.spec`, and
`*.nuitka-project`. A detected but unsupported packager produces `SYS-005` and prevents
`READY`; a project with no recognized packager remains eligible for `PROJ-008`.

### 5.9 Runtime smoke test (`RUN`, V1.1 only)

| Rule | Title | Default severity | Phase |
|---|---|---|---|
| `RUN-001` | Approved executable failed to launch | `HIGH` | P7 |
| `RUN-002` | Application did not reach the startup deadline | `HIGH` | P7 |
| `RUN-003` | Application exited with a non-zero code | `HIGH` | P7 |
| `RUN-004` | Application produced crash output during startup | `HIGH` | P7 |

---

## 6. Evidence requirements per rule family

| Family | Required evidence | Forbidden inference |
|---|---|---|
| `PROJ` | Parsed metadata file, directory evidence, or explicit absence | Do not guess a framework from a single import in a test file |
| `DEP` | AST import nodes + parsed dependency declarations | Do not claim a hidden import merely because `importlib` is used |
| `RES` | Literal path/expression + filesystem check + packaging list | Do not claim a missing resource when the path is dynamic |
| `QT` | Import evidence + artifact manifest + expected plugin mapping | Do not claim a plugin is missing without inspecting an artifact |
| `TK` | Tkinter import + artifact Tcl/Tk data listing | Do not assume Tcl/Tk layout is identical across PyInstaller versions |
| `FLET` | Detected packaging command/config + declared assets | Do not claim `flet build` behavior from `flet pack` docs |
| `ART` | File manifest + PE header parse + expected profile | Do not claim runtime failure from static absence alone |
| `INST` | Parsed installer script/configuration | Do not execute or compile the installer |
| `SEC` | Redacted pattern match + file context; signature API result | Do not copy secret values; do not equate signature with SmartScreen trust |

### Evidence object rules
- Evidence entries are short, factual, and redacted.
- Never include full file contents, environment variables, private keys, tokens, or credentials.
- Include line numbers when the parser provides them.
- Include hashes only when useful (artifact manifest), never for secret evidence.

---

## 7. False-positive prevention

Mandatory controls:

1. **Artifact-dependent rules require an artifact.** `QT-001`, `ART-003`, and `TK-001` are `SKIPPED` (`INPUT_NOT_PROVIDED`) without `--artifact`.
2. **Framework ambiguity lowers confidence.** If both PySide6 and PyQt6 are detected, Qt rules run with `MEDIUM` confidence and a `PROJ-006` finding.
3. **Dynamic imports are candidates.** `DEP-003`/`DEP-004` are `WARNING` at most, never `FAILED`.
4. **Path literals are checked, not guessed.** Only statically resolvable paths produce `RES-001`; f-strings and variables produce `RES-007`.
5. **Development dependency leakage requires packaging evidence.** A dev dependency in
   `requirements-dev.txt` is normal. `DEP-006` requires a known development tool to be
   declared for production *and* imported by first-party source or listed as a hidden
   import; a production declaration alone is not a finding.
6. **Secrets require context.** A high-entropy string in a test fixture is a `MEDIUM`/`LOW` warning unless it is a private key block or a known credential file.
7. **No severity inflation.** A `WARNING` cannot become `FAILED` without new deterministic evidence.
8. **Test/fixture paths are not automatically trusted or ignored.** Secret scanning includes them, but confidence reflects test context.
9. **Signature != SmartScreen.** `SEC-006`–`SEC-010` report signature facts only. `SEC-011` is informational and never a pass/fail check.
10. **Unsupported is not success.** Unknown packagers produce `SYS-005` (`SKIPPED`/`UNSUPPORTED_PACKAGER`) and prevent `READY`.
11. **A string literal is not automatically a resource.** `RES-*` detection requires a recognized consumer API or a resource-like suffix; plain constants and source-code paths are ignored.
12. **Absolute is not missing.** `RES-006` reports a portability risk; it never claims the file is absent on the target machine. Dynamic paths are `RES-007`, never `RES-001`.
13. **Artifact absence is not evidence.** Framework artifact checks without an artifact are `SKIPPED`; they never report a missing plugin, library, or icon.
14. **Framework ambiguity lowers confidence.** Ambiguous Qt/Tk/Flet evidence runs checks at `MEDIUM` confidence; it does not pick a winner.
15. **Windows-first is explicit.** Non-Windows targets make Qt/Tk artifact checks `NOT_APPLICABLE`; `ART-007` is `SKIPPED` on non-Windows hosts. Neither becomes `PASSED`.
16. **Flet toolchains are distinct.** `flet build` is not diagnosed as `flet pack`; `FLET-002` requires `flet pack` evidence and is skipped when the method is unknown.
17. **Artifact traversal is bounded.** Symlinks are never followed. Development directories are recorded without traversal; the manifest is marked incomplete rather than silently omitting them.
18. **Secret detection is probabilistic and redacted.** A provider prefix is stronger evidence than an assignment shape. Test fixtures and documentation examples are scanned, but confidence reflects context; a secret is never copied into evidence.
19. **Signature presence is not signature validity.** `SEC-006` distinguishes an absent certificate table from a present-but-unverified signature. Missing verifier capability is `SKIPPED`, never a pass.
20. **SmartScreen is not a local fact.** `SEC-011` is guidance only and never reports trust or reputation.
21. **Installer semantics require explicit directives.** `INST-001` needs an explicit lowest privilege level; `INST-003` needs a destination under `{app}` and the absence of a preserve flag; a default configuration file alone is not a confirmed overwrite.
22. **Unsupported installers are not passes.** NSIS, WiX, and MSI are detection-only and produce `SKIPPED`/`UNSUPPORTED_PACKAGER`, not a clean result.

### Known false-positive sources
- Vendored modules that are intentionally not declared.
- Imports guarded by `try/except ImportError`.
- Resources generated at build time.
- Optional plugins loaded only on specific platforms.
- Monorepos with multiple applications.
- Test-only secrets and fixtures.
- Custom PyInstaller hooks that collect dependencies automatically.
- Custom Qt plugin layouts or renamed platform plugins.
- One-file builds that embed runtime DLLs.
- Custom Tk themes that are compiled into the application.
- PE files with non-standard or stripped resource directories.
- Flet projects whose packaging method is not visible from static configuration.

Each must be reflected in rule confidence, not silently ignored.

---

## 8. Readiness calculation

Readiness is computed **after** aggregation, from findings, checks, and completeness. It is deterministic and independent of CI policy.

### 8.1 Inputs

- `findings[]` — status, severity, confidence.
- `checks[]` — status, rule optionality.
- `completeness` — `COMPLETE`, `PARTIAL`, or `FAILED`.
- `profile.ambiguities[]` — framework, packager, entry point, target.
- Audit mode — which modules/inputs were required.

### 8.2 Required coverage

| Audit input | Required modules |
|---|---|
| `doctor audit <project>` | `fingerprint`, `dependencies`, `resources`, `framework`, `security` |
| `+ --artifact` | adds `artifacts` |
| `+ --installer` | adds `installer` (an `.iss` in the project is auto-detected) |
| `doctor inspect` | readiness not computed (fingerprint only) |

A required module that is `SKIPPED`, `ERROR`, or absent is a **coverage gap**. A module that is `NOT_APPLICABLE` by rule design is not a gap.

A rule is **optional** only when its catalog metadata sets `optional = true`. Optional rules do not create coverage gaps when skipped, but they are still listed in `completeness.skipped_checks`. In V1, runtime-only `RUN-*` rules are outside the static audit; all static rules are required when applicable.

### 8.3 Algorithm (normative)

```text
coverage_gap =
    completeness.status != COMPLETE
    OR the target is unknown or outside validated release coverage (ADR-0026)
    OR any required module ERROR/SKIPPED
    OR any required check SKIPPED (except optional rules)
    OR profile.ambiguities contains framework, packager, entry_point, or target
    OR no applicable checks were executed

blocking =
    any finding with status=FAILED AND severity=CRITICAL AND confidence=HIGH

review =
    any finding with status=FAILED AND (
        severity=HIGH
        OR (severity=CRITICAL AND confidence!=HIGH)
    )
    OR any finding with status=WARNING AND severity in {CRITICAL, HIGH}

warnings =
    any finding with status=FAILED AND severity in {MEDIUM, LOW, INFO}
    OR any finding with status=WARNING AND severity in {MEDIUM, LOW, INFO}

if blocking:                 BLOCKED
elif review or coverage_gap: REVIEW_REQUIRED
elif warnings:               PASS_WITH_WARNINGS
else:                        READY_FOR_MANUAL_VALIDATION
```

Precedence is strict: `BLOCKED` > `REVIEW_REQUIRED` > `PASS_WITH_WARNINGS` > `READY_FOR_MANUAL_VALIDATION`.

### 8.4 Rules that make readiness honest

- `READY_FOR_MANUAL_VALIDATION` never means "safe on every machine". It means automated checks completed and found no issues above `INFO`.
- A skipped Windows signature check on a Linux host is a coverage gap ⇒ at most `REVIEW_REQUIRED`.
- A target that is unknown, Linux, or macOS has no validated V1/V1.1 release coverage
  (ADR-0026): completeness is `PARTIAL`, readiness is `REVIEW_REQUIRED`, and the default
  policy fails. `PROJ-012` is a `WARNING` finding for a known non-Windows target; `PROJ-009`
  remains the visible finding for an unknown target.
- An unsupported packager is a coverage gap ⇒ at most `REVIEW_REQUIRED`.
- An empty audit (zero applicable checks) is a coverage gap ⇒ `REVIEW_REQUIRED`.
- `PASS_WITH_WARNINGS` requires `COMPLETE` coverage. Warnings plus gaps ⇒ `REVIEW_REQUIRED`.
- An audit engine crash ⇒ `completeness=FAILED` ⇒ `REVIEW_REQUIRED` (or `BLOCKED` if a blocking finding was already collected).

### 8.5 Examples

| Situation | Readiness |
|---|---|
| Complete audit; all checks pass; one `INFO` observation | `READY_FOR_MANUAL_VALIDATION` |
| Complete audit; one `LOW` `FAILED`; no gaps | `PASS_WITH_WARNINGS` |
| Complete audit; one `HIGH` `FAILED` with `HIGH` confidence | `REVIEW_REQUIRED` |
| Complete audit; one `CRITICAL` `FAILED` with `HIGH` confidence | `BLOCKED` |
| Complete audit; one `CRITICAL` `WARNING` with `MEDIUM` confidence | `REVIEW_REQUIRED` |
| Windows target; SignTool not publisher-verified (Increment 2 blocked); everything else passes | `REVIEW_REQUIRED` (coverage gap) |
| Windows artifact on Linux; `ART-007` skipped | `REVIEW_REQUIRED` (coverage gap) |
| Linux or macOS target (`PROJ-012`) | `REVIEW_REQUIRED` (target-coverage gap) |
| No target supplied or inferred (`PROJ-009`) | `REVIEW_REQUIRED` (target-coverage gap) |
| Private key material or a credential file in the project | `BLOCKED` |
| Unsigned Windows executable, everything else passes | `REVIEW_REQUIRED` (`SEC-006` `HIGH`/`HIGH`) |
| Signed Windows executable with a valid verifier and timestamp (only after both ADR-0027 increments pass) | no signature finding; readiness follows other checks |
| Inno Setup upgrade-overwrite heuristic (`INST-003`) | `REVIEW_REQUIRED` (`CRITICAL`/`MEDIUM`) |
| NSIS/MSI installer detected | `REVIEW_REQUIRED` (`INST-008` unsupported coverage gap) |
| Unknown packager; no other findings | `REVIEW_REQUIRED` (coverage gap) |
| Module crashed; no findings | `REVIEW_REQUIRED` (coverage gap) |
| Audit with artifact absent | `SKIPPED` artifact rules are a coverage gap ⇒ at most `REVIEW_REQUIRED` |

---

## 9. Platform capability handling

- Checks declare `required_capabilities`.
- Missing capability ⇒ `SKIPPED` / `CAPABILITY_UNAVAILABLE`, never `PASSED`.
- Rule-level target mismatch (e.g. a Qt rule on a Tkinter project) ⇒ `NOT_APPLICABLE`, not a
  gap. An audit-level target with no validated coverage (unknown, Linux, or macOS) is a
  target-coverage gap under ADR-0026.
- A check that inspects Windows artifacts can run on Linux only for operations the built-in PE parser supports (machine type, subsystem, header fields). Signature-chain checks require `SIGNTOOL`/`WINVERIFYTRUST`.
- The report records `host.capabilities` and every skip so a consumer can audit coverage.

See [ADR-0007](adr/ADR-0007-host-target-capability-model.md) for the full matrix.

---

## 10. Rule lifecycle

1. **Proposed** — documented here, no code.
2. **Implemented** — catalog entry + check + tests + fixture.
3. **Stable** — covered by regression fixtures.
4. **Deprecated** — still emitted, marked deprecated, replacement rule referenced.
5. **Retired** — no longer emitted; ID never reused; catalog retains metadata.

A rule cannot move from Proposed to Implemented without:
- a catalog entry with evidence requirements;
- at least one positive and one negative fixture;
- a test asserting status/severity/confidence;
- a documentation reference.

---

## 11. Rule authoring checklist

- [ ] Rule ID is unique and permanent.
- [ ] Module, category, and target applicability are declared.
- [ ] Default severity and allowed confidence range are justified.
- [ ] Evidence is deterministic and redacted.
- [ ] The rule cannot pass when its prerequisite is missing.
- [ ] False-positive controls are documented.
- [ ] Positive and negative fixtures exist.
- [ ] `FAILED` vs `ERROR` behavior is tested.
- [ ] Report schema remains valid.
- [ ] Reference URL or explicit assumption is recorded.

---

## 12. CI policy and exit codes

Phase 6 applies a release policy independently of readiness. It does not add or change
diagnostic rules; it only interprets the existing findings, checks, and completeness.

### 12.1 Policy evaluation

```text
blocking = any finding with status=FAILED and severity >= fail_on
required = any required check not PASSED and not NOT_APPLICABLE
incomplete = completeness.status != COMPLETE and not allow_incomplete

policy = FAIL if blocking or required or incomplete, else PASS
```

- `fail_on` defaults to `HIGH`.
- Required checks default to none. `--required-check` and `[policy].required-checks` add
  them; an unknown rule ID is an input/config error (`2`).
- `allow_incomplete` defaults to `false`. Incomplete audits fail by default.
- `INFO` findings never affect policy. `WARNING` findings do not block by themselves, even
  at `CRITICAL`/`HIGH`; they affect readiness.
- Readiness and policy are independent. A lenient policy can pass while readiness remains
  `REVIEW_REQUIRED`.

### 12.2 Exit codes

| Code | Meaning |
|---|---|
| `0` | Audit completed and policy passed |
| `1` | Audit completed and policy failed |
| `2` | Invalid input, arguments, or configuration; no report written |
| `3` | Internal diagnostic execution failure; no success claim |

The CLI computes the exit code. `report.policy.result` and `report.ci.exit_code` record the
same outcome. A module crash is `ERROR`/`PARTIAL` and normally produces exit `1` through
the incomplete-audit rule, not `3`; `3` is reserved for registry/invariant or unrecoverable
engine failures.

### 12.3 Configuration precedence

`release-doctor.toml` is auto-discovered at the project root; `--config` selects another
file. Precedence is **CLI > config > defaults**. `--exclude` and `--required-check` replace
configured lists. `--allow-incomplete` can enable the option but cannot disable a
configured `true`. See [CI.md](CI.md) and [ADR-0018](adr/ADR-0018-reporting-configuration-and-ci-boundaries.md).
