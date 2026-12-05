# Phase 2 Master Prompt — Project Fingerprinting & Detection Engine

> Archived from the Phase 2 master prompt on 2026-11-30. Phase 2 is implemented; this
> file preserves the requirements so future sessions do not need the prompt re-pasted.
> Authoritative design documents win over this archive.

## Role

You are the Lead Python Engineer implementing Phase 2 of Python Desktop Release Doctor
through OpenCode.

Phase 0 established architecture and specifications. Phase 1 implemented the package,
core models, diagnostic interfaces, registry, engine, CLI, and foundational tests.

The task is to implement the first real project-analysis capability: **Project
Fingerprinting**. The tool must inspect a Python project and determine:

- project metadata;
- Python version requirements;
- dependency manager;
- build backend;
- desktop application packager;
- GUI framework;
- application entry-point candidates;
- project structure;
- host environment;
- potential target environment;
- detection confidence and supporting evidence.

The implementation must be deterministic, evidence-based, safe, and maintainable. Work
with the actual codebase rather than assuming Phase 1 matched the original plan.

## 1. Inspect first

Read:

- `docs/PRODUCT_SPEC.md`
- `docs/ARCHITECTURE.md`
- `docs/DIAGNOSTIC_RULES.md`
- `docs/REPORT_SCHEMA.md`
- `docs/SECURITY_MODEL.md`
- `docs/TEST_STRATEGY.md`
- `docs/PHASE_ROADMAP.md`
- `docs/adr/`
- `README.md`, `pyproject.toml`, `AGENTS.md`
- source, models, context, engine, CLI, registry, tests, fixtures, git status.

Preserve existing models, interfaces, naming, exception handling, CLI behavior, and tests.
Prefer backward-compatible extensions. Document significant changes in an ADR. Do not
silently redesign previous phases.

## 2. Objectives

1. Project root identification.
2. Python project structure analysis.
3. Project metadata extraction.
4. Python version requirement detection.
5. Dependency manager detection.
6. Build backend detection.
7. Desktop packager detection.
8. GUI framework detection.
9. Application entry-point candidate detection.
10. Host environment identification.
11. Target environment inference.
12. Detection confidence classification.
13. Supporting evidence collection.
14. Ambiguity and conflict detection.
15. Fingerprinting result aggregation.
16. Integration with the existing CLI.
17. Automated fingerprinting tests.
18. Documentation updates.

The output is a structured project profile. Only report information supported by actual
evidence; do not fabricate fields because an example contains them.

## 3. Scope

In scope: static project inspection, configuration parsing, dependency metadata
inspection, Python AST analysis, framework import detection, build backend identification,
packaging configuration detection, entry-point identification, evidence, confidence,
`ProjectProfile` integration, `doctor inspect` integration, unit and integration tests.

Out of scope: full dependency vulnerability scanning, missing dependency diagnosis,
hidden import remediation, resource-path diagnostics, spec-file auditing, Qt plugin
validation, DLL/executable/PE inspection, secret scanning, code signing, SmartScreen,
installer inspection, runtime smoke testing, HTML/JSON/Markdown report generation, CI/CD
release gating, GitHub Actions integration, and final `SKILL.md`.

## 4. Architecture

Implement fingerprinting as a separate project-discovery subsystem. Adapt the structure
to the actual repository; avoid unnecessary abstractions. Each detector has a clear
responsibility. Conceptual flow:

```text
CLI -> Fingerprinting Service
     -> structure, metadata, Python version, dependency manager,
        build backend, packager, framework, entry points, environment
     -> evidence collector -> confidence resolver -> aggregator -> ProjectProfile
```

## 5. Project structure detection

