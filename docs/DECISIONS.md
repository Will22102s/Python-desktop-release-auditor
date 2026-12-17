# Decisions

> Navigation hub for the Architecture Decision Records (ADRs). The canonical index is
> [[adr/README|docs/adr/README.md]]. This page is a quick reference; if it and an ADR
> disagree, the ADR wins.

## Key decisions

| Area | Decision | ADR |
|---|---|---|
| Python | Python 3.11+ baseline; use `tomllib` and modern typing | [[adr/ADR-0001-python-version-baseline|0001]] |
| Architecture | In-process, explicitly registered `DiagnosticModule`s; deterministic order; error isolation | [[adr/ADR-0002-modular-diagnostic-architecture|0002]] |
| Safety | Static inspection only; never import/execute target code, specs, installers, or executables | [[adr/ADR-0003-static-inspection-by-default|0003]] |
| Classification | Severity + confidence + status; four-state, coverage-aware readiness | [[adr/ADR-0004-finding-classification-and-readiness|0004]] |
| Report | JSON is authoritative; schema `1.0` with `MAJOR.MINOR` versioning | [[adr/ADR-0005-report-schema-and-versioning|0005]] |
| Rules | Python logic + Python metadata catalog; no JSON diagnostic DSL | [[adr/ADR-0006-python-first-rule-architecture|0006]] |
| Platforms | Host is not target; missing capability is `SKIPPED`, never `PASSED` | [[adr/ADR-0007-host-target-capability-model|0007]] |
| CI | Exit `0` pass, `1` policy fail, `2` input/config, `3` engine failure; incomplete audits fail by default | [[adr/ADR-0008-ci-exit-codes-and-policy|0008]] |
| Runtime | Runtime execution excluded from V1; separate approved command in V1.1 | [[adr/ADR-0009-runtime-test-separation|0009]] |
| Scope | PyInstaller fully supported; Tkinter/PySide6/PyQt6 defined coverage; Flet partial; Nuitka/pyside6-deploy detection-only | [[adr/ADR-0010-v1-scope-narrowing|0010]] |
| Dependencies | No runtime dependencies in V1; standard library only | [[adr/ADR-0011-stdlib-first-dependency-policy|0011]] |
| Phase 1 | Production registry starts empty; no report writers until Phase 6 | [[adr/ADR-0012-empty-phase1-production-registry|0012]] |
| Handoff | Fingerprint publishes `ProjectProfile` through `ModuleResult`; engine updates later modules and the report | [[adr/ADR-0013-fingerprint-profile-handoff|0013]] |
| Fingerprinting | Evidence/confidence, bounded scans, ranked entry points, conservative target inference | [[adr/ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference|0014]] |
| Resources | Explicit path-resolution bases; static spec AST only; uncertainty-aware `datas` coverage; canonical rule prefixes preserved | [[adr/ADR-0015-resource-path-resolution-and-static-pyinstaller-analysis|0015]] |
| Frameworks & artifacts | Artifact-dependent checks skip without an artifact; Windows-first Qt/Tk checks; `flet build` unsupported; bounded symlink-safe artifact traversal; PE headers only; manifest in Phase 4, output in Phase 6 | [[adr/ADR-0016-framework-and-artifact-inspection-boundaries|0016]] |
| Security & installer | Secrets never echoed; static certificate table or capability-gated SignTool; SmartScreen guidance only; Inno Setup parsed as text, NSIS/WiX/MSI detection-only | [[adr/ADR-0017-security-and-installer-inspection-boundaries|0017]] |
| Reporting & CI | JSON authoritative; output opt-in; overwrite requires `--force`; `--ci` JSON-only/no HTML; policy always evaluated; CLI > config > defaults | [[adr/ADR-0018-reporting-configuration-and-ci-boundaries|0018]] |
| Agensi packaging | `SKILL.md` orchestrates the CLI and interprets JSON; `python-desktop-release-auditor/` bundle contains `SKILL.md` + `src/` + `scripts/` + docs; no rule reimplementation | [[adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration|0019]] |
| Distribution & supply chain | Curated sdist allowlist and public-doc bundle; internal session/status/phase/prompt notes excluded; wheel package-only; Obsidian plugins and Graphify tooling gitignored; Actions pinned to commit SHAs; release tooling is an extra, not a runtime dependency; release workflow has a quality gate | [[adr/ADR-0020-distribution-packaging-and-release-supply-chain|0020]] |
| Path representation | Project-relative model/report paths use POSIX `/` on every host; absolute paths and filesystem operations stay native; normalize before dedup/sort/storage | [[adr/ADR-0021-posix-project-relative-paths|0021]] |
| Product identity | Public name is Python Desktop Release Auditor; distribution, CLI, import package, config/report filenames, rule IDs, and schema contract remain stable | [[adr/ADR-0022-product-rebranding-and-stable-identifiers|0022]] |
| Licensing | MIT License; root `LICENSE` is authoritative; package metadata and docs agree | [[adr/ADR-0023-adopt-the-mit-license|0023]] |
| Skill provisioning | Standalone `SKILL.md` fetches a verified immutable full commit SHA into a per-revision user cache and runs the launcher; Bash and PowerShell; bundle is canonical and byte-checked | [[adr/ADR-0024-skill-self-provisioning|0024]] |
| Artifact coverage | No-follow inventory stays mandatory; partial inventories evaluate positive evidence, skip absence-based conclusions, and remain `PARTIAL`/`REVIEW_REQUIRED`; schema `1.0` unchanged | [[adr/ADR-0025-coverage-aware-artifact-inspection|0025]] |
| Target coverage & policy | Unknown, Linux, and macOS targets are audit-level coverage gaps: `PARTIAL`, `REVIEW_REQUIRED`, default policy FAIL/exit `1`, `--allow-incomplete` may pass but never READY; `PROJ-012` for known non-Windows targets; rule-level `NOT_APPLICABLE` unchanged | [[adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy|0026]] |
| SignTool trust | Accepted 2026-12-12: OS-anchored Program Files discovery (no environment trust), NTFS/ACL validation, reparse-point rejection, component containment, minimal child environment/neutral CWD, and `WinVerifyTrust` publisher identity. Two increments: Increment 1 confinement, Increment 2 identity; default/release execution requires both. Interim execution is not permitted in V1.1. Untrusted/unverifiable tool is `SKIPPED`/`CAPABILITY_UNAVAILABLE`, never an invalid signature; V1.1 must not release an unverified SignTool as trusted | [[adr/ADR-0027-signtool-trust-model|0027 (accepted)]] |
| ACE inheritance semantics | **Accepted 2026-12-13 (Option B).** Evaluate inherit-only ACEs where they become effective (on children), not on the parent; reject a directory that grants an untrusted principal child creation/replacement/deletion or DACL/owner rights; inspect existing children directly; no blanket `CREATOR OWNER` exemption. **Clarified 2026-12-14:** `OWNER RIGHTS` (`S-1-3-4`) resolves contextually to the object's already-validated owner and is never a global trust entry; `CREATOR OWNER` (`S-1-3-0`) stays distinct and fail-closed | [[adr/ADR-0027-amendment-1-ace-inheritance-semantics|0027 amendment 1 (accepted)]] |

## How to add a decision

1. Copy the style of an existing ADR under `docs/adr/`.
2. Name it `ADR-NNNN-short-title.md`.
3. Set status to `Proposed`, `Accepted`, `Superseded`, or `Deprecated`.
4. Add it to [[adr/README|the ADR index]] and to this table.
5. If it supersedes a decision, link both records.
6. Update the affected authoritative document in the same change.

ADRs record **decisions**, not implementation tutorials. See the repository
development workflow for the documentation process.
