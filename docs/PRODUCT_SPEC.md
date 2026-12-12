# Product Specification — Python Desktop Release Auditor

- **Status:** Phase 8 implemented; V1 feature-complete (authoritative for product scope)
- **Version:** 0.3
- **Date:** 2026-12-05
- **Owner:** Product / Lead Architect
- **Related:** [ARCHITECTURE.md](ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [PHASE_ROADMAP.md](PHASE_ROADMAP.md)

> This document is the authoritative source for **what the product is, who it is for, and what V1 supports**.
> Technical implementation rules live in [ARCHITECTURE.md](ARCHITECTURE.md) and [SECURITY_MODEL.md](SECURITY_MODEL.md).
> Classification rules live in [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md).

---

## 1. Vision

**Python Desktop Release Auditor** (short name: **Release Auditor**) is a local diagnostic
toolkit that provides static release-readiness auditing for Python desktop applications.
Its positioning is **Security. Dependencies. Packaging. Release readiness.**

It answers one question:

> "This application works on my machine. What is likely to break when I ship it, and what can I verify before my users find out?"

The product inspects the project, its packaging configuration, and its release artifacts, then produces a deterministic, evidence-based release-readiness report with actionable fixes.

### One-line promise

> Audit your Python desktop application before it reaches your users.

Find packaging failures, missing dependencies, resource problems, security risks, and
distribution issues before they reach your users.

### What the product is not

- Not an AI prompt that claims to audit applications without running deterministic checks.
- Not a packaging or installer generator.
- Not a guarantee that an application will run on every user machine.
- Not a code-signing service and not a way to bypass Windows SmartScreen.
- Not a sandbox for executing untrusted projects.

The diagnostic engine performs the checks. The LLM (when used through the Agensi SKILL.md) only interprets findings, explains impact, and recommends fixes. It must not invent findings or upgrade a heuristic into a confirmed defect.

---

## 2. Target customers

| Customer | Problem |
|---|---|
| Indie Python developers | The app runs locally but fails on a customer's machine after packaging. |
| Freelance developers | They must deliver reliable desktop builds to clients without a release-QA process. |
| Small software agencies | They need a repeatable pre-release checklist across projects. |
| PySide6 / PyQt6 developers | Qt plugins, DLLs, and resource paths are easy to get wrong when freezing. |
| Tkinter developers | Icons, Tcl/Tk data, and asset paths break after packaging. |
| Flet developers | `flet pack` and `flet build` have different toolchains and limitations. |

Primary audience: developers who **already have a working application** and need to distribute it, not beginners learning Python.

---

## 3. Core use cases

1. **Pre-release audit** — run one command against a project and its `dist/` output, get a readiness report.
2. **Packaging regression check** — compare findings before and after a packaging change.
3. **CI gate** — fail a pipeline when a finding at or above a configured severity exists, or when the audit is incomplete.
4. **Release artifact review** — verify that the expected executable, DLLs, resources, and metadata are present and that development files were not shipped.
5. **Security review** — detect likely secrets and sensitive files in the release bundle, and verify Authenticode signature state on Windows.
6. **Installer review** — statically inspect Inno Setup configuration for upgrade, user-data, and uninstall risks.
7. **Fix guidance** — turn deterministic findings into an ordered remediation plan.

---

## 4. Product features (V1)

### 4.1 Project fingerprinting
- Identify project name, version, root, structure, and ranked entry-point candidates.
- Detect declared Python requirements and the local project interpreter separately from
  the interpreter running the audit.
- Detect dependency manager, build backend, and desktop packager as **separate** concepts,
  each with evidence and confidence.
- Detect frameworks and packaging mode with evidence, confidence, and alternative
  candidates.
- Detect host facts and infer a target platform only from project evidence; otherwise
  report the target as unknown.
- Report ambiguity, conflicts, scan limits, skipped files, and parse errors instead of
  arbitrarily picking a winner or silently truncating analysis.

### 4.2 Dependency inspection
- Parse declared dependencies from supported metadata files.
- Detect imports that are not declared and declarations that are never imported (candidates, not verdicts).
- Detect dynamic import patterns and hidden-import candidates.
- Detect platform-conditional imports.
- Detect development-only dependencies leaking into production packaging configuration.

### 4.3 Resource and path inspection
- Find literal resource references and check whether referenced files exist.
- Detect working-directory assumptions (`Path.cwd()`, relative `open()`).
- Compare resource usage with PyInstaller `datas`/`binaries` configuration.
- Detect missing icons, images, templates, fonts, config files, and databases.
- Account for one-file extraction semantics (resources extracted to a temporary directory are not persistent).

### 4.4 Framework inspection
- **Tkinter:** Tcl/Tk data, themes, icons, asset paths, GUI startup configuration.
- **PySide6 / PyQt6:** Qt platform plugins, image-format plugins, core DLLs, plugin paths, QML resources, translations.
- **Flet:** packaging method detection (`flet pack` vs `flet build`), declared assets, extension compatibility warnings. Partial coverage only.

### 4.5 Release artifact inspection
- Locate the executable and required runtime files.
- Parse PE headers for architecture, subsystem, and machine type without executing the binary.
- Check expected DLLs and resources against framework and packaging profile.
- Detect development artifacts, debug files, caches, tests, and source-control metadata in the release tree.
- Generate a file manifest with sizes and SHA-256 hashes.
- Detect empty directories and unexpectedly large files.

### 4.6 Installation and upgrade inspection
- Parse Inno Setup `.iss` scripts statically.
- Detect install-path, per-user vs per-machine, user-data separation, upgrade-overwrite, uninstaller, and metadata risks.
- Detect NSIS and MSI projects and report detection-only status where deep inspection is unavailable.
- Never compile or execute installer scripts.

### 4.7 Security and distribution inspection
- Detect likely secrets in project and release files with redacted evidence.
- Detect sensitive files (`.env`, private keys, development databases, logs, test fixtures).
- Verify Authenticode signature presence and validity on Windows using SignTool/WinVerifyTrust when available.
- Report signer, certificate validity, and timestamp information where verifiable.
- Explain SmartScreen reputation as an external, non-deterministic process; never claim to calculate it.

### 4.8 Reporting
- JSON report for machines and CI (authoritative).
- Markdown release checklist for humans.
- Artifact manifest, written when an artifact is supplied and output is enabled.
- Self-contained HTML executive report with inline CSS, escaping, and no external assets.
- Deterministic ordering and stable finding identifiers.
- Report output is opt-in (`--output`, `--format`, or `--ci`); a plain audit is read-only.

### 4.9 CI/CD integration
- Noninteractive `doctor audit ... --ci`.
- Severity threshold via `--fail-on`.
- Required-check policy via `--required-check`.
- `--allow-incomplete` for explicit best-effort audits.
- `release-doctor.toml` configuration with CLI > config > defaults precedence.
- Exit codes `0`–`3`.
- Incomplete audits fail by default.

### 4.10 Optional runtime smoke test (V1.1, not V1)
- Explicitly approved launch of a packaged executable.
- Startup timeout, exit-code capture, stdout/stderr capture, crash detection.
- Clearly labeled as a same-machine smoke test, not clean-machine validation.

### 4.11 Agensi skill and packaging (V1)
- `SKILL.md` is the canonical skill contract. It orchestrates the CLI and interprets the
  authoritative JSON report.
- The skill never reimplements a rule, invents a finding, or upgrades a heuristic.
- Agensi supports multi-file bundles; the generated bundle copies the canonical `SKILL.md`
  byte-for-byte and the builder rejects drift.
- The skill also works when it is the only uploaded file: it verifies Python 3.11+ and
  Git, then fetches or reuses an immutable pinned full commit SHA in a per-revision cache
  using Bash on Linux/macOS or PowerShell on Windows. A valid cache works offline.
- All commands run through the verified runner, which invokes
  `python <engine>/scripts/doctor.py`; `doctor` on `PATH` and `pip install .` are not
  required.
- The bundle contains `SKILL.md`, `src/release_doctor/`, `scripts/`, `schemas/`, and the
  linked public docs.
- Cross-platform CI and a release workflow verify the package on Linux and Windows.

---

## 5. Supported technologies

### 5.1 Framework support matrix

| Framework | V1 support | Defined coverage |
|---|---|---|
| Tkinter | **Full defined coverage** | Project/import detection, Tcl/Tk data presence, icon/asset references, path assumptions, packaging data configuration |
| PySide6 | **Full defined coverage** | Import detection, Qt core DLLs, platform/image plugins, plugin paths, QML/resource references, packaging hooks |
| PyQt6 | **Full defined coverage** | Same Qt coverage model as PySide6, with PyQt-specific naming |
| Flet | **Partial** | Packaging method detection, declared assets, dependency presence, known `flet pack` limitations. No deep Flutter/`flet build` internals |

"Full defined coverage" means **full coverage of the checks documented in [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md)**. It does not mean every possible application will work, and it is not a compatibility guarantee.

### 5.2 Packaging support matrix

| Packaging technology | V1 support | Notes |
|---|---|---|
| PyInstaller | **Primary, fully supported** | Spec-file AST inspection, `datas`/`binaries`/`hiddenimports`, one-file vs one-folder, output structure |
| Flet packaging | **Partial** | `flet pack` (PyInstaller-based) only; `flet build` detection and guidance |
| Nuitka | **Detection only** | Detect configuration/artifacts and report that deep diagnostics are not implemented |
| pyside6-deploy | **Detection only** | Detect `pysidedeploy.spec`; no build execution |
| Other packagers | **Detection and unsupported status** | Identify and report `NOT_APPLICABLE`/unsupported, never a false PASS |

### 5.3 Platform support

- **Target:** Windows-first. V1 defines and tests Windows x64 as the primary target.
  Validated release coverage is Windows targets only (ADR-0026); an unknown or explicitly
  non-Windows target is audited for source and security evidence but is a target-coverage
  gap and cannot reach `READY_FOR_MANUAL_VALIDATION`.
- **Host:** Windows, Linux, and macOS. The engine must run on all three.
- **Rule:** a check that requires Windows-only capability is `SKIPPED` with reason `CAPABILITY_UNAVAILABLE` on other hosts. It is never reported as `PASSED`.
- **Cross-platform artifact inspection:** PE header parsing, file presence, manifest hashing, and development-artifact detection can run on any host. Authenticode chain/timestamp verification requires Windows APIs/SignTool.
- **No cross-compilation claims.** Inspecting a Windows artifact from Linux does not prove it runs on Windows.

### 5.4 Python project recognition

Dependency/configuration files:
`pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `setup.py`, `setup.cfg`,
`Pipfile`, `Pipfile.lock`, `poetry.lock`, `uv.lock`, `pdm.lock`, `tox.ini`,
`.python-version`, `.tool-versions`, `*.spec`, `pysidedeploy.spec`, and
`*.nuitka-project`.

Build backends via `[build-system]`:
Setuptools, Hatchling, Flit, Poetry Core, PDM, uv, custom backend declarations.

Packager detection:
PyInstaller, Nuitka, Flet, pyside6-deploy, Briefcase, cx_Freeze, PyOxidizer, and py2exe.
Unsupported packagers are identified and reported as detection-only, never as a pass.

Framework detection:
Tkinter, PySide6, PyQt6, and Flet from declared dependencies and first-party static
imports. Tests, documentation, virtual environments, build output, caches, and vendored
trees are excluded from source evidence.

Keep three concepts separate at all times:
1. **Dependency manager** (Poetry, uv, pip-tools, Pipenv, PDM).
2. **Build backend** (`setuptools.build_meta`, `hatchling.build`, `flit_core.buildapi`, `poetry.core.masonry.api`, …).
3. **Desktop packager** (PyInstaller, Flet, Nuitka, pyside6-deploy).

A project can use Poetry for dependencies, Setuptools as its build backend, and PyInstaller for desktop distribution. The engine must never collapse these into one "build system" field.

---

## 6. V1 scope

### In scope
- Windows-first static audit of PyInstaller projects using Tkinter, PySide6, or PyQt6.
- Partial Flet inspection (packaging method, assets, dependencies, known limitations).
- Project fingerprinting and ambiguity reporting.
- Dependency, resource, framework, artifact, installer (Inno Setup), and security inspection as defined in the rule catalog.
- JSON + Markdown + HTML reports, artifact manifest, deterministic ordering.
- CI mode and exit codes.
- Optional runtime smoke test only if Phase 7 is explicitly scheduled as V1.1.

### Out of scope for V1
- Guaranteeing application behavior on clean machines.
- Building, packaging, signing, or installing applications.
- Installing project dependencies.
- Executing `.spec` files, build backends, installers, or target code.
- Nuitka deep diagnostics, `pyside6-deploy` deep diagnostics, `flet build` internals.
- macOS notarization and Linux AppImage/ELF deep inspection (roadmap).
- Automatic code modification or pull-request generation.
- SmartScreen reputation calculation.
- Cloud upload, telemetry, or network calls.
- GUI application; V1 is CLI-first.

---

## 7. Commercial positioning

**Category:** Python Desktop Release Quality Assurance.

### Differentiation

| Typical packaging assistant | Python Desktop Release Auditor |
|---|---|
| Generates packaging configuration | Audits existing configuration and artifacts |
| Creates installers | Inspects installer configuration for upgrade/data risks |
| Focuses on "how to package" | Focuses on "what will fail after packaging" |
| Often framework-agnostic | Framework-specific Qt/Tkinter/Flet rules |
| Success = build completes | Success = evidence-backed release readiness |

### Pricing hypothesis (not an architectural commitment)
- Launch price: **$9.99** one-time.
- Validate willingness to pay before raising to $14.99.
- The product must earn the price through diagnostic accuracy, not feature count.

### Distribution
- Agensi `SKILL.md` product with bundled Python utilities.
- The bundle directory is `python-desktop-release-auditor/`, containing `SKILL.md` +
  `src/release_doctor/` + `scripts/` + `schemas/` + docs; the installed `doctor` entry
  point remains the primary path. See
  [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md) and
  [RELEASING.md](RELEASING.md).
- The CLI must also be usable standalone so the deterministic engine is independently
  valuable.

### Licensing
- The project is licensed under the **MIT License**; the root `LICENSE` file is
  authoritative (ADR-0023).
- Pricing and marketplace publication remain separate owner decisions and are not implied
  by the license.

---

## 8. Product limitations (must be stated in reports)

1. Static analysis cannot prove runtime behavior.
2. A successful audit is not a clean-machine compatibility test.
3. A valid signature does not guarantee SmartScreen trust or immediate execution.
4. Cross-platform inspection is capability-limited; Windows-only checks may be skipped.
5. Heuristic checks (dynamic imports, path literals) produce candidates, not confirmed defects.
6. Framework and packager detection can be ambiguous in monorepos or multi-target projects.
7. The tool does not understand every custom build backend or custom PyInstaller hook.
8. Third-party binary dependencies may be invisible without executing the build.
9. Installer inspection is static; it does not prove installer behavior.
10. Flet and Nuitka support are intentionally limited in V1.

---

## 9. Success criteria for V1

- Seeded test projects produce the expected rule IDs, severities, and evidence.
- No incomplete audit is reported as `READY_FOR_MANUAL_VALIDATION`.
- Every report validates against the published JSON Schema.
- Static inspection never imports or executes target application code.
- Findings are deterministic across repeated runs on the same inputs.
- A developer can act on the report without reading the source of the tool.

---

## 10. Future roadmap (summary)

| Version | Focus |
|---|---|
| V1 | Windows-first PyInstaller QA, Tkinter/PySide6/PyQt6, partial Flet, Inno Setup, JSON/Markdown/HTML, CI |
| V1.1 | Optional runtime smoke test, richer installer coverage |
| V2 | Nuitka, pyside6-deploy, flet build, NSIS/MSI deep inspection, richer Qt deployment |
| V3 | macOS bundles/signing/notarization, Linux ELF/AppImage, cross-platform artifact QA |

Detailed phase scope and acceptance criteria: [PHASE_ROADMAP.md](PHASE_ROADMAP.md).

---

## 11. Open product questions

These are tracked as assumptions, not silently decided:

1. Will buyers pay for a diagnostic-only product when packaging assistants exist?
2. ~~Does the Agensi packaging model require a single-file script layout, or can it bundle a
   `src/` package?~~ Resolved by
   [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md): bundle the
   typed `src/` package plus a thin launcher. Confirm the marketplace accepts it on a real
   upload.

Resolved by ADRs (kept for context):
- Flet depth: partial, per [ADR-0010](adr/ADR-0010-v1-scope-narrowing.md).
- Runtime testing: V1.1 only, per [ADR-0009](adr/ADR-0009-runtime-test-separation.md).
- HTML report: V1, implemented in Phase 6.
- Installer depth: Inno Setup deep, NSIS/MSI detection-only in V1, per [ADR-0010](adr/ADR-0010-v1-scope-narrowing.md).
- Agensi bundle layout and CLI orchestration: [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md).

---

## 12. References

Technical claims in this blueprint are based on the following official sources (verified 2026-11-30):

- Python Packaging User Guide — <https://packaging.python.org/>
- Python `tomllib` (added in 3.11) — <https://docs.python.org/3/library/tomllib.html>
- PyInstaller spec files are executable Python — <https://pyinstaller.org/en/stable/spec-files.html>
- PyInstaller runtime resource location (`sys._MEIPASS`) — <https://pyinstaller.org/en/stable/runtime-information.html>
- Qt for Python deployment — <https://doc.qt.io/qtforpython-6/deployment/>
- `pyside6-deploy` (Nuitka wrapper, installs packages, standalone default) — <https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html>
- Flet packaging with PyInstaller (`flet pack` is not a cross-compiler) — <https://flet.dev/docs/publish/using-pyinstaller/>
- Tkinter documentation — <https://docs.python.org/3/library/tkinter.html>
- Microsoft SignTool — <https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool>
- Microsoft SmartScreen reputation — <https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation>
- Inno Setup help — <https://jrsoftware.org/ishelp/>
- NSIS documentation — <https://nsis.sourceforge.io/Docs/>

Where a claim could not be verified against an official source, it is marked as an assumption or open question in this document or the relevant ADR.
