# Project Overview — Python Desktop Release Auditor

> Orientation note. The canonical product scope, users, support matrix, and limitations
> live in [[PRODUCT_SPEC]]. This note only explains the shape of the project so a new
> session can orient quickly.

## What it is

Python Desktop Release Auditor is a local, deterministic diagnostic CLI that provides
static release-readiness auditing for Python desktop applications. Its positioning is
**Security. Dependencies. Packaging. Release readiness.** It audits an application
**before it reaches its users**: it reads project metadata, packaging configuration, and
release artifacts, then reports evidence-backed findings and a four-state release
readiness.

It is built for developers who ship Python desktop apps on Windows, especially with
PyInstaller, and who need to catch missing resources, dependency mistakes, packaging
misconfiguration, and distribution risks before users see them.

## Core principles

- **Static inspection only.** The tool never imports, executes, or installs the inspected
  application, its build backend, its PyInstaller `.spec` file, its installer, or its
  packaged executable. See [[SECURITY_MODEL]].
- **Evidence over guesses.** Findings carry severity, confidence, status, evidence, and a
  stable fingerprint. Ambiguous evidence is reported as ambiguous, not guessed.
- **Honest readiness.** A skipped check is never a pass. An incomplete audit cannot become
  `READY_FOR_MANUAL_VALIDATION`. See [[DIAGNOSTIC_RULES]].
- **Deterministic output.** Stable ordering, stable finding IDs, relative paths, and no
  timestamps in findings.
- **Standard library only in V1.** No runtime third-party dependencies. See
  [[adr/ADR-0011-stdlib-first-dependency-policy|ADR-0011]].
- **Windows-first, PyInstaller-first.** The host is not the target; missing capability is
  `SKIPPED`, never `PASSED`. See [[adr/ADR-0007-host-target-capability-model|ADR-0007]].

## V1 scope

- PyInstaller: fully supported.
- Tkinter, PySide6, PyQt6: full defined coverage.
- Flet: partial coverage.
- Nuitka and pyside6-deploy: detection-only.
- Inno Setup: deep inspection; NSIS/MSI: detection.
- JSON report authoritative; Markdown and self-contained HTML render the same model.
- Report output is opt-in; a plain audit is read-only.
- An Agensi `SKILL.md` provisions the engine when needed, orchestrates the CLI, and
  interprets the report; it does not reimplement checks (ADR-0024).
- Cross-platform CI (Linux + Windows, Python 3.11–3.13) and a tag-triggered release
  workflow.
- Runtime smoke testing is deferred to V1.1.

## What it does not do

- It does not run the app or prove clean-machine compatibility.
- It does not install or resolve the project's dependencies.
- It does not modify the inspected project during a plain audit.
- It does not execute target code, specs, installers, or packaged apps.
- Its `SKILL.md` provisions the engine when only the skill file is uploaded, then
  orchestrates the CLI; it is not a second diagnostic engine.

See [LIMITATIONS.md](LIMITATIONS.md) for the complete list.

## Where to go next

- [[CLI|CLI reference]]
- [[LIMITATIONS|Limitations]]
- [[RELEASING|Release checklist]]
- [[ARCHITECTURE|Architecture]]
- [[PHASE_ROADMAP|Phase roadmap]]
- [[DECISIONS|Decision index]]
