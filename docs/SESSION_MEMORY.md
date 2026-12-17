# Session Memory — V1.1 Post-CI Remediation 4 Windows Follow-up Handoff

- **Date:** 2026-12-17 (remediation 4 Windows follow-up); remediation 4 2026-12-15
- **Phase:** V1.1 post-CI remediation 4 Windows follow-up implemented and **uncommitted** on
  top of `c012e82` (remediation 4, committed); remediation 3 committed as `98f9b9d`;
  post-CI remediation 2 committed as `f16d2d2` on top of `048d487`; ADR-0027 Amendment 1
  **accepted** (Option B) and implemented; V1.1 Phase 4 complete; V1 feature-complete. The
  V1.1 verdict remains **NOT READY**.
- **Next phase:** a fresh Windows CI run is required on Python 3.11–3.13; native Windows
  validation is pending. Further feature work is V1.2 and needs a new phase decision. Phase
  7 remains deferred and needs a superseding ADR to
  [ADR-0009](adr/ADR-0009-runtime-test-separation.md).
- **Repository:** `Will22102s/Python-desktop-release-auditor`
- **Local path:** local checkout (absolute path intentionally omitted)
- **Git state:** branch `fix/v1.1-post-review-remediation` at `c012e82` (post-CI remediation
  4; seven commits ahead of `origin/main`: `ab153cf`, `048d487`, `f16d2d2`, `08928de`,
  `98f9b9d`, `e5221da`, and `c012e82`; `origin/fix/v1.1-post-review-remediation` is at
  `c012e82`). The remediation 4 Windows follow-up changes are uncommitted and unstaged on top
  of `c012e82`. Nothing was tagged or published, no earlier commit was rewritten, and the pin
  `d39dd98` was not updated.

This note is the durable handoff for a fresh session. It records what changed, what was
verified, what is still uncertain, and where the phase prompts are archived.

## V1.1 post-CI remediation 4 Windows follow-up (2026-12-17, uncommitted)

- **Tested commit:** `c012e8259110e7a00cb9ca3c00da3f3ea86d12f9` (branch head).
- **Failed workflow:** GitHub Actions run `50001339083` (check suite `135145157543`).
  Ubuntu 3.11–3.13 (`822 passed, 39 skipped`), `security gates`, and `clean-install package`
  passed. All three Windows quality jobs reported `846 passed, 14 skipped, 1 failed`; the six
  failures from run `49514199972` are resolved.
- **Remaining failure:** `tests/integration/test_skill_bootstrap.py::test_bootstrap_never_prints_raw_git_output`
  on Python 3.11, 3.12, and 3.13. The fake `git` marker proves the shim reached `fetch`, the
  return code was `13`, and the class was `DNS`; only the `[redacted]` assertion failed.
- **Root cause:** the restricted harness environment replaced `HOME` but omitted
  `USERPROFILE`, `HOMEDRIVE`, and `HOMEPATH`. Native Windows Python's `Path.home()` ignores
  `HOME`; the embedded sanitizer raised `RuntimeError`, failed closed, and produced no detail.
- **Change (test-only):** `_bootstrap_environment()` now builds the subprocess environment;
  `_native_profile_environment()` preserves the three native profile variables on Windows
  while the synthetic `HOME`/`XDG_CACHE_HOME` stay for Git Bash; `env_overrides` is applied
  last. New regression `test_bootstrap_environment_resolves_a_native_home` runs the exact
  environment through native Python and asserts `Path.home()` resolves (native drive path and
  `USERPROFILE` equality on Windows). `test_bootstrap_never_prints_raw_git_output` is
  unchanged.