Recognize `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `setup.py`,
`setup.cfg`, `Pipfile`, `Pipfile.lock`, `poetry.lock`, `uv.lock`, `pdm.lock`, `tox.ini`,
`.nox/`, `.python-version`, `.tool-versions`, `*.spec`, `pysidedeploy.spec`,
`nuitka-project.toml`, and `*.nuitka-project`.

Identify project root, source/test/build/distribution directories, common configuration
files, nested project configurations, and potential monorepos. Do not confuse a project
directory with a package, virtual environment, build output, or monorepo. Do not traverse
parent directories or the whole filesystem. Report multiple roots inside the supplied
directory. Allow an explicit root where possible.

## 6. Project metadata

Extract statically from:

- `pyproject.toml` `[project]` name, version, description, `requires-python`;
- Poetry `[tool.poetry]` name/version/description;
- `setup.cfg` static metadata;
- other common static metadata where feasible.

Never execute `setup.py` or import the project. If sources disagree, do not arbitrarily
select one. Return the selected value when justified, alternatives, evidence source,
confidence, and a conflict warning. Do not invent names or versions.

## 7. Python version requirement

Inspect `[project].requires-python`, Poetry `[tool.poetry.dependencies].python`, Pipfile
`[requires]`, `.python-version`, `.tool-versions`, and `setup.cfg`.

Keep separate:

1. declared supported Python versions;
2. locally selected Python version;
3. the interpreter running Release Doctor;
4. runtime requirements inferred from configuration.

Do not assume the local interpreter is the application's required runtime. Do not execute
project environments.

## 8. Dependency manager detection

Initial coverage: Poetry (`poetry.lock`/configuration), uv (`uv.lock`/configuration), PDM
(`pdm.lock`/configuration), Pipenv (`Pipfile`/`Pipfile.lock`), pip/requirements convention.

A `requirements.txt` alone is not definitive proof of the sole manager. Use confidence.
If several signals exist, report all evidence and identify a likely primary only when
justified. Keep manager, dependency declaration format, and lockfile format separate.

## 9. Build backend detection

Inspect `[build-system]`. Recognize Setuptools (`setuptools.build_meta`), Hatchling
(`hatchling.build`), Flit (`flit_core.buildapi`), Poetry Core
(`poetry.core.masonry.api`), PDM (`pdm.backend`), uv (`uv_build`), custom backends,
missing/malformed/unsupported/conflicting declarations.

Never execute or install a backend. A dependency declaration is not proof of a configured
backend; `[build-system]` is primary evidence. Distinguish declared backend, backend
requirement, inferred backend, and unknown. Never label a custom backend as known.

## 10. Desktop packager detection

PyInstaller: spec files, dependency declarations, pyproject configuration, packaging
command configuration. Distinguish installed/declared from configured from likely used.

Nuitka: dependency declarations, configuration, project files, options. Do not execute.

Flet: dependency declarations, project configuration, packaging configuration. Keep
framework identification separate from packaging-method identification.

PySide6 deployment: `pysidedeploy.spec`; do not confuse it with a PyInstaller spec.

Unsupported packagers: record the name and support status; do not treat lack of support as
an error.

## 11. GUI framework detection

Detect Tkinter, PySide6, PyQt6, and Flet from declared runtime dependencies, static Python
imports, framework-specific configuration, and relevant metadata.

Use `ast`; never import or execute source. Handle syntax errors gracefully and report
files that could not be analyzed.

Avoid false positives from README mentions, comments, unrelated test documentation,
vendored dependencies, virtual environments, and generated build output. Exclude `.git`,
`.venv`, `venv`, `env`, `site-packages`, `__pycache__`, `build`, `dist`, `.tox`, `.nox`,
`.pytest_cache`, `.mypy_cache`, and `.ruff_cache`.

A project can use multiple frameworks. Do not force a single selection. Report primary
candidate, additional frameworks, evidence, confidence, and ambiguity.

## 12. Entry-point candidates

Inspect `[project.scripts]`, `[project.gui-scripts]`, `[tool.poetry.scripts]`, `setup.cfg`
`console_scripts`/`gui_scripts`, and source patterns:

```python
def main(): ...


if __name__ == "__main__":
    main()
