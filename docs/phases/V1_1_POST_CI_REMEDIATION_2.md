# V1.1 Post-CI Remediation 2 — 2026-12-14

- **Trigger:** GitHub Actions run
  [`49217682770`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/49217682770)
  on commit `048d4871badbbccebee52706174f02a90f5c6599`
  (`fix: evaluate Windows ACL inheritance safely`).
- **Branch:** `fix/v1.1-post-review-remediation` (one local commit ahead of `origin/main`).
- **State:** all changes are uncommitted; nothing was committed, amended, pushed, pulled,
  merged, tagged, published, bundled, or re-pinned.
- **Verdict:** `WINDOWS TEST-HARNESS AND OWNER-RIGHTS FIXES COMPLETE — LOCAL TESTS PASS, WINDOWS CI PENDING`

## 1. Scope and trigger

Run `49217682770` failed every Windows quality job at `Tests`:

| Job | Result |
|---|---|
| Ubuntu 3.11 / 3.12 / 3.13 | passed |
| `security gates` | passed |
| `clean-install package` | passed |
| Windows 3.11 | `32 failed, 801 passed, 11 skipped` |
| Windows 3.12 | `34 failed, 799 passed, 11 skipped` |
| Windows 3.13 | `34 failed, 799 passed, 11 skipped` |

The GitHub job logs return HTTP 403 without authentication, and the annotations expose only
the step exit code. The only failure names available were the two native ACL tests
`test_system32_acl_passes` and `test_program_files_acl_passes`; the rest of the failure list
could not be retrieved. The work therefore addressed the two named ACL failures
(**Workstream B**) and the source-level Windows portability defects in the Bash bootstrap
harness (**Workstream A**) that the previous harness record had not covered.

This phase is scoped to:

1. correcting Git Bash path handling in the bootstrap tests without touching production
   cache validation or `SKILL.md`;
2. making the missing-cache test genuinely start without `HOME`/`XDG_CACHE_HOME`;
3. resolving `OWNER RIGHTS` (`S-1-3-4`) contextually in the ACL evaluator;
4. adding the regression matrix for both workstreams;
5. recording local verification and the outstanding Windows evidence.

It does **not** implement SignTool Increment 2, enable SignTool execution, or change report
schema, package version, rule IDs, exit codes, or the skill pin.

## 2. Baseline and branch state

