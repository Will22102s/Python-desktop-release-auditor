# Next Steps

- **Current phase:** V1 complete — Phases 0–6 and 8 are complete.
- **Next phase:** none scheduled. Phase 7 (runtime smoke test) remains deferred to V1.1.
- **Canonical specification:** [[PHASE_ROADMAP]] → “Phase 7 — Runtime Smoke Testing
  (Optional, V1.1)” and [[PHASE_ROADMAP]] → “Phase 8 — Testing, Documentation & SKILL.md”.
- **Release state:** V1 release prepared at `1.0.0`; the V1 blocker remediation is complete.
  Remaining manual decisions are licensing/distribution approval, Windows/3.11/3.12 CI
  confirmation, and tag creation. See [[RELEASING]] for the exact procedure.

> Do not start runtime execution (Phase 7) without an explicit V1.1 go/no-go decision and a
> superseding ADR to [[adr/ADR-0009-runtime-test-separation|ADR-0009]]. V1 ships
> static-only.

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
