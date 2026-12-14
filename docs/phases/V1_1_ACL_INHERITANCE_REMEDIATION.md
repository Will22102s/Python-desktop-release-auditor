# V1.1 ACL Inheritance Remediation — 2026-12-13

> **Follow-up (2026-12-14).** The next Windows CI run (`49217682770` at `048d487`) still
> failed the native ACL tests, this time because of a materialized `OWNER RIGHTS`
> (`S-1-3-4`) ACE on the runner path. The evaluator now resolves `OWNER RIGHTS` against the
> descriptor's already-validated owner; `CREATOR OWNER` remains distinct and fail-closed.
> The unit count below (55) and the "Windows CI pending" statements are superseded by
> [V1_1_POST_CI_REMEDIATION_2.md](V1_1_POST_CI_REMEDIATION_2.md), which records 64 unit
> cases, 39 native tests, and the current pending status.

- **Trigger:** native Windows CI failures `test_system32_acl_passes` and
  `test_program_files_acl_passes` in GitHub Actions run `48995275868` at
  `ab153cf005c683334bd8fbe6134475bca89598bb`.
- **Decision:** [ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md)
  **Accepted** by the owner on 2026-12-13 — **Option B** (inheritance-aware evaluation with
  child inspection; no blanket `CREATOR OWNER` exemption).
- **Branch:** `fix/v1.1-post-review-remediation`, one local commit ahead of `origin/main`.
- **State:** all changes are uncommitted; nothing was committed, amended, pushed, pulled,
  merged, tagged, published, or uploaded.
- **Verdict:** `ACL POLICY IMPLEMENTED — LOCAL TESTS PASS, WINDOWS CI PENDING`

This record covers the accepted policy, the evaluator change, the child-inspection review, the
regression tests, the harness correction status, and the exact verification evidence. It does
not claim Windows execution; Linux is not Windows evidence.

## 1. Scope and trigger

The first native Windows CI execution of ADR-0027 Increment 1 failed every Windows job
(`39 failed, 754 passed, 11 skipped` on Python 3.11, 3.12, and 3.13). Two failures were ACL
policy, not harness: a stock `C:\Program Files` and `C:\Windows\System32` DACL contains

```text
CREATOR OWNER:(OI)(CI)(IO)(F)   (S-1-3-0, ACE flags 0x0B, mask 0x001F01FF)
```

The accepted evaluator rejected any dangerous `INHERIT_ONLY_ACE` for an untrusted principal
on a directory, so both install roots were rejected. The other 37 failures were test-harness
defects (command-line length, POSIX script executed on Windows, deep PowerShell cache path,
and one fixture using an incomplete trusted-owner set); those were corrected separately in
[V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md](V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md) and remain in
force.

This phase is scoped to:

1. recording the owner's acceptance of Amendment 1;
2. implementing inheritance-aware evaluation without weakening the trust boundary;
3. confirming every existing child on the trusted path is inspected as its own object;
4. adding and converting the regression tests;
5. re-running the local verification set and refreshing Graphify.

It does **not** implement Increment 2, enable SignTool execution, or change report schema,
package version, rule IDs, exit codes, or the `SKILL.md` pin.

## 2. Baseline and branch state

| Item | Value |
|---|---|
| HEAD | `ab153cf005c683334bd8fbe6134475bca89598bb` |
| Branch | `fix/v1.1-post-review-remediation` |
| Base commit referenced by ADR-0027 | `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a` |
| Prior native verdict | Increment 1 partially validated; Increment 2 blocked |
| Report schema | `1.0` |
| Package / CLI | `1.0.0` |
| Rule catalog | `2026.12.5` |
| Skill pin | `d39dd988efdc314234e1d329e03ffc9346fadc8a` (unchanged) |

The 19 pre-existing uncommitted entries (`.obsidian/*` plus the prior harness and
documentation work) were preserved. Nothing was reset, rebased, or discarded.

## 3. Windows inheritance semantics — verified behavior

