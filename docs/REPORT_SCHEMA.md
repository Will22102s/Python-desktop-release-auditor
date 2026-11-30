# Report Schema — Python Desktop Release Doctor

- **Status:** Phase 0 baseline (authoritative for wire format)
- **Schema version:** `1.0`
- **Date:** 2026-11-30
- **Machine contract:** [`schemas/report.schema.json`](../schemas/report.schema.json)
- **Example:** [`docs/examples/report.example.json`](examples/report.example.json)
- **Related:** [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY_MODEL.md](SECURITY_MODEL.md)

> This document explains the JSON report contract. The JSON Schema file is authoritative for validation; this document is authoritative for field meaning and versioning policy.
> The example report is validated against the schema in Phase 0 verification and must remain valid.

---

## 1. Design goals

- **Machine-first.** CI systems must evaluate results without parsing HTML or prose.
- **Coverage-explicit.** Consumers must be able to tell what ran, what was skipped, and why.
- **Deterministic.** Equivalent inputs produce equivalent findings and ordering.
- **Redaction-safe.** Evidence never contains raw secrets.
- **Evolvable.** Additive changes do not break consumers; breaking changes require a major version.

### Important distinction
The report contains both:
- `checks[]` — what the engine attempted and what happened (coverage);
- `findings[]` — problems or observations with severity/confidence.

A passing check has no finding. A failed check has at least one finding. A skipped check is a coverage gap, not a pass.

---

## 2. Top-level document

```json
{
  "schema_version": "1.0",
  "tool": {},
  "audit": {},
  "project": {},
  "host": {},
  "target": {},
  "completeness": {},
  "readiness": {},
  "summary": {},
  "checks": [],
  "findings": [],
  "policy": {},
  "ci": {},
  "artifacts": {}
}
```

| Field | Required | Type | Meaning |
|---|---|---|---|
| `schema_version` | Yes | string `MAJOR.MINOR` | Report contract version |
| `tool` | Yes | object | Tool and rule-catalog identity |
| `audit` | Yes | object | Run identity, mode, timestamps, engine status |
| `project` | Yes | object | Project root, name, fingerprint |
| `host` | Yes | object | Host OS/arch/Python and capabilities |
| `target` | Yes | object | Target OS/arch and how it was determined |
| `completeness` | Yes | object | Required/completed modules, skips, errors |
| `readiness` | Yes | object | Four-state readiness and reasons |
| `summary` | Yes | object | Counts for quick consumption |
| `checks` | Yes | array | One entry per evaluated/attempted rule |
| `findings` | Yes | array | Problems and observations |
| `policy` | Yes | object | CI release-policy evaluation |
| `ci` | Yes | object | CI mode and process exit code |
| `artifacts` | No | object/null | Release artifact summary and manifest path |

### Determinism caveat
`audit.audit_id`, `audit.started_at`, `audit.completed_at`, `audit.duration_ms`, `audit.command`, check durations, and output paths vary between runs. Determinism tests compare a canonical projection that excludes these fields. Findings, checks, readiness, and policy must not vary.

---

## 3. `tool`

```json
{
  "name": "python-desktop-release-doctor",
  "version": "0.1.0",
  "rule_catalog_version": "2026.11.0"
}
```

- `name` is constant.
- `version` is the tool package version (semver).
- `rule_catalog_version` identifies the exact rule metadata set. Two reports with different catalog versions are not directly comparable.

---

## 4. `audit`

```json
{
  "audit_id": "1f5c1d9e-6f1a-4a0e-9b6b-2f7b6b0a9c11",
  "mode": "STATIC",
  "started_at": "2026-11-30T10:15:02Z",
  "completed_at": "2026-11-30T10:15:04Z",
  "duration_ms": 2140,
  "command": "doctor audit . --artifact dist/AcmeNotes --target windows-x64 --ci --fail-on high",
  "engine_status": "COMPLETE"
}
```

| Field | Values | Meaning |
|---|---|---|
| `mode` | `STATIC`, `SMOKE_TEST` | Static audit or approved runtime test |
| `engine_status` | `COMPLETE`, `PARTIAL`, `FAILED` | Whether all required modules finished |
| `command` | string | Invocation for reproducibility (paths may be relative) |

