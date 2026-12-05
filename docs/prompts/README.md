# Prompt Archive

Long phase prompts are stored here so future sessions do not need them re-pasted. The
archive is part of the Obsidian vault and is linked from [[Home]].

| Prompt | Phase | Status | Note |
|---|---|---|---|
| [[PHASE-2-MASTER-PROMPT]] | 2 — Project Fingerprinting | Implemented | Canonical Phase 2 requirements and verification checklist |
| [[phases/PHASE_03.md_O3|PHASE_03.md_O3]] | 3 — Static Analysis Engine | Implemented | Supplied master prompt; canonical scope remains [[PHASE_ROADMAP]] and the [[phases/PHASE-3-RESOURCES-PATHS|Phase 3 record]] |
| [[PHASE-4-MASTER-PROMPT]] | 4 — Framework & Artifact Inspector | Implemented | Supplied master prompt; canonical scope remains [[PHASE_ROADMAP]] and the [[phases/PHASE-4-FRAMEWORK-ARTIFACTS|Phase 4 record]] |
| [[PHASE-5-MASTER-PROMPT]] | 5 — Security & Distribution Inspector | Implemented | Supplied prompt described a broader artifact-validation phase; canonical roadmap scope was implemented — see [[phases/PHASE-5-SECURITY-INSTALLER|Phase 5 record]] |

Conventions:

- One file per phase prompt: `PHASE-<n>-MASTER-PROMPT.md`.
- Every phase prompt must require the **Phase completion checklist** in `AGENTS.md`
  (tests, architecture docs, Obsidian sync, ADRs, Graphify verification,
  `CURRENT_STATUS.md`, honest report) before the phase is reported complete.
- Keep the requirement text and acceptance criteria; add an implementation note at the
  top when the phase is complete.
- The authoritative design documents remain `PRODUCT_SPEC.md`, `ARCHITECTURE.md`,
  `DIAGNOSTIC_RULES.md`, `REPORT_SCHEMA.md`, `SECURITY_MODEL.md`, `TEST_STRATEGY.md`, and
  `PHASE_ROADMAP.md`. If this archive and those documents disagree, the documents win.