The model was established from Microsoft Learn before changing production code
([Well-known SIDs](https://learn.microsoft.com/en-us/windows/win32/secauthz/well-known-sids),
[ACE inheritance rules](https://learn.microsoft.com/en-us/windows/win32/secauthz/ace-inheritance-rules),
[File security and access rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights),
[How DACLs control access](https://learn.microsoft.com/en-us/windows/win32/secauthz/how-dacls-control-access-to-an-object)).

| Question | Established behavior | Status |
|---|---|---|
| Does `INHERIT_ONLY_ACE` grant access to the storing object? | No. It is not an effective ACE on that object; it is inherited by children. | Verified |
| When is `CREATOR OWNER` replaced? | When an inheritable ACE is inherited by a newly created child, the placeholder becomes the child creator's SID. It is not replaced on the parent. | Verified |
| What creates a child file/subdirectory? | `FILE_ADD_FILE` (`FILE_WRITE_DATA`) / `FILE_ADD_SUBDIRECTORY` (`FILE_APPEND_DATA`) on the parent directory. `FILE_DELETE_CHILD` allows deleting/replacing a child. | Verified |
| Does the parent DACL authorize access to an existing child? | No, except inheritance and `FILE_DELETE_CHILD`; the child is authorized by its own descriptor. | Verified |
| `OI`/`CI`/`IO`/`NO_PROPAGATE_INHERIT` | `OI` inherits to files, `CI` to subdirectories, `IO` marks the ACE inherit-only, `NO_PROPAGATE_INHERIT` stops further propagation below the immediate child. | Verified |
| Explicit vs inherited ACEs | Both appear in the object's DACL; an inherited ACE materialized on a child is no longer inherit-only. | Verified |
| Deny/allow ordering | Deny ACEs are evaluated before allow ACEs by Windows. | Assumed; the evaluator remains deliberately conservative and does not rely on deny precedence to mask a dangerous allow ACE. |
| Generic right mapping | `GENERIC_ALL/WRITE/READ/EXECUTE` map to concrete file rights at access-check time; the mapping is not stored in the ACE. | Verified; the evaluator expands it explicitly. |
| `AccessCheck` / `AuthzAccessCheck` | Require a representative token or per-SID context; they do not model an arbitrary untrusted user without that input. | Verified as unsuitable as the primary gate; not used. |

The evaluator distinguishes three claims:

- **(A) current object** — non-inherit-only allow ACEs effective on the object;
- **(B) future children** — inheritable ACEs, meaningful only when an untrusted principal can
  create or replace a child;
- **(C) existing children** — each path component and the executable are inspected on their
  own descriptor and owner.

## 4. Owner decision

The owner accepted Amendment 1 with **Option B** on 2026-12-13. Option A (strict rejection of
all dangerous inherit-only ACEs) was rejected because it makes stock Windows installation
roots unusable and permanently blocks publisher-identity work on a normal host.

The acceptance explicitly requires:

- inheritance-aware evaluation with child inspection;
- preservation of every ADR-0027 objective and fail-closed condition;
- **no blanket `CREATOR OWNER`/`OWNER RIGHTS` exemption** — those SIDs are placeholders and
  are never added to the trusted set;
- no change to the parent ADR's objectives;
- no interim SignTool execution and no Increment 2 implementation.

## 5. Evaluator design

`evaluate_acl` in
[platform/windows_trust.py](../../src/release_doctor/platform/windows_trust.py) now evaluates:

1. **Current-object claim.** Skip `INHERIT_ONLY` ACEs. For every non-inherit-only allow ACE
   whose trustee is not trusted, expand generic rights and test against the object's dangerous
   mask. On a directory, if the mask includes `FILE_ADD_FILE`, `FILE_ADD_SUBDIRECTORY`, or
   `FILE_DELETE_CHILD`, the failure states that the principal can create or replace children.
2. **Propagation claim.** A dangerous `INHERIT_ONLY` allow ACE is not a reason to reject the
   storing object. It becomes effective on the child and is evaluated there because every
   child component is inspected independently. A dangerous inherit-only allow ACE with no
   inheritance flag cannot reach any child; because its semantics are unresolved, it fails
   closed.
3. **Unchanged fail-closed set.** NULL/missing/defaulted DACL, unsupported/conditional ACEs,
   unresolved trusted SIDs, untrusted owner, unavailable descriptor/volume/file facts,
   non-fixed or non-NTFS volume, reparse point, hard link, and API failure all still fail.

The evaluator still does not resolve deny precedence; a dangerous allow ACE for an untrusted
principal is rejected even if a deny ACE might override it. This is deliberate.

## 6. Implementation — `platform/windows_trust.py`

- Added the concrete file rights (`FILE_READ_DATA`, `FILE_EXECUTE`, `READ_CONTROL`,
  `SYNCHRONIZE`, generic read/execute/all) and the inheritance flags
  (`OBJECT_INHERIT_ACE`, `CONTAINER_INHERIT_ACE`, `NO_PROPAGATE_INHERIT_ACE`).
- Added `CHILD_CREATION_MASK = FILE_WRITE_DATA | FILE_APPEND_DATA | FILE_DELETE_CHILD`.
- Added `_expand_generic_rights()` so generic access bits are expanded to concrete file rights
  before the danger test.
- Added `_is_inheritable()` and split the evaluator into the current-object claim and the
  propagation claim.
- Kept `CREATOR OWNER` (`S-1-3-0`) and `OWNER RIGHTS` (`S-1-3-4`) out of the trusted set; there
  is no special case that trusts them.
- Kept `inspect_acl_chain` evaluating each entry with its own descriptor, volume, and file
  identity, so inheritance is read from the child's actual descriptor, never inferred from the
  parent's ACE list.

## 7. Implementation — `parsing/authenticode.py` child inspection

No production change was required: discovery already validates every path component and the
candidate with separate `inspect_acl_chain` calls:

- OS-known anchor (`ProgramFiles`, `ProgramFiles(x86)`);
- `Windows Kits`;
- SDK major (`10` or `8.1`);
- `bin`;
- version directory;
- architecture directory (`x64`/`x86`/`arm64`);
- `signtool.exe` itself.

Because each component is evaluated as its own object, an inherited `CREATOR OWNER` ACE that
materialized dangerous rights on a child, or an untrusted child owner, is rejected there. The
confinement checks (direct-child, containment, reparse rejection, exclude roots, PE machine
match, re-resolution before launch) are unchanged.

## 8. Regression test matrix

`tests/unit/platform/test_windows_trust.py` now runs **55 passing cases with no xfail**. The
three previous strict `xfail` cases are now ordinary passing tests. No case was converted to a
skip. The matrix covers:

| Case | Expected |
|---|---|
| Clean ACL with trusted write access only | pass |
| Everyone / Users write | reject |
| `WRITE_DAC`, `WRITE_OWNER`, `DELETE` | reject |
| `FILE_DELETE_CHILD` on a directory | reject |
| Trusted principal write | pass |
| NULL, missing, defaulted DACL | reject |
| Untrusted owner | reject |
| Unsupported ACE | reject |
| Inherit-only ACE without inheritance flags | reject (fail closed) |
| Inherit-only dangerous ACE on a file | pass (not effective on the file) |
| Standard Program Files ACL (`CREATOR OWNER:(OI)(CI)(IO)(F)`) | pass |
| Standard System32 ACL | pass |
| Inherit-only `CREATOR OWNER`, no untrusted creation rights | pass |
| Inherit-only `OWNER RIGHTS`, no untrusted creation rights | pass |
| `CREATOR OWNER` + untrusted `FILE_ADD_FILE` | reject |
| `CREATOR OWNER` + untrusted `FILE_ADD_SUBDIRECTORY` | reject |
| Untrusted `FILE_ADD_SUBDIRECTORY` | reject |
| Direct `Everyone` write on a directory | reject |
| Inheritable dangerous ACE with `OI`/`OI+IO`, `CI`/`CI+IO`, no creation rights | pass |
| `NO_PROPAGATE_INHERIT` on the parent | pass |
| `NO_PROPAGATE_INHERIT` materialized on a child | reject |
| Dangerous allow ACE explicit vs inherited | reject both |
| Deny ACE plus dangerous allow ACE | reject (no precedence reliance) |
| `GENERIC_ALL` / `GENERIC_WRITE` on a file | reject |
| `GENERIC_READ` / `GENERIC_EXECUTE` | pass |
| `GENERIC_ALL` on a directory | reject as child creation |
| Everyone / Users / Authenticated Users / Anonymous Logon write | reject |
| Unresolved trusted SIDs | reject |
| Existing child with trusted owner | pass |
| Existing child with dangerous effective permissions | reject |
| Existing child with inherited dangerous ACE | reject |
| Existing child ACL unreadable | reject |
| Existing child with untrusted owner | reject |
| Dangerous child after a clean parent in the chain | reject on the child |
| Non-fixed volume / non-persistent ACL volume | reject |
| Hard link / reparse attribute | reject |

Existing Phase 2–8 tests were preserved. The planted-executable regression test and the
`CANDIDATE_REJECTED_UNTRUSTED` distinction are unchanged.

## 9. Native Windows test suite

`tests/windows/test_increment1_native.py` keeps `test_system32_acl_passes` and
`test_program_files_acl_passes` as **real assertions**, not skips. New native cases exercise:

- the stock `CREATOR OWNER` ACE is inherit-only with `OI`/`CI`;
- an inherit-only `Everyone` write ACE does not reject the parent when no creation right
  exists;
- `Everyone` `(OI)(CI)(W)` child-creation rights reject;
- an existing child with a trusted owner passes;
- an existing child with dangerous effective or inherited permissions rejects;
- an existing child with a NULL DACL or unavailable ACL rejects.

Privilege-dependent fixtures skip with the exact requirement and are never counted as passes.
The suite is skipped on Linux (`Windows-native validation requires a Windows host`).

## 10. Test-harness corrections carried forward

The prior harness corrections are unchanged and still apply:

- Bash bootstrap writes the 35,098-character block to a temporary `.sh` file outside the
  cache (WinError 206), preserving env/cwd/output/timeout and cleaning up in `finally`;
- POSIX runner/wrapper execution routes through Git Bash on Windows via `_shell_command`
  with `shell=False` (WinError 193);
- the PowerShell clone uses a short `RUNNER_TEMP` cache root (`.git/hooks` path length);
- all POSIX shims/scripts are written as UTF-8 bytes with LF endings;
- the writable-directory and `FILE_DELETE_CHILD` fixtures use `_trusted_including_owner`, so
  the actual owner is trusted and the `Everyone` ACE triggers the intended rejection.

`SKILL.md` is not modified. The lineage pin is unchanged.

## 11. CI matrix and Windows evidence status

`.github/workflows/ci.yml` already runs `quality` on `ubuntu-latest` and `windows-latest`
across Python 3.11, 3.12, and 3.13, plus the dedicated `python -m pytest tests/windows -q -rs`
step on Windows. No matrix change was required.

**Windows CI has not been re-run since the ACL change.** Native execution, the two install-root
assertions, and the new native cases are therefore **pending**, not proven. Linux results are
not Windows evidence. The five PowerShell execution tests also skip locally because `pwsh` is
absent.

## 12. Security invariants and non-goals

- `PUBLISHER_IDENTITY_VERIFIED` is `False`.
- `SIGNTOOL` remains unavailable; `SigntoolVerifier.from_host()` cannot return an executable
  verifier.
- No SignTool process is launched by production code, tests, or the identity collector.
- No interim execution mode, environment bypass, or `PATH`/project/artifact discovery exists.
- The planted-executable regression test is retained.
- No ACL/security test was deleted or weakened to make the change pass; the evaluator change
  is what flips the former xfail results.
- Increment 2 (Microsoft publisher identity via `WinVerifyTrust`) is **not implemented**.
- Report schema `1.0`, package/CLI `1.0.0`, rule catalog `2026.12.5`, exit codes `0|1|2|3`, and
  the skill pin are unchanged.

## 13. Verification evidence (Linux only)

```text
.venv/bin/python -m pytest -q
802 passed, 42 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term -q
TOTAL 7589 statements, 800 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
215 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
clean
```

The 42 skips are 37 Windows-native tests and 5 PowerShell bootstrap tests (`pwsh` absent on
this host). The exact command output is re-run and recorded before this record is reported as
complete; any drift must be corrected here rather than claimed as passing.

## 14. Documentation sync, Graphify, limitations, verdict

**Documentation synchronized:** ADR-0027 Amendment 1 (Accepted), ADR-0027 §7.2.1/§7.2.3/
§7.2.4 and acceptance test 13, `docs/adr/README.md`, `docs/DECISIONS.md`, `docs/Home.md`,
`docs/SECURITY_MODEL.md`, `docs/ARCHITECTURE.md`, `docs/LIMITATIONS.md`,
`docs/TEST_STRATEGY.md`, `docs/phases/V1_1_WINDOWS_TRUST_VALIDATION.md`,
`docs/phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md`, `docs/phases/README.md`,
`docs/status/CURRENT_STATUS.md`, `docs/status/NEXT_STEPS.md`, `docs/agent-context.md`,
`docs/SESSION_STATE.md`, and `docs/SESSION_MEMORY.md`.

**Graphify:** `graphify update .` was run after the evaluator and test changes; it exited `0`
and the graph now has **2854 nodes, 8547 edges, 216 communities**. Follow-up queries resolved
`evaluate_acl`, `inspect_acl_chain`, the inheritance helpers, `_creator_owner_ace`,
`_trusted_including_owner`, `_validate_directory_chain`, and the new unit/native test cases.
The graph is a map, not proof.

**Limitations:**

- Windows-native execution has not been re-run; all Windows claims remain CI or Windows-host
  evidence.
- The ACL check remains point-in-time; a concurrent descriptor change or an administrator-level
  attacker can invalidate it. This is unchanged.
- Deny precedence is not modelled; a dangerous allow ACE is rejected conservatively.
- `AccessCheck`/`AuthzAccessCheck` are not used as the primary gate; no representative
  untrusted token exists.
- Generic right mapping covers the documented file-object bit mappings used here; exotic
  resource-manager rights are outside scope.
- Increment 2 remains blocked on genuine Microsoft publisher evidence.

**Verdict:** `ACL POLICY IMPLEMENTED — LOCAL TESTS PASS, WINDOWS CI PENDING`