| Item | Value |
|---|---|
| HEAD | `048d4871badbbccebee52706174f02a90f5c6599` |
| Parent | `ab153cf005c683334bd8fbe6134475bca89598bb` |
| Branch | `fix/v1.1-post-review-remediation` |
| Prior remediation base | `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a` |
| Report schema | `1.0` |
| Package / CLI | `1.0.0` |
| Rule catalog | `2026.12.5` |
| Skill pin | `d39dd988efdc314234e1d329e03ffc9346fadc8a` (unchanged) |
| `v1.0.0` tag | `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (untouched) |

The three pre-existing `.obsidian/*` newline modifications were preserved and not edited.

## 3. Diagnosis

### 3.1 OWNER RIGHTS on Windows runner paths

A materialized `OWNER RIGHTS` ACE (`S-1-3-4`) with write-equivalent rights appears on
Windows temporary directories and profile paths. The evaluator treated every ACE trustee as
an ordinary SID: `S-1-3-4` was not in `trusted_sids`, so the dangerous ACE was rejected even
when the inspected object's owner was the runner user and already trusted. That rejects the
stock Windows descriptors the native suite exercises.

`S-1-3-4` is not `CREATOR OWNER` (`S-1-3-0`). It denotes the owner of the descriptor being
evaluated, so it can be resolved only against that descriptor's owner, which
`evaluate_acl` validates before examining any ACE.

### 3.2 Git Bash path handling

Git Bash treats a native `C:\...` value as relative in the bootstrap's `/*` checks. The
harness passed native Windows paths into the Bash bootstrap (`HOME`, `XDG_CACHE_HOME`,
`AUDITOR_BUNDLE_DIR`, `AUDITOR_PYTHON`, `PATH`, script arguments, and interpolated shell
scripts), so cache validation, bundle discovery, and wrapper execution could disagree with
the path the test intended. `PATH` is a semicolon-separated Windows list and must never be
split on `:`.

Git Bash also synthesizes `HOME` at launcher startup when it is absent, so
`env_overrides={"HOME": None}` alone could not make the missing-cache test genuine.

## 4. Workstream A — Git Bash path corrections

All changes are test-only in `tests/integration/test_skill_bootstrap.py`. Production cache
validation, `SKILL.md`, and the bootstrap logic are unchanged.

- Added `_WINDOWS_ABSOLUTE_PATH` and `_to_bash_path(value)`:
  - returns the value unchanged on non-Windows hosts and for genuinely relative values;
  - converts drive-letter (`C:\`, `C:/`) and UNC (`\\`) paths with
    `cygpath -u` through the discovered Bash, with `PATH="/usr/bin:$PATH"` so `cygpath` is
    found even when the test supplies a restricted `PATH`;
  - fails the test if `cygpath` errors or does not return a POSIX absolute path.
- Added `_to_bash_path_list(value)`: splits on `os.pathsep` (`;` on Windows), converts each
  absolute segment, and joins with `:`. It never splits a Windows path list on `:`.
- Applied conversion to `HOME`, `XDG_CACHE_HOME`, `PATH`, `AUDITOR_BUNDLE_DIR`,
  `AUDITOR_PYTHON`, `env_overrides` path values, the temporary bootstrap script argument,
  runner/wrapper script arguments, `_python_shim`, `_fake_python`, `_git_shim`,
  `_shell_command`, `_run_runner`, the wrapper-based sentinel test, the Git-error snippet
  paths, and the offline bundle audit subprocess.
- Kept `cwd` native for `CreateProcess`.
- Kept intentionally relative negative-test values (`relative-home`, `relative-cache`)
  relative: `_to_bash_path` only converts genuine absolute Windows paths, and the tests
  still assert `PROVISION_FAILED code=18`.
- Added a test-only `prelude` parameter to `_run_bootstrap`. The two tests that require both
  cache variables to be absent prefix `unset HOME XDG_CACHE_HOME` to the extracted script,
  so the unset happens after Git Bash initialization and before the bootstrap's cache
  resolution. The assertions (`code=18`, and the preflight blocked-cache payload) are
  unchanged and still require real absence, not a substituted fallback.
- The preflight bundle assertion compares against `_to_bash_path(str(bundle))`, so it holds
  whether the payload reports a POSIX or native-formatted path.

No test was skipped, weakened, or deleted. Every existing bootstrap scenario still runs:
absolute `HOME`/`XDG_CACHE_HOME`, relative `HOME` (accepted) and relative `XDG_CACHE_HOME`
(rejected), both missing, custom bundle directories, executable `AUDITOR_PYTHON` wrappers,
temporary Git remotes, cache containment on resolved paths, offline reuse, tampering,
sanitizer failure, and the real offline bundle audit.

## 5. Workstream B — contextual OWNER RIGHTS

`src/release_doctor/platform/windows_trust.py`:

- Added `CREATOR_OWNER_SID = "S-1-3-0"` and `OWNER_RIGHTS_SID = "S-1-3-4"` as named
  principals. Neither is added to `TRUSTED_ACCOUNT_NAMES` or to any trusted SID set.
- Added `_trustee_is_trusted(ace, owner_sid, trusted_sids)`:
  - `OWNER RIGHTS` → trusted only when `owner_sid` is present and already in
    `trusted_sids`. The owner check in `evaluate_acl` runs before any ACE, so this can never
    rescue an untrusted owner.
  - `CREATOR OWNER` → never trusted here; it has no resolvable identity on the inspected
    object and remains fail-closed.
  - any other SID → trusted only when present in `trusted_sids`.
- Used the helper in both the current-object loop and the inherit-only propagation loop, so
  an inherit-only `OWNER RIGHTS` ACE is skipped (harmless) when the owner is trusted, while
  a malformed inherit-only `CREATOR OWNER` ACE still reaches the no-inheritance-flags
  fail-closed branch.
- Updated the module docstring to state the contextual rule and the unchanged
  `CREATOR OWNER` behavior.

Security analysis:

- **Cannot make an untrusted owner pass.** `evaluate_acl` returns
  `"owner is not a trusted principal"` before iterating ACEs.
- **Cannot hide untrusted child creation.** The object claim evaluates every
  non-inherit-only ACE; a separate untrusted `FILE_ADD_FILE`/`FILE_ADD_SUBDIRECTORY` ACE is
  rejected regardless of any `OWNER RIGHTS` ACE.
- **Cannot globally trust the placeholder.** `S-1-3-4` is never added to the trusted set and
  is resolved only per descriptor.
- **Keeps `CREATOR OWNER` distinct.** `S-1-3-0` remains unresolved and fail-closed; the two
  principals are not merged into one exception.
- **Existing children are still inspected directly.** `inspect_acl_chain` evaluates each
  component's own descriptor, owner, volume, and file identity; the child's materialized
  `OWNER RIGHTS` ACE is resolved against the child's owner.

## 6. Policy boundary and owner-decision status

This change is an implementation refinement inside
[ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) §6.1 item 4
("the materialized owner and DACL are evaluated normally"), not a public policy change:

- the amendment's normative rule that neither principal is added to the trusted SID set is
  preserved literally;
- no blanket exemption is introduced;
- every ADR-0027 objective and fail-closed condition is unchanged;
- Increment 2 stays blocked and no SignTool execution is enabled.

A clarification note was added to Amendment 1 §6.1 item 4 stating that `OWNER RIGHTS` is
resolved contextually against the already-validated owner and that `CREATOR OWNER` remains
unresolved. No new ADR or amendment was required. If a future decision changes the trusted
principal set, the acceptance table, or the SignTool execution gate, it must go through a
new owner-approved amendment.

## 7. Regression test matrix

`tests/unit/platform/test_windows_trust.py` now runs **64 passing cases with no xfail**
(was 55). The ten required behaviors map to:

| # | Required behavior | Test |
|---|---|---|
| 1 | Materialized `OWNER RIGHTS` with a trusted owner passes | `test_owner_rights_is_contextual_to_the_trusted_owner` |
| 2 | `OWNER RIGHTS` never rescues an untrusted owner | `test_owner_rights_never_rescues_an_untrusted_owner` |
| 3 | `OWNER RIGHTS` is not globally trusted; it resolves only through the owner | `test_security_principals_are_not_global_trust_entries` |
| 4 | Inherit-only `OWNER RIGHTS` is harmless unless untrusted child creation exists | `test_owner_rights_inherit_only_without_child_creation_rights_passes`, `test_owner_rights_does_not_mask_untrusted_child_creation` |
| 5 | Existing children are evaluated on their own descriptor | `test_existing_child_with_materialized_owner_rights_passes`, `test_existing_child_owner_rights_does_not_rescue_an_untrusted_owner` |
| 6 | An effective `CREATOR OWNER` ACE stays rejected | `test_effective_creator_owner_stays_rejected` |
| 7 | An inherit-only `CREATOR OWNER` with no inheritance flags fails closed | `test_inherit_only_creator_owner_without_inheritance_flags_fails_closed` |
| 8 | A malformed inherit-only `OWNER RIGHTS` with a trusted owner is harmless | `test_inherit_only_owner_rights_without_inheritance_flags_is_harmless` |
| 9 | `CREATOR OWNER` cannot be resolved even with a trusted owner | `test_security_principals_are_not_global_trust_entries` |
| 10 | `S-1-3-0` and `S-1-3-4` stay distinct and neither is whitelisted | `test_security_principals_are_not_global_trust_entries` |

Existing Amendment 1 cases (stock install-root descriptors, child creation, reparse, volume,
hard link, NULL/defaulted DACL) are unchanged and still pass.

Native coverage in `tests/windows/test_increment1_native.py` grew from 37 to **39 tests**:

- `test_materialized_owner_rights_child_passes` — a child inherits
  `*S-1-3-4:(OI)(CI)(IO)(W)`; the child descriptor materializes it and its own trusted owner
  makes it redundant.
- `test_inherit_only_owner_rights_does_not_hide_untrusted_child_creation` — the same
  placeholder plus `Everyone:(W)` on the parent is rejected on the untrusted `S-1-1-0` ACE.

Both are real assertions; privilege-dependent fixtures keep their explicit skip reasons.

## 8. Files changed (uncommitted)

Production:

- `src/release_doctor/platform/windows_trust.py` — placeholder SIDs, contextual
  `_trustee_is_trusted`, both evaluation loops, module docstring.

Tests:

- `tests/integration/test_skill_bootstrap.py` — `cygpath` path helpers, PATH-list
  conversion, test-only unset prelude, and application to every Bash-bound Windows path.
- `tests/unit/platform/test_windows_trust.py` — OWNER RIGHTS matrix and the ten-behavior
  regression set (64 passing).
- `tests/windows/test_increment1_native.py` — two native OWNER RIGHTS cases (39 tests).

Documentation:

- `docs/phases/V1_1_POST_CI_REMEDIATION_2.md` (this record).
- `docs/adr/ADR-0027-amendment-1-ace-inheritance-semantics.md` — implementation
  clarification note only.
- `docs/SECURITY_MODEL.md`, `docs/ARCHITECTURE.md`, `docs/LIMITATIONS.md`,
  `docs/TEST_STRATEGY.md` — contextual OWNER RIGHTS clarification and updated counts.
- `docs/phases/README.md`, `docs/Home.md`, `docs/status/CURRENT_STATUS.md`,
  `docs/status/NEXT_STEPS.md`, `docs/agent-context.md`, `docs/SESSION_STATE.md`,
  `docs/SESSION_MEMORY.md` — status, links, and handoff.

Not changed: `SKILL.md`, `scripts/verify_engine.py`, `scripts/sanitize_git_error.py`,
`engine-manifest.json`, `schemas/report.schema.json`, rule metadata, policy defaults, exit
codes, the CI matrix, and the engine pin.

## 9. Local verification (Linux only) and security invariants

```text
.venv/bin/python -m pytest -q
811 passed, 44 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 7597 statements, 799 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
216 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
clean
```

Focused evidence: `tests/unit/platform/test_windows_trust.py` → `64 passed`;
`tests/integration/test_skill_bootstrap.py` → `52 passed, 5 skipped` (`pwsh` absent).

The 44 skips are the 39 Windows-native tests and 5 PowerShell bootstrap tests. They are
skips with explicit reasons, not passes. Linux is not Windows evidence.

Security invariants unchanged:

- `PUBLISHER_IDENTITY_VERIFIED` is `False`;
- `SIGNTOOL` capability is unavailable and `SigntoolVerifier.from_host()` cannot return an
  executable verifier;
- no SignTool process runs, and no interim mode or environment bypass exists;
- the planted-executable regression test is retained;
- no ACL or security test was deleted, weakened, or converted to a skip;
- static-only inspection, the no-follow boundary, and the report contract are unchanged.

## 10. Outstanding Windows validation, Graphify, limitations, verdict

**Outstanding Windows validation.** The next GitHub Actions run at the new commit must
execute **all six quality matrix jobs** (Ubuntu and Windows, Python 3.11/3.12/3.13) with no
skipped quality job, no hidden failure, and no weakened assertion. Until then:

- Increment 1 remains **partially validated**;
- the two install-root tests and both new native OWNER RIGHTS cases are **pending**, not
  proven;
- the Bash bootstrap's Windows path behavior is statically corrected and locally exercised
  on Linux only;
- the exact 32/34 failure list from run `49217682770` was never retrievable, so the fixes
  rest on the two named ACL failures plus source-level diagnosis. A new failure with a
  different cause is possible and must be reported honestly rather than assumed fixed.

**Graphify.** `graphify update .` was run after the code and test changes; it exited `0` and
produced **2875 nodes, 8646 edges, and 206 communities**. Follow-up queries resolved
`evaluate_acl`, `_trustee_is_trusted`, `_owner_rights_ace`,
`test_materialized_owner_rights_child_passes`, `_to_bash_path`, `_to_bash_path_list`, and the
native OWNER RIGHTS cases. The graph is a map, not proof.

**Limitations.**

- The ACL check remains point-in-time; a concurrent descriptor change or administrator-level
  attacker can invalidate it.
- Deny precedence is not modelled; a dangerous allow ACE is rejected conservatively.
- `AccessCheck`/`AuthzAccessCheck` are not used; no representative untrusted token exists.
- Git Bash path conversion depends on `cygpath` (part of Git for Windows); a missing
  `cygpath` fails the test loudly instead of silently using a wrong path.
- The runner environment may synthesize `HOME`; the test-only prelude addresses that without
  changing production behavior.
- Increment 2 remains blocked on genuine Microsoft publisher evidence.

**Verdict:** `WINDOWS TEST-HARNESS AND OWNER-RIGHTS FIXES COMPLETE — LOCAL TESTS PASS, WINDOWS CI PENDING`
