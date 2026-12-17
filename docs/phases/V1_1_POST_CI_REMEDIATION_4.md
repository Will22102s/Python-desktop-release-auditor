# V1.1 Post-CI Remediation 4 — 2026-12-15

- **Trigger:** GitHub Actions run
  [`49514199972`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/49514199972)
  (check suite `133844398739`, event `pull_request`) on commit
  `98f9b9d00869eb85bce7a0adff15ff1311e675c7`, which is the PR #1 head and the commit
  that was tested.
- **Branch:** `fix/v1.1-post-review-remediation`.
- **State:** remediation 4 is committed as `c012e8259110e7a00cb9ca3c00da3f3ea86d12f9`;
  the 2026-12-17 follow-up changes are uncommitted. Nothing was amended, tagged, published,
  bundled, or re-pinned.
- **Verdict:** `TEST-HARNESS CORRECTIONS COMPLETE — LINUX TESTS PASS, WINDOWS CI PENDING`
- **Windows CI follow-up (2026-12-17):** run
  [`50001339083`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/50001339083)
  (check suite `135145157543`) at `c012e8259110e7a00cb9ca3c00da3f3ea86d12f9` resolved the
  six failures in section 2 and left one test-harness failure, recorded in section 11.

## 1. Evidence

The GitHub integration available to the remediation author received HTTP 403 when fetching
the job logs; the owner supplied `logs_133844398739.zip`, and an independent connected GitHub
reader subsequently retrieved the decoded job logs. The workflow jobs API (public)
independently confirmed the failing step.

| Job | Result |
|---|---|
| `quality (windows-latest, py3.11 / 3.12 / 3.13)` | failed at `Tests`: **6 failed, 840 passed, 11 skipped** (≈ 200–240 s) |
| `quality (ubuntu-latest, py3.11 / 3.12 / 3.13)` | passed: 818 passed, 39 skipped (≈ 25–32 s) |
| `security gates`, `clean-install package` | passed |

On Windows, Install, Lint, Format check, and Type check passed. The steps after `Tests`
(Windows-native trust tests, SignTool evidence, security invariants, CLI smoke, static-audit
smoke) were skipped because `Tests` failed first.

The same six tests failed on all three Python versions, and the failure text is
identical, so none of the failures is Python-version dependent. All six are in
`tests/integration/test_skill_bootstrap.py`. No test under `tests/windows` failed. Four of
them are listed in the skip summary with their documented reasons, so that file was collected
and executed inside the `Tests` step. This is **not** validation of the dedicated Windows
trust step, which still has to run green on the next workflow run.

## 2. Failures and root causes

| # | Test | Observed | Cause | Confidence |
|---|---|---|---|---|
| 1 | `test_bootstrap_reports_missing_git` | expected exit 10, got 13 (`REPO_UNAVAILABLE`) | `git` was found although PATH held only the test's shim directory | confirmed (git ran) / mechanism below |
| 2 | `test_posix_bootstrap_rejects_a_relative_home` | expected `HOME must be an absolute path`; got `cache path resolves inside the current working directory …/relative-home/.cache/…` | the script saw an absolute, cwd-resolved HOME, not `relative-home` | confirmed (value in log) |
| 3 | `test_posix_bootstrap_reuses_a_custom_xdg_cache_offline` | first run exit 13, `class=UNKNOWN` | **unresolved hypothesis** (not observed): Git for Windows `core.longpaths` is off; staging object path is 260 characters | unresolved until native Windows CI |
| 4–6 | `test_sanitizer_failure_is_fail_closed`, `test_bootstrap_never_prints_raw_git_output`, `test_offline_dns_failure_runs_no_audit_and_writes_no_report` | expected `class=DNS`, got `class=UNKNOWN` | the fake `git` never ran; Git's own `git` did | inferred, not observed; the added marker assertion proves the shim runs on the next run |

### 2.1 Launcher PATH and HOME (failures 1, 2, 4–6)

On Windows `bash` resolves to Git for Windows' `bin\bash.exe`, a 43 KB redirector built
from `git-wrapper.c`, not Bash. Its `setup_environment()` (read from
`git-for-windows/MINGW-packages`, `mingw-w64-git/git-wrapper.c`) sets

`PATH = <root>\<msystem>\bin;<root>\usr\bin;<HOME>\bin;<original PATH>`

`<msystem>` is the lower-cased `MSYSTEM` value compiled into the wrapper (`msystem_bin` in
`git-wrapper.c`). The failed run used Git `2.56.1.windows.2` (from the job log). Git for
Windows moved its 64-bit native toolchain from MINGW64 to UCRT64 in v2.56.0 (release
notes), so on that version the directory is `<root>\ucrt64\bin`; the 2.56.1 portable
distribution contains `ucrt64\bin\git.exe` and no `mingw64\bin\git.exe`. Earlier
versions used `<root>\mingw64\bin`. In both cases the toolchain directory holding `git.exe`
precedes the original PATH.

