# Session State — Resume Here

> Durable V1.1 Phase 4 handoff and session memory: [SESSION_MEMORY.md](SESSION_MEMORY.md).

- **Snapshot date:** 2026-12-17
- **Current phase:** V1.1 post-CI remediation 4 Windows follow-up is implemented and
  **uncommitted** on top of `c012e82` (remediation 4, committed); remediation 3 is committed
  as `98f9b9d` and remediation 2 as `f16d2d2` on top of `048d487`; ADR-0027 Amendment 1
  accepted (Option B) and implemented; V1.1 Phase 4 complete; V1 feature-complete and
  release-prepared at `1.0.0`.
- **Remediation 4 Windows follow-up (uncommitted):** run `50001339083` at `c012e82` resolved
  the six failures from run `49514199972` but left
  `test_bootstrap_never_prints_raw_git_output` failing on all three Windows jobs (`846
  passed, 14 skipped, 1 failed`; Ubuntu `822 passed, 39 skipped`). The restricted harness
  environment omitted `USERPROFILE`/`HOMEDRIVE`/`HOMEPATH`, so the embedded sanitizer's
  `Path.home()` raised and the `[redacted]` detail was empty. The harness now preserves those
  native values while keeping the synthetic `HOME`, with a regression test. Test-only.
  Local: `818 passed, 44 skipped`. Record:
  [phases/V1_1_POST_CI_REMEDIATION_4.md](phases/V1_1_POST_CI_REMEDIATION_4.md) §11–§12.
- **Post-CI remediation 4 (committed as `c012e82`):** run `49514199972` at `98f9b9d` failed
  all three Windows jobs with the same six `test_skill_bootstrap.py` failures (840 passed, 11
  skipped). Git Bash's `bin\bash.exe` is a launcher that prepends Git's directories to PATH
  and normalizes HOME, so the harness sets PATH/HOME from inside Bash (`effective_path`,
  prelude), proves the fake `git` ran via a marker, and enables `core.longpaths` for the
  bootstrap subprocesses. Test-only. Local: `815 passed, 46 skipped` as root (`817 passed, 44
  skipped` as non-root). Record:
  [phases/V1_1_POST_CI_REMEDIATION_4.md](phases/V1_1_POST_CI_REMEDIATION_4.md).
- **Post-CI remediation 3 (committed as `98f9b9d`):** run `49286276576` at `08928de` failed all three
  Windows jobs. The bootstrap script is now created under the native `home` directory, the
  sentinel directory is reconstructed below `repos` instead of passing a `/c/...` path to
  Windows `Path()`, the ACL-backend test monkeypatches `default_backend` to `None`, and the
  clone-origin assertion compares canonical native paths. Local: `813 passed, 44 skipped`.
  Record: [phases/V1_1_POST_CI_REMEDIATION_3.md](phases/V1_1_POST_CI_REMEDIATION_3.md).
- **Post-CI remediation 2:** run `49217682770` at `048d487` failed every Windows job. The
  Bash bootstrap harness now converts absolute Windows paths with `cygpath -u`, handles
  `PATH` as a semicolon list, and unsets `HOME`/`XDG_CACHE_HOME` in a test-only prelude for
  the missing-cache cases. `platform/windows_trust.py` resolves `OWNER RIGHTS` (`S-1-3-4`)
  against the descriptor's already-validated owner; `CREATOR OWNER` (`S-1-3-0`) stays
  distinct and fail-closed. Record:
  [phases/V1_1_POST_CI_REMEDIATION_2.md](phases/V1_1_POST_CI_REMEDIATION_2.md).
- **ACL inheritance remediation:** run `48995275868` at `ab153cf` failed 39 Windows tests. The
  harness fixes (temporary Bash script, Git Bash runner invocation, short PowerShell cache
  root, trusted-owner fixture, LF scripts) remain in the working tree. The owner accepted
  [ADR-0027 Amendment 1](adr/ADR-0027-amendment-1-ace-inheritance-semantics.md) with Option B;
  the evaluator now ignores inherit-only ACEs on the storing object, evaluates them on the
  child, keeps untrusted child creation/replacement/deletion and DACL/owner rights denied,
  inspects existing children directly, and has no blanket `CREATOR OWNER` exemption. Record:
  [phases/V1_1_ACL_INHERITANCE_REMEDIATION.md](phases/V1_1_ACL_INHERITANCE_REMEDIATION.md).
- **Owner decision:** Amendment 1 is **Accepted** (2026-12-13). Windows CI must be re-run on
  Python 3.11–3.13; Linux results are not Windows evidence.
