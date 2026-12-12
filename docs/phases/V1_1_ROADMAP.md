# V1.1 Upgrade Roadmap — Phase 0 Evidence and Plan

- **Status:** V1.1 Phase 0 complete (planning), Phase 1 complete (correctness fixes),
  Phase 2 complete (provisioning hardening), Phase 3 complete (coverage-aware artifact
  inspection), and Phase 4 complete (target coverage and policy). V1 is feature-complete.
- **Date:** 2026-12-08 (Phase 0); Phase 1 completion record added 2026-12-09; Phase 2
  completion record added 2026-12-10; Phase 3 completion record added 2026-12-11; Phase 4
  completion record added 2026-12-12.
- **Baseline:** `main` at `e5f902c1917a95485d4d3b7fbca676307da8944a`; `doctor 1.0.0`;
  rule catalog `2026.12.3` at the Phase 0 baseline, `2026.12.4` after Phase 1, and
  `2026.12.5` after Phase 4; report schema
  `urn:python-desktop-release-doctor:report:1.0`.
- **Scope:** establish the V1 baseline, verify reported issues against source and fixtures,
  classify each finding by evidence strength, and define a phased V1.1 plan.
- **Canonical context:** [[AGENTS]], [[PRODUCT_SPEC]], [[DIAGNOSTIC_RULES]],
  [[SECURITY_MODEL]], [[REPORT_SCHEMA]], [[ARCHITECTURE]], [[TEST_STRATEGY]],
  [[PHASE_ROADMAP]].
- **Related records:** [[status/CURRENT_STATUS]], [[status/NEXT_STEPS]],
  [[phases/PHASE_08]].

> This document started as a **plan**. Phase 0, Phase 1, Phase 2, Phase 3, and Phase 4 are
> now implemented records. The completion records below contain the verification evidence.
> Every behavior statement outside those records describes the Phase 0 `e5f902c` baseline
> unless it says otherwise.

## 1. Purpose and constraints

V1.1 exists to correct verified false positives, false passes, and coverage gaps without
weakening the V1 contract. The plan deliberately separates:

1. engine correctness fixes that do not require a new security or readiness model;
2. release-surface hardening for the Agensi skill;
3. a higher-risk artifact-coverage change that needs an ADR;
4. readiness/target semantics that need an owner decision and an ADR;
5. feature work that is not a defect and is deferred beyond V1.1.

Phase 0 preserved all V1 non-negotiables:

- static inspection only; no import, `exec`, `eval`, spec execution, backend execution,
  installer execution, or target execution;
- no dependency installation from an inspected project;
- inspected projects remain untrusted input; no path or symlink boundary was weakened;
- findings remain evidence-backed with conservative severity and confidence;
- `doctor`, `release_doctor`, rule IDs, and report schema `1.0` remain stable;
- no automatic fixes and no invented findings;
- runtime smoke testing remains deferred to V1.1 Phase 7 under ADR-0009.

## 2. Baseline (verified 2026-12-08)

| Item | Actual value |
|---|---|
| Branch / commit | `main` / `e5f902c1917a95485d4d3b7fbca676307da8944a` |
| Working tree | clean before Phase 0 edits |
| CLI | `doctor 1.0.0` |
| Rule catalog | `2026.12.3` |
| Report schema | `urn:python-desktop-release-doctor:report:1.0` |
| Tests | `626 passed, 1 skipped` |
| Skip | `tests/integration/test_skill_bootstrap.py:1102`; `pwsh` is absent |
| Coverage | `92%` (6784 statements, 574 missed) |
| Ruff check | clean |
| Ruff format | clean |
| Mypy | clean, 69 source files |
| Security invariants | OK (69 source files; subprocess allowlist `parsing/authenticode.py`) |
| Host | Linux x86_64; Python 3.13.15; no `pwsh`, no SignTool, no Windows host |

The baseline was re-run before any documentation edit. Windows, PowerShell, Python
3.11/3.12, and Authenticode execution remain CI or Windows-host evidence, not local proof.

## 3. Method and evidence standard

Phase 0 used this sequence:

1. Read `AGENTS.md`, [[agent-context]], [[SESSION_STATE]], [[SESSION_MEMORY]],
   [[DEVELOPMENT_WORKFLOW]], the status notes, and the authoritative documents for each
   area.
2. Query the local Graphify graph before investigating cross-module behavior; treat graph
   edges as leads, not proof.
3. Read the actual source, tests, fixtures, schemas, and ADRs for every claimed issue.
4. Reproduce each testable behavior in an isolated temporary directory using copied
   fixtures. No target code, spec, installer, or executable was run.
5. Record the exact command, observed output, and source path for every confirmed finding.
6. Separate evidence from suggested remediation. A recommendation alone was never treated
   as a defect.

Classification used in this document:

| Class | Meaning |
|---|---|
| **1** | Confirmed defect with reproducible evidence |
| **2** | Likely defect requiring owner validation or an ADR before changing behavior |
| **3** | Environment limitation or capability gap, not a product defect by itself |
| **4** | Documentation or usability improvement |
| **5** | Proposed new feature or scope expansion |

Evidence strength is stated per finding: **reproduced end-to-end**, **source-confirmed**,
**static-only**, or **unverified on this host**.

## 4. Findings

### 4.1 Summary

| ID | Finding | Class | Evidence strength | Impact | Disposition |
|---|---|---|---|---|---|
| F-01 | A single artifact symlink aborts every artifact check and cascades into security checks | 1 | Reproduced end-to-end | High: coverage denial; users cannot distinguish a benign link from a broken artifact | V1.1 Phase 3; ADR-0025 |
| F-02 | `ART-003` accepts a zero-byte or unrelated `python*.dll` as the Python runtime | 1 | Reproduced end-to-end | High false pass: a missing/invalid runtime DLL is reported as present | V1.1 Phase 1 |
| F-03 | `PySide6-Essentials` and PyQt6 support distributions produce false `DEP-001`/`DEP-002` findings | 1 | Reproduced end-to-end | Medium: false findings and review noise; a naive mapping could hide a missing `PyQt6` binding | V1.1 Phase 1 |
| F-04 | Canonical `setup.py` packagers (`cx_Freeze`, `py2exe`) are not detected; `PROJ-008` fires | 1 | Reproduced end-to-end | High: false `HIGH` finding and CI failure on valid projects | V1.1 Phase 1 |
| F-05 | `RES-003` says a resource is "not included" when a build script adds it with `--add-data` | 1 | Reproduced end-to-end | Medium: misleading `HIGH` finding on a working build | V1.1 Phase 1 (wording/docs); build-script parsing deferred |
| F-06 | POSIX provisioning emits a raw `HOME: unbound variable` error and accepts a relative cache path | 1 | Reproduced end-to-end | Medium: provisioning fails without a documented code; cache can land inside the project | V1.1 Phase 2 |
| F-07 | An explicit non-Windows target can reach `READY_FOR_MANUAL_VALIDATION` | 2 | Reproduced end-to-end | High: false reassurance for a target outside V1 artifact coverage | Resolved in V1.1 Phase 4; ADR-0026 |
| F-08 | Unknown target is `REVIEW_REQUIRED` but default CI policy passes with exit `0` | 2 | Reproduced end-to-end | Medium: CI can succeed while the report says review is required | Resolved in V1.1 Phase 4; ADR-0026 |
| F-09 | Bundle `engine_revision` records the pinned engine, not the wrapper commit | 4 | Source-confirmed | Low: documentation confusion | V1.1 Phase 1 (docs) |
| F-10 | `QT-002` checks only a Qt core library, not GUI libraries | 5 | Reproduced end-to-end | Medium feature gap; documented V1 scope | V1.2 candidate |
| F-11 | Installer executable signatures are not checked | 5 | Source-confirmed | Medium feature gap; documented main-PE scope | V1.2 candidate |
| F-12 | AppImage, py2app, and `[build-system].requires` are not packager detection sources | 5 | Source-confirmed | Low; outside the documented Windows-first packager list | V2 / out of scope |
| F-13 | Windows/PowerShell behavior is not executable on this Linux host | 3 | Environment limitation | Process risk | CI evidence; explicit limitation |
| F-14 | Authenticode validation requires Windows/SignTool | 3 | Environment limitation | Capability gap | Documented; `SKIPPED`, never a pass |

### 4.2 Detailed findings

