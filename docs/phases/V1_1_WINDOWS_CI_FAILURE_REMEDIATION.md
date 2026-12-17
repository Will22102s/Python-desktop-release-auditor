# V1.1 Windows CI Failure Remediation — 2026-12-13

> **Follow-up (2026-12-13).** The owner accepted
> [ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) with
> **Option B**, and the inheritance-aware ACL policy was implemented. The three former strict
> `xfail` cases now pass as normal tests, and the two native install-root tests are expected to
> pass on Windows once CI is re-run. The Workstream A harness fixes in this record remain in
> force and unchanged. See
> [V1_1_ACL_INHERITANCE_REMEDIATION.md](V1_1_ACL_INHERITANCE_REMEDIATION.md) for the accepted
> policy, implementation, tests, and verification. Statements below that describe Amendment 1
> as Proposed, the policy as unchanged, and the install-root tests as expected failures are
> historical and superseded by that follow-up.
>
> **Further follow-up (2026-12-14).** Run `49217682770` at `048d487` still failed the native
> ACL tests because of a materialized `OWNER RIGHTS` (`S-1-3-4`) ACE, and the bootstrap
> harness needed Git Bash path conversion. See
> [V1_1_POST_CI_REMEDIATION_2.md](V1_1_POST_CI_REMEDIATION_2.md); the harness statements in
> this record remain true but are extended there.

- **Trigger:** GitHub Actions run [`48995275868`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/48995275868)
- **Commit:** `ab153cf005c683334bd8fbe6134475bca89598bb` (`fix: harden Windows trust validation for V1.1`)
- **Branch:** `fix/v1.1-post-review-remediation`
- **Result before this change:** every Windows Python job reported `39 failed, 754 passed,
  11 skipped` for Python 3.11, 3.12, and 3.13. The Ubuntu jobs, security gates, and the
  clean-install package job passed.
- **Verdict:** `WINDOWS TEST HARNESS REMEDIATED — CREATOR OWNER POLICY REQUIRES OWNER DECISION`

This record covers the test-harness corrections (Workstream A) and the CREATOR OWNER
policy investigation (Workstream B). The accepted ACL policy is **not** changed. The work is
uncommitted.

## 1. Failure inventory — all 39 failures

The 39 failures collapse into five root causes.

| # | Count | Tests | Root cause |
|---|---|---|---|
| 1 | 33 | every Bash bootstrap test that calls `_run_bootstrap()` | `FileNotFoundError: [WinError 206] The filename or extension is too long`. The embedded Bash block is 35,098 characters and was passed as `bash -c <script>`, over the Windows `CreateProcess` command-line limit. |
| 2 | 2 | `test_bootstrap_does_not_delete_a_preexisting_temporary_directory`, `test_published_runner_refuses_without_provisioning` | `OSError: [WinError 193] %1 is not a valid Win32 application`. The POSIX runner/wrapper was launched directly on Windows. |
| 3 | 1 | `test_powershell_bootstrap_clones_a_pinned_revision` | Git for Windows reported `.git/hooks/: Filename too long`. `LOCALAPPDATA` was placed under a deeply nested pytest temporary directory. |
| 4 | 2 | `test_system32_acl_passes`, `test_program_files_acl_passes` | `S-1-3-0` (`CREATOR OWNER`) inherit-only ACE on a standard Windows installation root. The accepted evaluator treats any dangerous inherit-only ACE on a directory as a failure. |
| 5 | 1 | `test_dangerous_writable_directory_fails` | The assertion expected `untrusted principal`, but the decision was `writable: owner is not a trusted principal`. The temporary directory's owner was not in the test's one-SID trusted set, so rejection happened before the `Everyone` write ACE was evaluated. |

Total: 33 + 2 + 1 + 2 + 1 = **39**.

## 2. Workstream A — test-harness corrections

### 2.1 Bash bootstrap (`tests/integration/test_skill_bootstrap.py`)

`_run_bootstrap()` now:

1. writes the (already URL/revision-substituted) script to a unique temporary `.sh` file
   created with `tempfile.mkstemp()`;
2. keeps that file outside the auditor cache (`home`);
3. invokes `[BASH, script_path.as_posix()]` with the existing `env`, `cwd`, `capture_output`,
   `text`, and `timeout=120` behavior, and `shell=False`;
4. writes UTF-8 bytes so Windows newline translation cannot produce CRLF; and
5. deletes the temporary script in a `finally` block, including on failure or timeout.

