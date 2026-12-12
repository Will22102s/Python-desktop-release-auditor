# V1.1 Post-Review Remediation

- **Date:** 2026-12-12
- **Review candidate:** `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`
- **Branch:** `fix/v1.1-post-review-remediation` (created from the candidate)
- **State:** all remediation changes are uncommitted; nothing was committed, tagged,
  pushed, published, or uploaded
- **Scope:** confirmed independent-review findings P1–P4 plus four lower-priority
  observations that fall inside the existing V1.1 contracts

This record describes the actual code and test changes in the working tree. It does not
replace the release decision in
[V1_1_FINALIZATION_REPORT.md](V1_1_FINALIZATION_REPORT.md), whose `NOT READY` verdict still
governs release readiness.

> **Follow-up (2026-12-12):** ADR-0027 was accepted and Increment 1 (OS-root confinement,
> ACL/reparse validation, and process isolation) was implemented. Increment 2 (Microsoft
> publisher identity) is blocked because the expected identity has not been established from
> reliable evidence. SignTool cannot execute until both increments pass. See
> [V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md](V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md).

## 1. Constraints observed

- Static inspection only. No inspected project, `setup.py`, `.spec` file, installer, build
  backend, or packaged executable was imported or executed.
- Report schema `1.0`, package/CLI version `1.0.0`, rule IDs, severities, confidences,
  check statuses, skip reasons, readiness states, and exit-code meanings are unchanged.
- The engine pin in `SKILL.md` was not updated and no Agensi bundle was built.
- No ADR, schema, version, or release-process change was made. The SignTool trust change is
  recorded here and in the authoritative documents; an ADR is recommended before release
  (see §13).
- The working tree was left uncommitted. `.obsidian/` was not touched.

## 2. Repository state at the start

- `HEAD` was `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`; `main` and `origin/main` both
  pointed at it; the working tree was clean; no stashes existed.
- The only tag was `v1.0.0` (annotated object `a65133da…` → commit `1a14dc0…`), the
  pre-rebranding release. It was not moved or reused.
- `origin` was `https://github.com/Will22102s/Python-desktop-release-auditor.git`. No fetch,
  pull, or remote-ref change was performed.
- The remediation branch `fix/v1.1-post-review-remediation` was created from the candidate
  before any edit.

## 3. P1 — planted `signtool` arbitrary execution

### Reproduction before the fix

A synthetic project contained executable `signtool` scripts in the project root and in a
relative `bin` directory, and the audit ran with `PATH=bin:$PATH` from the project root
against a Windows target with a signed artifact. The pre-fix CLI executed the relative-PATH
script and wrote a marker file. The audit exited `0`, reported `REVIEW_REQUIRED`, and the
planted tool's output drove `SEC-009` (`MEDIUM`, "Signature is not timestamped"). The
absolute project-root copy was not reached because the relative `bin` entry won the
`shutil.which` lookup, but both locations were searchable.

### Cause

`SigntoolVerifier.from_host()` called `shutil.which("signtool")` /
`shutil.which("signtool.exe")` and passed the result to `subprocess.run`. `shutil.which`
searches `PATH`, including relative entries, and therefore the current working directory.
`platform/capabilities.py` used the same lookup for the `SIGNTOOL` capability. The inspected
project could supply the verifier.

### Fix

`parsing/authenticode.py` now owns a closed discovery rule:

- Discovery runs only when the host OS is Windows. Linux, macOS, and unknown hosts return
  `None`, even if a program named `signtool` exists.
- Only absolute `ProgramFiles`, `ProgramFiles(x86)`, and `ProgramW6432` roots are
  considered. Relative, empty, control-character, or non-absolute values are ignored.
- The only accepted shape is
  `<ProgramFiles*>\\Windows Kits\\{10,8.1}\\bin\\<version>\\<arch>\\signtool.exe`.
  `PATH`, the current working directory, the inspected project, and the artifact root are
  never searched.
- Every directory in the chain must be a real directory, not a symlink. The candidate must
  be a regular, non-symlink file whose canonical absolute path stays inside the resolved SDK
  `bin` root, must not be inside an excluded audit root, and must be a console PE
  (subsystem `3`, not a DLL) whose machine type matches its architecture directory
  (`x64`/`x86`/`arm64`). A filename alone is not trust.
- The verifier re-resolves the executable before every invocation and refuses a missing,
  symlinked, or out-of-root path.
