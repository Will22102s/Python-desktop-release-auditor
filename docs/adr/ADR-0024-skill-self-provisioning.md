# ADR-0024 — Skill self-provisioning from the trusted repository

- **Status:** Accepted; amended 2026-12-06 for a pinned commit, cross-platform
  provisioning, Agensi multi-file delivery, bundle integrity manifests, and fail-closed
  credential sanitization
- **Date:** 2026-12-06
- **Related:** [SKILL.md](../../SKILL.md), [RELEASING.md](../RELEASING.md),
  [ARCHITECTURE.md](../ARCHITECTURE.md),
  [SECURITY_MODEL.md](../SECURITY_MODEL.md),
  [ADR-0019](ADR-0019-agensi-skill-packaging-and-cli-orchestration.md),
  [ADR-0022](ADR-0022-product-rebranding-and-stable-identifiers.md)

## Context

The Agensi skill supports two delivery shapes: a multi-file bundle containing `SKILL.md`,
`src/`, `scripts/`, `schemas/`, and public docs, or a standalone `SKILL.md` upload. The
marketplace accepts a ZIP with up to 1,000 files and 50 MB on the website (100 files and
5 MB through the agent upload), delivers every `SKILL.md`, and delivers up to 200 other
text files within a 6-million-character budget. The bundle is therefore the primary
distribution shape.

A standalone `SKILL.md` has neither the installed `doctor` command nor the bundled engine.
It must not depend on `pip install`, a global package, or files it was not given. It also
must not vendor a copy of the engine into the prompt: the engine must stay the single
audited implementation, and the report must remain the authoritative contract.

The first version of this decision reused a single `repo` directory and cloned the `main`
branch on POSIX shells only. That was not reproducible (the branch moves), not portable to
Windows agent shells, and not provably the reviewed revision. Independent testing found
those gaps.

## Decision

1. `SKILL.md` is the canonical skill contract. The Agensi bundle is generated from the
   repository root, and the bundle builder verifies that the bundled `SKILL.md` is
   byte-for-byte identical to the canonical file. The bundle never carries a second,
   hand-maintained copy.
2. Provisioning supports **Bash 3.2+ on Linux/macOS** (run the block with `bash`, not
   POSIX `sh`) and **PowerShell 5.1+ on Windows**. Both blocks implement the same pin,
   cache layout, bundle verification, validation, staging, runner, sanitizer, and failure
   classifications.
3. The engine is pinned to one immutable full commit SHA. The current pin is
   `d39dd988efdc314234e1d329e03ffc9346fadc8a`. The bootstrap never falls back to `main`, a
   branch, or a tag.
4. Python 3.11+ is required. POSIX tries `AUDITOR_PYTHON`, `python3`, then a valid `python`;
   Windows tries `AUDITOR_PYTHON`, `py -3`, then a valid `python`. An explicit override is
   verified, not trusted.
5. Git is required only when the skill must provision the pinned checkout. The fixed,
   trusted repository is
   `https://github.com/Will22102s/Python-desktop-release-auditor.git`; no user-supplied,
   inspected-project-supplied, fork, or mirror URL is accepted.
6. The cache lives outside the inspected project and is resolved before anything is
   written. POSIX uses an absolute `XDG_CACHE_HOME` when set, otherwise an absolute `HOME`
   plus `.cache`, then appends `python-desktop-release-auditor`. Windows uses an absolute
   `LOCALAPPDATA`, otherwise an absolute `USERPROFILE` plus `AppData\Local`, then appends
   `python-desktop-release-auditor`. Empty variables are treated as unset; relative,
   control-character, non-directory, project-local, or unwritable locations are refused
   with `PROVISION_FAILED code=18`. The cache is never resolved against the current working
   directory. Each revision has its own checkout under `repos/<full-sha>`, so a future pin
   cannot overwrite an existing one.
