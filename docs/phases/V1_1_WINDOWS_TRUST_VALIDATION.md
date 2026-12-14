# V1.1 Windows Trust Validation

- **Date:** 2026-12-12
- **Decision:** [ADR-0027](../adr/ADR-0027-signtool-trust-model.md) — Accepted 2026-12-12
- **Branch:** `fix/v1.1-post-review-remediation`
- **Previous HEAD:** `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`
- **State:** all changes are uncommitted; nothing was committed, tagged, pushed, published,
  or uploaded
- **Increment 1 verdict:** **INCREMENT 1 PARTIALLY VALIDATED — some Windows security
  behaviors remain unverified.**
- **Increment 2 verdict:** **BLOCKED** — no genuine Microsoft SignTool publisher identity
  evidence is available in this environment.

This record is validation and research. It does not enable SignTool execution and does not
declare V1.1 release-ready.

## 1. Environment and Windows version

| Item | Value |
|---|---|
| Validation host | Linux (`Linux ... x86_64`), not Windows |
| Windows host available | **No** |
| Windows version | Not available |
| Windows SDK available | **No** |
| Genuine `signtool.exe` available | **No** |
| Local Python | 3.13.15 (x86_64) |
| Additional local Pythons | 3.11.18, 3.12.16 (with `pwsh` 7.4.6) |
| Windows CI runner prepared | `windows-latest`, Python 3.11–3.13 |

The environment cannot execute Windows-native APIs. No native Windows result is claimed.

## 2. Python version and architecture

- Linux validation used CPython 3.13.15 x86_64, plus 3.11.18 and 3.12.16.
- The native suite is written for 64-bit and 32-bit Windows Python. The 32-bit/64-bit
  known-folder mapping is asserted through `PROCESSOR_ARCHITEW6432` and `sys.maxsize`.
- The CI matrix covers Python 3.11, 3.12, and 3.13 on `windows-latest` (x64).

## 3. Native tests executed

**None executed on Windows.** The dedicated suite was authored at
`tests/windows/test_increment1_native.py` (29 tests). On the Linux host every test is
skipped with:

```text
Windows-native validation requires a Windows host
```

The suite calls the real Windows APIs through the production modules:

- known folders: `SHGetKnownFolderPath`;
- volume: `GetDriveTypeW`, `GetVolumeInformationW`;
- ACL: `GetNamedSecurityInfoW`, `GetSecurityDescriptorControl/Dacl`,
  `GetAclInformation`, `GetAce`, `ConvertSidToStringSidW`, `LookupAccountNameW`;
- file identity: `CreateFileW`, `GetFileInformationByHandle`;
- reparse: `os.lstat`, `st_file_attributes`, `st_reparse_tag`, `isjunction`;
- process isolation: `subprocess.run` kwargs plus a harmless native launch.

Privilege-dependent tests skip with the exact requirement rather than pretending to pass:

- symlink creation requires Developer Mode or `SeCreateSymbolicLinkPrivilege`;
- volume mount points require administrator rights and a spare volume;
- setting an untrusted owner may require `SeRestorePrivilege`;
- defaulted-DACL and callback/conditional-ACE fixtures require a native helper.

## 4. Exact results

### Linux / mocked results (not native Windows evidence)

```text
.venv/bin/python -m pytest -q
770 passed, 34 skipped

PATH="/tmp/opencode/pwsh:$PATH" .venv/bin/python -m pytest -q
775 passed, 29 skipped

/tmp/opencode/venv311/bin/python -m pytest -q          # 3.11.18, pwsh on PATH
775 passed, 29 skipped

/tmp/opencode/venv312/bin/python -m pytest -q          # 3.12.16, pwsh on PATH
775 passed, 29 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term -q
770 passed, 34 skipped; TOTAL 7547 statements, 801 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
212 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
(no output)
```

The 34 skips without `pwsh` are 5 PowerShell bootstrap tests plus the 29 Windows-native
tests. With `pwsh`, 775 tests pass and the 29 native tests remain skipped on Linux.

### Native Windows results

**Not executed.** The suite is prepared for `windows-latest`; it is not evidence until CI
runs it and the results are recorded.

