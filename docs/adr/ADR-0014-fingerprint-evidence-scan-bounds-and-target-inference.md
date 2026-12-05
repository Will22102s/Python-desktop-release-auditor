# ADR-0014 — Fingerprint Evidence, Scan Bounds, and Target Inference

- **Status:** Accepted
- **Date:** 2026-11-30
- **Deciders:** Lead Engineer
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md), [ADR-0013](ADR-0013-fingerprint-profile-handoff.md)

## Context

Phase 2 must explain every meaningful detection, bound project scanning, and distinguish
the host from the release target. The Phase 1 profile carried only a few selected values
and no scan metadata. That made it impossible to tell whether a value was declared,
inferred, or merely conventional, and a scan-limit failure could abort the module instead
of reporting incomplete coverage.

The master prompt requires:

- evidence for each detection (source, detail, confidence);
- honest ambiguity and alternative candidates;
- bounded traversal with explicit incompleteness;
- target inference only from project evidence, never from the host;
- a profile extension that remains backward-compatible with the Phase 1 report model.

## Decision

### 1. Detection evidence is a first-class profile value

Add `Detection`, `DetectionEvidence`, `EntryPointCandidate`, and `ScanMetadata` to the
domain models. `ProjectProfile` gains optional fields:

- `version`, `python_version`;
- `frameworks`, `entry_point_candidates`, `detections`;
- `conflicts`, `scan`, `target`;
- confidence fields for packager, dependency manager, and build backend.

Every `Detection` must contain at least one evidence entry. Evidence records a relative
source path (or a stable label such as `project classifiers`) and a human-readable detail.
Detections are sorted by `(kind, value)`; evidence is sorted by source, line, and detail.

The new profile fields are optional in the JSON schema. The Phase 1 required contract is
unchanged, so existing consumers keep working. Report writers do not exist yet; Phase 6
may freeze a new minor schema version when writers are introduced.

### 2. Framework ambiguity keeps all candidates

A single framework produces `framework`, `framework_confidence`, and a one-item
`frameworks` tuple. Multiple frameworks produce `framework=None`,
`framework_confidence=None`, the full `frameworks` tuple, one `Detection` per candidate,
and a `framework` ambiguity. The primary framework is never guessed.

### 3. Entry points are ranked candidates, not verdicts

Declared `console_scripts`/`gui_scripts`/Poetry scripts are `HIGH`. A main guard that
calls an application function is `MEDIUM`. A conventional filename alone is `LOW`.
Candidates are sorted by confidence rank and path. `entry_points` remains the tuple of
candidate paths for backward compatibility.

### 4. Scanning is bounded and reports incompleteness

`io.safe_fs.scan_files` walks only the supplied root, never follows symlinks, skips the
shared excluded-directory set, and stops at `Limits.max_files`/`max_depth`. When a limit
is reached it returns `complete=False` with warnings instead of raising. The fingerprint
module records `files_inspected`, `files_skipped`, parse errors, and warnings in
`ScanMetadata`. A file that cannot be read or parsed is skipped and recorded; it does not
abort fingerprinting.

### 5. Target inference is conservative

An explicit `--target` always wins. When no target is supplied, the only supported
inference is a single operating-system classifier in project metadata
(`Operating System :: Microsoft :: Windows`, `Operating System :: POSIX :: Linux`, or
`Operating System :: MacOS`). The inferred target has `source=INFERRED`, OS from the
classifier, and `arch="unknown"`. Multiple OS classifiers produce a target ambiguity. No
classifier leaves the target `UNKNOWN`. The host OS/architecture is never copied into the
target.

The engine applies an inferred `ProjectProfile.target` after the fingerprint module runs,
so later modules and the report see the same target. An explicit target is never replaced.

### 6. Dependency declarations and managers stay separate

A lockfile or tool-specific configuration (`[tool.poetry]`, `[tool.uv]`, `[tool.pdm]`,
`Pipfile`) is manager evidence. A PEP 621 `[project].dependencies` declaration is a
dependency format, not proof of a specific manager; it is reported as `pip` only when no
more specific manager is present. A `requirements.txt` file is `MEDIUM` confidence
manager evidence, not a definitive statement that pip is the only workflow.

## Alternatives considered

| Alternative | Why rejected |
|---|---|
| Store only selected values in the profile | Cannot explain or audit a detection |
| Raise on scan-limit exhaustion | Turns partial coverage into a module error and hides usable evidence |
| Pick the first framework when several are imported | Confidently wrong; violates the no-false-reassurance rule |
| Infer target from the host | Conflates inspection machine with release target |
| Add a new mutable engine state object | Unnecessary; the existing profile handoff is sufficient |
| Require a schema MAJOR bump | New fields are additive and no writer exists yet |

## Consequences

**Positive**
- Every important detection is explainable in `doctor inspect --verbose` and the report.
- Scan limits degrade to `INCOMPLETE`, not a crash.
- Ambiguous projects remain ambiguous instead of receiving a false primary value.
- Target inference is evidence-based and testable.

**Negative**
- The profile and schema are larger.
- The CLI must render more sections and evidence.
- `arch="unknown"` is a valid inferred target, so target-specific modules must not assume
  an architecture when the source is `INFERRED`.

## Compliance

- `FingerprintModule` builds `Detection` objects for metadata, managers, backends,
  packagers, frameworks, entry points, and inferred targets.
- `scan_files` is the only traversal used by fingerprinting.
- `AuditEngine` applies `ProjectProfile.target` only when the current target is `UNKNOWN`.
- Tests cover evidence, ambiguity, false-positive exclusions, symlinks, invalid source,
  target inference, explicit override, and determinism.
- `docs/REPORT_SCHEMA.md` documents the additive fields.
