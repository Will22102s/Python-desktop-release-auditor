# CI and Automation Guide

- **Status:** Phase 8 implemented
- **Related:** [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [ARCHITECTURE.md](ARCHITECTURE.md#10-cicd-integration-architecture), [ADR-0008](adr/ADR-0008-ci-exit-codes-and-policy.md), [ADR-0018](adr/ADR-0018-reporting-configuration-and-ci-boundaries.md)

Python Desktop Release Auditor is designed to be a CI gate. It is local, deterministic,
static-only, and has no network or telemetry behavior.

## Basic command

```bash
doctor audit . \
  --artifact dist/MyApp \
  --target windows-x64 \
  --ci \
  --fail-on high
```

`--ci` is non-interactive and writes the authoritative JSON report to
`release-doctor-output/release-doctor-report.json` (or `--output DIR`). A relative
`--output` path is resolved against the audited project root, not the current working
directory. HTML generation is disabled in CI mode. `--ci --format markdown` also writes
`release-checklist.md`.

A plain `doctor audit` remains read-only and prints a terminal summary. File output is
enabled by `--output`, `--format`, or `--ci`.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Audit completed and the configured release policy passed |
| `1` | Audit completed and the release policy failed |
| `2` | Invalid input, arguments, or configuration |
| `3` | Internal diagnostic execution failure |

Incomplete audits fail by default because a skipped check is not a pass. Use
`--allow-incomplete` only when a best-effort result is acceptable; the report still says
the audit is incomplete and readiness cannot become `READY_FOR_MANUAL_VALIDATION`.

A target-less or non-Windows audit is incomplete by design
([ADR-0026](adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md)): it exits `1`
by default even when no source finding fails. Pass `--target windows-x64` for a Windows
release gate; use `--allow-incomplete` only for source-level evidence.

## Policy

```bash
doctor audit . --ci --fail-on high --required-check SEC-006
```

- `--fail-on` sets the minimum finding severity that blocks a release. Default: `high`.
- `--required-check` (repeatable) marks rule IDs that must not fail, skip, or error.
- `--allow-incomplete` lets an incomplete audit pass the policy when no blocking finding
  exists. It never changes readiness or completeness.
- Readiness and policy are independent. A lenient policy can pass while readiness remains
  `REVIEW_REQUIRED`.

## Configuration

Create `release-doctor.toml` at the project root (or pass `--config PATH`):

```toml
[policy]
fail-on = "high"
required-checks = ["SEC-006", "ART-001"]
allow-incomplete = false

[scan]
exclude = ["generated", "vendor"]

[scan.limits]
max-files = 50000
max-depth = 32
max-file-size-bytes = 5242880
max-total-bytes = 536870912
audit-timeout-seconds = 300
```

Precedence is **CLI > `release-doctor.toml` > defaults**. `--exclude` and
`--required-check` replace the configured lists when supplied. `--allow-incomplete` can
enable the option but cannot disable a configured `true`. Unknown keys are rejected with
exit `2`.

## Output files

| File | Purpose |
|---|---|
| `release-doctor-report.json` | Authoritative machine contract, schema `1.0` |
| `release-checklist.md` | Human release checklist |
| `release-doctor-report.html` | Self-contained executive report (non-CI) |
| `artifact-manifest.json` | Sorted SHA-256 manifest when `--artifact` is supplied and output is enabled |

Writing is atomic per file. Existing files are not replaced unless `--force` is supplied;
without it the command exits `2` before writing anything. CI workspaces are usually fresh,
but use `--force` when rerunning in place.

## Repository workflows

The repository ships its own workflows:

- `.github/workflows/ci.yml` — Linux + Windows, Python 3.11–3.13, lint, format, type
  checking, tests, security invariants, CLI/audit smoke tests, and a clean-install package
  job. The package job builds the curated sdist/wheel with the `release` extra.
- `.github/workflows/release.yml` — a quality gate (full tests, security tests, static
  security invariants, lint, format, and type checking) runs before the tag-triggered
  sdist/wheel build, `twine check`, Linux/Windows wheel verification, and GitHub release
  publication. Publishing requires the quality, build, and verify jobs to pass.

Every third-party action is pinned to a full 40-character commit SHA with a reviewed
version comment, and checkouts set `persist-credentials: false` (ADR-0020). Update a pin
deliberately and rerun CI; do not use a floating major tag in the release workflow. The
packaging tests fail when a pin or its version comment is missing.

The example below is a minimal consumer workflow for a project that depends on the tool.
It uses major tags for readability; pin the actions to commit SHAs in your own release
pipeline.

## GitHub Actions example (consumer)

```yaml
name: release-doctor

on:
  workflow_dispatch:
  push:
    tags: ["v*"]

jobs:
  audit:
    runs-on: windows-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: python -m pip install .
      - run: doctor audit . --artifact dist/MyApp --target windows-x64 --ci --fail-on high
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: release-doctor-report
          path: release-doctor-output/
```

Use a Windows runner when Authenticode verification is required. On Linux/macOS, signature
checks are `SKIPPED` with `CAPABILITY_UNAVAILABLE`; the incomplete audit fails the default
policy unless `--allow-incomplete` is supplied or the policy is adjusted explicitly.

## Security notes

- The audit never launches executables, installers, or target code.
- Secrets are redacted before JSON, Markdown, and HTML serialization.
- The HTML report uses inline CSS only, escapes every dynamic value, and includes a
  restrictive Content-Security-Policy. It references no external scripts, stylesheets,
  images, or fonts.
- Reports contain relative paths, not absolute host paths.
- No network calls, telemetry, hosted dashboards, or cloud upload are performed.