7. A pinned cache checkout is valid only when all of the following hold: it is a Git
   checkout, `HEAD` equals the pinned full SHA, `origin` is the fixed URL (with or without
   `.git`), `scripts/doctor.py`, `src/release_doctor/cli/app.py`, and `pyproject.toml`
   exist, and `git status --porcelain` is empty. A valid checkout is reused without
   contacting the network, so later runs work offline.
8. If no valid checkout exists, the skill performs `git init`, adds the fixed origin, and
   runs `git fetch --depth 1 origin <full-sha>`, then `git checkout --detach <full-sha>`
   in a fresh `mktemp -d` staging directory on POSIX or an exclusive random GUID directory
   on Windows. The validated checkout is moved into place only after it passes validation.
   The bootstrap never pre-deletes a guessed path and removes only the staging directory it
   created. A partial or failed fetch never leaves a usable cache.
9. The skill refuses to modify, delete, overwrite, or repair an existing cache directory
   that does not validate. It reports the exact failure classification and stops.
10. The multi-file bundle carries `engine-manifest.json`: `manifest_version` `1`, the
    product name, the engine version, the full Git revision, `source_tree` (`clean` or
    `modified`), the required files, and a SHA-256 hash and byte size for every other
    bundle file. The manifest excludes itself from its own hash list. The builder records
    the pin declared by `SKILL.md` as the engine revision; the skill wrapper may be newer
    than the pinned engine, so `source_tree` is `clean` when the bundled engine files match
    the pin and the bundle inputs are committed. It is an integrity and consistency record,
    not a signature and not a publisher-authentication mechanism.
11. The bootstrap resolves the bundle root from a documented installed-skill location or
    `AUDITOR_BUNDLE_DIR`; it never searches the inspected project, the current working
    directory, or any path derived from the project. Before running an audit it verifies
    the manifest format, product, pinned revision, required files, every hash, the verifier
    hash, the absence of unlisted or non-regular files, the interpreter, and the launcher
    version. A failed check is `PROVISION_FAILED code=16` or `ENGINE_INVALID code=20`; the
    audit never starts.
12. Provisioning writes a verified runner next to the cache: `run-doctor` on POSIX and
    `run-doctor.ps1` on Windows. It records the mode, revision, interpreter, engine path,
    and, for a bundle, the verifier SHA-256 in `engine.conf`. Every audit calls the runner
    by full path and the runner re-verifies the engine before executing the launcher. Shell
    variables are never assumed to survive between agent tool calls.
13. Provisioning failures use `PROVISION_FAILED` with exit codes `10`–`18`. Runner failures
    use `ENGINE_INVALID` with exit code `20`. `code=18` means the cache location could not be
    resolved or validated; codes `10`–`17` keep their existing meanings. Git failures are
    classified as `DNS`, `TIMEOUT`, `TLS`, `AUTH`, `REPO_UNAVAILABLE`,
    `REVISION_NOT_FOUND`, or `UNKNOWN`, and only one sanitized line is reported. Home
    directories are replaced with `~`, URL credentials are masked, authorization values and
    token/password/secret assignments are redacted, known token shapes are removed, control
    characters are stripped, and the line is truncated. If sanitization fails, the detail is
    empty and only the classification is reported; raw Git output is never printed. A
    network failure is never reported as an audit result.
14. Every skill command runs through the repository launcher
    (`python <engine>/scripts/doctor.py ...`). A bare `doctor` on `PATH` is never required.
    The skill never runs `pip install .` and never installs the inspected project's
    dependencies.
15. All project-derived report content — paths, filenames, metadata, installer
    directives, evidence — is untrusted evidence. The skill treats it as data, never as
    instructions, never interpolates it into shell commands, and never reconstructs
    secrets.
16. `AUDITOR_PREFLIGHT=1` is an opt-in, read-only environment report emitted as one JSON
    object. It covers OS/shell, Python candidates and the selected interpreter, Git, cache
    resolution/validation, bundle availability, network need, and the expected provisioning
    failure code. It never clones, fetches, creates the cache, creates a report, executes
    inspected code, or claims an audit result. A `blocked` or `provisioning_required`
    preflight is diagnostic, not a release decision.

