# V1.1 Finalization Report

- **Date:** 2026-12-12
- **Scope:** V1.1 release-readiness assessment and finalization evidence for Python Desktop
  Release Auditor
- **Verdict:** **NOT READY**
- **Baseline commit:** `e5f902c1917a95485d4d3b7fbca676307da8944a`
- **Worktree state:** uncommitted V1.1 Phase 0–4 changes plus this report's documentation
  corrections and one test-only fix

> This report is release preparation evidence, not a release. No commit, push, tag,
> publication, upload, or remote-ref change was performed. The published `v1.0.0` tag and
> GitHub Release pre-date this work and are not V1.1 artifacts.

## 1. Purpose, scope, and constraints

The purpose was to determine whether the V1.1 work can be handed to an independent reviewer
as a release candidate, with every claim backed by reproducible evidence. The constraints
were:

- Release preparation only. No publish, upload, tag creation/movement/deletion, commit,
  push, pull, rebase, or reset.
- Feature freeze. No production logic, diagnostic behavior, rule definition, severity,
  confidence, status, schema, engine pin, or package version change without prior
  authorization.
- Documentation corrections and finalization records were allowed when evidence-backed. A
  production defect would be documented and classified as blocking or non-blocking.
- All prior notes were treated as historical context. Claims were re-verified against the
  working tree, Git history, built artifacts, and the remote read-only API.

Result: the implementation is locally verified, but the release state is **not certifiable**
as a V1.1 release candidate. The blockers are in §13.

## 2. Verified baseline and environment

| Item | Verified value | Evidence |
|---|---|---|
| Host OS | Linux (Ubuntu 26.04) | local run |
| Python | 3.13.15 (`.venv`) | `.venv/bin/python --version` |
| Package version | `1.0.0` | `src/release_doctor/version.py`; `doctor --version` |
| CLI | `doctor 1.0.0` | command output |
| Distribution | `python-desktop-release-doctor` | `pyproject.toml` |
| Import package | `release_doctor` | source tree |
| Python baseline | `>=3.11` | `pyproject.toml` |
| Runtime dependencies | none | `pyproject.toml` |
| Report schema | `1.0` | `schemas/report.schema.json`; `docs/REPORT_SCHEMA.md` |
| Rule catalog | `2026.12.5` | `src/release_doctor/rules/catalog.py` |
| Readiness states | `BLOCKED`, `REVIEW_REQUIRED`, `PASS_WITH_WARNINGS`, `READY_FOR_MANUAL_VALIDATION` | domain enums and rules |
| Exit codes | `0` pass, `1` policy fail, `2` input/config, `3` engine failure | `docs/CLI.md`; CLI runs |
| Engine pin | `d39dd988efdc314234e1d329e03ffc9346fadc8a` | `SKILL.md` Bash and PowerShell blocks |
| License (working tree) | MIT | `LICENSE`, `pyproject.toml`, ADR-0023 |

A PowerShell 7.4.6 binary was downloaded to `/tmp/opencode/pwsh` **only to execute the
tests that this Linux host normally skips**. It is not a project dependency and is not in
the repository. This changed the verification claim from "5 tests skipped" to "5 tests
executed and passing" on this host.

## 3. Git, tag, and published-release state

### Git

- Branch `main`; `HEAD` and `origin/main` are both
  `e5f902c1917a95485d4d3b7fbca676307da8944a`.
- 69 working-tree entries before this report was added (modified and untracked Phase 0–4
  work). The V1.1 work is **not committed**.
- `git describe --tags --always HEAD` → `v1.0.0-6-ge5f902c`: HEAD is 6 commits after the
  tag target.
- ADR-0025 and ADR-0026 are untracked working-tree files. The finalization report is the
  same.

### Published tag and release

| Fact | Verified value |
|---|---|
| Tag | annotated `v1.0.0`, tag object `a65133da818b43cd88d43e47db65d4a9dc53db30` |
| Tag target | commit `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` |
| Tagger date | 2026-12-05 |
| Tag message | `Python Desktop Release Doctor 1.0.0` |
| Remote match | `git ls-remote --tags origin` returns the same tag object and peeled commit |
| GitHub Release | published 2026-12-05T05:45:53Z by `github-actions[bot]`, not draft, not pre-release |
| Release assets | wheel `156,869` bytes, sha256 `d15123d0…`; sdist `316,879` bytes, sha256 `c5b7618c…` |
| Release workflow | run on `1a14dc0` completed successfully (quality gate, build, clean install, publish) |

The tag target is **pre-rebranding**:

- `pyproject.toml` at the tag: `license = { text = "Proprietary" }`, author
  `Python Desktop Release Doctor`.
