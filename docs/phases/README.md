# Phase Records

> Completion records and short specifications. The canonical scope and acceptance criteria
> remain [[PHASE_ROADMAP]]. These notes link to it and record what was actually verified.

| Phase | Status | Record |
|---|---|---|
| 0 — Foundation & Architecture | ✅ Complete (2026-11-30) | [[PHASE-0-FOUNDATION]] |
| 1 — Core Engine & CLI | ✅ Complete (2026-11-30) | [[PHASE-1-ENGINE-CLI]] |
| 2 — Fingerprinting & Dependencies | ✅ Complete (2026-11-30) | [[PHASE-2-FINGERPRINT-DEPENDENCIES]] |
| 3 — Resources & Paths | ✅ Complete (2026-12-03) | [[PHASE-3-RESOURCES-PATHS]] |
| 4 — Framework & Artifacts | ✅ Complete (2026-12-03) | [[PHASE-4-FRAMEWORK-ARTIFACTS]] |
| 5 — Security & Installer | ✅ Complete (2026-12-04) | [[PHASE-5-SECURITY-INSTALLER]] |
| 6 — Reporting & CI/CD | ✅ Complete (2026-12-05) | [[PHASE_06]] |
| 7 — Runtime Smoke Test (V1.1) | ⬜ Deferred | [[PHASE_ROADMAP]] |
| 8 — Hardening & SKILL.md | ✅ Complete (2026-12-05) | [[PHASE_08]] |
| V1.1 Phase 0 — Upgrade planning | ✅ Complete (2026-12-08) | [[V1_1_ROADMAP]] |
| V1.1 Phase 1 — Correctness fixes | ✅ Complete (2026-12-09) | [[V1_1_ROADMAP]] |
| V1.1 Phase 2 — Provisioning hardening | ✅ Complete (2026-12-10) | [[V1_1_ROADMAP]] |
| V1.1 Phase 3 — Coverage-aware artifact inspection | ✅ Complete (2026-12-11) | [[V1_1_ROADMAP]] |
| V1.1 Phase 4 — Target coverage and policy | ✅ Complete (2026-12-12) | [[V1_1_ROADMAP]] |
| V1.1 SignTool trust implementation | 🟡 Partial (2026-12-12; Increment 1 complete, Increment 2 blocked) | [[V1_1_SIGNTOOL_TRUST_IMPLEMENTATION]] |
| V1.1 Windows trust validation | 🟡 Partially validated (2026-12-12; native Windows suite prepared, not executed) | [[V1_1_WINDOWS_TRUST_VALIDATION]] |
| V1.1 Windows CI failure remediation | 🟡 Harness fixed (2026-12-13; commit `f16d2d2`); ACL policy superseded by Amendment 1 | [[V1_1_WINDOWS_CI_FAILURE_REMEDIATION]] |
| V1.1 ACL inheritance remediation | ✅ Implemented (2026-12-13; commit `048d487`); Windows CI pending | [[V1_1_ACL_INHERITANCE_REMEDIATION]] |
| V1.1 post-CI remediation 2 | ✅ Implemented (2026-12-14; commit `f16d2d2`); Windows CI pending | [[V1_1_POST_CI_REMEDIATION_2]] |
| V1.1 post-CI remediation 3 | ✅ Committed (2026-12-15; `98f9b9d`); Windows CI pending | [[V1_1_POST_CI_REMEDIATION_3]] |
| V1.1 post-CI remediation 4 | ✅ Committed (2026-12-15; `c012e82`); Windows follow-up uncommitted (2026-12-17); Windows CI pending | [[V1_1_POST_CI_REMEDIATION_4]] |
| V1.1 finalization assessment | ❌ Not ready (2026-12-12) | [[V1_1_FINALIZATION_REPORT]] |

## Conventions

- A phase record is created when the phase starts and completed when its acceptance
  criteria are verified.
- A phase record is completed only after the **Phase completion checklist** in `AGENTS.md`
  passes; record actual verification evidence, not intentions.
- If a record and [[PHASE_ROADMAP]] disagree, the roadmap wins for scope and the record is
  corrected.
- Do not create a completion record for a phase that has not been verified.
- [[V1_1_ROADMAP]] is the V1.1 planning and completion record. Its Phase 0–4 sections are
  complete; any remaining work is V1.2 feature work and must not be reported as implemented
  until its acceptance criteria and the Phase completion checklist pass.