## 5. ACL and reparse findings

### Code-review findings

- The evaluator is deliberately conservative: it rejects non-fixed or non-NTFS volumes,
  NULL/missing/defaulted DACLs, untrusted owners, unsupported/callback/conditional ACEs,
  write-equivalent ACEs for untrusted principals, dangerous inherit-only ACEs, hard links,
  and reparse attributes.
- The evaluator treats `FILE_ADD_FILE`/`FILE_ADD_SUBDIRECTORY` as dangerous for directories.
  A real `Program Files` ACL that grants append-data to a broad principal would be rejected.
  The native `test_program_files_acl_passes` is the evidence point for this policy; it has
  not run.
- `Path.resolve()` is used only after reparse checks; it is not a trust decision.
- The ACL check is point-in-time; a concurrent descriptor change is not prevented.

### Predicted native ACL defect — CONFIRMED on Windows CI (2026-12-13)

The default `C:\Program Files` DACL commonly contains
`CREATOR OWNER:(OI)(CI)(IO)(F)`. The accepted policy treats `CREATOR OWNER` and
`OWNER RIGHTS` as untrusted for dangerous inherit-only ACEs, so
`test_program_files_acl_passes` may fail on a default Windows installation. This is a
policy-level risk, not a mocked-test failure.

**Confirmed.** GitHub Actions run `48995275868` at `ab153cf` failed both
`test_program_files_acl_passes` and `test_system32_acl_passes` with `S-1-3-0`. The owner
accepted [ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md)
with **Option B** on 2026-12-13. Inherit-only ACEs are now evaluated on children, while
untrusted child creation/replacement/deletion and DACL/owner rights remain denied and
existing children are inspected directly. See
[V1_1_ACL_INHERITANCE_REMEDIATION.md](V1_1_ACL_INHERITANCE_REMEDIATION.md).

Do not weaken the test or add a blanket `CREATOR OWNER` exemption; the accepted policy
contains no such exemption.

> **Follow-up (2026-12-14):** GitHub Actions run `49217682770` at `048d487` still failed the
> native ACL tests. The cause is a materialized `OWNER RIGHTS` (`S-1-3-4`) ACE on the runner
> path, not `CREATOR OWNER`. The evaluator now resolves `OWNER RIGHTS` against the
> descriptor's already-validated owner and never adds it to the trusted SID set;
> `CREATOR OWNER` stays distinct and fail-closed. See
> [V1_1_POST_CI_REMEDIATION_2.md](V1_1_POST_CI_REMEDIATION_2.md). The tests remain real
> assertions; Windows CI has not yet re-run.

The native `test_program_files_acl_passes` and `test_system32_acl_passes` emit a sanitized
ACL report on failure: ACE type, well-known trustee label (unknown principals are
`OTHER-SID`), raw mask, inherit-only/inherited flags, container/object inheritance, whether
the ACE applies to the object or children, and whether it grants effective write-equivalent
access. The report contains no absolute host paths.

### Reparse behavior

- The implementation rejects symlinks, junctions, mount points, app-execution aliases, and
  unknown reparse tags at every component.
- Unit tests exercise symlink, junction/mount-point classification, redirected roots, and
  non-numeric version directories.
- Native junction and symlink tests are prepared; symlink tests may skip without Developer
  Mode. Volume mount points require administrator rights and are recorded as a skip.

## 6. Known-folder results

- On Linux, `known_folder_paths()` returns `{}` and `resolve_known_folder()` returns `None`.
- Unit tests verify the documented GUIDs, WOW64 duplicate-name handling, and that
  `ProgramFiles*` environment values are ignored.
- Native tests for `FOLDERID_ProgramFiles`, `FOLDERID_ProgramFilesX86`, 32-bit Python on
  64-bit Windows, 64-bit Python, and environment redirection are prepared but not run.

## 7. Hard-link results

- Unit tests verify that a link count greater than one is rejected.
- Native tests verify a normal file reports one link, a hard link reports at least two, and
  `os.replace` changes the file identity on the tested filesystem.
- Microsoft documents that `ReplaceFile` can preserve the file ID; the implementation
  combines the ID with size/mtime and treats the residual race as out of scope.
