# Python Desktop Release Auditor

<p align="center">
  <strong>Audit your Python desktop application before it reaches your users.</strong>
  <br>
  Security. Dependencies. Packaging. Release readiness.
</p>

<p align="center">
  <em>Static release-readiness auditing for Python desktop applications.</em>
  <br>
  Short name: <strong>Release Auditor</strong>.
</p>

<p align="center">
  <a href="https://github.com/Will22102s/Python-desktop-release-auditor/actions/workflows/ci.yml">
    <img src="https://github.com/Will22102s/Python-desktop-release-auditor/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI">
  </a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/Analysis-Static%20Only-success" alt="Static Analysis Only">
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-green.svg" alt="MIT License">
  </a>
</p>

---

## Overview

**Python Desktop Release Auditor** is a static release-readiness auditing tool for Python desktop applications.

For compatibility, the Python distribution remains `python-desktop-release-doctor`, the
command remains `doctor`, the import package remains `release_doctor`, and the
configuration and report filenames are unchanged.

It examines application source code, dependencies, resources, framework configurations, build artifacts, security exposure, and installer configurations to identify potential release problems before distribution.

It produces deterministic, evidence-backed findings containing severity, confidence, and recommendation guidance.

Its purpose is straightforward:

**Find problems in your Python desktop application before your users encounter them.**

Supported technologies include:

- PySide6 and PyQt6
- Tkinter
- Flet
- PyInstaller
- Inno Setup
- NSIS
- WiX/MSI detection

Python Desktop Release Auditor provides a command-line interface, structured reports, configurable release policies, and CI/CD integration.

## Why Python Desktop Release Auditor?

A Python desktop application can work perfectly on its developer's computer and still fail after distribution.

Common problems include:

- Undeclared dependencies.
- Missing application resources.
- Incorrect resource paths.
- Missing Qt deployment plugins.
- Undetected dynamic imports.
- Missing bundled libraries.
- Executable architecture inconsistencies.
- Exposed credentials or private keys.
- Incomplete packaging configurations.
- Installer configurations that could overwrite user data.

These problems are easier to address before distributing an application.

Python Desktop Release Auditor helps identify these risks through static inspection.

---

## Features

### 1. Project Fingerprinting

Understand the structure of a Python desktop project.

Detect:

- Project name and version.
- Python version requirements.
- GUI framework and alternative candidates.
- Packaging technology and packaging mode.
- Dependency manager.
- Build backend.
- Application entry-point candidates.
- Target platform evidence.
- Detection confidence and conflicts.

### 2. Dependency Auditing

Analyze dependency declarations and Python imports.

Capabilities include:

- Declared versus imported dependency analysis.
- Potential undeclared dependencies.
- Import-name to distribution-name mapping.
- Optional and conditional imports.
- Platform-specific imports.
- Dynamic import detection.
- Potential PyInstaller hidden-import candidates.
- Development dependency leakage.
- Unpinned dependency observations.
- Dependency metadata inconsistencies.

### 3. Resource and Path Auditing

Identify potential problems involving application resources.

Checks include:

- Missing referenced files.
- Images, configuration files, and templates.
- Current-working-directory assumptions.
- Application-relative path handling.
- PyInstaller `datas` coverage.
- One-file `sys._MEIPASS` path usage.
- External configuration path concerns.
- Absolute development paths.
- Dynamically constructed resource paths.

### 4. Framework Deployment Auditing

Inspect framework-specific deployment requirements.

| Framework | Inspection areas |
|---|---|
| PySide6 | Qt plugins, platform plugins, image plugins, QML, translations, plugin paths |
| PyQt6 | Qt deployment and plugin-related configuration |
| Tkinter | Tcl/Tk data, icons, themes, and deployment resources |
| Flet | Build and packaging configuration detection |

Detection capabilities depend on available project evidence and supported configurations.

Ambiguous layouts may produce lower-confidence findings or skipped checks.

### 5. Build Artifact Auditing

Inspect generated application artifacts without executing them.

Checks include:

- Expected executable presence.
- PE machine architecture and subsystem.
- Runtime DLL observations.
- Development artifacts in release directories.
- Empty directories.
- Large files.
- Windows version metadata.
- Artifact directory structure.
- Release artifact manifests.

Artifact checks are Windows-first in V1.

### 6. Security Auditing

Identify potentially sensitive or risky release content.

Capabilities include:

- Private-key block detection.
- Credential and environment-file detection.
- Provider token patterns.
- Credential-shaped assignments.
- Release database and debug-artifact detection.
- Static certificate-table inspection.
- Capability-gated Authenticode verification under the ADR-0027 trust model (Increment 1
  confinement implemented; Increment 2 publisher identity blocked).