`SKILL.md` is unchanged; the production bootstrap is not truncated, simplified, or split.
All existing bootstrap coverage is preserved.

### 2.2 POSIX runner execution

A new `_shell_command(script)` helper selects the host invocation:

- Windows: `[BASH, script.as_posix()]` (Git Bash);
- POSIX: `[str(script)]` (direct execution, unchanged).

`_run_runner()` and the wrapper-based temporary-directory test use it with `shell=False`.
The runner itself is still a real POSIX shell script; no Windows executable replaces it. Both
runner tests still assert their original behavior (sentinel directory preserved; runner
refuses without provisioning).

### 2.3 PowerShell clone path

`test_powershell_bootstrap_clones_a_pinned_revision` now creates a short, unique cache root
with `tempfile.mkdtemp(prefix="rd-pwsh-", dir=RUNNER_TEMP or tempfile.gettempdir())`, sets
`LOCALAPPDATA` to that root, and removes it in `finally`. The bootstrap script is unchanged.
The test still performs a real local Git clone and now also verifies:

- the checkout exists at `<cache>/python-desktop-release-auditor/repos/<sha>`;
- `git rev-parse HEAD` equals the pinned revision;
- `run-doctor.ps1` exists and reports `doctor <version>`.

No GitHub runner Git configuration is changed, and production cache layout is unchanged.

### 2.4 Dangerous writable-directory assertion

`test_dangerous_writable_directory_fails` now uses
`_trusted_including_owner(backend, directory)`, which starts from the real
`resolve_trusted_sids()` set, adds the current user, and adds the directory's actual owner
only when that owner is the current user or already trusted. A broad group such as `Everyone`
is never promoted to trusted. The test then asserts:

- the decision is a failure;
- the reason is `untrusted principal`; and
- the reason names `S-1-1-0`.

`test_file_delete_child_fails` uses the same helper so it exercises `FILE_DELETE_CHILD`
rather than failing on the owner. The production evaluator is unchanged.

### 2.5 LF shell scripts

Every POSIX shim, fake interpreter, bootstrap copy, wrapper, and generated runner used by the
tests is now written as UTF-8 bytes with LF endings. `Path.write_text` translates `\n` to
CRLF on Windows, which Git Bash would otherwise read as `$'\r': command not found` once the
earlier command-line and direct-execution failures are removed. The helper is
`_write_shell_script()` and also applies the executable bit.

## 3. Workstream B — CREATOR OWNER findings

Full analysis, the eight required questions, alternatives A/B, security analysis, and the
recommendation are in
[ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md). Summary:

- `INHERIT_ONLY_ACE` does not grant access to the directory that stores it. It becomes
  effective on inherited children.
- `CREATOR OWNER` (`S-1-3-0`) is a placeholder replaced by the creator's SID when the ACE is
  inherited. On `C:\Program Files` it grants nothing to an arbitrary user; it gives a child's
  creator control of that child.
- An untrusted principal can only benefit if it can create a child there, which requires
  `FILE_ADD_FILE` (`FILE_WRITE_DATA`) or `FILE_ADD_SUBDIRECTORY` (`FILE_APPEND_DATA`) on the
  parent.
- An existing child with an untrusted owner must still be rejected; the current evaluator
  already does this per object.
- `AccessCheck`/`AuthzAccessCheck` are useful cross-checks but cannot replace deterministic
  ACE enumeration; unresolved semantics stay fail-closed.

**Policy status: unchanged.** No whitelist of `S-1-3-0`, no blanket ignore of inherit-only
ACEs, and no evaluator change. The two native install-root tests remain real assertions so
the next Windows run keeps reporting the decision point.

### 3.1 Regression cases prepared

`tests/unit/platform/test_windows_trust.py` adds host-independent cases. Three are strict
`xfail` while the accepted policy is in force; they describe the proposed semantics and will
turn into XPASS if the evaluator changes without updating the test file.

| Case | Accepted policy | Proposed amendment |
|---|---|---|
| Standard Program Files ACL | reject | accept (xfail) |
| Standard System32 ACL | reject | accept (xfail) |
| Inherit-only `CREATOR OWNER`, no untrusted child-creation rights | reject | accept (xfail) |
| `CREATOR OWNER` + untrusted `FILE_ADD_FILE` | reject | reject |
| Untrusted `FILE_ADD_SUBDIRECTORY` | reject | reject |
| Direct `Everyone` write on a directory | reject | reject |
| `FILE_DELETE_CHILD` on a directory | reject | reject |
| Existing child with an untrusted owner | reject | reject |
| Unsupported ACE / unresolved trusted principals | reject | reject |

