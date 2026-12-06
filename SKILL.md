---
name: python-desktop-release-auditor
description: "Static release-readiness auditing for Python desktop applications. Use when the user asks to audit a PyInstaller, PySide6, PyQt6, Tkinter, or Flet desktop app for security, dependency, packaging, resource, framework, artifact, installer, or release-readiness risks before distribution, or asks whether an app will work after packaging. Runs a deterministic static CLI and interprets its JSON report; it does not execute the target application."
---

# Python Desktop Release Auditor

**Security. Dependencies. Packaging. Release readiness.**

*Audit your Python desktop application before it reaches your users.*

This skill audits a Python desktop application **before it reaches its users**. It covers
security, dependencies, packaging, and release readiness. The diagnostic engine is a
local, deterministic, static-only CLI. The skill's job is to run that CLI and explain its
evidence-backed findings; it is **not** a second diagnostic implementation.

The public product name is **Python Desktop Release Auditor** (short name **Release
Auditor**). The `doctor` CLI, `release_doctor` import package, configuration file, report
filenames, and report schema remain unchanged for compatibility (ADR-0022).

## What this skill is for

Use it when the user wants to know what is likely to break after packaging, for example:

- A PyInstaller build that fails on another machine.
- Missing Qt plugins, Tcl/Tk data, icons, QML, translations, or other resources.
- Imports that are not declared, hidden-import candidates, or dev dependencies in the
  release.
- A release directory with the wrong executable, architecture, DLLs, or development files.
- Secret material, credential files, or unsigned Windows executables.
- Inno Setup upgrade, uninstall, privilege, or user-data risks.
- A repeatable pre-release gate for CI.

Do **not** use it to build, package, sign, install, or run the application.

## Prerequisites

The skill needs Python 3.11+ and the `release_doctor` package. Prefer the installed CLI:

```bash
doctor --version
```

If the package is not installed but the bundle is present, use the bundled launcher:

```bash
python scripts/doctor.py --version
```

The launcher only bootstraps `src/` and calls the same CLI. It does not implement checks.

The bundle contains `SKILL.md`, `README.md`, `CHANGELOG.md`, `LICENSE`, `pyproject.toml`,
`src/release_doctor/`, `scripts/doctor.py`, `scripts/build_agensi_bundle.py`,
`scripts/check_security_invariants.py`, `scripts/benchmark_large_project.py`, `schemas/`,
and the public product documentation under `docs/`. Internal session notes, status pages,
phase records, prompt archives, and agent workflow notes are not included. To install the
package instead, run `python -m pip install .` from the bundle root; the installed `doctor`
entry point is the primary path.

## Workflow

1. **Confirm the inputs.** Ask for the project root and, when available, the release
   artifact directory (for example `dist/MyApp`) and the target platform. Do not guess a
   target: if the user has not supplied one, run without `--target` and let the tool infer
   or report `unknown`.
2. **Run the static audit.** Prefer CI mode so the JSON report is written:

   ```bash
   doctor audit ./MyApp \
     --artifact ./MyApp/dist/MyApp \
     --target windows-x64 \
     --ci \
     --fail-on high \
     --output ./release-doctor-output
   ```

   Use `--format all` instead of `--ci` when the user wants the Markdown checklist and the
   self-contained HTML executive report. `--ci` writes JSON only by default;
   `--ci --format markdown` also writes the checklist.
3. **Read the authoritative JSON report.** The file is
   `<project>/release-doctor-output/release-doctor-report.json` (or the directory passed
   with `--output`). Treat `findings`, `checks`, `summary`, `completeness`, `readiness`, and
   `policy` as the source of truth.
4. **Explain, do not invent.** Quote rule IDs, severity, confidence, status, evidence, and
   remediation from the report. Never add a finding, upgrade a heuristic to a confirmed
   defect, or claim a clean-machine guarantee.
5. **Report the outcome.** Lead with readiness and the policy result, then the blocking
   findings, then warnings and coverage gaps, then the recommended fixes in priority order.
6. **State the limits.** A static audit is not a runtime test and not a clean-machine
   validation. A successful audit does not prove the application will start on a user's
   machine.

## Commands

| Command | Purpose |
|---|---|
| `doctor inspect PATH` | Fingerprint the project without running diagnostics. |
| `doctor audit PATH` | Run the full static audit. |
| `doctor audit PATH --artifact DIR` | Also inspect the release artifact. |
| `doctor audit PATH --installer FILE` | Also inspect an Inno Setup `.iss` file. |
| `doctor audit PATH --ci` | Write the JSON report; non-interactive. |
| `doctor audit PATH --output DIR --format all` | Write JSON, Markdown, and HTML. |
| `doctor rules list` | List known rule IDs and titles. |
| `doctor rules show RULE-ID` | Show one rule's metadata and remediation. |

Useful flags:

- `--target windows-x64` — explicit target; overrides inference.
- `--fail-on critical|high|medium|low|info` — policy threshold (default `high`).
- `--required-check RULE-ID` — a rule that must not fail, skip, or error (repeatable).
- `--allow-incomplete` — allow an incomplete audit to pass the policy; readiness still
  reports the gap.
