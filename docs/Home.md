# Python Desktop Release Auditor — Vault Home

Static release-readiness auditing for Python desktop applications. **Security.
Dependencies. Packaging. Release readiness.**

## Start here

- [[AGENTS|Agent contract]] — mandatory workflow, Obsidian/Graphify rules, and the phase
  completion checklist
- [[PROJECT_OVERVIEW]] — one-page orientation
- [[agent-context]] — persistent brief for agents
- [[DEVELOPMENT_WORKFLOW]] — how to plan, implement, test, and document a change
- [[SESSION_STATE]] — fresh-session resume snapshot
- [[SESSION_MEMORY]] — durable session handoff and decisions

## Status and phases

- [[status/CURRENT_STATUS|Current status]] — verified implementation state
- [[status/NEXT_STEPS|Next steps]] — V1.1 decision and maintenance work
- [[phases/V1_1_ROADMAP|V1.1 roadmap]] — Phase 0 evidence, Phase 1 and Phase 2 completion records, and phased plan
- [[phases/V1_1_FINALIZATION_REPORT|V1.1 finalization report]] — release-readiness evidence, blockers, and verdict
- [[phases/V1_1_POST_REVIEW_REMEDIATION|V1.1 post-review remediation]] — P1–P4 fixes, tests, and the unresolved CI evidence
- [[phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION|V1.1 SignTool trust implementation]] — ADR-0027 acceptance, Increment 1, Increment 2 blocker, and Windows-native status
- [[phases/V1_1_WINDOWS_TRUST_VALIDATION|V1.1 Windows trust validation]] — native Windows suite, CI integration, publisher evidence blocker, and partial-validation verdict
- [[phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION|V1.1 Windows CI failure remediation]] — all 39 Windows failures, harness fixes, and the original CREATOR OWNER findings
- [[phases/V1_1_ACL_INHERITANCE_REMEDIATION|V1.1 ACL inheritance remediation]] — accepted Amendment 1 (Option B), inheritance-aware evaluator, regression matrix, and verification
- [[phases/V1_1_POST_CI_REMEDIATION_2|V1.1 post-CI remediation 2]] — Git Bash path harness, contextual OWNER RIGHTS, regression matrix, and Windows CI status
- [[phases/V1_1_POST_CI_REMEDIATION_3|V1.1 post-CI remediation 3]] — bootstrap script placement, native sentinel reconstruction, host-independent ACL-backend test, and clone-origin normalization
- [[phases/V1_1_POST_CI_REMEDIATION_4|V1.1 post-CI remediation 4]] — Git Bash launcher PATH/HOME handling, fake-`git` execution proof, long-path staging clone, native profile variables for the embedded sanitizer, and pending Windows CI
- [[phases/README|Phase records]] — completion records and short specifications
- [[phases/PHASE_08|Phase 8 record]] — SKILL.md, CI, docs, and release completion
- [[phases/PHASE_06|Phase 6 record]] — reporting and CI/CD completion
- [[PHASE_ROADMAP]] — canonical phase order, scope, and acceptance criteria
- [[CI|CI and automation guide]] — commands, config, exit codes, workflow example
- [[RELEASING|Release checklist]] — versioning, release procedure, Agensi bundle layout
- [[CHANGELOG|Changelog]] — release notes for V1

## Canonical documents

- [[PRODUCT_SPEC]] — vision, users, V1 scope, limitations
- [[ARCHITECTURE]] — package layout, interfaces, execution lifecycle
- [[DIAGNOSTIC_RULES]] — severity, confidence, status, rule catalog, readiness
- [[REPORT_SCHEMA]] — JSON report contract
- [[SECURITY_MODEL]] — execution/read boundaries, redaction
- [[TEST_STRATEGY]] — fixtures, test layers, quality targets
- [[CLI]] — commands, flags, targets, exit codes
- [[TROUBLESHOOTING]] — common failures and false positives
- [[LIMITATIONS]] — what the audit cannot prove
- [[security/PHASE_8_SECURITY_REVIEW|Phase 8 security review]] — acceptance evidence
- [[SKILL|SKILL.md]] — Agensi orchestration contract

## Decisions