- Signer and timestamp checks.
- SmartScreen distribution guidance.

Detected secret values are redacted. Raw secrets are not echoed or hashed in reports.

### 7. Installer Auditing

Inspect installer configuration and distribution risks.

Supported inspection areas include:

- Inno Setup protected-location checks.
- User-data preservation.
- File overwrite behavior.
- Uninstall behavior.
- Installer version configuration.
- Privilege-mode configuration.
- NSIS detection.
- WiX/MSI detection.

Installer scripts are treated as untrusted input and parsed statically.

### 8. Reporting

Generate consistent reports from the same diagnostic evaluation.

| Format | Purpose |
|---|---|
| JSON | Authoritative machine-readable report |
| Markdown | Human-readable release checklist |
| HTML | Self-contained executive report |
| Artifact manifest | Sorted file paths, sizes, and SHA-256 hashes |

JSON is the authoritative diagnostic data contract.

The Markdown and HTML reports present the same evaluated findings.

Secret redaction applies across report formats.

### 9. CI/CD Integration

Use Python Desktop Release Auditor as an automated release gate.

Supported controls include:

- `--ci`
- `--fail-on`
- `--required-check`
- `--allow-incomplete`
- `--config`
- `--output`
- `--format`
- `--exclude`

Configuration is loaded with this precedence:

**CLI arguments → configuration file → defaults**

Deterministic exit codes allow release pipelines to make decisions based on configured policies.

---

## Security by Design

Python Desktop Release Auditor follows a static-analysis-first security model.

The inspected application is treated as untrusted input.

The diagnostic engine does not:

- Import or execute target application modules.
- Execute PyInstaller `.spec` files.
- Run custom build backends.
- Install dependencies from inspected projects.
- Run installers or uninstallers.
- Launch packaged applications.
- Execute shell commands found in project configuration.
- Extract archives automatically.
- Send inspected project data over the network.

PyInstaller specification files are parsed using static analysis, never executed.

Filesystem access is bounded by configured scan limits and project boundaries.

Symlinks are not followed during normal traversal.

### Authenticode Verification

Where supported, Windows signature verification may use a narrowly controlled SignTool
invocation with fixed arguments and a timeout. ADR-0027 requires OS-known Program Files
discovery, fixed-volume/NTFS and ACL validation, reparse rejection, component containment, a
minimal child environment, and a neutral working directory. Increment 1 (confinement) is
implemented; Increment 2 (Microsoft publisher identity via `WinVerifyTrust`) is blocked
because the expected publisher identity has not been established from reliable evidence.
Until both increments pass, SignTool is not executed and a present signature is
`SKIPPED`/`CAPABILITY_UNAVAILABLE`.

This is a specific, capability-gated exception; it does not execute the inspected application.

### Important Limitation

**Static analysis is not runtime testing.**

A successful audit does not prove that an application will start correctly on another computer, work on a clean Windows installation, or behave correctly after installation.

Runtime smoke testing remains deferred under ADR-0009 and is not part of V1.1.

See [Security Model](docs/SECURITY_MODEL.md) and [Limitations](docs/LIMITATIONS.md).

---

## Installation

### Requirements

- Python 3.11 or newer.

The core package has no third-party runtime dependencies.

### Install from Source

Clone the repository:

```bash
git clone https://github.com/Will22102s/Python-desktop-release-auditor.git

cd Python-desktop-release-auditor
```

Install the package:

```bash
python -m pip install .
```

Verify the installation:

```bash
doctor --version
```

### Run Without Installation

The repository and Agensi bundle include a launcher:

```bash
python scripts/doctor.py --version
```

