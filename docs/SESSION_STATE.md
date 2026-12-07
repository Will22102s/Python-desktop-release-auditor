# Session State — Resume Here

> Durable Phase 8 handoff and session memory: [SESSION_MEMORY.md](SESSION_MEMORY.md).

- **Snapshot date:** 2026-12-07
- **Current phase:** Phase 8 complete; V1 feature-complete and release-prepared at `1.0.0`
- **Next phase:** none scheduled. Phase 7 (runtime smoke test) remains deferred to V1.1.
- **Release:** `v1.0.0` tag not created; the release manager follows [RELEASING.md](RELEASING.md).
- **Repository:** local checkout (absolute path intentionally omitted)
- **Branch:** `main`
- **Commit:** `d39dd98` (product rebranding and engine regression fixes); the offline bundle
  and provisioning-hardening changes are committed locally on `main` and not yet pushed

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
read-only. Runtime execution remains deferred to V1.1.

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
- The tag is not created; see [RELEASING.md](RELEASING.md) for the exact procedure.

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
- Per-revision cache:
  `${XDG_CACHE_HOME:-$HOME/.cache}/python-desktop-release-auditor/repos/<sha>` or
  `%LOCALAPPDATA%\python-desktop-release-auditor\repos\<sha>`. A verified checkout is
  reused offline; an unrelated or modified one is refused and left untouched.
- A verified runner (`run-doctor` / `run-doctor.ps1`) revalidates the engine and invokes
  `scripts/doctor.py`; `doctor` on `PATH` and `pip install .` are not used.
- Provisioning reports `ENGINE_READY` or `PROVISION_FAILED` (`10`–`17`); runner failures
  report `ENGINE_INVALID` (`20`). Git failures are classified and sanitized.
- The generated bundle copies `SKILL.md` byte-for-byte; the builder and packaging tests
  fail on drift. Agensi supports multi-file bundles, so the bundle needs no first-run
  network; a standalone skill does.
- `INST-002`/`INST-004` user-data detection and `DEP-006` production-declared development
  tools were fixed; `summary.failed_modules` semantics are now covered by a dedicated test.
- ADR-0024 amended. The engine fixes are in the pinned public revision `d39dd98`; the
  provisioning-hardening changes are committed locally on `main` and not yet pushed.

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
626 passed, 1 skipped (pwsh clone test; pwsh absent)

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

The final verification bundle contains 125 files (about 1.19 MB) and records
`source_tree: "clean"` because it was built from the committed tree; the bundled engine
files match the pin. The extracted ZIP passed `scripts/verify_engine.py`, the launcher printed
`doctor 1.0.0`, and the offline acceptance suite covered valid bundle, valid cache, DNS
failure, tampered file, missing manifest, invalid cache, runner tampering, separate-shell
invocation, and sanitizer failure. Full evidence is in
[CURRENT_STATUS.md](status/CURRENT_STATUS.md) and [phases/PHASE_08.md](phases/PHASE_08.md).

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
- 626 tests, 92% coverage, Ruff and Mypy clean; 1 PowerShell test skipped on Linux.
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

Next action: V1 is feature-complete. Do not implement runtime execution without an explicit
V1.1 go/no-go decision and a superseding ADR to ADR-0009. Otherwise, work the maintenance
list in [[status/NEXT_STEPS]] and keep [[SKILL]], [[CLI]], [[LIMITATIONS]], and
[[RELEASING]] synchronized.
