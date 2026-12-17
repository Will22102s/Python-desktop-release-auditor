# V1.1 Post-CI Remediation 3 — 2026-12-15

- **Trigger:** GitHub Actions run
  [`49286276576`](https://github.com/Will22102s/Python-desktop-release-auditor/actions/runs/49286276576)
  on commit `08928de88678423cd1cc6894f8c879758dfb51ef`
  (`docs: record commit f16d2d2 in status and handoff notes`).
- **Branch:** `fix/v1.1-post-review-remediation`.
- **State:** the harness change is committed as
  `98f9b9d00869eb85bce7a0adff15ff1311e675c7` on
  `fix/v1.1-post-review-remediation`. This note records the final pre-CI review; the notes
  update is committed in a follow-up docs commit. Nothing was pushed, merged, tagged,
  published, bundled, or re-pinned.
- **Verdict:** `FINAL PRE-CI REVIEW PASSED — COMMITTED AS 98f9b9d; WINDOWS CI PENDING`

## 1. Scope and trigger

Run `49286276576` passed the Ubuntu quality jobs, `security gates`, and
`clean-install package`, but failed all three Windows quality jobs at `Tests`
(Python 3.11, 3.12, and 3.13). The job logs return HTTP 403 without authentication, and the
check-run annotations expose only `Process completed with exit code 1`; the exact failure
list could not be retrieved. The corrections below therefore rest on the confirmed failure
messages supplied with the task plus source-level inspection of the test harness.

This phase is scoped to:

1. creating the temporary Bash bootstrap script where Git Bash can actually open it;
2. resolving the recorded sentinel directory without handing a Git Bash path to Windows
   `Path()`;
3. making the missing-ACL-backend test independent of the host's real Windows backend;
4. normalizing the local-clone remote URL before comparing it in the clone test;
5. adding regression coverage and recording local verification and the outstanding Windows
   evidence.

It does **not** change production code, `SKILL.md`, the provisioning contract, cache
validation, the SignTool trust policy, the report schema, rule IDs, package version, exit
codes, or the CI matrix.

## 2. Baseline and branch state

| Item | Value |
|---|---|
| HEAD | `98f9b9d00869eb85bce7a0adff15ff1311e675c7` |
| Branch | `fix/v1.1-post-review-remediation` |
| Local commits ahead of `origin/main` | `ab153cf`, `048d487`, `f16d2d2`, `08928de`, `98f9b9d` |
| Report schema | `1.0` |
| Package / CLI | `1.0.0` |
| Rule catalog | `2026.12.5` |
| Skill pin | `d39dd988efdc314234e1d329e03ffc9346fadc8a` (unchanged) |
| `v1.0.0` tag | `1a14dc0b79d9d94b705acbb2d9e8b7f836383777` (untouched) |

The three pre-existing `.obsidian/*` newline modifications were present before this phase and
were not edited. They were excluded from the commit.

## 3. Diagnosis and corrections

All code changes are test-only in two files.

### 3.1 Issue A — the Bash script could not be found

`_run_bootstrap()` created the temporary `.sh` file with
`tempfile.mkstemp(prefix="auditor-bootstrap-", suffix=".sh")` without a `dir`. On Windows
that follows `TMP`/`TEMP`. When the tests run under Git Bash those variables can hold POSIX
paths such as `/tmp`; Windows resolves that root-relative to the current drive, while Bash
resolves it to the MSYS mount. The native file and the path handed to Bash could therefore
name different locations, and Bash failed to open the script.

**Fix.** Added `_write_bootstrap_script(script, home)`:

- creates the file with `tempfile.mkstemp(..., dir=home)` inside the already-native `home`
  directory;
- closes the descriptor, resolves the native path with `Path(name).resolve()`, and writes
  UTF-8 bytes so Windows text-mode translation cannot introduce CRLF;
- removes the created file if resolution or writing fails, so an exception cannot leave a
  stray script behind;
- `_run_bootstrap()` passes `_to_bash_path(str(script_path))` to Bash and unlinks the same
  native path in `finally`.

**Regression coverage.** `test_bootstrap_script_is_readable_from_bash` creates a script with
the helper, asserts it lives directly under the resolved `home` directory, asserts the exact
LF bytes, executes it through the discovered Bash with the converted path, and asserts the
output. It would fail if the helper ever returned to a default temp directory that Bash
cannot see.

### 3.2 Issue B — a Git Bash path was passed to Windows `Path()`

`test_bootstrap_does_not_delete_a_preexisting_temporary_directory` had the wrapper write the
full `"$sentinel"` value (`/c/...`) to a record file, then did
`Path(record.read_text().strip())`. On Windows, `Path("/c/...")` is root-relative to the
current drive, not the native directory the wrapper created, so the test failed even though
the sentinel survived.

**Fix.** The wrapper now records only the final path component
(`"${sentinel##*/}"`). Added `_recorded_sentinel_path(repos, recorded)`:

- strips the record and requires a non-empty name;
- rejects `.` and `..`;
- rejects any value containing `/` or `\`;
- rejects a Windows drive-relative prefix such as `C:foo`, which would otherwise replace
  the drive when joined;
- joins the validated name to the known native `repos` directory.

The test still asserts that the collision path was not deleted: the reconstructed directory
is a directory, its `important.txt` contents are intact, and it is the only entry left in
`repos`. The collision assertion was not weakened.

**Regression coverage.** `test_recorded_sentinel_path_is_reconstructed_inside_repos` checks
normal reconstruction and rejects a Git Bash path, `..`, and a drive-relative name. The
modified sentinel test is the end-to-end regression on Windows.

### 3.3 Issue C — the ACL-backend test depended on the host

`find_trusted_signtool(..., acl_backend=None)` means “use `default_backend()`”. On Linux
`default_backend()` is `None`, so the test passed. On Windows it returns the real ctypes
backend; the synthetic Program Files tree under `tmp_path` can pass the native volume/ACL
checks, so a tool can be found and the `is None` assertion fails.

**Fix.** `test_find_trusted_signtool_requires_an_acl_backend` now takes `monkeypatch` and
sets `release_doctor.parsing.authenticode.default_backend` to `lambda: None`. Production
backend selection is unchanged; the test now exercises the missing-backend path on every
platform.

**Why 3.12/3.13 but not 3.11?** Not established. The GitHub logs are unavailable (HTTP 403)
and the annotations contain only the step exit code, so the per-test failure list and
messages could not be read. The test is host-dependent on every Windows version; the
reported split is consistent with environment/ACL differences in the runner temp tree, but
it was not reproduced or proven. The only explicit version-sensitive branch found in the
inspected path is `os.path.isjunction`, which exists only on Python 3.12+, so
`path_reparse_reason` takes a different inspection branch there; that branch is not proven to
change this result. The monkeypatch removes the dependence rather than guessing at a version
cause.

### 3.4 Issue 5 — local-clone remote URL spelling

`test_bootstrap_clones_the_pinned_revision` passes a native temporary path as the remote URL
and previously compared `git remote get-url origin` to `_to_bash_path(str(remote))` (the
`/c/...` spelling). Git stores a local clone URL as the string it received, so the comparison
depended on which spelling Git preserved. The bootstrap's own origin check compares against
the same native string, so the bootstrap could succeed while the test assertion failed.

**Fix.** Added `_from_bash_path(value)`, which uses `cygpath -w` on Windows to return one
canonical native form (and is a no-op on POSIX). The clone test now compares
`_from_bash_path(origin)` with `_from_bash_path(str(remote))`. Both sides still describe the
same remote; the assertion is not weakened. The test passes independently on Linux. Windows
normalization was not observed directly; the correction is based on Git's local-clone storage
behavior and the bootstrap's existing origin check.

## 4. Files changed (commit `98f9b9d`; docs follow-up)

Tests:

- `tests/integration/test_skill_bootstrap.py` — `_write_bootstrap_script`,
  `_from_bash_path`, `_recorded_sentinel_path`, the `_run_bootstrap` script path, the clone
  origin assertion, the sentinel wrapper/record, and two regression tests.
- `tests/unit/parsing/test_authenticode.py` — `monkeypatch` fixture and
  `authenticode.default_backend` override in
  `test_find_trusted_signtool_requires_an_acl_backend`.

Documentation:

- `docs/phases/V1_1_POST_CI_REMEDIATION_3.md` (this record).
- `docs/phases/README.md`, `docs/Home.md`, `docs/status/CURRENT_STATUS.md`,
  `docs/status/NEXT_STEPS.md`, `docs/SESSION_STATE.md`, `docs/SESSION_MEMORY.md`,
  `docs/agent-context.md`, `AGENTS.md` — status, links, and handoff.

Not changed: `src/`, `SKILL.md`, `scripts/verify_engine.py`,
`scripts/sanitize_git_error.py`, `engine-manifest.json`, `schemas/report.schema.json`, rule
metadata, policy defaults, exit codes, the CI matrix, and the engine pin.

## 5. Regression matrix

| # | Behavior | Test |
|---|---|---|
| 1 | The bootstrap script is created in `home` and Bash can execute it | `test_bootstrap_script_is_readable_from_bash` |
| 2 | The sentinel is reconstructed below `repos` without reinterpreting a Bash path | `test_recorded_sentinel_path_is_reconstructed_inside_repos` |
| 3 | A pre-existing collision directory is not deleted and its contents survive | `test_bootstrap_does_not_delete_a_preexisting_temporary_directory` |
| 4 | A missing ACL backend yields no trusted tool on every host | `test_find_trusted_signtool_requires_an_acl_backend` |
| 5 | The cloned checkout's origin matches the remote in canonical native form | `test_bootstrap_clones_the_pinned_revision` |

No test was deleted, skipped, weakened, or converted to a skip.

## 6. Local verification (Linux only)

```text
.venv/bin/python -m pytest -q
813 passed, 44 skipped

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

git diff --check
clean
```

Focused evidence:

- `tests/integration/test_skill_bootstrap.py` → `54 passed, 5 skipped` (`pwsh` absent; was
  `52 passed, 5 skipped`).
- `tests/integration/test_skill_bootstrap.py::test_bootstrap_clones_the_pinned_revision` →
  `1 passed` independently.
- `tests/unit/parsing/test_authenticode.py` → `44 passed`.
- `tests/unit/platform/test_windows_trust.py` + `tests/unit/parsing/test_authenticode.py` →
  `108 passed`.

The 44 skips are the 39 Windows-native tests and 5 PowerShell bootstrap tests. They are skips
with explicit reasons, not passes. Linux is not Windows evidence.

Security invariants unchanged:

- `PUBLISHER_IDENTITY_VERIFIED` is `False`;
- `SIGNTOOL` capability is unavailable and `SigntoolVerifier.from_host()` cannot return an
  executable verifier;
- no SignTool process runs, and no interim mode or environment bypass exists;
- the planted-executable regression test is retained;
- static-only inspection, the no-follow boundary, and the report contract are unchanged.

## 7. Outstanding Windows validation, Graphify, limitations, verdict

**Outstanding Windows validation.** A new GitHub Actions run is justified: the four
corrections target Windows-only harness behavior, and only a Windows host can prove them.
The run must execute all six quality matrix jobs (Ubuntu and Windows, Python 3.11/3.12/3.13)
with no skipped quality job and no weakened assertion. Until then:

- the Bash bootstrap script placement, the sentinel reconstruction, and the clone-origin
  normalization are locally exercised on Linux only;
- the ACL-backend test is now deterministic by construction, but its Windows execution is
  still pending;
- the exact failure list from run `49286276576` was never retrievable, so a new Windows
  failure with a different cause is possible and must be reported honestly;
- Increment 1 remains **partially validated**.

**Graphify.** `graphify update .` was run after the test changes and again after the docs
sync; both exited `0`. The test-only refresh produced **2883 nodes, 8666 edges, and 220
communities**; the post-docs refresh produced **2883 nodes, 8667 edges, and 212 communities**.
Follow-up queries resolved `_write_bootstrap_script`, `_from_bash_path`,
`_recorded_sentinel_path`, `test_bootstrap_script_is_readable_from_bash`, and
`test_bootstrap_does_not_delete_a_preexisting_temporary_directory`. The graph is a map, not
proof.

**Limitations.**

- The exact Windows failure list is unavailable because GitHub Actions logs return HTTP 403;
  only the confirmed failure text and source-level diagnosis are available.
- The 3.11-versus-3.12/3.13 split for the ACL-backend test is not explained; the test is
  host-dependent and is now independent of the real backend.
- The remote-URL normalization relies on `cygpath -w` (Git for Windows) and on Git storing a
  local clone URL as passed; a future Git change that rewrites local paths differently could
  require a further adjustment.
- Git Bash path conversion still depends on `cygpath`; a missing `cygpath` fails the test
  loudly instead of silently using a wrong path.

**Verdict:** `WINDOWS TEST-HARNESS CORRECTIONS COMPLETE — LOCAL TESTS PASS, WINDOWS CI PENDING`
