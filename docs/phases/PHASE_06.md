# Phase 6 — Reporting & CI/CD Integration

- **Status:** ✅ Complete (2026-12-05)
- **Canonical scope:** [PHASE_ROADMAP](../PHASE_ROADMAP.md#phase-6--reporting--cicd-integration)
- **Depends on:** Phase 5 (complete)
- **Rules added:** none. Phase 6 changes reporting, configuration, and CI policy
  application; it does not add or renumber diagnostic rules.
- **ADR:** [ADR-0018](../adr/ADR-0018-reporting-configuration-and-ci-boundaries.md)

> `docs/phases/PHASE_06.md` did not exist. This specification is derived from the
> authoritative roadmap, [REPORT_SCHEMA](../REPORT_SCHEMA.md),
> [ARCHITECTURE](../ARCHITECTURE.md#9-reporting-architecture),
> [DIAGNOSTIC_RULES](../DIAGNOSTIC_RULES.md#8-readiness-calculation), and
> [ADR-0008](../adr/ADR-0008-ci-exit-codes-and-policy.md). The roadmap remains the
> source of truth for scope and acceptance.

## Objectives

Make the product usable in automation and present findings professionally without
weakening static-only inspection, redaction, or coverage-aware readiness.

## Required features

1. **JSON report writer.** Serialize the evaluated `DoctorReport` with schema `1.0`.
2. **Markdown release checklist.** Human-readable checklist rendered from the same model.
3. **HTML executive report.** Self-contained, no external assets, all project-derived text
   escaped, no scripts.
4. **Artifact manifest integration.** When an artifact is supplied and output is enabled,
   write `artifact-manifest.json` and populate `report.artifacts`.
5. **`release-doctor.toml` configuration.** Policy (`fail-on`, `required-checks`,
   `allow-incomplete`), scan excludes, and bounded-scan limits.
6. **CI integration.** `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`,
   `--output`, `--format`, `--force`, `--config`; policy evaluation and exit codes
   `0|1|2|3`.
7. **Determinism and redaction across every format.**
8. **Documentation.** `docs/CI.md`, updated `REPORT_SCHEMA.md`, and an optional GitHub
   Actions example (documentation only).

## Architecture requirements

- Reuse `DoctorReport`, `ReleasePolicy`, `CiInfo`, `ArtifactsInfo`, and
  `ArtifactManifest`; do not duplicate the finding model.
- `reporting/` imports `domain`, `io.redaction`, and the schema version. It must not
  import `engine` or `modules`.
- The CLI computes the process exit code. The engine evaluates policy and records it.
- Report writing is an explicit output action. A plain `doctor audit` remains a read-only
  terminal audit; `--output`, `--format`, or `--ci` enables file output. This preserves
  the Phase 1–5 security property that an audit does not modify the inspected project.
- Existing output files are never overwritten unless `--force` is supplied. Without it,
  the CLI exits `2` and writes nothing. No timestamped suffixes are generated.
- JSON is authoritative. Markdown and HTML are renderings of the same model and must not
  recompute findings or counts.
- `--ci` is non-interactive and writes JSON. It disables HTML generation; requesting
  `--format html` or `--format all` with `--ci` is a configuration error (`2`).
- Config precedence is **CLI > `release-doctor.toml` > defaults**. `--exclude` and
  `--required-check` replace the configured lists when supplied; `--allow-incomplete`
  can enable the option but does not disable a configured `true`.
- Redaction runs before serialization in every format. HTML escaping is applied to every
  dynamic value. No external stylesheets, scripts, images, or fonts are referenced.

## Acceptance criteria

- All three formats agree on findings, finding IDs, and counts.
- Every generated JSON report validates against `schemas/report.schema.json`.
- The artifact manifest validates against `schemas/artifact-manifest.schema.json`.
- CI exit-code matrix passes, including incomplete audits failing by default and
  `--allow-incomplete` being explicit.
- HTML contains no unescaped project content and no external resources.
- Config precedence is documented and tested.
- No raw secret appears in JSON, Markdown, HTML, stdout, or stderr.
- Existing Phase 0–5 behavior remains intact; the full test suite, Ruff, Ruff format, and
  Mypy pass.

## Explicit exclusions

- Runtime launch or smoke testing (Phase 7 / V1.1).
- Signing, timestamping, installer compilation.
- `SKILL.md` (Phase 8).
- Network calls, telemetry, hosted dashboards, cloud upload.
- New diagnostic rules or rule-ID changes.
- Windows/macOS execution in this environment.

## Resolved ambiguities

| Question | Decision |
|---|---|
| Does a plain audit write files? | No. Writing is enabled by `--output`, `--format`, or `--ci`. |
| Default output directory when writing | `<project>/release-doctor-output/`, overridable with `--output`. |
| Existing output files | Exit `2` unless `--force`; no timestamped suffix. |
| `--ci` and HTML | `--ci` writes JSON and disables HTML. `--format html`/`all` with `--ci` exits `2`. |
| `--ci` and Markdown | `--ci --format markdown` writes JSON and Markdown. |
| Policy outside CI | Policy is always evaluated; a policy failure exits `1` regardless of `--ci`. |
| Config discovery | `release-doctor.toml` at the project root; `--config` selects another file. |
| Unknown config keys | Rejected with exit `2` to catch typos. |

## Implementation

- `reporting/json_report.py`: authoritative JSON writer; recursive redaction; deterministic
  indentation and UTF-8 output.
- `reporting/markdown_report.py`: release checklist with result, summary, findings,
  coverage, checks, artifact, and policy sections. Raw `<`/`>` are escaped.
- `reporting/html_report.py`: self-contained HTML with inline CSS, a restrictive
  Content-Security-Policy, escaped dynamic values, and no external resources.
- `reporting/output.py`: fixed filenames, format selection, atomic per-file writes, and an
  overwrite guard.
- `reporting/sanitize.py`: recursive redaction for serialized documents.
- `cli/config.py`: strict `release-doctor.toml` parsing for `[policy]`, `[scan]`, and
  `[scan.limits]`.
- `cli/audit.py`: artifact-manifest integration, report artifacts population, command-path
  sanitization, policy exit codes, and output selection.
- `engine/runner.py`: policy parameters (`fail_on`, `required_checks`, `allow_incomplete`,
  profile) passed through the engine.
- `cli/context.py` and `cli/inspect.py`: configured limits and excludes.
- `cli/app.py`: new audit/inspect flags.
- Tests: `tests/unit/test_config.py`,
  `tests/unit/reporting/test_report_writers.py`,
  `tests/integration/test_phase6_reporting.py`, plus updated Phase 0–5 tests for policy
  exit codes and the new CLI output.
- Docs: `docs/CI.md`, `REPORT_SCHEMA.md`, `ARCHITECTURE.md`, `DIAGNOSTIC_RULES.md`,
  `SECURITY_MODEL.md`, `TEST_STRATEGY.md`, status notes, and ADR-0018.

## Verification evidence

```text
.venv/bin/python -m pytest -q
511 passed in 2.43s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
179 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `missing_literal_resource --output ... --format all`: JSON/Markdown/HTML written;
  `RES-001` HIGH, `PROJ-008` HIGH, `RES-002` MEDIUM; `REVIEW_REQUIRED`; policy FAIL;
  exit `1`.
- `unsigned_windows_artifact --artifact ... --output ... --format json`: `SEC-006` HIGH;
  `artifact-manifest.json` written; report `artifacts` populated; exit `1`.
- `healthy_resources --ci`: JSON only; incomplete coverage; policy FAIL; exit `1`.
- `missing_literal_resource --allow-incomplete --fail-on critical --ci`: policy PASS;
  exit `0`; readiness still `REVIEW_REQUIRED`.
- `secret_leak --output ... --format all`: raw token and password absent from all three
  formats; `BLOCKED`; exit `1`.

## Known limitations

- Output is opt-in; users must pass `--output`, `--format`, or `--ci`.
- Existing files require `--force`; no timestamped suffix is generated.
- `--ci` cannot generate HTML.
- `--allow-incomplete` cannot be disabled from the CLI when the config enables it.
- HTML is an executive rendering, not a hosted dashboard; it has no interactivity.
- Markdown is a checklist, not a full evidence archive; the JSON report is authoritative.
- Windows signature verification still requires a Windows host with SignTool.
