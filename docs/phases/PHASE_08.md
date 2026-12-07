# Phase 8 — Testing, Documentation & SKILL.md

- **Status:** ✅ Complete (2026-12-05)
- **Canonical scope:** [PHASE_ROADMAP](../PHASE_ROADMAP.md#phase-8--testing-documentation--skillmd)
- **Depends on:** Phases 1–6 (complete). Phase 7 remains deferred to V1.1 by
  [ADR-0009](../adr/ADR-0009-runtime-test-separation.md).
- **Rules added:** none. Phase 8 hardens the release and packages it; it does not add a
  diagnostic domain or renumber rules.
- **ADR:** [ADR-0019](../adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md)

> `docs/phases/PHASE_08.md` did not exist. This specification is derived from the
> authoritative roadmap, [TEST_STRATEGY](../TEST_STRATEGY.md#10-quality-targets),
> [SECURITY_MODEL](../SECURITY_MODEL.md#11-security-acceptance-criteria),
> [PRODUCT_SPEC](../PRODUCT_SPEC.md#7-commercial-positioning), and
> [ADR-0009](../adr/ADR-0009-runtime-test-separation.md). The roadmap remains the source
> of truth for scope and acceptance.

## Objectives

Harden the V1 release and package it for Agensi distribution without adding a diagnostic
domain, weakening static-only inspection, or introducing runtime execution.

## Required features

1. **Cross-platform CI.** Windows and Linux, Python 3.11–3.13, with lint, format, type
   checking, tests, and a clean-install smoke test.
2. **Release workflow and artifacts.** Build sdist/wheel, install the wheel in a clean
   virtual environment, and verify the `doctor` entry point.
3. **User documentation.** Final `README.md`, `docs/CLI.md`, `docs/TROUBLESHOOTING.md`,
   and `docs/LIMITATIONS.md`.
4. **`SKILL.md`.** An Agensi skill that orchestrates the CLI and interprets the
   authoritative JSON report. It must not reimplement checks, invent findings, or upgrade
   a heuristic into a confirmed defect.
5. **Bundled scripts layout.** A launcher that works from a bundle without installation,
   alongside the normal `doctor` console script.
6. **Performance pass.** A deterministic large-project generator and a recorded benchmark.
7. **Security review.** Map every acceptance criterion in
   [SECURITY_MODEL.md §11](../SECURITY_MODEL.md#11-security-acceptance-criteria) to
   executable evidence and review the new Phase 8 surface.
8. **Versioning and release checklist.** A documented version policy, release checklist,
   and Agensi bundle layout.

## Architecture requirements

- Reuse the existing package, CLI, engine, reporting, and schema. Do not duplicate the
  finding model or rule catalog.
- `SKILL.md` invokes the CLI; it must not contain a second implementation of any rule.
- The bundled launcher (`scripts/doctor.py`) only bootstraps `src/` and calls the existing
  CLI `main()`. It performs no target execution and no network access.
- CI and release workflows use the repository's own commands; they do not add runtime
  dependencies to the package.
- Runtime smoke testing remains out of scope. `doctor audit` still never launches an
  executable, installer, or target code.
- Version is read from `src/release_doctor/version.py`; the report schema version is
  independent (`1.0`).

## Acceptance criteria

- Full test matrix committed for Windows and Linux, Python 3.11–3.13. The local Linux run
  is `538 passed`; Windows/3.11/3.12 are CI evidence once the workflow runs, not local
  claims.
- Quality targets in [TEST_STRATEGY.md §10](../TEST_STRATEGY.md#10-quality-targets) met or
  deviations documented.
- `SKILL.md` examples produce the documented CLI behavior.
- No unsupported claim appears in the skill, README, or release documentation.
- Install from a clean environment works (wheel install in a fresh virtual environment).
- The security acceptance checklist is complete and reviewed.
- Existing Phase 0–6 behavior remains intact; the full test suite, Ruff, Ruff format, and
  Mypy pass.

## Explicit exclusions

- Runtime launch or smoke testing (Phase 7 / V1.1; ADR-0009 remains in force).
- New diagnostic rules, new packagers, or new framework depth.
- Signing, timestamping, installer compilation, or application packaging.
- PyPI publication, hosted dashboards, telemetry, network calls, or cloud upload.
- macOS deep artifact checks and V2/V3 platform support.
- Changing the report schema or rule catalog version.

## Resolved ambiguities

| Question | Decision |
|---|---|
| Agensi layout: single file or bundled package? | Bundle the typed `src/release_doctor/` package plus a thin `scripts/doctor.py` launcher. The installed `doctor` entry point remains the primary path. See ADR-0019. |
| Where does `SKILL.md` live? | Repository root, next to `README.md`, so the Agensi bundle root contains the skill contract. |
| Does the skill reimplement checks? | No. It runs the CLI and interprets JSON. The engine is the only source of findings. |
| How is performance measured? | A deterministic generator plus a repeatable timing script. Results are recorded as local evidence, not as a CI gate. |
| How is the security review evidenced? | A checklist mapping each criterion to an existing test or source control, plus a static invariant scanner. |
| Does Phase 8 bump the version? | The release manager bumps `version.py` and tags the release when the working tree is committed. This phase documents the policy and checklist; it does not fabricate a release tag. |

## Implementation

- `.github/workflows/ci.yml`: Linux + Windows, Python 3.11–3.13, lint, format, type check,
  tests, security invariants, CLI smoke tests, a static audit smoke test, a dedicated
  security job, and a clean-install package job.
- `.github/workflows/release.yml`: tag-triggered sdist/wheel build, `twine check`,
  Windows/Linux wheel verification, and GitHub release publication.
- `scripts/doctor.py`: bundled launcher that adds `src/` to `sys.path` and calls the
  existing CLI `main()`.
- `scripts/check_security_invariants.py`: static release gate for `shell=True`,
  `os.system`, `eval`, `exec`, `pickle.load`, network imports, unexpected `subprocess`
  use, and a V1 `runtime/` package.
- `scripts/benchmark_large_project.py`: deterministic large-project generator and timing
  harness. The generated project is never imported or executed.
- `SKILL.md`: Agensi orchestration contract. It runs the CLI, reads the authoritative JSON
  report, quotes findings, and forbids inventing or upgrading findings.
- `docs/CLI.md`, `docs/TROUBLESHOOTING.md`, `docs/LIMITATIONS.md`, and
  `docs/RELEASING.md`: user-facing reference, failure guidance, honest limitations, and the
  release/bundle checklist.
- `docs/security/PHASE_8_SECURITY_REVIEW.md`: acceptance-criterion evidence map and
  Phase 8 surface review.
- `docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md`: bundle layout and
  orchestration decision.
- `tests/integration/test_phase8_packaging.py`: launcher, skill structure, CI/release
  workflow, document-link, security-invariant, and benchmark tests.
- Updated `README.md`, `docs/Home.md`, `docs/PHASE_ROADMAP.md`,
  `docs/TEST_STRATEGY.md`, `docs/ARCHITECTURE.md`, `docs/PRODUCT_SPEC.md`,
  `docs/PROJECT_OVERVIEW.md`, `docs/CI.md`, `docs/SECURITY_MODEL.md`,
  `docs/status/CURRENT_STATUS.md`, `docs/status/NEXT_STEPS.md`,
  `docs/SESSION_STATE.md`, `docs/SESSION_MEMORY.md`, `docs/agent-context.md`, `AGENTS.md`,
  `docs/DECISIONS.md`, `docs/adr/README.md`, and `docs/phases/README.md`.

## Verification evidence

Local Linux host, 2026-12-05:

```text
.venv/bin/python -m pytest -q
538 passed in 2.70s

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6704 statements, 587 missed, 91%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
192 files already formatted

.venv/bin/mypy src
Success: no issues found in 68 source files

.venv/bin/doctor --version
doctor 0.1.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (68 source files; subprocess allowlist: parsing/authenticode.py)
```

Clean-install and packaging evidence:

```text
python3 -m venv /tmp/rd-clean
/tmp/rd-clean/bin/python -m pip install .
/tmp/rd-clean/bin/doctor --version
doctor 0.1.0
/tmp/rd-clean/bin/doctor audit tests/fixtures/projects/healthy_resources \
  --target windows-x64 --ci --output /tmp/rd-clean-report \
  --allow-incomplete --fail-on critical
exit 0; report written

python -m build --outdir /tmp/rd-dist .
python -m twine check /tmp/rd-dist/*
PASSED wheel; PASSED sdist

.venv/bin/python scripts/doctor.py audit tests/fixtures/projects/healthy_resources \
  --target windows-x64 --ci --output /tmp/rd-launcher-report \
  --allow-incomplete --fail-on critical
exit 0; release-doctor-report.json written
```

Workflow syntax was parsed with PyYAML: `ci.yml` jobs `package`, `quality`, `security`;
`release.yml` jobs `build`, `publish`, `verify`.

Performance evidence (synthetic project, wall clock includes process startup):

```text
500 modules, 200 resources, 3 repeats:
  wall min 0.7875s, median 0.7960s, max 1.2973s; reported audit 633 ms

2000 modules, 500 resources, 2 repeats:
  wall min 2.2012s, median 2.2280s, max 2.2548s; reported audit 2002 ms
```

## Known limitations

- Windows execution and Python 3.11/3.12 are CI matrix items, not verified on this Linux
  host. The workflow matrix is committed; a local Linux run is not evidence for Windows
  behavior.
- The performance harness measures a synthetic project; real projects vary with file size,
  parser complexity, and host capability.
- The `expected.json` fixture-consolidation format in
  [TEST_STRATEGY.md §3.3](../TEST_STRATEGY.md#33-fixture-contract) is not applied to every
  fixture; the existing tests use inline assertions. This is a documented maintenance item,
  not a coverage gap.
- The Agensi bundle layout is a documented assumption until the marketplace format is
  confirmed by a real upload.
- The application version remains `0.1.0`; the release manager bumps it and creates the tag
  when the release is cut. This phase does not fabricate a tag from an uncommitted tree.
- Runtime behavior, clean-machine compatibility, and SmartScreen reputation remain out of
  scope.

---

## Addendum — skill provisioning and engine regression fixes (2026-12-06)

This addendum records post-completion maintenance; the Phase 8 acceptance record above is
unchanged.

### What changed

- Root `SKILL.md` is canonical and now provisions the engine when it is the only uploaded
  file. It pins the immutable full commit
  `d39dd988efdc314234e1d329e03ffc9346fadc8a`, implements Bash (Linux/macOS) and PowerShell
  (Windows) bootstrap blocks, and uses a per-revision user cache. A valid checkout is
  reused offline; unrelated or modified checkouts are refused and left untouched. The
  bootstrap writes a verified `run-doctor`/`run-doctor.ps1` runner and never requires
  `doctor` on `PATH` or `pip install .`.
- `scripts/build_agensi_bundle.py` copies the canonical `SKILL.md` byte-for-byte and fails
  on drift; the packaging tests assert identity.
- `INST-002` now detects user-data destinations in `[Dirs]` and `[Files]` after
  case-insensitive, separator-normalized matching (`userdata`, `user_data`, `user-data`,
  `appdata`, `saves`, and related names). `INST-004` reports whole-`{app}` uninstall
  deletion only when user-data paths exist and lists those paths as evidence.
- `DEP-006` now also detects a maintained catalog of development tools (`pytest`, `mypy`,
  `black`, `ruff`, `coverage`, and related tools) declared for production and imported by
  first-party source or listed as a PyInstaller hidden import. A declaration alone is not a
  finding; test-only and `TYPE_CHECKING` imports and local modules are ignored.
- The rule catalog version is `2026.12.3`. `summary.failed_modules` is documented and
  tested as the count of completed modules with at least one `FAILED` check, not an engine
  error count.
- ADR-0024 was amended; the CLI labels rule guidance as `Recommendation:` while the report
  field remains `recommendation`.

### Verification evidence

Local Linux host, 2026-12-06:

```text
.venv/bin/python -m pytest -q
606 passed, 1 skipped in 6.38s
# skip: tests/integration/test_skill_bootstrap.py:555 (pwsh is required)

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6784 statements, 574 missed, 92%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
194 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)
```

- `tests/integration/test_release_packaging.py` and `test_skill_bootstrap.py`: 27 passed,
  1 skipped (`pwsh` absent).
- Schema tests: 4 passed.
- The generated bundle contains 121 files and 1,098,314 bytes; its `SKILL.md` is
  byte-identical to the repository file, and no `__pycache__`/`.pyc` files are present.
- The real published GitHub URL was exercised from a temporary `HOME`: the Bash bootstrap
  fetched the pinned revision, the runner printed `doctor 1.0.0`, and a source-only audit
  wrote schema-valid JSON with `readiness=REVIEW_REQUIRED`, `completeness=PARTIAL`, and
  `policy=PASS` under `--allow-incomplete --fail-on critical`.
- Graphify was refreshed (2332 nodes, 6770 edges, 183 communities) and follow-up queries
  found the bootstrap tests, installer user-data detection, and dependency rules.

### Known limitations

- PowerShell was checked statically only; `pwsh` is absent on this Linux host, so the
  Windows bootstrap test is skipped locally and remains CI evidence.
- The engine fixes are committed in the pinned public revision `d39dd98`. The offline
  bundle, manifest, verifier, sanitizer, and provisioning-hardening changes are committed
  locally and remain to be pushed. The verification bundle was built from the committed tree
  and records `source_tree: "clean"`; the engine files match the pin.
- The marketplace still has to accept the bundle on a real upload.

## Offline bundle and provisioning hardening (2026-12-07)

The multi-file bundle became the preferred restricted/offline delivery path; the standalone
`SKILL.md` remains a network-dependent fallback.

### What changed

- `scripts/build_agensi_bundle.py` now generates `engine-manifest.json`
  (`manifest_version` `1`) with the product, engine version, full Git revision,
  `source_tree` (`clean`/`modified`), required files, and a SHA-256 hash and byte size for
  every other bundle file. It parses the pin from both bootstraps, verifies that the pin is
  a commit in the repository, records it as `engine_revision`, marks `source_tree` modified
  when bundled engine files differ from the pin or the tree is dirty, and self-verifies the
  manifest. `--allow-dirty` permits a local verification bundle.
- Added `scripts/verify_engine.py`: the canonical manifest verifier. It checks the format,
  product, pinned revision, required files, every hash and size, the verifier hash, and
  rejects unlisted, symlinked, special, escaping, or non-regular entries.
- Added `schemas/engine-manifest.schema.json` with `$id`
  `urn:python-desktop-release-doctor:engine-manifest:1`.
- Added `scripts/sanitize_git_error.py`: the canonical fail-closed Git-error sanitizer. It
  masks URL credentials, redacts authorization values and token/password/secret assignments,
  removes known token shapes, replaces the home directory with `~`, strips control
  characters, and truncates the line. If it fails, the detail is empty and only the generic
  classification is reported.
- Rewrote the `SKILL.md` runtime/provisioning section: Bash 3.2+ requirement, `mktemp -d`
  staging and traps, random GUID PowerShell staging, bundle discovery from
  `AUDITOR_BUNDLE_DIR`, the auditor-home `bundle/` directory, and documented per-user
  Agensi/Claude/OpenCode/Codex skill roots; manifest verification; fail-closed sanitizer;
  the new pin; and exit codes `10`–`17` plus runner code `20`.
- The generated runner re-verifies the manifest, revision, hashes, verifier hash,
  interpreter, and launcher version before every audit. A failed check is
  `ENGINE_INVALID code=20`.
- Advanced the pin from the previous revision to
  `d39dd988efdc314234e1d329e03ffc9346fadc8a` across `SKILL.md`, the public docs, the
  status notes, the ADR, and the tests.
- Rewrote `tests/integration/test_skill_bootstrap.py` and updated
  `tests/integration/test_release_packaging.py` for manifest bundles, sanitizer/verifier
  identity, cross-surface pin consistency, tamper refusal, temporary-directory safety, a
  real offline bundle audit, and DNS failure.

### Verification evidence

Local Linux host, 2026-12-07:

```text
.venv/bin/python -m pytest -q
626 passed, 1 skipped in 9.11s
# skip: tests/integration/test_skill_bootstrap.py (pwsh is required)

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
TOTAL 6784 statements, 574 missed, 92%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
196 files already formatted

.venv/bin/mypy src
Success: no issues found in 69 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (69 source files; subprocess allowlist: parsing/authenticode.py)
```

- `tests/integration/test_skill_bootstrap.py` and `test_release_packaging.py`: 45 passed,
  1 skipped (`pwsh` absent).
- The bundle built from the committed tree: 125 files (about 1.19 MB uncompressed),
  `source_tree: "clean"`. The ZIP has 150 entries and is about 396 KB.
- The extracted ZIP passed `scripts/verify_engine.py` with
  `ENGINE_VERIFIER_SHA256=9fb7651485a201c82451872db391849e9aab5ffc77b38b66d03578da2f6c1d92`
  and the launcher printed `doctor 1.0.0`.
- The exact smoke-test invocation through the extracted bundle runner exited `0` with
  `completeness=COMPLETE`, `policy=PASS`, one MEDIUM `PROJ-009`, and a schema-valid JSON
  report plus `artifact-manifest.json`.
- The offline bundle acceptance audit for `healthy_resources` with `--target windows-x64
  --ci --fail-on high` produced a schema-valid report with `readiness=REVIEW_REQUIRED`,
  `completeness=PARTIAL`, `policy=FAIL`, and exit `1`.
- The DNS-failure run exited `13` with `class=DNS`, printed no credentials, and wrote no
  report, runner, or `engine.conf`. Tampered bundle and missing manifest exited `16`; an
  invalid cache exited `12` and was left untouched; a valid cache was reused with zero
  network calls; tampering after provisioning made the runner exit `20`; a forced sanitizer
  failure reported only the classification.
- The ZIP contains no internal session/status/phase/prompt docs, no `.github/`,
  `.obsidian/`, `.opencode/`, `graphify-out/`, `__pycache__`, or `.pyc` files, and no local
  absolute paths or private workspace URLs.

### Known limitations (offline bundle)

- PowerShell was not executed on this Linux host; it remains static-test and CI evidence.
- The bundle is an integrity record, not a signature; anyone who can rewrite the bundle can
  rewrite the manifest.
- The local verification bundle was built from the committed tree and is not a tagged
  release artifact. A release bundle must be built from a clean tree whose engine files
  match the pin.
- The marketplace still has to accept the bundle on a real upload.