- The invocation remains `signtool verify /pa /all <file>` with `shell=False`, a fixed
  argument array, a 15-second timeout, and a bounded output capture. The inspected file is
  never executed.
- `platform/capabilities.py` now derives `SIGNTOOL` from the same trusted discovery instead
  of `shutil.which`.

This is directory-confinement trust: replacing a file below `Program Files` requires
machine-level administrator rights. It is not a publisher-signature check, and the report
does not claim one.

### Result after the fix

The same reproduction produced no marker files, `SIGNTOOL` was `false` in the report, and
`SEC-006`–`SEC-010` were `SKIPPED`/`CAPABILITY_UNAVAILABLE`. The planted tool was never
executed.

## 4. P1/P2 regression tests

`tests/unit/parsing/test_authenticode.py` adds discovery and identity tests:

1. A non-Windows host never discovers a tool.
2. A real SDK-shaped tree is discovered with the canonical path and root.
3. `PATH` and the current working directory are ignored.
4. A relative `ProgramFiles` value is ignored.
5. A non-PE candidate is rejected.
6. An architecture-mismatched candidate is rejected.
7. A GUI-subsystem candidate is rejected.
8. A symlinked candidate is rejected.
9. A candidate inside an excluded audit root is rejected.
10. The host architecture is preferred when several SDK architectures exist.
11. A missing, symlinked, or out-of-root executable is refused at verify time.
12. The fixed argument list is `verify /pa /all <file>` with `shell=False`.

`tests/unit/modules/test_security.py` adds end-to-end tests that a planted
`signtool` in the project, a relative `PATH` entry, and the current directory is never
executed; that a non-Windows host is passed to discovery and never runs a same-named tool;
and that the excluded roots are forwarded. A POSIX-only test runs a simulated tool and
asserts the exact arguments.

## 5. P2 — non-Windows hosts and output classification

- Non-Windows hosts cannot reach a verifier, so a Linux/macOS audit of a Windows artifact
  reports `SKIPPED`/`CAPABILITY_UNAVAILABLE` rather than running an unrelated program.
- `parse_signtool_output` now produces `INVALID` only for recognized positive failure
  markers (`SignTool Error`, `A certificate chain could not be built`, `not trusted`,
  `verification failed`, and the maintained equivalents). Unrecognized or localized output
  becomes `UNVERIFIED`.
- `UNVERIFIED` leaves `SEC-007`/`SEC-008` `SKIPPED`/`CAPABILITY_UNAVAILABLE`; it does not
  assert an invalid signature. Recognized success still produces `VALID` with signer and
  timestamp facts, and recognized rejection still produces `SEC-007`
  `FAILED`/`CRITICAL`.
- `SEC-007` is not skipped unconditionally: the module applies the parsed state, and the
  simulated success/rejection tests exercise both outcomes.

## 6. P3 — fatal artifact errors versus bounded partial scans

`SecurityModule` previously described every incomplete artifact inventory as "did not
complete within the configured bounds". That was inaccurate for a root that could not be
resolved or was not a directory.

- A fatal `ArtifactInventory.error` now makes the artifact-dependent checks `ERROR` with the
  actual root error, not a bound description. The security module records a `SYS-003` with
  the same message as the artifact module.
- `engine/runner.py` collapses identical `(code, message)` engine errors during aggregation.
  The artifact and security modules therefore contribute one `SYS-003` to
  `completeness.errors`, not a duplicate; check-level results stay per module.
- A bounded partial inventory keeps `SKIPPED`/`CAPABILITY_UNAVAILABLE` and names the actual
  reason: `skipped entries: …` for deliberately skipped symlinks, or `scan errors: …` for
  unreadable entries and exhausted limits.
- Visible positive evidence is still reported on a partial inventory (development database,
  debug artifact, visible secret, unsigned visible main executable, and so on).
- A deliberately skipped symlink stays distinct from a read failure and does not by itself
  raise `SYS-003`.

Tests cover a removed artifact root (fatal error), a symlink-only partial inventory, an
exhausted file-count limit, the absence of duplicate `SYS-003` through the real engine, and
the preserved positive-evidence behavior.

## 7. P4 — GitHub Actions run `48973202504`

Read-only API evidence:

