# Phase 8 Security Review

- **Status:** Reviewed 2026-12-05
- **Scope:** Phase 8 additions (CI, release workflows, bundled scripts, `SKILL.md`,
  documentation) and the V1 static audit boundary.
- **Authoritative criteria:** [SECURITY_MODEL.md §11](../SECURITY_MODEL.md#11-security-acceptance-criteria)
- **Related:** internal Phase 8 record, [ADR-0019](../adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md)

## Method

1. Read the security model, ADR-0003, ADR-0009, and the Phase 8 additions.
2. Run the static invariant scanner (`scripts/check_security_invariants.py`).
3. Run the security test suite (`tests/security`).
4. Search the production source for forbidden operations and network imports.
5. Review the only subprocess call and the new CI/release surface.
6. Map every acceptance criterion to executable evidence.

## Acceptance criteria evidence

| # | Criterion | Evidence |
|---|---|---|
| 1 | Target modules are never imported during a static audit | `tests/security/test_no_execution.py` (sentinel tests); `doctor audit` path reviewed |
| 2 | `.spec` files are parsed, not executed | `tests/unit/parsing/test_pyinstaller_spec_extended.py` and the no-execution sentinel test |
| 3 | Release executables are never launched during an audit | `tests/security/test_no_execution.py`; no `runtime/` package |
| 4 | Secrets are redacted in JSON, Markdown, HTML, logs, and errors | `tests/security/test_redaction.py`, `tests/unit/reporting/test_report_writers.py` |
| 5 | HTML contains no unescaped project content and no external resources | `tests/unit/reporting/test_report_writers.py` (`test_html_report_is_self_contained_and_escaped`) |
| 6 | A plain audit does not write output or modify the project | `tests/integration/test_phase6_reporting.py` (`test_plain_audit_does_not_write_output`); existing no-modification test |
| 7 | Symlinks outside the root are not read | `tests/unit/test_safe_fs_scan.py`, `tests/unit/parsing/test_artifact.py` |
| 8 | Oversized/zip-bomb inputs are bounded | `tests/unit/parsing/test_archive.py`, `tests/unit/test_safe_fs_scan.py` |
| 9 | Malformed metadata produces `ERROR`, not a crash or `PASSED` | `tests/integration/test_phase2_audit.py`, `tests/unit/parsing/test_project_metadata_extended.py` |
| 10 | Missing capabilities produce `SKIPPED`, not `PASSED` | `tests/integration/test_phase4_audit.py`, `tests/unit/modules/test_security.py` |
| 11 | `doctor audit` never launches an executable | `tests/security/test_no_execution.py`; `scripts/check_security_invariants.py` |
| 12 | Inno Setup `[Run]` content is never executed | `tests/unit/modules/test_installer.py` and the no-execution test |
| 13 | `shell=True`, `eval`, `exec`, `pickle.load`, and target `import` are absent or justified | Static invariant scan; source grep (below) |
| 14 | Documentation states the limitations without overclaiming | [LIMITATIONS.md](../LIMITATIONS.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [SKILL.md](../../SKILL.md) |

## Static invariant scan

Command:

```bash
.venv/bin/python scripts/check_security_invariants.py
```

Actual result:

```text
security invariants: OK (68 source files; subprocess allowlist: parsing/authenticode.py)
```

The scanner rejects `shell=True`, `os.system(`, `eval(`, `exec(`, `pickle.load(`,
network imports, an unexpected `subprocess` user, a `subprocess` call without
`shell=False`, and a V1 `runtime/` package.

## Source search

Commands:

```bash
grep -rnE "shell=True|\beval\(|\bexec\(|pickle\.load|os\.system" src --include='*.py'
grep -rn "subprocess" src --include='*.py'
grep -rnE "^\s*(import|from)\s+(socket|urllib|http|requests|ftplib|smtplib|telnetlib)" src --include='*.py'
```

Actual result:

- `shell=True`, `eval(`, `exec(`, `pickle.load`, `os.system`: **none**.
- `subprocess`: only `src/release_doctor/parsing/authenticode.py` (import, call, and
  exception handling).
- Network imports: **none**.
- `ast.literal_eval` is used for static literal extraction; it is not `eval` and does not
  execute arbitrary code.

## Subprocess review

The only subprocess is the capability-gated Authenticode verifier:

```python
subprocess.run(
    [str(self._executable), "verify", "/pa", "/all", str(path)],
    capture_output=True,
    text=True,
    timeout=_TIMEOUT_SECONDS,
    shell=False,
    check=False,
)
```

- Fixed argument list; no shell; no user-controlled extra arguments.
- ADR-0027 supersedes the Phase 8 discovery/execution controls: discovery uses OS-known
  Program Files anchors, fixed-volume/NTFS and ACL validation, reparse rejection, and
  component containment; the child receives a minimal environment, a neutral working
  directory, and an explicit absolute executable. `ProgramFiles*`, `PATH`, the current
  working directory, relative `PATH` entries, the inspected project, and the artifact root
  are never searched. See the V1.1 SignTool trust implementation record.
- Increment 2 (publisher identity) is blocked, so the host verifier is never constructed and
  no SignTool execution occurs. A missing or untrusted tool returns `None` and the check is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- Output is bounded and parsed conservatively; only positive failure markers produce
  `INVALID`, and unrecognized output is `UNVERIFIED`.
- This is not a sandbox; the security model documents that limitation.

## Phase 8 new surface review

| Addition | Risk | Review |
|---|---|---|
| `scripts/doctor.py` | Could become a second implementation or execute target code | It only adds `src/` to `sys.path` and calls the existing CLI `main()`. No target access. |
| `scripts/check_security_invariants.py` | Could give false confidence | It is a backstop for code review, not a proof. It is deterministic and documented as such. |
| `scripts/benchmark_large_project.py` | Could execute the generated project | It only writes files and runs the static CLI. The generated project is never imported or executed. |
| `.github/workflows/ci.yml` | CI supply chain and secrets | `permissions: contents: read`; no secrets; actions pinned to major versions; no network calls from the tool. |
| `.github/workflows/release.yml` | Publishing and token scope | `permissions: contents: write` limited to the release job; uses the built-in `GITHUB_TOKEN`; no external publish step. |
| `SKILL.md` | Could reimplement checks or overclaim | It explicitly runs the CLI, quotes report fields, forbids invention, and states the limitations. |
| New docs | Could overclaim | Reviewed against [PRODUCT_SPEC.md](../PRODUCT_SPEC.md#8-product-limitations-must-be-stated-in-reports) and [LIMITATIONS.md](../LIMITATIONS.md). |

## Residual risks

1. **CI action pinning.** Actions use major-version tags (`@v4`, `@v5`) for readability. A
   higher-assurance release can pin commit SHAs; that is a supply-chain hardening option,
   not a correctness requirement.
2. **Marketplace layout.** The Agensi bundle layout is an assumption until a real upload
   confirms it. A mismatch is a packaging issue, not a security boundary change.
3. **Synthetic performance fixture.** The benchmark does not represent a malicious or
   adversarial project; it measures scale, not parser hardening.
4. **No runtime execution.** The tool cannot detect startup crashes. That is intentional
   and recorded in ADR-0009.
5. **Secret detection.** Probabilistic; redaction prevents the tool from becoming a leak
   vector but does not guarantee detection.

## Sign-off

- No new target execution, network access, or secret-handling regression was introduced in
  Phase 8.
- The static audit boundary remains: read and parse only; no import, `exec`, `eval`, or
  launch of target code, specs, installers, or executables.
- The V1 release may proceed to the release checklist, subject to the CI matrix and the
  documented limitations.