As a result the directory holding Git's `git.exe` is searched before anything the test
supplies. The wrapper sets HOME only when HOME is unset. The MSYS Bash behind it then normalizes HOME. Both
facts also explain why a PATH in the Python-side environment cannot hide or shadow Git, and
why a relative HOME arrives absolute. In failures 4–6 the real `git` ran instead of the
fake one, which means those tests very likely made real network requests in CI.
The log does not contain Git's stderr (the bootstrap hides it), so the shadowing in
failures 4–6 is inferred, not observed.

### 2.2 Path length (failure 3)

With `GIT_CONFIG_NOSYSTEM=1`, Git for Windows falls back to its compiled default
`core.longpaths=false` (`compat/mingw.c`, `are_long_paths_enabled()`). The bootstrap stages a
clone in `.tmp-<40-hex-sha>.XXXXXX`. On the hosted runner (`tmp_path` is 102 characters) the
longest loose-object path in the staging clone is **259** characters for the passing clone
test (cache `home\.cache`) and **260** for this test (cache `custom-cache`), exactly at the
Windows limit of 259 usable characters. That is the only difference between the two tests.
The hypothesis that the unconverted native `repo_url` was at fault is **not** supported:
`test_bootstrap_clones_the_pinned_revision` passes with the same unconverted URL.

This path-length explanation remains an **unresolved hypothesis** until native Windows CI
confirms it. The strengthened deep-path test proves that the bootstrap's `git fetch`
sequence writes a loose object whose staging path is 262 characters (and whose final path
is 250), and that the subprocess configuration enables `core.longpaths` on Windows, but a
passing Linux test does not prove that path length caused the Windows failure.

## 3. Changes

All changes are test-only, in `tests/integration/test_skill_bootstrap.py`. No production
code, `SKILL.md`, schema, rule metadata, policy default, exit code, CI workflow, or version
was changed.

- `_run_bootstrap(effective_path=…)`: on the Git Bash launcher, PATH is also assigned from
  inside Bash (`export PATH=…` followed by the MSYS tool directory `/usr/bin`, which holds
  the coreutils and no `git`). Existing `path=` behaviour is unchanged for every test that
  does not need it.
- `_git_config_environment()`: Windows-only `GIT_CONFIG_COUNT/KEY_0/VALUE_0` enabling
  `core.longpaths` for the bootstrap and runner subprocesses.
- `_network_git_shim(marker=…)`: the fake `git` records the sub-command it handled, so a test
  can prove the shim ran without printing raw Git output.
- The missing-Git and three DNS tests use `effective_path`; the three DNS tests also assert
  that the shim reached `fetch`.
- The relative-HOME test assigns `HOME` and unsets `XDG_CACHE_HOME` in the test-only
  prelude.

## 4. Regression coverage

New tests (the first three simulate the launcher on POSIX hosts and are skipped on Windows,
where the real launcher is exercised by the tests above):

- `test_effective_path_beats_a_launcher_that_prepends_a_real_git`
- `test_effective_path_hides_git_from_a_launcher_that_prepends_it`
- `test_prelude_delivers_a_relative_home_past_a_launcher_that_absolutizes_it`
- `test_bootstrap_clones_when_its_staging_path_exceeds_the_windows_limit` (runs everywhere;
  staging 262 characters, finished checkout 250). It asserts that at least one loose Git
  object exists in the finished checkout, that its staging path exceeds the 259-character
  Windows limit, that its finished path is within the limit, that the clone succeeded, and
  on Windows that `core.longpaths=true` is configured for the harness subprocess. A local
  fetch of the fixture unpacks into loose objects, so the object was written under the
  staging directory and survived the rename.

Each simulation contains a control run that reproduces the failure. Mutation checks confirmed
the tests fail without the fix (disabling the PATH prelude fails the first two; removing the
HOME prelude fails the third with the exact `code=18 … inside the current working directory`
text from the Windows log).

No pre-existing test was deleted or weakened, and no pre-existing test was converted into a
skip or xfail. Three new POSIX-only launcher simulations use `_POSIX_ONLY` and are
intentionally skipped on native Windows; Windows runs the actual Git Bash launcher through
the Windows integration tests. Exact path equality, origin validation, and return-code
assertions are untouched.

