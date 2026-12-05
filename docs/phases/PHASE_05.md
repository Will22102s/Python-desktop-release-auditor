# Phase 5 — Build Artifact & Release Validation

> **Scope note (2026-12-04):** This proposal conflicts with the canonical
> [PHASE_ROADMAP](../PHASE_ROADMAP.md), which defines Phase 5 as **Security & Distribution
> Inspector** (`SEC-*`, `INST-*`), and with the already-implemented Phase 4 `ART-*` rules.
> Phase 5 was implemented from the roadmap; see
> [PHASE-5-SECURITY-INSTALLER](PHASE-5-SECURITY-INSTALLER.md). This file is retained as an
> unimplemented proposal, not a completion record.

## 1. Objective

Implement static validation of Python desktop application build artifacts.

Previous phases inspect the project source, dependencies, resource references, and framework-specific deployment requirements.

Phase 5 moves the analysis to the generated build output.

Its purpose is to identify problems that could prevent a packaged application from running or being distributed successfully.

The diagnostic engine must answer:

- Were the expected build artifacts generated?
- Does the output contain the expected application files?
- Are required resources present?
- Are executable files structurally valid?
- Does the binary architecture appear compatible with the intended platform?
- Are there detectable inconsistencies between the project configuration and generated output?
- Are there obvious missing components that could prevent distribution?

The system must prioritize reliable findings over aggressive detection.

## 2. Repository Inspection

Before implementation:

- Read `AGENTS.md`.
- Read the existing architecture, security model, diagnostic rules, and testing strategy.
- Review the Phase 0–4 implementations.
- Inspect the existing diagnostic models and execution engine.
- Review the project roadmap.
- Inspect Git status.
- Query Graphify to understand affected modules.

Do not assume earlier phases are complete without repository evidence.

If the existing roadmap defines a different Phase 5 scope, report the discrepancy before implementation.

Preserve existing architecture and functionality.

## 3. Scope

### 3.1 Artifact Discovery

Identify build output directories and artifacts within the configured project boundary.

Support common output locations when applicable:

- `dist/`
- `build/`
- `release/`
- Project-configured output directories.

Identify:

- Executables.
- Application bundles.
- Packaged application directories.
- Shared libraries.
- Bundled resources.
- Relevant metadata files.

Do not assume every project uses the same output structure.

Allow the user or existing configuration to specify an artifact directory.

Do not search arbitrary locations outside the configured scan boundaries.

### 3.2 Artifact Structure Validation

Inspect the generated output structure.

Identify:

- Empty or unexpectedly incomplete output directories.
- Missing expected application files.
- Missing resources identified by earlier diagnostic phases.
- Unexpectedly absent executable files.
- Broken symbolic links.
- Unexpected file types.
- Potentially inconsistent one-file and one-folder packaging structures.

Compare source-project expectations against actual build output where reliable evidence exists.

Do not assume an artifact is incomplete merely because it differs from a conventional packaging layout.

### 3.3 Executable Format Inspection

Statically identify supported executable formats.

Initial targets:

- Windows PE.
- Linux ELF.
- macOS Mach-O.

Where possible, extract:

- Binary format.
- Machine architecture.
- Platform indicators.
- Executable metadata.
- Relevant header information.

Handle malformed, truncated, unsupported, or unknown files gracefully.

Do not execute inspected binaries.

### 3.4 Architecture Compatibility

Identify potential incompatibilities between:

- Target platform.
- Target architecture.
- Executable architecture.
- Bundled native-library architectures.

Support common architecture identifiers where the format provides sufficient evidence.

Examples include:

- x86.
- x86_64 / AMD64.
- ARM64 / AArch64.
- ARM variants.

Do not claim compatibility based solely on a filename.

When the intended target platform or architecture is unknown, report the limitation rather than guessing.

### 3.5 Shared Library Inspection

Where supported, inspect statically declared native-library dependencies.

Relevant formats include:

- PE import information.
- ELF dynamic dependency metadata.
- Mach-O load commands.

Identify:

- Referenced shared libraries.
- Potentially absent bundled libraries.
- Architecture mismatches.
- Unresolved dependencies.
- Unsupported dependency metadata.

Do not use commands such as `ldd` that may invoke executable or loader behavior.

Do not load or execute inspected binaries.

