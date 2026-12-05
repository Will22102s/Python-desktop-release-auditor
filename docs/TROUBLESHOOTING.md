# Troubleshooting

- **Status:** Phase 8 implemented
- **Related:** [CLI.md](CLI.md), [CI.md](CI.md), [LIMITATIONS.md](LIMITATIONS.md), [SECURITY_MODEL.md](SECURITY_MODEL.md)

This page covers the failures users are most likely to hit. The tool is static and local;
most problems are invocation, configuration, or a coverage gap rather than a crash.

## `doctor: command not found`

The package is not installed in the active environment.

```bash
python -m pip install .
doctor --version
```

In an Agensi bundle without installation, use the launcher:

```bash
python scripts/doctor.py --version
python scripts/doctor.py audit ./MyApp --target windows-x64
```

If `python -m release_doctor` works but `doctor` does not, the console script is not on
`PATH`; use the module form or fix the virtual environment's `bin`/`Scripts` directory.

## Exit code `2`

Exit `2` means the command did not run a successful audit. Common causes:

| Cause | Fix |
|---|---|
| The project path does not exist or is a file | Pass an existing directory. |
| The artifact path is not a directory | Pass the release directory, not the executable. |
| The installer path is not a file | Pass the `.iss` file. |
| `--target` is malformed | Use `<os>-<arch>`, for example `windows-x64`. |
| `--config` points to a missing or invalid TOML | Fix the path or the TOML. |
| The config contains an unknown key | Remove the key; unknown keys are rejected to catch typos. |
| `--ci --format html` or `--ci --format all` | CI mode writes JSON only; run a separate non-CI invocation for HTML. |
| Report files already exist | Add `--force` or choose a different `--output`. |
| A required-check ID is unknown | Run `doctor rules list` and use a real rule ID. |

## Exit code `1` on a project that looks healthy

Exit `1` is a **policy** failure, not necessarily a defect. The default policy fails an
incomplete audit because a skipped check is not a pass.

Read the report's `completeness` and `checks` fields:

```bash
doctor audit ./MyApp --target windows-x64 --output ./report --format json
python -c "import json; d=json.load(open('report/release-doctor-report.json')); print(d['completeness']); print(d['readiness'])"
```

Common reasons for `INCOMPLETE`:

- No `--artifact` was supplied, so artifact and framework deployment checks are skipped.
- A Windows-only check (for example `ART-007` or Authenticode verification) is skipped on
  Linux or macOS.
- A scan limit was reached, or a source file could not be read.
- The project uses an unsupported packager (for example Nuitka or `flet build`).

Do not add `--allow-incomplete` just to silence the exit code. Decide explicitly whether a
best-effort audit is acceptable, and say so in the release notes. Readiness still reports
the gap.

## Exit code `3`

Exit `3` means an engine or registry failure, not a finding. The CLI prints a short error to
stderr. Re-run with the same inputs; if it repeats, capture the command, the Python version,
the tool version, and the short error. Do not include secrets or full report bodies in a
public issue.

## `ART-007` is skipped

`ART-007` checks Windows version metadata and requires a Windows host. On Linux or macOS it
is `SKIPPED` with `CAPABILITY_UNAVAILABLE`. That is a coverage gap, not a pass. Run the
audit on Windows when the check is required.

## `SEC-006` is skipped or unverified

- An absent embedded certificate table is reported as `SEC-006`.
- A present signature needs SignTool to validate. Without SignTool the check is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`; with an unrecognized localized output it becomes
  `UNVERIFIED`.
- Catalog-signed files are not detected as signed by the embedded-table check.

Run on Windows with SignTool on `PATH` when signature validity matters.

## The audit is slower than expected

The engine has bounded scans and a cooperative deadline. Large monorepos, generated source,
and vendored trees can still be expensive.

- Exclude generated or vendored directories with `--exclude` or `[scan] exclude`.
- Lower `[scan.limits]` values if the default is too high for the machine.
- Use `doctor inspect` first to confirm the project root and entry points.
- The performance harness in `scripts/benchmark_large_project.py` measures a synthetic
  project and is not a prediction for a specific codebase.

## False positives

Detection is evidence-based, not clairvoyant. Common false positives:

- **Dependency not declared** — a package is provided by the packager, a plugin, or a
  custom hook. Verify the evidence and treat `DEP-001` as a candidate.
- **Dynamic import** — `DEP-003`/`DEP-004` are warnings. Confirm whether the module is
  actually needed.
- **Framework ambiguity** — a monorepo or multi-target project may legitimately contain
  more than one framework. `PROJ-006` asks for confirmation; it does not guess.
- **Resource path** — a path may be generated at build time or supplied by a custom hook.
  `RES-007` is deliberately low confidence.

If a finding is a verified false positive, record the fixture and the rule ID in an issue.
Do not suppress the rule silently; the catalog is permanent.

## Windows path and encoding issues

- Pass paths as normal command-line arguments; the tool resolves them and does not require
  shell quoting beyond the shell's own rules.
- Report paths are relative to the project root, so the report is portable.
- The tool reads UTF-8 text and reports unreadable or malformed files as `SYS-003`, not as
  a pass.
- Symlinks outside the project root are not followed.

## The HTML report looks empty or unstyled

The HTML report is self-contained: inline CSS, no scripts, no external fonts, images, or
stylesheets. It is an executive rendering, not a hosted dashboard. If it looks empty, check
that the audit produced findings and that the JSON report contains the same counts. The JSON
report is authoritative.

## The report does not validate

Validate against the published schema:

```bash
python - <<'PY'
import json
import jsonschema

schema = json.load(open("schemas/report.schema.json", encoding="utf-8"))
report = json.load(open("release-doctor-output/release-doctor-report.json", encoding="utf-8"))
jsonschema.validate(report, schema)
print("valid")
PY
```

`jsonschema` is a development dependency, not a runtime dependency. If validation fails,
record the tool version, rule catalog version, and the failing path; that is a product bug.

## Related

- [CLI.md](CLI.md) — commands and flags.
- [CI.md](CI.md) — exit-code matrix and automation.
- [LIMITATIONS.md](LIMITATIONS.md) — what the tool cannot prove.
