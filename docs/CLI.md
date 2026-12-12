# CLI Reference

Command-line interface for **Python Desktop Release Auditor** — static release-readiness
auditing for Python desktop applications.

- **Status:** Phase 8 implemented
- **Related:** [CI.md](CI.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), [SECURITY_MODEL.md](SECURITY_MODEL.md)

`doctor` is the command-line interface to the static diagnostic engine. It is local,
deterministic, and read-only unless report output is requested.

## Invocation

```bash
doctor <command> [options]
python -m release_doctor <command> [options]
python scripts/doctor.py <command> [options]   # bundled launcher, no install required
```

The installed console script and the bundled launcher call the same CLI. The launcher only
adds `src/` to `sys.path`.

## Global options

| Option | Meaning |
|---|---|
| `-h`, `--help` | Show help and exit `0`. |
| `--version` | Print `doctor <version>` and exit `0`. |

Running `doctor` with no command prints help and exits `2`.

## `doctor inspect <path>`

Fingerprint a project without running the diagnostic modules. This is a read-only profile
view.

| Option | Meaning |
|---|---|
| `path` | Project directory to inspect (required). |
| `--target <os>-<arch>` | Explicit target; overrides inference. |
| `--exclude DIRS` | Comma-separated directory names to skip during source scanning. |
| `-v`, `--verbose` | Show detection evidence and per-candidate detail. |
| `--config PATH` | Select a `release-doctor.toml`; defaults to auto-discovery. |

`inspect` prints project, Python, dependency-management, build-backend, packaging,
framework, entry-point, environment, and scan sections. It does not write files.

## `doctor audit <path>`

Run the full production registry: `fingerprint`, `dependencies`, `resources`, `framework`,
`artifacts`, `installer`, and `security`.

| Option | Meaning |
|---|---|
| `path` | Project directory to audit (required). |
| `--artifact DIR` | Optional release artifact directory to inspect. |
| `--installer FILE` | Optional Inno Setup `.iss` file (or NSIS/WiX/MSI input for detection). |
| `--target <os>-<arch>` | Explicit target; overrides inference. |
| `-v`, `--verbose` | Enable verbose output. |
| `--ci` | Non-interactive CI mode; writes the JSON report and disables HTML. |
| `--fail-on LEVEL` | Minimum finding severity that fails the policy: `critical`, `high`, `medium`, `low`, `info`. Default `high`. |
| `--required-check RULE-ID` | Rule that must not fail, skip, or error. Repeatable. |
| `--allow-incomplete` | Allow an incomplete audit to pass the policy. Readiness still reports the gap. |
| `--output DIR` | Directory for report files. Default: `release-doctor-output/` in the project. Relative paths are resolved against the project root, not the current working directory. |
| `--format FORMAT` | `json`, `markdown`, `html`, or `all`. Default `all`, or `json` in `--ci` mode. |
| `--force` | Overwrite existing report files. |
| `--exclude DIRS` | Comma-separated directory names to skip during source scanning. |
| `--config PATH` | Select a `release-doctor.toml`; defaults to auto-discovery. |

A plain `doctor audit` is read-only. Output is enabled by `--output`, `--format`, or
`--ci`. Existing files are not replaced without `--force`.

### Target ids

`--target` accepts `<os>-<arch>`:

- OS aliases: `win`/`windows`, `linux`, `mac`/`macos`/`darwin`.
- Architecture aliases: `x64`/`x86_64`/`amd64`, `x86`/`i386`/`i686`, `arm64`/`aarch64`.

The normalized id is `windows-x64`, `windows-x86`, `windows-arm64`, `linux-x64`, and so
on. The host is never treated as the target. Without `--target`, the tool may infer a
target from project evidence or report it as `unknown`.

Validated release coverage in V1/V1.1 is Windows targets. A Linux or macOS target is still
audited for source, dependency, resource, and secret evidence, but it is an audit-level
target-coverage gap: completeness is `PARTIAL`, readiness is `REVIEW_REQUIRED`, `PROJ-012`
reports the gap, and the default policy fails with exit `1`. An unknown target is also a
target-coverage gap reported by `PROJ-009`. `--allow-incomplete` may pass the policy but
cannot make the audit `READY_FOR_MANUAL_VALIDATION`. See
[ADR-0026](adr/ADR-0026-target-coverage-gaps-and-unknown-target-policy.md).

## `doctor rules list`

List rule IDs, default severity, module, and title in deterministic order.

## `doctor rules show <RULE-ID>`

Show one rule's module, category, title, default severity, default confidence, description,
recommendation, references, and applicability. Example:

```bash
doctor rules show SEC-006
```

## `doctor version`

Print `doctor <version>`. Equivalent to `doctor --version`.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Audit completed and the release policy passed. |
| `1` | Audit completed and the release policy failed. |
| `2` | Invalid arguments, input, configuration, or output path. |
| `3` | Internal engine or registry failure. |

A policy failure is a release gate result, not a crash. Incomplete audits fail by default
because a skipped check is not a pass.

## Output files

| File | When | Purpose |
|---|---|---|
| `release-doctor-report.json` | JSON requested | Authoritative machine contract, schema `1.0`. |
| `release-checklist.md` | Markdown requested | Human release checklist. |
| `release-doctor-report.html` | HTML requested (non-CI) | Self-contained executive report. |
| `artifact-manifest.json` | `--artifact` supplied and output enabled | Sorted SHA-256 manifest. |

`--ci` writes JSON only. `--ci --format html` and `--ci --format all` exit `2`. Use a
separate non-CI invocation for HTML.

## Configuration

`release-doctor.toml` at the project root (or `--config PATH`):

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

Precedence is **CLI > configuration > defaults**. Unknown keys exit `2`. `--exclude` and
`--required-check` replace the configured lists when supplied. `--allow-incomplete` can
enable the option but cannot disable a configured `true`.

## Examples

```bash
# Profile a project
doctor inspect ./MyApp --target windows-x64 --verbose

# Read-only audit
doctor audit ./MyApp --target windows-x64

# Full report bundle
doctor audit ./MyApp --artifact ./dist/MyApp --target windows-x64 \
  --output ./release-doctor-output --format all

# CI gate
doctor audit ./MyApp --artifact ./dist/MyApp --target windows-x64 \
  --ci --fail-on high --required-check SEC-006

# Best-effort CI run when a capability is unavailable
doctor audit ./MyApp --target windows-x64 \
  --ci --allow-incomplete --fail-on critical

# Rule metadata
doctor rules list
doctor rules show QT-001
```

## Related

- [CI.md](CI.md) — automation, exit-code matrix, workflow example.
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — common failures.
- [LIMITATIONS.md](LIMITATIONS.md) — what the audit cannot prove.
- [REPORT_SCHEMA.md](REPORT_SCHEMA.md) — JSON contract.
