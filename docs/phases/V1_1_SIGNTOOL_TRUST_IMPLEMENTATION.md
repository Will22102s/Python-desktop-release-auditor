# V1.1 SignTool Trust Implementation

- **Date:** 2026-12-12
- **Decision:** [ADR-0027](../adr/ADR-0027-signtool-trust-model.md) — **Accepted 2026-12-12**
- **Branch:** `fix/v1.1-post-review-remediation`
- **Previous HEAD:** `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`
- **State:** all implementation changes are uncommitted; nothing was committed, tagged,
  pushed, published, or uploaded
- **Verdict:** **PARTIALLY IMPLEMENTED — Increment 1 complete, Increment 2 blocked or
  incomplete.**

This record describes the actual code, tests, and documentation in the working tree. It
does not declare V1.1 release-ready.

## 1. ADR-0027 acceptance and exact decision

The project owner accepted ADR-0027 on 2026-12-12. The accepted decision is a three-layer
trust model:

1. **OS-anchored root confinement with ACL validation.** SignTool discovery uses the
   OS-reported `FOLDERID_ProgramFiles` / `FOLDERID_ProgramFilesX86` anchors, never
   `ProgramFiles`, `ProgramFiles(x86)`, or `ProgramW6432`. The anchor and every component
   must be on a fixed NTFS volume, pass the DACL/owner/ACE checks, and contain no reparse
   point.
2. **Component-level reparse and containment validation.** Symlinks, junctions, mount
   points, app-execution aliases, and unknown reparse tags are rejected. Every component
   must be a direct child of the previous one inside the resolved OS-known root.
   `Path.resolve()` is containment/normalization only, never proof of trust.
3. **Non-circular Microsoft publisher identity.** Increment 2 must verify the tool with
   `WinVerifyTrust` and match a verified Microsoft publisher identity. `signtool` must never
   verify itself.

The owner **did not authorize** the interim directory-confinement execution mode. No
SignTool executable may be launched in the default, development, test, or release
configuration until both increments pass their acceptance criteria. Report schema `1.0`,
rule IDs, package/CLI version `1.0.0`, exit codes, and the static-only boundary are
unchanged. `host.capabilities.SIGNTOOL` remains a boolean; its meaning is now
"a publisher-verified tool is available", not merely "a binary was found". The wire shape is
unchanged.

## 2. Source revision and working-tree state

- Branch: `fix/v1.1-post-review-remediation`.
- Previous HEAD: `61dae3d7bf6414256945ec8b7fb879c7dd76ca9a`.
- The pre-existing V1.1 remediation changes in `src/`, `tests/`, and `docs/` were preserved.
- No reset, rebase, stash drop, or history change was performed.
- All new changes are uncommitted.

## 3. Increment 1 implementation

### 3.1 OS-known-folder discovery

New `src/release_doctor/platform/known_folders.py`:

- resolves `FOLDERID_ProgramFiles` and `FOLDERID_ProgramFilesX86` with
  `SHGetKnownFolderPath` via `ctypes`;
- returns `None` on non-Windows hosts or any API failure;
- queries both IDs so a 32-bit process on 64-bit Windows (where both can resolve to
  `Program Files (x86)`) is covered;
- does not read `ProgramFiles`, `ProgramFiles(x86)`, or `ProgramW6432`.

`find_trusted_signtool` now accepts an injected `known_folders` mapping for host-independent
tests. Production uses the OS API. Environment variables are not consulted anywhere in the
discovery path.

### 3.2 ACL and volume validation

New `src/release_doctor/platform/windows_trust.py`:

- a pure evaluator for `AceRecord`, `SecurityDescriptorRecord`, `VolumeRecord`, and
  `FileRecord`;
- a `WindowsSecurityBackend` using `ctypes` (`GetNamedSecurityInfoW`,
  `GetSecurityDescriptorControl`, `GetSecurityDescriptorDacl`, `GetAclInformation`,
  `GetAce`, `ConvertSidToStringSidW`, `LookupAccountNameW`, `GetVolumeInformationW`,
  `GetDriveTypeW`, `CreateFileW`, `GetFileInformationByHandle`);
- `inspect_acl_chain` validates the anchor, `Windows Kits`, SDK major, `bin`, version,
  architecture, and executable.

The evaluator fails closed on:

- a non-fixed volume or a filesystem without `FILE_PERSISTENT_ACLS`;
- a missing, NULL, or defaulted DACL;
- an untrusted owner (SYSTEM, Administrators, and TrustedInstaller are resolved by name);
- unsupported, callback, object-specific, or conditional ACEs;
- a dangerous allow ACE (`FILE_WRITE_DATA`, `FILE_APPEND_DATA`, `FILE_WRITE_EA`,
  `FILE_WRITE_ATTRIBUTES`, `DELETE`, `WRITE_DAC`, `WRITE_OWNER`, `GENERIC_WRITE`,
  `GENERIC_ALL`, and `FILE_DELETE_CHILD` on directories) for an untrusted principal,
  including `CREATOR OWNER`/`OWNER RIGHTS`;
