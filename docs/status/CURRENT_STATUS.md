# Current Status

- **Verified:** 2026-12-17 (post-CI remediation 4 Windows follow-up: native Windows profile
  variables for the embedded sanitizer in the restricted test environment; Linux verified,
  Windows CI re-run pending) and 2026-12-17 (post-CI remediation 4 integration: Git Bash
  launcher PATH/HOME handling, fake-`git` execution proof, and long-path staging clone;
  Linux verified, Windows CI re-run pending) and 2026-12-15 (post-CI remediation 3: bootstrap script placement, native
  sentinel reconstruction, host-independent ACL-backend test, and clone-origin normalization;
  Windows CI re-run pending) and 2026-12-14 (post-CI remediation 2: Git Bash path harness and
  contextual `OWNER RIGHTS`; Windows CI re-run pending) and 2026-12-13 (ACL inheritance
  remediation; ADR-0027 Amendment 1 accepted and Option B implemented) and 2026-12-12
  (ADR-0027 accepted; SignTool Increment 1 implemented; V1.1 post-review remediation; V1.1
  Phase 4 target coverage and policy; Phase 3, Phase 2, Phase 1, and Phase 0 records
  preserved below)
- **Branch:** `fix/v1.1-post-review-remediation` (from `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`)
- **Baseline commit:** `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a` (V1.1 review candidate);
  the branch now carries local commits `ab153cf` (post-review remediation and trust
  validation), `048d487` (ACL inheritance), `f16d2d2` (post-CI remediation 2), `08928de`
  (status/handoff record), and `98f9b9d` (post-CI remediation 3; the PR #1 head tested by run
  `49514199972`), `e5221da` (status/handoff sync), and `c012e82` (post-CI remediation 4
  harness; the branch head tested by run `50001339083`), plus uncommitted follow-up changes.
  The branch exists on `origin` at `c012e82`; only the follow-up changes are local. Nothing
  has been tagged or published from these commits.
