# ADR-0018 — Reporting, Configuration, and CI Boundaries

- **Status:** Accepted
- **Date:** 2026-12-05
- **Deciders:** Lead Architect
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md#9-reporting-architecture), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [PHASE_ROADMAP.md](../PHASE_ROADMAP.md#phase-6--reporting--cicd-integration), [ADR-0008](ADR-0008-ci-exit-codes-and-policy.md)

## Context

Phase 6 must add JSON, Markdown, and HTML output, artifact-manifest integration, a
`release-doctor.toml` configuration, and CI policy application. Several earlier documents
left implementation choices open:

- The architecture says a plain audit renders reports, while a Phase 1–5 security test
  requires that `doctor audit` does not modify the inspected project.
- The architecture says existing output files are overwritten only with `--force`, but
  leaves the alternative (timestamped suffix vs failure) to Phase 6.
- `--ci` disables HTML generation, but the roadmap also requires an HTML report and
  format parity.
- Configuration precedence is described only as a principle.

These are Phase 6 decisions, not contradictions in the roadmap. This ADR records the
chosen boundaries.

## Decision

### 1. Report writing is explicit

A plain `doctor audit` remains a read-only terminal audit. File output is enabled by any of:

- `--output DIR`
- `--format FORMAT`
- `--ci`

When output is enabled, the default directory is `<project>/release-doctor-output/`,
overridable with `--output`. This preserves the security property that a static audit does
not modify the inspected project, while still making reports a first-class feature.

### 2. Existing files are never silently replaced

If any selected output file (or `artifact-manifest.json`) already exists and `--force` is
not supplied, the command exits `2` before writing anything. No timestamped suffix is
generated. Deterministic fixed filenames are more useful to CI and to consumers.

### 3. JSON is authoritative; Markdown and HTML are renderings

All three writers consume the same evaluated `DoctorReport`. They must not recompute
findings, counts, readiness, or policy. `--format` selects the formats to write:

- default when output is enabled and `--ci` is absent: `all` (JSON, Markdown, HTML);
- default in `--ci` mode: `json`;
- `--ci` disables HTML. `--format html` or `--format all` with `--ci` exits `2`;
- `--ci --format markdown` writes JSON and Markdown because CI always produces the
  machine-readable report.

### 4. Policy is always evaluated

`--fail-on`, `--required-check`, and `--allow-incomplete` apply to every audit. A policy
failure exits `1` whether or not `--ci` is present. `--ci` changes interaction and output
behavior, not policy semantics. Exit code `2` is reserved for input/configuration errors
and `3` for engine failures.

### 5. Configuration precedence

`release-doctor.toml` is auto-discovered at the project root. `--config PATH` selects a
different file. Precedence is:

1. explicit CLI flags;
2. `release-doctor.toml`;
3. built-in defaults.

`--exclude` and `--required-check` replace the configured lists when supplied.
`--allow-incomplete` can enable the option; it cannot disable a configured `true`.
Unknown sections or keys are rejected with exit `2`.

### 6. Redaction and escaping cross every format

Every writer applies `PatternRedactor` to dynamic text before serialization. The HTML
writer escapes every dynamic value with `html.escape(..., quote=True)`, uses inline CSS
only, includes a restrictive Content-Security-Policy meta tag, and never references
external scripts, stylesheets, images, fonts, or URLs as loaded resources.

### 7. Artifact manifest integration

When `--artifact` is supplied and output is enabled, the audit writes
`artifact-manifest.json` and populates `report.artifacts` with the relative release root,
relative manifest path, file count, and total bytes. The manifest remains deterministic
and contains no timestamps.

## Consequences

**Positive**

- The default audit remains read-only and matches the existing security tests.
- CI gets stable filenames and a clear overwrite policy.
- JSON remains the single machine contract; human formats cannot drift.
- HTML is safe to open offline and cannot load remote content.
- Config typos fail loudly instead of silently changing policy.

**Negative**

- Users who want a report must pass `--output` or `--ci`.
- Re-running into the same directory requires `--force`.
- `--ci` intentionally cannot produce HTML; a separate non-CI invocation is required.
- `--allow-incomplete` cannot be overridden to strict mode from the CLI when the config
  enables it.

## Compliance

- Tests cover output opt-in, overwrite refusal, `--force`, CI format restrictions, config
  precedence, schema validation, format parity, HTML escaping, and redaction.
- The CLI is the only layer that computes the process exit code.
- No new diagnostic rules are introduced; the rule catalog version is unchanged.