The staging directory component is `.tmp-<40-character SHA>.XXXXXX`: 5 + 40 + 7 = 52
characters. The finished checkout directory is the bare 40-character SHA, so the rename drops
12 characters (`.tmp-` and `.XXXXXX`): 262 - 12 = 250.

## 5. Verification

Linux only (sandbox, run as root). Native Windows was **not** executed.

| Command | Result |
|---|---|
| `pytest -q` | 815 passed, 46 skipped (baseline 813 / 44 plus 4 new tests; two further skips from running as root) |
| `ruff check .` | passed |
| `ruff format --check .` | 218 files already formatted |
| `mypy src` | no issues in 71 source files |
| `python scripts/check_security_invariants.py` | OK |
| `git diff --check` | clean |
| `doctor --version` | `doctor 1.0.0` |

Integration verification (2026-12-17, Linux, non-root user): `pytest -q` → `817 passed,
44 skipped` (the 44 skips are 39 Windows-native and 5 PowerShell; the two
directory-permission tests run when not root, so the count differs from the root sandbox
above by two); focused `test_skill_bootstrap.py` → `58 passed, 5 skipped`; `ruff check .` →
passed; `ruff format --check .` → 218 files already formatted; `mypy src` → no issues in 71
source files; `python scripts/check_security_invariants.py` → OK; `doctor --version` →
`doctor 1.0.0`; `git diff --check` → clean; packaging/branding documentation-link tests →
41 passed. Native Windows was **not** executed.

## 6. Remaining limitations

- Failure 3's cause (path length) is an **unresolved hypothesis** and the shadowing in
  failures 4–6 is inferred. The next Windows run decides. The deep-path regression proves
  the loose-object/staging-path boundary locally, not the Windows failure mechanism. If
  failure 3 persists, capture Git's own stderr first.
- The Windows `Tests` step takes 200–240 s against 25–32 s on Linux. The harness spawns
  `bash -c cygpath` once per PATH entry for every conversion; a single `cygpath -up` call
  would remove most of it. Not changed here (out of scope).
- Observation for a future bootstrap revision, not changed: the staging directory name
  embeds the 40-character SHA plus a 7-character suffix, which leaves little path budget
  on Windows. Changing it alters `SKILL.md` and needs separate approval.
- The Windows-native trust step, SignTool evidence, security-invariant, and smoke steps have
  not run since the previous remediation and must run green.

## 7. Next action

Review and commit the working-tree changes, push, and obtain a fresh run. Acceptance is all
six quality jobs, including the dedicated Windows-native trust step, green; Linux results
are not Windows evidence.

## 8. Constraints

No inspected code was executed. SignTool stays disabled, `PUBLISHER_IDENTITY_VERIFIED`
remains `False`, and ACL and trust requirements were not touched. `SKILL.md` pin
`d39dd988efdc314234e1d329e03ffc9346fadc8a`, the Agensi bundle, schema, catalog, defaults,
CI matrix, package version, exit codes, and the `v1.0.0` tag are unchanged.

## 9. Review corrections (2026-12-15)

An independent review of the first version of this record required two corrections, both
documentation only in that review (the test logic and assertions were not changed then):

- The launcher PATH description named `mingw64\bin`. It now uses `<msystem>\bin` and
  identifies `ucrt64` for the Git version in the failed run (section 2.1).
- The finished-checkout length was given as 255 (only the 7-character suffix was
  subtracted). The correct value is 250, because the 5-character `.tmp-` prefix is also
  dropped on rename (section 4 and the test comment).

## 10. Integration review corrections (2026-12-17)

The patch was integrated onto the current branch tip by a second reviewer, with four
corrections; production code, `SKILL.md`, and the published bootstrap were not changed:

- **Skip documentation (Correction A).** The earlier statement "No test was deleted,
  weakened, skipped, or xfailed" was inaccurate. No pre-existing test was deleted or
  weakened and none was converted into a skip or xfail; the three new `_POSIX_ONLY`
  launcher simulations are intentionally skipped on native Windows, where the actual Git
  Bash launcher is exercised by the Windows integration tests (section 4).
- **Persistent context (Correction B).** `docs/SESSION_MEMORY.md` and
  `docs/agent-context.md` now record remediation 4 as the current uncommitted work on the
  `98f9b9d` base, with remediation 3 preserved as historical context.
- **Job-log access (Correction C).** The evidence wording no longer implies that GitHub
  universally restricts log downloads to repository administrators: the remediation
  author's GitHub integration received HTTP 403, the owner supplied the log archive, and an
  independent connected GitHub reader retrieved the decoded job logs (section 1).
