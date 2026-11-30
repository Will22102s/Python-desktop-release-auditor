# Python Desktop Release Doctor — Vault Home

Local diagnostic toolkit for auditing Python desktop applications before distribution.

## Start here

- [[agent-context]] — persistent brief for agents
- [[SESSION_STATE]] — fresh-session resume snapshot
- [[PRODUCT_SPEC]] — vision, users, V1 scope, limitations
- [[ARCHITECTURE]] — package layout, interfaces, execution lifecycle
- [[PHASE_ROADMAP]] — phase status and acceptance criteria

## Contracts

- [[DIAGNOSTIC_RULES]] — severity, confidence, status, rule catalog, readiness
- [[REPORT_SCHEMA]] — JSON report contract
- [[SECURITY_MODEL]] — execution/read boundaries, redaction
- [[TEST_STRATEGY]] — fixtures, test layers, quality targets

## Decisions

- [[adr/README|ADR index]]
- [[adr/ADR-0001-python-version-baseline|0001 — Python baseline]]
- [[adr/ADR-0002-modular-diagnostic-architecture|0002 — Modular architecture]]
- [[adr/ADR-0003-static-inspection-by-default|0003 — Static inspection]]
- [[adr/ADR-0004-finding-classification-and-readiness|0004 — Classification & readiness]]
- [[adr/ADR-0005-report-schema-and-versioning|0005 — Report schema]]
- [[adr/ADR-0006-python-first-rule-architecture|0006 — Python-first rules]]
- [[adr/ADR-0007-host-target-capability-model|0007 — Capabilities]]
- [[adr/ADR-0008-ci-exit-codes-and-policy|0008 — CI exit codes]]
- [[adr/ADR-0009-runtime-test-separation|0009 — Runtime separation]]
- [[adr/ADR-0010-v1-scope-narrowing|0010 — V1 scope]]
- [[adr/ADR-0011-stdlib-first-dependency-policy|0011 — Stdlib-first]]
- [[adr/ADR-0012-empty-phase1-production-registry|0012 — Phase 1 registry]]
- [[adr/ADR-0013-fingerprint-profile-handoff|0013 — Profile handoff]]

## Current status

- Phase 0 complete (2026-11-30).
- Phase 1 complete (2026-11-30): package, engine, registry, CLI, 108 tests.
- Phase 2 complete (2026-11-30): fingerprint, dependencies, parsers, 159 tests.
- Next: Phase 3 — Static Analysis Engine (Resources & Paths).
- No report writers yet (Phase 6).

## Quick facts

- Product: Python Desktop Release Doctor
- Distribution: `python-desktop-release-doctor`
- Package: `release_doctor`
- CLI: `doctor`
- Python: 3.11+
- Runtime dependencies: none
- Primary target: Windows x64, PyInstaller
- Frameworks: Tkinter, PySide6, PyQt6 (full defined coverage); Flet (partial)