- **Linux verification:** `818 passed, 44 skipped` (39 Windows-native + 5 PowerShell);
  focused bootstrap module `59 passed, 5 skipped`; the focused related tests (8) passed;
  Ruff check/format clean (218 files); Mypy clean (71 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean.
- **Native Windows validation is pending; V1.1 remains NOT READY.**
- **Not done:** commit, push, tag, publish, bundle rebuild, pin update, or Windows execution.
- **Full record:** [phases/V1_1_POST_CI_REMEDIATION_4.md](phases/V1_1_POST_CI_REMEDIATION_4.md)
  §11–§12.

## V1.1 post-CI remediation 4 (2026-12-15, commit `c012e82`)

- **Tested base commit:** `98f9b9d00869eb85bce7a0adff15ff1311e675c7` (PR #1 head).
- **Failed workflow:** GitHub Actions run `49514199972`. Ubuntu 3.11–3.13, `security gates`,
  and `clean-install package` passed; all three Windows quality jobs failed at `Tests` with
  the same six `test_skill_bootstrap.py` failures (`6 failed, 840 passed, 11 skipped`). Steps
  after `Tests`, including the dedicated Windows-native trust step, were skipped.
- **Diagnosis:** on Windows `bash` is Git for Windows' launcher, which prepends its own
  directories to PATH and normalizes HOME, so Git's own `git` preceded the test shims and a
  relative HOME arrived absolute. The path-length explanation for the custom-XDG-cache
  failure remains an unresolved hypothesis until native Windows CI confirms it.
- **Changes (test-only, `tests/integration/test_skill_bootstrap.py`):**
  `_run_bootstrap(effective_path=…)` sets PATH from inside Bash; the relative-HOME test
  assigns HOME in the test-only prelude; `_network_git_shim(marker=…)` records handled
  sub-commands and the DNS tests assert the shim reached `fetch`; Windows test subprocesses
  receive `core.longpaths=true` via `GIT_CONFIG_*`; the deep-path clone test asserts a loose
  object whose staging path exceeds 259 characters (262; finished checkout 250).
- **Tests:** four new regression tests: three `_POSIX_ONLY` launcher simulations,
  intentionally skipped on native Windows where the real Git Bash launcher runs, and one
  deep-path clone test that runs everywhere. No pre-existing test was deleted or weakened,
  and none was converted into a skip or xfail.
- **Linux verification:** `815 passed, 46 skipped` in the remediation sandbox (run as root;
  two directory-permission tests skip as root). Integration verification as non-root:
  `817 passed, 44 skipped` (39 Windows-native + 5 PowerShell), coverage 89% (7597 statements,
  799 missed); focused bootstrap module `58 passed, 5 skipped`; Ruff check/format clean (218
  files); Mypy clean (71 source files); security invariants OK; `doctor 1.0.0`;
  `git diff --check` clean.
- **Native Windows validation is pending; V1.1 remains NOT READY.**
- **Not done at that point:** push, tag, publish, bundle rebuild, pin update, or Windows
  execution; the changes were committed later as `c012e82`.
- **Full record:** [phases/V1_1_POST_CI_REMEDIATION_4.md](phases/V1_1_POST_CI_REMEDIATION_4.md).

## V1.1 post-CI remediation 3 (2026-12-15, commit `98f9b9d`)

- **Evidence:** GitHub Actions run `49286276576` at
  `08928de88678423cd1cc6894f8c879758dfb51ef`. Ubuntu, security, and package jobs passed;
  every Windows quality job failed at `Tests`. Job logs were unavailable to the GitHub
  integration then used (HTTP 403), and annotations exposed only the step exit code, so the
  exact failure list was unavailable.
- **Issue A (test-only):** `_write_bootstrap_script` creates the temporary `.sh` with
  `tempfile.mkstemp(..., dir=home)`, resolves the native path, and writes LF bytes;
  `_run_bootstrap` passes `_to_bash_path(str(script_path))` to Bash and unlinks the same
  native file. Regression: `test_bootstrap_script_is_readable_from_bash`.
- **Issue B (test-only):** the collision wrapper records the sentinel basename;
  `_recorded_sentinel_path` validates it and joins it to the native `repos` directory. The
  “do not delete” and contents assertions are unchanged. Regression:
  `test_recorded_sentinel_path_is_reconstructed_inside_repos`.
- **Issue C (test-only):** `test_find_trusted_signtool_requires_an_acl_backend` monkeypatches
  `release_doctor.parsing.authenticode.default_backend` to return `None`. Production backend
  selection is unchanged. The 3.12/3.13-versus-3.11 split is not established: logs were
  unavailable, the test was host-dependent on every Windows version, and the only
  version-sensitive branch found is `os.path.isjunction` (3.12+), which is not proven to
  change this result.
- **Issue 5 (test-only):** added `_from_bash_path()` (`cygpath -w`) and compare the cloned
  origin and the temporary remote in one canonical native form. The bootstrap’s own origin
  check is unchanged.
- **Tests:** `tests/integration/test_skill_bootstrap.py` → `54 passed, 5 skipped` (was 52
  passed, 5 skipped); `tests/unit/parsing/test_authenticode.py` → `44 passed`. No test was
  deleted, weakened, or converted to a skip.
- **Graphify:** `graphify update .` exited `0` with 2883 nodes, 8667 edges, and 212
  communities after the docs sync (the test-only refresh produced 2883 nodes, 8666 edges,
  and 220 communities); queries resolve `_write_bootstrap_script`, `_from_bash_path`,
  `_recorded_sentinel_path`, and the new regression tests.
- **Local verification:** `813 passed, 44 skipped`; coverage `89%` (7597 statements, 799
  missed); Ruff check/format clean (217 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 44 skips are 39
  Windows-native and 5 PowerShell (`pwsh` absent). Linux is not Windows evidence.
- **Commit:** `98f9b9d` (`test: harden Windows bootstrap integration harness`; 11 files, 575
  insertions, 52 deletions; `.obsidian/*` newline-only changes excluded).
- **Not done:** push, tag, publish, bundle rebuild, pin update, or Windows execution.
  Increment 1 remains partially validated until the next Windows run passes all six quality
  matrix jobs.
- **Full record:** [phases/V1_1_POST_CI_REMEDIATION_3.md](phases/V1_1_POST_CI_REMEDIATION_3.md).

## V1.1 post-CI remediation 2 (2026-12-14, commit `f16d2d2`)

- **Evidence:** GitHub Actions run `49217682770` at
  `048d4871badbbccebee52706174f02a90f5c6599`; Ubuntu, security, and package jobs passed.
  Windows 3.11 reported `32 failed, 801 passed, 11 skipped`; Windows 3.12/3.13 reported
  `34 failed, 799 passed, 11 skipped`. Logs return HTTP 403, so only the two named native
  ACL failures (`test_system32_acl_passes`, `test_program_files_acl_passes`) and
  source-level diagnosis were available.
- **Workstream A (test-only):** the Bash bootstrap harness converts genuine absolute Windows
  paths with `cygpath -u`, converts Windows `PATH` lists segment-by-segment from `;` to `:`,
  preserves relative negative-test values, and keeps `cwd` native. The missing-cache tests
  use a test-only `unset HOME XDG_CACHE_HOME` prelude because Git Bash synthesizes `HOME` at
  startup. Production cache validation and `SKILL.md` are unchanged.
- **Workstream B:** `platform/windows_trust.py` resolves `OWNER RIGHTS` (`S-1-3-4`) against
  the descriptor's already-validated owner and never adds it to `trusted_sids`.
  `CREATOR OWNER` (`S-1-3-0`) stays distinct, unresolved, and fail-closed. An `OWNER RIGHTS`
  ACE cannot rescue an untrusted owner or mask untrusted child creation; existing children
  are still inspected on their own descriptors. This implements Amendment 1 §6.1 item 4; no
  new ADR or public policy change.
- **Tests:** unit file `64 passed` (was 55); native suite `39 tests` (was 37). No test was
  deleted, weakened, or converted to a skip.
- **Local verification:** `811 passed, 44 skipped`; coverage `89%` (7597 statements, 799
  missed); Ruff check/format clean (216 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 44 skips are 39
  Windows-native and 5 PowerShell (`pwsh` absent). Linux is not Windows evidence.
- **GitHub-evidence limitation:** the exact 32/34 failure list was never retrievable, so the
  harness fixes rest on the two named ACL failures plus source-level diagnosis. A new
  Windows failure with a different cause is possible and must be reported honestly.
- **Not done:** commit, push, tag, publish, bundle rebuild, pin update, or Windows execution.
  Increment 1 remains partially validated until the next Windows run passes all six quality
  matrix jobs.
- **Full record:** [phases/V1_1_POST_CI_REMEDIATION_2.md](phases/V1_1_POST_CI_REMEDIATION_2.md).

## V1.1 ACL inheritance remediation (2026-12-13, commit `048d487`)

- **Evidence:** GitHub Actions run `48995275868` at
  `ab153cf005c683334bd8fbe6134475bca89598bb`; all three Windows Python jobs reported
  `39 failed, 754 passed, 11 skipped`; Ubuntu/security/package jobs passed.
- **Decision:** the owner accepted
  [ADR-0027 Amendment 1](adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) with
  **Option B** on 2026-12-13. The amendment changes ADR-0027 §7.2.3/§7.2.4 and acceptance
  test 13 only; all other objectives and fail-closed conditions are unchanged. There is no
  blanket `CREATOR OWNER`/`OWNER RIGHTS` exemption.
- **Evaluator change:** `src/release_doctor/platform/windows_trust.py` separates the
  current-object claim from child propagation. An `INHERIT_ONLY` ACE is ineffective on the
  storing object and is evaluated on the child; a directory is rejected if an untrusted
  principal can create, replace, delete, re-permission, or take ownership of a child. Generic
  rights are expanded; a dangerous inherit-only ACE with no inheritance flag fails closed.
  `parsing/authenticode.py` already inspects every path component and the executable, so no
  change was required there.
- **Tests:** the three former strict-xfail cases are now normal passing tests
  (`tests/unit/platform/test_windows_trust.py` → `55 passed`, no xfail). New native cases in
  `tests/windows/test_increment1_native.py` (37 tests) cover the stock CREATOR OWNER ACE,
  harmless inherit-only grants, untrusted child creation, existing-child owner/DACL failures,
  and NULL DACLs. No test was deleted, weakened, or converted to a skip.
- **Harness fixes retained:** temporary `.sh` bootstrap (WinError 206), Git Bash runner
  invocation (WinError 193), short `RUNNER_TEMP` PowerShell cache root, LF UTF-8 scripts, and
  the trusted-owner fixture.
- **Invariants:** `PUBLISHER_IDENTITY_VERIFIED` false, `SIGNTOOL` unavailable,
  `SigntoolVerifier.from_host()` cannot return an executable verifier, no interim mode or
  environment bypass, no SignTool process, planted-executable test retained. Report schema
  `1.0`, package `1.0.0`, rule catalog `2026.12.5`, and skill pin unchanged.
- **Local verification:** `802 passed, 42 skipped`; coverage `89%` (7589 statements, 800
  missed); Ruff check/format clean (215 files); Mypy clean (71 source files); security
  invariants OK; `doctor 1.0.0`; `git diff --check` clean. The 42 skips are 37 native-Windows
  and 5 PowerShell (`pwsh` absent). Linux is not Windows evidence.
- **Outstanding:** re-run Windows CI on 3.11–3.13.
- **Full record:** [phases/V1_1_ACL_INHERITANCE_REMEDIATION.md](phases/V1_1_ACL_INHERITANCE_REMEDIATION.md).
- **Prior harness record:** [phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md](phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md).


## V1.1 SignTool trust implementation (2026-12-12, commit `ab153cf`)

- ADR-0027 accepted by the owner on 2026-12-12. Interim SignTool execution is **not**
  permitted in V1.1.
- **Increment 1 complete and locally verified.** New `platform/known_folders.py`
  (`SHGetKnownFolderPath`) and `platform/windows_trust.py` (pure ACL evaluator + `ctypes`
  backend); `parsing/authenticode.py` now uses OS-known anchors, fixed-volume/NTFS and ACL
  validation, reparse rejection, direct-child containment, minimal child environment, neutral
  working directory, and explicit absolute invocation. `capabilities.SIGNTOOL` is true only
  for a publisher-verified tool.
- **Increment 2 blocked.** No reliable Microsoft publisher identity evidence (subject,
  issuer, root, thumbprint, rotation) is available. `PUBLISHER_IDENTITY_VERIFIED = False`;
  `SigntoolVerifier.from_host` returns `None`; no `WinVerifyTrust` call is wired into
  execution. `SEC-006`–`SEC-010` remain `SKIPPED`/`CAPABILITY_UNAVAILABLE` for a present
  signature.
- **Verification:** `770 passed, 34 skipped` (5 PowerShell + 29 native-Windows skips);
  `775 passed, 29 skipped` with `pwsh`; `775 passed, 29 skipped` on Python 3.11.18 and
  3.12.16 with `pwsh`; coverage `89%` (7547 statements, 801 missed); Ruff check/format clean
  (212 files); Mypy clean (71 source files); security invariants OK; `doctor 1.0.0`;
  `git diff --check` clean.
- **Windows-native validation:** the native suite (`tests/windows/test_increment1_native.py`,
  39 tests since the 2026-12-14 OWNER RIGHTS cases; 29 at this increment); a `windows-latest`
  step was added to `.github/workflows/ci.yml`. It has not run on Windows in this
  environment, so Increment 1 is **partially validated**. Real SDK discovery,
  ACL/junction/mount-point rejection, `WinVerifyTrust` identity, valid/invalid/unsigned/
  tampered artifacts, 32/64-bit Python, PowerShell 5.1/7, and network-disabled verification
  remain outstanding.
- **Publisher evidence:** none. `scripts/collect_signtool_identity.py` is prepared to inspect
  a genuine SDK without executing SignTool; no Windows host or genuine SDK is available.
  Increment 2 is **blocked**.
- **Release:** V1.1 remains `NOT READY`. Full records:
  [phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md](phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md)
  and [phases/V1_1_WINDOWS_TRUST_VALIDATION.md](phases/V1_1_WINDOWS_TRUST_VALIDATION.md).
- No commit, push, tag, publication, or bundle build occurred.

## V1.1 post-review remediation (2026-12-12, commit `ab153cf`)

- Full record: [phases/V1_1_POST_REVIEW_REMEDIATION.md](phases/V1_1_POST_REVIEW_REMEDIATION.md).
- P1: `parsing/authenticode.py` discovers SignTool only on a Windows host, only below an
  absolute `%ProgramFiles*%\Windows Kits\{10,8.1}\bin\<version>\<arch>` root, only as a
  non-symlink console PE whose machine type matches its architecture directory, never from
  `PATH`/CWD/project/artifact, and re-resolves it before each run.
  `platform/capabilities.py` derives `SIGNTOOL` from the same discovery. The planted-tool
  reproduction no longer executes and reports `SEC-006`–`SEC-010`
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- P2: non-Windows hosts never run a same-named tool; only recognized failure markers produce
  `INVALID`, and unrecognized output is `UNVERIFIED` (leaving `SEC-007`/`SEC-008` skipped).
- P3: a fatal artifact root error makes security checks `ERROR` with the root cause and a
  `SYS-003`; `engine/runner.py` deduplicates identical `(code, message)` errors so the
  artifact and security modules contribute one record. Bounded partial inventories stay
  `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the specific skipped-entry or scan-error reason.
- Also fixed: `setuptools.setup(...)` attribute-call detection; stale README runtime-smoke
  statement. The dead `EngineStatus.FAILED` branch and `CAPABILITY_UNAVAILABLE` reuse were
  confirmed and left unchanged.
- P4: run `48973202504` fails all six quality jobs at `Tests`; logs return HTTP 403 and
  annotations expose only exit code 1. The candidate tree passes locally on Python
  3.11.18/3.12.16/3.13.15, in a depth-1 tagless clone, in a fresh latest-dependency venv,
  and with `pwsh` 7.4.6 (`725 passed`). SignTool cannot explain the Ubuntu failures. Two
  bootstrap tests were hardened for Windows/root portability, but the remote cause is not
  established.
- Verification: `720 passed, 5 skipped`; `725 passed` with `pwsh`; coverage `92%` (7074
  statements, 578 missed); Ruff check/format clean (201 files); Mypy clean (69 source
  files); security invariants OK; `doctor 1.0.0`; `git diff --check` clean.
- Not done: commit, push, tag, publish, bundle rebuild, pin update, ADR, or Windows-native
  and real-Authenticode execution. The V1.1 release remains `NOT READY`.

> **Release-state correction (verified 2026-12-12).** The annotated tag `v1.0.0` exists
> locally and on `origin` and points at `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (tag
> object `a65133da818b43cd88d43e47db65d4a9dc53db30`); GitHub Release `v1.0.0` was published
> on 2026-12-05. That tag predates the rebranding, the MIT license commit, and every V1.1
> change; its rule catalog is `2026.12.2`, and its published wheel/sdist declare
> `License: Proprietary` with no `LICENSE` file. Earlier statements in this note that the
> tag was not created were wrong. The V1.1 tree remains unreleased; do not reuse or move
> `v1.0.0`. See [phases/V1_1_FINALIZATION_REPORT.md](phases/V1_1_FINALIZATION_REPORT.md).

## V1.1 Phase 4 target coverage and policy (2026-12-12)

- ADR-0026 accepted 2026-12-11 by the owner (option 1: coverage gap → `PARTIAL` + default
  policy failure). Rule catalog `2026.12.5`; report schema `1.0`, package version `1.0.0`,
  engine pin `d39dd988efdc314234e1d329e03ffc9346fadc8a`, exit-code meanings, default
  `fail_on`, and `--allow-incomplete` semantics are unchanged. No target execution.
- `platform/targets.py` owns `VALIDATED_TARGET_OSES` (`{HostOS.WINDOWS}`),
  `target_is_outside_validated_coverage()`, and `target_coverage_gap()`. An unknown target or
  an explicit/inferred Linux/macOS target is an audit-level coverage gap.
- `engine/runner.py` marks completeness `PARTIAL` when a target gap exists and forwards the
  reason; `engine/readiness.py` appends it to `readiness.coverage_gaps`. `engine/policy.py`
  is unchanged because the existing incomplete-audit rule already fails the default policy.
- The fingerprint module emits `PROJ-012` (`HIGH`/`WARNING`/confidence `HIGH`, "Target is
  outside validated release coverage") for a known non-Windows target. An unknown target
  keeps `PROJ-009` and emits no `PROJ-012`.
- The CLI prints a `Coverage gaps:` list after readiness. `--allow-incomplete` may pass the
  policy for a non-Windows/unknown audit but readiness stays `REVIEW_REQUIRED`.
- Windows behavior and rule-level `NOT_APPLICABLE` are unchanged; ADR-0007 is amended only at
  the audit claim level.
- Fixture `tests/fixtures/projects/linux_classifier/` (inferred Linux). Tests cover explicit
  Windows, explicit non-Windows, unknown/unsupported targets, missing/malformed target info,
  completeness/readiness/policy/exit-code consistency, unchanged Windows behavior, and
  schema validity (positive and negative).
- Verification: `696 passed, 5 skipped`; coverage `92%` (6930 statements, 578 missed); Ruff
  check/format clean (200 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell execution tests
  (`pwsh` absent on this Linux host).
- Graphify refreshed after the change; queries resolve `target_coverage_gap`,
  `target_is_outside_validated_coverage`, `PROJ-012`, and the Phase 4 tests. The bundle was
  rebuilt from the combined working tree and verified (`source_tree: "modified"`, engine
  `1.0.0`, pin `d39dd98`); it is a local unreleased artifact.
- Not done: commit, tag, push, publish. Windows/PowerShell, Python 3.11/3.12, and
  Authenticode execution remain CI or Windows-host evidence.

## V1.1 Phase 3 coverage-aware artifact inspection (2026-12-11)

- Rule catalog `2026.12.4`, report schema `1.0`, package version `1.0.0`, engine pin
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`, CLI, and audit exit codes are unchanged. No
  diagnostic-rule ID, readiness, policy, or schema change. ADR-0025 is accepted.
- `parsing/artifact.py` keeps `os.walk(followlinks=False)` and the no-follow boundary. It now
  exposes `skipped_entries` (deliberate symlink skips), `scan_errors` (genuine read/stat
  failures and exhausted bounds), `partial`, and `incomplete_reason`. A symlink or reparse
  point is never opened, resolved, or traversed.
- `modules/artifacts/module.py` no longer aborts on a non-fatal partial inventory. A shared
  `add_evidence` reports positive findings; `add_absence` emits `PASSED` only when the
  inventory is complete, otherwise `SKIPPED`/`CAPABILITY_UNAVAILABLE` with the reason.
  `ART-005` requires a complete inventory even for positive `INFO` findings;
  `NOT_APPLICABLE` is used only on a complete inventory.
- `SYS-003` stays for a fatal root error, stat/read failure, malformed PE data, and exhausted
  limits. A benign skipped symlink does not raise it and stays visible in module notes,
  check details, and `completeness.skipped_checks`.
- `modules/security/module.py` reports `SEC-004`/`SEC-005` visible hits and skips only a
  clean absence on a partial inventory. `SEC-001`–`SEC-003` report visible hits; a clean
  result requires the project scan and artifact inventory to be complete. `SEC-006`–`SEC-010`
  use strict main selection on a partial inventory, disabling the "only visible executable"
  fallback; a positively identified visible unsigned main still produces `SEC-006`.
- `modules/support.py` `select_main_executable(..., strict=True)` refuses the single-visible
  fallback. Partial Qt/Tk positive evidence remains out of scope.
- Tests: symlinked file, symlinked directory, expected-executable symlink, external target,
  visible secret/database/debug evidence, unsigned and wrong-architecture visible
  executables, invalid runtime DLL, missing Qt plugin, empty-directory suppression, nested
  layout, max-file/max-total-byte limits, empty artifact, and a clean complete artifact.
- Verification: `675 passed, 5 skipped`; coverage `92%` (6910 statements, 579 missed);
  Ruff check/format clean (198 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell execution
  tests (`pwsh` is absent on this Linux host).
- Graphify: `graphify update .` exited `0` and produced 2487 nodes, 7343 edges, 188
  communities. Follow-up queries resolved `ArtifactInventory`, `incomplete_reason`,
  `_skipped_absence`, `_record_scan_errors`, and the new `test_partial_artifact_*` cases.
- Not done: commit, tag, push, publish, or Phase 4 work. Windows/PowerShell execution and
  Python 3.11/3.12 remain CI evidence. The bundle was rebuilt from the combined working tree
  (126 files, 1,265,979 bytes, `source_tree: "modified"`, engine `1.0.0`, pin `d39dd98`) and
  `scripts/verify_engine.py` exited `0` with no bytecode caches.

## ADR-0025 accepted — Phase 3 decision record (2026-12-11)

- [ADR-0025](adr/ADR-0025-coverage-aware-artifact-inspection.md) is **Accepted** (proposed
  2026-12-10, accepted 2026-12-11). It authorizes only the Phase 3 `ART-*`/`SEC-*`
  coverage-aware changes described in its normative tables.
- The decision keeps the no-follow boundary; evaluates positive evidence from visible
  regular files; turns absence-based conclusions into `SKIPPED`/`CAPABILITY_UNAVAILABLE` on
  a partial inventory; keeps `completeness=PARTIAL` and readiness `REVIEW_REQUIRED`; and
  preserves schema `1.0`, rule IDs, severities, confidences, and the default
  incomplete-audit policy failure.
- A benign symlink does not raise `SYS-003`; genuine read/parse errors and exhausted limits
  still do. `SEC-006`–`SEC-010` do not use the "only visible executable" fallback on a
  partial inventory. Partial Qt/Tk positive evidence is a documented follow-up.

## V1.1 Phase 2 provisioning environment hardening (2026-12-10)

- Rule catalog `2026.12.4`, report schema `1.0`, package version `1.0.0`, engine pin
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`, CLI, and audit exit codes are unchanged. No
  diagnostic rule, readiness, policy, or schema change.
- POSIX cache resolution is now a validated function (`resolve_cache_home`). It prefers an
  absolute `XDG_CACHE_HOME`, otherwise an absolute `HOME` plus `.cache`, then appends
  `python-desktop-release-auditor`. Empty variables are unset. Relative values, control
  characters, a non-directory cache entry, a cache path inside the current working
  directory (unless that directory is `HOME`), and an unwritable existing parent are
  `PROVISION_FAILED code=18` before any directory is created. The old
  `HOME: unbound variable` raw failure is gone.
- The cache-inside-project rule is enforced for projects under the home directory too:
  only `cwd == HOME` is allowed when the resolved cache is inside the current directory.
  New POSIX and PowerShell regression tests cover this case.
- Windows resolves an absolute `LOCALAPPDATA`, otherwise
  `%USERPROFILE%\AppData\Local`, then appends `python-desktop-release-auditor`. The
  POSIX-style `$HOME/.local/share` fallback was removed. Relative/unresolved locations are
  `code=18`. Bundle discovery only uses absolute `APPDATA`/`HOME` roots.
- `code=11` now prints every candidate name (`AUDITOR_PYTHON`, `python3`, `python` or
  `py -3`), readable version, resolved path, support status, and whether `AUDITOR_PYTHON`
  was supplied and rejected. It never executes project files and never installs Python or
  dependencies.
- `AUDITOR_PREFLIGHT=1` prints one JSON object and exits `0` without cloning, fetching,
  creating the cache, writing a report, executing inspected code, or claiming an audit. It
  reports OS/shell, Python candidates/selection, Git, cache validation, bundle availability,
  network requirement, and expected failure code. It is opt-in; there is no
  `doctor preflight` command.
- Provisioning codes are `10`–`18`; codes `10`–`17` keep their meanings, `18` is new, and
  runner failures remain `20`. Audit exit codes stay `0|1|2|3`.
- The bundle was rebuilt with `scripts/build_agensi_bundle.py --force --allow-dirty` from
  the uncommitted tree. It contains 125 files and 1,231,868 bytes, records
  `source_tree: "modified"`, engine `1.0.0`, and pin `d39dd98`; canonical `SKILL.md` is
  byte-identical, no `__pycache__`/`.pyc` files are present, and
  `scripts/verify_engine.py` passes on the extracted ZIP.
- Verification: `659 passed, 5 skipped`; coverage `92%` (6832 statements, 567 missed);
  Ruff check/format clean (197 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell execution
  tests (`pwsh` is absent on this Linux host). Windows/PowerShell behavior is static-test
  and CI evidence, not local execution proof.
- Not done: commit, tag, push, publish, or Phase 3 work.

## V1.1 Phase 1 correctness fixes (2026-12-09)

- Rule catalog `2026.12.4` (changed for the `RES-003` metadata); report schema `1.0`,
  package version `1.0.0`, CLI, and import package are unchanged. No target execution,
  dependency installation, auto-fix, or Phase 2 work was added.
- Dependency inspection now has two separate maps. `_IMPORT_OVERRIDES` includes
  `pyside6_essentials` → `pyside6`, so Essentials satisfies `DEP-001`.
  `_SUPPORT_DISTRIBUTIONS` maps `pyqt6_qt6`/`pyqt6_sip` → `pyqt6` and
  `pyside6_essentials`/`pyside6_addons` → `pyside6` for `DEP-002` only. PyQt6 support
  packages never satisfy a missing `PyQt6` binding; they count as used only when
  first-party source imports `PyQt6`. `DEP-002` finding titles include the dependency name,
  so same-line declarations no longer collapse into one fingerprint.
- `ART-003` validates a strict CPython runtime DLL name (`python3.dll`,
  `python3<digits>.dll`, debug variants such as `python311_d.dll`), nonzero size, and a
  parseable PE DLL header. `pythoncom.dll`, zero-byte files, malformed files, and unrelated
  names are `WARNING`; no-DLL stays `WARNING`; one-file mode stays `NOT_APPLICABLE`.
- Packager detection parses the `setup.py` AST for bounded `cx_Freeze`/`py2exe` imports and
  canonical `setup()` option keys (`build_exe`, `py2exe`). It never executes `setup.py`.
  Unsupported packagers produce `SYS-005`/`UNSUPPORTED_PACKAGER` and no `PROJ-008`; the
  audit remains incomplete and exits `1`. A project without a recognized packager still
  reports `PROJ-008`.
- `RES-003` now says “Resource is not covered by statically visible PyInstaller datas” and
  its finding description states that `--add-data`, build scripts, and environment-driven
  build commands are not interpreted. The finding still fires for a static-spec miss; no
  build-command parsing was added.
- `docs/RELEASING.md` and `SKILL.md` explain that `engine_revision` is the pinned engine
  revision and that wrapper files are covered by their own manifest hashes.
- New fixtures: `pyside6_essentials`, `pyqt6_support_full`, `pyqt6_support_only`,
  `unused_qt_support`, `packager_cxfreeze_setup`, `packager_py2exe_setup`.
- Verification: `644 passed, 1 skipped` (the `pwsh` clone test); coverage `92%` (6832
  statements, 567 missed); Ruff check/format clean; Mypy clean (69 source files); security
  invariants OK; `doctor 1.0.0`. Phase 1 reports validated against
  `schemas/report.schema.json` with catalog `2026.12.4`.
- `dist/agensi-bundle/` was not rebuilt during Phase 1; Phase 2 rebuilt and verified it
  from the combined working tree. Windows/PowerShell, Python 3.11/3.12, and a real
  marketplace upload remain CI or Windows-host evidence.

## V1.1 Phase 0 planning (2026-12-08)

- Baseline re-verified at `e5f902c`; `doctor 1.0.0`; rule catalog `2026.12.3`; report
  schema `1.0`; `626 passed, 1 skipped` (the `pwsh` clone test); coverage `92%`; Ruff,
  format, Mypy, and security invariants clean.
- The evidence-based plan is [phases/V1_1_ROADMAP.md](phases/V1_1_ROADMAP.md). It
  classifies confirmed defects, likely defects, environment limitations, documentation
  improvements, and feature candidates, and defines exact Phase 1 acceptance criteria.
- Confirmed reproducible defects: one artifact symlink aborts all ART checks and cascades
  into security checks; `ART-003` accepts a zero-byte `python311.dll` or `pythoncom.dll`;
  `PySide6-Essentials` and PyQt6 support distributions produce DEP false positives;
  canonical `setup.py` `cx_Freeze`/`py2exe` configurations are missed; `RES-003` is
  misleading when a build script uses `--add-data`; POSIX provisioning fails raw when
  `HOME` is unset and accepts a relative cache path.
- Likely defects needing owner/ADR decisions: an explicit non-Windows target can reach
  `READY_FOR_MANUAL_VALIDATION`; an unknown target is `REVIEW_REQUIRED` but the default
  policy exits `0`.
- Feature candidates deferred beyond V1.1: Qt GUI library coverage, installer signature
  checks, AppImage/py2app/build-system detection.
- No production code, package version, report schema, test fixture, or release artifact
  changed in Phase 0. Do not start runtime execution (Phase 7) without a superseding ADR
  to ADR-0009.

## Offline bundle and provisioning hardening (2026-12-07, committed and pushed)

`SKILL.md` is canonical and pins the immutable full commit
`d39dd988efdc314234e1d329e03ffc9346fadc8a` (the pinned engine revision). The multi-file
bundle is now the preferred restricted/offline path; standalone provisioning is the
network-dependent fallback.

- `engine-manifest.json` (`manifest_version` `1`) records the product, engine version, full
  Git revision, `source_tree` (`clean`/`modified`), required files, and a SHA-256 hash and
  byte size for every other bundle file. The manifest excludes itself. It is an integrity
  and consistency record, not a signature or publisher authentication.
- `scripts/verify_engine.py` checks the manifest format, product, pinned revision, required
  files, every hash, the verifier hash, and rejects unlisted, symlinked, special, escaping,
  or non-regular entries. The same verifier is embedded byte-for-byte in the Bash and
  PowerShell bootstraps.
- Bundle discovery uses `AUDITOR_BUNDLE_DIR`, `<auditor-home>/bundle`, and the documented
  per-user Agensi/Claude/OpenCode/Codex skill roots. It never searches the inspected
  project or the current working directory and never executes a project `doctor.py`.
- The generated runner re-verifies the manifest, revision, hashes, verifier hash,
  interpreter, and launcher version before every audit. A failed check is
  `ENGINE_INVALID code=20`.
- `scripts/sanitize_git_error.py` is the canonical fail-closed sanitizer, embedded
  byte-for-byte in both bootstraps. It masks URL credentials, redacts authorization and
  token/password/secret assignments, removes known token shapes, replaces the home
  directory with `~`, strips control characters, and truncates the line. If it fails, the
  detail is empty and only the generic classification is reported; raw Git output is never
  printed.
- POSIX staging uses `mktemp -d`; Windows uses an exclusive random GUID directory. The
  bootstrap never pre-deletes a guessed path and removes only the directory it created. The
  temporary Git error log is removed on success and failure.
- The POSIX block requires Bash 3.2+ and fails with `PROVISION_FAILED code=17` under `sh`.
  Provisioning codes were `10`–`17` at that time; Phase 2 added `18`; runner failures remain
  `20`.
- Tests: `tests/integration/test_skill_bootstrap.py` covers the pinned clone, offline cache
  reuse, unrelated/modified/different-revision/unexpected-origin caches, missing Git,
  unreachable repository, missing revision, valid bundle with no Git call, a real offline
  bundle audit that writes a JSON report through the actual engine, DNS failure with no
  report, tampered/unlisted/missing-manifest/wrong-revision bundles, verifier and bundle
  tampering after provisioning, fail-closed sanitization, a separate-shell runner
  invocation, a pre-existing predictable temporary directory, and pin/sanitizer/verifier
  consistency. The full suite was 626 passed, 1 skipped (`pwsh` clone test), 92% coverage
  at that time; Phase 2 later extended the provisioning suite.
  `test_release_packaging.py` builds the real bundle, checks every manifest hash, and runs
  the verifier.
- A relative `--output` path is resolved against the audited project root, not the current
  working directory. This is existing Phase 6 behavior; it is documented in `docs/CLI.md`,
  `docs/CI.md`, `docs/REPORT_SCHEMA.md`, `docs/ARCHITECTURE.md`, and `README.md`, with a
  regression test in `tests/integration/test_phase6_reporting.py`. Use an absolute path when
  reports must go elsewhere.
- The Phase 1-era verification bundle was built from the committed tree and recorded
  `source_tree: "clean"` and `engine_revision` `d39dd98`. Phase 2 later rebuilt it from the
  combined working tree with `source_tree: "modified"`; see the Phase 2 section. It is not
  a tagged release artifact.
- Windows PowerShell is statically checked on this Linux host; the PowerShell clone test
  runs when `pwsh` is present. Do not claim local Windows execution from this host.

## Engine regression fixes (2026-12-06, committed in `d39dd98`)

- `INST-002` now checks `[Dirs]` and `[Files]` destinations with case-insensitive,
  separator-normalized user-data segments (`userdata`, `user_data`, `user-data`, `appdata`,
  `saves`, and related names).
- `INST-004` detects whole-`{app}` uninstall deletion only when user-data paths exist and
  includes them in evidence.
- `DEP-006` flags a maintained catalog of development tools (`pytest`, `mypy`, `black`,
  `ruff`, `coverage`, and related tools) declared for production and imported by
  first-party source or listed as PyInstaller hidden imports. A declaration alone is not a
  finding.
- `summary.failed_modules` counts completed modules with at least one failed check; it is
  not an engine-error count. A dedicated engine test covers this.
- These fixes are in the pinned public revision; the standalone pin and the bundle include
  them.

## Product rebranding (2026-12-05)

The public identity is **Python Desktop Release Auditor** (short name **Release Auditor**),
with the tagline "Audit your Python desktop application before it reaches your users" and
the positioning "Security. Dependencies. Packaging. Release readiness."

- Updated the README, `SKILL.md`, active product documentation, CLI banners, report display
  strings, schema titles, package display metadata, and the Agensi bundle directory.
- Stable identifiers remain `python-desktop-release-doctor` (distribution), `doctor` (CLI),
  `release_doctor` (import), `release-doctor.toml` (config), the report filenames, rule
  IDs, report schema `1.0`, schema `$id`, and `tool.name` (ADR-0022).
- Licensing: the owner adopted the MIT License; the root `LICENSE` is authoritative and
  the package metadata, README, and docs agree (ADR-0023).
- Historical ADRs, phase records, and prompt archives keep the previous name where it is
  historically accurate.
- Rebranding-pass verification (2026-12-05): 578 tests, 92% coverage, Ruff check/format
  clean (194 files), Mypy clean (69 source files), security invariants OK, `doctor 1.0.0`,
  sdist/wheel `twine check` PASSED, clean wheel install works, and the 121-file bundle
  launcher runs without bytecode caches. Current counts are in the canonical-state table in
  §2 (`675 passed, 5 skipped`).

## Windows CI path normalization (2026-12-05)

Windows matrix jobs failed because some producers stored project-relative paths with
`str(path.relative_to(root))` (backslashes on Windows) while others used `.as_posix()`.
The same file could appear twice, for example `src/acme_notes/main.py` from a declared
entry point and `src\acme_notes\main.py` from the source scan, so deduplication and sorting
differed from Linux.

- Added `src/release_doctor/io/paths.py` with `relative_posix_path()` and
  `normalize_relative_path()`; absolute POSIX, drive, and UNC paths are preserved.
- Normalized fingerprint entry points/source scans, nested projects, `files_present`,
  requirement sources, spec/Inno Setup/archive file labels, artifact inventory, scan
  warnings, parse-error labels, and framework/Flet configuration warnings before
  deduplication, sorting, or storage.
- Consolidated the duplicated `_relative(...).as_posix()` helpers in security, installer,
  framework usage, and artifact parsing onto the shared utility.
- `ast.parse` receives the POSIX relative filename, so syntax-error text cannot leak a
  host-native absolute path into `parse_errors`/`spec_errors`.
- Installer directive text such as `Source: dist\Demo.exe` is unchanged; only the `.iss`
  file label is normalized.
- Recorded in [ADR-0021](adr/ADR-0021-posix-project-relative-paths.md),
  [ARCHITECTURE.md](ARCHITECTURE.md), [REPORT_SCHEMA.md](REPORT_SCHEMA.md), and
  [TEST_STRATEGY.md](TEST_STRATEGY.md).

Verification on Linux: `567 passed`; Ruff check clean; 189 files formatted;
Mypy clean (69 source files); security invariants OK (69 source files). Windows host
execution remains CI evidence; the local host is Linux.

> **2026-12-05 V1 release preparation:** The repository is prepared for the first V1 release
> at version `1.0.0`. The sdist is now a curated allowlist, `CHANGELOG.md` exists, the Agensi
> bundle is built by `scripts/build_agensi_bundle.py`, GitHub Actions are pinned to commit
> SHAs, release tooling is declared in the `release` extra, and `.obsidian/plugins/` is
> gitignored. (The `v1.0.0` tag was created later that day at `1a14dc0`; see the
> release-state correction at the top of this note.) Start with
> [RELEASING.md](RELEASING.md), [CHANGELOG.md](../CHANGELOG.md),
> [status/CURRENT_STATUS.md](status/CURRENT_STATUS.md), and
> [ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md).
>
> **2026-12-05 blocker remediation:** private local paths and the Graphify workspace URL
> were removed from this note; internal session/status/phase/prompt/agent-workflow docs are
> excluded from the sdist and bundle; `.opencode/` is local and gitignored; bundle
> verification uses `PYTHONDONTWRITEBYTECODE=1`; the release workflow now has a quality
> gate. The project is now MIT licensed (ADR-0023); marketplace distribution still
> requires owner approval.

> **2026-12-05 update:** Phase 8 is complete. The production registry contains
> `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`, `installer`, and
> `security`; 538 tests pass; coverage is 91%; Ruff and Mypy are clean. Phase 8 adds the
> Agensi `SKILL.md`, a bundled launcher, cross-platform CI/release workflows, user
> documentation, a security review, and a performance harness. Start with
> [CURRENT_STATUS.md](status/CURRENT_STATUS.md), [NEXT_STEPS.md](status/NEXT_STEPS.md),
> [phases/PHASE_08.md](phases/PHASE_08.md), and [RELEASING.md](RELEASING.md).

> **2026-12-05 release audit:** A pre-release audit re-ran the full verification set,
> exercised the CLI against the fixtures, reviewed the security boundary, and reviewed
> `SKILL.md`. Result: READY for the release checklist, with non-blocking items recorded in
> [CURRENT_STATUS.md](status/CURRENT_STATUS.md) and [NEXT_STEPS.md](status/NEXT_STEPS.md).
> Documentation fixes aligned `INST-002`/`INST-003` confidence, the `SKILL.md` readiness
> definitions and bundle layout, the `ARCHITECTURE.md` status/layout, and the report summary
> documentation. No application code or diagnostic rule changed.

## Phase 8 completion (2026-12-05)

### What changed

- Added `SKILL.md`: the Agensi orchestration contract. It runs the CLI and interprets the
  authoritative JSON report; it does not reimplement checks or invent findings.
- Added `scripts/doctor.py` (bundled launcher), `scripts/check_security_invariants.py`
  (static release gate), and `scripts/benchmark_large_project.py` (deterministic
  performance harness).
- Added `.github/workflows/ci.yml` (Linux + Windows, Python 3.11–3.13, lint/format/type
  check/tests/security/smoke/clean-install) and `.github/workflows/release.yml`
  (tag-triggered sdist/wheel build, verification, and GitHub release publication).
- Added `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`,
  `docs/RELEASING.md`, and `docs/security/PHASE_8_SECURITY_REVIEW.md`.
- Added ADR-0019 (Agensi bundle layout and CLI orchestration).
- Added `tests/integration/test_phase8_packaging.py` and updated the vault, status,
  roadmap, test strategy, architecture, product spec, and agent context.
- No diagnostic rule, report schema, or runtime-execution change.

### Verification evidence

```text
.venv/bin/python -m pytest -q
538 passed in 2.70s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
194 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (68 source files; subprocess allowlist: parsing/authenticode.py)
```

Clean install and packaging:

- Fresh `python3 -m venv` + `pip install .`: `doctor 0.1.0`; a static audit exits `0` and
  writes `release-doctor-report.json`.
- `python -m build` + `twine check`: `PASSED` wheel and `PASSED` sdist.
- Workflow YAML parsed: `ci.yml` jobs `package`, `quality`, `security`; `release.yml` jobs
  `build`, `publish`, `verify`.

Performance:

- 500 modules / 200 resources / 3 repeats: wall median `0.796s`; reported audit `633 ms`.
- 2000 modules / 500 resources / 2 repeats: wall median `2.228s`; reported audit `2002 ms`.

### Phase 8 decisions a fresh session must not silently change

- `SKILL.md` orchestrates the CLI; it does not reimplement checks or upgrade findings.
- The bundle contains `SKILL.md`, `src/`, `scripts/`, and the linked docs; the installed
  `doctor` entry point remains primary and `scripts/doctor.py` is a fallback.
- Runtime execution remains deferred to V1.1; ADR-0009 is still in force.
- The Phase 8 version was `0.1.0`; the V1 release preparation sets `1.0.0` and the release
  manager creates the tag (see the top of this note).
- Windows/3.11/3.12 are CI evidence, not local claims.

### Known Phase 8 limitations

- Windows execution and Python 3.11/3.12 were not run on this Linux host.
- The Agensi layout is an assumption until a real marketplace upload confirms it.
- The performance harness is synthetic.
- The `expected.json` fixture-consolidation format is not applied to every fixture; tests
  use inline assertions.
- No tag was created from this Phase 8 commit. The published `v1.0.0` tag was created later
  that day at `1a14dc0`, before the rebranding and V1.1 work; see the release-state
  correction at the top of this note.

## Phase 6 completion (2026-12-05)

### What changed

- Added `reporting/json_report.py`, `markdown_report.py`, and `html_report.py`; all three
  render the same evaluated `DoctorReport`. JSON is authoritative.
- Added `reporting/output.py`: fixed filenames, format selection, atomic writes, and an
  overwrite guard. Added `reporting/sanitize.py` for recursive redaction.
- Integrated the artifact manifest: `artifact-manifest.json` is written and
  `report.artifacts` is populated when an artifact is supplied and output is enabled.
- Added `cli/config.py`: strict `release-doctor.toml` parsing for `[policy]`, `[scan]`,
  and `[scan.limits]`; CLI > config > defaults precedence.
- Extended `AuditEngine` with policy parameters and added `--ci`, `--fail-on`,
  `--required-check`, `--allow-incomplete`, `--output`, `--format`, `--force`, `--config`,
  and `--exclude` to `doctor audit`; `--config` was also added to `doctor inspect`.
- Policy is now applied to every audit. Exit codes: `0` pass, `1` policy fail, `2`
  input/config/output error, `3` engine failure.
- Report writing is opt-in; a plain audit remains read-only. Existing files require
  `--force`. `--ci` writes JSON only and disables HTML.
- Added `docs/CI.md`, ADR-0018, and updated the schema, architecture, rules, security,
  test, roadmap, status, and vault documents.
- Added `tests/unit/test_config.py`, `tests/unit/reporting/test_report_writers.py`, and
  `tests/integration/test_phase6_reporting.py`; updated Phase 0–5 tests for policy exit
  codes and the new CLI output.

### Verification evidence

```text
.venv/bin/python -m pytest -q
511 passed in 2.43s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
179 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `missing_literal_resource --output ... --format all`: JSON/Markdown/HTML written;
  `REVIEW_REQUIRED`; policy FAIL; exit `1`.
- `unsigned_windows_artifact --artifact ... --output ... --format json`: `SEC-006` HIGH;
  `artifact-manifest.json` written; exit `1`.
- `healthy_resources --ci`: JSON only; incomplete coverage; policy FAIL; exit `1`.
- `missing_literal_resource --allow-incomplete --fail-on critical --ci`: policy PASS;
  exit `0`; readiness still `REVIEW_REQUIRED`.
- `secret_leak --output ... --format all`: secrets absent from all three formats;
  `BLOCKED`; exit `1`.

### Phase 6 decisions a fresh session must not silently change

- A plain audit is read-only. Writing requires `--output`, `--format`, or `--ci`.
- Existing output files are never overwritten without `--force`.
- JSON is authoritative; Markdown/HTML must not recompute findings or counts.
- `--ci` writes JSON and disables HTML; `--ci --format html|all` exits `2`.
- Policy is evaluated for every audit; `--ci` changes output/interaction only.
- Config precedence is CLI > config > defaults. Unknown keys exit `2`.
- HTML is self-contained, escaped, and uses inline CSS plus a restrictive CSP.
- No new diagnostic rules were added; the rule catalog version is unchanged.

## Phase 5 completion (2026-12-04)

### Scope resolution

`docs/phases/PHASE_05.md` describes a “Build Artifact & Release Validation” phase with
`ART-001`–`ART-010`. It conflicts with the canonical roadmap and Phase 4: the roadmap
defines Phase 5 as Security & Distribution Inspector (`SEC-*`, `INST-*`), and Phase 4
already implemented `ART-001`–`ART-008` with different meanings. The canonical roadmap was
followed. `PHASE_05.md` remains an unimplemented proposal.

### What changed

- Added `modules/security/` with `SecurityModule`: bounded project/artifact secret
  scanning (`SEC-001`–`SEC-003`), release-only database/debug checks (`SEC-004`,
  `SEC-005`), static PE certificate-table inspection and capability-gated `signtool verify`
  (`SEC-006`–`SEC-010`), and SmartScreen guidance (`SEC-011`).
- Added `modules/installer/` with `InstallerModule`: Inno Setup checks
  (`INST-001`–`INST-007`), NSIS/WiX/MSI detection (`INST-008`), and `.iss` auto-discovery.
- Added `io/redaction.py`: `PatternRedactor` and shared secret patterns.
- Added `parsing/secrets.py`: credential file classification and redacted text scanning.
- Added `parsing/authenticode.py`: `SignatureInfo`, `SigntoolVerifier`, and conservative
  output parsing.
- Extended `parsing/iss.py` with quote-aware parameters, positional `Source`, and
  section/directive helpers.
- Extended `parsing/pe.py` with certificate-table size and `has_signature`.
- Added shared executable selection to `modules/support.py`; the artifact module reuses it.
- Registered `installer` and `security`; seven production modules run in deterministic
  order.
- Added `SEC-*`/`INST-*` rule metadata; `RULE_CATALOG_VERSION` is `2026.12.2`.
- Added fixtures: `secret_leak`, `installer_overwrite`, `signed_valid_artifact`,
  `expired_certificate`, `nsis_project`, and signature artifact placeholders.
- Added unit, integration, and security tests.
- Added ADR-0017 and updated the architecture, rules, security, test, roadmap, status,
  agent-context, and vault documents.

### Verification evidence

```text
.venv/bin/python -m pytest -q
454 passed in 1.78s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6113 statements, 544 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
168 files already formatted

.venv/bin/mypy src
Success: no issues found in 62 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `secret_leak`: `SEC-002` CRITICAL, two `SEC-003` (HIGH/MEDIUM), `BLOCKED`.
- `unsigned_windows_artifact` + artifact: `SEC-006` HIGH, `REVIEW_REQUIRED`.
- `installer_overwrite`: `INST-002` HIGH, `INST-003` CRITICAL, `INST-004` HIGH,
  `REVIEW_REQUIRED`.
- `nsis_project`: `INST-008` INFO, `REVIEW_REQUIRED`.
- `signed_valid_artifact` + artifact on Linux: 0 findings, `REVIEW_REQUIRED` because
  SignTool is unavailable.

### Phase 5 decisions a fresh session must not silently change

- Static inspection only; never execute an executable, installer, or packaged app.
- The only subprocess is `signtool verify /pa /all <file>` with fixed arguments,
  `shell=False`, a timeout, and an output cap. Missing capability is `SKIPPED`, never a
  pass.
- Secrets are never copied into evidence, logs, stdout, stderr, or a report. Evidence
  records path, line, pattern class, and length only.
- `SEC-006` reports an absent certificate table; a present signature without a verifier is
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`. Catalog signing is not detected.
- `SEC-011` is guidance only; it never reports trust or reputation.
- Inno Setup is parsed as text; `[Run]`, `[UninstallRun]`, and `[Code]` are never executed.
  Constants are compared as text, not evaluated.
- NSIS/WiX/MSI are detection-only and produce `SKIPPED`/`UNSUPPORTED_PACKAGER`.
- No installer input makes the installer module `NOT_APPLICABLE`, not a coverage gap.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 5 limitations

- Authenticode verification requires SignTool; Linux can detect an absent certificate table
  but cannot validate a present signature.
- Signtool output is localized; unrecognized output becomes `UNVERIFIED`.
- Committed signature fixtures contain a synthetic certificate table, not a real signature.
- Secret detection is probabilistic; generic assignments are `MEDIUM`/`LOW`.
- Inno Setup is the only deeply parsed installer format.
- Installer heuristics are warnings, not proof of data loss.
- The security module is at 93% coverage; a few defensive error branches remain untested.

## Phase 4 completion (2026-12-03)

### What changed

- Added `modules/framework/` with `FrameworkModule` and `QT-001`–`QT-006`,
  `TK-001`–`TK-003`, `FLET-001`–`FLET-003`.
- Added `modules/artifacts/` with `ArtifactsModule` and `ART-001`–`ART-008`.
- Added `parsing/framework_usage.py`: AST framework API detection with import aliases and
  simple instance-type tracking, Flet build/asset configuration, and extension detection.
- Added `parsing/artifact.py`: bounded, symlink-safe release inventory. Development
  directories are recorded but not traversed; empty-directory detection is provided.
- Added `parsing/pe.py`: read-only PE header, section, and resource-directory parsing with
  `struct`; machine/subsystem/DLL/version-resource facts only.
- Added `reporting/artifact_manifest.py` and `schemas/artifact-manifest.schema.json`:
  deterministic sorted SHA-256 manifest with explicit completeness.
- Extended `parsing/pyinstaller_spec.py` with `EXE(name=...)` and `COLLECT(name=...)`.
- Added `QT-*`, `TK-*`, `FLET-*`, and `ART-*` to the rule catalog and bumped
  `rule_catalog_version` to `2026.12.1`.
- Registered `framework` and `artifacts` in `build_default_registry()`.
- Added project fixtures: `broken_pyside6`, `healthy_pyqt6`, `broken_tkinter`,
  `healthy_flet`, `broken_flet`, `artifact_wrong_arch`, `unsigned_windows_artifact`.
- Added deterministic artifact fixtures under `tests/fixtures/artifacts/` generated by
  `build_artifacts.py` from `tests/support/pe_builder.py`.
- Added ADR-0016 and updated the architecture, rules, schema, security, test, roadmap,
  status, and agent-context documents.

### Verification evidence

```text
.venv/bin/python -m pytest -q
378 passed in 6.08s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 5324 statements, 493 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
151 files already formatted

.venv/bin/mypy src
Success: no issues found in 56 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `healthy_pyside6` + artifact, Linux host: 5 modules, 48 checks, `DEP-009` INFO,
  `REVIEW_REQUIRED` because `ART-007` is skipped.
- `broken_pyside6` + artifact: `QT-001` HIGH, `REVIEW_REQUIRED`.
- `broken_tkinter` + artifact: `TK-001` HIGH, `TK-002` MEDIUM, `REVIEW_REQUIRED`.
- `artifact_wrong_arch` + artifact: `ART-002` HIGH, `REVIEW_REQUIRED`.
- `broken_flet`: `FLET-002` MEDIUM, `FLET-003` MEDIUM, `REVIEW_REQUIRED`.

### Phase 4 decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers,
  or executables (ADR-0003).
- Artifact-dependent framework checks are `SKIPPED`/`INPUT_NOT_PROVIDED` without an
  artifact. No missing-plugin finding without an artifact.
- Qt/Tk artifact checks are Windows-first; non-Windows targets make them
  `NOT_APPLICABLE`.
- `ART-007` is Windows-host-only; Linux/macOS skip it with `CAPABILITY_UNAVAILABLE`.
- `flet build` is `SKIPPED`/`UNSUPPORTED_PACKAGER`; `flet pack` is partial.
- Artifact traversal never follows symlinks and records development directories without
  traversing them. The manifest marks such an inventory incomplete.
- PE parsing is read-only; no load, map, import, or execution.
- The report `artifacts` field remains `null` until Phase 6.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 4 limitations

- Artifact checks are Windows-first; macOS/Linux artifact deep checks are out of V1 scope.
- Qt/Tk plugin/theme layouts vary across packager versions; checks are evidence-based and
  may lower confidence or skip when the layout is ambiguous.
- `ART-007` requires a Windows host in V1.
- Flet `flet build` internals are not inspected.
- Artifact inventory intentionally excludes development-directory contents.
- Custom PyInstaller hooks and build-backend package data remain invisible to resource
  coverage.

## Phase 3 completion (2026-12-03)

### What changed

- Added `modules/resources/` with `ResourcesModule` and `RES-001`–`RES-007`.
- Added `parsing/resource_paths.py`: AST resource-reference detection with explicit bases
  (`relative`, `cwd`, `source_dir`, `meipass`, `absolute`, `home`, `executable`, `dynamic`).
- Extended `parsing/pyinstaller_spec.py`: entry scripts, `datas`/`binaries` entries,
  `hiddenimports`, `pathex`, `hookspath`, `runtime_hooks`, `excludes`, collection calls,
  mode detection, unresolved expressions, and controlled parse errors. Specs are never
  executed.
- Added `parsing/archive.py`: bounded ZIP/TAR listing without extraction; marks absolute,
  traversal, NUL, drive-letter, and symlink entries unsafe.
- Added `parsing/iss.py`: Inno Setup section parser groundwork for Phase 5.
- Added `RES-001`–`RES-007` to the rule catalog and bumped `rule_catalog_version` to
  `2026.12.0`.
- Registered `resources` in `build_default_registry()`.
- Added fixtures: `missing_literal_resource`, `unlisted_pyinstaller_data`, `broken_pyqt6`,
  `healthy_resources`, `dynamic_resource_path`, `onefile_meipass_write`.
- Added ADR-0015 and updated the architecture, rules, security, test, roadmap, status, and
  agent-context documents.

### Verification evidence

```text
.venv/bin/python -m pytest -q
282 passed in 0.95s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 4134 statements, 382 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
130 files already formatted

.venv/bin/mypy src
Success: no issues found in 47 source files

.venv/bin/doctor --version
doctor 0.1.0
```

CLI evidence:

- `healthy_resources`: 3 modules, 28 checks, 0 findings,
  `READY_FOR_MANUAL_VALIDATION`.
- `missing_literal_resource`: `RES-001` HIGH and `RES-002` MEDIUM, `REVIEW_REQUIRED`.
- `unlisted_pyinstaller_data`: `RES-003` HIGH, `REVIEW_REQUIRED`.
- `onefile_meipass_write`: `RES-004` MEDIUM, `PASS_WITH_WARNINGS`.

### Phase 3 decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers, or
  executables (ADR-0003).
- Only `relative`, `cwd`, and `source_dir` references are existence-checked. Absolute paths
  are `RES-006`, dynamic paths are `RES-007`, and `sys._MEIPASS` is compared with `datas`
  but not existence-checked (ADR-0015).
- A bare string literal is not a resource. Detection requires a recognized consumer API or
  a resource-like suffix.
- `RES-002` is a heuristic warning, never `FAILED`. `RES-007` is `LOW`/`LOW`, never
  `FAILED`.
- `RES-003` coverage is uncertain when the spec has unresolved resource expressions,
  collection calls, or unmatched globs; confidence drops to `LOW`.
- Malformed spec → `RES-003` `SKIPPED` (`INPUT_NOT_PROVIDED`); source parse errors →
  `SYS-003` `ERROR` without crashing other modules.
- The canonical rule prefixes remain `PROJ`/`DEP`/`RES`/`QT`/`TK`/`FLET`/`ART`/`INST`/
  `SEC`/`RUN`/`SYS`. The master prompt's `IMP`/`PYI` suggestions were mapped to existing
  prefixes (ADR-0015).
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

### Known Phase 3 limitations

- Custom PyInstaller hooks and build-backend package data are not visible.
- Resources generated during the build may not exist in the source tree.
- Extensionless resources are recognized only through a recognized loader API and a path
  separator.
- The Inno Setup parser is groundwork only; installer findings belong to Phase 5.

### Prompt archives

- Phase 2: `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- Phase 3: `docs/phases/PHASE_03.md_O3.md`
- Phase 3 canonical record: `docs/phases/PHASE-3-RESOURCES-PATHS.md`

## Phase 2 record (historical)

Phase 2 already existed in the repository. Instead of rewriting it, I audited it against
the Phase 2 master prompt and closed the gaps:

- Added project version extraction and version-conflict reporting.
- Added local project interpreter detection from `.python-version`, `.tool-versions`,
  Pipfile, and uv configuration, kept separate from the inspection interpreter.
- Added detection evidence (`Detection`, `DetectionEvidence`) and confidence for
  dependency managers, build backends, packagers, frameworks, and entry points.
- Added ranked entry-point candidates from `[project.scripts]`, `[project.gui-scripts]`,
  Poetry scripts, `setup.cfg`/`setup.py` entry points, AST main guards, and conventional
  filenames.
- Added bounded scan metadata: files inspected/skipped, warnings, parse errors, and
  `complete=false` when a limit or unreadable source is encountered.
- Added conservative target inference from a single OS classifier; architecture remains
  `unknown` unless `--target` supplies it.
- Added framework alternatives and ambiguity for multi-framework projects.
- Added dependency-manager, packager, project-root, and target ambiguities.
- Added Poetry dependency parsing (including groups) so declared frameworks are evidence.
- Added `doctor inspect --verbose` and `doctor inspect --exclude`.
- Added an honest `INCOMPLETE` display when fingerprinting cannot parse metadata.
- Added ADR-0014 and updated the authoritative docs, schema, README, and agent context.
- Archived the Phase 2 master prompt under `docs/prompts/`.

## 2. Current canonical state

| Item | Value |
|---|---|
| Public identity | **Python Desktop Release Auditor**; short name **Release Auditor** (ADR-0022) |
| Production modules | `fingerprint`, `dependencies`, `resources`, `framework`, `artifacts`, `installer`, `security` |
| Report writers | JSON, Markdown, HTML (Phase 6) |
| Artifact manifest | Written when an artifact is supplied and output is enabled |
| Configuration | `release-doctor.toml` policy/scan/limits (Phase 6) |
| CI policy | `--ci`, `--fail-on`, `--required-check`, `--allow-incomplete`; exit codes `0|1|2|3` |
| Cross-platform CI | Linux + Windows, Python 3.11–3.13; clean-install package job |
| Release workflow | Tag-triggered sdist/wheel build, `twine check`, wheel verification, GitHub release |
| Runtime execution | None (V1.1; ADR-0009) |
| SignTool trust | ADR-0027 accepted; Increment 1 implemented; Increment 2 blocked; `SIGNTOOL` false; no SignTool execution |
| ACL inheritance | ADR-0027 Amendment 1 accepted (Option B); inherit-only ACEs evaluated on children; children inspected directly; no blanket `CREATOR OWNER` exemption |
| `SKILL.md` | Canonical; pins full SHA `d39dd988efdc314234e1d329e03ffc9346fadc8a`; Bash 3.2+ and PowerShell 5.1+; bundle is byte-identical (ADR-0019, ADR-0024) |
| Bundle layout | `python-desktop-release-auditor/` containing `SKILL.md` + `src/` + `scripts/` + `schemas/` + `engine-manifest.json` + public docs; built by `scripts/build_agensi_bundle.py` (ADR-0020, ADR-0022) |
| Bundle integrity | `engine-manifest.json` (`manifest_version` 1) + `scripts/verify_engine.py`; embedded byte-for-byte in both bootstraps; integrity record, not a signature |
| Git-error handling | `scripts/sanitize_git_error.py`, fail-closed; raw Git output and credentials are never printed |
| Python baseline | 3.11+ |
| Runtime dependencies | None (stdlib only) |
| Tests | **818 passed, 44 skipped** (39 Windows-native + 5 PowerShell; remediation 4 Windows follow-up) |
| Coverage | **89%** (7597 statements, 799 missed) |
| Rule catalog | `2026.12.5` |
| Ruff | Clean |
| Mypy | Clean, 71 source files |
| CLI version | `doctor 1.0.0` (V1.1 tree unreleased; published `v1.0.0` is pre-rebranding) |

## 3. Implemented fingerprinting capabilities

- Project structure: source/test/build/dist dirs, config files, nested projects, monorepo
  candidates, bounded by `scan_files`.
- Metadata: name, version, Python requirement, classifiers, dependencies, scripts,
  warnings, conflicts.
- Python versions: declared requirement, local project interpreter, inspection
  interpreter.
- Dependency managers: Poetry, uv, PDM, Pipenv, pip/requirements, Setuptools legacy.
- Build backends: Setuptools, Hatchling, Flit, Poetry Core, PDM, uv, custom.
- Packagers: PyInstaller, Nuitka, Flet, pyside6-deploy, Briefcase, cx_Freeze, PyOxidizer,
  py2exe.
- Frameworks: Tkinter, PySide6, PyQt6, Flet, with primary/alternatives/ambiguity.
- Entry points: declared scripts HIGH, main guard + call MEDIUM, convention LOW.
- Environment: host facts from the audit host; target explicit or inferred from one OS
  classifier; unknown otherwise.

## 4. Key files

Created:

- `src/release_doctor/parsing/project_structure.py`
- `docs/adr/ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference.md`
- `docs/prompts/README.md`
- `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- Phase 2 fixtures under `tests/fixtures/projects/`:
  `standard_setuptools`, `poetry_project`, `uv_project`, `hatchling_project`,
  `flit_project`, `pdm_project`, `pyqt6_app`, `flet_app`,
  `pyinstaller_dependency_only`, `windows_classifier`, `nested_projects`,
  `false_positive`, `empty_project`, and `conflicting_managers_and_frameworks`.
- `tests/unit/parsing/test_project_metadata_extended.py`
- `tests/unit/modules/test_fingerprint_extended.py`
- `tests/unit/test_safe_fs_scan.py`
- `tests/integration/test_inspect_phase2.py`

Modified (high signal):

- `src/release_doctor/domain/models.py`
- `src/release_doctor/parsing/project_metadata.py`
- `src/release_doctor/parsing/python_ast.py`
- `src/release_doctor/modules/fingerprint/module.py`
- `src/release_doctor/io/safe_fs.py`
- `src/release_doctor/cli/inspect.py`
- `src/release_doctor/cli/app.py`
- `src/release_doctor/cli/context.py`
- `src/release_doctor/engine/context.py`
- `src/release_doctor/engine/runner.py`
- `schemas/report.schema.json`
- `README.md`, `AGENTS.md`, and the authoritative docs/ADR index.

## 5. Verification evidence

Run from the repository root:

```bash
.venv/bin/python -m pytest
# 196 passed

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
# TOTAL 3120 statements, 269 missed, 91%

.venv/bin/ruff check .
# All checks passed!

.venv/bin/ruff format --check .
# 97 files already formatted

.venv/bin/mypy src
# Success: no issues found in 42 source files

.venv/bin/doctor --version
# doctor 0.1.0
```

Do not claim these results without rerunning them in the new session.

## 6. CLI examples

```bash
.venv/bin/doctor inspect tests/fixtures/projects/healthy_pyside6 --target windows-x64
.venv/bin/doctor inspect tests/fixtures/projects/healthy_pyside6 --target windows-x64 --verbose
.venv/bin/doctor inspect tests/fixtures/projects/ambiguous_frameworks --target windows-x64
.venv/bin/doctor inspect tests/fixtures/projects/windows_classifier
.venv/bin/doctor inspect tests/fixtures/projects/malformed_pyproject --target windows-x64
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target windows-x64
```

Expected highlights:

- Healthy PySide6: `Scan status: COMPLETE`, framework `PySide6`, packager `PyInstaller`,
  no fingerprint findings.
- Ambiguous: `Framework: ambiguous`, `Additional frameworks: PyQt6, PySide6`, `PROJ-006`.
- Windows classifier without `--target`: `Target: windows-unknown (INFERRED)`.
- Malformed TOML: `Name: unknown (fingerprinting did not complete)`,
  `Scan status: INCOMPLETE`, `SYS-003`.
- Healthy audit: `READY_FOR_MANUAL_VALIDATION`; the dependency module may emit INFO
  `DEP-009` for native Qt packages.

## 7. Decisions a fresh session must not silently change

- Static inspection only; never import/execute target code, specs, backends, installers,
  or executables (ADR-0003).
- Host is not target. Explicit `--target` wins; inference only from one OS classifier;
  architecture stays `unknown` unless explicit (ADR-0014).
- Ambiguous frameworks keep `framework=None`, list all `frameworks`, and record an
  ambiguity. Do not guess a primary.
- Packager dependency evidence is MEDIUM; only configuration/spec evidence is HIGH.
- `requirements.txt` alone is MEDIUM manager evidence, not proof of the sole workflow.
- Multiple high-confidence managers (for example `poetry.lock` + `uv.lock`) leave
  `dependency_manager=None`. One high-confidence manager plus a requirements export may
  be the primary, but the alternative is still reported.
- The `conflicting_managers_and_frameworks` fixture verifies Poetry + uv + pip, PySide6 +
  PyQt6, and `main.py` + `app.py` produce candidates and ambiguity, not a guessed winner.
- Scan limits and unreadable source produce `INCOMPLETE` and warnings, not a crash or a
  silent pass.
- A skipped check is never a pass; incomplete coverage must not become
  `READY_FOR_MANUAL_VALIDATION` unless the rules explicitly allow it.
- No report writers, `--ci`, `--fail-on`, runtime execution, or `SKILL.md` before their
  phases.

## 8. Known limitations

- Dynamic dependency declarations and dynamic versions are reported, not resolved.
- Version-specifier comparison is textual, not full PEP 440 equivalence.
- Target architecture inference is not implemented; use `--target`.
- Custom build backends are detected but not deeply understood.
- Import-name overrides in dependency inspection are a maintained allowlist.
- Framework source scanning excludes tests, docs, scripts, virtualenvs, build output,
  caches, and vendored trees.
- Full Graphify document indexing needs an LLM API key; the local code graph is updated
  with `--code-only`. The Obsidian vault is the durable documentation store.

## 9. Fresh-session start

Read, in order:

1. `AGENTS.md`
2. `docs/agent-context.md`
3. `docs/SESSION_STATE.md`
4. This note
5. `docs/PHASE_ROADMAP.md` Phase 8
6. `docs/REPORT_SCHEMA.md`
7. `docs/SECURITY_MODEL.md`
8. `docs/CI.md`
9. `docs/phases/PHASE_08.md`
10. `docs/RELEASING.md`
11. `docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md`

Then run:

```bash
cd "<repository root>"
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/python scripts/check_security_invariants.py
```

Next action: the V1.1 post-CI remediation 4 Windows follow-up is implemented and uncommitted
on top of `c012e82`. Review, commit, push, and obtain a fresh Windows CI run on Python
3.11–3.13; require all six quality matrix jobs to pass, including the dedicated Windows-native
trust step. Native Windows validation is pending; Linux is not Windows evidence, and V1.1
remains NOT READY.
Then continue with the remaining Windows/Authenticode evidence. Further work is V1.2 feature
work and needs a new phase decision with its own ADR, rule IDs, fixtures, and Windows
evidence. Do not implement runtime execution without an explicit go/no-go decision and a
superseding ADR to ADR-0009. Keep `SKILL.md`, `docs/CLI.md`, `docs/LIMITATIONS.md`, and
`docs/RELEASING.md` synchronized.

## 10. Prompt archive

Phase prompts are preserved at:

- `docs/prompts/PHASE-2-MASTER-PROMPT.md`
- `docs/phases/PHASE_03.md_O3.md`
- `docs/prompts/PHASE-4-MASTER-PROMPT.md`
- `docs/prompts/PHASE-5-MASTER-PROMPT.md`
- index: `docs/prompts/README.md`

They are linked from `docs/Home.md`. Do not re-paste them into a new session; read the
archive and the authoritative docs.

## 11. Graphify memory

The earlier Phase 3 notes (decision/invariant, implementation map, verification baseline,
and limitations/next action) were saved to Graphify Memory for
`Will22102s/Python-desktop-release-auditor` on 2026-12-11, alongside eight earlier notes
covering status, architecture, scan/target rules, CLI, documentation, tests, limitations,
and the fresh-session start. Phase 4 memory notes use the same `review_required`
publication and are not claimed as recalled until the owner accepts them.

Graphify uses `review_required` publication for this workspace. Pending notes must be
accepted in the workspace owner's local Graphify interface before normal recall returns
them. The private workspace URL and repository identifier are intentionally not recorded
here.

The local code graph was refreshed after V1.1 Phase 3 (and reconfirmed after the final doc
edits) and again after V1.1 Phase 4 with:

```bash
graphify update .
```

The Phase 3 refresh exited `0` and produced 2487 nodes, 7343 edges, and 188 communities. The
Phase 4 refresh exited `0` and produced 2519 nodes, 7406 edges, and 205 communities;
follow-up queries resolved `target_coverage_gap`,
`target_is_outside_validated_coverage`, `PROJ-012`, and the
`test_phase4_target_policy.py` cases, confirming the changed area is in the graph. The
latest ADR-0027/native-validation refresh exited `0` and produced 2795 nodes, 8284 edges,
and 210 communities; queries resolved `evaluate_acl`, `WindowsSecurityBackend`,
`find_trusted_signtool`, `test_increment1_native.py`, and the evidence collector. The
Windows CI failure remediation refresh exited `0` and produced 2821 nodes, 8375 edges, and
216 communities; queries resolved `_trusted_including_owner`, `_write_shell_script`,
`_shell_command`, and the proposed-semantics test cases. The ACL inheritance remediation
refresh (2026-12-14) exited `0` and produced **2854 nodes, 8547 edges, and 216 communities**;
queries resolved `evaluate_acl`, `inspect_acl_chain`, the inheritance helpers,
`_creator_owner_ace`, `_trusted_including_owner`, `_validate_directory_chain`, and the new
unit/native test cases. The post-CI remediation 2 refresh (2026-12-14) exited `0` and
produced **2875 nodes, 8646 edges, and 206 communities**; queries resolved
`evaluate_acl`, `_trustee_is_trusted`, `_owner_rights_ace`,
`test_materialized_owner_rights_child_passes`, `_to_bash_path`, and `_to_bash_path_list`.
The post-CI remediation 3 refresh (2026-12-15) exited `0` and produced **2883 nodes, 8666
edges, and 220 communities**; a second refresh after the docs sync produced **2883 nodes,
8667 edges, and 212 communities**. Queries resolved `_write_bootstrap_script`,
`_from_bash_path`, `_recorded_sentinel_path`,
`test_bootstrap_script_is_readable_from_bash`, and
`test_bootstrap_does_not_delete_a_preexisting_temporary_directory`.
The post-CI remediation 4 refresh (2026-12-17) exited `0` and produced **2898 nodes, 8676
edges, and 213 communities**; queries resolved `_git_config_environment`,
`test_bootstrap_clones_when_its_staging_path_exceeds_the_windows_limit`,
`test_effective_path_beats_a_launcher_that_prepends_a_real_git`, and `effective_path`.
The remediation 4 Windows follow-up refresh (2026-12-17) exited `0` and produced **2904
nodes, 8689 edges, and 215 communities**; queries resolved `_native_profile_environment`,
`_bootstrap_environment`, and `test_bootstrap_environment_resolves_a_native_home`.
`SKILL.md` is a Markdown contract; its fenced bootstrap code is not indexed as code symbols,
so the executable tests remain the proof.

Full semantic indexing of the new Markdown notes requires an LLM API key, which is not
configured in this environment. The Obsidian vault is the durable documentation source;
Graphify Memory is the cross-session recall layer once the candidates are accepted.