Do not claim a library is missing from the target operating system when its availability cannot be established.

Distinguish between:
- Missing from the application bundle.
- Potentially provided by the operating system.
- Unresolved.
- Unsupported for static analysis.

### 3.6 Bundled Resource Verification

Reuse Phase 3 resource findings and Phase 4 framework-specific resource requirements.

Check whether statically identified required resources are present in the generated artifact.

Examples:

- Images.
- UI files.
- Configuration files.
- Templates.
- Fonts.
- Framework plugins.
- Application data files.

Account for differences between source paths and packaged paths.

Do not assume source and packaged directory structures must be identical.

If resource mapping cannot be established, report the check as inconclusive.

### 3.7 Packaging Consistency

Where sufficient evidence exists, compare:

- Project packaging configuration.
- Phase 2 packaging detection.
- Phase 3 resource and dependency findings.
- Phase 4 framework deployment findings.
- Actual generated artifact contents.

Identify potential inconsistencies.

Do not treat source configuration as proof that a generated artifact contains a particular file.

Artifact inspection must use evidence from the artifact itself.

## 4. Diagnostic Architecture

Implement Phase 5 using the existing diagnostic engine.

Suggested logical components:

```text
artifacts/
├── inspector.py
├── discovery.py
├── structure_analyzer.py
├── executable_analyzer.py
├── architecture_analyzer.py
├── library_analyzer.py
├── resource_validator.py
└── models.py
```

Adapt this structure to the existing architecture.

Avoid unnecessary abstractions or duplicate functionality.

Each diagnostic module must:

- Use the established diagnostic interface.
- Produce standardized diagnostic results.
- Include evidence.
- Report skipped and unsupported checks accurately.
- Handle operational errors consistently.
- Produce deterministic output.

## 5. Proposed Diagnostic Rules

Review the existing naming convention before implementing these rules.

| Rule ID | Description |
|---|---|
| ART-001 | No expected build artifact found |
| ART-002 | Potentially incomplete artifact structure |
| ART-003 | Unsupported or malformed executable format |
| ART-004 | Potential target architecture mismatch |
| ART-005 | Potentially missing bundled shared library |
| ART-006 | Potential shared-library architecture mismatch |
| ART-007 | Required resource not found in artifact |
| ART-008 | Broken symbolic link in artifact |
| ART-009 | Artifact configuration inconsistency |
| ART-010 | Artifact inspection incomplete |

Rules must only produce findings when supported by sufficient evidence.

Not every observation requires a warning.

Use informational results where appropriate.

## 6. Severity and Confidence

Use the existing severity and confidence models.

Severity and confidence must remain independent.

A high-impact finding with weak evidence must not be presented as a confirmed critical failure.

Distinguish:

1. Confirmed structural problem.
2. Strongly supported compatibility issue.
3. Heuristic warning.
4. Informational observation.
5. Unsupported or unresolved condition.

Every finding should include:

- Rule identifier.
- Artifact path.
- Relevant file or binary.
- Evidence.
- Explanation.
- Severity.
- Confidence.
- Recommendation.

Do not fabricate missing dependencies or compatibility failures.

## 7. Security Requirements

All inspected build artifacts are untrusted inputs.

Strictly prohibit:

- Executing application binaries.
- Launching packaged applications.
- Running installer scripts.
- Running build scripts.
- Executing target-project code.
- Installing target-project dependencies.
- Invoking build backends.
- Using unsafe binary loading.
- Running external commands that may execute inspected artifacts.

Use static file inspection only.

Apply:

- File-size limits.
- Directory-depth limits.
- Scan-count limits.
- Configured scan boundaries.
- Symlink policies.
- Safe error handling.

Malformed binaries must not crash the diagnostic engine.

Do not extract archives or recursively unpack installers unless explicitly supported by an approved future specification.

## 8. Testing Requirements

Build synthetic fixtures for each supported artifact format.

Test at least:

### Artifact discovery
- Healthy build directory.
- Missing build directory.
- Empty output directory.
- Multiple artifacts.
- Unexpected directory structure.

### Executable inspection
- Valid PE fixture.
- Valid ELF fixture.
- Valid Mach-O fixture.
- Unsupported binary format.
- Truncated binary.
- Malformed headers.

### Architecture
- Matching target architecture.
- Mismatched architecture.
- Unknown target architecture.
- Universal or multi-architecture binaries where supported.

