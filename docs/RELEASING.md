# Releasing

- **Status:** V1 release prepared (version `1.0.0`; blockers remediated; tag not yet created)
- **Related:** [CI.md](CI.md), [TEST_STRATEGY.md](TEST_STRATEGY.md),
  [SECURITY_MODEL.md](SECURITY_MODEL.md),
  [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md),
  [ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md),
  [ADR-0022](adr/ADR-0022-product-rebranding-and-stable-identifiers.md)

This page is the release checklist for Python Desktop Release Auditor and the Agensi
bundle. It records the version policy, the verification gates, the distribution contents,
and the exact commands. It does not claim a release tag that has not been created.

The public identity is **Python Desktop Release Auditor**. The distribution name
(`python-desktop-release-doctor`), CLI (`doctor`), import package (`release_doctor`),
configuration and report filenames, rule IDs, and report schema remain stable
compatibility identifiers (ADR-0022).

## Version policy

- The application version lives in `src/release_doctor/version.py` and is exposed by
  `doctor --version` and `python -m release_doctor --version`.
- Use `MAJOR.MINOR.PATCH`:
  - **MAJOR** for an incompatible CLI, report, or readiness-contract change.
  - **MINOR** for new rules, modules, report formats, or backward-compatible features.
  - **PATCH** for fixes that do not change the contract.