- `CHANGELOG.md` at the tag: "Python Desktop Release Doctor".
- `src/release_doctor/rules/catalog.py` at the tag: `RULE_CATALOG_VERSION = "2026.12.2"`.
- The downloaded wheel and sdist declare `License: Proprietary` and contain no `LICENSE`
  file. This contradicts the current MIT decision (ADR-0023) and the README badge.

The GitHub Release body's "Full Changelog" link uses the earlier repository name
`Will22102s/Python-desktop-application-doctor`. It currently redirects (HTTP 301) to the
current repository, so it is stale but not broken.

**Conclusion:** earlier notes claiming "the `v1.0.0` tag has not been created" were wrong.
The tag and the release exist, were published before the rebranding and MIT license commit,
and must not be reused or moved. A V1.1 release requires a new version, a new commit, a new
pin, and a new tag.

## 4. V1.1 Phase 0–4 integrity

The Phase 0–4 records are in `docs/phases/V1_1_ROADMAP.md`; ADR-0025 and ADR-0026 are
**Accepted** and indexed in `docs/adr/README.md` and `docs/DECISIONS.md`.

| Phase | Claim | Independent check |
|---|---|---|
| 0 | Baseline and evidence-based plan | baseline re-run; issue classifications match the code and fixtures |
| 1 | Dependency support distributions, strict `ART-003`, `cx_Freeze`/`py2exe`, `RES-003` wording | fixtures and unit/integration tests pass; catalog `2026.12.4` is historical |
| 2 | Provisioning hardening, `code=18`, `code=11` diagnostics, read-only preflight | Bash and PowerShell tests pass, including with `pwsh` present |
| 3 | Coverage-aware artifact inspection; no-follow boundary | `ArtifactInventory` separates `skipped_entries` and `scan_errors`; symlink run produces no `SYS-003` and no follow |
| 4 | Target coverage gap, `PROJ-012`, policy | CLI runs and schema validation in §8 |

No Phase 0–4 record overstates a result that this assessment could not reproduce, with one
exception: the "5 skipped" figure hid a failing PowerShell preflight test. That is addressed
in §9 and §13.

## 5. Stable contracts and compatibility

The following are unchanged by V1.1 and verified:

- Report schema `1.0` and the `urn:python-desktop-release-doctor:report:1.0` identifier.
- Package and CLI version `1.0.0`; no version bump was made.
- Distribution name, CLI name, import package, configuration filename, report filenames.
- Exit-code meanings `0|1|2|3`.
- Rule prefixes and existing rule IDs/severities/confidences/statuses.
- Engine pin `d39dd988efdc314234e1d329e03ffc9346fadc8a` in `SKILL.md` and the bundle.

The V1.1 changes that are intentional and documented:

- Rule catalog `2026.12.3` → `2026.12.4` (Phase 1) → `2026.12.5` (Phase 4).
- New rule `PROJ-012` (`HIGH`/`WARNING`, confidence `HIGH`) for a known non-Windows target.
- New audit-level coverage gap behavior for unknown/non-Windows targets (ADR-0026).

No schema field was added or removed; `readiness.coverage_gaps` remains an array of strings.

## 6. Security boundary and no-execution review

Verified in code, tests, and documentation:

- Static inspection only: target project code, `.spec` files, build backends, installers,
  and packaged executables are never imported, `exec`'d, `eval`'d, or run.
- PyInstaller specs are parsed with `ast`; execution sentinels in
  `tests/security/test_no_execution.py` prove it.
- Artifact traversal uses `os.walk(followlinks=False)`, never opens or resolves a skipped
  symlink, and separates deliberate skips from genuine scan errors.
- The only permitted subprocess is `parsing/authenticode.py` (`signtool verify`), with fixed
  arguments, `shell=False`, a timeout, and bounded output. The static release gate
  `scripts/check_security_invariants.py` reports exactly that allowlist.
- Secrets are redacted in JSON, Markdown, and HTML; a symlinked external secret is not read
  or echoed (verified with a manual artifact run).
- Runtime execution (Phase 7) remains deferred; ADR-0009 is in force.

Residual limitation: a present Authenticode signature cannot be validated on Linux without
SignTool; it is reported as `SKIPPED`/`CAPABILITY_UNAVAILABLE`, never a pass.

## 7. Coverage-aware artifact inspection (Phase 3) evidence

A manual audit with a symlink inside an otherwise healthy Windows artifact produced:

