# Phase 5 Master Prompt (archived)

> **Implementation note (2026-12-04):** This prompt describes a broad “build artifact and
> release validation” phase. The canonical [PHASE_ROADMAP](../PHASE_ROADMAP.md) defines
> Phase 5 as **Security & Distribution Inspector** (`SEC-*`, `INST-*`), and Phase 4 already
> implemented artifact inspection (`ART-001`–`ART-008`). The roadmap scope was implemented;
> see the [[phases/PHASE-5-SECURITY-INSTALLER|Phase 5 record]]. This archive preserves the
> supplied prompt unchanged for traceability.

---

# MASTER PROMPT — PHASE 5
## Python Desktop Application Release Doctor

Implement Phase 5 according to the project's documented roadmap and phase specification.

### 1. Understand Before Editing

1. Read `AGENTS.md`.
2. Read the Phase 5 specification and project roadmap.
3. Read `docs/status/CURRENT_STATUS.md`.
4. Review the Phase 4 completion report and implementation.
5. Inspect Git status.
6. Query Graphify for relevant modules and dependencies.

Verify that Phase 0–4 are complete. Do not assume completion without repository evidence.

### 2. Objective

Implement the planned build artifact and release validation capabilities.

The intended focus is inspecting generated desktop application artifacts and identifying
potential distribution problems.

Depending on the documented Phase 5 scope, this may include:

- Build output structure and expected files.
- Missing or unexpected artifact files.
- Executable format and metadata inspection.
- Binary architecture and platform compatibility.
- Shared-library and DLL dependency inspection.
- Bundled resource verification.
- Packaging output consistency.
- Artifact integrity and completeness.
- Build configuration versus generated artifact inconsistencies.

Use the actual Phase 5 specification to determine which capabilities belong here. Do not
implement unrelated future features.

### 3. Engineering Requirements

- Integrate with the existing diagnostic engine.
- Reuse project fingerprinting and earlier diagnostic results.
- Follow existing diagnostic models, rule identifiers, severity, confidence, and evidence
  conventions.
- Keep analysis deterministic and bounded.
- Distinguish confirmed problems from potential compatibility risks.
- Handle unsupported formats gracefully.
- Avoid duplicating Phase 3 and Phase 4 checks.
- Add synthetic fixtures and automated tests.
- Preserve backward compatibility.

### 4. Security Requirements

Treat all inspected artifacts as untrusted input.

- Never execute inspected executables.
- Never launch packaged applications.
- Never execute installer scripts.
- Never invoke build backends or deployment scripts.
- Never install target project dependencies.
- Use static metadata and binary inspection.
- Apply file-size, directory-depth, and scanning limits.
- Respect configured project boundaries and symlink policies.
- Handle malformed or unexpected binary files safely.

Do not weaken existing security boundaries.

### 5. Implementation Workflow

1. Inspect the existing architecture.
2. Identify reusable components.
3. Prepare a concise implementation plan.
4. Implement only Phase 5.
5. Integrate the new diagnostics.
6. Create synthetic artifact fixtures.
7. Add positive, negative, malformed-input, and boundary-condition tests.
8. Run regression and security tests.
9. Update documentation and ADRs where necessary.
10. Update the Obsidian knowledge base and `CURRENT_STATUS.md`.
11. Refresh Graphify after significant structural changes.

Do not implement future phases.

### 6. Acceptance Criteria

Phase 5 is complete only when:

- The documented artifact checks are implemented.
- Findings contain traceable evidence.
- Severity and confidence reflect actual evidence.
- Malformed artifacts do not crash unrelated diagnostics.
- Analysis is deterministic and bounded.
- No inspected application or installer is executed.
- Existing Phase 0–4 tests continue to pass.
- New tests demonstrate expected behavior.
- Documentation accurately describes capabilities and limitations.

### 7. Completion Report

Provide:

1. Implementation summary.
2. Artifact formats and checks supported.
3. Diagnostic rules implemented.
4. Files created and modified.
5. CLI demonstrations using synthetic artifacts.
6. Test results and failures.
7. Security verification.
8. False-positive assessment.
9. Known limitations and deferred checks.
10. Updated project status.
11. Phase 6 readiness assessment.

Do not fabricate results or claim unverified capabilities.

Do not commit changes.

**Begin by inspecting the repository and its authoritative Phase 5 specification. Preserve the existing architecture and implement only the planned Phase 5 scope.**