A standalone `SKILL.md` upload provisions the same launcher into a user cache directory
before the audit; see [Agensi Skill Integration](#agensi-skill-integration).

The launcher uses the same diagnostic engine as the installed command-line application.

### Development Installation

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it.

Linux/macOS:

```bash
source .venv/bin/activate
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install development dependencies:

```bash
python -m pip install -e ".[dev]"
```

---

## Quick Start

### 1. Inspect a Project

Fingerprint a desktop application:

```bash
doctor inspect ./MyDesktopApp
```

Specify a target platform when known:

```bash
doctor inspect ./MyDesktopApp --target windows-x64
```

### 2. Run a Full Audit

```bash
doctor audit ./MyDesktopApp
```

This executes the production diagnostic registry and prints a terminal summary.

A plain audit does not write report files.

### 3. Inspect the Release Artifact

Provide the application source and generated release directory:

```bash
doctor audit ./MyDesktopApp \
  --artifact ./MyDesktopApp/dist/MyApp \
  --target windows-x64
```

### 4. Generate Reports

```bash
doctor audit ./MyDesktopApp \
  --artifact ./MyDesktopApp/dist/MyApp \
  --target windows-x64 \
  --output ./release-doctor-output \
  --format all
```

This generates the available JSON, Markdown, and HTML reports. A relative `--output` path is
resolved against the audited project root, not the current working directory; use an
absolute path when the reports must go elsewhere.

Use `--force` when intentionally replacing existing report files.

### 5. Inspect Installer Configuration

```bash
doctor audit ./MyDesktopApp \
  --installer ./installer/setup.iss
```

---

## CI/CD Integration

Python Desktop Release Auditor can act as a release policy gate.

Example:

```bash
doctor audit ./MyDesktopApp \
  --artifact ./MyDesktopApp/dist/MyApp \
  --target windows-x64 \
  --ci \
  --fail-on high \
  --required-check SEC-006 \
  --output ./release-doctor-output
```

In CI mode:

- The audit is non-interactive.
- JSON is written by default.
- HTML generation is disabled.
- The configured release policy determines the exit status.

### Exit Codes

| Code | Meaning |
|---|---|
| `0` | Audit completed and release policy passed |
| `1` | Audit completed and release policy failed |
| `2` | Invalid arguments, input, configuration, or output path |
| `3` | Internal diagnostic engine or registry failure |

A policy failure is not necessarily a program crash. It can indicate that the release policy found blocking issues.

Incomplete audits fail the default policy because skipped checks are not treated as successful checks.

### Readiness States

| State | Meaning |
|---|---|
| `READY_FOR_MANUAL_VALIDATION` | Static checks completed without findings above INFO; manual validation is still required |
| `PASS_WITH_WARNINGS` | Audit completed with warnings |
| `REVIEW_REQUIRED` | Findings or coverage gaps need human review |
| `BLOCKED` | A confirmed critical finding or hard failure blocks release |

Readiness and policy results are separate concepts. A permissive policy does not automatically make a project ready.

See [CI Guide](docs/CI.md) for configuration and integration details.

---

## Configuration

Create a `release-doctor.toml` file in the project root:

```toml
[policy]
fail-on = "high"
required-checks = ["SEC-006", "ART-001"]
allow-incomplete = false

[scan]
exclude = ["generated", "vendor"]

[scan.limits]
max-files = 50000
max-depth = 32
max-file-size-bytes = 5242880
max-total-bytes = 536870912
audit-timeout-seconds = 300
```

Run the audit:

```bash
doctor audit ./MyDesktopApp --config release-doctor.toml
```

Command-line arguments take precedence over configuration values.

Unknown configuration keys are rejected rather than silently ignored.

---

## Diagnostic Rules

Every diagnostic rule has a stable identifier and associated metadata.

Examples:

| Category | Example rules |
|---|---|
| Resources | `RES-001` — Missing referenced resource |
| Framework | `QT-001` — Qt deployment issue |
| Artifacts | `ART-001` — Missing expected artifact |
| Security | `SEC-002` — Credential exposure |
| Installer | `INST-002` — Installer overwrite risk |

List available rules:

```bash
doctor rules list
```

Inspect an individual rule:

```bash
doctor rules show SEC-006
```

Findings include relevant evidence, severity, confidence, and recommendations.

Heuristic observations are not presented as confirmed defects.

---

## Agensi Skill Integration

The repository includes [`SKILL.md`](SKILL.md), an Agensi skill that orchestrates Python Desktop Release Auditor.

The skill:

1. Invokes the existing diagnostic CLI.
2. Reads the authoritative JSON report.
3. Explains findings using actual evidence.
4. Presents severity, confidence, readiness, and recommendations.
5. Communicates limitations and unresolved conditions.

It does not implement a second diagnostic engine or invent findings.

Agensi accepts a multi-file ZIP (up to 1,000 files and 50 MB on the website; 100 files and
5 MB through the agent upload). The recommended distribution is the bundle built below,
which needs no Git clone and no first-run network access. A standalone `SKILL.md` upload is
also supported and provisions the engine itself before an audit: it requires Bash 3.2+ on
Linux/macOS or PowerShell 5.1+ on Windows, Python 3.11+, and Git, reuses a verified checkout
of the pinned full commit `d39dd988efdc314234e1d329e03ffc9346fadc8a` under
`${XDG_CACHE_HOME:-$HOME/.cache}/python-desktop-release-auditor/repos/<sha>` on Linux/macOS
or `%LOCALAPPDATA%\python-desktop-release-auditor\repos\<sha>` on Windows, and otherwise
fetches that exact revision from the fixed repository URL. The bootstrap blocks verify
`HEAD`, `origin`, the required files, and a clean tree before use. A valid cached checkout
works offline. The skill never requires `doctor` on `PATH`, never installs the package, and
never tracks `main`.

The bundle carries `engine-manifest.json`, which records the pinned revision, the engine
version, the source-tree state, the required files, and a SHA-256 hash and byte size for
every other bundle file. `scripts/verify_engine.py` verifies the manifest before an audit,
and the same verifier is embedded byte-for-byte in both bootstrap blocks. The manifest is
an integrity and consistency record, not a signature: it does not prove who built the
bundle. Bundle discovery uses `AUDITOR_BUNDLE_DIR`, the auditor-home `bundle/` directory,
or a documented per-user skill root; the skill never searches the inspected project or the
current working directory for an engine.

Build the curated marketplace bundle:

```bash
python scripts/build_agensi_bundle.py \
  --output dist/agensi-bundle \
  --force
```

The bundle directory is `python-desktop-release-auditor/`, containing `SKILL.md`, `src/`,
`scripts/`, `schemas/`, `engine-manifest.json`, `LICENSE`, and the public documentation.
The current bundle has 125 files (about 1.18 MB uncompressed), which fits the website upload
limit (1,000 files / 50 MB) but exceeds the 100-file agent-upload path; upload the ZIP
through the website. The bundled `SKILL.md` is verified byte-for-byte against the canonical
repository file.
Verify the bundle before upload:

```bash
python dist/agensi-bundle/python-desktop-release-auditor/scripts/verify_engine.py \
  dist/agensi-bundle/python-desktop-release-auditor \
  d39dd988efdc314234e1d329e03ffc9346fadc8a
```

The installed `doctor` entry point remains the primary path; `scripts/doctor.py` is the
fallback launcher. A release bundle must be built from a clean tree whose engine files match
the pin and must record `source_tree: "clean"`; `--allow-dirty` is only for local
verification.

---

## Known Limitations

Python Desktop Release Auditor deliberately avoids claiming more than its checks can establish.

Current limitations include:

- Runtime application behavior is not tested.
- Clean-machine compatibility is not guaranteed.
- macOS deep artifact inspection is outside V1 scope.
- SmartScreen reputation cannot be calculated locally.
- Dynamic dependency declarations cannot always be resolved.
- Unusual import-to-distribution mappings may require additional mapping data.
- Custom PyInstaller hooks and build-generated resources may not be visible to static inspection.
- Flet `flet build` detection is limited, while `flet pack` analysis is partial.
- Framework plugin layouts vary between versions and packaging configurations.
- Artifact and signature checks depend on host capabilities and available verification tools.

An incomplete or unsupported check is reported as such rather than silently treated as a pass.

See [LIMITATIONS.md](docs/LIMITATIONS.md) for the complete list.

---

## Documentation

| Document | Description |
|---|---|
| [Product Specification](docs/PRODUCT_SPEC.md) | Product goals and scope |
| [Architecture](docs/ARCHITECTURE.md) | Internal architecture and diagnostic flow |
| [Diagnostic Rules](docs/DIAGNOSTIC_RULES.md) | Complete rule catalog |
| [CLI Reference](docs/CLI.md) | Commands and options |
| [Security Model](docs/SECURITY_MODEL.md) | Security boundaries and threat model |
| [Report Schema](docs/REPORT_SCHEMA.md) | JSON report structure |
| [CI Guide](docs/CI.md) | Automated release gating |
| [Limitations](docs/LIMITATIONS.md) | Supported checks and known gaps |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common issues |
| [Release Guide](docs/RELEASING.md) | Build and distribution procedure |
| [Changelog](CHANGELOG.md) | Version history |

---

## Development

Run the automated tests:

```bash
python -m pytest
```

Run Ruff:

```bash
ruff check .
ruff format --check .
```

Run type checking:

```bash
mypy src
```

Run security invariant checks:

```bash
python scripts/check_security_invariants.py
```

The project uses automated CI across Linux and Windows with supported Python versions.

Contributions should preserve the static-only security model, deterministic diagnostics, evidence-backed findings, and existing architectural boundaries.

---

## License

This project is licensed under the **MIT License**.

See the [License](LICENSE) file for the full text.

---

<p align="center">
  <strong>Python Desktop Release Auditor</strong>
  <br>
  Audit before release. Find problems before your users do.
</p>
