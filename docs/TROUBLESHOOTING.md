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

- No `--target` was supplied and none could be inferred. This is a target-coverage gap
  (`PROJ-009`); pass `--target windows-x64` for a Windows release gate.
- The target is Linux or macOS. This is a target-coverage gap (`PROJ-012`); the audit still
  contains cross-platform source and security evidence but cannot be release-ready.
- No `--artifact` was supplied, so artifact and framework deployment checks are skipped.
- A Windows-only check (for example `ART-007` or Authenticode verification) is skipped on
  Linux or macOS.
- A scan limit was reached, or a source file could not be read.
- The project uses an unsupported packager. `cx_Freeze` and `py2exe` are now detected from
  a bounded `setup.py` AST scan, so they produce `SYS-005`/`UNSUPPORTED_PACKAGER` instead
  of a false `PROJ-008`; the audit still stays incomplete and exits `1`.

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

## The artifact scan is incomplete because of a symlink

The artifact inventory never follows symlinks. A skipped symlink marks the inventory
partial: visible files are still inspected and positive findings are still reported, but
absence-based checks become `SKIPPED`, the audit is `PARTIAL`/`REVIEW_REQUIRED`, and the
default policy fails. This is a coverage gap, not a pass.

- Remove or replace unexpected links if the artifact should be fully inspectable.
- Do not follow a link outside the artifact; that boundary is intentional.
- Treat the report as incomplete and do not use it as release evidence. Do not read the
  skipped checks as clean; they mean the absence could not be proven. See
  [phases/V1_1_ROADMAP.md](phases/V1_1_ROADMAP.md#phase-3--coverage-aware-artifact-inspection-highest-risk)
  and [adr/ADR-0025-coverage-aware-artifact-inspection.md](adr/ADR-0025-coverage-aware-artifact-inspection.md).

## `RES-003` reports a resource that the build script adds

`RES-003` compares source references with the statically visible `datas` entries in the
PyInstaller `.spec`. It does **not** inspect `--add-data` on the command line, environment
variables, or arbitrary build scripts. A resource added by `build.sh`, `Makefile`, or a CI
command can therefore be reported even though the build includes it.

Verify the actual build command and the spec together. Keep the finding as a manual-review
item: the rule title and description now state that it only proves absence from the
statically visible spec `datas`, not absence from the final build.

## Provisioning fails with `PROVISION_FAILED code=18`

The bootstrap could not resolve or validate a cache location before writing anything.
`code=18` means the cache is missing, relative, inside the inspected project, a
non-directory, or not writable.

- POSIX: set an absolute `XDG_CACHE_HOME` or `HOME`. An empty variable is treated as
  unset; a relative value is refused. The cache is never resolved against the current
  directory.
- Windows: set an absolute `LOCALAPPDATA`, or an absolute `USERPROFILE` so the bootstrap
  can use `%USERPROFILE%\AppData\Local`.
- Do not place the cache inside the project being audited. Run the bootstrap from outside
  the project, or set the cache to a user-level location outside it.
- Check that the nearest existing cache parent is a writable directory. The bootstrap
  creates no directory before this validation succeeds.

`code=18` is a provisioning failure, not an audit result. No audit ran and no report was
written. Rerun `AUDITOR_PREFLIGHT=1` (Bash or PowerShell) to see the resolved cache source,
validation detail, and expected failure code without cloning or writing anything.

## Provisioning fails with `PROVISION_FAILED code=11`

`code=11` means no Python 3.11+ interpreter was found. The message lists each candidate
name (`AUDITOR_PYTHON`, `python3`, `python` or `py -3`), the version when readable, the
resolved executable path, and whether it was supported. Set `AUDITOR_PYTHON` (POSIX) or
`$env:AUDITOR_PYTHON` (Windows) to an absolute path of a supported interpreter and rerun.
The bootstrap never installs Python or a project dependency.

## `SEC-006` is skipped or unverified

- An absent embedded certificate table is reported as `SEC-006`.
- A present signature needs a publisher-verified SignTool to validate. In this
  implementation Increment 1 (confinement) is implemented but Increment 2 (publisher
  identity) is blocked, so the check is `SKIPPED`/`CAPABILITY_UNAVAILABLE`; with an
  unrecognized localized output it would become `UNVERIFIED`.
- Catalog-signed files are not detected as signed by the embedded-table check.

SignTool is discovered only under an OS-known Program Files anchor on a Windows host, after
fixed-volume/NTFS, ACL, reparse, and containment checks. Setting `ProgramFiles`,
`ProgramFiles(x86)`, or `ProgramW6432`, putting a `signtool`/`signtool.exe` on `PATH`, in the
current working directory, or in the inspected project does not enable verification.
Installing the Windows SDK is necessary but not sufficient until Increment 2 verifies the
Microsoft publisher identity.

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
