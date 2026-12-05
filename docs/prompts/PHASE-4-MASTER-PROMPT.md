# Phase 4 Master Prompt — Framework & Artifact Inspector

> **Implementation note (2026-12-03):** Phase 4 is complete. The authoritative scope and
> acceptance evidence are in [[PHASE_ROADMAP]] and
> [[phases/PHASE-4-FRAMEWORK-ARTIFACTS|the Phase 4 record]]. This file preserves the
> supplied prompt for future sessions; it is not a second specification.

---

# MASTER PROMPT — PHASE 4
## Python Desktop Application Release Doctor

Implement Phase 4 according to the project's documented roadmap.

### 1. Understand the Project

Before editing:

1. Read `AGENTS.md`.
2. Read `docs/PHASE_ROADMAP.md` and relevant phase specifications.
3. Read `docs/status/CURRENT_STATUS.md`.
4. Review Phase 3's implementation and completion report.
5. Inspect Git status.
6. Query Graphify to understand the affected modules and dependencies.

Do not assume previous phases are complete without repository evidence.

### 2. Objective

Implement the framework-specific diagnostics defined for Phase 4.

The expected area of focus includes desktop framework deployment and packaging
compatibility, potentially covering:

- Qt-based applications (PySide6 and PyQt6).
- Tkinter applications.
- Flet applications.
- Framework-specific resources, plugins, and deployment dependencies.

Use the actual Phase 4 roadmap and specifications as the authority for scope. Do not
independently expand the feature list.

### 3. Engineering Requirements

- Integrate with the existing diagnostic engine.
- Reuse Phase 2 project fingerprinting and Phase 3 analysis results.
- Follow established diagnostic models, severity, confidence, and evidence conventions.
- Keep detection deterministic and evidence-based.
- Handle unsupported configurations and unresolved conditions honestly.
- Avoid duplicating existing diagnostic functionality.
- Add synthetic fixtures and automated tests.
- Minimize false positives.
- Preserve compatibility with existing CLI behavior.

### 4. Security Requirements

Treat inspected projects as untrusted.

- Do not execute target application code.
- Do not execute PyInstaller spec files.
- Do not execute deployment scripts or build backends.
- Do not install target project dependencies.
- Do not launch packaged applications.
- Use static inspection unless the approved Phase 4 specification explicitly defines a
  safe, isolated validation mechanism.

Do not weaken existing security boundaries for implementation convenience.

### 5. Development Workflow

1. Inspect the architecture and existing implementation.
2. Identify reusable modules and interfaces.
3. Prepare a concise implementation plan.
4. Implement only Phase 4.
5. Add diagnostic rules and evidence.
6. Add synthetic fixtures and tests.
7. Run regression and security tests.
8. Update documentation and architectural decisions.
9. Update Obsidian documentation and project status.
10. Refresh Graphify after significant structural changes.

Do not implement future phases.

### 6. Acceptance Criteria

Phase 4 is complete only when:

- All specified framework diagnostics are implemented or explicitly documented as
  deferred.
- Findings contain traceable evidence.
- Confidence and severity are appropriately assigned.
- Unsupported configurations are handled safely.
- Existing Phase 0–3 functionality remains intact.
- Tests demonstrate both positive and negative cases.
- Security requirements are verified.
- Documentation accurately reflects implemented capabilities.

### 7. Completion Report

Provide:

1. Implementation summary.
2. Frameworks and configurations supported.
3. Diagnostic rules implemented.
4. Files created and modified.
5. CLI demonstrations using synthetic projects.
6. Test results and failures.
7. False-positive assessment.
8. Security verification.
9. Known limitations.
10. Updated project status.
11. Phase 5 readiness assessment.

Do not fabricate test results or claim unsupported capabilities.

Do not commit changes.

**Begin by inspecting the repository and the authoritative Phase 4 specification. Preserve
the existing architecture and implement only the planned Phase 4 scope.**