```

Common candidates: `main.py`, `app.py`, `src/main.py`, `src/app.py`,
`src/application.py`.

Rank by evidence:

| Evidence | Confidence |
|---|---|
| Explicit gui-script declaration | High |
| Explicit console-script declaration | High |
| Explicit supported project entry-point metadata | High |
| Main guard and main invocation | Medium |
| Conventional filename only | Low |

Return all meaningful candidates with source and confidence. Never import or execute them.

## 13. Host and target environment

Identify host OS, host architecture, current Python interpreter, target OS and
architecture where declared or strongly supported.

Do not assume host platform equals target platform. Target evidence may come from explicit
user input, packaging configuration, release artifact metadata where available, or
project-specific declarations. If unreliable, report `unknown`; never invent a target.
This phase identifies environments; it does not inspect binary artifacts.

## 14. Detection evidence

Every meaningful detection must be explainable. Each detection should identify what was
detected, where, why it supports the conclusion, its confidence, and whether conflicting
evidence exists. Do not report unsupported conclusions. Do not include entire sensitive
configuration contents.

Example shape:

```json
{
  "type": "framework",
  "value": "PySide6",
  "confidence": "high",
  "evidence": [
    {"source": "pyproject.toml", "detail": "PySide6 is declared as a project dependency."},
    {"source": "src/main.py", "detail": "Static import of PySide6.QtWidgets detected."}
  ]
}
```

Reuse the Phase 0/1 evidence model where possible; extend it backward-compatibly if
needed.

## 15. Confidence and ambiguity

HIGH: multiple consistent sources or an authoritative explicit declaration.
MEDIUM: a single strong source or multiple partial indicators.
LOW: heuristic inference from naming or conventional structure.

Use the Phase 0 confidence model. Do not treat detection confidence as diagnostic
severity. Do not create HIGH-severity findings merely because a detector is confident.

Conflict examples:

- `poetry.lock` + `uv.lock` -> multiple manager signals; primary may remain ambiguous.
- PySide6 declared but PyQt6 imported -> multiple Qt bindings; do not pick arbitrarily.
- `pyinstaller` in requirements but no spec/build config -> declared dependency, packaging
  usage unconfirmed.
- `main.py` + `app.py` with main guards -> multiple entry candidates; do not invent a
  primary.

## 16. Safe file scanning

Follow the Phase 0 security model. Do not traverse outside the root. Handle symlinks
safely and avoid arbitrary chains. Exclude virtualenvs/generated directories. Set file
size, traversal, and file-count limits. Handle binary files, malformed TOML, invalid
UTF-8, unreadable files, and permission errors. Avoid loading huge files. Do not scan
unrelated filesystem locations. Use configured limits; if none exist, choose defensible
defaults and document them in an ADR. When limits are reached, record that the scan is
incomplete; do not silently truncate.

Never import target modules, execute `setup.py`, execute specs, execute build backends,
execute shell commands from configuration, install dependencies, activate project
virtualenvs, launch executables, or run project tests. Static parsing only.

## 17. Fingerprinting result

Return a structured result containing the profile, detections, warnings, conflicts, scan
metadata, scan completeness, files inspected/skipped, parsing errors, limitations, and
alternative candidates. Do not overload the ordinary `DiagnosticResult`; fingerprinting
needs its own result abstraction where appropriate.

## 18. CLI integration

`doctor inspect ./MyDesktopApp` must perform real fingerprinting and print sections for
PROJECT, PYTHON, DEPENDENCY MANAGEMENT, BUILD BACKEND, DESKTOP PACKAGING, GUI FRAMEWORK,
ENTRY POINTS, ENVIRONMENT, and FINGERPRINT RESULT, with confidence, evidence, explicit
unknowns, conflicts, and scan completeness.

Evaluate options such as `--verbose`, `--exclude build,dist`, and
`--target windows-x64`. Only add useful, specified options. Explicit target options
override inference and are recorded as user-provided input.

## 19. Audit integration

Fingerprinting is part of audit initialization:

```text
doctor audit -> fingerprinting -> ProjectProfile -> DiagnosticContext
             -> registered modules -> aggregated results