| Job | Result | Failing step |
|---|---|---|
| `quality (ubuntu-latest, py3.11)` | failure | `Tests` |
| `quality (ubuntu-latest, py3.12)` | failure | `Tests` |
| `quality (ubuntu-latest, py3.13)` | failure | `Tests` |
| `quality (windows-latest, py3.11)` | failure | `Tests` |
| `quality (windows-latest, py3.12)` | failure | `Tests` |
| `quality (windows-latest, py3.13)` | failure | `Tests` |
| `security gates` | success | — |
| `clean-install package` | success | — |

`Install`, `Lint`, `Format check`, and `Type check` succeeded on every quality job. The
`Tests` step ran for roughly 17–31 seconds, which is a normal full-suite duration rather
than a collection crash. The run was on `61dae3d` with attempt `1`.

The job-log endpoints return HTTP `403 "Must have admin rights to Repository."` without an
authenticated admin session, for both the run and individual jobs. The only exposed
annotation is `Process completed with exit code 1`; no test name or assertion text is
available. This matches the limitation already recorded in
[V1_1_FINALIZATION_REPORT.md](V1_1_FINALIZATION_REPORT.md#10-platform-and-ci-evidence).

Local reproduction was attempted with the candidate's exact committed tree:

- Python 3.13.15, full suite: `696 passed, 5 skipped`.
- Python 3.13.15 with `pwsh` 7.4.6: `701 passed`.
- Depth-1, tagless clone of `61dae3d` (the pin `d39dd98` is absent): `696 passed, 5 skipped`
  and `701 passed` with `pwsh`.
- Fresh `uv` virtual environment in the depth-1 clone with `pip install -e ".[dev]"`
  (latest dependencies): `701 passed` with `pwsh`.
- Python 3.11.18 and 3.12.16 virtual environments with `pwsh`: `725 passed` each after the
  remediation tests were added.

No local configuration reproduced a failure. The cause of the remote `Tests` failure is
therefore **not established**. SignTool cannot explain the three `ubuntu-latest` failures
(there is no Windows SDK there), so it is not treated as the cause. The Windows failures are
also not attributed to SignTool without evidence.

Two suspected tests were investigated and hardened as genuine portability defects, not as a
proven CI explanation:

- `test_bootstrap_reports_missing_git` no longer depends on a `python3` symlink being
  executable from Git Bash. It writes `python3`/`python` POSIX wrappers that `exec` the test
  interpreter.
- `test_posix_bootstrap_rejects_an_unwritable_cache_parent` is skipped on Windows and as
  root, where POSIX directory permission bits are not enforceable. The cross-platform
  non-directory cache test and the PowerShell `code=18` tests remain.

These changes preserve the assertions; they do not weaken coverage of the provisioning
contract.

## 8. Lower-priority observations

- **Dead `EngineStatus.FAILED` branch.** Confirmed: `engine/runner.py` only produces
  `COMPLETE` or `PARTIAL`, so the `FAILED` checks in `cli/audit.py` and `cli/inspect.py` are
  unreachable. It is a defensive branch, not a defect; no change was made.
- **`CAPABILITY_UNAVAILABLE` reuse for partial inventories.** Kept. Adding a new skip
  reason would change the documented vocabulary and report schema surface; that is an
  ADR/schema-level decision and was explicitly out of scope.
- **`setuptools.setup(...)` attribute calls.** Confirmed a real detection gap. The
  `setup.py` AST walk now accepts `setup(...)` and `<module>.setup(...)` call names, so
  `setuptools.setup(...)` and `distutils.core.setup(...)` are inspected without executing
  the script. A regression test covers name, version, and `build_exe` detection.
- **Stale README runtime statement.** `README.md` now says runtime smoke testing remains
  deferred under ADR-0009 and is not part of V1.1.

## 9. Files changed

Production:

- `src/release_doctor/parsing/authenticode.py` — trusted SignTool discovery, identity
  validation, verify-time revalidation, conservative output classification.
- `src/release_doctor/platform/capabilities.py` — `SIGNTOOL` from trusted discovery, not
  `PATH`.
- `src/release_doctor/modules/security/module.py` — host/arch/excluded roots forwarded to
  discovery; fatal versus partial artifact handling; accurate secret-scan detail; `SYS-003`
  for a fatal artifact root.
- `src/release_doctor/engine/runner.py` — collapse identical `(code, message)` engine
  errors.
- `src/release_doctor/parsing/project_metadata.py` — `setuptools.setup(...)` attribute-call
  detection.

Tests:

- `tests/unit/parsing/test_authenticode.py`
- `tests/unit/modules/test_security.py`
- `tests/unit/parsing/test_project_metadata.py`
- `tests/integration/test_skill_bootstrap.py` (two portability fixes only)

Documentation:

- `docs/SECURITY_MODEL.md`, `docs/DIAGNOSTIC_RULES.md`, `docs/ARCHITECTURE.md`,
  `docs/LIMITATIONS.md`, `docs/TROUBLESHOOTING.md`,
  `docs/security/PHASE_8_SECURITY_REVIEW.md`, `README.md`, and this record.

## 10. Verification evidence

All commands were run from the repository root with the local `.venv` unless stated.

```text
.venv/bin/python -m pytest -q
720 passed, 5 skipped

PATH="/tmp/opencode/pwsh:$PATH" .venv/bin/python -m pytest -q
725 passed

/tmp/opencode/venv311/bin/python -m pytest -q          # Python 3.11.18, pwsh on PATH
725 passed

/tmp/opencode/venv312/bin/python -m pytest -q          # Python 3.12.16, pwsh on PATH
725 passed

.venv/bin/python -m pytest -q --cov=release_doctor --cov-report=term
720 passed, 5 skipped; TOTAL 7074 statements, 578 missed, 92%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
201 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
(no output)
```

The five default skips are the PowerShell execution tests (`pwsh` is absent from the
default `PATH`). They ran and passed when `/tmp/opencode/pwsh` was prepended.

Post-fix reproduction of the planted-executable path:

```text
doctor audit <synthetic project> --artifact <signed artifact> --target windows-x64 \
  --allow-incomplete --fail-on critical --ci --output <dir>
EXIT=0
NO_MARKER
SIGNTOOL capability: False
SEC-006..SEC-010: SKIPPED (CAPABILITY_UNAVAILABLE)
```

## 11. Preserved contracts

- Report schema `1.0`; package and CLI `1.0.0`; engine pin `d39dd98`; rule catalog
  `2026.12.5`; rule IDs, severities, confidences, statuses, skip reasons, readiness states,
  and exit codes are unchanged.
- No target execution, no dependency installation from inspected projects, no remediation
  or auto-fix, no installer/build-script execution.
- Symlinks are still never followed. The `ART-*`/`SEC-*` partial-inventory semantics remain
  those of ADR-0025; this change only makes the fatal-error path accurate.
- A plain audit remains read-only; writing still requires `--output`, `--format`, or `--ci`.
- No commit, push, tag, release, bundle build, or marketplace upload was performed.

## 12. Remaining limitations and unverified items

- Native Windows execution, Windows PowerShell, and Git Bash behavior were not run on this
  Linux host. The Windows and PowerShell paths are static-test and CI evidence only.
- Real Authenticode validation with a real Microsoft SignTool and a real certificate was not
  exercised. The committed fixtures contain synthetic PE headers; simulated-tool tests cover
  the argument, discovery, and output-classification boundaries.
- The remote CI `Tests` failure remains unexplained because the logs are inaccessible. A
  green local run does not prove the remote run green.
- Directory-confinement trust is weaker than a publisher-signature check. A compromised
  administrator-level SDK install or DLL search path can still affect the host; this is a
  documented limitation, not a sandbox.
- No ADR was added. The SignTool trust rule is a security-boundary decision and should be
  recorded in an ADR before a release candidate is approved.
- The two hardened bootstrap tests are portability fixes; they are not proven to be the CI
  cause.

## 13. Recommended next steps

1. Obtain the remote `Tests` output with an admin-authenticated log download, or rerun the
   quality matrix on the remediation branch once it is committed. Do not close the CI
   blocker on local greenness alone.
2. ~~Record the SignTool trust rule in a new ADR.~~ ADR-0027 is accepted; Increment 1 is
   implemented. Complete Increment 2 only after the Microsoft publisher identity is
   established from reliable evidence, and validate it on Windows.
3. Rebuild and verify the Agensi bundle only after the remediation is committed and the pin
   is decided; the bundle must not claim the current uncommitted tree as the pinned engine.
4. Run the full matrix on Windows and a real Windows SDK host, including a real signed
   artifact, before any release decision.

## 14. Verdict

**REMEDIATION COMPLETE — V1.1 REMAINS NOT READY FOR RELEASE.**