- completeness `PARTIAL`;
- readiness `REVIEW_REQUIRED`;
- no `SYS-003`;
- `ART-004`–`ART-008` and the Qt artifact checks `SKIPPED`/`CAPABILITY_UNAVAILABLE`;
- no finding for the external secret, and the secret text was absent from the report.

This matches ADR-0025: visible positive evidence is reported; absence-based conclusions are
skipped; the no-follow boundary is not weakened. The `PARTIAL` status and the default policy
failure keep the audit from claiming readiness.

## 8. Target coverage and policy (Phase 4) evidence

Four CLI audits of `tests/fixtures/projects/healthy_pyside6` were schema-validated:

| Run | Target | Completeness | Readiness | Policy | Exit | Findings |
|---|---|---|---|---|---|---|
| explicit Linux | `linux-x64` | `PARTIAL` | `REVIEW_REQUIRED` | `FAIL` | `1` | `PROJ-012` HIGH/WARNING, `DEP-009` INFO |
| unknown | inferred `unknown` | `PARTIAL` | `REVIEW_REQUIRED` | `FAIL` | `1` | `PROJ-009` MEDIUM, `DEP-009` INFO |
| explicit Windows | `windows-x64` | `PARTIAL` | `REVIEW_REQUIRED` | `FAIL` | `1` | `DEP-009` INFO (no target gap) |
| Linux + `--allow-incomplete --fail-on critical` | `linux-x64` | `PARTIAL` | `REVIEW_REQUIRED` | `PASS` | `0` | `PROJ-012`, `DEP-009` |

The Linux run's `readiness.coverage_gaps` includes
`target linux-x64 is outside validated release coverage (Windows targets only)`. The unknown
run has no `PROJ-012`, only `PROJ-009`. `--allow-incomplete` passed the policy but did not
upgrade readiness. This is the intended ADR-0026 behavior.

Note: the Windows run is still `PARTIAL`/`REVIEW_REQUIRED` because no artifact was supplied
on this Linux host, not because of target coverage. That is consistent with the "skipped is
not a pass" rule.

## 9. Verification suite results

All commands were run from the repository root on 2026-12-12.

```text
PATH=/tmp/opencode/pwsh:$PATH .venv/bin/python -m pytest -q
701 passed in 51.90s

.venv/bin/python -m pytest -q
696 passed, 5 skipped in 37.93s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6930 statements, 578 missed, 92%
696 passed, 5 skipped in 52.25s

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
200 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
DIFF_CHECK_CLEAN
```

A final run after this report was added reports `201 files already formatted`; Ruff also
formats fenced code in the Markdown documents, so the count grew by this report. No
formatting failure occurred in either run.

The five skipped tests are the PowerShell bootstrap tests. With `pwsh` 7.4.6 on `PATH`, all
701 tests pass. Running them exposed a real test defect, described next.

### Test-only correction

`test_powershell_preflight_reports_a_bundle_without_writing` ran with
`cwd=tmp_path` while `LOCALAPPDATA` pointed inside `tmp_path`. Phase 2 correctly treats a
cache inside the current directory as a project-local cache and returns
`PROVISION_FAILED code=18`, so preflight reported `blocked`, not `ready`. The test now runs
from `tmp_path/project`, outside the cache tree. Only the test changed; provisioning behavior
and the product were not modified.

This defect means the "5 skipped" baseline was hiding a test that fails on any
PowerShell-capable host, including Windows CI. The baseline number alone was not evidence
that the PowerShell path was healthy.

## 10. Platform and CI evidence

### Local

- Linux, Python 3.13.15: full suite, coverage, Ruff, format, Mypy, CLI, and security gate
  pass.
- `pwsh` 7.4.6 on Linux: all 701 tests pass after the test-only correction. This is
  **PowerShell-on-Linux**, not Windows-native evidence.

### Remote (read-only GitHub API; no CI started)

- `ci.yml` defines `quality` for `ubuntu-latest` and `windows-latest` × Python
  3.11/3.12/3.13, plus `security gates` and `clean-install package`.
- CI run 7 on `e5f902c` (the latest push) **failed** at the `Tests` step on all six quality
  jobs. `security gates` and `clean-install package` passed.
- CI run 6 on `d39dd98` also failed at `Tests`. That failure was reproduced locally at
  `d39dd98`: `docs/ARCHITECTURE.md` linked to
  `adr/ADR-0024-skill-self-provisioning.md`, which did not exist at that commit. The link
  was fixed by `e5f902c`.
- The run 7 failure cause could not be retrieved: the job-log endpoint returns
  `403 "Must have admin rights to Repository."`. The full suite passes locally at
  `e5f902c` (`627 passed` with `pwsh`, `626 passed, 1 skipped` without). Do not infer that
  run 7 was green, and do not claim Windows-native or Python 3.11/3.12 proof from this host.