- [[DECISIONS]] — quick decision index
- [[adr/README|ADR index]] — canonical Architecture Decision Records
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
- [[adr/ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference|0014 — Evidence, scan bounds & target inference]]
- [[adr/ADR-0015-resource-path-resolution-and-static-pyinstaller-analysis|0015 — Resource paths & static PyInstaller analysis]]
- [[adr/ADR-0016-framework-and-artifact-inspection-boundaries|0016 — Framework & artifact boundaries]]
- [[adr/ADR-0017-security-and-installer-inspection-boundaries|0017 — Security & installer boundaries]]
- [[adr/ADR-0018-reporting-configuration-and-ci-boundaries|0018 — Reporting, configuration & CI boundaries]]
- [[adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration|0019 — Agensi skill packaging & CLI orchestration]]
- [[adr/ADR-0020-distribution-packaging-and-release-supply-chain|0020 — Distribution packaging & release supply chain]]
- [[adr/ADR-0021-posix-project-relative-paths|0021 — POSIX project-relative paths]]
- [[adr/ADR-0022-product-rebranding-and-stable-identifiers|0022 — Product rebranding & stable identifiers]]
- [[adr/ADR-0023-adopt-the-mit-license|0023 — Adopt the MIT License]]
- [[adr/ADR-0024-skill-self-provisioning|0024 — Skill self-provisioning]]
- [[adr/ADR-0025-coverage-aware-artifact-inspection|0025 — Coverage-aware artifact inspection (accepted)]]
- [[adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy|0026 — Target coverage gaps & unknown-target policy (accepted)]]
- [[adr/ADR-0027-signtool-trust-model|0027 — SignTool trust model (accepted)]]
- [[adr/ADR-0027-amendment-1-ace-inheritance-semantics|0027a — ACE inheritance and CREATOR OWNER semantics (accepted)]]

## Prompt archive

- [[prompts/README|Prompt archive index]]
- [[prompts/PHASE-2-MASTER-PROMPT|Phase 2 master prompt]]
- [[phases/PHASE_03.md_O3|Phase 3 master prompt]]
- [[prompts/PHASE-4-MASTER-PROMPT|Phase 4 master prompt]]
- [[prompts/PHASE-5-MASTER-PROMPT|Phase 5 master prompt]]

## Knowledge graph

Graphify builds a local code graph in `graphify-out/` (gitignored, regenerable). Query it
before broad code exploration:

```bash
graphify query "how does the fingerprint module publish the project profile?"
graphify path "FingerprintModule" "ProjectProfile"
graphify explain "DiagnosticModule"
```

Query before significant cross-module changes and refresh after structural changes with
`graphify update .` (AST-only, no API cost). Verify the refresh succeeded. Read
`graphify-out/GRAPH_REPORT.md` only for broad architecture context. The graph is a map,
not proof: check the actual source before changing behavior. Query/refresh is mandatory
per [[AGENTS]]; no paid API or cloud upload is enabled.

## Current status

- Phase 0 complete (2026-11-30).
- Phase 1 complete (2026-11-30): package, engine, registry, CLI, 108 tests.
- Phase 2 complete (2026-11-30): fingerprint evidence/confidence, target inference,
  dependency inspection, parsers, 196 tests.
- Phase 3 complete (2026-12-03): resource/path inspection, PyInstaller static config, safe
  archive listing, Inno groundwork, 282 tests; ADR-0015.
- Phase 4 complete (2026-12-03): framework deployment checks, artifact inspection, PE
  headers, artifact manifest, 378 tests; ADR-0016.
- Phase 5 complete (2026-12-04): secret detection/redaction, Authenticode facts, Inno
  Setup checks, NSIS/WiX/MSI detection; ADR-0017.
- Phase 6 complete (2026-12-05): JSON/Markdown/HTML reports, artifact manifest integration,
  `release-doctor.toml`, CI policy and exit codes, 511 tests; ADR-0018.
- Phase 8 complete (2026-12-05): Agensi `SKILL.md`, bundled launcher, cross-platform
  CI/release workflows, user documentation, security review, performance harness, 538 tests;
  ADR-0019. V1 release preparation raised the suite to 548 tests.
- Phase 7 deferred to V1.1 (runtime smoke test; ADR-0009). V1 is feature-complete.
- V1 release prepared (2026-12-05): version `1.0.0`, curated sdist, `CHANGELOG.md`,
  reproducible Agensi bundle, pinned Actions, and release tooling declared; ADR-0020;
  548 tests. The annotated `v1.0.0` tag was created later that day at `1a14dc0`; it
  predates the rebranding and V1.1 (see [[phases/V1_1_FINALIZATION_REPORT]]).
- Windows CI path normalization (2026-12-05): project-relative model/report paths are POSIX
  on every host and normalized before deduplication/sorting; ADR-0021; 567 tests.
- V1 blocker remediation (2026-12-05): session metadata sanitized; internal docs excluded
  from public artifacts; Graphify tooling kept local; bundle bytecode eliminated; release
  workflow quality gate added; licensing decision documented (now MIT, ADR-0023).
- Standalone skill provisioning (2026-12-06): `SKILL.md` fetches or reuses the immutable
  pinned engine revision in a per-revision user cache on Bash and PowerShell, runs the
  verified repository launcher without a global install, and the generated bundle is
  byte-checked against the canonical skill; ADR-0024. Engine regression fixes cover
  INST-002/INST-004 user-data detection and DEP-006 production-declared development tools.