#### F-01 — Artifact symlink aborts all artifact and artifact-security checks

**Observed.** A copied healthy PySide6 artifact plus one symlink
(`Qt6Core_link.dll -> Qt6Core.dll`) produced:

- `SYS-003 ERROR` for the artifacts module;
- every `ART-001`–`ART-008` check `SKIPPED` with `CAPABILITY_UNAVAILABLE`;
- `completeness=PARTIAL`, readiness `REVIEW_REQUIRED`;
- the generic detail "artifact scan did not complete within its configured bounds".

An incomplete inventory also skips clean `SEC-001`/`SEC-002`/`SEC-003` checks and
`SEC-004`/`SEC-005`; real secret hits in visible files are still reported.

**Evidence.**

- `src/release_doctor/parsing/artifact.py`: `scan_artifact()` never follows symlinks and
  sets `complete=False` when it skips a symlinked file or directory. This is intentional
  and matches [[SECURITY_MODEL]].
- `src/release_doctor/modules/artifacts/module.py`: `run()` returns
  `_artifact_error_module(...)` immediately when `inventory.error is not None` **or**
  `not inventory.complete`. No per-check evaluation occurs.
- `src/release_doctor/modules/security/module.py`: artifact-dependent checks use
  `artifact_scan.complete`; an incomplete inventory produces `_artifact_scan_incomplete`
  for the signature checks, and `SEC-004`/`SEC-005` skip. The project-level secret scan
  still runs, but its clean-check status is coupled to the artifact scan.

**Root cause.** The code treats "the inventory is not complete" as "the entire artifact
module failed". That is fail-closed, but it is all-or-nothing: one unrelated link disables
checks over every file that is visible and safe to inspect.

**Why it matters.** Symlinks are common in framework bundles, build trees, and developer
shortcuts. A benign link turns a useful audit into a generic error and hides real findings.
The current behavior also makes `SYS-003` look like an engine failure rather than a
coverage limitation.

**Decision.** Keep the no-follow boundary. Do not follow links. Replace the all-or-nothing
abort with coverage-aware partial inspection: report positive findings from visible files,
never claim a pass for an absence that the skipped entries could invalidate, and keep the
audit `PARTIAL`/`REVIEW_REQUIRED`. This requires ADR-0025 and is the highest-risk V1.1
change; see Phase 3.

#### F-02 — `ART-003` accepts a zero-byte or unrelated `python*.dll`

**Observed.**

- A one-folder Windows artifact with a zero-byte `python311.dll` produced
  `ART-003 PASSED` and the detail "A Python runtime DLL is present in the artifact."
- The same artifact with only `pythoncom.dll` (a pywin32 support DLL, not the CPython
  runtime) also produced `ART-003 PASSED`.
- Removing the DLL entirely produced `ART-003 WARNING` (`HIGH`/`MEDIUM`).

**Evidence.** `src/release_doctor/modules/artifacts/module.py`:
`_has_python_runtime_dll()` accepts any file whose lower-case name starts with `python` and
ends with `.dll`, without checking the numeric runtime name or the file size. A zero-byte
placeholder and `pythoncom.dll` both match.

**Why it matters.** `ART-003` is a release gate for the Python runtime in a one-folder
build. Passing on a placeholder or an unrelated DLL is a false pass: the packaged
application may fail to start even though the report says the runtime is present.

**Decision.** Match `python3.dll` or `python3<digits>.dll` (case-insensitive), require a
nonzero regular file, and preferably require a parseable PE file. Report a visible invalid
or zero-byte candidate as `WARNING`/`HIGH`/`MEDIUM`, consistent with the existing missing
DLL finding. Add tests for zero-byte, `pythoncom.dll`, valid `python311.dll`, valid
`python3.dll`, and one-file mode. Phase 1.

#### F-03 — PySide6-Essentials and PyQt6 support distributions produce false dependency findings

**Observed.** In isolated projects:

| Declared dependencies | Source import | Observed findings |
|---|---|---|
| `PySide6-Essentials`, `pyinstaller` | `from PySide6.QtWidgets import QApplication` | `DEP-001` `MEDIUM` and `DEP-002` `INFO` for `PySide6-Essentials` (both false positives; Essentials ships the `PySide6` package) |
| `PyQt6`, `PyQt6-Qt6`, `PyQt6-sip`, `pyinstaller` | `from PyQt6.QtWidgets import QApplication` | `DEP-002` `INFO` for `PyQt6-Qt6` (false positive; the support packages belong to the used `PyQt6` family) |
| `PyQt6-Qt6`, `PyQt6-sip`, `pyinstaller` (no `PyQt6`) | `from PyQt6.QtWidgets import QApplication` | `DEP-001` `MEDIUM` (correct: the `PyQt6` binding distribution is missing) and `DEP-002` `INFO` |
| `PyQt6-sip`, `pyinstaller` only | no import | `DEP-002` `INFO` for `PyQt6-sip` (correct) |

A separate observation: `DEP-002` findings with the same rule, file, and null line share a
fingerprint, so multiple unused declarations on one TOML line can collapse into a single
finding. This is under-reporting, not a false pass; the Phase 1 tests should either cover
the per-declaration case or record the deduplication limit.

**Evidence.** `normalize_name()` maps these distributions to
`pyside6_essentials`, `pyqt6_qt6`, and `pyqt6_sip`. `_IMPORT_OVERRIDES` in
`src/release_doctor/modules/dependencies/module.py` contains `pyside6` and `pyqt6` but not
the support distributions. `_allowed_import_roots()` (DEP-001) and
`_unused_dependencies()` (DEP-002) share that one map, so it cannot express both a
provider relationship and a support-family relationship.

**Why it matters.** `DEP-001` is `MEDIUM`, so it does not fail the default `HIGH` policy,
but it is still a false finding. `DEP-002` adds noise. Conversely, mapping
`pyqt6_qt6`/`pyqt6_sip` to `pyqt6` for DEP-001 would hide a genuinely missing `PyQt6`
binding distribution, because the Qt runtime and sip packages do not provide the `PyQt6`
Python modules. A user who follows the report may remove a valid Qt distribution or add a
duplicate base package.

**Decision.** Split the fix by rule:
- **DEP-001 (provider mapping):** add only verified providers. `pyside6_essentials` →
  `pyside6`. Do not add `pyqt6_qt6` or `pyqt6_sip` to the DEP-001 allowlist; verify
  `pyside6_addons` before mapping it.
- **DEP-002 (support family):** when `pyqt6` is used, treat `pyqt6_qt6`/`pyqt6_sip` as
  used; when `pyside6` is used, treat `pyside6_essentials`/`pyside6_addons` as used. If the
  base package is not used, keep `DEP-002`.
- Add a control fixture proving that only `PyQt6-Qt6`/`PyQt6-sip` plus an import of
  `PyQt6` still produces the correct `DEP-001`.
- Add positive, negative, and control tests. Phase 1.

#### F-04 — Canonical `setup.py` packagers are not detected

**Observed.**

- A project whose only packager configuration is
  `from cx_Freeze import setup, Executable` in `setup.py` produced
  `PROJ-008` `HIGH` "No desktop packager detected".
- A classic `setup.py` with `import py2exe` produced the same `PROJ-008`.
- A project declaring `cx-Freeze` as a dependency was detected correctly, so the gap is
  specifically the `setup.py` import/config path.

**Evidence.** `PRODUCT_SPEC.md` lists `cx_Freeze` and `py2exe` in packager detection.
`src/release_doctor/parsing/project_metadata.py` detects packagers from spec files,
`[tool.*]` tables, `.nuitka-project`, `pysidedeploy.spec`, and dependency names.
`_parse_setup_py()` reads `name`, `version`, `python_requires`, classifiers,
`install_requires`, `extras_require`, and `entry_points`; it never inspects imports,
`setup_requires`, `app`, `executables`, or `console`. `py2app`, AppImage, and
`[build-system].requires` are not part of the documented list (see F-12).

**Why it matters.** `PROJ-008` is a `HIGH` failed finding and fails the default policy.
A valid cx_Freeze or py2exe project is told that no packager exists and CI exits `1`;
the correct result should be packager detected plus the existing unsupported-packager
`SYS-005` skip.

**Decision.** Add bounded AST import detection for known packagers (`cx_Freeze`,
`py2exe`) and use the existing `setup.py` keyword evidence (`executables`, `console`,
`app`, `setup_requires`) as supporting evidence. Do not execute `setup.py`. Add fixtures
for the positive cases and a control fixture that must still produce `PROJ-008`. Phase 1.