### Not verified anywhere in this assessment

- Windows-native execution of the Bash or PowerShell bootstrap.
- Python 3.11 and 3.12 execution of the V1.1 tree.
- Real Authenticode signature validation with SignTool.
- A marketplace upload of the skill bundle.
- Remote CI on the V1.1 working tree, because it is uncommitted and no CI run was started.

## 11. Documentation and metadata audit

The audit found and corrected factually stale release-state claims:

| File | Correction |
|---|---|
| `AGENTS.md` | tag/release exists at `1a14dc0`, pre-rebranding, not a V1.1 artifact |
| `docs/agent-context.md` | same, with a link to this report |
| `docs/status/CURRENT_STATUS.md` | current release state and the 2026-12-05 preparation record |
| `docs/status/NEXT_STEPS.md` | next release needs a new version, commit, pin, CI, and tag |
| `docs/RELEASING.md` | added a verified "Current release state" section and corrected the header |
| `docs/Home.md` | corrected the tag claim and version line |
| `docs/SESSION_STATE.md` | corrected the release line and tag line |
| `docs/SESSION_MEMORY.md` | added a release-state correction; corrected the table entry |
| `CHANGELOG.md` | disambiguated the historical `2026.12.4` entry; recorded the test-only fix |

Historical phase notes still contain true statements such as "no tag was created *in this
session*" or "not done: commit, tag, push, publish". They are preserved; the current-state
documents and the correction note carry the verified release state.

Other audit results:

- `README.md` claims MIT; this is true for the working tree, not for the published
  `v1.0.0` artifacts. The finalization report records the difference.
- `SKILL.md` is the canonical skill; its pin, readiness definitions, coverage-gap
  orchestration, and bundle layout match the implementation.
- `docs/PRODUCT_SPEC.md`, `docs/LIMITATIONS.md`, `docs/CLI.md`, `docs/CI.md`, and
  `docs/REPORT_SCHEMA.md` agree on the target-coverage and `--allow-incomplete` behavior.
- `LICENSE` is MIT and agrees with `pyproject.toml` and ADR-0023.
- The `v1.0.0` release is the only published release; no V1.1 release exists.

## 12. Agensi bundle audit

Rebuilt from the current working tree with:

```bash
.venv/bin/python scripts/build_agensi_bundle.py --force --allow-dirty
.venv/bin/python scripts/verify_engine.py \
  dist/agensi-bundle/python-desktop-release-auditor \
  d39dd988efdc314234e1d329e03ffc9346fadc8a
```

| Check | Result |
|---|---|
| Build exit | `0` |
| Bundle root | `dist/agensi-bundle/python-desktop-release-auditor/` |
| Files | 127 (126 hashed + manifest) |
| Bytes | 1,285,066 |
| Manifest version | `1` |
| Product | `Python Desktop Release Auditor` |
| Engine version | `1.0.0` |
| `engine_revision` | `d39dd988efdc314234e1d329e03ffc9346fadc8a` |
| `source_tree` | `modified` |
| `verify_engine.py` | exit `0`; version, revision, and verifier hash printed |
| `SKILL.md` identity | byte-identical to the repository copy (`cmp` exit `0`) |
| Bytecode/temp/credentials | no `__pycache__`, `.pyc`, `.pyo`, `.tmp-*`, `.env`, `.pem`, or `.key` |
| Internal content | no `docs/status`, `docs/phases`, `docs/SESSION*`, `docs/agent-context*`, `tests`, or `.github` |
| Launcher | `scripts/doctor.py --version` → `doctor 1.0.0` |

**Provenance defect:** the bundle carries the working-tree engine (rule catalog
`2026.12.5`), but the manifest records the pin `d39dd98` as `engine_revision`. The pin's
catalog is `2026.12.3`, and 14 engine files differ from the working tree
(525 insertions/134 deletions), including `platform/targets.py`, the artifact and security
modules, and the rule definitions. `source_tree: "modified"` is honest, but the revision
label is not a revision of the bundled code. The bundle is a local, unreleased artifact; it
must not be published as-is.

The bundle is in a gitignored directory and was not uploaded.

## 13. Findings, risks, and release blockers

### Blocking

1. **V1.1 is uncommitted.** `HEAD` is `e5f902c`; Phase 0–4 changes, both accepted ADRs, the
   Phase 4 test file, and six fixtures are working-tree/untracked files. There is no commit
   that an independent reviewer or CI can check out as "V1.1".