- a dangerous inherit-only ACE on a directory;
- a file with more than one hard link;
- a reparse-point file attribute;
- any API failure or unresolved trusted SID.

The check is point-in-time and does not claim a formal proof.

### 3.3 Reparse-point and containment validation

`parsing/authenticode.py` now:

- classifies symlinks, junctions/mount points, app-execution aliases, and unknown reparse
  tags with `st_file_attributes` and `st_reparse_tag`; `is_junction` is used only when
  available (Python 3.12+), preserving 3.11 compatibility;
- rejects any reparse point at the anchor, `Windows Kits`, SDK major, `bin`, version,
  architecture, or executable;
- validates direct-child containment at every level and re-anchors the resolved root to the
  OS-known anchor;
- rejects non-numeric version directories and architecture directories outside
  `{x64, x86, arm64}`;
- revalidates the candidate before launch.

`Path.resolve()` is used only after the reparse checks for normalization and containment.

### 3.4 Process isolation

`SigntoolVerifier.verify` now:

- passes an explicit absolute `executable=`;
- keeps `shell=False` and the fixed `verify /pa /all <file>` argument list;
- builds a minimal environment (`SystemRoot`, `windir`, `TEMP`, `TMP` only; no `PATH`, no
  `SIGNTOOL_*`, no project variables);
- uses a neutral working directory (the ACL-verified SDK directory, not the project or
  artifact);
- sets `stdin=DEVNULL`, `close_fds=True`, and Windows `CREATE_UNICODE_ENVIRONMENT` /
  `CREATE_NO_WINDOW`;
- keeps the 15-second timeout and 1 MiB output cap.

These controls prevent the project from supplying the executable, redirecting it through
the environment, planting a DLL in the search path, or injecting arguments. They do not
protect against an administrator-level attacker, a compromised SDK/system directory, a
compromised trust store, or TOCTOU.

## 4. Increment 2 implementation or explicit blocker

**Increment 2 is blocked.** `PUBLISHER_IDENTITY_VERIFIED` is `False`. No `WinVerifyTrust`
call is wired into the execution path, and `SigntoolVerifier.from_host` returns `None` even
when Increment 1 discovers a confined candidate.

Reason: the accepted ADR requires the expected Microsoft publisher identity to be
established from reliable evidence before identity verification is implemented. That
evidence is not available in this environment:

- no genuine Windows SDK installation is available on the Linux host;
- no real `signtool.exe` can be inspected for signer subject, issuer, root, EKU, or
  thumbprint;
- no Windows certificate store or `WinVerifyTrust` execution is available.

The ADR explicitly forbids inventing a subject, thumbprint, root, or issuer, and forbids a
broad "any Microsoft-signed executable" rule without owner approval. Therefore Increment 2
remains blocked and SignTool remains unavailable.

## 5. Microsoft publisher identity evidence

None was obtained. The following remain **TBD** and must not be guessed:

- signer subject and organization;
- issuer and root CA;
- certificate thumbprint or public-key pin;
- EKU and validity expectations;
- certificate rotation procedure;
- matching rule (chain + exact subject, thumbprint allowlist, or publisher pin).

Required evidence (from a clean Windows host with a known SDK):

1. file SHA-256 of a genuine `signtool.exe`;
2. `Get-AuthenticodeSignature` output (research only);
3. `WinVerifyTrust` result;
4. signer subject, issuer, root, EKU, serial, thumbprint, validity, and timestamp;
5. the same facts across supported SDK versions and architectures;
6. a documented rotation/update procedure.

Until this evidence exists, the report must not describe SignTool as cryptographically
trusted.

## 6. Direct `WinVerifyTrust` versus SignTool comparison

The current invocation is `signtool verify /pa /all <file>`.

| Behavior | Current SignTool invocation | Direct `WinVerifyTrust` |
|---|---|---|
| Embedded signature | Yes | Yes (`WTD_CHOICE_FILE`) |
| Multiple signatures | Yes (`/all`) | Requires `WINTRUST_SIGNATURE_SETTINGS` (Windows 7+) to enumerate/verify secondary signatures; otherwise primary only |
| Catalog lookup | **No.** The invocation does not pass `/a`, `/ad`, `/as`, `/ag`, or `/c`; the SignTool docs say `verify` outputs embedded status unless a catalog option is specified. | Possible with `WTD_CHOICE_CATALOG` and `WINTRUST_CATALOG_INFO`; requires catalog lookup and is more complex |
| Authentication policy | `/pa` (Default Authentication Verification Policy) | `WINTRUST_ACTION_GENERIC_VERIFY_V2` |
| Revocation | Performed; may use the network; no documented cache-only switch | Explicit flags, including `WTD_CACHE_ONLY_URL_RETRIEVAL` and `WTD_REVOCATION_CHECK_NONE` |
| Offline | Not guaranteed | Supports cache-only retrieval; missing cached data fails closed |
| Error classification | English text markers; localized/unrecognized output → `UNVERIFIED` | `LONG` status codes; no localization, but requires a code mapping |
| Windows compatibility | Broad | XP+; multi-signature settings require Windows 7+ |