#### F-05 — `RES-003` is misleading when a build script supplies `--add-data`

**Observed.** A project referencing `assets/config.json` from `main.py`, with an empty
`datas` list in `app.spec` and a `build.sh` containing
`pyinstaller --add-data "assets;assets" app.spec`, produced:

- `RES-003` `HIGH` "Resource is not included in PyInstaller data configuration";
- `RES-002` `MEDIUM` for the working-directory assumption.

The finding detail correctly says "not covered by a statically inspectable PyInstaller
datas declaration". The title overstates the conclusion: the build command does include
the resource.

**Evidence.** `docs/DIAGNOSTIC_RULES.md` §5.3.1 states that `RES-003` compares against
statically visible `datas`; CLI additions and arbitrary build scripts are not inspected.
The rule and its finding text are therefore accurate to the documented model, but the
short title and report presentation are easy to read as "the release is broken".

**Decision.** In Phase 1, change the rule title/description to make the static-spec scope
explicit, and document that `--add-data`, environment-driven build commands, and build
scripts are not inspected. Do **not** parse shell scripts in V1.1; arbitrary build-script
interpretation is a feature with high false-positive risk. Keep the finding and its
severity/confidence; this is an honest "verify manually" warning, not a proven defect.
A static build-command parser is a V1.2 candidate (F-12-adjacent), not V1.1.

#### F-06 — POSIX provisioning fails raw and accepts a relative cache path

**Observed.**

```text
$ env -u HOME -u XDG_CACHE_HOME bash -c 'set -eu; AUDITOR_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/python-desktop-release-auditor"; printf "%s\n" "$AUDITOR_HOME"'
bash: line 1: HOME: unbound variable
exit=1
```

```text
$ XDG_CACHE_HOME=.cache bash -c 'set -eu; AUDITOR_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/python-desktop-release-auditor"; printf "%s\n" "$AUDITOR_HOME"'
.cache/python-desktop-release-auditor
```

**Evidence.** `SKILL.md` uses `set -eu` and derives `AUDITOR_HOME` from
`${XDG_CACHE_HOME:-$HOME/.cache}`. The unbound-variable failure happens before the
`fail()` helper can emit a documented `PROVISION_FAILED` code. The relative path is
accepted and resolved against the current working directory, which can be the inspected
project.

**Why it matters.** Minimal containers and CI images often omit `HOME`. The user sees a
raw Bash error instead of the documented provisioning contract. A relative cache path can
put a Git checkout inside the project being audited, violating the "cache outside the
project" guidance and confusing scans.

**Decision.** Add an explicit POSIX preflight: require an absolute `XDG_CACHE_HOME` when
set, otherwise require `HOME`; emit a new `PROVISION_FAILED code=18` with a clear message
and never a raw shell error. `code=18` is the next free provisioning code (10–17 are
assigned and 20 is `ENGINE_INVALID`). Reject relative cache paths. Mirror the behavior in
PowerShell where applicable and document the Windows fallback. Phase 2.

#### F-07 — Explicit non-Windows target can reach `READY_FOR_MANUAL_VALIDATION`

**Observed.** On a healthy Windows-first PySide6 fixture:

- no target: `PROJ-009` `MEDIUM`, `completeness=COMPLETE`, readiness
  `REVIEW_REQUIRED`, policy `PASS`, exit `0`;
- explicit `--target linux-x64`: all Qt/Tk artifact checks and `ART-002`/`ART-003`/
  `ART-007` become `NOT_APPLICABLE`; readiness `READY_FOR_MANUAL_VALIDATION`, policy
  `PASS`, exit `0`.

**Evidence.** `docs/DIAGNOSTIC_RULES.md` §8.3 defines a coverage gap as an incomplete
audit, a required module `ERROR`/`SKIPPED`, a required check `SKIPPED`, a profile
ambiguity, or no applicable checks. `NOT_APPLICABLE` is explicitly not a gap.
`src/release_doctor/engine/readiness.py` implements that algorithm. There is no rule or
coverage condition for "the selected target is outside the defined V1 artifact coverage".

**Why it matters.** A Linux-target audit did not execute the Windows artifact checks that
the product advertises. Reporting `READY_FOR_MANUAL_VALIDATION` can be read as "the
release is ready", which contradicts the no-false-reassurance rule.

**Decision.** Treat this as a likely readiness-semantics defect, not a Phase 1 fix.
ADR-0026 must decide whether an explicitly selected target outside defined coverage is a
coverage gap (recommended: yes, `REVIEW_REQUIRED`, with a clear check reason) or whether
the CLI should reject the target as unsupported. Do not change readiness in Phase 1.
Phase 4.

#### F-08 — Unknown target is review-required but the default policy passes

**Observed.** No target on a fixture with no OS classifier produced a `PROJ-009`
`MEDIUM` `WARNING` finding, `completeness=COMPLETE`, readiness `REVIEW_REQUIRED`, policy
`PASS`, exit `0`. The default policy is `fail_on=HIGH`, `allow_incomplete=false`.

**Evidence.** `docs/DIAGNOSTIC_RULES.md` §12 states that policy and readiness are
independent and that warnings do not block by themselves, even at `CRITICAL`/`HIGH`.
`PROJ-009` is `MEDIUM`, below the default threshold.

**Why it matters.** In CI, a target-less audit can exit successfully while the report
says a human must review the target. That may be intentional (the audit completed with
complete coverage; the target is a review item), but it is easy to misread.

**Decision.** This is a policy-design question, not a confirmed rule defect. ADR-0026
should either (a) keep the documented independence and require CI users to pass
`--target` or a stricter policy, or (b) change the default policy/`PROJ-009` severity,
which is a breaking behavior change. Do not change it in Phase 1. Phase 4.

#### F-09 — Bundle `engine_revision` is the pinned engine, not the wrapper commit

**Observed.** `dist/agensi-bundle/python-desktop-release-auditor/engine-manifest.json`
records `engine_revision=d39dd988efdc314234e1d329e03ffc9346fadc8a` while the current
checkout is `e5f902c`; the builder records the `SKILL.md` pin and only diffs engine paths
against it. Wrapper files may be newer and are covered by their own hashes.

**Evidence.** `scripts/build_agensi_bundle.py` derives `engine_revision` from the pin and
records `source_tree` based on the pinned engine paths. `scripts/verify_engine.py`
verifies the manifest revision and every listed hash.

**Why it matters.** A reader can interpret `engine_revision` as "the commit the whole
bundle was built from". The manifest is an integrity/consistency record, not a signature;
the distinction matters during release review.

**Decision.** Documentation-only. Clarify the field semantics in
`docs/RELEASING.md`, `SKILL.md`, and the release status notes; do not change the builder or
verifier. Phase 1.

#### F-10 — `QT-002` checks only a Qt core library