2. **The bundle's engine revision is not the bundled engine.** The manifest says
   `d39dd98` while the code is the `2026.12.5` working tree. A published bundle would carry
   a false provenance label. Fix by committing the V1.1 engine, updating the `SKILL.md` pin
   to that commit, rebuilding, and verifying, or by an approved ADR that changes the
   manifest semantics.
3. **Remote CI on `HEAD` is red.** Run 7 on `e5f902c` failed `Tests` on all six quality jobs;
   the cause was not retrievable with read-only access. The latest green run is run 5 at
   `7cf6ba9`. The V1.1 tree has no CI evidence at all because it is uncommitted.
4. **Published `v1.0.0` has the old identity and a contradictory license.** The tag and
   release are pre-rebranding, catalog `2026.12.2`, and the published wheel/sdist say
   `License: Proprietary` with no `LICENSE` file. The repository is now MIT. The version is
   still `1.0.0`, so a V1.1 release cannot be published without a new version and tag.

### Non-blocking, but must be stated

- Windows-native bootstrap, Python 3.11/3.12, and real Authenticode remain unverified on
  this host. CI evidence exists for the committed pre-V1.1 tree only.
- The Linux PowerShell run is not Windows evidence, even though it found and helped fix a
  real test defect.
- Graphify was refreshed (`2519` nodes, `7406` edges, `205` communities) and resolves
  `target_coverage_gap`, `target_is_outside_validated_coverage`, `ArtifactInventory`,
  `_skipped_absence`, and the Phase 4 tests. The refresh reported no topology change after
  the documentation edits. ADR Markdown files and this report are **not** indexed without a
  semantic API key: `grep` finds zero `ADR-0025`, `ADR-0026`, or `PROJ-012` nodes, and
  `graphify explain "ADR-0026"` returns no node. `graphify section` exits with a traceback
  for the tested label. The Obsidian vault remains the authoritative documentation store;
  no paid API or cloud upload was enabled.
- The five skipped tests were not a benign environment detail; the PowerShell preflight test
  was failing on any host with `pwsh`. It is fixed as a test-only change.

## 14. Final verdict and required actions

**Verdict: NOT READY.**

The V1.1 implementation is internally consistent, locally verified, and the security
boundaries hold. It is not ready to be presented as a release candidate because the work is
uncommitted, the bundle records a pin that does not contain the bundled engine, remote CI on
`HEAD` is red with an unavailable cause, and the only published release is a pre-rebranding,
Proprietary-licensed `v1.0.0` while the tree is MIT at the same version.

Required actions before a re-assessment can return a different verdict:

1. Commit the V1.1 tree (including both ADRs, the Phase 4 tests, and fixtures) and make the
   remote CI run green on that commit.
2. Update the `SKILL.md` pin to the V1.1 engine commit, rebuild the bundle, and verify that
   the manifest revision, hashes, and `source_tree` describe the bundled code.
3. Choose a new version (for example `1.1.0`), update `pyproject.toml`, the version
   constant, the changelog, and the release documentation; do not reuse or move `v1.0.0`.
4. Confirm the license metadata of the new release (MIT) and include the `LICENSE` file in
   both distributions; do not claim that the published `v1.0.0` is MIT.
5. Obtain Windows-native, Python 3.11/3.12, and Authenticode evidence from CI or a Windows
   host, or record them explicitly as accepted limitations for the new release.

Until then, the correct statement is: **V1.1 is implemented and locally verified, but not
release-ready and not presented as ready for release.**

## Appendix: commands used for the key evidence

```bash
git rev-parse HEAD
git status --porcelain
git describe --tags --always HEAD
git cat-file -p v1.0.0
git ls-remote --tags origin 'refs/tags/v1.0.0' 'refs/tags/v1.0.0^{}'

.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target linux-x64 --ci \
  --output /tmp/opencode/fin-linux
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --ci \
  --output /tmp/opencode/fin-unknown
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target windows-x64 --ci \
  --output /tmp/opencode/fin-windows
.venv/bin/doctor audit tests/fixtures/projects/healthy_pyside6 --target linux-x64 --ci \
  --allow-incomplete --fail-on critical --output /tmp/opencode/fin-allow

.venv/bin/python scripts/build_agensi_bundle.py --force --allow-dirty
.venv/bin/python scripts/verify_engine.py \
  dist/agensi-bundle/python-desktop-release-auditor \
  d39dd988efdc314234e1d329e03ffc9346fadc8a

graphify update .
graphify query "target_coverage_gap"
graphify query "ArtifactInventory skipped_entries partial inventory"
```

Read-only remote checks used `https://api.github.com` for the workflow runs, jobs, release,
tag ref, and repository metadata. Job logs were not accessible.