- Filesystem limitations are recorded; a filesystem that preserves the ID causes a skip with
  a note, not a false pass.

## 8. Process-isolation results

- Unit tests mock `subprocess.run` and assert:
  - absolute `args[0]` and explicit `executable=`;
  - `shell=False`;
  - fixed `verify /pa /all <file>` arguments;
  - minimal environment with no `PATH` or `SIGNTOOL_*`;
  - neutral working directory;
  - `stdin=DEVNULL`, `close_fds=True`;
  - 15-second timeout and 1 MiB output cap.
- Native tests repeat the kwargs check on Windows and perform one harmless launch of
  `where.exe`, never `signtool.exe`.
- The planted-executable test still creates no marker.
- No SignTool process is launched by the test suite.

## 9. Authentic SignTool identity evidence

**None collected.** No Windows host and no genuine Windows SDK are available. The following
remain unknown and must not be guessed:

- signer subject and organization;
- issuer and root CA;
- certificate thumbprint or public-key pin;
- EKU and validity expectations;
- timestamp authority;
- certificate rotation across SDK versions;
- matching policy.

A research-only collector is prepared at `scripts/collect_signtool_identity.py`. It:

- locates genuine `signtool.exe` under the OS-known Program Files anchors;
- computes SHA-256;
- calls `WinVerifyTrust` with cache-only retrieval and no UI;
- uses Windows PowerShell `Get-AuthenticodeSignature` for file version, signer, issuer,
  thumbprint, validity, timestamp, and chain data;
- never executes `signtool.exe`;
- refuses to run on non-Windows hosts.

It has not been run. It is not part of the audit path.

## 10. WinVerifyTrust research

The planned non-circular mechanism is:

1. **Verify the executable signature** with `WinVerifyTrust` and
   `WINTRUST_ACTION_GENERIC_VERIFY_V2`; a `WINTRUST_DATA` with `WTD_UI_NONE`,
   `WTD_CHOICE_FILE`, `WTD_STATEACTION_VERIFY`, and `WTD_CACHE_ONLY_URL_RETRIEVAL`.
2. **Retrieve the signer** with `WTHelperProvDataFromStateData` +
   `WTHelperGetProvSignerFromChain`, or a CryptoAPI/CNG certificate query. Microsoft marks
   the WinTrust helpers as possibly altered; the exact path must be verified on Windows.
3. **Validate the expected publisher** against a policy established from genuine evidence:
   chain to a trusted root plus exact subject/organization, a thumbprint allowlist, or a
   publisher-certificate pin. No value is asserted here.
4. **Handle chain failures** by treating any nonzero `WinVerifyTrust` result as untrusted;
   do not map a chain failure to an invalid artifact signature.
5. **Handle timestamp and expiration** by extracting the timestamp and certificate validity;
   an expired certificate with a valid timestamp is different from an expired signature
   without one.
6. **Perform cache-only verification** with `WTD_CACHE_ONLY_URL_RETRIEVAL`; missing cached
   data fails closed. `WTD_REVOKE_NONE` alone does not guarantee zero network retrieval.
7. **Distinguish unavailable information** (no chain, no cache, no signer) from an invalid
   signature; unavailable information means “unverified”, not “invalid”.
8. **Close state correctly** with `WTD_STATEACTION_CLOSE` in a `finally` block, even when
   verification fails.

No native test has demonstrated offline behavior. Do not claim offline operation yet.

## 11. Artifact verification parity analysis

Current invocation: `signtool verify /pa /all <file>`.

| Behavior | Current SignTool | Direct `WinVerifyTrust` |
|---|---|---|
| Embedded signature | Yes | Yes (`WTD_CHOICE_FILE`) |
| Multiple signatures | Yes (`/all`) | Requires `WINTRUST_SIGNATURE_SETTINGS`; otherwise primary only |
| Catalog signatures | **No** — no `/a`, `/ad`, `/as`, `/ag`, or `/c` | Possible with `WTD_CHOICE_CATALOG` and `WINTRUST_CATALOG_INFO`; more complex |
| Catalog lookup | **No** | Would need explicit catalog discovery |
| Revocation | Performed; may use network | Explicit flags, including cache-only |
| Offline | Not guaranteed | Cache-only supported; missing data fails closed |
| Error classification | English text markers; localized output `UNVERIFIED` | Status codes; requires mapping |