**Observed.** A PySide6 project with a first-party Qt import and an artifact containing
`Qt6Core.dll` but no `Qt6Gui.dll` produced `QT-002 PASSED` ("A Qt core library is present
in the artifact"). `QT-001` still failed for the missing platform plugin. On a project
with no first-party Qt import, `QT-002` was `SKIPPED` because artifact requirements could
not be proven.

**Evidence.** `docs/DIAGNOSTIC_RULES.md` §5.4.1 documents that `QT-002` requires a Qt
core library (`Qt5Core.dll`/`Qt6Core.dll`). The implementation follows that scope.

**Decision.** This is a documented scope, not a defect. A GUI library check is a feature:
it needs a version-specific library/plugin model and must avoid false positives for
minimal Qt modules. Consider a new `QT-007` ("required Qt GUI library missing") in V1.2,
with fixtures for PySide6/PyQt6 and an explicit confidence model. Do not change QT-002 in
V1.1.

#### F-11 — Installer executable signatures are not checked

**Observed.** `SEC-006`–`SEC-010` inspect the selected main Windows executable in the
artifact. `context.installer_path` is used by the installer module, but the security
module does not select or sign-check the installer file itself.

**Evidence.** `src/release_doctor/modules/security/module.py` calls
`select_main_executable(...)` for signature checks; no installer path is passed to that
function. `docs/DIAGNOSTIC_RULES.md` describes `SEC-006` as the main Windows PE.

**Decision.** This is a feature request, not a defect against V1 scope. An unsigned
installer is a real release risk, so add a separate rule (for example `SEC-012`) rather
than silently broadening `SEC-006`. It needs Windows/SignTool tests and a synthetic
certificate fixture. V1.2 candidate; not V1.1.

#### F-12 — Other packagers and build-system declarations

**Observed by source inspection.**

- `appimage-builder.yml` is not a detection source; AppImage is not in the documented
  packager list.
- `py2app` is not in `_KNOWN_PACKAGER_DEPENDENCIES` or `_PACKAGER_PRIORITY`; it is a
  macOS packager outside the Windows-first V1 list.
- `[build-system].requires` is parsed into `build_requires` but is not used for packager
  detection. PyInstaller is not a PEP 517 build backend, so this is not a reliable
  detection source.
- `cx_Freeze`/`py2exe` **are** documented and are covered by F-04.

**Decision.** Do not expand the packager matrix in V1.1. AppImage, py2app, and
build-system-based detection are V2/out-of-scope features. Keep the documentation
explicit about the supported detection sources.

#### F-13/F-14 — Environment and capability limitations

These are not product defects:

- Windows and PowerShell execution cannot be validated on this Linux host. The
  PowerShell clone test is skipped because `pwsh` is absent; Windows behavior remains CI
  evidence.
- Python 3.11/3.12 were not run locally; the local interpreter is 3.13.15.
- Authenticode chain/timestamp validation requires Windows/SignTool. On Linux, a present
  signature without a verifier is `SKIPPED`/`CAPABILITY_UNAVAILABLE`, never a pass.
- The committed signature fixtures use a synthetic certificate table, not a real
  signature.
- The Agensi marketplace has not accepted a real upload; the bundle layout is an
  assumption until tested.
- Graphify semantic document indexing needs an LLM API; only the local code graph is
  available without paid services.
- The performance harness is synthetic and is not a clean-machine benchmark.

## 5. Intentional boundaries and non-findings

The following were reviewed and are **not** defects:

- **Symlink no-follow.** [[SECURITY_MODEL]] prohibits following links outside the target.
  The defect is the all-or-nothing abort (F-01), not the boundary.
- **Static-only execution.** No target import/execution, spec execution, installer
  execution, or build-backend execution is allowed. Runtime smoke testing remains
  deferred under ADR-0009.
- **Nuitka, pyside6-deploy, NSIS, WiX, and MSI are detection-only.** Unsupported deep
  diagnostics are `SKIPPED`/`UNSUPPORTED_PACKAGER`, not a pass.
- **Flet is partial.** `flet build` internals remain out of V1 scope.
- **Secret scanning is heuristic.** Findings are probabilistic; secrets are never echoed.
- **Report schema 1.0.** No schema field or enum change is planned for Phases 1–4.
- **No auto-fixes.** Every phase produces findings and guidance only.

## 6. Proposed V1.1 phases

### Phase 1 — Engine false-positive and false-pass corrections ✅ Complete (2026-12-09)

**Goal.** Fix confirmed, low-risk correctness defects without changing the security model,
readiness algorithm, or report schema.

**Scope.**

1. **Dependency support distributions (F-03).**
   - Add a DEP-001 provider mapping only for `pyside6_essentials` → `pyside6`; verify
     `pyside6_addons` before mapping it. Do **not** map `pyqt6_qt6`/`pyqt6_sip` to
     `pyqt6` for DEP-001: the Qt runtime and sip packages do not provide the `PyQt6`
     Python modules.
   - Add a separate DEP-002 support-family relationship: when `pyqt6` is used, treat
     `pyqt6_qt6`/`pyqt6_sip` as used; when `pyside6` is used, treat
     `pyside6_essentials`/`pyside6_addons` as used. Keep `DEP-002` when the base package
     is unused.
   - Add fixtures for PySide6 Essentials, a full PyQt6 project with its support packages,
     a control project with only the support packages but a `PyQt6` import (DEP-001 must
     remain), and an unused package.
   - Cover the same-line `DEP-002` deduplication observation with a regression test or
     document it as a known limitation; do not let it hide a needed finding.
2. **`ART-003` runtime DLL (F-02).**
   - Replace the prefix/suffix test with a strict `python3.dll`/`python3<digits>.dll`
     match, nonzero size, and a PE-header check where practical.
   - Report zero-byte, malformed, or unrelated `python*.dll` as `WARNING`
     (`HIGH`/`MEDIUM`), not `PASSED`.
   - Add tests for zero-byte `python311.dll`, `pythoncom.dll`, valid `python311.dll`,
     valid `python3.dll`, and one-file mode.
3. **Packager detection (F-04).**
   - Detect `cx_Freeze` and `py2exe` from bounded `setup.py` AST imports and canonical
     setup keywords; never execute `setup.py`.
   - Produce the existing unsupported-packager `SYS-005` instead of `PROJ-008`.
   - Add positive fixtures and a control fixture that still produces `PROJ-008`.
4. **`RES-003` wording (F-05).**
   - Make the title/description state "not covered by statically visible spec `datas`".
   - Document that `--add-data`, build scripts, and environment-driven commands are not
     inspected.
   - Do not add shell-script parsing.
5. **Bundle manifest documentation (F-09).**
   - Clarify `engine_revision` versus wrapper hashes in `docs/RELEASING.md` and
     `SKILL.md`.

**Non-goals.** Symlink behavior, target/readiness semantics, new rule families, report
schema changes, runtime execution, Qt expansion, installer signatures.

**Exact acceptance criteria.**

- `doctor audit tests/fixtures/projects/pyside6_essentials --target windows-x64` reports
  no `DEP-001`/`DEP-002` for `PySide6-Essentials`, and the JSON validates against
  `schemas/report.schema.json`.
- A full PyQt6 fixture declaring `PyQt6`, `PyQt6-Qt6`, and `PyQt6-sip` and importing
  `PyQt6` reports no `DEP-002` for the support distributions.
- A control fixture declaring only `PyQt6-Qt6`/`PyQt6-sip` and importing `PyQt6` still
  reports the correct `DEP-001` for the missing `PyQt6` binding distribution; the fix
  must not suppress it.
- A fixture that declares a support or meta package but does not use its base package in
  first-party source still reports `DEP-002`.
- `ART-003` status matrix:
  - valid nonzero `python311.dll` → `PASSED`;
  - nonzero `python3.dll` → `PASSED`;
  - zero-byte `python311.dll` → `WARNING` with an `ART-003` finding;
  - only `pythoncom.dll` → `WARNING` with an `ART-003` finding;
  - no DLL → `WARNING` (existing behavior);
  - one-file mode → `NOT_APPLICABLE` (existing behavior).
- `doctor inspect tests/fixtures/projects/packager_cxfreeze_setup` shows
  `Packager: cx_Freeze`; the audit's `SYS-005` check is
  `SKIPPED`/`UNSUPPORTED_PACKAGER` and **no** `PROJ-008` is emitted. The audit remains
  incomplete and exits `1` under the default policy; that is the intended coverage-gap
  behavior, not a regression.
- The py2exe `setup.py` fixture shows `Packager: py2exe` and the same `SYS-005`
  behavior.
- The control fixture without a recognized packager still reports `PROJ-008`.
- The `RES-003` title/description in the rule catalog and `docs/DIAGNOSTIC_RULES.md`
  states the static-spec scope; `docs/LIMITATIONS.md` and
  `docs/TROUBLESHOOTING.md` mention `--add-data` and build scripts. The finding still
  fires for the static-spec case (no false reassurance).
- `docs/RELEASING.md` and `SKILL.md` explain that `engine_revision` is the pinned engine
  revision and that wrapper files are covered by their own hashes.
- New unit and integration tests pass; the full suite is at least the baseline
  (`626 passed, 1 skipped` before new tests); coverage remains at least `92%`; Ruff,
  format, Mypy, and `scripts/check_security_invariants.py` are clean.
- The report schema remains `1.0`; no enum or field changes. If rule metadata changes,
  bump `RULE_CATALOG_VERSION` and record it in the changelog at release time.
- No target execution, no dependency installation, and no auto-fix behavior is added.

**Likely files.** `src/release_doctor/modules/dependencies/module.py`,
`src/release_doctor/modules/artifacts/module.py`,
`src/release_doctor/parsing/project_metadata.py`,
`src/release_doctor/rules/definitions.py`, fixtures and tests, `docs/DIAGNOSTIC_RULES.md`,
`docs/LIMITATIONS.md`, `docs/TROUBLESHOOTING.md`, `docs/RELEASING.md`, `SKILL.md`.

#### Phase 1 completion record (2026-12-09)

**Status.** Complete. Static inspection only; no target execution, dependency installation,
auto-fix, report schema change, or package-version change. Phase 2 was not started.

**Root causes and fixes.**

- **F-03 dependency support distributions.** `PySide6-Essentials` was not recognized as a
  provider of the `PySide6` import, and the Qt support packages were treated as ordinary
  unused declarations. The dependency module now separates the `DEP-001` provider map from
  the `DEP-002` support-family map. `pyside6_essentials` maps to the `pyside6` import;
  `pyqt6_qt6`/`pyqt6_sip` never satisfy a missing `PyQt6` binding but count as used for
  `DEP-002` only when first-party source imports `PyQt6`. `pyside6_addons` participates in
  the family but is not yet a verified `DEP-001` provider. `DEP-002` findings now include
  the dependency name in the title, so same-line declarations produce distinct findings.
- **F-02 `ART-003` false pass.** The old check accepted any `python*.dll` name without
  validating size or PE type. The check now requires a nonzero, parseable PE DLL matching
  `python3.dll`, `python3<digits>.dll`, or a debug variant such as `python311_d.dll`.
  Zero-byte, malformed, and unrelated names such as `pythoncom.dll` are `WARNING`; no-DLL
  remains `WARNING`; one-file mode remains `NOT_APPLICABLE`.
- **F-04 packager detection.** `setup.py` packagers were only inferred from declared
  dependency names. The metadata parser now walks the `setup.py` AST for bounded
  `cx_Freeze`/`py2exe` imports and canonical `setup()` options (`build_exe`, `py2exe`)
  without executing the file. Detected unsupported packagers produce
  `SYS-005`/`UNSUPPORTED_PACKAGER` and no false `PROJ-008`; the audit remains incomplete
  and exits `1`. A project without a recognized packager still reports `PROJ-008`.
- **F-05 `RES-003` wording.** The rule title is now “Resource is not covered by statically
  visible PyInstaller datas”. The finding description states that `--add-data`, build
  scripts, and environment-driven build commands are not interpreted, so the finding is a
  coverage limitation rather than proof of absence. The finding still fires for a
  static-spec miss; no shell/build-script parsing was added.
- **F-09 bundle provenance.** `docs/RELEASING.md` and `SKILL.md` now distinguish the pinned
  `engine_revision` from wrapper hashes and state that a newer wrapper is expected.

**Acceptance evidence (Linux host; Python 3.13.15).**

| Criterion | Evidence |
|---|---|
| `pyside6_essentials` has no `DEP-001`/`DEP-002`; JSON schema valid | `doctor audit ... --target windows-x64 --format json` → no dependency findings; `jsonschema.validate` passed; catalog `2026.12.4` |
| Full PyQt6 with support distributions has no `DEP-002` for them | `pyqt6_support_full` → only `DEP-009`; no `DEP-001`/`DEP-002` |
| Support-only control keeps `DEP-001` | `pyqt6_support_only` → one `DEP-001` for the missing `PyQt6` binding |
| Unused support packages still report `DEP-002` | `unused_qt_support` → two distinct `DEP-002` findings, one per package |
| `ART-003` matrix | Unit tests: valid `python311.dll`/`python3.dll` `PASSED`; zero-byte/malformed `python311.dll` and `pythoncom.dll` `WARNING` with an `ART-003` finding; no DLL `WARNING`; one-file `NOT_APPLICABLE` |
| `cx_Freeze` inspect and audit | `doctor inspect ...` shows `Detected: cx_Freeze` under `DESKTOP PACKAGING`; audit reports `Packager: cx_Freeze`, `SYS-005` `SKIPPED/UNSUPPORTED_PACKAGER`, no `PROJ-008`, `Audit status: INCOMPLETE`, exit `1` |
| `py2exe` inspect and audit | `Detected: py2exe`; same `SYS-005` behavior, no `PROJ-008`, exit `1` |
| Control without packager still gets `PROJ-008` | Integration test on `empty_project` |
| `RES-003` wording and static-spec finding | Rule catalog title/description and `docs/DIAGNOSTIC_RULES.md`; `unlisted_pyinstaller_data` still emits one `RES-003`; unit test asserts the title and `--add-data` limitation text |
| Bundle provenance docs | `docs/RELEASING.md` and `SKILL.md` updated; no bundle rebuilt in Phase 1 |
| Full verification | `644 passed, 1 skipped`; coverage `92%` (6832 statements, 567 missed); Ruff check/format clean (197 files); Mypy clean (69 source files); security invariants OK; `doctor 1.0.0` |

**Rule catalog.** `2026.12.4` (changed because the `RES-003` metadata changed). Report
schema remains `1.0`; no field, enum, readiness, or policy semantics changed.

**Known limitations after Phase 1.** `pyside6_addons` is not a verified `DEP-001` provider;
`setup.py` detection covers canonical imports/options only and does not execute dynamic
configuration; `RES-003` still cannot see build-command `--add-data`; Windows/PowerShell,
Python 3.11/3.12, and a real marketplace upload remain CI or Windows-host evidence.
The bundle under `dist/agensi-bundle/` was not rebuilt, so it still records the prior
catalog; Phase 2 owns the bundle/provisioning rebuild.


### Phase 2 — Provisioning environment hardening

**Goal.** Make the POSIX bootstrap fail with a documented provisioning code when the
cache location cannot be determined safely, and reject relative cache paths.

**Scope.**

- Preflight `XDG_CACHE_HOME`/`HOME` before any path expansion; if both are absent, emit
  `PROVISION_FAILED code=18: ...` and exit `18`.
- Reject a relative `XDG_CACHE_HOME` with the same code and a clear message.
- Keep the cache outside the inspected project; update the prerequisite documentation.
- Mirror the behavior in PowerShell where it is meaningful; add a test that runs when
  `pwsh` is available.
- Rebuild the Agensi bundle and verify the manifest; do not change the engine pin unless
  the engine revision actually changes.

**Exact acceptance criteria.**

- `env -u HOME -u XDG_CACHE_HOME bash -c '<bootstrap preamble>'` exits `18`, prints
  exactly one `PROVISION_FAILED code=18:` line, and never prints
  `unbound variable` or a raw shell trace.
- `XDG_CACHE_HOME=.cache bash -c '<bootstrap preamble>'` exits `18` with a message that
  the path must be absolute.
- A valid absolute `XDG_CACHE_HOME` plus a valid bundle reaches `ENGINE_READY` and runs
  an audit; a valid cached checkout still works offline.
- Existing bootstrap tests pass; the PowerShell test remains skipped only when `pwsh` is
  absent. Windows execution is recorded as CI evidence, not local proof.
- `SKILL.md`, `docs/RELEASING.md`, and `docs/TROUBLESHOOTING.md` document the cache
  environment requirements and `code=18`, and the `SKILL.md` code table lists it.
- `scripts/verify_engine.py` verifies the rebuilt bundle; no `__pycache__`/`.pyc` files
  are shipped.
- No diagnostic rule or report schema change.

**Likely files.** `SKILL.md`, `tests/integration/test_skill_bootstrap.py`,
`docs/RELEASING.md`, `docs/TROUBLESHOOTING.md`, bundle artifacts.

#### Phase 2 completion record (2026-12-10)

**Status.** Complete. Static inspection only; no diagnostic-rule, report-schema, readiness,
policy, package-version, or engine-pin change. No target execution, dependency installation,
or auto-fix was added. Phase 3 was not started.

**Root causes and fixes.**

- **F-06 POSIX cache resolution.** The original `${XDG_CACHE_HOME:-$HOME/.cache}` expansion
  ran under `set -u` before either variable was checked. With both unset it failed with a
  raw `HOME: unbound variable`; a relative `XDG_CACHE_HOME` was accepted and resolved against
  the process working directory, so the cache could land inside the project. The Bash block
  now resolves the cache in `resolve_cache_home()`: absolute `XDG_CACHE_HOME` first, then
  absolute `HOME` plus `.cache`, then a canonical `python-desktop-release-auditor` child.
  Empty values count as unset. Relative paths, control characters, non-directory entries,
  and unwritable existing parents are refused before any directory is created.
- **Project-local guard.** Both shells refuse a cache that resolves inside the current
  working directory, treating that directory as the inspected project. The only exception
  is running directly from the home directory, where the default `~/.cache` is legitimate.
  The original implementation initially allowed any working directory under the home
  directory; that was a real regression against the stated rule and was corrected before
  completion. A project under the home directory can no longer select a project-local cache.
- **Windows parity.** PowerShell previously mixed `LOCALAPPDATA` with a POSIX-style
  `$HOME/.local/share` fallback. It now uses an absolute `LOCALAPPDATA`, then
  `%USERPROFILE%\AppData\Local`, then appends `python-desktop-release-auditor`. Relative or
  unresolved locations are `code=18`; bundle discovery only uses absolute `APPDATA`/`HOME`
  roots.
- **`code=11` diagnostics.** The Python prerequisite failure now reports every candidate
  name (`AUDITOR_PYTHON`, `python3`, `python` / `py -3`), the readable version, resolved
  path, support status, and whether `AUDITOR_PYTHON` was supplied and rejected. Candidate
  probing runs only an inline version print; it never executes project files and never
  installs Python or dependencies.
- **Read-only preflight.** `AUDITOR_PREFLIGHT=1` emits one JSON object and exits `0` before
  cloning, fetching, cache creation, report writing, or any audit claim. It covers OS/shell,
  Python candidates and selection, Git, cache validation, bundle availability, network
  requirement, and the expected provisioning failure code. It is diagnostic only and is not
  a `doctor preflight` command.
- **Code space.** Provisioning failures remain `10`–`18`; `18` is the only new code and
  means the cache location could not be resolved or validated. Codes `10`–`17` keep their
  meanings and runner failures remain `20`. Audit exit codes are still `0|1|2|3`.
- **Bundle.** `dist/agensi-bundle/python-desktop-release-auditor/` was rebuilt with
  `scripts/build_agensi_bundle.py --force --allow-dirty` from the uncommitted working tree.
  It records `source_tree: "modified"`, engine `1.0.0`, pin
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`, 125 files, and 1,231,868 bytes. The canonical
  `SKILL.md` is byte-identical and the bundle contains no `__pycache__`/`.pyc` files.

**Acceptance evidence.**

| Criterion | Result |
|---|---|
| Unset `HOME` and `XDG_CACHE_HOME` | `env -u HOME -u XDG_CACHE_HOME` exits `18`, prints exactly one `PROVISION_FAILED code=18:` line, prints no `unbound variable` or raw trace, and creates no cache directory. |
| Relative `XDG_CACHE_HOME` | `XDG_CACHE_HOME=.cache` exits `18` and reports that an absolute path is required; no relative directory is created. |
| Cache validation | Empty variables are unset; a non-directory cache entry, an unwritable existing parent, and a cache inside the process working directory (including a project under the home directory) are `code=18` before creation. |
| Valid absolute cache + bundle | An extracted bundle provisioned with an absolute `XDG_CACHE_HOME` printed `ENGINE_READY (bundled)`, the generated runner printed `doctor 1.0.0`, and an audit wrote a schema-valid JSON report. |
| Offline cache reuse | A checkout provisioned with a custom absolute `XDG_CACHE_HOME` was reused successfully after the remote was moved away. |
| PowerShell parity | Static assertions cover absolute `LOCALAPPDATA`/`USERPROFILE`, `IsPathRooted`, cache validation, and `code=18`. Five `pwsh` execution tests are skipped on this Linux host; Windows/PowerShell remains CI evidence, not local execution proof. |
| Documentation | `SKILL.md` (cache rules, preflight, code table), `docs/RELEASING.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`, `docs/SECURITY_MODEL.md`, `CHANGELOG.md`, and ADR-0024 document the behavior. |
| Bundle integrity | `scripts/verify_engine.py` passes for the rebuilt tree and extracted ZIP; canonical `SKILL.md` is byte-identical; no `__pycache__`/`.pyc` files are present. |
| No rule/schema change | Rule catalog `2026.12.4`, report schema `1.0`, package `1.0.0`, and pin `d39dd98` are unchanged. |

**Verification.**

```text
.venv/bin/python -m pytest -q
659 passed, 5 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6832 statements, 567 missed, 92%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
197 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
(no output)
```

The five skips are the PowerShell execution tests, which require `pwsh`; that binary is
absent on this host. The targeted provisioning/bootstrap suite is `52 passed, 5 skipped`.

**Graphify.** `graphify update .` exited `0` after the Phase 2 change and produced 2455
nodes, 7187 edges, and 202 communities. Follow-up queries resolved the new POSIX and
PowerShell cache-inside-project tests, the preflight tests, and
`tests/integration/test_skill_bootstrap.py`. `SKILL.md` is a Markdown contract, so its
fenced bootstrap code is not indexed as code symbols; the executable tests remain the
proof.

**Remaining limitations.** Cache-inside-project detection uses the bootstrap's current
working directory because the bootstrap runs before the audit target is known; it is not
derived from the inspected project path. The skill therefore still instructs the agent not
to audit from inside the cache and not to place the cache in the project. Windows/PowerShell
execution, Python 3.11/3.12, and a real marketplace upload remain CI or Windows-host
evidence. The preflight report does not prove that a later audit will succeed, and a
`blocked` result is not an audit outcome.

#### Phase 3 completion record (2026-12-11)

**Status.** Complete. ADR-0025 was accepted by the product owner on 2026-12-11 and the
production changes below were implemented against it. Static inspection only; no
diagnostic-rule ID, report-schema, readiness, policy, package-version, or engine-pin
change. No target execution, dependency installation, or auto-fix was added. Phase 4 was
not started.

**Root cause and fixes.**

- **F-01 all-or-nothing artifact abort.** `ArtifactsModule.run()` returned
  `_artifact_error_module()` whenever the inventory was incomplete, so one skipped symlink
  disabled every `ART-*` check over visible regular files. `ArtifactInventory` now exposes
  `skipped_entries` and `scan_errors` separately, plus `partial` and `incomplete_reason`.
  A non-fatal partial inventory evaluates visible files; only a fatal root error aborts.
- **Absence is no longer a pass.** The artifacts module distinguishes positive evidence
  (`add_evidence`) from absence conclusions (`add_absence`). With no finding and an
  incomplete inventory, a check becomes `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the
  incomplete reason instead of `PASSED`. `ART-005` requires a complete inventory even for
  positive `INFO` findings. `NOT_APPLICABLE` is used only on a complete inventory, so a
  not-visible main executable on a partial inventory is `SKIPPED`, not `NOT_APPLICABLE`.
- **`SYS-003` stays for genuine failures.** Symlinked entries and locked-down development
  directories are coverage limitations; a root that cannot be read, a stat/read failure,
  malformed PE data, and an exhausted depth/count/size bound keep `SYS-003`/`ERROR`.
- **Security module.** `SEC-004`/`SEC-005` now scan visible artifact files and skip only a
  clean absence conclusion on a partial inventory. `SEC-001`–`SEC-003` keep reporting
  visible hits; a clean result requires both the project scan and the artifact inventory
  to be complete. `SEC-006`–`SEC-010` select the main executable in strict mode on a
  partial inventory, so the "only visible executable" fallback is disabled; an unsigned
  positively identified visible main executable still produces `SEC-006`.
- **Scope boundary.** The no-follow rule is unchanged: skipped symlinks are never opened,
  resolved, or traversed. Qt/Tk artifact checks remain conservative and
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` on a partial inventory; extending their positive
  evidence is a documented follow-up, not part of Phase 3.

**Acceptance evidence.**

| Criterion | Result |
|---|---|
| Symlink no longer aborts the artifact module | A healthy artifact plus one symlink yields no `SYS-003`, passes `ART-001`/`ART-002` from the visible executable, and reports `PARTIAL`/`REVIEW_REQUIRED` end-to-end. |
| Positive evidence survives | Visible wrong-architecture and unsigned executables, invalid runtime DLL, nested layout, secret, development database, and debug artifact produce their normal findings; tests assert the finding status. |
| Absence does not pass | Missing expected executable (including an expected-executable symlink), missing runtime DLL, missing Qt plugin, empty-directory result, clean development-artifact/large-file/layout result, and clean secret scan are `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the incomplete reason. |
| External target never read | `tests/security/test_no_execution.py` and `test_external_artifact_symlink_target_is_never_scanned` place a sentinel outside the root and assert its content never reaches stdout, stderr, or a finding. |
| Completeness/policy unchanged | `completeness=PARTIAL`, default policy `FAIL`, exit `1`, and `--allow-incomplete` behavior are unchanged; a partial audit never reports `READY`. |
| Schema/rule stability | Report schema `1.0`, rule catalog `2026.12.4`, package `1.0.0`, rule IDs, severities, confidences, statuses, and skip reasons are unchanged; no new field or enum value. |
| Clean artifact unchanged | A complete inventory keeps the existing `PASSED` absence results; the Phase 4 audit fixtures still pass. |
| New tests | Symlinked file, symlinked directory, expected-executable symlink, external target, visible secret/database/debug evidence, unsigned and wrong-architecture visible executables, invalid runtime DLL, missing plugin, empty-directory suppression, nested layout, max-file and max-total-byte limits, and empty artifact. |

**Verification.**

```text
.venv/bin/python -m pytest -q
675 passed, 5 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6910 statements, 579 missed, 92%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
198 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
(no output)
```

The five skips are the PowerShell execution tests, which require `pwsh`; that binary is
absent on this host, so Windows/PowerShell behavior is CI evidence, not local execution
proof.

**Bundle.** Rebuilt from the combined uncommitted working tree with
`scripts/build_agensi_bundle.py --force --allow-dirty`: 126 files, 1,265,979 bytes,
`source_tree: "modified"`, engine `1.0.0`, pin `d39dd98`. `scripts/verify_engine.py`
exited `0`; no `__pycache__`/`.pyc` files are present. It is not a tagged release
artifact.

**Graphify.** `graphify update .` exited `0` after the Phase 3 change and produced 2487
nodes, 7343 edges, and 188 communities. Follow-up queries resolved `ArtifactInventory`,
`incomplete_reason`, `_skipped_absence`, `_record_scan_errors`, and the new
`test_partial_artifact_*` cases. `graph.json` reflects the changed source; the new tests
are the proof.

**Remaining limitations.** Positive Qt/Tk evidence from a partial inventory is not
evaluated; those checks stay skipped. `SEC-006`–`SEC-010` require a positively identified
visible main executable on a partial inventory, so an unnamed single executable does not
produce a signature result. A skipped symlink no longer appears as a `SYS-003` finding; it
is visible in module notes, check details, and `completeness.skipped_checks`.

### Phase 3 — Coverage-aware artifact inspection (highest risk)

**Goal.** Keep the no-follow boundary while allowing safe, partial inspection when the
inventory is incomplete (F-01). A single symlink must not turn every artifact check into
a generic engine error, but an incomplete inventory must never become a clean pass.

**Prerequisite.** ADR-0025 accepted. It must define:

- which checks are positive-evidence checks (safe on a partial inventory);
- which checks require complete inventory to claim absence or a pass;
- how partial results are represented with the existing `completeness`, `CheckStatus`,
  and `SkipReason` vocabulary without a schema change;
- why `PARTIAL`/`REVIEW_REQUIRED` remains mandatory and why `READY` is impossible.

> **Status 2026-12-11:** ADR-0025 is **accepted** and Phase 3 is complete. The
> implementation, tests, documentation, and verification evidence are above and in
> [[adr/ADR-0025-coverage-aware-artifact-inspection|ADR-0025]]. Phase 4 was implemented
> later; see its completion record above.

**Scope.**

- `parsing/artifact.py`: preserve no-follow; expose skipped entries and a stable
  incomplete-inventory reason.
- `modules/artifacts/module.py`: do not call `_artifact_error_module` solely for a skipped
  symlink; evaluate visible files and downgrade absence-based conclusions to `SKIPPED`.
- `modules/security/module.py`: keep project scans running; run visible-file artifact
  checks; do not skip clean project checks because the artifact inventory is partial;
  keep signature checks `SKIPPED` when the main executable is not visible.
- Preserve `SYS-003` for genuine scan errors and limits, not for a benign skipped link.
- Update [[SECURITY_MODEL]], [[DIAGNOSTIC_RULES]], [[ARCHITECTURE]],
  [[TEST_STRATEGY]], [[LIMITATIONS]], and [[TROUBLESHOOTING]].

**Exact acceptance criteria.**

- A symlinked file or directory in an otherwise healthy artifact no longer produces a
  module-level `SYS-003` solely for the symlink; the inventory is `PARTIAL` and readiness
  is `REVIEW_REQUIRED`.
- Visible positive evidence is still reported: an unsigned or wrong-architecture main
  executable, a secret in a visible file, a development database, and a debug artifact
  produce their normal findings.
- Absence-based checks do not pass on a partial inventory. At minimum, a missing expected
  executable, missing runtime DLL, missing plugin, and clean secret scan are `SKIPPED`
  (not `PASSED`) with a documented reason; the report never says `READY`.
- A symlink that points outside the artifact is still never followed; the security tests
  prove no outside content is read.
- `completeness=PARTIAL`, default policy `FAIL`, and `--allow-incomplete` behavior are
  unchanged across the change.
- Report JSON remains schema `1.0` valid; no new field or enum value is required. If a
  new skip reason is unavoidable, stop and update the schema/ADR first.
- New tests cover: symlinked file, symlinked directory, outside target, expected
  executable symlink, visible secret plus symlink, signature-visible case, max-file and
  max-size limits, and an empty artifact.
- Full suite, coverage (`>=92%`), Ruff, format, Mypy, and security invariants pass.
- Graphify refresh and query verification complete.

**Likely files.** `src/release_doctor/parsing/artifact.py`,
`src/release_doctor/modules/artifacts/module.py`,
`src/release_doctor/modules/security/module.py`, tests and fixtures, ADR-0025,
security/diagnostic/architecture/test docs.

### Phase 4 — Target coverage and policy decision (complete)

> **Status 2026-12-12: complete. ADR-0026 accepted 2026-12-11 by the project owner
> (option 1: target coverage gap → `PARTIAL` + default policy failure). No target code,
> installer, or artifact was executed.**

**Decision.** [ADR-0026](../adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md)
defines validated release coverage as Windows targets and makes the following audit-level
changes:

- An explicit or inferred Linux/macOS target is a target-coverage gap: completeness
  `PARTIAL`, readiness `REVIEW_REQUIRED`, default policy `FAIL`/exit `1`, and `PROJ-012`
  (`HIGH`/`WARNING`) reports the gap. `--allow-incomplete` can pass the policy but never
  makes the audit ready.
- An unknown target is the same coverage gap with the existing `PROJ-009` finding; no
  `PROJ-012` is invented when no OS is known.
- Windows targets are unchanged. Rule-level `NOT_APPLICABLE` behavior is unchanged; only
  the aggregate claim is corrected.
- Non-Windows targets remain accepted at argument parsing and still receive cross-platform
  source, dependency, resource, and secret inspection.

**Implementation.** `platform/targets.py` owns `VALIDATED_TARGET_OSES`,
`target_is_outside_validated_coverage()`, and `target_coverage_gap()`;
`engine/runner.py` marks completeness `PARTIAL` and forwards the reason;
`engine/readiness.py` appends the reason to `readiness.coverage_gaps`; the fingerprint
module emits `PROJ-012`; the CLI prints the coverage-gap reasons. `engine/policy.py` is
unchanged because the existing incomplete-audit rule already fails the default policy.

**Acceptance evidence.**

| Criterion | Evidence |
|---|---|
| Explicit non-Windows target cannot be ready | `healthy_pyside6` + artifact + `--target linux-x64`: `PARTIAL`, `REVIEW_REQUIRED`, coverage gap `target linux-x64 is outside validated release coverage (Windows targets only)`, `PROJ-012` `HIGH`, policy `FAIL`, exit `1` |
| Unknown target matches the documented decision | Same fixture with no target: `PARTIAL`, `REVIEW_REQUIRED`, `PROJ-009`, target-unknown gap, policy `FAIL`, exit `1` |
| Supported target behavior unchanged | `--target windows-x64` reports no target-coverage gap and no `PROJ-012`; the Linux-host SignTool/`ART-007` skips remain the only new gaps |
| `--allow-incomplete` never fakes readiness | Linux target + `--allow-incomplete --fail-on critical`: policy `PASS`, exit `0`, completeness `PARTIAL`, readiness `REVIEW_REQUIRED` |
| New rule has metadata, fixture, tests, and a catalog bump | `PROJ-012` registered; `linux_classifier` fixture; unit and integration tests; catalog `2026.12.5` |
| Report schema remains `1.0` | Positive schema validation for Linux and unknown reports; a document missing `target` is rejected |
| Full verification and Graphify refresh | See below |

**Stable contracts.** Report schema `1.0`, package/CLI `1.0.0`, existing rule IDs and
severities, exit-code meanings, default `fail_on`, and `--allow-incomplete` semantics are
unchanged. The only new rule is `PROJ-012`; the rule catalog is `2026.12.5`.

**Verification (2026-12-12).** `696 passed, 5 skipped`; coverage `92%` (6930 statements,
578 missed); Ruff check/format clean (200 files); Mypy clean (69 source files); security
invariants OK; `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell
execution tests (`pwsh` is absent on this Linux host). Windows, PowerShell, Python
3.11/3.12, and Authenticode execution remain CI or Windows-host evidence.

**Graphify.** `graphify update .` exited `0` after the Phase 4 change and produced 2519
nodes, 7406 edges, and 205 communities; follow-up queries resolved
`target_coverage_gap`, `target_is_outside_validated_coverage`, `PROJ-012`, and the new
`test_phase4_target_policy.py` cases.

**Files.** `src/release_doctor/platform/targets.py`, `src/release_doctor/engine/runner.py`,
`src/release_doctor/engine/readiness.py`,
`src/release_doctor/modules/fingerprint/module.py`,
`src/release_doctor/rules/definitions.py`, `src/release_doctor/rules/catalog.py`,
`src/release_doctor/cli/audit.py`; tests and the `linux_classifier` fixture; ADR-0026 and
the decision index; diagnostics, schema, CLI, CI, limitations, troubleshooting,
architecture, skill, status, and session records.

### Phase 5 — Deferred feature candidates (V1.2, not V1.1)

These are valid improvements but are **not** confirmed V1.1 defects:

1. **Installer signature check** (F-11): new `SEC-012` or explicit installer scope,
   Windows/SignTool tests, synthetic certificate fixture.
2. **Qt GUI library coverage** (F-10): new `QT-007` or a version-specific extension to
   `QT-002`; needs a library/plugin model and false-positive testing.
3. **Static build-command data evidence** (F-05 follow-up): parse a narrow, documented
   build-command file format for `--add-data`; do not interpret arbitrary shell.
4. **Additional packagers** (F-12): AppImage/py2app/build-system detection; out of the
   Windows-first V1 scope.
5. **Bundle signing/authenticity**: the manifest is integrity, not a signature; adding
   signing needs a supply-chain ADR.

Each feature needs its own ADR, rule ID, fixtures, Windows evidence, and release note.

## 7. Recommended order

1. **Phase 1** first. It fixes false findings and a false pass with low blast radius and
   establishes the test/fixture pattern for later work.
2. ✅ **Phase 2 complete (2026-12-10).** It was isolated to the skill/release surface and
   verified without changing diagnostic semantics. It also prevents a cache-inside-project
   problem before more users run the skill.
3. ✅ **Phase 3 complete (2026-12-11).** ADR-0025 was accepted and the highest-risk
   artifact-coverage change was implemented and verified: visible evidence is preserved,
   absence checks are `SKIPPED` on a partial inventory, and the no-follow boundary is
   unchanged.
4. ✅ **Phase 4 complete (2026-12-12).** ADR-0026 was accepted and the target-coverage
   change was implemented after the Phase 3 artifact semantics: unknown and non-Windows
   targets are `PARTIAL`/`REVIEW_REQUIRED` with the default policy failing, Windows behavior
   is unchanged, and report schema `1.0` is preserved.
5. **Phase 5** only after V1.1 ships or the owner explicitly expands scope. It is feature
   work, not remediation.

Phases 1 and 2 were independent and were completed without changing the engine pin; the
same release manager still coordinates the `SKILL.md`/bundle changes. Phase 4 was reviewed
and completed after Phase 3, preserving the existing Windows behavior.

## 8. Highest-risk changes and guardrails

| Change | Risk | Guardrail |
|---|---|---|
| Phase 3 partial artifact inspection | A partial inventory could accidentally produce a clean pass or hide an absent file | Positive-only findings; absence claims become `SKIPPED`; `PARTIAL`/`REVIEW_REQUIRED` mandatory; no `READY`; security tests prove no outside read |
| Phase 4 target/readiness semantics | Breaking CI expectations or report consumers | ADR-0026; schema-compatible; explicit decision on default policy; release notes; existing Windows behavior unchanged |
| Phase 2 provisioning cache | Breaking offline cache reuse or Windows provisioning | Preflight tests; valid cache/bundle tests; byte-identical verifier; PowerShell/Windows CI evidence |
| Phase 1 dependency mappings | A provider mapping or support-family shortcut could hide a genuinely missing dependency | Separate the DEP-001 provider map from the DEP-002 support-family handling; control fixture with only `PyQt6-Qt6`/`PyQt6-sip`; positive and negative tests |
| Phase 1 `ART-003` matcher | A stricter matcher could false-fail a valid runtime layout | Accept `python3.dll` and `python3XX.dll`; keep missing-DLL behavior; fixtures for both |
| Phase 1 packager detection | A false positive could suppress `PROJ-008` for a project with no packager | Only known packager imports/keywords; control fixture; no execution of `setup.py` |

## 9. Explicitly out of scope for V1.1

- Runtime smoke testing and any target execution; ADR-0009 remains in force.
- Auto-fixes, dependency installation, building, packaging, signing, or installing the
  inspected project.
- Following symlinks or weakening any path boundary.
- Report schema changes, new finding statuses, or new skip reasons without an ADR and
  schema review.
- AppImage/py2app deep support, `flet build` internals, Nuitka/pyside6-deploy deep
  diagnostics, and NSIS/WiX/MSI deep parsing.
- Installer signature verification and Qt GUI library coverage (V1.2 candidates).
- Changes to the `doctor` CLI name, `release_doctor` package, rule ID prefixes, or
  `1.0` report schema.

## 10. Phase 0 outputs and synchronization

- This roadmap: `docs/phases/V1_1_ROADMAP.md`.
- Status/handoff updates: [[status/CURRENT_STATUS]], [[status/NEXT_STEPS]],
  [[SESSION_STATE]], [[SESSION_MEMORY]], [[agent-context]].
- Navigation: [[Home]], [[phases/README]], [[PHASE_ROADMAP]].
- Current-limitation notes: [[LIMITATIONS]], [[TROUBLESHOOTING]].
- Graphify: `graphify update .` was run after the documentation change and exited `0`.
  It reported no code-graph topology change (this phase changed documentation only), so
  the graph's code content is current; a follow-up `graphify query` resolved the artifact
  and security modules and the rule catalog. Semantic indexing of the new Markdown notes
  still needs an LLM API key and was not performed. The graph remains a map, not proof.
- No production code, package version, report schema, test fixture, or release artifact
  was modified in Phase 0.

## 11. Phase 0 completion evidence

| Check | Result |
|---|---|
| Baseline commit | `e5f902c1917a95485d4d3b7fbca676307da8944a` |
| Baseline tests | `626 passed, 1 skipped` |
| Baseline coverage | `92%` (6784 statements, 574 missed) |
| Ruff check / format | clean / clean |
| Mypy | clean, 69 source files |
| Security invariants | OK |
| Reproductions | F-01, F-02, F-03, F-04, F-05, F-06, F-07, F-08, F-10 |
| Source-confirmed | F-09, F-11, F-12 |
| Graphify | `graphify update .` exited `0`; no code-topology change (docs-only); follow-up query resolved the artifact/security modules and rule catalog |
| Documentation | Roadmap, status, session handoff, navigation, limitations, and troubleshooting updated; no code, test, schema, or release-artifact change |
| Working tree | Documentation-only changes; no commit, tag, push, or publication |
| Unverified on this host | Windows, PowerShell, SignTool, Python 3.11/3.12, marketplace upload |

A finding marked "reproduced" was run against a temporary copy of a repository fixture;
no target code, spec, installer, or executable was executed. A finding marked
"source-confirmed" follows directly from the current source or documentation but was not
run end-to-end on this host.
