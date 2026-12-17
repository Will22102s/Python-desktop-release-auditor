# Architecture Decision Records

- **Status:** Active index
- **Date:** 2026-11-30
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md)

Architecture Decision Records (ADRs) capture decisions that are expensive to reverse or that future phases must not silently contradict.

| ADR | Title | Status |
|---|---|---|
| [0001](ADR-0001-python-version-baseline.md) | Python version baseline | Accepted |
| [0002](ADR-0002-modular-diagnostic-architecture.md) | Modular diagnostic architecture | Accepted |
| [0003](ADR-0003-static-inspection-by-default.md) | Static inspection by default | Accepted |
| [0004](ADR-0004-finding-classification-and-readiness.md) | Finding classification and readiness | Accepted |
| [0005](ADR-0005-report-schema-and-versioning.md) | Report schema and versioning | Accepted |
| [0006](ADR-0006-python-first-rule-architecture.md) | Python-first rule architecture | Accepted |
| [0007](ADR-0007-host-target-capability-model.md) | Host/target capability model | Accepted |
| [0008](ADR-0008-ci-exit-codes-and-policy.md) | CI exit codes and release policy | Accepted |
| [0009](ADR-0009-runtime-test-separation.md) | Runtime test separation | Accepted |
| [0010](ADR-0010-v1-scope-narrowing.md) | V1 scope narrowing | Accepted |
| [0011](ADR-0011-stdlib-first-dependency-policy.md) | Stdlib-first dependency policy | Accepted |
| [0012](ADR-0012-empty-phase1-production-registry.md) | Empty Phase 1 production registry and deferred report writers | Accepted |
| [0013](ADR-0013-fingerprint-profile-handoff.md) | Fingerprint profile handoff through ModuleResult | Accepted |
| [0014](ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference.md) | Fingerprint evidence, scan bounds, and target inference | Accepted |
| [0015](ADR-0015-resource-path-resolution-and-static-pyinstaller-analysis.md) | Resource path resolution and static PyInstaller analysis | Accepted |
| [0016](ADR-0016-framework-and-artifact-inspection-boundaries.md) | Framework and artifact inspection boundaries | Accepted |
| [0017](ADR-0017-security-and-installer-inspection-boundaries.md) | Security and installer inspection boundaries | Accepted |
| [0018](ADR-0018-reporting-configuration-and-ci-boundaries.md) | Reporting, configuration, and CI boundaries | Accepted |
| [0019](ADR-0019-agensi-skill-packaging-and-cli-orchestration.md) | Agensi skill packaging and CLI orchestration | Accepted |
| [0020](ADR-0020-distribution-packaging-and-release-supply-chain.md) | Distribution packaging and release supply chain | Accepted |
| [0021](ADR-0021-posix-project-relative-paths.md) | Canonical POSIX project-relative paths | Accepted |
| [0022](ADR-0022-product-rebranding-and-stable-identifiers.md) | Product rebranding and stable technical identifiers | Accepted |
| [0023](ADR-0023-adopt-the-mit-license.md) | Adopt the MIT License | Accepted |
| [0024](ADR-0024-skill-self-provisioning.md) | Skill self-provisioning from the trusted repository | Accepted |
| [0025](ADR-0025-coverage-aware-artifact-inspection.md) | Coverage-aware artifact inspection with a no-follow boundary | Accepted |
| [0026](ADR-0026-target-coverage-gaps-and-unknown-target-policy.md) | Target coverage gaps and unknown-target policy | Accepted |
| [0027](ADR-0027-signtool-trust-model.md) | SignTool trust model for Authenticode verification | Accepted |
| [0027a](ADR-0027-amendment-1-ace-inheritance-semantics.md) | ACE inheritance and CREATOR OWNER semantics (amends 0027) | Accepted |

## Conventions

- Filename: `ADR-NNNN-short-title.md`.
- Status values: `Proposed`, `Accepted`, `Superseded`, `Deprecated`.
- A superseding ADR links to the one it replaces; the old record remains.
- ADRs record **decisions**, not implementation tutorials.
- If a document and an ADR conflict, the ADR wins until the document is corrected.