- `--exclude build,dist` — skip named directories during source scanning.
- `--config release-doctor.toml` — select a configuration file.
- `--force` — overwrite existing report files.
- `--verbose` — show more terminal detail.

## Exit codes

| Code | Meaning | What to do |
|---|---|---|
| `0` | Audit completed and the release policy passed | Summarize the report and remaining warnings. |
| `1` | Audit completed and the release policy failed | Treat as a release gate failure, not a crash. Read the report. |
| `2` | Invalid arguments, input, configuration, or output path | Fix the invocation; no success report was written. |
| `3` | Internal engine/registry failure | Report the failure and include the short error message. |

A policy failure (`1`) is expected for incomplete audits by default. Do not "fix" it by
silently adding `--allow-incomplete`; explain the coverage gap first.

## Readiness states

| State | Meaning |
|---|---|
| `READY_FOR_MANUAL_VALIDATION` | No findings above `INFO` and complete coverage. Still requires manual validation. |
| `PASS_WITH_WARNINGS` | Complete audit with warnings only. |
| `REVIEW_REQUIRED` | A finding, a lower-confidence critical finding, or a coverage gap needs human review. |
| `BLOCKED` | A confirmed critical finding (`CRITICAL` severity with `HIGH` confidence) or a hard failure blocks release. |

`READY_FOR_MANUAL_VALIDATION` is **not** a clean-machine guarantee. It means the static
checks that could run did run and found no blocker.

## Report files

| File | Purpose |
|---|---|
| `release-doctor-report.json` | Authoritative machine contract (schema `1.0`). |
| `release-checklist.md` | Human release checklist. |
| `release-doctor-report.html` | Self-contained executive report (non-CI only). |
| `artifact-manifest.json` | Sorted SHA-256 manifest when `--artifact` is supplied and output is enabled. |

A plain `doctor audit` writes nothing. Output is opt-in via `--output`, `--format`, or
`--ci`.

## How to present findings

Use a compact table or ordered list:

```text
[HIGH] QT-001 — Required Qt platform plugin is missing from the artifact
  Confidence: HIGH
  Evidence: No qwindows.dll or qwindowsd.dll was found in the inspected artifact.
  Fix: verify the PyInstaller Qt hooks or explicitly include the platform plugin for the
  target platform.

[MEDIUM] RES-002 — Resource path depends on the current working directory
  Confidence: MEDIUM
  Evidence: app/main.py:42
  Fix: resolve the resource relative to the bundle or module location.
```

Then add:

- **Coverage:** complete or incomplete, and why (for example a missing artifact, a
  Windows-only check on Linux, or a scan limit).
- **Not checked:** runtime behavior, clean-machine compatibility, SmartScreen reputation,
  and any host-capability gap.
- **Next step:** the smallest change that removes the highest-severity finding.

## Safety rules

- Never execute the target application, an installer, a PyInstaller `.spec`, a build
  backend, or project code.
- Never install the target project's dependencies.
- Never modify the inspected project. Report writing is limited to the output directory.
- Never echo raw secret values. The tool redacts them; do not reconstruct them from the
  project.
- Do not claim that a successful audit proves the app works on another machine, is
  malware-free, or is trusted by SmartScreen.
- Do not claim a sandbox or isolation guarantee.

## Configuration

`release-doctor.toml` at the project root can set policy, scan excludes, and limits:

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

Precedence is **CLI > configuration > defaults**. Unknown keys are rejected with exit `2`.

## Troubleshooting

- **`doctor: command not found`** — install the package, or run
  `python scripts/doctor.py ...`.
- **Exit `2` on a valid-looking path** — check the path, target id, config file, and
  whether the output files already exist (use `--force`).
- **Exit `1` on a healthy project** — the audit is probably incomplete (missing artifact,
  Windows-only check on Linux, or a scan limit). Read `completeness` and the skipped
  checks before changing the policy.
- **`--ci --format html` exits `2`** — CI mode writes JSON only; run a separate non-CI
  invocation for HTML.
- **`ART-007` is skipped** — the Windows version-metadata check requires a Windows host.
- **`SEC-006` is skipped or unverified** — Authenticode verification requires SignTool on
  Windows; Linux can detect an absent certificate table but cannot validate a signature.
- **Unexpected dependency finding** — check the declared-vs-imported evidence and the
  maintained import-name allowlist; report a verified false positive as a bug.

## Reference

- CLI reference: [docs/CLI.md](docs/CLI.md)
- Limitations: [docs/LIMITATIONS.md](docs/LIMITATIONS.md)
- Troubleshooting: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)
- Security model: [docs/SECURITY_MODEL.md](docs/SECURITY_MODEL.md)
- Report schema: [docs/REPORT_SCHEMA.md](docs/REPORT_SCHEMA.md)
- Rule catalog: [docs/DIAGNOSTIC_RULES.md](docs/DIAGNOSTIC_RULES.md)
- CI guide: [docs/CI.md](docs/CI.md)
