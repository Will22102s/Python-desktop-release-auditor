# Next Steps

- **Current phase:** V1.1 post-CI remediation 4 Windows follow-up implemented and
  **uncommitted** on top of `c012e82` (2026-12-17); remediation 4 committed as `c012e82`,
  post-CI remediation 3 as `98f9b9d`, and post-CI remediation 2 as `f16d2d2`; V1.1
  post-review remediation and Phase 4 complete; V1 Phases 0–6 and 8 complete. The V1.1
  verdict remains `NOT READY`.
- **Next phase:** V1.1 is feature-complete for its planned remediation. Any further work is
  V1.2 feature work (installer signatures, Qt GUI libraries, static build-command evidence,
  additional packagers) and requires its own ADR, rule IDs, fixtures, and Windows evidence.
  Phase 7 (runtime smoke test) remains deferred and needs a superseding ADR to
  [[adr/ADR-0009-runtime-test-separation|ADR-0009]].
- **Post-CI remediation 4 (2026-12-15, commit `c012e82`):** run `49514199972` at `98f9b9d`
  failed all three Windows jobs with six `test_skill_bootstrap.py` failures. The Git Bash
  launcher prepends its own directories to PATH and normalizes HOME, so the harness sets them
  from inside Bash, proves the fake `git` ran with a marker, and enables `core.longpaths` for
  the bootstrap subprocesses (test-only). Run `50001339083` at `c012e82` resolved all six.
  Record: [[phases/V1_1_POST_CI_REMEDIATION_4]].
- **Remediation 4 Windows follow-up (2026-12-17, uncommitted):** run `50001339083` left one
  failure on all three Windows jobs, `test_bootstrap_never_prints_raw_git_output` (`846
  passed, 14 skipped, 1 failed`; Ubuntu `822 passed, 39 skipped`). The restricted harness
  environment omitted `USERPROFILE`/`HOMEDRIVE`/`HOMEPATH`, so the embedded sanitizer's
  `Path.home()` raised and the sanitized `[redacted]` detail was empty. The harness now
  preserves those native values while keeping the synthetic `HOME`, with a regression test.
  Local: `818 passed, 44 skipped`. **Next actions:** commit, push, and obtain a fresh Windows
  CI run. Record: [[phases/V1_1_POST_CI_REMEDIATION_4]] §11–§12.
- **Post-CI remediation 3 (2026-12-15, commit `98f9b9d`):** run `49286276576` at `08928de`
  failed every Windows job. The temporary Bash bootstrap script is now created under the
  native `home` directory, the sentinel test reconstructs its directory below `repos` instead
  of passing a Git Bash path to Windows `Path()`, the ACL-backend test disables the host
  backend explicitly, and the clone-origin assertion compares canonical native paths. Record:
  [[phases/V1_1_POST_CI_REMEDIATION_3]]. Its Windows run (`49514199972`) is recorded above.
- **Post-CI remediation 2 (2026-12-14, commit `f16d2d2`):** run `49217682770` at `048d487`
  failed the Windows jobs. The Git Bash bootstrap harness now converts absolute Windows paths
  with `cygpath -u` and handles `PATH` as a semicolon list; the missing-cache tests unset
  `HOME`/`XDG_CACHE_HOME` in a test-only prelude. `platform/windows_trust.py` resolves
  `OWNER RIGHTS` (`S-1-3-4`) against the descriptor's already-validated owner while
  `CREATOR OWNER` (`S-1-3-0`) stays fail-closed. Record:
  [[phases/V1_1_POST_CI_REMEDIATION_2]].
- **Post-review remediation:** P1 (planted SignTool execution), P2 (non-Windows discovery and
  output classification), P3 (fatal artifact error semantics), and four lower-priority
  observations are addressed and committed in `ab153cf`; see the
  [[phases/V1_1_POST_REVIEW_REMEDIATION|post-review remediation record]]. The remote CI
  `Tests` failure on run `48973202504` is still unexplained (logs return HTTP 403); do not
  close that blocker from local greenness.
- **SignTool trust (ADR-0027):** accepted 2026-12-12. Increment 1 (OS-known-folder anchoring,
  ACL/volume validation, reparse rejection, containment, and process isolation) is
  implemented and locally verified. Increment 2 (Microsoft publisher identity via
  `WinVerifyTrust`) is **blocked** because the expected subject/issuer/root/thumbprint has
  not been established from reliable evidence. SignTool cannot execute until both increments
  pass. Full record: [[phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION]].
- **Windows CI failure remediation and ACL inheritance (2026-12-13, commit `048d487`):** run
  `48995275868` on commit `ab153cf` failed all 39 Windows tests. The harness fixes (temporary
  Bash script, Git Bash runner invocation, short `RUNNER_TEMP` PowerShell root, trusted-owner
  fixture, LF scripts) are recorded in
  [[phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION]]. The owner accepted
  [[adr/ADR-0027-amendment-1-ace-inheritance-semantics|ADR-0027 Amendment 1]] with
  **Option B**, and the inheritance-aware evaluator is implemented: inherit-only ACEs are
  evaluated on children, untrusted child creation/replacement/deletion and DACL/owner rights
  stay denied, and existing children are inspected directly, with no blanket `CREATOR OWNER`
  exemption. Record: [[phases/V1_1_ACL_INHERITANCE_REMEDIATION]].