- **SignTool trust:** ADR-0027 accepted 2026-12-12. Increment 1 (OS-known-folder anchoring,
  ACL/volume validation, reparse rejection, containment, process isolation) is implemented
  and locally verified. A 39-test native Windows suite and CI step are prepared but have not
  run on Windows, so Increment 1 is **partially validated**. Increment 2 (Microsoft publisher
  identity) is **blocked** on genuine publisher evidence; `SIGNTOOL` is false and no SignTool
  execution occurs. Records:
  [phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md](phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md)
  and [phases/V1_1_WINDOWS_TRUST_VALIDATION.md](phases/V1_1_WINDOWS_TRUST_VALIDATION.md).
- **Next phase:** no planned V1.1 remediation remains. Further work is V1.2 feature work and
  needs a new phase decision. Phase 7 (runtime smoke test) remains deferred and needs a
  superseding ADR to ADR-0009.
- **Release:** the annotated `v1.0.0` tag and GitHub Release exist at `1a14dc0` (created
  2026-12-05; pre-rebranding, rule catalog `2026.12.2`, `License: Proprietary`). The V1.1
  working tree is unreleased; do not reuse the tag. See [RELEASING.md](RELEASING.md) and
  [phases/V1_1_FINALIZATION_REPORT.md](phases/V1_1_FINALIZATION_REPORT.md).
- **Repository:** local checkout (absolute path intentionally omitted)
- **Branch:** `fix/v1.1-post-review-remediation`
- **Commit:** `c012e82` (post-CI remediation 4) after `e5221da` (docs follow-up), `98f9b9d`
  (post-CI remediation 3), `08928de` (status/handoff record), `f16d2d2` (post-CI
  remediation 2), `048d487` (Windows ACL inheritance), and `ab153cf` (trust validation);
  `origin/fix/v1.1-post-review-remediation` is at `c012e82`. The remediation 4 Windows
  follow-up changes are uncommitted on top of it. Nothing was tagged or published.
- **Do not amend or rewrite these local commits without owner approval.**

## One-paragraph state

Python Desktop Release Auditor is a static-only diagnostic CLI for Python desktop
applications. Phases 0–6 and 8 are complete. The package has an engine, module registry,
readiness/policy evaluators, CLI, project fingerprinting, dependency inspection,
resource/path inspection, framework deployment inspection, release-artifact inspection,
security inspection, installer inspection, JSON/Markdown/HTML reporting, artifact-manifest
integration, `release-doctor.toml` configuration, and CI policy/exit-code integration. Phase
8 adds an Agensi `SKILL.md` orchestrator that provisions the pinned engine when it is the
only uploaded file, a bundled launcher, cross-platform CI and release workflows, user
documentation, a security review, and a performance harness. The production
registry contains exactly `fingerprint`, `dependencies`, `resources`, `framework`,
`artifacts`, `installer`, and `security`. Report output is opt-in; a plain audit remains
read-only. Runtime execution remains deferred to V1.1. V1.1 Phase 1 implemented the
confirmed correctness fixes: dependency support distributions, `ART-003` runtime DLL
validation, `cx_Freeze`/`py2exe` `setup.py` detection, `RES-003` static-scope wording, and
bundle-provenance documentation. V1.1 Phase 2 hardened skill provisioning: validated
absolute cache resolution, `PROVISION_FAILED code=18`, richer `code=11` interpreter
diagnostics, read-only `AUDITOR_PREFLIGHT=1`, and a rebuilt verified bundle. V1.1 Phase 3
made partial artifact inventories usable without weakening the no-follow boundary: visible
positive evidence is reported, absence-based `ART-*`/`SEC-*` conclusions become `SKIPPED`,
and a benign symlink no longer raises `SYS-003`. V1.1 Phase 4 made target coverage part of
the audit claim: an unknown or non-Windows target is `PARTIAL`/`REVIEW_REQUIRED` with the
default policy failing; `PROJ-012` reports a known non-Windows target; Windows behavior and
rule-level `NOT_APPLICABLE` are unchanged. Rule catalog `2026.12.5`.

## V1.1 post-CI remediation 3 (2026-12-15, commit `98f9b9d`)

- **Trigger:** GitHub Actions run `49286276576` at
  `08928de88678423cd1cc6894f8c879758dfb51ef`. Ubuntu, security, and package jobs passed;
  every Windows quality job failed at `Tests`. Job logs return HTTP 403 and annotations
  expose only the step exit code, so the exact failure list was unavailable.
- **Issue A (test-only):** `_write_bootstrap_script` creates the temporary `.sh` with
  `tempfile.mkstemp(..., dir=home)`, resolves the native path, writes LF bytes, and
  `_run_bootstrap` passes `_to_bash_path(str(script_path))` to Bash. Regression:
  `test_bootstrap_script_is_readable_from_bash`.