**Finding.** The task brief said the existing behavior includes catalog lookup; the actual
code does **not** perform catalog lookup. The current invocation verifies embedded
signatures and all embedded signatures (`/all`). A direct API implementation must preserve
that behavior; it would add catalog lookup only if the product decides to expand coverage.

**Recommendation.** Use `WinVerifyTrust` for Increment 2 host-tool identity (it is the
non-circular mechanism and supports offline flags). Retain SignTool for artifact
verification in V1.1 after both increments pass, with the documented network caveat. Do not
replace SignTool now: full parity would require multi-signature handling, signer/timestamp
fact extraction, and an error-code mapping, and removing coverage to eliminate a subprocess
is not justified.

## 7. Process-isolation behavior

Verified by host-independent tests:

- the executable argument is absolute and passed as `executable=`;
- `shell=False` and the fixed argument list are preserved;
- `PATH`, `SIGNTOOL_PAGE_HASHES`, and a project token are absent from the child environment;
- the working directory is the SDK directory, not the project;
- `stdin=DEVNULL`, `close_fds=True`, timeout, and output cap are set;
- the planted-executable test still produces no marker and leaves the signature checks
  `SKIPPED`/`CAPABILITY_UNAVAILABLE`.

## 8. Regression tests and exact results

New or rewritten tests:

- `tests/unit/parsing/test_authenticode.py`: environment redirection, OS-known-folder
  injection, ACL/volume/hard-link failures, NULL/defaulted DACL, unsupported ACE, symlink
  and redirected-root rejection, non-numeric version rejection, PE/architecture checks,
  containment, fixed arguments, minimal environment, neutral working directory, and the
  Increment 2 execution gate.
- `tests/unit/platform/test_windows_trust.py`: DACL/owner/ACE/volume/hard-link/reparse
  evaluator cases.
- `tests/unit/platform/test_capabilities.py`: `SIGNTOOL` is false for a confinement-only
  tool and while Increment 2 is blocked.
- `tests/unit/platform/test_known_folders.py`: non-Windows behavior, documented GUIDs, and
  WOW64 duplicate-name handling.

Results:

```text
.venv/bin/python -m pytest -q
770 passed, 34 skipped

PATH="/tmp/opencode/pwsh:$PATH" .venv/bin/python -m pytest -q
775 passed, 29 skipped

/tmp/opencode/venv311/bin/python -m pytest -q          # Python 3.11.18, pwsh on PATH
775 passed, 29 skipped

/tmp/opencode/venv312/bin/python -m pytest -q          # Python 3.12.16, pwsh on PATH
775 passed, 29 skipped

.venv/bin/python -m pytest --cov=release_doctor --cov-report=term -q
770 passed, 34 skipped; TOTAL 7547 statements, 801 missed, 89%

.venv/bin/ruff check .
All checks passed!

.venv/bin/ruff format --check .
212 files already formatted

.venv/bin/mypy src
Success: no issues found in 71 source files

.venv/bin/doctor --version
doctor 1.0.0

.venv/bin/python scripts/check_security_invariants.py
security invariants: OK (71 source files; subprocess allowlist: parsing/authenticode.py)

git diff --check
(no output)
```

The five default skips are the PowerShell execution tests (`pwsh` absent from the default
`PATH`); they pass when `/tmp/opencode/pwsh` is prepended.

No SignTool process is launched by the test suite. The process-boundary tests mock
`subprocess.run` and assert the fixed arguments, explicit executable, minimal environment,
and neutral working directory. The former synthetic-tool execution test was removed to honor
the ADR-0027 execution restriction; it can be restored only after Increment 2 passes.

Coverage dropped from 92% to 89% because the new `ctypes` Windows backend cannot execute on
Linux. The pure evaluator and discovery logic are covered; native API branches are not.

### 8.1 Knowledge-graph refresh

`graphify update .` exited 0 and rebuilt the local graph: **2736 nodes, 8111 edges, 198
communities**. A follow-up query resolved `evaluate_acl`, `WindowsSecurityBackend`,
`find_trusted_signtool`, `TrustedTool`, `SigntoolVerifier`, and the new ACL/reparse test
cases. The graph is a map, not proof; the source and tests remain authoritative.