- **Phase:** Phases 0–6 and 8 complete; Phase 7 deferred (V1.1). V1 is feature-complete and
  release-prepared as `1.0.0`. The annotated `v1.0.0` tag exists at
  `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (created 2026-12-05, mirrored on `origin`, with
  a published GitHub Release); it predates the product rebranding and every V1.1 change, so
  it is not a V1.1 artifact. Do not reuse or move that tag; see
  [[phases/V1_1_FINALIZATION_REPORT]]. V1.1 Phase 0 planning,
  Phase 1 correctness fixes, Phase 2 provisioning hardening, Phase 3 coverage-aware artifact
  inspection, and Phase 4 target coverage/policy are complete. ADR-0025 and ADR-0026 are
  accepted (2026-12-11); ADR-0027 is accepted (2026-12-12) and Increment 1 is implemented.
  The post-review remediation and SignTool Increment 1 are complete in local commits on the
  branch; Increment 2 is blocked, so SignTool remains unavailable. The V1.1 release remains
  `NOT READY` (remote CI red, Windows-native and real-Authenticode evidence absent,
  Increment 2 blocked, and no post-remediation pin or release).

> This page records what was verified in the repository, not what is planned. Planned work
> lives in [[NEXT_STEPS]] and [[phases/V1_1_ROADMAP]].

## Windows CI follow-up to remediation 4 (2026-12-17)

- **Status:** implemented and **uncommitted**; a fresh Windows CI run is **pending**. V1.1
  stays `NOT READY`.
- **Trigger:** run `50001339083` (check suite `135145157543`) at
  `c012e8259110e7a00cb9ca3c00da3f3ea86d12f9`. Ubuntu 3.11–3.13 (`822 passed, 39 skipped`),
  `security gates`, and `clean-install package` passed. All three Windows jobs reported
  `846 passed, 14 skipped, 1 failed`; the six failures from `49514199972` are resolved.
- **Remaining failure:** `test_bootstrap_never_prints_raw_git_output` on Python 3.11–3.13.
  The fake `git` marker proves the shim reached `fetch`, the return code was `13`, and the
  error class was `DNS`; only the `[redacted]` assertion failed.
- **Cause:** the restricted harness environment replaced `HOME` but omitted `USERPROFILE`,
  `HOMEDRIVE`, and `HOMEPATH`. Native Windows Python's `Path.home()` ignores `HOME`, so the
  embedded sanitizer raised `RuntimeError`, failed closed, and produced no detail.
- **Correction (test-only):** `_bootstrap_environment()` preserves the native profile
  variables on Windows in native form while keeping the synthetic `HOME`/`XDG_CACHE_HOME`
  for Git Bash; `env_overrides` still applies last. New regression
  `test_bootstrap_environment_resolves_a_native_home`; the existing sanitizer and DNS tests
  are unchanged.
- **Local verification:** `818 passed, 44 skipped` (39 Windows-native + 5 PowerShell);
  focused bootstrap module `59 passed, 5 skipped`; Ruff check/format clean (218 files); Mypy
  clean (71 source files); security invariants OK; `doctor 1.0.0`; `git diff --check` clean.
- **Outstanding:** commit, push, and a fresh Windows run. All six quality jobs must pass,
  including the Windows-native trust step; Linux is not Windows evidence. Record:
  [[phases/V1_1_POST_CI_REMEDIATION_4]] §11–§12.

## Post-CI remediation 4 (2026-12-15)

- **Status:** committed as `c012e82`; the six failures recorded here were resolved by run
  `50001339083`, which left one sanitizer-detail failure now fixed in the uncommitted
  follow-up (see above). A fresh Windows run is pending and the V1.1 verdict stays
  `NOT READY`.
- **Trigger:** GitHub Actions run `49514199972` (check suite `133844398739`, event
  `pull_request`) at commit `98f9b9d00869eb85bce7a0adff15ff1311e675c7`, the tested PR head.
  Ubuntu 3.11–3.13, `security gates`, and `clean-install package` passed. All three Windows
  quality jobs failed at `Tests` with `6 failed, 840 passed, 11 skipped`, identical on Python
  3.11, 3.12, and 3.13. The GitHub integration used by the remediation author received HTTP
  403 for the job logs; the owner supplied the log archive, and an independent connected
  GitHub reader subsequently retrieved the decoded job logs. The public jobs API confirmed
  the failing step.
- **The six Windows failures** (all `tests/integration/test_skill_bootstrap.py`):
  `test_bootstrap_reports_missing_git` (exit 13, expected 10),
  `test_posix_bootstrap_rejects_a_relative_home` (cwd-resolved path instead of the
  absolute-HOME message),
  `test_posix_bootstrap_reuses_a_custom_xdg_cache_offline` (fetch failed, `class=UNKNOWN`),
  and `test_sanitizer_failure_is_fail_closed`, `test_bootstrap_never_prints_raw_git_output`,
  `test_offline_dns_failure_runs_no_audit_and_writes_no_report` (`class=UNKNOWN`, expected
  `class=DNS`). No `tests/windows` test failed, but the dedicated Windows-native trust step,
  SignTool evidence, security-invariant, and smoke steps were skipped because `Tests`
  failed first.
- **Causes.** Confirmed or very likely: on Windows `bash` is Git for Windows' launcher
  (`git-wrapper.c`), which prepends `<root>\<msystem>\bin;<root>\usr\bin;<HOME>\bin;`
  (`ucrt64` on Git `2.56.1.windows.2`, the version in the failed run) to PATH, so Git's own
  `git` preceded the test directory and the fake `git`, and a relative HOME reached the script
  already absolute. Unresolved hypothesis, not observed: `core.longpaths` is off (system
  config disabled), and the staging clone's deepest object path is 259 characters in the
  passing clone test and 260 in the failing one.
- **Changes (test-only, `tests/integration/test_skill_bootstrap.py`).** `effective_path=` sets
  PATH from inside Bash; the relative-HOME test assigns HOME in the test-only prelude; the fake
  `git` records a marker and the DNS tests assert it reached `fetch`; Windows subprocesses set
  `core.longpaths` through `GIT_CONFIG_*`. No production code, `SKILL.md`, schema, catalog,
  policy default, exit code, CI workflow, or version changed.
- **Tests:** four new regression tests (three POSIX launcher simulations with failure controls,
  one deep-path clone test); the module is `57 passed, 6 skipped` as root (`58 passed, 5
  skipped` as non-root; the extra skip is a directory-permission test that does not run as
  root). No pre-existing test was deleted or weakened, and none was converted into a skip or
  xfail. Three new POSIX-only launcher simulations are intentionally skipped on native
  Windows; Windows runs the actual Git Bash launcher through the Windows integration tests.
- **Local verification:** `815 passed, 46 skipped` in the remediation sandbox (Linux, root;
  39 native-Windows, 5 PowerShell, 2 root-only permission checks); `817 passed, 44 skipped`
  in the integration run (Linux, non-root); coverage `89%` (7597 statements, 799 missed);
  Ruff check/format clean (218 files); Mypy clean (71 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean.
- **Outstanding:** review, commit, push, and a fresh Windows CI run. All six quality matrix
  jobs on Python 3.11–3.13 must pass, including the dedicated Windows-native trust step; Linux
  results are not Windows evidence. SignTool stays disabled and publisher identity unverified.
  Record: [[phases/V1_1_POST_CI_REMEDIATION_4]].

## Post-CI remediation 3 (2026-12-15)

- **Trigger:** GitHub Actions run `49286276576` at commit
  `08928de88678423cd1cc6894f8c879758dfb51ef`. Ubuntu, security, and package jobs passed;
  all three Windows quality jobs failed at `Tests`. The GitHub integration used at the time
  received HTTP 403 for job logs and annotations exposed only the step exit code, so the
  exact failure list was unavailable.
- **Issue A — bootstrap script placement (test-only).** `_run_bootstrap()` now creates the
  temporary `.sh` file with `tempfile.mkstemp(..., dir=home)` in the native `home` directory,
  resolves it, converts the native path with `_to_bash_path`, and writes LF bytes. Git Bash
  can open the same file Windows created even when `TMP`/`TEMP` contain POSIX paths.
  Regression: `test_bootstrap_script_is_readable_from_bash`.
- **Issue B — sentinel reconstruction (test-only).** The collision wrapper records only the
  sentinel basename; `_recorded_sentinel_path` validates it and joins it to the native
  `repos` directory instead of passing a `/c/...` value to Windows `Path()`. The original
  “do not delete” assertion and the contents check are unchanged. Regression:
  `test_recorded_sentinel_path_is_reconstructed_inside_repos`.
- **Issue C — host-independent ACL-backend test.** The test now monkeypatches
  `release_doctor.parsing.authenticode.default_backend` to return `None`, so it tests the
  missing-backend path on every host. Production backend selection is unchanged. The reported
  3.12/3.13-versus-3.11 split is **not explained**: logs were unavailable, the test is
  host-dependent on every Windows version, and the only version-sensitive branch found is
  `os.path.isjunction` (3.12+), which is not proven to change this result.
- **Issue 5 — local-clone origin assertion.** Added `_from_bash_path()` (`cygpath -w`) and
  compare the cloned origin and the temporary remote in one canonical native form. The
  bootstrap’s own origin check is unchanged; the assertion still requires the same remote.
- **Tests:** `tests/integration/test_skill_bootstrap.py` → `54 passed, 5 skipped` (was 52
  passed, 5 skipped); `tests/unit/parsing/test_authenticode.py` → `44 passed`. No test was
  deleted, weakened, or converted to a skip.
- **Commit:** `98f9b9d` (`test: harden Windows bootstrap integration harness`; 11 files, 575
  insertions, 52 deletions; the unrelated `.obsidian/*` newline-only changes were excluded).
- **Local verification:** `813 passed, 44 skipped`; coverage `89%` (7597 statements, 799
  missed); Ruff check/format clean (217 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 44 skips are 39
  native-Windows and 5 PowerShell (`pwsh` absent).
- **Outstanding:** a new Windows CI run is justified and must pass all six quality matrix
  jobs on Python 3.11–3.13. Increment 1 remains **partially validated**; Linux results are
  not Windows evidence. Record: [[phases/V1_1_POST_CI_REMEDIATION_3]].

## Post-CI remediation 2 (2026-12-14)

- **Trigger:** GitHub Actions run `49217682770` at commit
  `048d4871badbbccebee52706174f02a90f5c6599`. Ubuntu, security, and package jobs passed;
  Windows 3.11 reported `32 failed, 801 passed, 11 skipped`, and Windows 3.12/3.13 reported
  `34 failed, 799 passed, 11 skipped`. Job logs return HTTP 403; only the two named native
  ACL failures were available, plus source-level diagnosis.
- **Workstream A — Git Bash path harness (test-only).** The bootstrap tests now convert each
  genuine absolute Windows path with `cygpath -u` and convert a Windows `PATH` list
  segment-by-segment from `;` to `:`. Relative negative-test values stay relative, `cwd`
  stays native, and the missing-cache test uses a test-only shell prelude to unset
  `HOME`/`XDG_CACHE_HOME` after Git Bash startup. Production cache validation and `SKILL.md`
  are unchanged.
- **Workstream B — contextual `OWNER RIGHTS`.** `platform/windows_trust.py` resolves
  `S-1-3-4` against the descriptor's already-validated owner and never adds it to the trusted
  SID set. `S-1-3-0` (`CREATOR OWNER`) stays distinct and fail-closed. An `OWNER RIGHTS` ACE
  cannot rescue an untrusted owner or mask untrusted child creation; existing children are
  still inspected on their own descriptors. This implements Amendment 1 §6.1 item 4 and is
  not a public policy change.
- **Tests:** the unit file runs `64 passed` with no xfail (was 55) and the native suite has
  `39` tests (was 37). The two new native cases cover a materialized `OWNER RIGHTS` child and
  an inherit-only `OWNER RIGHTS` ACE that does not hide untrusted creation. No test was
  deleted, weakened, or converted to a skip.
- **Local verification:** `811 passed, 44 skipped`; coverage `89%` (7597 statements, 799
  missed); Ruff check/format clean (216 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 44 skips are 39
  native-Windows and 5 PowerShell (`pwsh` absent).
- **Outstanding:** the next Windows CI run must execute all six quality matrix jobs and pass
  on Python 3.11–3.13. Increment 1 remains **partially validated**; Linux results are not
  Windows evidence. Record: [[phases/V1_1_POST_CI_REMEDIATION_2]].

## ACL inheritance remediation (2026-12-13)

- **Trigger:** GitHub Actions run `48995275868` at commit `ab153cf005c683334bd8fbe6134475bca89598bb`.
  Every Windows Python job (3.11, 3.12, 3.13) reported `39 failed, 754 passed, 11 skipped`;
  Ubuntu, security gates, and the clean-install package job passed.
- **Decision:** the owner accepted
  [ADR-0027 Amendment 1](../adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) with
  **Option B** on 2026-12-13. Amendment 1 amends ADR-0027 §7.2.3/§7.2.4 and acceptance test 13
  only; every ADR-0027 objective and other fail-closed condition is unchanged. There is **no**
  blanket `CREATOR OWNER`/`OWNER RIGHTS` exemption.
- **Evaluator change (committed as `048d487`):** `platform/windows_trust.py` now evaluates the current
  object (non-inherit-only ACEs) separately from child propagation. An `INHERIT_ONLY` ACE is
  not effective on the storing object; it is evaluated on the child, which
  `inspect_acl_chain` already inspects as its own object. A directory is rejected if an
  untrusted principal can create, replace, delete, re-permission, or take ownership of a
  child. Generic rights are expanded; a dangerous inherit-only ACE with no inheritance flag
  fails closed. `parsing/authenticode.py` already inspects every path component and the
  executable, so it needed no change.
- **Tests:** the three former strict `xfail` cases are now normal passing tests; the unit file
  runs `55 passed` with no xfail. Native install-root assertions and new child/inheritance
  cases remain real assertions. No test was deleted, weakened, or converted to a skip.
- **Harness fixes retained:** temporary `.sh` bootstrap (WinError 206), Git Bash for POSIX
  runners (WinError 193), short `RUNNER_TEMP` PowerShell cache root, LF UTF-8 scripts, and the
  trusted-owner fixture.
- **Policy and invariants:** `PUBLISHER_IDENTITY_VERIFIED` remains false, `SIGNTOOL` remains
  unavailable, no SignTool process runs, and the planted-executable test is retained.
- **Local verification:** `802 passed, 42 skipped`; coverage `89%` (7589 statements, 800
  missed); Ruff check/format clean (215 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 42 skips are 37 native-Windows
  and 5 PowerShell (`pwsh` absent).
- **Outstanding:** re-run Windows CI on 3.11–3.13. Native execution has not been re-verified,
  so Increment 1 remains **partially validated**. Record:
  [[phases/V1_1_ACL_INHERITANCE_REMEDIATION]]. Prior harness record:
  [[phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION]].

## Prior Windows CI failure remediation (2026-12-13, harness only)

- Harness fixes (temporary `.sh` bootstrap, Git Bash runner invocation, short PowerShell cache
  root, LF scripts, trusted-owner fixture) were recorded before the ACL decision. See
  [[phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION]] and the section above.

## V1.1 SignTool trust implementation (2026-12-12)

- **Decision:** ADR-0027 accepted by the owner on 2026-12-12. Interim execution is **not**
  permitted in V1.1.
- **Increment 1 — complete and locally verified.** OS-known Program Files discovery
  (`SHGetKnownFolderPath`), no `ProgramFiles*` environment trust; fixed NTFS volume and
  ACL/owner/ACE validation; symlink/junction/mount-point/unknown-reparse rejection at every
  component; direct-child containment; minimal child environment; neutral working directory;
  explicit absolute invocation. New modules: `platform/known_folders.py` and
  `platform/windows_trust.py`.
- **Increment 2 — blocked.** The expected Microsoft publisher identity (subject, issuer,
  root, thumbprint, rotation) has not been established from reliable evidence. No
  `WinVerifyTrust` call is wired into execution, `PUBLISHER_IDENTITY_VERIFIED` is false,
  `SIGNTOOL` is false, and `SEC-006`–`SEC-010` remain
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` when an embedded signature is present.
- **Verification:** `770 passed, 34 skipped` (5 PowerShell + 29 native-Windows skips);
  `775 passed, 29 skipped` with `pwsh`; `775 passed, 29 skipped` on Python 3.11.18 and
  3.12.16 with `pwsh`; coverage `89%` (7547 statements, 801 missed); Ruff check/format clean
  (212 files); Mypy clean (71 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean.
- **Windows-native validation:** the native suite (`tests/windows/test_increment1_native.py`,
  39 tests since the 2026-12-14 OWNER RIGHTS cases; 29 at this increment) is authored and a
  `windows-latest` step was added to
  `.github/workflows/ci.yml`. It has **not run** on a Windows host in this environment, so
  Increment 1 is **partially validated**. Real SDK discovery, ACL/junction/mount-point
  rejection, `WinVerifyTrust` identity, valid/invalid/unsigned/tampered artifacts,
  32/64-bit Python, PowerShell 5.1/7, and network-disabled verification remain outstanding.
- **Publisher evidence:** none; `scripts/collect_signtool_identity.py` is prepared to inspect
  a genuine SDK without executing SignTool, but no Windows host or genuine SDK is available.
  Increment 2 is **blocked**.
- **Release:** V1.1 remains `NOT READY`. Full records:
  [[phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION]] and
  [[phases/V1_1_WINDOWS_TRUST_VALIDATION]].

## V1.1 post-review remediation (2026-12-12)

- **Status:** complete in local commit `ab153cf` on
  `fix/v1.1-post-review-remediation`; review candidate `61dae3d`. Full record:
  [[phases/V1_1_POST_REVIEW_REMEDIATION]].
- **P1 arbitrary execution fixed.** SignTool discovery now uses OS-known Program Files
  anchors, fixed-volume/NTFS and ACL validation, reparse rejection, component containment,
  and process isolation (ADR-0027 Increment 1). It never uses `ProgramFiles*`, `PATH`, the
  current directory, the project, or the artifact. Increment 2 (publisher identity) is
  blocked, so no SignTool execution occurs and the planted-`signtool` reproduction reports
  `SEC-006`–`SEC-010` `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- **P2 non-Windows and output classification fixed.** A non-Windows host never runs a
  same-named tool. Only recognized failure markers produce `INVALID`; unrecognized or
  localized output is `UNVERIFIED` and leaves `SEC-007`/`SEC-008` skipped. Recognized
  success and rejection still drive `PASSED` and `CRITICAL`.
- **P3 artifact error semantics fixed.** A fatal artifact root error now makes the security
  checks `ERROR` with the root cause; the artifact and security modules contribute one
  deduplicated `SYS-003`. A bounded partial inventory stays
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the specific skipped-entry or scan-error reason,
  and visible positive evidence is still reported.
- **P4 CI evidence remains inconclusive.** All six `quality` jobs in run `48973202504` fail
  only at `Tests`; logs return HTTP 403 and annotations expose only exit code 1. The
  candidate tree passes locally on Python 3.11/3.12/3.13, in a depth-1 tagless clone, in a
  fresh latest-dependency virtual environment, and with `pwsh` 7.4.6. SignTool cannot
  explain the Ubuntu failures. Two bootstrap tests were hardened for Windows/root
  portability, but the remote cause is not established.
- **Also fixed:** `setuptools.setup(...)` attribute-call detection in `setup.py`; the stale
  README runtime-smoke statement. The dead `EngineStatus.FAILED` CLI branch and the
  `CAPABILITY_UNAVAILABLE` reuse for partial inventories were confirmed and left unchanged.
- **Verification (after the ADR-0027 Increment 1 tests and native suite):** `770 passed,
  34 skipped` (5 PowerShell + 29 native-Windows skips); `775 passed, 29 skipped` with
  `pwsh`; `775 passed, 29 skipped` on Python 3.11.18 and 3.12.16 with `pwsh`; coverage
  `89%` (7547 statements, 801 missed); Ruff check/format clean (212 files); Mypy clean
  (71 source files); security invariants OK; `doctor 1.0.0`; `git diff --check` clean.
- **Not done:** commit, push, tag, publish, bundle rebuild, pin update, ADR, or
  Windows-native/Authenticode execution.

## V1.1 Phase 4 target coverage and policy (2026-12-12)

- **Status:** complete; ADR-0026 accepted 2026-12-11 (owner option 1). Static inspection
  only; no target code, installer, or artifact execution. Report schema `1.0`, package/CLI
  `1.0.0`, exit-code meanings, default `fail_on`, and `--allow-incomplete` semantics are
  unchanged. Rule catalog is now `2026.12.5`.
- **Validated coverage:** `platform/targets.py` defines `VALIDATED_TARGET_OSES` (Windows)
  and the two helpers `target_is_outside_validated_coverage()` and
  `target_coverage_gap()`.
- **Unknown and non-Windows targets are coverage gaps:** `engine/runner.py` marks
  completeness `PARTIAL`, readiness adds the reason to `coverage_gaps`, and the default
  policy fails. An explicit `--target linux-x64` on a healthy Windows fixture no longer
  reaches `READY_FOR_MANUAL_VALIDATION`; a target-less audit likewise exits `1`.
- **`PROJ-012`:** new `HIGH`/`WARNING`/confidence `HIGH` rule for an explicit or inferred
  non-Windows target ("Target is outside validated release coverage"). An unknown target
  keeps the existing `PROJ-009` `MEDIUM` finding; no `PROJ-012` is invented without a known
  OS.
- **Windows behavior and rule-level applicability are unchanged.** A Windows target
  produces no target-coverage gap and no `PROJ-012`; rule-level target mismatch stays
  `NOT_APPLICABLE` (ADR-0007 is amended only at the audit claim level).
- **`--allow-incomplete` honesty:** it can pass the policy for a non-Windows/unknown audit
  but completeness stays `PARTIAL` and readiness stays `REVIEW_REQUIRED`.
- **CLI:** `doctor audit` prints a `Coverage gaps:` list after readiness.
- **Fixture:** `tests/fixtures/projects/linux_classifier/` (inferred Linux target).
- **Verification:** `696 passed, 5 skipped`; coverage `92%` (6930 statements, 578 missed);
  Ruff check/format clean (200 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell execution
  tests (`pwsh` is absent on this Linux host).
- **Graphify:** `graphify update .` exited `0` (2519 nodes, 7406 edges, 205 communities);
  follow-up queries resolved `target_coverage_gap`,
  `target_is_outside_validated_coverage`, `PROJ-012`, and the Phase 4 tests.
- **Not done:** commit, push, publish, or a new tag. The rebuilt bundle is a local unreleased
  artifact recording `source_tree: "modified"` at pin `d39dd98`. Windows/PowerShell,
  Python 3.11/3.12, and Authenticode execution remain CI evidence.

## V1.1 Phase 3 coverage-aware artifact inspection (2026-12-11)

- **Status:** complete; ADR-0025 accepted. Static inspection only, no diagnostic-rule ID,
  report-schema, readiness, policy, package-version, or engine-pin change. Phase 4 was
  implemented later under ADR-0026 (see the Phase 4 section).
- **No-follow boundary preserved:** skipped symlinked files/directories are never opened,
  resolved, or traversed. `ArtifactInventory` now exposes `skipped_entries` and
  `scan_errors` separately, plus `partial` and `incomplete_reason`.
- **Partial inventory is usable:** the artifacts module no longer returns
  `_artifact_error_module` for a non-fatal incomplete inventory. Visible positive evidence
  (wrong architecture, non-PE executable, invalid runtime DLL, development artifact, large
  file, nested layout) is reported normally; absence-based conclusions become
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the incomplete reason. `ART-005` requires a
  complete inventory even for positive `INFO` findings. `NOT_APPLICABLE` is used only on a
  complete inventory, so a not-visible main executable on a partial inventory is `SKIPPED`.
- **`SYS-003` unchanged for genuine failures:** a root that cannot be read, a stat/read
  failure, malformed PE data, and an exhausted depth/count/size bound keep
  `SYS-003`/`ERROR`. A benign skipped symlink does not.
- **Security:** `SEC-004`/`SEC-005` scan visible artifact files; clean results require a
  complete inventory. `SEC-001`–`SEC-003` report visible hits but clean results require the
  project scan and artifact inventory to be complete. `SEC-006`–`SEC-010` use strict main
  selection on a partial inventory (no "only visible executable" fallback), so a
  positively identified visible unsigned executable still produces `SEC-006`.
- **Completeness/readiness/policy:** `PARTIAL`/`REVIEW_REQUIRED`, default policy `FAIL`,
  exit `1`, and `--allow-incomplete` behavior are unchanged; a partial audit never reports
  `READY`.
- **Stable contract:** report schema `1.0`, rule catalog `2026.12.4`, package `1.0.0`, rule
  IDs, severities, confidences, statuses, and skip reasons are unchanged.
- **Tests:** symlinked file/directory, expected-executable symlink, external target,
  visible secret/database/debug evidence, unsigned and wrong-architecture visible
  executables, invalid runtime DLL, missing Qt plugin, empty-directory suppression, nested
  layout, max-file/max-total-byte limits, empty artifact, and a clean complete artifact.
- **Verification:** `675 passed, 5 skipped`; coverage `92%` (6910 statements, 579 missed);
  Ruff check/format clean (198 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`. The five skips are the PowerShell execution tests (`pwsh` is absent on
  this Linux host). Windows/PowerShell behavior is static-test and CI evidence, not local
  execution proof.
- **Bundle:** rebuilt from the combined uncommitted working tree with
  `scripts/build_agensi_bundle.py --force --allow-dirty`: 126 files, 1,265,979 bytes,
  `source_tree: "modified"`, engine `1.0.0`, pin `d39dd98`. `scripts/verify_engine.py`
  exited `0`; no `__pycache__`/`.pyc` files are present.
- **Graphify:** `graphify update .` exited `0` and produced 2487 nodes, 7343 edges, and 188
  communities; follow-up queries resolved `ArtifactInventory`, `incomplete_reason`,
  `_skipped_absence`, `_record_scan_errors`, and the new `test_partial_artifact_*` cases.

## V1.1 Phase 2 provisioning environment hardening (2026-12-10)

- **Status:** complete; static inspection only, no diagnostic-rule, report-schema, readiness,
  policy, package-version, or engine-pin change. Phase 3 was not started.
- **POSIX cache resolution:** an absolute `XDG_CACHE_HOME` is preferred, then an absolute
  `HOME` plus `.cache`, then `python-desktop-release-auditor`. Empty variables are treated
  as unset; relative paths, control characters, non-directory entries, locations inside the
  current working directory (unless it is the home directory), and unwritable existing
  parents are refused with `PROVISION_FAILED code=18` before any directory is created. The
  former raw `HOME: unbound variable` failure is gone. A project under the home directory
  cannot smuggle the cache into itself: only `cwd == HOME` is allowed when the cache resolves
  under the current directory, and POSIX/PowerShell regression tests cover the case.
- **Windows cache resolution:** an absolute `LOCALAPPDATA` is preferred, then
  `%USERPROFILE%\AppData\Local`. The POSIX-style `$HOME/.local/share` fallback was removed.
  Relative or unresolved locations are refused with `code=18`; bundle discovery only uses
  absolute `APPDATA`/`HOME` roots.
- **Interpreter diagnostics:** `code=11` reports every candidate name (`AUDITOR_PYTHON`,
  `python3`, `python` / `py -3`, `python`), the readable version, resolved path, support
  status, and whether `AUDITOR_PYTHON` was supplied and rejected. Discovery never executes
  project code and never installs Python or dependencies.
- **Preflight:** `AUDITOR_PREFLIGHT=1` prints one machine-readable JSON object and exits `0`
  without cloning, fetching, creating the cache, executing inspected code, or writing a
  report. It covers OS/shell, Python candidates and selection, Git, cache validation, bundle
  availability, network requirement, and the expected provisioning failure code. It is
  diagnostic only, not an audit result.
- **Preserved contract:** pin `d39dd988efdc314234e1d329e03ffc9346fadc8a`, fixed origin,
  per-revision cache, bundle manifest verification, runner revalidation, and provisioning
  codes `10`–`17` keep their existing meanings; `18` is the only new provisioning code and
  runner failures remain `20`. Audit exit codes remain `0|1|2|3`.
- **Bundle:** rebuilt under `dist/agensi-bundle/python-desktop-release-auditor/` from the
  uncommitted working tree with `--allow-dirty`; the manifest records `source_tree:
  modified`, `engine_revision=d39dd988efdc314234e1d329e03ffc9346fadc8a`, engine `1.0.0`,
  125 files, and 1,231,868 bytes. The canonical `SKILL.md` is byte-identical, no
  `__pycache__`/`.pyc` files are present, and the extracted ZIP passed
  `scripts/verify_engine.py`.
- **Verification:** `659 passed, 5 skipped`; coverage `92%` (6832 statements, 567 missed);
  Ruff check/format clean (197 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`. The five skips are the PowerShell execution tests (`pwsh` is absent on
  this Linux host). Windows/PowerShell behavior is static-test and CI evidence, not local
  execution proof.
- **Offline/bundle evidence:** a bundle provisioned from the final extracted ZIP printed
  `ENGINE_READY (bundled)`, the generated runner printed `doctor 1.0.0`, and an audit wrote
  a JSON report that validates against `schemas/report.schema.json` (tool catalog
  `2026.12.4`, readiness `REVIEW_REQUIRED`, completeness `PARTIAL`). Preflight with a valid
  bundle/cache returned `status=ready`, `network_required=false`, and exit `0`; preflight
  with no cache location returned `status=blocked`, `expected_failure_code=18`, and exit
  `0`. A relative `XDG_CACHE_HOME` and a cache inside a project under the home directory
  each exited `18`; an empty `PATH` exited `11` and listed both missing Python candidates.

## V1.1 Phase 1 correctness fixes (2026-12-09)

- **Status:** complete; static inspection only, no schema or readiness change, no Phase 2
  work started at that point.
- **Dependency support distributions:** `PySide6-Essentials` satisfies `DEP-001` for the
  `PySide6` import; `PyQt6-Qt6`/`PyQt6-sip` never satisfy a missing `PyQt6` binding but are
  treated as used for `DEP-002` only when `PyQt6` is imported. Unused support packages
  still report `DEP-002`; same-line findings remain distinct.
- **`ART-003`:** requires a nonzero, parseable PE DLL named `python3.dll`,
  `python3<digits>.dll`, or a debug variant. Zero-byte, malformed, and unrelated names such
  as `pythoncom.dll` are `WARNING`; no-DLL and one-file behavior is unchanged.
- **Packager detection:** bounded `setup.py` AST imports and canonical `cx_Freeze`/`py2exe`
  options are detected without execution. Unsupported packagers produce
  `SYS-005`/`UNSUPPORTED_PACKAGER` and no false `PROJ-008`; the audit remains incomplete and
  exits `1`. A project without a recognized packager still reports `PROJ-008`.
- **`RES-003`:** title/description now state “not covered by statically visible PyInstaller
  datas” and document the `--add-data`/build-script limitation. The finding still fires for
  a static-spec miss.
- **Provenance docs:** `docs/RELEASING.md` and `SKILL.md` distinguish `engine_revision` from
  wrapper hashes.
- **Rule catalog:** `2026.12.4`. Report schema remains `1.0`.
- **Verification:** `644 passed, 1 skipped` (`pwsh` absent); coverage `92%` (6832
  statements, 567 missed); Ruff check/format clean; Mypy clean (69 source files); security
  invariants OK; `doctor 1.0.0`; Phase 1 JSON reports validated against
  `schemas/report.schema.json`.
- **Not rebuilt at that time:** `dist/agensi-bundle/` still recorded the prior catalog;
  Phase 2 later rebuilt and verified it (see the Phase 2 section). Windows/PowerShell,
  Python 3.11/3.12, and a real marketplace upload remain CI or Windows-host evidence.

## V1.1 Phase 0 planning (2026-12-08)

- **Status:** planning complete; no production code, package version, report schema, or
  release artifact changed.
- **Baseline:** `main` at `e5f902c`; `doctor 1.0.0`; rule catalog `2026.12.3`; report schema
  `1.0`.
- **Verification:** `626 passed, 1 skipped`; coverage `92%` (6784 statements, 574 missed);
  Ruff check/format clean; Mypy clean (69 source files); security invariants OK.
- **Confirmed defects (reproduced):** artifact symlink abort and security cascade; `ART-003`
  zero-byte/`pythoncom.dll` false pass; `PySide6-Essentials` `DEP-001`/`DEP-002` and PyQt6
  support-distribution `DEP-002` false positives; canonical `setup.py` `cx_Freeze`/`py2exe`
  detection gap; misleading `RES-003` title when `--add-data` is in a build script; POSIX
  provisioning `HOME`/relative-cache handling.
- **Likely defects needing an ADR:** explicit non-Windows target can reach
  `READY_FOR_MANUAL_VALIDATION`; unknown target is `REVIEW_REQUIRED` but the default policy
  exits `0`.
- **Feature candidates, not V1.1 defects:** Qt GUI library coverage, installer signature
  checks, AppImage/py2app/build-system detection.
- **Plan:** [[phases/V1_1_ROADMAP]] defines four remediation phases plus deferred feature
  candidates; Phase 1 has exact acceptance criteria.
- **Environment limits:** Windows/PowerShell execution, SignTool/Authenticode, Python
  3.11/3.12, and a real Agensi marketplace upload were not executed on this Linux host.

## Phase status

| Phase | Status | Record |
|---|---|---|
| 0 — Foundation & Architecture | ✅ Complete (2026-11-30) | [[phases/PHASE-0-FOUNDATION]] |
| 1 — Core Engine & CLI | ✅ Complete (2026-11-30) | [[phases/PHASE-1-ENGINE-CLI]] |
| 2 — Fingerprinting & Dependencies | ✅ Complete (2026-11-30) | [[phases/PHASE-2-FINGERPRINT-DEPENDENCIES]] |
| 3 — Resources & Paths | ✅ Complete (2026-12-03) | [[phases/PHASE-3-RESOURCES-PATHS]] |
| 4 — Framework & Artifacts | ✅ Complete (2026-12-03) | [[phases/PHASE-4-FRAMEWORK-ARTIFACTS]] |
| 5 — Security & Installer | ✅ Complete (2026-12-04) | [[phases/PHASE-5-SECURITY-INSTALLER]] |
| 6 — Reporting & CI/CD | ✅ Complete (2026-12-05) | [[phases/PHASE_06]] |
| 7 — Runtime Smoke Test (V1.1) | ⬜ Deferred | [[PHASE_ROADMAP]] |
| 8 — Hardening & SKILL.md | ✅ Complete (2026-12-05) | [[phases/PHASE_08]] |
| V1.1 Phase 0 — Upgrade planning | ✅ Complete (2026-12-08) | [[phases/V1_1_ROADMAP]] |
| V1.1 Phase 1 — Correctness fixes | ✅ Complete (2026-12-09) | [[phases/V1_1_ROADMAP]] |
| V1.1 Phase 2 — Provisioning hardening | ✅ Complete (2026-12-10) | [[phases/V1_1_ROADMAP]] |
| V1.1 Phase 3 — Coverage-aware artifact inspection | ✅ Complete (2026-12-11) | [[phases/V1_1_ROADMAP]] |
| V1.1 Phase 4 — Target coverage and policy | ✅ Complete (2026-12-12) | [[phases/V1_1_ROADMAP]] |

## What exists in the code

- Installable `python-desktop-release-doctor` package, `doctor` console script, and
  `python -m release_doctor`.
- Immutable domain models, stable enums, deterministic finding IDs.
- `DiagnosticModule` protocol, duplicate-safe registry, deterministic runner, isolation.
- Readiness and release-policy evaluators; the CLI applies policy to every audit.
- Production registry: exactly `fingerprint`, `dependencies`, `resources`, `framework`,
  `artifacts`, `installer`, and `security`.
- Fingerprint: name, version, Python requirement, local interpreter, framework +
  alternatives, packager/mode, dependency manager, build backend, ranked entry points,
  evidence/confidence, bounded scan metadata, conflicts, ambiguities, target inference.
- Dependencies: declared vs imported dependencies, dynamic imports, PyInstaller
  hidden-import candidates, platform markers, dev leakage, unpinned dependencies,
  metadata inconsistencies, native-extension notices.
- Resources: AST resource references, explicit path-resolution bases, missing literal
  files, working-directory assumptions, PyInstaller `datas` coverage, one-file
  `sys._MEIPASS` writes, external config escapes, absolute development paths, and dynamic
  path observations (`RES-001`–`RES-007`).
- Framework: Qt platform/core/image plugins, plugin paths, QML, translations, Tkinter
  Tcl/Tk data, icons, themes, Flet build/pack detection, assets, and extension warnings
  (`QT-001`–`QT-006`, `TK-001`–`TK-003`, `FLET-001`–`FLET-003`).
- Artifacts: expected executable, PE machine/subsystem, runtime DLL, development
  artifacts, empty directories, large files, Windows version metadata, and layout checks
  (`ART-001`–`ART-008`).
- Security: private-key blocks, credential/environment files, provider tokens and
  credential-shaped assignments, release databases and debug artifacts, static
  certificate-table inspection, capability-gated Authenticode verification, signer and
  timestamp checks, and SmartScreen guidance (`SEC-001`–`SEC-011`).
- Installer: Inno Setup protected-location, user-data, overwrite, uninstall, version, and
  privilege-mode checks plus NSIS/WiX/MSI detection (`INST-001`–`INST-008`).
- Redaction: `PatternRedactor` replaces private-key blocks, provider tokens, and
  credential-shaped assignments with fixed markers. Secrets are never hashed or echoed.
- Reporting: authoritative JSON (`release-doctor-report.json`), Markdown release checklist
  (`release-checklist.md`), and self-contained HTML executive report
  (`release-doctor-report.html`). JSON, Markdown, and HTML are renderings of the same
  evaluated `DoctorReport`; they do not recompute findings.
- Artifact manifest: deterministic sorted paths, sizes, SHA-256, explicit completeness;
  written as `artifact-manifest.json` when `--artifact` is supplied and output is enabled;
  the report `artifacts` summary is populated from it.
- Configuration: `release-doctor.toml` policy (`fail-on`, `required-checks`,
  `allow-incomplete`), scan excludes, and bounded-scan limits. Precedence is
  CLI > config > defaults; unknown keys exit `2`.
- CI: `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`,
  `--format`, `--force`, and `--config`. Policy is evaluated for every audit; exit codes
  are `0` pass, `1` policy fail, `2` input/config, `3` engine failure.
- Agensi skill: `SKILL.md` orchestrates the CLI, reads the authoritative JSON report, and
  interprets findings without reimplementing checks (ADR-0019).
- Bundled launcher: `scripts/doctor.py` adds `src/` to `sys.path` and calls the existing CLI
  `main()`; the installed `doctor` entry point remains primary.
- Cross-platform CI: `.github/workflows/ci.yml` covers Linux + Windows, Python 3.11–3.13,
  lint, format, type checking, tests, security invariants, smoke tests, and a clean-install
  package job. `.github/workflows/release.yml` runs a quality gate, builds and verifies the
  wheel/sdist on a tag, and only publishes when the quality, build, and verify jobs pass.
  Third-party actions are pinned to full commit SHAs with version comments.
- Release tooling: `scripts/check_security_invariants.py` (static release gate),
  `scripts/benchmark_large_project.py` (deterministic performance harness), and
  `scripts/build_agensi_bundle.py` (curated marketplace bundle). `build` and `twine` are
  declared in the `release` extra; the runtime dependency list remains empty.
- Distribution: curated sdist allowlist (`src/`, `tests/`, public product docs, `schemas/`,
  `scripts/`, `SKILL.md`, `README.md`, `CHANGELOG.md`, `pyproject.toml`); wheel contains
  only the package. Internal session/status/phase/prompt/agent-workflow docs, local
  vault/AI tooling, and generated output are excluded (ADR-0020).
- Release notes: `CHANGELOG.md` with the `1.0.0` entry; the application version is `1.0.0`.
- Documentation: `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`,
  `docs/RELEASING.md`, `docs/CI.md`, and `docs/security/PHASE_8_SECURITY_REVIEW.md`.
- Static parsers: `tomllib`, `configparser`, requirements, Python `ast`, `setup.py`
  literal extraction, PyInstaller spec AST (including `EXE`/`COLLECT` names), project
  structure discovery, resource path expressions, framework usage, artifact inventory,
  PE headers/resources, secret patterns, Authenticode output, safe ZIP/TAR listing, and
  Inno Setup sections/parameters.
- CLI: `--help`, `--version`, `inspect` (`--target`, `--exclude`, `--config`,
  `--verbose`), `audit` (`--artifact`, `--installer`, `--target`, `--verbose`, `--ci`,
  `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`, `--format`,
  `--force`, `--exclude`, `--config`), `rules list`, `rules show`.
- 675 tests; no runtime third-party dependencies.

## Windows CI path normalization (2026-12-05)

The Windows matrix failed because project-relative paths were produced with
`str(path.relative_to(root))` in some modules and `.as_posix()` in others. On Windows the
same source file appeared as both `src/acme_notes/main.py` (declared entry point) and
`src\acme_notes\main.py` (source scan), so deduplication and sorting disagreed with the
Linux results.

- Added `src/release_doctor/io/paths.py` with `relative_posix_path()` and
  `normalize_relative_path()`; absolute POSIX, drive, and UNC paths are preserved.
- Routed fingerprint entry points, source scans, nested projects, `files_present`,
  requirement sources, PyInstaller spec paths, Inno Setup paths, archive labels, artifact
  inventory, scan warnings, parse-error labels, and framework/Flet configuration warnings
  through the shared helpers before deduplication, sorting, or storage.
- Consolidated the duplicated `_relative(...).as_posix()` helpers in security, installer,
  framework usage, and artifact parsing onto the same utility.
- `ast.parse` now receives the POSIX project-relative filename, so syntax-error text in
  `parse_errors` and `spec_errors` cannot leak a host-native absolute path.
- Installer-internal directive text (for example `Source: dist\Demo.exe`) is unchanged;
  only the `.iss` file label is normalized.
- Recorded the convention in [ADR-0021](../adr/ADR-0021-posix-project-relative-paths.md)
  and in [[ARCHITECTURE]]/[[REPORT_SCHEMA]].

Verification on Linux:

| Command | Actual result |
|---|---|
| `.venv/bin/python -m pytest -q` | `578 passed` |
| `.venv/bin/python -m pytest --cov=release_doctor --cov-report=term` | `TOTAL 6712 statements, 570 missed, 92%` |
| `.venv/bin/ruff check .` | `All checks passed!` |
| `.venv/bin/ruff format --check .` | `194 files already formatted` |
| `.venv/bin/mypy src` | `Success: no issues found in 69 source files` |
| `.venv/bin/python scripts/check_security_invariants.py` | `security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)` |

Windows host execution remains CI evidence; the local host is Linux.

## Product rebranding (2026-12-05)

The public product identity is **Python Desktop Release Auditor** (short name **Release
Auditor**), with the tagline "Audit your Python desktop application before it reaches your
users" and the positioning "Security. Dependencies. Packaging. Release readiness."

- Updated the README, `SKILL.md`, active product documentation, CLI banners, report
  headings and footers, schema titles, package display metadata, and the curated Agensi
  bundle directory.
- Retained the distribution name `python-desktop-release-doctor`, CLI `doctor`, import
  package `release_doctor`, configuration and report filenames, rule IDs, report schema
  `1.0`, schema `$id`, and `tool.name` constant for compatibility (ADR-0022).
- Updated the GitHub repository to `Will22102s/Python-desktop-release-auditor`; the
  application version remains `1.0.0`.
- Kept historical ADRs, phase records, and prompt archives unchanged where the previous
  name is historically accurate.
- Licensing: the owner adopted the MIT License (root `LICENSE`); `pyproject.toml`, the
  README, and the maintainer documentation now agree (ADR-0023).
- Verified after the rebranding change; the current results are in the verification table
  above. The sdist and wheel build with `twine check` PASSED, and a clean wheel install runs
  `doctor 1.0.0`, `inspect`, and an audit that writes JSON/Markdown/HTML. The rebuilt
  bundle is `python-desktop-release-auditor/`; its launcher prints `doctor 1.0.0`, and it
  contains no bytecode caches or private session/vault data.

## Skill self-provisioning and engine regression fixes (2026-12-06)

Agensi supports a multi-file bundle (up to 1,000 files / 50 MB on the website; 100 files /
5 MB through the agent upload) and a standalone `SKILL.md` upload. The bundle is the
recommended shape; the standalone skill provisions the engine itself.

- `SKILL.md` is canonical and pins the immutable full SHA
  `d39dd988efdc314234e1d329e03ffc9346fadc8a` (the published `main` revision at the time
  of writing). It never tracks `main`, a branch, or a tag.
- Bash (Linux/macOS) and PowerShell (Windows) bootstrap blocks implement the same
  per-revision cache, validation, atomic staging, runner, and failure classes. The cache is
  `<resolved-cache>/python-desktop-release-auditor/repos/<sha>`. Phase 2 (2026-12-10)
  replaced the original `${XDG_CACHE_HOME:-$HOME/.cache}` / `%LOCALAPPDATA%` resolution
  with validated absolute paths and `PROVISION_FAILED code=18`; see the Phase 2 section.
- A valid checkout requires `HEAD` at the pin, the fixed `origin`, the required engine
  files, and a clean tree. Reuse does not contact the network, so a valid cache works
  offline. An unrelated or modified cache is refused and left untouched.
- Provisioning reports `ENGINE_READY` or `PROVISION_FAILED` with codes `10`–`18`; the
  runner reports `ENGINE_INVALID` with code `20`. Git failures are classified as `DNS`,
  `TIMEOUT`, `TLS`, `AUTH`, `REPO_UNAVAILABLE`, `REVISION_NOT_FOUND`, or `UNKNOWN`, and
  only one sanitized line is shown. A network failure is never an audit result. The
  2026-12-07 section below adds bundle integrity manifests and fail-closed sanitization.
- The generated bundle copies the canonical `SKILL.md` byte-for-byte; the builder and the
  packaging tests fail on drift.
- `tests/integration/test_skill_bootstrap.py` covers the fresh pinned clone, reuse, offline
  reuse, unrelated cache, checkout at a different revision, modified checkout, missing Git,
  unreachable repository, missing revision, bundle mode, runner revalidation, Git error
  classification, and the report contract. PowerShell execution is skipped on this Linux
  host (no `pwsh`); the block is checked statically and the clone test runs when `pwsh`
  exists.
- `INST-002` now inspects `[Dirs]` and `[Files]` destinations with case-insensitive,
  separator-normalized user-data detection (`userdata`, `user_data`, `user-data`,
  `appdata`, `saves`, and related names). `INST-004` reports whole-`{app}` uninstall
  deletion only when user-data paths exist, and lists them as evidence.
- `DEP-006` now also detects a maintained catalog of development tools (`pytest`, `mypy`,
  `black`, `ruff`, `coverage`, and related tools) declared as production dependencies and
  imported by first-party source or listed as PyInstaller hidden imports. A declaration
  alone is not a finding; local modules and test-only imports are ignored.
- `summary.failed_modules` semantics are unchanged and now covered by an explicit engine
  test: a module with a failed check is completed, not errored.
- The engine fixes are committed in the pinned public revision
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`; the standalone pin and the bundle now include
  them. The working tree changes for the offline bundle and provisioning hardening are
  described in the next section and are not part of the pinned public revision.

Verification on Linux (2026-12-06):

| Command | Actual result |
|---|---|
| `.venv/bin/python -m pytest -q` | `626 passed, 1 skipped` (the skip is the `pwsh` clone test) |
| `.venv/bin/python -m pytest --cov=release_doctor --cov-report=term` | `TOTAL 6784 statements, 574 missed, 92%` |
| `.venv/bin/ruff check .` | `All checks passed!` |
| `.venv/bin/ruff format --check .` | `196 files already formatted` |
| `.venv/bin/mypy src` | `Success: no issues found in 69 source files` |
| `.venv/bin/doctor --version` | `doctor 1.0.0` |
| `.venv/bin/python scripts/check_security_invariants.py` | `security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)` |

The real published URL was exercised from a temporary `HOME`: the Bash bootstrap fetched
`d39dd988efdc314234e1d329e03ffc9346fadc8a`, printed `ENGINE_READY (cloned)`, the runner
printed `doctor 1.0.0`, and a CI audit wrote a schema-valid JSON report for
`healthy_resources` with `readiness=REVIEW_REQUIRED`, `completeness=PARTIAL`, and
`policy=PASS` under explicit `--allow-incomplete --fail-on critical`. Windows PowerShell
was not executed on this Linux host; it remains static-test and CI evidence.

## Offline bundle and provisioning hardening (2026-12-07)

The multi-file bundle is now the preferred restricted/offline delivery path. The standalone
`SKILL.md` remains a network-dependent fallback.

- `engine-manifest.json` (`manifest_version` `1`) records the product name, engine version,
  full Git revision, `source_tree` (`clean`/`modified`), required files, and a SHA-256 hash
  and byte size for every other bundle file. The builder records the pin declared by
  `SKILL.md` as the engine revision; the skill wrapper may be newer than the pinned engine,
  so `source_tree` is `clean` when the bundled engine files match the pin and the bundle
  inputs are committed. The manifest excludes itself from its own hash list. It is an
  integrity and consistency record, not a signature or a publisher authentication mechanism.
- `scripts/verify_engine.py` is the canonical verifier. It checks the manifest format,
  product, pinned revision, required files, every hash, the verifier hash, and rejects
  unlisted, symlinked, special, escaping, or non-regular entries. The same verifier is
  embedded byte-for-byte in the Bash and PowerShell bootstraps.
- The Bash and PowerShell bootstraps resolve the bundle from `AUDITOR_BUNDLE_DIR`, the
  auditor-home `bundle/` directory, or the documented per-user skill roots. They never
  search the inspected project or the current working directory, and they never execute a
  `doctor.py` found in the inspected project.
- The generated runner re-verifies the manifest, revision, file hashes, verifier hash,
  interpreter, and launcher version before every audit. A failed check is
  `ENGINE_INVALID code=20`.
- `scripts/sanitize_git_error.py` is the canonical Git-error sanitizer. It is embedded
  byte-for-byte in both bootstraps and is fail-closed: if it cannot run, the detail is empty
  and only the generic classification is reported. Raw Git output is never printed.
  Credentials in URLs, authorization values, token/password/secret assignments, and known
  token shapes are redacted; the home directory is replaced with `~`; control characters are
  stripped; the line is truncated.
- Temporary staging uses `mktemp -d` on POSIX and an exclusive random GUID directory on
  Windows. The bootstrap never pre-deletes a guessed path and removes only the directory it
  created. The temporary Git error log is removed on success and failure.
- The POSIX block requires Bash 3.2+ and fails with `PROVISION_FAILED code=17` under POSIX
  `sh`. Provisioning codes now run `10`–`18`; the runner still uses `20`.
- `tests/integration/test_skill_bootstrap.py` covers a valid bundle with no Git call, a real
  offline bundle audit that writes a JSON report through the actual engine, a DNS failure
  that creates no report, tampered and unlisted bundle files, a missing manifest, a wrong
  revision, a verifier tampered after provisioning, a modified bundle after provisioning,
  fail-closed sanitization, a separate-shell runner invocation, a pre-existing predictable
  temporary directory, and pin/sanitizer/verifier consistency across surfaces.
- `tests/integration/test_release_packaging.py` builds the real bundle, checks every
  manifest hash, and runs `scripts/verify_engine.py` against it.

The bundle built at that time came from the committed tree and recorded
`source_tree: "clean"` and `engine_revision` `d39dd98`, while the skill wrapper was newer
than the engine pin. Phase 2 later rebuilt it from the combined working tree with
`source_tree: "modified"`; see the Phase 2 section. It is a verification bundle, not a
tagged release artifact. The local bundle contains 125 files (about 1.19 MB uncompressed);
the extracted copy passed
`scripts/verify_engine.py` with
`ENGINE_VERIFIER_SHA256=9fb7651485a201c82451872db391849e9aab5ffc77b38b66d03578da2f6c1d92`,
and the launcher printed `doctor 1.0.0`. The bundle contains no internal session/status/
phase/prompt docs, no `.github/`, `.obsidian/`, `.opencode/`, `graphify-out/`, `__pycache__`,
or `.pyc` files, and no local absolute paths or private workspace URLs.

The pinned public revision `d39dd98` already contains the INST-002, INST-004, DEP-006, and
`summary.failed_modules` fixes. The offline acceptance run used a real extracted bundle with
a failing Git shim and produced a schema-valid JSON report for `healthy_resources` with
`readiness=REVIEW_REQUIRED`, `completeness=PARTIAL`, and `policy=FAIL` under
`--ci --fail-on high` (exit `1`). The exact smoke-test invocation

```text
audit /tmp/release-auditor-smoke-test/app --artifact /tmp/release-auditor-smoke-test/dist/DemoApp --ci --fail-on high --output /tmp/release-auditor-smoke-test/release-doctor-output
```

exited `0` with `completeness=COMPLETE`, `policy=PASS`, and one MEDIUM `PROJ-009` finding
(`readiness=REVIEW_REQUIRED`), and wrote a schema-valid `release-doctor-report.json` plus
`artifact-manifest.json`. The DNS-failure run exited `13`, reported `class=DNS`, printed no
credentials, created no report, and wrote no runner or `engine.conf`. A tampered bundle and a
missing manifest exited `16`; an invalid cache exited `12` and was left untouched; a valid
cache was reused with zero network calls; tampering after provisioning made the runner exit
`20`; and a forced sanitizer failure reported only `class=DNS`. PowerShell was not executed
on this Linux host; it remains static-test and CI evidence.

## Output path behavior (2026-12-07)

A relative `--output` path is resolved against the audited project root, not the current
working directory. This is existing CLI behavior from Phase 6, not a defect: the default
output directory is also project-relative, and resolving both consistently keeps reports
inside the inspected project unless an absolute path is supplied. The behavior was
documented in `docs/CLI.md`, `docs/CI.md`, `docs/REPORT_SCHEMA.md`, `docs/ARCHITECTURE.md`,
and `README.md`, and covered by a new regression test in
`tests/integration/test_phase6_reporting.py` that changes the working directory and asserts
the report lands under the project root. Use an absolute path when reports must go
elsewhere.

## What does not exist yet

- Runtime smoke testing (V1.1, Phase 7; ADR-0009 remains in force).
- Hosted dashboards, telemetry, and cloud upload (not planned).
- macOS deep artifact checks and V2/V3 platform support (roadmap).
- A tagged V1 release. The version is `1.0.0` and the release is prepared; the release
  manager creates and pushes the `v1.0.0` tag. See [[RELEASING]] and [[CHANGELOG]].

## Release readiness audit (2026-12-05)

> The test and file counts in this section are the release-audit snapshot taken before the
> Windows path normalization; the current counts are in the section above.

A pre-release audit re-ran the full verification set, exercised the CLI against the
committed fixtures, reviewed the static-only security boundary, and reviewed `SKILL.md`
against the implementation.

- **Result:** READY for the release checklist, with the non-blocking items below.
- **Re-verified:** 548 tests; 91% coverage; Ruff check/format clean; Mypy clean (68 files);
  security invariants OK; wheel and sdist build with `twine check` PASSED; clean-install
  wheel audit exits `0` and writes `release-doctor-report.json`.
- **Fixed documentation inconsistencies:** the `INST-002`/`INST-003` confidence values in
  `DIAGNOSTIC_RULES.md` now match the catalog and their semantics (`MEDIUM`); `SKILL.md`
  now defines `BLOCKED` as `CRITICAL` + `HIGH` confidence and documents the bundle layout;
  `ARCHITECTURE.md` reflects the Phase 8 status and the actual module/parser layout;
  `REPORT_SCHEMA.md` documents the additive module counts.
- **Non-blocking items:** the hosted Graphify index is older than the local graph, and
  Windows/3.11/3.12 execution remains CI evidence rather than local proof. The release
  publish job is gated on a `v*` tag so a manual dispatch from a branch cannot publish a
  branch-named release. Marketplace publication still requires owner approval of the
  distribution terms.

## V1 release preparation (2026-12-05)

- **Version:** `1.0.0` in `src/release_doctor/version.py`; `doctor --version` prints
  `doctor 1.0.0`. The annotated `v1.0.0` tag was created later that day at
  `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (pre-rebranding, rule catalog `2026.12.2`,
  `pyproject.toml` license `Proprietary`); it is not a V1.1 artifact. See
  [[phases/V1_1_FINALIZATION_REPORT]].
- **Changelog:** `CHANGELOG.md` follows Keep a Changelog and records the `1.0.0` release,
  the security boundaries, and the V1.1 runtime deferral.
- **sdist:** `[tool.hatch.build.targets.sdist]` is an explicit allowlist. The sdist no
  longer carries internal session notes, status pages, phase records, prompt archives,
  agent workflow notes, `.obsidian/`, `.opencode/`, `opencode.json`, `.graphifyignore`, or
  `.github/`; the wheel contains only `release_doctor` (ADR-0020).
- **Packaging tests:** `tests/integration/test_release_packaging.py` builds and inspects the
  sdist and wheel, checks the bundle shape and launcher, verifies that public docs are
  present and internal docs are absent, scans artifacts for private markers, enforces
  action SHA pins, and verifies the release-tooling declaration.
- **Agensi bundle:** `scripts/build_agensi_bundle.py` produces the curated
  `dist/agensi-bundle/python-desktop-release-auditor/` shape from public product docs only;
  it refuses to overwrite without `--force`.
- **Obsidian plugins:** `.obsidian/plugins/` and `.obsidian/community-plugins.json` are
  gitignored as local tooling; portable vault configuration remains tracked.
- **Graphify tooling:** `.opencode/` is local, gitignored, and not committed or shipped. The
  external `graphifyy` 0.9.115 package is Apache-2.0 with a NOTICE file.
- **Supply chain:** GitHub Actions are pinned to full commit SHAs with reviewed version
  comments and checkouts use `persist-credentials: false`.
- **Release tooling:** `build` and `twine` are declared in the `release` optional-dependency
  group and in the `dev` group for packaging tests; runtime dependencies stay empty.

## V1 blocker remediation (2026-12-05)

- **P1 — private information:** local absolute paths and the private Graphify workspace URL
  were removed from `docs/SESSION_STATE.md` and `docs/SESSION_MEMORY.md`. Both files, plus
  internal status/phase/prompt/agent-workflow notes, are excluded from the sdist and
  Agensi bundle. The packaging tests scan public artifacts for private markers.
- **P2 — bundle bytecode:** the release procedure verifies the bundle with
  `PYTHONDONTWRITEBYTECODE=1`; the packaging test asserts that no `__pycache__` or `.pyc`
  remains after the launcher runs.
- **P3 — development tooling:** the Graphify skill/plugin provenance was verified
  as `graphifyy` 0.9.115, Apache-2.0 with NOTICE. It is kept local and gitignored rather
  than redistributed.
- **P4 — Obsidian newlines:** trailing newlines restored; only the intentional
  `.obsidian/app.json` ignore-filter change remains.
- **P5 — synthetic secret fixture:** `tests/fixtures/projects/secret_leak/.env` remains in
  the sdist because the `SEC-002`/`SEC-003` secret-detection tests require it. The file is
  explicitly synthetic (`sk-proj-FAKE…`, `fixture-password-…`, and a "not real credentials"
  comment); no real credentials are present. This is a narrow, fixture-specific exception:
  `tests/integration/test_release_packaging.py` asserts that it is the only `.env` in the
  sdist and that it still carries the documented synthetic markers. Secret detection and
  redaction behavior are unchanged.
- **P6 — release workflow:** `.github/workflows/release.yml` now has a `quality` job that
  runs the full tests, security tests, static security invariants, lint, format, and type
  checking. `build` depends on `quality`, and `publish` requires both `verify` and
  `quality`; tag gating is preserved.
- **P7 — public documentation:** internal session/status/phase/prompt/agent-workflow docs
  are excluded from the sdist and bundle. Public docs are limited to product/engineering
  documents, ADRs, the report example, and the security review. All public document links
  resolve.
- **P8 — licensing:** at that point `pyproject.toml` still declared `Proprietary` and no
  license terms had changed. This was superseded by ADR-0023: the project is now MIT
  licensed with a root `LICENSE` file. Pricing and marketplace publication remain owner
  decisions and are documented in [[RELEASING]].

## Verification evidence

> This table records the pre-rebrand V1 release verification, including the previous
> bundle directory name. The current verification is the
> [Skill self-provisioning and engine regression fixes (2026-12-06)](#skill-self-provisioning-and-engine-regression-fixes-2026-12-06)
> result above.

Run from the repository root on 2026-12-05:

| Command | Actual result |
|---|---|
| `.venv/bin/python -m pytest -q` | `548 passed in 6.55s` |
| `.venv/bin/python -m pytest --cov=release_doctor --cov-report=term` | `TOTAL 6704 statements, 587 missed, 91%` |
| `.venv/bin/ruff check .` | `All checks passed!` |
| `.venv/bin/ruff format --check .` | `187 files already formatted` |
| `.venv/bin/mypy src` | `Success: no issues found in 68 source files` |
| `.venv/bin/doctor --version` | `doctor 1.0.0` |
| `.venv/bin/python scripts/doctor.py --version` | `doctor 1.0.0` |
| `.venv/bin/python scripts/check_security_invariants.py` | `security invariants: OK (68 source files; subprocess allowlist: parsing/authenticode.py)` |
| `rg` over the repository for the private path/workspace markers | no matches outside `.git/`, `.venv/`, and `graphify-out/` |
| `python3 -m venv /tmp/rd-release-clean && ... pip install /tmp/rd-release-dist/*.whl` | wheel installed; `doctor --version` → `doctor 1.0.0` |
| `/tmp/rd-release-clean/bin/doctor audit tests/fixtures/projects/healthy_resources --target windows-x64 --ci --output /tmp/rd-release-report2 --allow-incomplete --fail-on critical` | exit `0`; `release-doctor-report.json` written |
| `.venv/bin/python -m build --outdir /tmp/rd-release-dist .` + `twine check /tmp/rd-release-dist/*` | sdist and wheel `1.0.0`; `PASSED` wheel; `PASSED` sdist |
| `tar -tzf /tmp/rd-release-dist/*.tar.gz` | 331 entries; public docs present; no `AGENTS.md`, `SESSION_*`, `docs/status/`, `docs/phases/`, `docs/prompts/`, `.obsidian/`, `.opencode/`, `.github/`, `opencode.json`, or `.graphifyignore` |
| `.venv/bin/python scripts/build_agensi_bundle.py --output /tmp/rd-release-bundle --force` | bundle written; 115 files; public docs only |
| `PYTHONDONTWRITEBYTECODE=1 python .../scripts/doctor.py --version` | `doctor 1.0.0`; no `__pycache__` or `.pyc` after verification |
| `python3 -m venv /tmp/rd-release-bundle-venv && ... pip install /tmp/rd-release-bundle/python-desktop-release-doctor` | bundle installs; `doctor --version` → `doctor 1.0.0` |
| `rg` over `/tmp/rd-release-dist` and `/tmp/rd-release-bundle` for private markers | no matches |
| `python scripts/benchmark_large_project.py --modules 500 --resources 200 --repeat 3` | wall median `0.796s`; reported audit `633 ms`; 67 checks; 1 finding |
| `python scripts/benchmark_large_project.py --modules 2000 --resources 500 --repeat 2` | wall median `2.228s`; reported audit `2002 ms`; 67 checks; 1 finding |
| `python3 -c "import yaml; ..."` on `.github/workflows/*.yml` | `ci.yml` jobs `quality`, `security`, `package`; `release.yml` jobs `quality`, `build`, `verify`, `publish`; `build` needs `quality`; `publish` needs `[verify, quality]` and is tag-gated |
| `doctor audit tests/fixtures/projects/missing_literal_resource --target windows-x64 --output /tmp/reports --format all` | `RES-001` HIGH, `PROJ-008` HIGH, `RES-002` MEDIUM; `REVIEW_REQUIRED`; policy FAIL; exit `1`; JSON/Markdown/HTML written |
| `doctor audit tests/fixtures/projects/unsigned_windows_artifact --artifact tests/fixtures/artifacts/unsigned_windows_artifact --target windows-x64 --output /tmp/reports --format json` | `SEC-006` HIGH; `REVIEW_REQUIRED`; `artifact-manifest.json` written; exit `1` |
| `doctor audit tests/fixtures/projects/healthy_resources --target windows-x64 --ci` | incomplete coverage; policy FAIL; JSON only; exit `1` |
| `doctor audit tests/fixtures/projects/secret_leak --target windows-x64 --output /tmp/reports --format all` | secrets redacted in all three formats; `BLOCKED`; exit `1` |
| `doctor audit tests/fixtures/projects/missing_literal_resource --target windows-x64 --allow-incomplete --fail-on critical --ci` | policy PASS; exit `0`; report still says `REVIEW_REQUIRED` |
| `doctor rules show SEC-006` | rule metadata and remediation printed |

## Knowledge infrastructure

- **AGENTS.md:** concise session contract with security rules, document map, workflow,
  mandatory Obsidian/Graphify synchronization, and the Phase completion checklist.
- **Obsidian:** repository root is the vault; entry point [[Home]]; `docs/` is the canonical
  knowledge base. Read relevant notes before implementation and update them after; keep
  phase records, `CURRENT_STATUS.md`, and internal links current.
- **Graphify:** CLI 0.9.115; optional local skill/plugin under `.opencode/` (gitignored,
  not shipped); local graph in `graphify-out/` (gitignored). Refreshed after the Phase 8,
  V1 release-preparation, V1 blocker-remediation, 2026-12-06 skill/engine, 2026-12-09
  V1.1 Phase 1, 2026-12-10 V1.1 Phase 2, and 2026-12-11 V1.1 Phase 3 changes. The
  2026-12-11 refresh (2487 nodes, 7343 edges, 188 communities) was verified with follow-up
  queries that resolved `ArtifactInventory`, `incomplete_reason`, `_skipped_absence`,
  `_record_scan_errors`, and the new `test_partial_artifact_*` cases. `SKILL.md` is a
  Markdown contract, so its fenced bootstrap code is not indexed as code-graph symbols; the
  executable tests remain the proof. Query before significant cross-module changes,
  refresh after structural changes, and check the source before trusting an edge. No paid
  API or cloud upload was enabled.

## Known limitations

- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not resolved.
- Import-name overrides are a maintained allowlist. `pyside6_addons` is part of the PySide6
  family for `DEP-002` but is not a verified `DEP-001` provider.
- `setup.py` packager detection covers canonical `cx_Freeze`/`py2exe` imports and options;
  dynamic configuration is not executed or resolved.
- Framework/dependency/resource source scans exclude tests, docs, scripts, vendor, venv,
  and build output.
- Target inference uses a single OS classifier; inferred architecture stays `unknown`.
- Scan-limit exhaustion and unreadable source files produce `INCOMPLETE`, not a crash.
- Version-specifier comparison is textual, not full PEP 440 equivalence.
- Resource coverage cannot see custom PyInstaller hooks, build-backend package data, or
  resources generated during the build; unresolved spec expressions lower confidence.
  `RES-003` also cannot see `--add-data` in build scripts or environment-driven commands.
- Extensionless resources are recognized only through a recognized loader API and a path
  separator.
- Artifact checks are Windows-first; macOS/Linux artifact deep checks are out of V1 scope.
- `ART-007` is Windows-host-only; a Linux host cannot grant `READY_FOR_MANUAL_VALIDATION`
  for a Windows artifact.
- `SEC-006` reports the absence of an embedded certificate table. Catalog-signed files are
  not detected as signed.
- Authenticode verification requires SignTool; a Linux host can detect an absent
  certificate table but cannot validate a present signature.
- Signtool output is localized on some systems; unrecognized output becomes `UNVERIFIED`.
- Secret detection is probabilistic; redaction prevents the tool from leaking a detected
  secret but does not guarantee detection.
- Inno Setup is the only deeply parsed installer format; NSIS, WiX, and MSI are
  detection-only.
- Installer heuristics compare constants such as `{app}` as text; they do not evaluate
  Inno Setup expressions.
- Flet `flet build` is detection-only; `flet pack` diagnostics are partial.
- Qt/Tk plugin/theme layouts vary across packager versions; checks are evidence-based and
  may lower confidence or skip when the layout is ambiguous.
- Artifact inventory records development directories without traversing them; the manifest
  marks that inventory incomplete.
- A skipped symlink makes the artifact inventory partial. Visible positive evidence is
  reported, but absence-based artifact and security checks become `SKIPPED`, so a clean
  artifact audit requires removing unexpected links. Positive Qt/Tk evidence from a
  partial inventory is not evaluated in V1.1.
- Report writing is opt-in. A plain audit remains read-only; `--output`, `--format`, or
  `--ci` is required to create files.
- Existing report files are not overwritten without `--force`; no timestamped suffix is
  generated.
- `--ci` disables HTML generation; a separate non-CI invocation is required for HTML.
- `--allow-incomplete` can be enabled from the CLI but cannot override a configured
  `true` back to strict mode.
- Overall line coverage is 89% after the ADR-0027 Increment 1 tests; the new `ctypes`
  Windows backend is not executable on Linux. A few defensive parser branches remain below
  the per-package 90% target. The gap is documented in `TEST_STRATEGY.md`.
- Windows execution and Python 3.11/3.12 are CI matrix items, not verified on this Linux
  host. The workflow matrix is committed; a local Linux run is not evidence for Windows
  behavior.
- The performance harness measures a synthetic project; real projects vary with file size,
  parser complexity, and host capability.
- The `expected.json` fixture-consolidation format is not applied to every fixture; the
  existing tests use inline assertions. This is a documented maintenance item.
- The Agensi bundle shape is reproducible and tested, but marketplace acceptance of the
  layout remains unconfirmed until a real upload.
- The licensing metadata is MIT and the root `LICENSE` file is authoritative (ADR-0023);
  pricing and marketplace publication remain owner decisions and require explicit
  approval.
- The sdist/wheel content test is skipped when the `build` frontend is not installed; CI
  installs it through the `dev` extra.
- The application version is `1.0.0`. The release manager creates and pushes the `v1.0.0`
  tag; the rebranding changes are committed.

## Related notes

- [[NEXT_STEPS|Next steps]]
- [[SESSION_STATE|Session resume snapshot]]
- [[SESSION_MEMORY|Durable session handoff]]
- [[PHASE_ROADMAP|Phase roadmap]]
- [[phases/PHASE_08|Phase 8 record]]
- [[CLI|CLI reference]]
- [[LIMITATIONS|Limitations]]
- [[RELEASING|Release checklist]]