## 4. ADR-0027 owner decision

> **Superseded (2026-12-13):** the owner accepted Amendment 1 with Option B; see the
> follow-up note at the top and
> [V1_1_ACL_INHERITANCE_REMEDIATION.md](V1_1_ACL_INHERITANCE_REMEDIATION.md).

[Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) is **Proposed**. It
presents:

- **Option A:** keep strict rejection of every dangerous inherit-only ACE. Result: stock
  Windows installation roots stay unusable and Increment 2 cannot proceed on a normal host.
- **Option B:** evaluate ACEs by Windows inheritance/effective-access semantics, while
  keeping untrusted child creation, replacement, deletion, DACL, and owner rights denied, and
  inspecting existing children directly.

The amendment recommends **Option B** with those constraints, but it is not accepted and no
implementation follows from it.

## 5. Files changed (uncommitted)

- `tests/integration/test_skill_bootstrap.py` — temp-script bootstrap, shell-runner helper,
  short PowerShell cache root, revision/runner verification.
- `tests/windows/test_increment1_native.py` — trusted-owner helper and corrected
  writable/file-delete-child fixtures.
- `tests/unit/platform/test_windows_trust.py` — CREATOR OWNER regression cases.
- `docs/adr/ADR-0027-amendment-1-ace-inheritance-semantics.md` (new, Proposed).
- `docs/adr/ADR-0027-signtool-trust-model.md` — proposed-amendment notice; accepted text
  unchanged.
- `docs/adr/README.md`, `docs/DECISIONS.md` — index the proposed amendment.
- `docs/phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md` (this record).
- `docs/phases/README.md`, `docs/status/CURRENT_STATUS.md`, `docs/status/NEXT_STEPS.md`,
  `docs/SESSION_STATE.md`, `docs/SESSION_MEMORY.md`, `docs/agent-context.md`,
  `docs/phases/V1_1_WINDOWS_TRUST_VALIDATION.md` — status and cross-link updates.

No production source file changed. `windows_trust.py`, `authenticode.py`,
`known_folders.py`, `capabilities.py`, the report schema, package version, skill pin, and
CI matrix are unchanged.

## 6. Local verification (Linux only)

```text
.venv/bin/python -m pytest -q
775 passed, 34 skipped, 3 xfailed

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term -q
TOTAL 7547 statements, 800 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
214 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
clean
```

The 34 skips are 29 Windows-native tests (`Windows-native validation requires a Windows
host`) and 5 PowerShell bootstrap tests (`pwsh` is not installed on this host).
`pwsh` was not available locally for this run, so the PowerShell execution tests are not
local evidence.

## 7. Outstanding Windows validation

- Windows CI has **not** been re-run since these corrections. The next run must execute
  Python 3.11, 3.12, and 3.13 on `windows-latest`.
- `test_system32_acl_passes` and `test_program_files_acl_passes` are expected to keep failing
  until the owner decides Amendment 1. That is a policy decision, not a harness defect.
- Increment 1 remains **partially validated**; no Windows host or genuine Windows SDK is
  available in this environment.
- Do not treat the Linux result as Windows validation.

## 8. Security invariants

SignTool remains disabled:

- `PUBLISHER_IDENTITY_VERIFIED` is `False`;
- `SIGNTOOL` capability is unavailable;
- `SigntoolVerifier.from_host()` cannot return an executable verifier;
- there is no interim mode and no environment bypass;
- no SignTool process is launched by production code, tests, or the identity collector;
- the planted-executable regression test is retained;
- no ACL/security test is deleted or weakened, and the production evaluator is unchanged.

Report schema `1.0`, package/CLI `1.0.0`, rule catalog `2026.12.5`, exit codes `0|1|2|3`,
and the `SKILL.md` pin are unchanged.

## 9. Graphify refresh

`graphify update .` exited `0` after the harness and documentation changes and produced
**2821 nodes, 8375 edges, and 216 communities**. Follow-up queries resolved
`_trusted_including_owner`, `_write_shell_script`, `_shell_command`, and the
proposed-semantics tests in `tests/unit/platform/test_windows_trust.py`. The production
evaluator was not changed, so the graph's `windows_trust.py` symbols are unchanged.
`SKILL.md` remains a Markdown contract; its fenced bootstrap is not indexed as code, so the
executable tests are the proof.