## 9. Windows-native validation status

**Outstanding.** A 29-test native suite is prepared at
`tests/windows/test_increment1_native.py` and wired into `windows-latest`; it has not run on
Windows in this environment. See
[V1_1_WINDOWS_TRUST_VALIDATION.md](V1_1_WINDOWS_TRUST_VALIDATION.md). None of the following
was executed on Windows in this environment:

- genuine Windows SDK discovery;
- real ACL/DACL inspection and weak-ACL rejection;
- junction (`mklink /J`), directory symlink (`mklink /D`), and mount-point rejection;
- `WinVerifyTrust` identity verification and signer extraction;
- valid, invalid, unsigned, and tampered executable tests;
- 32-bit and 64-bit Python known-folder behavior;
- PowerShell 5.1 and PowerShell 7;
- network-disabled verification.

Linux mocks and injected descriptors do not establish native Windows security. The final
verdict reflects this.

## 10. CI implications

- Linux CI runs the full host-independent suite; the new tests pass.
- Windows CI should compile and pass the same suite, but it does not prove ACL, junction,
  or publisher-identity behavior. `SIGNTOOL` is false on every host until Increment 2 is
  complete, so signature checks remain `SKIPPED`/`CAPABILITY_UNAVAILABLE`.
- Coverage is 89% locally; there is no coverage gate in `pyproject.toml`.
- The V1.1 release remains blocked: Increment 2 is incomplete and native Windows validation
  is outstanding.

## 11. Remaining security limitations

- No Microsoft publisher identity verification; SignTool cannot execute.
- ACL validation is point-in-time; a concurrent change or administrator attacker is out of
  scope.
- `signtool verify` may perform network revocation retrieval; the CLI has no documented
  switch to prevent it.
- Direct `WinVerifyTrust` parity for artifact verification is not implemented; SignTool
  remains the artifact verifier only after both increments pass.
- Catalog-signed files are not detected as signed by `SEC-006`.
- Hard-link rejection is conservative and may reject a legitimate multi-link SDK file.
- Native Windows ACL, reparse, and identity behavior is unverified.

## 12. Exact files changed

Production:

- `src/release_doctor/platform/known_folders.py` (new)
- `src/release_doctor/platform/windows_trust.py` (new)
- `src/release_doctor/parsing/authenticode.py`
- `src/release_doctor/platform/capabilities.py`
- `src/release_doctor/modules/security/module.py` (skip detail only)

Tests:

- `tests/unit/parsing/test_authenticode.py`
- `tests/unit/platform/test_windows_trust.py` (new)
- `tests/unit/platform/test_capabilities.py` (new)
- `tests/unit/platform/test_known_folders.py` (new)

Documentation:

- `docs/adr/ADR-0027-signtool-trust-model.md` (accepted)
- `docs/adr/README.md`, `docs/DECISIONS.md`, `docs/Home.md`
- `README.md`
- `docs/SECURITY_MODEL.md`, `docs/ARCHITECTURE.md`, `docs/LIMITATIONS.md`,
  `docs/TROUBLESHOOTING.md`, `docs/DIAGNOSTIC_RULES.md`, `docs/TEST_STRATEGY.md`
- `docs/security/PHASE_8_SECURITY_REVIEW.md`
- `docs/phases/V1_1_POST_REVIEW_REMEDIATION.md`
- `docs/phases/README.md`
- `docs/phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md` (this record)
- `docs/status/CURRENT_STATUS.md`, `docs/status/NEXT_STEPS.md`
- `docs/SESSION_MEMORY.md`, `docs/SESSION_STATE.md`, `docs/agent-context.md`, `AGENTS.md`

No package version, report schema, rule ID, exit code, skill pin, or Agensi bundle changed.

## 13. Confirmation: SignTool cannot execute unless both increments pass

- `PUBLISHER_IDENTITY_VERIFIED` is `False`.
- `SigntoolVerifier.from_host` returns `None` while it is false.
- `platform.capabilities.detect_host` sets `SIGNTOOL` only when the flag is true and the
  tool's trust basis is `PUBLISHER_VERIFIED`.
- `modules/security/module.py` constructs a host verifier only when `SIGNTOOL` is true.
- No environment-variable bypass or interim advisory mode exists.
- The planted-executable tests still produce no marker.

Therefore SignTool cannot execute in the default, development, test, or release
configuration until both increments pass.

## 14. Confirmation: no commit, push, tag, publication, or bundle build

No commit, amend, push, pull, tag, publication, marketplace upload, or Agensi bundle build
occurred. The working tree remains uncommitted for owner review.

---

## Verdict

**PARTIALLY IMPLEMENTED — Increment 1 complete, Increment 2 blocked or incomplete.**