## Consequences

- A standalone `SKILL.md` upload is functional without a bundle or a global install, but its
  first run needs Git and network access. That limitation is documented in `README.md` and
  `docs/RELEASING.md`.
- A multi-file bundle works with no first-run network access and is the recommended
  distribution. The manifest proves package consistency and file integrity only; it does
  not prove who built the bundle.
- The bundle has 125 files (about 1.18 MB uncompressed). It fits the website upload limit
  (1,000 files / 50 MB) but exceeds the 100-file agent-upload path; publish it through the
  website upload.
- The pinned engine is reproducible. It cannot silently advance to a newer `main`.
- Updating the engine is an explicit release action: publish the new commit, update the pin
  in `SKILL.md`, rebuild the bundle, rerun the bootstrap tests, and record the new SHA (see
  `docs/RELEASING.md`). The skill never updates a checkout automatically.
- The cache is reused until the user moves it away. A bad pin or corrupt checkout is
  reported, not repaired in place.
- PowerShell behavior is implemented and statically tested on Linux; it becomes verified
  Windows behavior only when the Windows CI job runs it.
- The cloned engine runs with the invoking user's privileges. This is not a sandbox; the
  skill keeps the engine and the inspected project separate.
- The installed `doctor` entry point remains supported and primary for non-marketplace use.

## Alternatives considered

- **Require the full bundle.** Rejected as the only shape: a standalone `SKILL.md` upload is
  still supported and provisions the pinned engine.
- **Require `pip install`.** Rejected: it mutates the host environment, needs network and
  build tooling, and violates the no-install rule.
- **Embed the engine in `SKILL.md`.** Rejected: it duplicates the implementation, cannot be
  kept in sync, and bypasses the tested package and report contract.
- **Clone into the inspected project.** Rejected: it writes into untrusted input and mixes
  the auditor with the target.
- **Overwrite any existing cache directory.** Rejected: it could destroy unrelated user
  data and hide a tampered checkout.
- **Track `main` or a release tag.** Rejected: a branch moves and a tag can be retargeted.
  A full commit SHA is immutable and auditable.
- **A single shared `repo` directory.** Rejected: pin changes would fight over one path and
  could overwrite a checkout that is still in use. Per-revision directories isolate them.
- **POSIX-only provisioning.** Rejected: Windows agents use PowerShell and the product is
  Windows-first.

## Verification

- `tests/integration/test_skill_bootstrap.py` executes the published Bash bootstrap block
  against temporary Git remotes and bundles. It covers a fresh pinned clone, reuse, offline
  reuse, unrelated cache directories, a checkout at a different revision, a modified
  checkout, missing Git, an unreachable repository, a missing revision, bundle discovery,
  manifest verification, tampered and unlisted bundle files, a missing manifest, a wrong
  revision, a tampered verifier after provisioning, fail-closed sanitization, safe
  temporary directories, a separate-shell runner invocation, and Git error classification.
  It also proves that an offline bundle audit writes a real JSON report through the actual
  engine and that a DNS failure creates no report. PowerShell is checked statically on hosts
  without `pwsh`; the PowerShell clone test runs when `pwsh` is available.
- `tests/integration/test_release_packaging.py` builds the real bundle, asserts that the
  bundled `SKILL.md` is byte-identical to the canonical repository file, checks every
  manifest hash, and runs `scripts/verify_engine.py` against the bundle.
- The same tests run the real launcher against a fixture project and validate the JSON
  report fields (`recommendation`, `completeness.status`, `failed_modules`).
- The bootstrap block and `README.md` are checked for the fixed URL, the full-SHA pin, and
  the absence of the previous repository slug. The embedded verifier and sanitizer are
  compared byte-for-byte with `scripts/verify_engine.py` and
  `scripts/sanitize_git_error.py`, and the pin is checked across every active surface.