**Finding:** the current code does not perform catalog lookup. The task brief’s premise that
it does is incorrect for the current invocation.

**Recommendation:** retain SignTool for artifact verification after both increments pass.
Use `WinVerifyTrust` for Increment 2 host-tool identity. Do not replace SignTool for
artifacts until multiple-signature, signer/timestamp extraction, error mapping, and (if
desired) catalog lookup have a demonstrated equivalent.

## 12. CI results

- Linux CI: the full host-independent suite passes locally as recorded in §4.
- Windows CI: a dedicated step was added to `.github/workflows/ci.yml`:
  `python -m pytest tests/windows -q -rs`, guarded by `runner.os == 'Windows'`.
- A research-only collector step runs `scripts/collect_signtool_identity.py` on Windows with
  `continue-on-error: true` and uploads `signtool-identity-evidence.json` as an artifact. It
  never executes SignTool and does not gate the build.
- The Windows steps have **not run** in this environment.
- The existing `quality` Windows matrix also collects `tests/windows`; the dedicated step
  makes the native validation explicit and reports skips with reasons.
- Tests that require privileges skip with the exact requirement; they are not counted as
  passes.

## 12.1 Knowledge-graph refresh

`graphify update .` exited 0 after the native suite and documentation changes: **2795
nodes, 8284 edges, 210 communities**. A follow-up query resolved
`tests/windows/test_increment1_native.py`, the native test cases, and the evidence collector.
The 2026-12-13 analysis added
[ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md), confirming
the predicted native defect; the re-refresh produced **2821 nodes, 8375 edges, 216
communities**, resolving the proposed-semantics tests and the corrected harness helpers. The
owner then accepted Amendment 1 (Option B); the follow-up implementation and Graphify refresh
are recorded in
[V1_1_ACL_INHERITANCE_REMEDIATION.md](V1_1_ACL_INHERITANCE_REMEDIATION.md). The graph is a
map, not proof; native execution remains the evidence.

## 13. Unverified behavior

- Native known-folder resolution and WOW64 mapping.
- Native fixed/NTFS/removable/network volume behavior.
- Native ACL parsing, owner resolution, NULL/defaulted DACLs, inherited ACEs,
  `FILE_DELETE_CHILD`, and hard links.
- Native symlink, junction, and mount-point rejection.
- Native file-identity behavior across replacement.
- Native child-process environment/cwd/DLL-search behavior.
- Genuine SignTool signer identity, certificate chain, timestamp, and rotation.
- Native `WinVerifyTrust` offline behavior.
- Windows CI execution of the native suite.

## 14. Remaining blockers

1. **No Windows host or genuine Windows SDK** in this environment. Native validation and
   publisher-identity evidence cannot be produced here.
2. **Increment 2 evidence missing.** The expected Microsoft publisher identity (subject,
   issuer, root, thumbprint, rotation) is unknown. Increment 2 remains blocked.
3. **Native ACL policy risk.** The conservative evaluator may reject a real `Program Files`
   ACL that grants append-data to a broad principal, and the default
   `CREATOR OWNER:(OI)(CI)(IO)(F)` ACE may trigger a false rejection. The native
   `test_program_files_acl_passes` will confirm; if it fails, an owner decision is required
   before Increment 1 can be treated as validated.
4. **Native reparse/privilege coverage.** Symlink and mount-point tests may skip without
   Developer Mode or administrator rights.
5. **No native CI run yet.** The Windows step is prepared but unexecuted.
6. **No SignTool execution.** `PUBLISHER_IDENTITY_VERIFIED` remains false; `SIGNTOOL` is
   false; `SigntoolVerifier.from_host` returns `None`; no interim mode or environment bypass
   exists.

## Verdicts

**Increment 1: INCREMENT 1 PARTIALLY VALIDATED — some Windows security behaviors remain
unverified.**

**Increment 2: BLOCKED — no genuine Microsoft SignTool publisher identity evidence is
available; a Windows host and genuine SDK are required.**