- **Immediate next steps:** review, commit, and push the remediation 4 Windows follow-up,
  then obtain a fresh Windows CI run on Python 3.11–3.13 and record the results of
  all six quality matrix jobs (all six must pass), including `tests/windows/test_increment1_native.py` on
  `windows-latest`; do not treat the local Linux result as Windows validation. Then obtain
  publisher-identity evidence from a genuine Windows SDK installation with
  `scripts/collect_signtool_identity.py`; implement `WinVerifyTrust` + signer matching only
  after that evidence exists; run Windows-native ACL, junction/mount-point, identity, 32/64-bit
  Python, PowerShell 5.1/7, and network-disabled validation; obtain the remote CI `Tests`
  output. Do not enable SignTool or claim publisher trust before those steps pass. See
  [[phases/V1_1_WINDOWS_TRUST_VALIDATION]] and
  [[phases/V1_1_POST_CI_REMEDIATION_4]] (current harness record),
  [[phases/V1_1_POST_CI_REMEDIATION_3]], and
  [[phases/V1_1_POST_CI_REMEDIATION_2]] (prior harness records).
- **Canonical specification:** [[PHASE_ROADMAP]] → “Phase 7 — Runtime Smoke Testing
  (Optional, V1.1)” and [[PHASE_ROADMAP]] → “Phase 8 — Testing, Documentation & SKILL.md”.
  The V1.1 remediation plan and the Phase 1/Phase 2/Phase 3/Phase 4 completion records are in
  [[phases/V1_1_ROADMAP]].