`engine_status` is about the engine, not the application. A `COMPLETE` engine can still produce a `BLOCKED` application.

---

## 5. `project`

```json
{
  "root": ".",
  "name": "AcmeNotes",
  "fingerprint": {
    "framework": "PySide6",
    "framework_confidence": "HIGH",
    "packager": "PyInstaller",
    "packager_mode": "ONEDIR",
    "dependency_manager": "uv",
    "build_backend": "hatchling.build",
    "python_requires": ">=3.11",
    "entry_points": ["src/acme_notes/main.py"],
    "ambiguities": []
  }
}
```

Rules:
- `root` is relative, not absolute. Absolute host paths must not appear in reports.
- `framework`, `packager`, `dependency_manager`, and `build_backend` are **separate fields** and must never be collapsed.
- `packager_mode` is `ONEFILE`, `ONEDIR`, `UNKNOWN`, or `null`.
- `ambiguities[]` entries record competing candidates and why the engine did not pick one:

```json
{
  "field": "framework",
  "candidates": ["PySide6", "PyQt6"],
  "detail": "Both import families appear in first-party source"
}
```

Ambiguity is a coverage gap for readiness (see [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#8-readiness-calculation)).

---

## 6. `host` and `target`

```json
"host": {
  "os": "windows",
  "arch": "x86_64",
  "python_version": "3.12.7",
  "capabilities": {
    "HOST_WINDOWS": true,
    "SIGNTOOL": true,
    "WINVERIFYTRUST": true,
    "PE_PARSER": true
  }
},
"target": {
  "id": "windows-x64",
  "os": "windows",
  "arch": "x86_64",
  "source": "EXPLICIT"
}
```

- `host` describes where the audit ran.
- `target` describes what the release is for.
- Never infer one from the other.
- `target.source` is `EXPLICIT`, `INFERRED`, or `UNKNOWN`.
- `host.capabilities` is an open object of boolean capability flags. Consumers must ignore unknown flags.
- A missing capability must correspond to a `SKIPPED` check, not a `PASSED` one.

---

## 7. `completeness`

```json
{
  "status": "COMPLETE",
  "required_modules": ["fingerprint", "dependencies", "resources", "framework", "artifacts", "security"],
  "completed_modules": ["fingerprint", "dependencies", "resources", "framework", "artifacts", "security"],
  "skipped_checks": [],
  "errors": []
}
```

| Field | Meaning |
|---|---|
| `status` | `COMPLETE`, `PARTIAL`, `FAILED` |
| `required_modules` | Modules required for this audit mode and inputs |
| `completed_modules` | Modules that returned without `ERROR` |
| `skipped_checks[]` | Every skipped check with `check_id`, `reason`, `detail` |
| `errors[]` | Operational errors with optional `module_id`, `code`, `message` |

`COMPLETE` requires all required modules to finish and all required checks to be `PASSED`, `FAILED`, `WARNING`, or `NOT_APPLICABLE`. Any `SKIPPED` required check or `ERROR` makes the audit `PARTIAL`.

Skip reasons are a closed vocabulary (see [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#3-diagnostic-status)).

---

## 8. Finding object

```json
{
  "finding_id": "F-0001",
  "rule_id": "QT-001",
  "module_id": "framework",
  "category": "framework",
  "severity": "HIGH",
  "confidence": "HIGH",
  "status": "FAILED",
  "title": "Required Qt platform plugin is missing from the artifact",
  "description": "The application imports PySide6.QtWidgets, but the Windows platform plugin was not found.",
  "file": "dist/AcmeNotes/_internal/PySide6/plugins/platforms/qwindows.dll",
  "location": { "line": null, "column": null },
  "evidence": [
    {
      "kind": "FILE_MISSING",
      "summary": "No file matching qwindows.dll exists under the artifact plugin directory",
      "redacted": false,
      "excerpt": null
    }
  ],
  "impact": "The packaged application will fail to create a Qt window.",
  "recommendation": "Rebuild with the PySide6 hooks enabled or add the plugin explicitly.",
  "references": ["https://doc.qt.io/qtforpython-6/deployment/deployment-pyinstaller.html"],
  "fingerprint": "sha256:a090eef42c7609eb731aad83464748d421a0103a3db086b845a945f93ae54015"
}
```

### Required fields

| Field | Type | Rules |
|---|---|---|
| `finding_id` | `F-####` | Stable within one audit; assigned after deterministic sort |
| `rule_id` | `<PREFIX>-###` | Must exist in the rule catalog |
| `module_id` | string | Module that produced the finding |
| `category` | enum | `project`, `dependencies`, `resources`, `framework`, `artifact`, `installer`, `security`, `distribution`, `engine`, `runtime` |
| `severity` | enum | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`, `INFO` |
| `confidence` | enum | `HIGH`, `MEDIUM`, `LOW` |
| `status` | enum | `FAILED`, `WARNING`, `ERROR`, `INFO` (finding-only observation) |
| `title` | string | Short, stable wording |
| `description` | string | What was observed, no secret values |
| `file` | string/null | Path relative to project or artifact root |
| `location` | object/null | `line`/`column`, both nullable |
| `evidence` | array | At least one entry |
| `impact` | string | Why it matters |
| `recommendation` | string | Actionable fix, not a code patch |
| `references` | array<uri> | Official documentation only |
| `fingerprint` | `sha256:<64 hex>` | Stable identity for deduplication and diffs |

### Finding status vs check status
Checks use the full six-value status set. Findings use:
- `FAILED` — evidence of a violation;
- `WARNING` — concern or heuristic, not a confirmed defect;
- `ERROR` — operational failure represented as a finding (for consumers that only read findings);
- `INFO` — informational observation.

`INFO` findings never affect readiness or policy. `PASSED`, `SKIPPED`, and `NOT_APPLICABLE` are check-only states and must not appear as finding statuses.

### Evidence object

```json
{
  "kind": "FILE_MISSING",
  "summary": "No file matching qwindows.dll exists",
  "redacted": false,
  "excerpt": null
}
```

- `kind` is a short machine-readable label (open vocabulary).
- `summary` is human-readable and redacted.
- `redacted=true` means raw content was withheld.
- `excerpt` is optional, short, redacted. Never include credentials, private keys, or full file contents.

---

## 9. `checks[]`

```json
{
  "check_id": "QT-001",
  "module_id": "framework",
  "status": "FAILED",
  "severity": "HIGH",
  "confidence": "HIGH",
  "title": "Required Qt platform plugin is missing from the artifact",
  "finding_ids": ["F-0001"],
  "skip_reason": null,
  "detail": "PySide6 imports require the Windows platform plugin",
  "duration_ms": 41
}
```

- One entry per rule evaluation attempt.
- `status` uses `PASSED`, `FAILED`, `WARNING`, `SKIPPED`, `ERROR`, `NOT_APPLICABLE`.
- `severity`/`confidence` may be `null` for passing or non-applicable checks.
- `skip_reason` is required when `status=SKIPPED` in practice (the schema allows null for other statuses).
- `detail` is short, redacted, and must not contain secrets.
- `finding_ids` links to findings. A `FAILED`/`WARNING` check must have at least one finding in practice.

---

## 10. `readiness`

```json
{
  "status": "REVIEW_REQUIRED",
  "reasons": ["2 findings at HIGH severity require human review"],
  "blocking_finding_ids": [],
  "coverage_gaps": []
}
```

- `status` is one of `BLOCKED`, `REVIEW_REQUIRED`, `PASS_WITH_WARNINGS`, `READY_FOR_MANUAL_VALIDATION`.
- `blocking_finding_ids` lists confirmed `CRITICAL`+`HIGH` confidence failures.
- `coverage_gaps` lists skipped required checks, errored modules, ambiguity, or insufficient inputs.
- `reasons` are human-readable and deterministic.
- Readiness algorithm is normative in [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md#8-readiness-calculation).

**Never** add a `PASS` readiness state. A successful static audit does not prove runtime compatibility.

---

## 11. `summary`

```json
{
  "findings_total": 3,
  "checks_total": 9,
  "severity_counts": {"CRITICAL": 0, "HIGH": 2, "MEDIUM": 1, "LOW": 0, "INFO": 0},
  "status_counts": {"PASSED": 4, "FAILED": 2, "WARNING": 1, "SKIPPED": 0, "ERROR": 0, "NOT_APPLICABLE": 2}
}
```

- All count keys are always present, including zeros.
- `severity_counts` counts findings, not checks.
- `status_counts` counts checks, not findings.
- Counts must equal the contents of `findings[]` and `checks[]` (validated by tests).

---

## 12. `policy` and `ci`

```json
"policy": {
  "profile": "default",
  "fail_on": "HIGH",
  "required_checks": [],
  "allow_incomplete": false,
  "result": "FAIL",
  "blocking_finding_ids": ["F-0001", "F-0002"],
  "reasons": ["2 findings at or above the configured fail-on severity (HIGH)"]
},
"ci": {
  "enabled": true,
  "exit_code": 1
}
```

- `policy.result` is `PASS` or `FAIL`, independent of `readiness.status`.
- `fail_on` is the configured minimum blocking severity.
- `required_checks` are rule IDs that must not fail/skip/error.
- `allow_incomplete` defaults to `false`.
- `ci.exit_code` is the actual process exit code: `0` pass, `1` policy fail, `2` input/config error, `3` engine failure.
- A report is not written for exit code `2` unless the error occurs after validation; a report may be partial for `3` only with `--write-partial`.

---

## 13. `artifacts` (optional)

```json
{
  "release_root": "dist/AcmeNotes",
  "manifest_path": "release-doctor-output/artifact-manifest.json",
  "file_count": 184,
  "total_bytes": 48234496
}
```

The artifact manifest is a separate file with per-file path, size, and SHA-256. The report includes only the summary. Manifest format is defined in Phase 4; it is not part of schema `1.0` until then.

---

## 14. Versioning strategy

- `schema_version` is `MAJOR.MINOR`.
- **MAJOR**: removing/renaming a required field, changing an enum value's meaning, changing readiness semantics, or making a previously optional field required.
- **MINOR**: adding optional fields, adding new enum values in open vocabularies, adding new rule IDs, adding new check statuses (avoid).
- Consumers must ignore unknown fields.
- Producers must not remove fields within a major version.
- The JSON Schema `$id` is stable; schema files for historical versions are retained when a MAJOR bump occurs.
- `tool.version` and `rule_catalog_version` change independently of `schema_version`.

### Compatibility rules
- A consumer that understands `1.x` must be able to read any `1.y` report (`y >= x`) without crashing.
- A producer must not emit `2.0` fields under `1.x`.
- Unknown enum values are **not** forward-compatible unless documented as open vocabulary. Severity/status/readiness enums are closed.

---

## 15. Validation requirements

Phases 1–2 validate `DoctorReport.as_dict()` for an evaluated test report; they do not write
files. Phase 6 report writers and later phases must:

1. Validate every generated report against `schemas/report.schema.json`.
2. Validate the checked-in example in CI.
3. Assert `summary` counts equal array contents.
4. Assert every `finding.rule_id` exists in the catalog.
5. Assert every `check.finding_ids` resolves to a finding.
6. Assert no absolute paths appear.
7. Assert no unredacted secret values appear (security test).
8. Assert deterministic projection equality across two runs.
9. Assert `ci.exit_code` matches the process exit code.
10. Assert `readiness` is never `READY_FOR_MANUAL_VALIDATION` when `completeness.status != COMPLETE`.

Validation command:

```bash
.venv/bin/python -m pytest tests/schema -q
```

---

## 16. Example documents

- Full example: [`docs/examples/report.example.json`](examples/report.example.json)
- Schema: [`schemas/report.schema.json`](../schemas/report.schema.json)

The example is illustrative: it describes a PySide6 PyInstaller project with a missing Qt platform plugin and an unsigned executable. It is not a claim about a real application.