### Shared libraries
- Present bundled library.
- Missing bundled library.
- Operating-system library reference.
- Unresolved dependency.
- Architecture mismatch.

### Resources
- Present resource.
- Missing required resource.
- Resource at an unexpected location.
- Inconclusive resource mapping.

### Security
- Oversized files.
- Symlinks.
- Broken symlinks.
- Deep directory trees.
- Permission errors.
- Binary files containing malformed metadata.

Test expected findings and expected absence of findings.

False-positive prevention is mandatory.

Never use real user applications as test fixtures.

## 9. Performance and Determinism

Respect existing scanning limits.

Ensure:

- Deterministic finding ordering.
- Bounded memory use.
- No unnecessary repeated parsing.
- No unrestricted filesystem traversal.
- Graceful handling of inaccessible files.
- Clear reporting when analysis is incomplete.

Equivalent inputs should produce equivalent results.

## 10. Integration

Integrate Phase 5 with the existing audit workflow.

Conceptually:

```text
Project Fingerprinting
        |
        v
Phase 3 Static Analysis
        |
        v
Phase 4 Framework Diagnostics
        |
        v
Artifact Discovery
        |
        v
Artifact Inspection
        |
        v
Architecture and Library Analysis
        |
        v
Resource Verification
        |
        v
Diagnostic Aggregation
```

Follow the actual project orchestration architecture.

Do not create a parallel diagnostic framework.

Support artifact-directory selection through the existing CLI design, extending it only where necessary.

Do not implement final HTML, JSON, or Markdown report generation in this phase unless the existing roadmap explicitly assigns it here.

## 11. Documentation

Update:

- `docs/ARCHITECTURE.md`
- `docs/DIAGNOSTIC_RULES.md`
- `docs/SECURITY_MODEL.md`
- `docs/TEST_STRATEGY.md`
- `docs/PHASE_ROADMAP.md`
- `docs/status/CURRENT_STATUS.md`

Document:

- Supported binary formats.
- Architecture detection capabilities.
- Shared-library analysis limitations.
- Resource verification behavior.
- Security boundaries.
- Unsupported formats.
- False-positive limitations.

Create ADRs for significant architectural decisions.

Keep Obsidian documentation synchronized.

Refresh Graphify after significant structural changes.

## 12. Out of Scope

Do not implement:

- Runtime application execution.
- Runtime smoke testing.
- Installer execution.
- Code-signing verification.
- Windows SmartScreen reputation analysis.
- Certificate acquisition or management.
- Installer generation.
- Automatic packaging or rebuilding.
- CI/CD release gating.
- GitHub Actions integration.
- GitLab CI integration.
- Final HTML report generation.
- Final JSON report generation.
- Final SKILL.md.

These belong to other phases unless the established roadmap explicitly says otherwise.

## 13. Acceptance Criteria

Phase 5 is complete only when:

- Artifact discovery works within configured boundaries.
- Supported binary formats are identified correctly.
- Architecture information is extracted where possible.
- Shared-library checks are evidence-based.
- Required bundled resources are checked.
- Malformed artifacts are handled safely.
- Unsupported formats are reported honestly.
- Results integrate with the existing diagnostic engine.
- Existing Phase 0–4 functionality remains intact.
- Tests cover positive, negative, and malformed cases.
- Security requirements are verified.
- Documentation reflects actual implementation.

Do not declare completion when critical tests fail.

## 14. Completion Report

Provide:

1. Implementation summary.
2. Supported artifact types.
3. Binary formats and architectures supported.
4. Shared-library inspection capabilities.
5. Resource verification capabilities.
6. Diagnostic rules implemented.
7. Files created and modified.
8. CLI demonstrations using synthetic artifacts.
9. Test results and failures.
10. Security verification.
11. False-positive assessment.
12. Known limitations.
13. Acceptance checklist.
14. Updated project status.
15. Phase 6 readiness assessment.

Do not fabricate output or test results.

Do not commit changes.

## Final Directive

Implement Phase 5 as a safe, deterministic, static build-artifact validation engine.

The objective is to identify release problems using evidence from the actual generated artifacts.

Never execute inspected applications or their packaging scripts.

Prioritize accuracy, safety, and transparent limitations over the number of findings.