- **Release state:** the annotated `v1.0.0` tag and GitHub Release exist at
  `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (2026-12-05). That release predates the
  rebranding and the V1.1 changes; it is not a V1.1 artifact and must not be moved or
  reused. The V1.1 branch is unreleased; `origin/fix/v1.1-post-review-remediation` is at
  `c012e82`, while the remediation 4 Windows follow-up changes are local. Remaining
  manual decisions are the next version number, a new commit/pin, Windows/PowerShell and
  Python 3.11/3.12/3.13 CI confirmation, licensing consistency, and a new tag. See
  [[phases/V1_1_FINALIZATION_REPORT]] and [[RELEASING]] for the exact procedure.

> Do not start runtime execution (Phase 7) without an explicit V1.1 go/no-go decision and a
> superseding ADR to [[adr/ADR-0009-runtime-test-separation|ADR-0009]]. V1 ships
> static-only. The V1.1 roadmap does not authorize runtime execution or any fix by itself;
> each phase needs its own implementation, tests, ADR where required, and completion
> evidence.

## V1.1 remediation order

1. ✅ **Phase 1 — correctness fixes (complete 2026-12-09).** Dependency support-distribution
   mappings, `ART-003` runtime DLL validation, `cx_Freeze`/`py2exe` `setup.py` detection,
   `RES-003` wording, and bundle-manifest documentation. Rule catalog `2026.12.4`.
2. ✅ **Phase 2 — provisioning hardening (complete 2026-12-10).** Validated absolute cache
   resolution (`XDG_CACHE_HOME`/`HOME`, `LOCALAPPDATA`/`USERPROFILE`), `code=18`, richer
   `code=11` interpreter diagnostics, read-only `AUDITOR_PREFLIGHT=1`, and a rebuilt
   verified bundle. No pin, schema, rule, or policy change.
3. ✅ **Phase 3 — coverage-aware artifact inspection (complete 2026-12-11).** ADR-0025
   accepted. The no-follow symlink boundary is unchanged; visible positive evidence is
   reported, absence-based checks become `SKIPPED`, and a partial audit stays
   `PARTIAL`/`REVIEW_REQUIRED` with the default policy failing.
4. ✅ **Phase 4 — target coverage and policy (complete 2026-12-12).** ADR-0026 accepted
   (owner option 1). Unknown and non-Windows targets are audit-level coverage gaps:
   `PARTIAL`, `REVIEW_REQUIRED`, default policy `FAIL`/exit `1`; `PROJ-012` reports a known
   non-Windows target. Windows behavior and rule-level `NOT_APPLICABLE` are unchanged. Rule
   catalog `2026.12.5`; report schema `1.0` unchanged.
5. **Feature candidates (V1.2, not V1.1).** Installer signatures, Qt GUI libraries, static
   build-command evidence, and additional packagers.

V1.1's planned remediation (Phases 0–4) is complete. Do not add V1.2 feature work without a
new phase decision.

## V1.1 Phase 7 — only after a new decision

If the product owner decides to schedule runtime testing:

1. Record a superseding ADR with the approval gates and threat model.
2. Implement `doctor smoke-test <exe> --approve-execution` as a **separate** command; never
   add execution to `doctor audit`.
3. Enforce a fixed argument list, no shell, a temporary working directory, a sanitized
   environment, a startup timeout, process-tree termination, and bounded redacted output.
4. Add `RUN-001`–`RUN-004` and tests that prove approval is required and that a successful
   launch is not reported as clean-machine validation.
5. Update [[SECURITY_MODEL]], [[TEST_STRATEGY]], [[DIAGNOSTIC_RULES]], and the status notes.

## Maintenance work (no phase decision required)

1. Fix verified false positives with a fixture and a test; do not suppress a rule silently.
2. Extend the dependency import-name allowlist only when a verified mapping is needed.
3. Keep the cross-platform CI matrix green and the security invariants clean.
4. Keep [[SKILL]], [[CLI]], [[LIMITATIONS]], and [[RELEASING]] synchronized with behavior.
5. Re-run the performance harness after parser or scan changes and record any regression.
6. Keep Graphify refreshed after structural changes; the hosted index may lag the local
   graph until a re-index is approved.
7. Keep the `.github/workflows/release.yml` publish job gated on a `v*` tag; a manual
   dispatch from a branch must build and verify without publishing a branch-named release.
8. Keep the sdist allowlist, `scripts/build_agensi_bundle.py`, and
   `tests/integration/test_release_packaging.py` synchronized when a top-level directory
   becomes product content (ADR-0020).
9. Review pinned GitHub Action SHAs periodically and update them deliberately with the
   reviewed version comment.
10. Keep internal session/status/phase/prompt/agent-workflow docs out of the sdist and
    Agensi bundle; run the private-marker scan before release.
11. Keep `.opencode/` local and gitignored. Do not vendor third-party tooling without a
    license/provenance review and the required attribution.
12. Verify the bundle with `scripts/verify_engine.py` and `PYTHONDONTWRITEBYTECODE=1`, and
    confirm no `__pycache__` or `.pyc` files remain before upload. Check that the manifest
    records the pinned revision and `source_tree: "clean"` for a release build.
13. After publishing a new engine revision, advance the full-SHA pin in both `SKILL.md`
    bootstrap blocks and the reference links, rerun the bootstrap tests, rebuild the
    bundle, and record the new SHA in `docs/RELEASING.md` and
    `docs/status/CURRENT_STATUS.md`. Never edit only the generated bundle. Keep
    `scripts/verify_engine.py` and `scripts/sanitize_git_error.py` byte-identical to the
    copies embedded in both bootstraps.
14. Re-run the offline acceptance checks after changing the bootstrap or bundle builder:
    valid bundle, valid cache, DNS failure with no report, tampered file, missing manifest,
    invalid cache, separate-shell runner invocation, and sanitizer failure. PowerShell
    execution requires a Windows host or `pwsh`.
15. Do not change the licensing metadata without an ADR; the project is MIT licensed
    (ADR-0023). Do not publish to a marketplace without explicit owner approval of the
    distribution terms.

## Acceptance criteria for a V1 release

- Full test matrix green on Windows and Linux, Python 3.11–3.13.
- Quality targets in [[TEST_STRATEGY]] met or deviations documented.
- `SKILL.md` examples produce the documented output.
- No unsupported claim appears in marketing or docs.
- Install from a clean environment works.
- Security acceptance checklist complete.
- `pytest`, `ruff check`, `ruff format --check`, and `mypy src` pass.
- The release workflow quality gate passes; publishing remains tag-gated.
- The sdist and bundle contain no private paths/workspace URLs and no internal session,
  status, phase, prompt, or agent-workflow docs.
- The bundle contains no `__pycache__` or `.pyc` files after launcher verification.
- `engine-manifest.json` records the pinned revision, engine version, required files, and a
  hash for every other bundle file; `scripts/verify_engine.py` exits `0`.
- The offline acceptance checks pass: valid bundle, valid cache, DNS failure with no report,
  tampered file, missing manifest, invalid cache, and separate-shell runner invocation.
- Distribution terms have owner approval if publishing to a marketplace; the license is
  MIT (ADR-0023).
- The version is `1.0.0`, the release notes are in [[CHANGELOG]], and the release manager
  creates the `v1.0.0` tag after the checklist passes.

## Out of scope

- New diagnostic domains.
- Runtime launch without a V1.1 decision.
- V2/V3 platform support.
- Network calls, telemetry, or cloud upload.

## Verification

```bash
.venv/bin/python -m pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/doctor --version
.venv/bin/python scripts/check_security_invariants.py
.venv/bin/doctor audit tests/fixtures/projects/healthy_resources --target windows-x64 --allow-incomplete --fail-on critical --ci
```

Report actual results, not expected ones. See [[DEVELOPMENT_WORKFLOW]] and
[[RELEASING]].