- The report schema version (`1.0`) and the rule catalog version are independent. A schema
  or catalog change follows [REPORT_SCHEMA.md](REPORT_SCHEMA.md#14-versioning-strategy) and
  [DIAGNOSTIC_RULES.md](DIAGNOSTIC_RULES.md), not the application version.
- The release tag is `v<version>` (for example `v1.0.0`) and must match
  `src/release_doctor/version.py`.
- The current V1 version is `1.0.0`. The release manager creates the tag; this page does
  not fabricate one from an uncommitted tree.

## Release tooling

Release tooling is declared in the `release` optional-dependency group. It is **not** a
runtime dependency; the installed package still has no third-party dependencies
(ADR-0011).

```bash
python -m pip install -e ".[release]"
```

| Tool | Purpose |
|---|---|
| `build` | Builds the sdist and wheel from `pyproject.toml` |
| `twine` | Validates the distribution metadata with `twine check` |

The `dev` group also includes `build` so the packaging tests can run in CI. `pytest`,
`pytest-cov`, `ruff`, `mypy`, and `jsonschema` remain development-only.

## Pre-release checklist

Run from the repository root. Record the actual output; do not copy expected values.

```bash
.venv/bin/python -m pytest
.venv/bin/python -m pytest --cov=release_doctor --cov-report=term
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy src
.venv/bin/doctor --version
.venv/bin/python scripts/check_security_invariants.py
```

Then verify:

- [ ] The full test suite passes on Linux and Windows, Python 3.11–3.13 (CI matrix).
- [ ] Coverage meets the targets in [TEST_STRATEGY.md §10](TEST_STRATEGY.md#10-quality-targets),
      or the deviation is documented.
- [ ] `ruff check`, `ruff format --check`, and `mypy src` pass.
- [ ] The security acceptance checklist in
      [SECURITY_MODEL.md §11](SECURITY_MODEL.md#11-security-acceptance-criteria) is
      complete.
- [ ] The performance pass is recorded in the internal Phase 8 record.
- [ ] `SKILL.md` examples match actual CLI behavior.
- [ ] The pinned full commit SHA in `SKILL.md` is the published revision, and the reference
      links use the same SHA.
- [ ] No unsupported claim appears in the README, skill, or docs.
- [ ] `CHANGELOG.md` has an entry for the version being released.
- [ ] The source distribution and wheel contain only the curated files described below.
- [ ] The sdist and bundle contain no local absolute paths or private workspace URLs.
- [ ] Internal session/status/phase/prompt/agent-workflow docs are absent from the sdist
      and bundle.
- [ ] The Agensi bundle builds and its launcher prints the same version.
- [ ] The bundled `SKILL.md` is byte-identical to the canonical repository `SKILL.md`.
- [ ] The bundle contains no `__pycache__` or `.pyc` files after verification.
- [ ] The release workflow quality gate (tests, security, lint, format, type check) passes.
- [ ] The wheel installs in a clean virtual environment and `doctor --version` works.
- [ ] GitHub Actions are pinned to reviewed commit SHAs.
- [ ] Licensing/distribution terms have owner approval if publishing to a marketplace.
- [ ] The version is bumped, the changelog is current, and the tag is created.

## Clean-install verification

```bash
python -m venv /tmp/release-doctor-clean
/tmp/release-doctor-clean/bin/python -m pip install --upgrade pip
/tmp/release-doctor-clean/bin/python -m pip install .
/tmp/release-doctor-clean/bin/doctor --version
/tmp/release-doctor-clean/bin/doctor audit tests/fixtures/projects/healthy_resources \
  --target windows-x64 --ci --output /tmp/clean-report \
  --allow-incomplete --fail-on critical
```

On Windows, use `.release-venv\Scripts\python.exe` and
`.release-venv\Scripts\doctor.exe`. The CI `package` job performs this check from a built
wheel; the release workflow repeats it on Windows and Linux.

## Build artifacts

```bash
python -m pip install -e ".[release]"
python -m build
python -m twine check dist/*
```

This produces
`dist/python_desktop_release_doctor-<version>-py3-none-any.whl` and
`dist/python_desktop_release_doctor-<version>.tar.gz`. The package has no runtime
third-party dependencies.

### Source distribution contents

The sdist is a curated subset of the working tree (ADR-0020). `pyproject.toml` declares
an explicit allowlist:

```text
src/  tests/  schemas/  scripts/  public product docs/
SKILL.md  README.md  CHANGELOG.md  LICENSE  pyproject.toml
```

The public docs are the product and engineering documents linked from `SKILL.md` and
`README.md`: architecture, CI, CLI, decisions/ADRs, diagnostic rules, limitations, phase
roadmap, product spec, project overview, releasing, report schema, security model, test
strategy, troubleshooting, the report example, and the Phase 8 security review.

The sdist excludes internal session notes (`docs/SESSION_STATE.md`,
`docs/SESSION_MEMORY.md`), status pages (`docs/status/`), phase completion records
(`docs/phases/`), prompt archives (`docs/prompts/`), agent workflow notes (`AGENTS.md`,
`docs/agent-context.md`, `docs/DEVELOPMENT_WORKFLOW.md`), the vault home page
(`docs/Home.md`), local vault and AI tooling (`.obsidian/`, `.opencode/`, `opencode.json`,
`.graphifyignore`), GitHub workflows (`.github/`), generated output (`graphify-out/`,
`build/`, `dist/`, `release-doctor-output/`), and caches. Hatchling also adds `PKG-INFO`
and the repository `.gitignore` to the sdist. The wheel contains only the `release_doctor`
package and its metadata.

Verify the contents before publishing:

```bash
tar -tzf dist/*.tar.gz | grep -E '/(\.obsidian|\.opencode|\.github|AGENTS\.md|agent-context\.md|Home\.md|DEVELOPMENT_WORKFLOW\.md|SESSION_|status/|phases/|prompts/)' && echo "UNEXPECTED" || echo "sdist clean"
unzip -l dist/*.whl
```

The packaging tests in `tests/integration/test_release_packaging.py` enforce the same
boundary when the `build` frontend is installed.

## Agensi bundle layout

The marketplace bundle is a **curated subset** of the repository root, not the whole
working tree. Build it with the release script rather than copying files by hand:

```bash
python scripts/build_agensi_bundle.py --output dist/agensi-bundle --force
```

The result is `dist/agensi-bundle/python-desktop-release-auditor/` with this exact shape:

```text
python-desktop-release-auditor/
├── SKILL.md                 # orchestration contract for the agent
├── README.md
├── CHANGELOG.md
├── LICENSE                  # MIT License
├── pyproject.toml
├── src/
│   └── release_doctor/      # the typed package; the only diagnostic implementation
├── scripts/
│   ├── doctor.py            # bundled launcher (adds src/ to sys.path)
│   ├── build_agensi_bundle.py
│   ├── check_security_invariants.py
│   └── benchmark_large_project.py
├── schemas/
└── docs/                    # public product docs only
```

The bundle intentionally excludes `tests/`, `AGENTS.md`, internal session/status/phase/
prompt notes, `.github/`, `.obsidian/`, `.opencode/`, `opencode.json`, `.graphifyignore`,
`graphify-out/`, caches, and generated output. The source distribution is the place to
obtain the test suite.

Verify the bundle before upload:

```bash
PYTHONDONTWRITEBYTECODE=1 python dist/agensi-bundle/python-desktop-release-auditor/scripts/doctor.py --version
find dist/agensi-bundle -type d -name __pycache__ -o -type f -name '*.pyc'
```

The `find` command must print nothing. Bytecode caches are never part of the final bundle;
`PYTHONDONTWRITEBYTECODE=1` prevents the verification run from creating them.

The skill always runs the repository launcher; it never requires `doctor` on `PATH` and
never installs the package. The skill must not include a second rule implementation. Do not
upload a wheel as the skill bundle: the marketplace needs `SKILL.md` at the bundle root.

### Standalone `SKILL.md` upload

Agensi can upload a single `SKILL.md`. In that case the skill provisions the engine itself:

- It requires Python 3.11+ and Git for the first run. POSIX prefers `python3`; Windows
  prefers `py -3`.
- It reuses a verified checkout at
  `${XDG_CACHE_HOME:-$HOME/.cache}/python-desktop-release-auditor/repos/<full-sha>` on
  Linux/macOS or `%LOCALAPPDATA%\python-desktop-release-auditor\repos\<full-sha>` on
  Windows. A valid checkout works offline.
- It otherwise fetches the pinned full commit SHA (never `main`) from the fixed
  `Will22102s/Python-desktop-release-auditor` URL into a temporary sibling directory,
  verifies `HEAD`, `origin`, `scripts/doctor.py`, `src/release_doctor/cli/app.py`, and
  `pyproject.toml`, and moves it into place only after validation.
- It refuses to overwrite or repair a cache directory it does not recognize, and it never
  updates a pinned checkout automatically.
- It writes a verified `run-doctor` (POSIX) or `run-doctor.ps1` (Windows) runner and runs
  every command through it.

First use needs network access; later runs reuse the checkout. No global install and no
`pip install .` is performed (ADR-0024). If a prerequisite fails, the skill reports the
exact failure classification and no audit runs.

### Skill engine pin

The current pin is:

```text
7cf6ba9aef14ad9c9bc501dec894324b9638a9cf
```

This is the revision the standalone bootstrap fetches and the revision used by the
reference links in `SKILL.md`. It is a full commit SHA, not a branch or a tag. The
`v1.0.0` annotated tag points at commit
`1a14dc0b79d9d94b705acbb2d9e8b7f836383777`; it is **not** the current pin.

After publishing a new engine revision, update the pin deliberately:

1. Confirm the new commit is on the public `main`, CI passed, and the release was reviewed.
2. Replace the SHA in `SKILL.md` (both Bash and PowerShell blocks and the reference links).
3. Run the bootstrap tests, including the offline-reuse and bundle-identity tests.
4. Rebuild the Agensi bundle. The builder verifies that the bundled `SKILL.md` is
   byte-identical to the canonical file.
5. Verify the bundle launcher and the absence of bytecode caches.
6. Record the new SHA in `docs/RELEASING.md`, `docs/status/CURRENT_STATUS.md`, and the
   release notes.

Never edit only the generated bundle. The repository `SKILL.md` is canonical; a bundle that
differs fails the builder and the packaging tests.

## Release workflow

The repository includes `.github/workflows/ci.yml` and `.github/workflows/release.yml`.

- **CI** runs on push to `main`, pull requests, and manual dispatch. It runs the quality
  matrix (Linux + Windows, Python 3.11–3.13), the security gates, and a clean-install
  package job.
- **Release** runs on a `v*` tag or manual dispatch. A quality job runs the complete test
  suite, security tests, static security invariants, linting, format checking, and type
  checking before the distributions are built. It builds and checks the distributions and
  verifies the wheel on Linux and Windows. Publication requires the quality, build, and
  verify jobs to pass and is gated on a `v*` tag, so a manual dispatch from a branch builds
  and verifies without publishing a branch-named release.

### Supply-chain pinning

Every third-party action is pinned to a full 40-character commit SHA with a reviewed
version comment, for example:

```yaml
- uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
  with:
    persist-credentials: false
```

Update a pin deliberately: review the upstream release, replace the SHA and the comment,
and rerun CI. Do not use a floating major tag in a release workflow. The
`test_every_github_action_is_pinned_to_a_commit_sha` test fails when a pin or comment is
missing.

Python build tools (`build`, `twine`) are resolved from PyPI with minimum bounds declared
in the `release` extra; they are not hash-pinned. The same extra is used locally and in CI.
A future hardening step can add a constraints file with hashes, but that is not part of the
V1 release.

## Exact V1 release procedure

The release manager performs these steps on a clean, reviewed `main` checkout. Nothing in
this sequence is automated by the working tree; the commands are the procedure.

1. **Confirm the version and changelog.** `src/release_doctor/version.py` contains
   `1.0.0`; `CHANGELOG.md` has a `## [1.0.0]` entry; `doctor --version` prints
   `doctor 1.0.0`.
2. **Run the pre-release checklist** above and record the actual output.
3. **Build and validate the distributions:**

   ```bash
   python -m pip install -e ".[release]"
   python -m build
   python -m twine check dist/*
   ```

4. **Verify the sdist and wheel** with the content checks in this document and the
   clean-install procedure. The packaging tests must pass.
5. **Build and verify the Agensi bundle:**

   ```bash
   python scripts/build_agensi_bundle.py --output dist/agensi-bundle --force
   PYTHONDONTWRITEBYTECODE=1 python dist/agensi-bundle/python-desktop-release-auditor/scripts/doctor.py --version
   find dist/agensi-bundle -type d -name __pycache__ -o -type f -name '*.pyc'
   ```

   The `find` command must print nothing before upload.

6. **Commit the release preparation** with the version, changelog, documentation, and
   packaging changes. Do not tag an uncommitted tree.
7. **Create and push an annotated tag:**

   ```bash
   git tag -a v1.0.0 -m "Python Desktop Release Auditor 1.0.0"
   git push origin main
   git push origin v1.0.0
   ```

8. **Watch the release workflow.** The quality gate runs the full tests, security tests,
   static security invariants, lint, format, and type checking. It then rebuilds the sdist
   and wheel, runs `twine check`, verifies a clean wheel install on Linux and Windows, and
   publishes the GitHub release with the distributions attached.
9. **Verify the published release:** download the attached artifacts, confirm the version,
   and review the generated release notes. Add a link to `CHANGELOG.md` in the release
   description if the marketplace or repository convention requires one.
10. **Upload the Agensi bundle** from `dist/agensi-bundle/` if the marketplace mirror is
    being updated. Upload the bundle root, not the wheel.

A manual dispatch of `release.yml` from a branch builds and verifies without publishing;
only a `v*` tag publishes.

## Licensing and distribution

- The project is licensed under the **MIT License**; the root [`LICENSE`](../LICENSE) file
  is the authoritative text (ADR-0023).
- `pyproject.toml` declares `license = { text = "MIT" }` and the MIT classifier; the
  `LICENSE` file is included in the sdist allowlist and the wheel metadata.
- Keep the README license section, the `LICENSE` file, and the package metadata consistent
  in the same change. Pricing and marketplace publication remain separate owner decisions.
- The optional Graphify development tooling under `.opencode/` is generated by the external
  `graphifyy` package, which is Apache-2.0 with a NOTICE file. It is kept local and
  gitignored; it is not redistributed in the sdist or Agensi bundle.
- Test fixtures under `tests/fixtures/` are synthetic. The `secret_leak` fixture contains
  clearly labeled fake credential shapes and must never be replaced with real values.

## Rollback

- A release is a tag plus artifacts. To roll back, delete or mark the release and point
  users at the previous tag.
- Do not rewrite a published report schema or rule ID in a patch release. Add a new rule or
  a schema minor version instead.
- If a security regression is found, publish a patch and update
  [SECURITY_MODEL.md](SECURITY_MODEL.md) with the new limitation.

## What not to claim

- Do not claim clean-machine validation, runtime compatibility, malware safety, or
  SmartScreen trust.
- Do not claim Windows signature verification on a non-Windows host.
- Do not claim that `--allow-incomplete` makes an incomplete audit complete.
- Do not claim that the skill performs checks independently of the CLI.
- Do not claim marketplace approval, pricing, or distribution terms that the owner has not
  explicitly approved.

## Related

- [CI.md](CI.md) — automation and exit codes.
- [CLI.md](CLI.md) — command reference.
- [LIMITATIONS.md](LIMITATIONS.md) — what the tool cannot prove.
- [ADR-0019](adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md) — bundle and
  orchestration decision.
- [ADR-0020](adr/ADR-0020-distribution-packaging-and-release-supply-chain.md) — sdist,
  bundle, and supply-chain decision.