- Offline bundle and provisioning hardening (2026-12-07): the multi-file bundle is the
  preferred offline path and carries `engine-manifest.json` plus `scripts/verify_engine.py`;
  both bootstraps verify the manifest, revision, hashes, verifier, and launcher before an
  audit. Git diagnostics are fail-closed sanitized, staging uses `mktemp`/GUID directories,
  and the Bash block explicitly requires Bash 3.2+. The pin is
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`; 626 tests pass. The local verification bundle
  is not a release artifact; Phase 2 rebuilt it from the uncommitted working tree with
  `source_tree: "modified"`.
- V1.1 Phase 0 planning (2026-12-08): baseline re-verified at `e5f902c` (626 passed,
  1 skipped; 92% coverage); confirmed defects, likely defects, limitations, and feature
  candidates are classified in [[phases/V1_1_ROADMAP|the V1.1 roadmap]]. No application
  code or release artifact changed.
- V1.1 Phase 1 correctness fixes (2026-12-09): dependency support distributions, strict
  `ART-003` runtime DLL validation, `cx_Freeze`/`py2exe` `setup.py` detection, `RES-003`
  static-scope wording, and bundle-provenance documentation. Rule catalog `2026.12.4`;
  644 passed, 1 skipped; 92% coverage. Report schema and package version unchanged. Phase 2
  was not started at that point. Completion record:
  [[phases/V1_1_ROADMAP|V1.1 roadmap]].
- V1.1 Phase 2 provisioning hardening (2026-12-10): validated absolute cache resolution
  (`XDG_CACHE_HOME`/`HOME`, `LOCALAPPDATA`/`USERPROFILE`), `PROVISION_FAILED code=18`,
  richer `code=11` interpreter diagnostics, read-only `AUDITOR_PREFLIGHT=1`, and a rebuilt
  verified bundle. 659 passed, 5 skipped; 92% coverage. No pin, schema, rule, or policy
  change. Completion record: [[phases/V1_1_ROADMAP|V1.1 roadmap]].
- V1.1 Phase 3 coverage-aware artifact inspection (2026-12-11): a skipped symlink no longer
  aborts `ART-*`/`SEC-*`; visible positive evidence is still reported and absence-based
  conclusions become `SKIPPED`. No pin, schema, rule catalog, or policy change; readiness
  stays `PARTIAL`/`REVIEW_REQUIRED`. 675 passed, 5 skipped; 92% coverage. Decision:
  [[adr/ADR-0025-coverage-aware-artifact-inspection|ADR-0025]]. Completion record:
  [[phases/V1_1_ROADMAP|V1.1 roadmap]].
- V1.1 Phase 4 target coverage and policy (2026-12-12): unknown and explicit/inferred
  Linux/macOS targets are audit-level coverage gaps (`PARTIAL`, `REVIEW_REQUIRED`, default
  policy `FAIL`/exit `1`); `PROJ-012` reports a known non-Windows target. Windows behavior and
  rule-level `NOT_APPLICABLE` are unchanged; `--allow-incomplete` may pass the policy but
  never readiness. Rule catalog `2026.12.5`; 696 passed, 5 skipped; 92% coverage. Decision:
  [[adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy|ADR-0026]]. Completion
  record: [[phases/V1_1_ROADMAP|V1.1 roadmap]].
- V1.1 SignTool trust implementation (2026-12-12): ADR-0027 accepted; Increment 1
  (OS-known-folder anchoring, ACL/volume validation, reparse rejection, containment, and
  process isolation) implemented and locally verified; Increment 2 (Microsoft publisher
  identity) blocked pending reliable evidence. `SIGNTOOL` is false and no SignTool execution
  occurs. 775 tests pass with `pwsh`; coverage 89%; Windows-native validation outstanding.
  Record: [[phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION]].
- Internal session/status/phase/prompt notes are maintainer records; they are excluded from
  the published sdist and Agensi bundle.
- Knowledge infrastructure verified 2026-12-01; `AGENTS.md` strengthened 2026-12-05 to make
  Obsidian and Graphify synchronization mandatory for every phase.

## Quick facts

- Product: Python Desktop Release Auditor
- Distribution: `python-desktop-release-doctor`
- Package: `release_doctor`
- CLI: `doctor`
- License: MIT (`LICENSE`)
- Python: 3.11+
- Runtime dependencies: none
- Primary target: Windows x64, PyInstaller
- Frameworks: Tkinter, PySide6, PyQt6 (full defined coverage); Flet (partial)
- Skill: the multi-file bundle is preferred and verified by `engine-manifest.json`;
  standalone `SKILL.md` provisions the pinned engine; the skill orchestrates the CLI and
  does not reimplement checks
- Version: `1.0.0` (the published `v1.0.0` tag is pre-rebranding; V1.1 is unreleased)