```

If no production diagnostic modules exist, the profile may still be generated, but the
audit remains incomplete, no readiness is inferred, and no fake findings are generated.
Preserve Phase 1 exit codes. Never classify an unevaluated project as release-ready.

## 20. Fixtures

Minimum scenarios: standard Setuptools, Poetry, uv, Hatchling, Flit, PDM, Tkinter,
PySide6, PyQt6, Flet, PyInstaller, and ambiguous multi-framework projects.

Also test: missing `pyproject.toml`, malformed TOML, invalid Python source, missing lock
files, conflicting Python declarations, custom backend, multiple packagers, multiple entry
points, nested projects, monorepos, Unicode paths, paths with spaces, empty projects,
binary files, large source files, symlinks, inaccessible files, excluded directories, and
scan-limit exhaustion.

Use synthetic data. Never execute fixture application code.

## 21. Testing

Implement unit tests for detectors, integration tests for the service, CLI tests, profile
integration tests, confidence classification, conflict resolution, file exclusion,
scan-boundary, security, and determinism tests.

Determinism: same project + tool version + configuration -> equivalent fingerprint
results. Stable evidence/candidate/framework/warning ordering; no dependence on
filesystem enumeration order; no random identifiers in deterministic findings. Timestamps
may vary as audit metadata but must not affect conclusions.

False-positive tests must include framework names in comments, README files, virtual
environments, vendored packages, unrelated project names, and overlapping dependency
names.

## 22. Performance

Avoid reading entire virtualenvs, scanning installed site-packages, recursively processing
build artifacts unnecessarily, loading huge files, repeatedly parsing the same file, and
unbounded expensive operations. Consider file-discovery caching within one scan, reusing
parsed configuration, bounded concurrency only if deterministic, efficient AST parsing, and
clear skipped-file reporting. Correctness and predictable behavior take priority.

## 23. Documentation

Update `ARCHITECTURE.md` (subsystem, detector interfaces, data flow, evidence, confidence,
profile integration, scan limits, CLI), `PRODUCT_SPEC.md` (recognized features and current
vs planned), `TEST_STRATEGY.md` (fixtures, integration, ambiguity, false-positive tests),
`PHASE_ROADMAP.md` (deliverables/status), and `README.md` (practical inspect usage with
real tested output). Create/update ADRs for significant decisions: evidence, confidence,
scan boundaries, detector interfaces, result structure, scan limits, target inference.

## 24. Code quality

Type hints, clear public APIs, descriptive names, docstrings, consistent exceptions, small
testable functions, deterministic output, minimal dependencies, no unnecessary global
state, no circular imports, no duplicated detection logic, no unexplained magic values, no
silent error swallowing. Use existing formatting/linting/type-checking tools. Do not add a
dependency without documenting necessity. Prefer the standard library for TOML, AST, paths,
platform detection, and configuration discovery. Never evaluate configuration as Python.

## 25. Workflow

1. Repository inspection.
2. Implementation plan.
3. Detection data models.
4. Project structure detector.
5. Metadata and Python requirement detection.
6. Dependency manager and build backend detection.
7. Packager detection.
8. Framework detection with AST.
9. Entry-point detection.
10. Environment detection.
11. Fingerprinting service integration.
12. CLI integration.
13. Audit integration.
14. Automated testing.
15. Security and false-positive review.
16. Documentation updates.
17. Final verification.
18. Completion report.

## 26. Acceptance criteria

| Requirement | Acceptance criteria |
|---|---|
| Project structure | Recognizes common Python project layouts |
| Metadata | Extracts supported metadata without executing project code |
| Python requirements | Separates declared requirements from local interpreter |
| Dependency managers | Detects supported managers and reports conflicts |
| Build backends | Recognizes supported backends statically |
| Packaging systems | Detects supported packager evidence accurately |
| Frameworks | Identifies supported GUI frameworks through reliable evidence |
| Entry points | Produces ranked candidates without executing code |
| Host environment | Identifies current inspection environment |
| Target environment | Uses evidence and supports unknown states |
| Confidence | Every important detection has an appropriate confidence level |
| Evidence | Detections provide understandable evidence |
| Conflicts | Ambiguous configurations are reported honestly |
| Scan safety | Project code is never executed |
| Scan boundaries | Excluded directories and scan limits work |
| CLI | `doctor inspect` performs real fingerprinting |
| Audit integration | Uses `ProjectProfile` without false release readiness |
| Testing | All relevant fingerprinting tests pass |
| Documentation | Reflects actual implementation |
| Architecture | Remains consistent with Phase 0 and Phase 1 |

Do not claim complete support for a detector that only recognizes one superficial file
pattern. Be specific about implemented coverage.

## 27. Completion report

Report implementation summary; architecture changes; a technology coverage table
(coverage, evidence methods, limitations); files created/modified; actual CLI commands and
output for healthy, ambiguous, and partially recognizable projects; test results (executed,
passed, failed, coverage, lint, type checking); security review; false-positive review;
acceptance checklist (PASS/FAIL/NOT TESTED/DEFERRED); Phase 3 readiness; and git status.
Do not commit unless explicitly instructed.

## 28. Execution rules

1. Inspect before modifying.
2. Read Phase 0/1 documentation.
3. Preserve working functionality.
4. Follow established decisions.
5. Implement genuine static detection.
6. Never execute target code.
7. Never install target dependencies.
8. Never invoke custom build backends.
9. Never execute packaging configuration.
10. Avoid unnecessary dependencies.
11. Write tests alongside implementation.
12. Validate actual CLI behavior.
13. Document deviations.
14. Do not implement Phase 3 functionality.
15. Do not generate final `SKILL.md`.
16. Do not claim unsupported coverage.
17. Do not silently treat ambiguity as confirmed.
18. Do not declare an incomplete audit release-ready.

If Phase 1 has a blocking defect, diagnose and make the smallest justified correction;
document and test it. Do not rewrite unrelated components.

## Final directive

Implement a reliable Python project fingerprinting engine. The product must inspect an
ordinary Python desktop application and provide an evidence-backed understanding of its
structure, metadata, dependencies, build backend, framework, packaging technology, and
potential entry points. It must be safe, deterministic, bounded, and honest about
uncertainty.

**Accuracy matters more than the number of detected technologies. A tool that correctly
reports uncertainty is better than one that confidently identifies the wrong framework or
packaging system.**