- **Issue B (test-only):** the collision wrapper records the sentinel basename;
  `_recorded_sentinel_path` validates the name and joins it to the native `repos` directory.
  The collision and contents assertions are unchanged. Regression:
  `test_recorded_sentinel_path_is_reconstructed_inside_repos`.
- **Issue C (test-only):** `test_find_trusted_signtool_requires_an_acl_backend` monkeypatches
  `release_doctor.parsing.authenticode.default_backend` to return `None`. Production backend
  selection is unchanged. The 3.12/3.13-versus-3.11 split is not established; logs were
  unavailable and the test was host-dependent on every Windows version.
- **Issue 5 (test-only):** `_from_bash_path()` (`cygpath -w`) normalizes the cloned origin
  and the temporary remote before comparison; the bootstrap’s own origin check is unchanged.
- **Verification:** `813 passed, 44 skipped`; coverage `89%` (7597 statements, 799 missed);
  Ruff check/format clean (217 files); Mypy clean (71 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean.
- **Graphify:** `graphify update .` exited `0` with 2883 nodes, 8667 edges, 212 communities
  after the docs sync (the test-only refresh produced 2883 nodes, 8666 edges, 220
  communities); queries resolve `_write_bootstrap_script`, `_from_bash_path`,
  `_recorded_sentinel_path`, and the new regression tests.
- **Commit:** `98f9b9d` (`test: harden Windows bootstrap integration harness`; 11 files, 575
  insertions, 52 deletions; `.obsidian/*` newline-only changes excluded).
- **Not done:** push, tag, publish, bundle rebuild, pin update, or Windows execution. The next
  Windows CI run must pass all six quality matrix jobs before Increment 1 is called validated.
- **Full record:** [phases/V1_1_POST_CI_REMEDIATION_3.md](phases/V1_1_POST_CI_REMEDIATION_3.md).

## V1.1 post-CI remediation 2 (2026-12-14)

- **Trigger:** GitHub Actions run `49217682770` at
  `048d4871badbbccebee52706174f02a90f5c6599`. Ubuntu, security, and package jobs passed;
  Windows 3.11 reported `32 failed, 801 passed, 11 skipped`; Windows 3.12/3.13 reported
  `34 failed, 799 passed, 11 skipped`. Logs return HTTP 403, so only the two named native
  ACL failures plus source-level diagnosis were available.
- **Workstream A (test-only):** `tests/integration/test_skill_bootstrap.py` converts genuine
  absolute Windows paths with `cygpath -u`, converts Windows `PATH` lists segment-by-segment
  from `;` to `:`, preserves relative negative-test values, and keeps `cwd` native. The two
  missing-cache tests use a test-only `unset HOME XDG_CACHE_HOME` prelude because Git Bash
  synthesizes `HOME` at startup. Production cache validation and `SKILL.md` are unchanged.
- **Workstream B:** `platform/windows_trust.py` resolves `OWNER RIGHTS` (`S-1-3-4`) against
  the descriptor's already-validated owner; it is never added to `trusted_sids`.
  `CREATOR OWNER` (`S-1-3-0`) stays distinct, unresolved, and fail-closed. An `OWNER RIGHTS`
  ACE cannot rescue an untrusted owner or mask untrusted child creation, and existing
  children are still inspected on their own descriptors. This implements Amendment 1 §6.1
  item 4; no new ADR or public policy change.
- **Tests:** unit file `64 passed` (was 55); native suite `39 tests` (was 37). No test was
  deleted, weakened, or converted to a skip.
- **Verification:** `811 passed, 44 skipped`; coverage `89%` (7597 statements, 799 missed);
  Ruff check/format clean (216 files); Mypy clean (71 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean.
- **Graphify:** `graphify update .` exited `0` with 2875 nodes, 8646 edges, 206 communities;
  queries resolve `_trustee_is_trusted`, `_owner_rights_ace`,
  `test_materialized_owner_rights_child_passes`, `_to_bash_path`, and `_to_bash_path_list`.
- **Not done:** commit, push, tag, publish, bundle rebuild, pin update, or Windows execution.
  The next Windows CI run must pass all six quality matrix jobs before Increment 1 is called
  Windows-validated.

## V1.1 Phase 4 target coverage and policy (2026-12-12)

- ADR-0026 accepted 2026-12-11 by the owner (option 1). Static inspection only; no target
  code, installer, or artifact executed. Report schema `1.0`, package/CLI `1.0.0`, exit-code
  meanings, default `fail_on`, and `--allow-incomplete` semantics are unchanged. Rule catalog
  `2026.12.5`; engine pin `d39dd98` unchanged.
- `platform/targets.py` defines `VALIDATED_TARGET_OSES` (Windows),
  `target_is_outside_validated_coverage()`, and `target_coverage_gap()`. An unknown target or
  an explicit/inferred Linux/macOS target is an audit-level coverage gap.
- `engine/runner.py` sets completeness `PARTIAL` when a target gap exists and passes the
  reason to `engine/readiness.py`, which appends it to `readiness.coverage_gaps`.
  `engine/policy.py` is unchanged because the existing incomplete-audit rule already fails
  the default policy.
- The fingerprint module emits `PROJ-012` (`HIGH`/`WARNING`/confidence `HIGH`, "Target is
  outside validated release coverage") for a known non-Windows target. An unknown target
  keeps `PROJ-009` and emits no `PROJ-012`.
- The CLI prints a `Coverage gaps:` list after readiness. `--allow-incomplete` can pass the
  policy for a non-Windows/unknown audit but completeness stays `PARTIAL` and readiness stays
  `REVIEW_REQUIRED`.
- Windows behavior and rule-level `NOT_APPLICABLE` are unchanged; ADR-0007 is amended only at
  the audit claim level.
- Fixture `tests/fixtures/projects/linux_classifier/` (inferred Linux). Tests cover explicit
  Windows, explicit non-Windows, unknown/unsupported targets, missing/malformed target info,
  completeness/readiness/policy/exit-code consistency, unchanged Windows behavior, and
  schema validity.
- Verification: `696 passed, 5 skipped`; coverage `92%` (6930 statements, 578 missed); Ruff
  check/format clean (200 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`; `git diff --check` clean. The five skips are the PowerShell execution tests
  (`pwsh` absent on this Linux host).
- Graphify refreshed after the change; queries resolve the new helpers and tests. The bundle
  was rebuilt from the combined working tree and verified (`source_tree: "modified"`, engine
  `1.0.0`, pin `d39dd98`); it is a local unreleased artifact.
- Not done: commit, tag, push, publish. Windows/PowerShell, Python 3.11/3.12, and
  Authenticode execution remain CI or Windows-host evidence.

## V1.1 Phase 3 coverage-aware artifact inspection (2026-12-11)

- ADR-0025 accepted; rule catalog `2026.12.4`, report schema `1.0`, package `1.0.0`, engine
  pin `d39dd98`, and audit exit codes `0|1|2|3` are unchanged. No diagnostic-rule ID,
  readiness, or policy change.
- `ArtifactInventory` now carries `skipped_entries` (deliberate symlink skips) and
  `scan_errors` (genuine read/stat failures and exhausted bounds) separately, plus `partial`
  and `incomplete_reason`. The walk still never opens, resolves, or traverses a symlink or
  reparse point.
- The artifacts module no longer returns `_artifact_error_module` for a non-fatal partial
  inventory. Positive evidence is reported normally (`add_evidence`); absence conclusions
  are `SKIPPED`/`CAPABILITY_UNAVAILABLE` on a partial inventory (`add_absence`). `ART-005`
  requires a complete inventory even for positive `INFO` findings. A not-visible main
  executable is `SKIPPED`, not `NOT_APPLICABLE`, on a partial inventory.
- `SYS-003` remains for a fatal root error, stat/read failures, malformed PE data, and
  exhausted limits. A benign skipped symlink does not raise it.
- Security: `SEC-004`/`SEC-005` scan visible artifact files; clean results require a complete
  inventory. `SEC-001`–`SEC-003` report visible hits but clean results require both scans
  complete. `SEC-006`–`SEC-010` use strict main selection on a partial inventory, so a
  positively identified visible unsigned executable still produces `SEC-006` and the
  "only visible executable" fallback is disabled.
- Partial Qt/Tk positive evidence remains out of scope; those checks stay
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- Verification: `675 passed, 5 skipped`; coverage `92%` (6910 statements, 579 missed);
  Ruff check/format clean (198 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`. The five skips are the PowerShell execution tests (`pwsh` is absent).
- Graphify: `graphify update .` produced 2487 nodes, 7343 edges, 188 communities; queries
  resolved the new inventory fields, helpers, and partial-artifact tests.
- Not done: commit, tag, push, publish, or Phase 4 work.

## V1.1 Phase 2 provisioning environment hardening (2026-12-10)

- Rule catalog `2026.12.4`, report schema `1.0`, package `1.0.0`, engine pin `d39dd98`, and
  audit exit codes `0|1|2|3` are unchanged. No diagnostic rule, readiness, or policy change.
- POSIX cache resolution now uses an absolute `XDG_CACHE_HOME`, otherwise an absolute `HOME`
  plus `.cache`, then appends `python-desktop-release-auditor`. Empty variables are unset.
  Relative paths, control characters, non-directory cache entries, locations inside the
  current working directory (unless it is the home directory), and unwritable existing
  parents are refused with `PROVISION_FAILED code=18` before any directory is created. The
  former raw `HOME: unbound variable` failure is gone.
- A project located under the home directory can no longer smuggle its cache into the
  project: only `cwd == home` is allowed when the cache resolves under the current directory.
  This is covered by POSIX and PowerShell regression tests.
- Windows resolution uses an absolute `LOCALAPPDATA`, otherwise
  `%USERPROFILE%\AppData\Local`; the POSIX-style `$HOME/.local/share` fallback was removed.
  Bundle discovery only uses absolute `APPDATA`/`HOME` roots.
- `code=11` reports every candidate (`AUDITOR_PYTHON`, `python3`, `python` / `py -3`),
  version, resolved path, support status, and whether `AUDITOR_PYTHON` was supplied and
  rejected. It never executes project files or installs Python/dependencies.
- `AUDITOR_PREFLIGHT=1` emits one read-only JSON object and exits `0` without cloning,
  fetching, creating the cache, executing inspected code, or writing a report. It is
  diagnostic only, not an audit result.
- Provisioning codes are `10`–`18`; runner failures remain `20`. Only `18` is new.
- The bundle was rebuilt with `--allow-dirty`: `dist/agensi-bundle/python-desktop-release-auditor/`
  contains 125 files and 1,231,868 bytes, records `source_tree: "modified"`, and is
  byte-identical to canonical `SKILL.md`. No `__pycache__`/`.pyc` files are present.
- Verification: `659 passed, 5 skipped`; coverage `92%` (6832 statements, 567 missed);
  Ruff check/format clean (197 files); Mypy clean (69 source files); security invariants OK;
  `doctor 1.0.0`. The five skips are the PowerShell execution tests (`pwsh` is absent).
  Windows/PowerShell remains CI evidence, not local execution proof.
- Not done: commit, tag, push, publish, or Phase 3 work.

## V1.1 Phase 1 correctness fixes (2026-12-09)

- Rule catalog `2026.12.4`; report schema `1.0`; package version `1.0.0` unchanged.
- Dependency inspection separates the `DEP-001` provider map (`pyside6_essentials` →
  `pyside6`) from the `DEP-002` support-family map (`pyqt6_qt6`/`pyqt6_sip` →
  `pyqt6`, `pyside6_essentials`/`pyside6_addons` → `pyside6`). PyQt6 support packages never
  satisfy a missing binding; unused support packages still report `DEP-002`; per-dependency
  titles keep same-line findings distinct.
- `ART-003` requires a nonzero, parseable PE DLL matching `python3.dll`,
  `python3<digits>.dll`, or a debug variant. Zero-byte, malformed, and unrelated
  `python*.dll` names are `WARNING`; no-DLL and one-file behavior is unchanged.
- `setup.py` AST detection recognizes canonical `cx_Freeze`/`py2exe` imports and options
  without execution. Unsupported packagers produce `SYS-005`/`UNSUPPORTED_PACKAGER`, no
  `PROJ-008`, and an incomplete audit that exits `1`; a project without a recognized
  packager still reports `PROJ-008`.
- `RES-003` now states “not covered by statically visible PyInstaller datas” and documents
  the `--add-data`/build-script limitation. The finding still fires for a static-spec miss.
- `docs/RELEASING.md` and `SKILL.md` distinguish `engine_revision` from wrapper hashes.
- Verification: `644 passed, 1 skipped`; coverage `92%` (6832 statements, 567 missed);
  Ruff check/format clean; Mypy clean (69 source files); security invariants OK; Phase 1 JSON
  reports validated against `schemas/report.schema.json`.
- Not done at that point: Phase 2 provisioning changes, bundle rebuild, commit, tag, push,
  or publish.

## V1.1 Phase 0 planning (2026-12-08)

- Baseline: `main` at `e5f902c`; `doctor 1.0.0`; rule catalog `2026.12.3`; report schema
  `1.0`; `626 passed, 1 skipped`; coverage `92%`; Ruff/Mypy/security invariants clean.
- Confirmed reproducible defects: artifact symlink abort plus security cascade; `ART-003`
  zero-byte/`pythoncom.dll` false pass; `PySide6-Essentials` and PyQt6 support-distribution
  dependency false positives; `cx_Freeze`/`py2exe` `setup.py` detection gap; misleading
  `RES-003` title when `--add-data` is used; POSIX `HOME`/relative-cache provisioning
  handling.
- Likely defects requiring ADRs: explicit non-Windows target readiness and unknown-target
  default-policy behavior.
- Feature candidates, not V1.1 defects: Qt GUI library coverage, installer signatures,
  AppImage/py2app/build-system detection.
- Next: implement Phase 1 only after its acceptance criteria and the Phase completion
  checklist are planned; do not start runtime execution.

## V1 release preparation (2026-12-05)

- Version `1.0.0`; `CHANGELOG.md` records the release.
- The sdist is a curated allowlist; the wheel is package-only. Internal session notes,
  status pages, phase records, prompt archives, agent workflow notes, `.obsidian/`,
  `.opencode/`, `opencode.json`, `.graphifyignore`, and `.github/` are excluded
  (ADR-0020).
- `scripts/build_agensi_bundle.py` builds the marketplace bundle reproducibly from public
  product docs only.
- GitHub Actions are pinned to full commit SHAs with version comments.
- `build` and `twine` are declared in the `release` extra; runtime dependencies remain empty.
- `.obsidian/plugins/` and `.obsidian/community-plugins.json` are gitignored local tooling.
- The annotated `v1.0.0` tag and GitHub Release exist at `1a14dc0` (2026-12-05,
  pre-rebranding); the V1.1 tree is unreleased. See [RELEASING.md](RELEASING.md) and
  [phases/V1_1_FINALIZATION_REPORT.md](phases/V1_1_FINALIZATION_REPORT.md).

### Blocker remediation (2026-12-05)

- Private local paths and the Graphify workspace URL were removed from this note and
  `SESSION_MEMORY.md`.
- Internal docs are excluded from the sdist and bundle; public artifacts are scanned for
  private markers.
- The bundle is verified with `PYTHONDONTWRITEBYTECODE=1`; no `__pycache__`/`.pyc` remains.
- `.opencode/` is local and gitignored; `graphifyy` 0.9.115 is Apache-2.0.
- The release workflow has a quality gate before build/publish.

## Windows CI path normalization (2026-12-05)

- Added `src/release_doctor/io/paths.py` (`relative_posix_path`, `normalize_relative_path`)
  and routed project-relative producers through it before deduplication, sorting, or
  storage.
- Project-relative model/report paths now use POSIX `/` on every host; absolute,
  user-configured, and filesystem paths stay native (ADR-0021).
- Parse diagnostics and framework configuration warnings use POSIX relative labels;
  installer directive text is unchanged.
- See [ADR-0021](adr/ADR-0021-posix-project-relative-paths.md) and
  [CURRENT_STATUS.md](status/CURRENT_STATUS.md).

## Skill provisioning and engine regression fixes (2026-12-06)

- `SKILL.md` is canonical and pins the immutable full commit
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`. It supports Bash (Linux/macOS) and
  PowerShell (Windows) and never tracks `main`.
- Per-revision cache under `<resolved-cache>/python-desktop-release-auditor/repos/<sha>`.
  The original `${XDG_CACHE_HOME:-$HOME/.cache}` / `%LOCALAPPDATA%` resolution was replaced
  in Phase 2 by validated absolute paths and `PROVISION_FAILED code=18`; see the Phase 2
  section. A verified checkout is reused offline; an unrelated or modified one is refused
  and left untouched.
- A verified runner (`run-doctor` / `run-doctor.ps1`) revalidates the engine and invokes
  `scripts/doctor.py`; `doctor` on `PATH` and `pip install .` are not used.
- Provisioning reports `ENGINE_READY` or `PROVISION_FAILED` (`10`–`18`); runner failures
  report `ENGINE_INVALID` (`20`). Git failures are classified and sanitized.
- The generated bundle copies `SKILL.md` byte-for-byte; the builder and packaging tests
  fail on drift. Agensi supports multi-file bundles, so the bundle needs no first-run
  network; a standalone skill does.
- `INST-002`/`INST-004` user-data detection and `DEP-006` production-declared development
  tools were fixed; `summary.failed_modules` semantics are now covered by a dedicated test.
- ADR-0024 amended. The engine fixes are in the pinned public revision `d39dd98`; the
  provisioning-hardening changes are committed and pushed on `main` at `e5f902c`, which is
  later than the pin.

## Product rebranding (2026-12-05)

- Public identity: **Python Desktop Release Auditor** (short name **Release Auditor**),
  tagline "Audit your Python desktop application before it reaches your users", positioning
  "Security. Dependencies. Packaging. Release readiness."
- Updated active docs, README, `SKILL.md`, CLI banners, report display strings, schema
  titles, package display metadata, and the Agensi bundle directory.
- Stable identifiers remain `python-desktop-release-doctor` (distribution), `doctor` (CLI),
  `release_doctor` (import), `release-doctor.toml` (config), the report filenames, rule IDs,
  report schema `1.0`, schema `$id`, and `tool.name` (ADR-0022).
- Licensing: the owner adopted the MIT License; the root `LICENSE` is authoritative and
  the package metadata, README, and docs agree (ADR-0023).

## Last verified results

```text
.venv/bin/python -m pytest -q
813 passed, 44 skipped (39 Windows-native + 5 PowerShell; neither runs on this host)

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 7597 statements, 799 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
217 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)
```

The Phase 3 changes were uncommitted working-tree changes at that time; the verification
bundle was rebuilt from the combined tree and then contained 126 files and 1,265,979 bytes,
recording `source_tree: "modified"`. The canonical `SKILL.md` is byte-identical, no
`__pycache__`/`.pyc` files are present, and the extracted bundle passed
`scripts/verify_engine.py`. The offline acceptance suite covers valid
bundle, valid cache reuse, DNS failure, tampered file, missing manifest, invalid cache,
runner tampering, separate-shell invocation, sanitizer failure, cache resolution, code 18,
code 11 diagnostics, and preflight. Full evidence is in
[CURRENT_STATUS.md](status/CURRENT_STATUS.md) and [phases/V1_1_ROADMAP.md](phases/V1_1_ROADMAP.md).

A relative `--output` path is resolved against the audited project root, not the current
working directory. This is existing Phase 6 behavior; it was documented across the CLI,
CI, schema, architecture, and README pages and covered by a regression test. Use an
absolute path when reports must be written elsewhere.

Rebrand build, clean-install, wheel/sdist, and bundle evidence is recorded in
[CURRENT_STATUS.md](status/CURRENT_STATUS.md); older workflow and performance evidence is
in [phases/PHASE_08.md](phases/PHASE_08.md).

Python used locally: 3.13.15 in `.venv` (created with `uv`). Python 3.11/3.12 have not
been run locally; they remain a CI matrix item.

## Knowledge infrastructure

- `AGENTS.md` — concise session contract; mandatory Obsidian/Graphify workflow and phase
  completion checklist.
- `docs/Home.md` — Obsidian navigation entry point.
- `docs/DEVELOPMENT_WORKFLOW.md` — plan/implement/test/document procedure.
- `docs/status/CURRENT_STATUS.md` and `docs/status/NEXT_STEPS.md` — verified state and
  next work.
- `docs/phases/` — phase completion records; the Phase 6 record includes acceptance
  evidence.
- `.opencode/` — local Graphify skill and plugin generated by `graphifyy` 0.9.115
  (Apache-2.0); gitignored and not shipped.
- `graphify-out/` — local graph (gitignored); refresh after structural changes. No cloud or
  paid API enabled.

## What is implemented

- Installable `python-desktop-release-doctor` package, `doctor` entry point,
  `python -m release_doctor`.
- Immutable domain models, stable enums, deterministic finding fingerprints/IDs.
- `DiagnosticModule` protocol, duplicate-safe registry, deterministic runner, isolation.
- Readiness and release-policy evaluators; the CLI applies policy to every audit.
- Fingerprint, dependency, resource, framework, artifact, installer, and security modules.
- Security module: private-key blocks, credential/environment files, provider tokens and
  credential-shaped assignments, release databases and debug artifacts, static certificate
  table, capability-gated Authenticode, signer/timestamp checks, SmartScreen guidance.
- Installer module: Inno Setup protected-location, user-data, overwrite, uninstall,
  version, and privilege-mode checks; NSIS/WiX/MSI detection.
- Redaction: `PatternRedactor` replaces private-key blocks, provider tokens, and
  credential-shaped assignments. Secrets are never echoed or hashed and are redacted in
  JSON, Markdown, and HTML.
- Reporting: authoritative JSON, Markdown release checklist, self-contained HTML, atomic
  output selection, and recursive redaction.
- Configuration: `release-doctor.toml` policy/scan/limits with CLI > config > defaults.
- Artifact manifest: deterministic sorted paths, sizes, SHA-256, explicit completeness;
  written when an artifact is supplied and output is enabled.
- Static parsers: `tomllib`, `configparser`, requirements, Python `ast`, `setup.py` literal
  extraction, PyInstaller spec AST, project structure discovery, resource path expressions,
  framework usage, artifact inventory, PE headers/resources, secret patterns, Authenticode
  output, safe ZIP/TAR listing, and Inno Setup sections/parameters.
- CLI: `--help`, `--version`, `inspect` (`--target`, `--exclude`, `--config`,
  `--verbose`), `audit` (`--artifact`, `--installer`, `--target`, `--verbose`, `--ci`,
  `--fail-on`, `--required-check`, `--allow-incomplete`, `--output`, `--format`,
  `--force`, `--exclude`, `--config`), `rules list`, `rules show`.
- Agensi `SKILL.md`: orchestrates the CLI and interprets the authoritative JSON report;
  it does not reimplement checks (ADR-0019). The multi-file bundle carries
  `engine-manifest.json`, `scripts/verify_engine.py`, and the complete package; standalone
  provisioning reuses or fetches the pinned full commit (ADR-0024).
- Bundled launcher: `scripts/doctor.py`; engine verifier: `scripts/verify_engine.py`;
  Git-error sanitizer: `scripts/sanitize_git_error.py`; static release gate:
  `scripts/check_security_invariants.py`; performance harness:
  `scripts/benchmark_large_project.py`.
- Cross-platform CI and release workflows: Linux + Windows, Python 3.11–3.13, clean-install
  wheel verification, and tag-triggered GitHub release artifacts.
- User documentation: `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`,
  `docs/RELEASING.md`, and `docs/security/PHASE_8_SECURITY_REVIEW.md`.
- 813 tests, 89% coverage, Ruff and Mypy clean; 44 skips are 39 Windows-native and 5
  PowerShell tests on Linux.
- No runtime third-party dependencies.

## Key architecture decisions

- Python 3.11+; stdlib only (ADR-0001, ADR-0011).
- Static inspection only; never import/execute target code, specs, installers, or apps
  (ADR-0003).
- Severity + confidence + status; coverage-aware four-state readiness (ADR-0004).
- JSON report schema `1.0`; JSON is authoritative and Markdown/HTML render the same model
  (ADR-0005, ADR-0018).
- Python-first rules, no JSON diagnostic DSL (ADR-0006).
- Host ≠ target; missing capability ⇒ `SKIPPED`, never `PASSED` (ADR-0007).
- Exit codes `0` pass, `1` policy failure, `2` input, `3` engine failure (ADR-0008).
- Runtime testing deferred to V1.1 (ADR-0009).
- V1 scope: PyInstaller primary, Tkinter/PySide6/PyQt6 defined coverage, Flet partial,
  Nuitka/pyside6-deploy detection-only (ADR-0010).
- Fingerprint evidence, scan bounds, and target inference: ADR-0014.
- Resource paths and static spec analysis: ADR-0015.
- Framework/artifact boundaries: ADR-0016.
- Security/installer boundaries: ADR-0017.
- Reporting/config/CI boundaries: ADR-0018.
- Agensi skill packaging and CLI orchestration: ADR-0019.
- Coverage-aware artifact inspection with a no-follow boundary: ADR-0025.
- Product identity and stable technical identifiers: ADR-0022.

## Important limitations

- Dynamic dependency declarations (`dynamic = ["dependencies"]`, non-literal `setup.py`
  lists, `-r` includes) are not resolved.
- Import-name overrides are a maintained allowlist.
- Framework/dependency/resource source scans exclude tests/docs/scripts/vendor/venv/build.
- Target inference uses a single OS classifier; inferred architecture stays `unknown`.
- Artifact checks are Windows-first; `ART-007` requires a Windows host.
- `SEC-006` detects an absent embedded certificate table; catalog signing is not detected.
- Authenticode verification requires SignTool; Linux cannot validate a present signature.
- Signtool output is localized; unrecognized output becomes `UNVERIFIED`.
- Secret detection is probabilistic; generic assignments are `MEDIUM`/`LOW`.
- Inno Setup is the only deeply parsed installer format; NSIS/WiX/MSI are detection-only.
- Installer heuristics compare constants as text; they are warnings, not proof.
- Windows execution and 3.11/3.12 are CI matrix items, not verified on this Linux host.
- The Agensi bundle layout is a documented assumption until a real upload confirms it.
- The performance harness is synthetic; real projects vary.
- The version is `1.0.0`; the release manager creates and pushes the `v1.0.0` tag after the
  release checklist passes.

## Fresh-session start

Read, in order:

1. `AGENTS.md`
2. `docs/agent-context.md`
3. `docs/SESSION_MEMORY.md`
4. `docs/status/CURRENT_STATUS.md`
5. `docs/status/NEXT_STEPS.md`
6. `docs/PHASE_ROADMAP.md` Phase 7 (deferred) and Phase 8 (complete)
7. `docs/phases/PHASE_08.md`
8. `docs/RELEASING.md`
9. `docs/REPORT_SCHEMA.md`
10. `docs/CI.md`
11. `docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md`
12. `docs/adr/ADR-0022-product-rebranding-and-stable-identifiers.md`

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
Further work is V1.2 feature work and needs a new phase decision with its own ADR, rule IDs,
fixtures, and Windows evidence. Do not implement runtime execution without an explicit
go/no-go decision and a superseding ADR to ADR-0009. Keep [[SKILL]], [[CLI]], [[LIMITATIONS]],
and [[RELEASING]] synchronized.