- **Deep-path regression (Correction D).** The test now asserts that the fetch wrote at
  least one loose object, that its staging path exceeds 259 characters (262), that its
  final checkout path is within the limit (250), that the bootstrap succeeded, and, on
  Windows, that `core.longpaths=true` is configured for the harness subprocess. The
  original failure cause remains an unresolved hypothesis until native Windows CI confirms
  it (sections 2.2 and 6).

## 11. Windows CI follow-up (2026-12-17)

- **Trigger:** GitHub Actions run
  [`50001339083`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/50001339083)
  (check suite `135145157543`, event `pull_request`) on commit
  `c012e8259110e7a00cb9ca3c00da3f3ea86d12f9`, the pushed branch head.
- **Result:** Ubuntu 3.11–3.13 (`822 passed, 39 skipped`), `security gates`, and
  `clean-install package` passed. All three Windows quality jobs reported `846 passed,
  14 skipped, 1 failed`. The six failures from run `49514199972` are resolved.
- **Remaining failure:** `tests/integration/test_skill_bootstrap.py::test_bootstrap_never_prints_raw_git_output`
  failed identically on Python 3.11, 3.12, and 3.13. The fake `git` marker proves the shim
  ran and reached `fetch`; the bootstrap returned `13` and classified the error as
  `class=DNS`; only the `[redacted]` assertion failed.
- **Root cause:** the restricted harness environment sets the synthetic `HOME` and
  `XDG_CACHE_HOME` for Git Bash but omitted `USERPROFILE`, `HOMEDRIVE`, and `HOMEPATH`.
  Native Windows Python's `Path.home()` ignores `HOME` and resolves `USERPROFILE` (or
  `HOMEDRIVE` + `HOMEPATH`). The embedded sanitizer's `home = str(Path.home())` therefore
  raised `RuntimeError`; the sanitizer failed closed, `sanitize_git_error()` returned empty,
  and the bootstrap printed the generic `class=DNS` line without `git said: …`. The test
  expects the sanitized `[redacted]` detail.
- **Correction (test-only):** `_bootstrap_environment()` now owns the subprocess environment.
  `_native_profile_environment()` preserves `USERPROFILE`, `HOMEDRIVE`, and `HOMEPATH` from
  the parent on Windows in native form; the synthetic `HOME`/`XDG_CACHE_HOME` are unchanged.
  `env_overrides` is still applied last.
- **Regression:** `test_bootstrap_environment_resolves_a_native_home` runs the exact
  `_bootstrap_environment()` result through native `sys.executable` and asserts
  `Path.home()` resolves. On Windows it asserts a native drive path and equality with
  `USERPROFILE`; everywhere it asserts the synthetic `HOME`/`XDG_CACHE_HOME` survive.
  `test_bootstrap_never_prints_raw_git_output` is unchanged.
- **Scope:** no `SKILL.md`, `scripts/sanitize_git_error.py`, `src/`, bundle, pin, schema,
  catalog, policy, exit code, package version, CI matrix, tag, or SignTool change. SignTool
  remains disabled and `PUBLISHER_IDENTITY_VERIFIED` remains false.
- **Access note:** the GitHub integration available for this follow-up exposes repository,
  commit, and pull-request tools but no Actions log endpoint; the public run page confirms
  the failed Windows jobs, and the exact per-test evidence above comes from the owner's run
  record. The decoded job logs were not retrieved by this session.

## 12. Follow-up verification (2026-12-17)

Linux, non-root user (`uid 1000`); native Windows was **not** executed.

| Command | Result |
|---|---|
| `pytest tests/integration/test_skill_bootstrap.py -q` | 59 passed, 5 skipped (was 58 passed, 5 skipped) |
| `pytest -q` | 818 passed, 44 skipped (39 Windows-native + 5 PowerShell) |
| `ruff check .` | passed |
| `ruff format --check .` | 218 files already formatted |
| `mypy src` | no issues in 71 source files |
| `python scripts/check_security_invariants.py` | OK (71 source files) |
| `doctor --version` | `doctor 1.0.0` |
| `git diff --check` | clean |

The focused related tests (sanitizer redaction/fail-closed, raw-Git-output suppression,
offline DNS failure, relative HOME, custom XDG cache, deep-path clone, and the new
environment test) passed: 8 passed. The 44 skips are 39 Windows-native tests and 5
PowerShell tests (`pwsh` is absent). Linux is not Windows evidence; V1.1 remains
`NOT READY` until a fresh workflow run passes all six quality jobs and the Windows-native
steps execute successfully.

Graphify: `graphify update .` exited `0` and produced **2904 nodes, 8689 edges, and 215
communities**; follow-up queries resolved `_native_profile_environment`,
`_bootstrap_environment`, and `test_bootstrap_environment_resolves_a_native_home`.
`graphify-out/` remains gitignored and separate from the documentation.
