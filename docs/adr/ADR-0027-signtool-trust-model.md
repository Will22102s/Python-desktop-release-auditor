# ADR-0027 — SignTool Trust Model for Authenticode Verification

- **Status:** Accepted (2026-12-12)
- **Date:** 2026-12-12 (accepted after final design review)
- **Deciders:** Project owner
- **Related:** [ADR-0003](ADR-0003-static-inspection-by-default.md),
  [ADR-0007](ADR-0007-host-target-capability-model.md),
  [ADR-0009](ADR-0009-runtime-test-separation.md),
  [ADR-0011](ADR-0011-stdlib-first-dependency-policy.md),
  [ADR-0017](ADR-0017-security-and-installer-inspection-boundaries.md),
  [ADR-0025](ADR-0025-coverage-aware-artifact-inspection.md),
  [SECURITY_MODEL.md](../SECURITY_MODEL.md),
  [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md),
  [LIMITATIONS.md](../LIMITATIONS.md),
  [phases/V1_1_POST_REVIEW_REMEDIATION.md](../phases/V1_1_POST_REVIEW_REMEDIATION.md)

> **Decision authority.** Accepted by the project owner on 2026-12-12. Acceptance authorizes
> implementation of Increment 1 and Increment 2; it does not authorize a release, a schema
> change, a rule change, a version change, or an interim execution mode.
>
> **Accepted amendment (2026-12-13).** Native Windows CI showed that the strict
> inherit-only ACE rule rejects a stock `C:\Program Files` and `C:\System32` ACL
> (`CREATOR OWNER:(OI)(CI)(IO)(F)`). [Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md)
> is **Accepted** (Option B: inheritance-aware evaluation with child inspection). The
> inheritance rule in §7.2.3, the inherit-only condition in §7.2.4, and acceptance test 13
> are amended accordingly; every other objective and fail-closed condition is unchanged.
>
> **Acceptance record.** The owner accepted ADR-0027 on 2026-12-12. **Interim SignTool
> execution is not permitted in V1.1.** No SignTool executable may be launched in the
> default, development, test, or release configuration until both Increment 1 and Increment 2
> have passed their acceptance criteria. The interim directory-confinement mode described in
> §7.5.3 is therefore **not authorized** and must not be implemented. The analysis is
> preserved for the record and for any future superseding decision.
>
> **Implementation status (2026-12-12).** Increment 1 (OS-known-folder anchoring,
> fixed-volume/NTFS and ACL validation, reparse rejection, containment, and process
> isolation) is implemented and locally verified. A dedicated native Windows suite is
> prepared but has not run on a Windows host, so Increment 1 is **partially validated**.
> Increment 2 (Microsoft publisher identity) is blocked because the expected identity has
> not been established from reliable evidence. SignTool remains unavailable. See
> [phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md](../phases/V1_1_SIGNTOOL_TRUST_IMPLEMENTATION.md)
> and
> [phases/V1_1_WINDOWS_TRUST_VALIDATION.md](../phases/V1_1_WINDOWS_TRUST_VALIDATION.md).
>
> **Revision note.** This revision adds Windows ACL trust requirements, component-level
> reparse-point and containment rules, a non-circular publisher-identity design, an explicit
> two-increment release gate, offline/network analysis, child-process isolation, and
> diagnostic/evidence contracts.

---

## 1. Context and problem statement

The V1.1 post-review remediation (P1) found that the auditor resolved its Authenticode
verifier with `shutil.which("signtool")`. `shutil.which` searches `PATH`, including relative
entries and therefore the current working directory. A synthetic project containing a
`signtool` script was executed by the audit and wrote a marker file. The inspected project
could supply the process the auditor ran.

The remediation replaced that lookup with directory confinement: SignTool is discovered only
on a Windows host, only below a `Windows Kits` directory under an absolute `ProgramFiles*`
root, only as a real console PE whose machine type matches its architecture directory, and
re-resolved before each invocation. `platform/capabilities.py` derives `SIGNTOOL` from the
same discovery. The planted-tool reproduction no longer executes.

That change closed the demonstrated path, but the trust assumptions behind it have not been
recorded. The final design review identified six questions:

1. Are the discovery anchors trustworthy, or can an untrusted process environment redirect
   discovery?
2. Does being inside `Program Files` prove that the SDK directories and executable have a
   safe Windows ACL? Can an untrusted standard user replace or redirect them?
3. Do the no-symlink checks cover Windows reparse points (junctions, mount points), and does
   canonical-path containment establish trust? (It does not, by itself.)
4. Does directory name, filename, PE format, architecture, or version metadata establish that
   the candidate is genuinely Microsoft's SignTool? If not, what would?
5. Can the current SignTool invocation guarantee offline operation, and how do host-tool
   identity, artifact signature verification, chain validation, revocation, and network
   retrieval differ?
6. Can the inspected project influence the child process through the inherited environment,
   working directory, or DLL search order?

This ADR establishes the security and trust model for discovering and executing SignTool. It
is an architecture decision, not an implementation. It separates verified facts from
assumptions and recommendations.

### 1.1 Scope

In scope:

- the trust anchor for SignTool discovery, including ACL validation;
- path, reparse-point, containment, and volume validation;
- host-tool publisher identity verification;
- the child-process environment, working directory, and DLL search-order controls;
- the mapping from verifier outcomes to existing diagnostic states;
- the evidence a report must retain;
- the two-increment release gate;
- the tests and Windows-native validation required before the model is relied on.

Out of scope:

- changing the diagnostic rule catalog, report schema `1.0`, package version, CLI exit codes,
  or default policy;
- executing inspected project code, build scripts, installers, or artifacts (ADR-0003);
- runtime smoke testing (ADR-0009, deferred);
- supporting macOS or Linux Authenticode verification;
- catalog-signed file detection (`SEC-006` remains embedded-table based);
- adding a third-party dependency (ADR-0011). All new Windows inspection uses `ctypes` and
  the standard library.

---

## 2. Security objectives

| # | Objective | Why it matters |
|---|---|---|
| O1 | Inspected project contents must never supply, replace, or influence the process the auditor executes. | This is the P1 guarantee and the core static-audit boundary. |
| O2 | An untrusted process environment must not be able to redirect host-tool discovery to a writable location. | Environment variables are inherited and parent-settable. |
| O3 | The resolved executable must be confined to a root whose **ACL** prevents untrusted standard users from modifying, deleting, renaming, or re-permissioning it. | Being inside `Program Files` is not proof of a safe ACL. |
| O4 | Windows reparse points must not escape the trusted root or redirect it to another location. | POSIX `is_symlink()` is not an equivalent Windows reparse test. |
| O5 | The executable must be positively verified as Microsoft-published, or the audit must not describe it as cryptographically trusted. | Confinement and publisher identity are different claims. |
| O6 | A missing, untrusted, or unverifiable verifier must produce a coverage gap, never a pass. | No false reassurance. |
| O7 | An unavailable verifier must never be reported as an invalid signature, and an unrecognized result must never be reported as valid. | The failure classes have different meanings. |
| O8 | The audit must remain deterministic and offline, with no uncontrolled network egress. | Product contract and reproducibility. |
| O9 | The report must let a consumer judge which verifier ran and on what trust basis. | Evidence, not a bare boolean. |
| O10 | Reports must not expose absolute host installation paths. | Existing schema and privacy contract. |

---

## 3. Evidence standard

This ADR separates three kinds of statement.

- **Verified** — confirmed against the implementation in the working tree or an authoritative
  source listed in §15.
- **Assumption** — believed true but not verified in this investigation; must be checked on a
  Windows host before the model is relied on.
- **Recommendation** — a proposed control that follows from the analysis but is not a
  verified fact.

The Graphify index used during this investigation was built at `61dae3d`, which predates the
uncommitted remediation. The remediation source was therefore read directly; the graph was
used only to locate capability, discovery, verification, and test relationships.

---

## 4. Threat model

### 4.1 Assets and adversary

Assets: the developer workstation and CI runner, the audit's process integrity, the accuracy
of `SEC-006`–`SEC-010`, and the credibility of the release-readiness verdict.

Relevant adversary capabilities:

- controls the inspected project's files, metadata, build scripts, and artifact contents;
- may control the environment in which the audit is launched (CI job definition, wrapper
  script, or a parent process);
- may have ordinary user rights on the host;
- may not normally write below `Program Files` (administrator rights required).

An administrator-level or kernel-level attacker is outside the model; no user-mode control
can defend against a compromised host.

### 4.2 A. Environment-variable manipulation

**Verified.** Windows environment variables are per-process. By default a child inherits the
parent's environment, and a parent can pass a different environment block to a child
([CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw),
[Environment Variables](https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables)).
Therefore `ProgramFiles`, `ProgramFiles(x86)`, and `ProgramW6432` are **not** independent
evidence of an installed Windows SDK. They are whatever the launching process supplied.

**Current behavior (verified).** `_program_files_bases()` reads those three variables,
requires each value to be absolute, rejects empty/control-character values, and then treats
the result as a trusted root. A caller that sets `ProgramFiles=C:\Temp\fake` and creates
`C:\Temp\fake\Windows Kits\10\bin\<version>\<arch>\signtool.exe` with a valid console PE
would be discovered. A UNC value such as `\\host\share` is also accepted because it is
absolute.

**Assessment.** This is the same class of defect as P1, one level up: the project or its CI
wrapper cannot place a file in the real `Program Files`, but it can change the environment
that names `Program Files`. Environment values alone are insufficient evidence of a trusted
SDK installation.

**Alternative anchors.** `SHGetKnownFolderPath` returns the OS-reported known-folder path
rather than an environment value
([SHGetKnownFolderPath](https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetknownfolderpath)).
The documented GUIDs are `FOLDERID_ProgramFiles`
`{905e63b6-c1bf-494e-b29c-65b732d3d21a}` and `FOLDERID_ProgramFilesX86`
`{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}`
([KNOWNFOLDERID](https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid)).
The known-folder API is WOW64-aware: a 32-bit process on 64-bit Windows sees
`FOLDERID_ProgramFiles` as `C:\Program Files (x86)`, and `FOLDERID_ProgramFilesX64` is not
supported for 32-bit applications. A 64-bit process sees both roots. This matters because
the SignTool documentation places the SDK at
`C:\Program Files (x86)\Windows Kits\10\bin\10.0.22621.0\x64\signtool.exe`
([SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)).

A registry-declared SDK root is a possible secondary anchor, but this investigation did not
find Microsoft documentation that makes the specific `Windows Kits\Installed Roots` keys a
stable contract. Registry discovery is therefore an **assumption-bearing option**, not a
verified recommendation (§6, Option 2).

### 4.3 B. Windows ACL and installation-root trust

**Verified.** A path being inside `Program Files` does not by itself prove that its ACL is
safe. The DACL is a property of each object, and it can be changed by an administrator, an
installer, a restore operation, or a misconfigured deployment. Microsoft documents that a
NULL DACL implicitly allows all access and that an application expecting a non-NULL DACL
must fail securely
([GetSecurityDescriptorDacl](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getsecuritydescriptordacl)).
A defaulted DACL, a non-NTFS volume, or a non-fixed volume can also invalidate the
confinement assumption.

The relevant rights for integrity are write-equivalent: `FILE_WRITE_DATA`,
`FILE_APPEND_DATA`, `FILE_WRITE_EA`, `FILE_WRITE_ATTRIBUTES`, `DELETE`, `WRITE_DAC`,
`WRITE_OWNER`, and the generic equivalents. For a directory, `FILE_DELETE_CHILD`,
`FILE_ADD_FILE`, and `FILE_ADD_SUBDIRECTORY` also matter
([File Access Rights Constants](https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants)).
`FILE_DELETE_CHILD` on a parent lets an untrusted principal delete or replace a child even
when the child's own DACL denies write.

Inherited ACEs must be considered. `GetNamedSecurityInfo` returns the DACL including
inherited ACEs; an ACE with `INHERIT_ONLY_ACE` does not control access to the object itself
but can control its children
([ACE_HEADER](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-ace_header),
[File Security and Access Rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights)).
A permissive parent ACL can therefore propagate write access into the SDK tree.

**Assessment.** The current implementation performs no ACL inspection. It relies entirely on
the assumption that anything under the environment-supplied `Program Files` root is
administrator-protected. That assumption is not verified, and it is false when the root is
attacker-chosen. ACL validation is required for O3.

### 4.4 C. Reparse points and path traversal

**Verified.** NTFS supports hard links, junctions, and symbolic links; junctions are
implemented through reparse points
([Hard Links and Junctions](https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions),
[Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points)).
A mounted folder is also a reparse point, identified by `IO_REPARSE_TAG_MOUNT_POINT`; a
symbolic link uses `IO_REPARSE_TAG_SYMLINK`
([Determining Whether a Directory Is a Mounted Folder](https://learn.microsoft.com/en-us/windows/win32/fileio/determining-whether-a-directory-is-a-volume-mount-point)).

**Verified (Python).** `os.path.realpath` resolves symbolic links **and junctions** on
Windows since Python 3.8; it also resolves 8.3 short names
([os.path.realpath](https://docs.python.org/3/library/os.path.html#os.path.realpath)).
`os.path.isjunction` and `Path.is_junction` were added in Python 3.12
([os.path.isjunction](https://docs.python.org/3/library/os.path.html#os.path.isjunction)),
so they are unavailable on the project's 3.11 baseline (verified locally: Python 3.11.18
lacks both; 3.12.16 and 3.13.15 have them). The Windows-only `stat.IO_REPARSE_TAG_SYMLINK`,
`stat.IO_REPARSE_TAG_MOUNT_POINT`, and `stat.IO_REPARSE_TAG_APPEXECLINK` constants, and the
`os.lstat().st_reparse_tag` member, are available since Python 3.8
([stat](https://docs.python.org/3/library/stat.html)). `st_file_attributes` and
`stat.FILE_ATTRIBUTE_REPARSE_POINT` are available on Windows since 3.5.

**Current behavior (verified).** The discovery chain checks `is_symlink()` on the `bin` root,
each version directory, each architecture directory, and the candidate file. It then calls
`resolve(strict=True)` and requires the resolved candidate to be inside the resolved `bin`
root. Because `realpath` follows junctions, a junction that points **outside** the resolved
root is rejected by the containment check. However:

- `is_symlink()` does **not** identify a junction or mount point on Python 3.11, so the
  explicit "not a link" gate is incomplete.
- The resolved `bin` root becomes the anchor. If a reparse point at or below
  `Program Files\Windows Kits\10\bin` redirects to another location, the containment check
  compares the candidate against the redirect target, not against the OS-known `Program
  Files` root. A redirect to another administrator-writable location would pass.
- `Path.resolve()` follows reparse points. It is a containment and normalization step, not
  a trust check. It cannot establish that a component is not a reparse point, and it cannot
  establish ACL safety or publisher identity.
- A hard link at `signtool.exe` cannot cross volumes and requires write access to the
  containing directory, so it is not an ordinary-user vector under a protected root. It is
  still a residual risk if the directory ACL is weak.

**Assessment.** The current no-symlink checks do not cover all Windows reparse points, and
the resolved root is not re-anchored to the OS-known installation root. POSIX symlink tests
in the suite do not prove the Windows junction and mount-point behavior. This requires
Windows-native tests with `mklink /J` and `mklink /D` (or equivalent reparse-point creation).

### 4.5 D. Executable replacement and TOCTOU

The interval is:

1. locate the candidate;
2. validate its path, ACL, reparse status, file type, architecture, and containment;
3. re-resolve it before invocation;
4. launch it with `subprocess.run`.

**Verified.** Step 3 narrows the window but does not close it. Between `resolve(strict=True)`
and `CreateProcessW`, a file or directory can be replaced. The launch uses a path, not a
validated handle. Windows `CreateProcessW` resolves the path again at launch time.

**Mitigation strength, in order:**

| Control | Effect | Limitation |
|---|---|---|
| ACL-protected root | A non-admin cannot replace the file, directory, or DACL. | Requires the root to be the real, OS-anchored `Program Files` and the ACL check to pass. |
| Identity verification before launch | Detects a replaced binary whose signature does not validate. | Does not stop a race after verification; does not cover DLLs the tool loads. |
| File-identity check (`VolumeSerialNumber`/`FileIndex`, size, mtime) immediately before launch | Detects many replacements. | Still racy; metadata can be preserved. |
| Explicit absolute application path | Avoids `CreateProcess` command-line parsing ambiguity. | Does not prevent replacement. |
| Handle-based launch | Would bind execution to a validated file object. | Not exposed by the Python standard library `subprocess`; would require native APIs and is out of scope. |
| Minimize the validation-to-launch interval | Reduces the race window. | Does not eliminate it. |

**Assessment.** Re-resolving a path does not eliminate TOCTOU. The correct claim is:
"the tool is confined to an ACL-verified, administrator-protected root and re-validated
immediately before use; a concurrent replacement by an administrator-level attacker is out
of scope." The residual race must be documented, not described as solved.

### 4.6 E. Microsoft SignTool publisher identity

Evaluate each candidate property:

| Property | Strength | Why |
|---|---|---|
| Located under a `Windows Kits` directory | Weak alone | The directory name is attacker-chosen if the root is attacker-chosen. |
| Filename `signtool.exe` | None | A name is not identity. |
| PE executable, console subsystem | Weak | Anyone can build a console PE. |
| Machine type matches the architecture directory | Weak | Trivial to satisfy. |
| Version/product metadata says Microsoft | Weak | Resource strings are attacker-controlled. |
| Authenticode signature + chain to a trusted root | Strongest available | Cryptographic, but covers the EXE only; depends on the host trust store. |
| Publisher identity matches Microsoft | Required for a "cryptographically trusted" claim | A valid signature by any trusted publisher is not Microsoft identity. |

**Assessment.** None of the cheap properties establishes that the candidate is Microsoft's
SignTool. Only a valid Authenticode chain to a trusted root **plus** a verified Microsoft
publisher identity does — and even that is insufficient on its own, because:

- Authenticode covers the executable file, not the DLLs it loads. The Windows DLL search
  order includes the application folder, the system folders, the current folder, and `PATH`;
  Microsoft warns that an attacker who controls a searched directory can plant a malicious
  DLL ([Dynamic-link library search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order)).
  A genuine, validly signed `signtool.exe` copied into a user-writable directory is therefore
  still unsafe to run from that directory.
- The chain is validated against the host certificate store. A compromised store or a
  compromised `wintrust.dll` invalidates the conclusion.
- Using `signtool` to verify `signtool` is circular and must not be the mechanism.

**Is host-tool signature verification necessary?** Not for objective O1: if the root is
OS-anchored, ACL-verified, and administrator-protected, the project cannot supply the tool.
It is **required for O5** and recommended as defense in depth against a tampered SDK
installation and as a way to detect a replaced binary. It must not replace root confinement.

**Is it feasible?** Yes, through the OS trust provider `WinVerifyTrust` (in `wintrust.dll`)
via `ctypes`, not through `signtool`. `WinVerifyTrust` returns zero only when the trust
provider accepts the subject; any other value is a failure
([WinVerifyTrust](https://learn.microsoft.com/en-us/windows/win32/api/wintrust/nf-wintrust-winverifytrust)).
`WINTRUST_DATA` exposes `WTD_UI_NONE`, `WTD_CHOICE_FILE`, `WTD_STATEACTION_VERIFY`/`CLOSE`,
and the network-suppression flags `WTD_CACHE_ONLY_URL_RETRIEVAL` and
`WTD_REVOCATION_CHECK_NONE`; Microsoft states that `WTD_CACHE_ONLY_URL_RETRIEVAL` prevents
revocation checks over the network
([WINTRUST_DATA](https://learn.microsoft.com/en-us/windows/win32/api/wintrust/ns-wintrust-wintrust_data)).

**Is it circular?** No, in the "tool verifies itself" sense: the verifier is the OS trust
provider, not the candidate. It is still not independent of the host trust store, and that
dependency must be stated.

**Open identity question.** This investigation did not verify the exact publisher subject,
issuer, root, or thumbprint that a genuine `signtool.exe` chains to. That must be established
on a Windows host before identity matching is specified (§7.4, §13, §14). No value is
asserted here.

### 4.7 F. Execution boundary

The model must keep these categories distinct:

| Category | May the audit execute it? | Basis |
|---|---|---|
| Independently trusted host utility (Microsoft SignTool from an OS-anchored, ACL-verified SDK root) | Yes, under this policy | Host tool, not project content. |
| Inspected application's code | Never | ADR-0003. |
| Project-provided build script or installer | Never | ADR-0003, ADR-0017. |
| Binary supplied through the project directory | Never | P1. |
| Binary supplied through a project-controlled environment value | Never | This ADR; currently possible via `ProgramFiles*`. |

The accepted model must preserve the guarantee that **inspected project contents cannot
supply the process executed by the auditor**, and extend it so that project-controlled
environment values cannot redirect discovery.

### 4.8 G. Child-process environment and DLL search order

**Verified.** A child process inherits the parent's environment unless a new environment
block is supplied, and a parent can set one
([CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)).
The Windows DLL search order for an unpackaged app includes the application folder, the
system folders, the Windows folder, the current folder, and `PATH`
([Dynamic-link library search order](https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order)).
The current `subprocess.run` call does not pass `env=` or `cwd=`, so the child inherits the
auditor's environment and working directory. A project-controlled `PATH` or DLL in the
working directory can influence the child even when the executable itself is trusted.

**Assessment.** The executable path is not the only input to the child. The environment,
working directory, and DLL search path are part of the trust boundary and must be
controlled.

### 4.9 H. Offline and network behavior

**Verified.** `WinVerifyTrust` and `signtool verify` perform certificate-chain validation and
can perform revocation checking. `WINTRUST_DATA` distinguishes:

- `fdwRevocationChecks`: `WTD_REVOKE_NONE` or `WTD_REVOKE_WHOLECHAIN`;
- `dwProvFlags`: `WTD_REVOCATION_CHECK_NONE`, `WTD_REVOCATION_CHECK_END_CERT`,
  `WTD_REVOCATION_CHECK_CHAIN`, and `WTD_CACHE_ONLY_URL_RETRIEVAL`;
- `dwUIChoice`: `WTD_UI_NONE`.

Microsoft states that to ensure `WinVerifyTrust` does not attempt network retrieval when
verifying code signatures, `WTD_CACHE_ONLY_URL_RETRIEVAL` must be set in `dwProvFlags`
([WINTRUST_DATA](https://learn.microsoft.com/en-us/windows/win32/api/wintrust/ns-wintrust-wintrust_data)).
`WTD_REVOKE_NONE` alone is not a guarantee of zero network retrieval.

**Current behavior (verified).** The audit invokes `signtool verify /pa /all <file>` with no
network-suppression option. The SignTool documentation states that `verify` determines
whether the signing certificate was revoked
([SignTool](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)); the CLI has
no documented switch to forbid network retrieval. The current invocation therefore **may**
initiate network retrieval. This must be verified on Windows; it cannot be claimed offline.

**Assessment.** The no-network statement in the security model applies to the auditor's own
code. It does not currently cover the external verifier. A genuinely offline mode requires
direct `WinVerifyTrust` integration with the cache-only flag, or a documented narrowing of
the claim.

### 4.10 I. Windows-specific behavior that cannot be proven on Linux

The following are Windows-host evidence, not Linux test results:

- known-folder resolution and WOW64 behavior for 32-bit vs 64-bit Python;
- ACL/DACL inspection and the effective rights of untrusted principals;
- junction and mount-point detection and canonical-path resolution;
- `st_file_attributes`/`st_reparse_tag` behavior on Python 3.11–3.13;
- `Program Files` ACL behavior for a standard user;
- `WinVerifyTrust` availability, signer extraction, and offline chain building;
- real `signtool.exe` discovery, invocation, localized output, and network behavior;
- child-process DLL search behavior with an inherited `cwd` and `PATH`;
- whether `signtool verify` performs network revocation retrieval;
- GitHub Actions `windows-latest` SDK availability.

---

## 5. Current implementation assessment

### 5.1 Claimed properties, verified against the working tree

| Claim | Status | Evidence |
|---|---|---|
| Discovery only on Windows | Verified | `find_trusted_signtool` returns `None` unless `host_os is HostOS.WINDOWS`. |
| Absolute `ProgramFiles*` SDK roots only | Verified | `_program_files_bases` + `_absolute_path`; shape `<base>\Windows Kits\{10,8.1}\bin\<version>\<arch>\signtool.exe`. |
| No `PATH` or current-directory discovery | Verified | No `shutil.which`; paths are constructed from the base. |
| No discovery inside the project or artifact | Verified | `excluded_roots` is resolved and rejected by `_is_within`. |
| Symlink executables rejected | Verified for symlinks | `is_symlink()` on the root, version, architecture, and candidate. |
| PE and architecture validation | Verified | `parse_pe`, `is_pe`, not a DLL, subsystem `3`, machine matches `x64`/`x86`/`arm64`. |
| Re-resolution before invocation | Verified | `_validated_executable()` runs on every `verify()`. |
| Capability uses the same discovery | Verified | `platform/capabilities.py` calls `find_trusted_signtool`. |
| Unrecognized output is `UNVERIFIED` | Verified | Only positive failure markers produce `INVALID`. |
| Fixed arguments, no shell, timeout, output cap | Verified | `verify /pa /all <file>`, `shell=False`, 15 s, 1 MiB. |

### 5.2 Gaps and residual risks

| ID | Gap | Severity | Notes |
|---|---|---|---|
| G1 | Environment-derived roots are trusted as absolute paths. | High | A parent process can redirect discovery to a writable or UNC root. Same class as P1. |
| G2 | No ACL/DACL inspection. | High | The code assumes `Program Files` is safe; it does not verify write access, owner, NULL DACL, or NTFS. |
| G3 | The resolved `bin` root, not the OS-known `Program Files`, is the containment anchor. | Medium | A reparse point at/below the root redirects the anchor. |
| G4 | `is_symlink()` is not a complete reparse test on Python 3.11. | Medium | Junctions/mount points are not explicitly rejected; `resolve()` mitigates escapes but is not trust. |
| G5 | The child inherits the full environment and the auditor's working directory. | Medium | `PATH`, `SIGNTOOL_*`, and the current folder can influence DLL loading; the SECURITY_MODEL requires a minimal environment and working directory, but the code does not set either. |
| G6 | The tool's own publisher identity is not verified. | High | Directory/filename/PE facts are not identity. |
| G7 | TOCTOU between re-resolution and launch. | Medium | Narrowed, not eliminated. |
| G8 | `signtool verify` may retrieve revocation data over the network. | Medium | The CLI offers no documented switch to prevent it; conflicts with the no-network statement. Must be verified. |
| G9 | Report records only `SIGNTOOL: true/false`. | Low | No trust basis, SDK version, ACL result, or tool digest. |
| G10 | Capability is computed without the audit's excluded roots. | Low | The module re-discovers with exclusions and skips if needed; consistent outcome, slightly redundant work. |
| G11 | Version directories accept any name. | Low | `_version_key` treats non-numeric parts as `-1`; a strict numeric version pattern is safer. |
| G12 | Hard-link count is not checked. | Low | A hardlink under a protected root requires admin; still a residual risk if the ACL is weak. |

G1, G2, and G6 are the material gaps. G3/G4 mean the Windows reparse guarantee is weaker than
the POSIX tests suggest. G5 is a second, independent channel by which project-controlled
state can affect the child process.

### 5.3 ACL assessment of the current code

The current code has no call to `GetNamedSecurityInfo`, `GetSecurityDescriptorDacl`,
`GetAclInformation`, `GetAce`, `AccessCheck`, `AuthzAccessCheck`, or any equivalent. It does
not inspect the volume type or filesystem. It does not check the owner or the DACL. The
only confinement is the path shape under an environment-supplied root. Therefore the code
cannot currently establish O3, and it must not claim that `Program Files` proves ACL safety.

### 5.4 Publisher-identity assessment of the current code

The current code validates the filename, PE format, subsystem, and machine type. It does not
call `WinVerifyTrust` on the tool, does not inspect the tool's certificate table, and does not
compare a signer identity. A candidate with a valid PE header and the right name is accepted.
Therefore the code cannot currently establish O5, and it must not describe the tool as
cryptographically trusted.

---

## 6. Architectural alternatives

### Option 1 — Validated SDK paths with stronger path, ACL, and identity checks

Keep the fixed SDK shape, but anchor roots to OS-known folders, validate the ACL and volume,
reject every reparse component, re-anchor containment to the OS-known root, minimize the
child environment and working directory, and verify the tool's signature.

- **Security:** Strong for O1–O4 when the anchor is OS-provided and the ACL is safe. Identity
  verification adds O5.
- **Limitations:** Rejects non-default SDK locations; does not defend against an
  administrator-level attacker or a compromised host.
- **Complexity:** Medium (`ctypes` for the known-folder, ACL, and trust APIs).
- **Windows compatibility:** High; the APIs exist since Vista/XP.
- **Testability:** High for path/ACL logic with injected providers; Windows-native for real
  ACLs and signatures.
- **Maintenance:** Low to medium; the SDK layout and ACL model are documented.
- **False positives/negatives:** Custom or weakly-ACLed installs become
  `CAPABILITY_UNAVAILABLE` (a coverage gap, not a false pass).
- **Offline:** Yes, with cache-only trust flags.

### Option 2 — Discover SDK installations through system registration or installation metadata

Use the Windows SDK registry keys, `vswhere`, or the Visual Studio Setup Configuration API.

- **Security:** Potentially similar, if every declared root is still ACL- and path-validated.
  HKLM writes require administrator rights.
- **Limitations:** This investigation did not verify the SDK registry keys against Microsoft
  documentation. `vswhere` is itself a binary that must be located and trusted (it is under
  `Program Files (x86)\Microsoft Visual Studio\Installer`), which introduces a second
  tool-trust problem. The Setup Configuration API is a COM interface and only finds
  Visual Studio-installed SDKs, not standalone SDK installs.
- **Complexity:** Medium to high.
- **Windows compatibility:** Medium; registry views (WOW64), COM activation, and standalone
  installs vary.
- **Testability:** Medium; requires Windows registry fixtures.
- **Maintenance:** Higher; depends on undocumented or versioned installation metadata.
- **False positives/negatives:** Finds more legitimate installs, but also widens the surface
  that must be validated.
- **Offline:** Yes (local metadata).

### Option 3 — Require Microsoft Authenticode identity before allowing execution

Verify the candidate with `WinVerifyTrust`, require a valid chain, extract the signer, and
match a verified Microsoft publisher identity before the first invocation.

- **Security:** Detects a tampered or replaced binary; establishes O5. Does not protect
  against a genuine signed copy in a writable directory (DLL planting) or a compromised trust
  store.
- **Limitations:** `ctypes` structure definitions; offline chain/revocation behavior;
  publisher-identity matching is a policy choice, not a cryptographic constant.
- **Complexity:** Medium to high.
- **Windows compatibility:** High; `WinVerifyTrust` exists since Windows XP.
- **Testability:** Medium; real signatures need a Windows host and a test certificate.
- **Maintenance:** Medium; must track the publisher identity and revocation policy.
- **False positives/negatives:** Offline revocation failure can make a genuine tool
  unavailable (coverage gap). A compromised store can produce a false accept.
- **Offline:** Yes if `WTD_CACHE_ONLY_URL_RETRIEVAL` is set; revocation assurance is reduced.

### Option 4 — Disable external SignTool unless a strict trust policy is met

Execute only when every control passes; otherwise skip.

- **Security:** Strongest availability-safe posture: no execution on any doubt.
- **Limitations:** More `SKIPPED` results; users may need to install the SDK.
- **Complexity:** Low (the controls are the policy).
- **Windows compatibility:** High.
- **Testability:** High.
- **Maintenance:** Low.
- **False positives/negatives:** No false pass; more false negatives (unavailable coverage).
- **Offline:** Yes.

### Option 5 — Treat Authenticode as unavailable when trusted discovery cannot be established

This is a fallback semantic, not a discovery model: map every untrusted/unknown case to
`SKIPPED`/`CAPABILITY_UNAVAILABLE` and never to `INVALID` or `PASSED`.

- **Security:** Prevents false reassurance and false accusations.
- **Limitations:** None by itself; it must be combined with a discovery model.
- **Complexity:** Low; mostly already implemented.
- **Windows compatibility:** High.
- **Testability:** High.
- **Maintenance:** Low.
- **False positives/negatives:** Correctly reports a coverage gap.
- **Offline:** Yes.

### Comparison summary

| Criterion | O1 stronger checks | O2 system registration | O3 identity required | O4 disable unless strict | O5 unavailable fallback |
|---|---|---|---|---|---|
| Closes env redirection | Yes | Yes, if validated | No (alone) | Yes | N/A |
| Validates ACL | Yes | Yes, if validated | No (alone) | Yes | N/A |
| Rejects reparse redirects | Yes | Yes | No (alone) | Yes | N/A |
| Detects tampered tool | Partial | Partial | Yes | Yes | N/A |
| Protects against DLL planting | Yes (ACL root) | Yes (ACL root) | No (alone) | Yes | N/A |
| Implementation complexity | Medium | Medium–high | Medium–high | Low | Low |
| Windows test burden | High | High | High | Medium | Low |
| Offline | Yes | Yes | Yes, with cache-only flags | Yes | Yes |
| Availability cost | Medium | Low | Medium | Higher | None |
| False-pass risk | Low | Low | Medium if used alone | Lowest | N/A |

**Recommendation.** Adopt **Option 1 as the mandatory base**, add **Option 3 as a
capability-gated identity check**, and use **Option 5 as the fallback semantic** (which is
Option 4's fail-closed posture). Do **not** adopt Option 2 in the first increment: it adds
complexity and an unverified metadata dependency without improving the core guarantee over an
OS-anchored, ACL-verified `Program Files` root. Revisit Option 2 only if supporting
non-default SDK locations becomes a product requirement, and only after the registry
contract is verified.

---

## 7. Proposed decision

**Adopt a three-layer trust model — OS-anchored root confinement with ACL validation,
component-level reparse and containment validation, and non-circular host-tool publisher
identity verification — and fail closed when any layer cannot be established.**

The decision is normative for any future implementation. It does not change code by itself.
Layer 1 and Layer 2 are Increment 1; Layer 3 is Increment 2 (§7.5).

### 7.1 Trust policy (the ten required answers)

1. **Operating systems.** SignTool may execute only when `host.os` is Windows. Linux, macOS,
   and unknown hosts never discover or run a same-named program, even if one exists.

2. **Acceptable SDK installation root.** A root is acceptable only when it is:
   - obtained from the OS known-folder API for `FOLDERID_ProgramFiles` or
     `FOLDERID_ProgramFilesX86`, **not** from `ProgramFiles`, `ProgramFiles(x86)`, or
     `ProgramW6432`;
   - on a local fixed volume (`GetDriveTypeW` == `DRIVE_FIXED`) whose filesystem reports
     `FILE_PERSISTENT_ACLS` (NTFS or equivalent);
   - an existing real directory with no reparse component;
   - ACL-safe under §7.2;
   - the documented SDK shape `Windows Kits\{10,8.1}\bin\<version>\<arch>\signtool.exe`.
   A registry-declared root may be accepted only in a later, separately accepted amendment,
   and only when its resolved path is inside an OS-known Program Files root and passes the
   same ACL, volume, and reparse checks.

3. **Path resolution and validation.** The candidate must be an absolute, canonical path; the
   resolved candidate and the resolved SDK `bin` root must both be inside the resolved
   OS-known Program Files root; every component must be a direct child of the previous one;
   the candidate must not be inside the inspected project or artifact root; the filename must
   be `signtool.exe` (case-insensitive). The version directory name must match a strict
   numeric pattern and the architecture directory must be one of `x64`, `x86`, `arm64`.

4. **Symlinks and reparse points.** Every component from the OS-known root to the candidate
   must be free of `FILE_ATTRIBUTE_REPARSE_POINT`. The implementation must explicitly reject
   symbolic links, directory junctions, volume mount points, and every other reparse tag.
   On Python 3.11, use `os.lstat().st_file_attributes` and `st_reparse_tag`; on 3.12+ also
   use `is_junction`. A reparse point is never followed for trust. `Path.resolve()` is a
   normalization and containment step, not a trust check. The check is repeated immediately
   before launch.

5. **Microsoft SignTool identity.** The candidate must be a regular console PE (subsystem 3,
   not a DLL) whose machine type matches its architecture directory, **and** its Authenticode
   signature must validate through `WinVerifyTrust` to a trusted root **and** its signer
   identity must match a verified Microsoft publisher identity. `signtool` is never used to
   verify itself. Directory name, filename, PE format, architecture, and version strings are
   necessary but not sufficient. If identity cannot be established, the tool is not described
   as cryptographically trusted.

6. **Untrusted executable.** If discovery, ACL, reparse, containment, or identity verification
   fails, the tool is not executed. `SEC-006`–`SEC-010` become
   `SKIPPED`/`CAPABILITY_UNAVAILABLE` with a specific reason. This is a coverage gap, never a
   pass and never an invalid-signature conclusion.

7. **Missing, malformed, or unrecognized output.** Only documented positive success markers
   produce `VALID`; only documented positive failure markers produce `INVALID`/`EXPIRED`;
   everything else is `UNVERIFIED`, which leaves `SEC-007`/`SEC-008`
   `SKIPPED`/`CAPABILITY_UNAVAILABLE`. A launch failure or timeout is an execution failure
   (`ERROR` + `SYS-003`), not an invalid signature.

8. **Project environment influence.** No. Environment variables are never trust anchors for
   discovery. The child process receives a minimal environment allowlist, not the inherited
   `PATH` or `SIGNTOOL_*` variables, and a neutral working directory that is neither the
   project nor the artifact. Discovery never consults `PATH`, the current directory, or a
   project-derived path.

9. **Required report evidence.** Record the trust basis (`DIRECTORY_CONFINEMENT_ONLY` or
   `PUBLISHER_VERIFIED`), the anchor class, volume type, ACL result, reparse result, SDK
   version and architecture directory, the tool file's SHA-256, the `WinVerifyTrust` outcome,
   and the resulting capability state in check details and module notes. Do not record
   absolute host paths in the report (REPORT_SCHEMA: absolute host paths must not appear in
   reports). A machine-readable tool-identity object would be a schema change and requires a
   separate owner decision.

10. **Mandatory tests.** The regression suite in §12 and the Windows-native validation in §13
    are required before the model is described as implemented. Linux-only green tests are not
    Windows evidence.

### 7.2 Windows ACL trust requirements

#### 7.2.1 What must be established

The auditor must establish, for the OS-known anchor and every component down to the
executable, that:

1. **No untrusted standard user can write, append, delete, rename, or replace** the object.
2. **No untrusted principal can change the DACL or owner** (`WRITE_DAC`, `WRITE_OWNER`).
3. **No untrusted principal has `FILE_DELETE_CHILD` on a parent directory**, which would
   allow deleting or replacing the child.
4. **The DACL is present and not NULL.** A NULL DACL implicitly allows all access; a missing
   DACL is equally unsafe.
5. **The DACL is not defaulted.** `SE_DACL_DEFAULTED` means the DACL came from a default
   mechanism, not an explicit installer policy.
6. **The owner is a trusted principal** (SYSTEM, Administrators, or TrustedInstaller). An
   owner can change permissions even without an explicit `WRITE_DAC` ACE.
7. **The volume enforces ACLs** (`FILE_PERSISTENT_ACLS`) and is a local fixed volume
   (`DRIVE_FIXED`). FAT/exFAT, removable media, and network shares cannot satisfy O3.
8. **Inherited ACEs are considered.** The DACL returned by `GetNamedSecurityInfo` includes
   inherited ACEs. `INHERIT_ONLY_ACE` entries do not control the object itself but can control
   its children; evaluate them on the child where they become effective
   ([Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md)).
9. **The executable is not a hard link to an unprotected file.** A link count greater than
   one is a residual risk; fail closed unless the other link can be proven protected.

#### 7.2.2 Security-descriptor inspection approaches

| Approach | Assessment |
|---|---|
| `icacls` / PowerShell `Get-Acl` | Rejected. Starts another process, adds parsing and localization risk, and is not a minimal subprocess. |
| `GetNamedSecurityInfoW` + `GetSecurityDescriptorDacl` + `GetAclInformation` + `GetAce` | **Recommended primary.** Read-only, deterministic, standard-library `ctypes`, and gives direct access to the owner, DACL, ACE type, flags, mask, and SID. Microsoft notes the function does not handle concurrent security-descriptor changes; a failure is fail-closed. |
| `GetFileSecurityW` | Equivalent alternative for a single object; same DACL/owner inspection. |
| `GetEffectiveRightsFromAcl` | **Not sufficient alone.** Microsoft documents that it ignores implicit owner rights, privileges, logon-session groups, and resource-manager policy, and it fails on inherited deny ACEs. It may be used only as a cross-check. |
| `AccessCheck` | Requires an impersonation token for the principal. Constructing a representative untrusted-user token is not practical in the standard library; using the auditor's token is not representative. Not recommended as primary. |
| `AuthzAccessCheck` + `AuthzInitializeContextFromSid` | Useful as a cross-check for specific SIDs. `AUTHZ_SKIP_TOKEN_GROUPS` limits the context to one SID; without it, the call may require S4U/AD and can fail with `ACCESS_DENIED`. Fail closed if the context cannot be created. `AuthzInitializeContextFromToken` is preferred when a real token exists. |
| Direct ACE enumeration with a conservative allowlist | **Recommended primary.** Simple, deterministic, and fail-closed. It may over-reject a safe ACL; that is acceptable. |
| `win32security` (pywin32) | Rejected: third-party runtime dependency (ADR-0011). |
| Python `os.stat` | No ACL surface. Not usable for this check. |

**Normative combination.** Use `GetNamedSecurityInfoW` (or `GetFileSecurityW`) plus direct
ACE enumeration as the primary gate. Optionally cross-check representative SIDs with
`AuthzAccessCheck`. If the two disagree, fail closed.

#### 7.2.3 Normative ACL checks

For each object (anchor, `Windows Kits`, SDK major directory, `bin`, version, architecture,
executable):

- **Volume:** `GetVolumeInformationW` reports `FILE_PERSISTENT_ACLS`; `GetDriveTypeW` reports
  `DRIVE_FIXED`. Reject UNC, mapped, removable, CD-ROM, RAM disk, and unknown volumes.
- **Owner:** resolve the owner SID and require SYSTEM, Administrators, or TrustedInstaller.
  Resolve names with `LookupAccountNameW`; do not hardcode display names or SIDs beyond the
  documented well-known SIDs.
- **DACL presence:** `GetSecurityDescriptorDacl` must return `lpbDaclPresent == TRUE` and a
  non-NULL DACL. Reject a NULL or missing DACL.
- **Defaulted DACL:** reject `SE_DACL_DEFAULTED`.
- **Control flags:** read `SE_DACL_PRESENT`, `SE_DACL_PROTECTED`, and `SE_DACL_DEFAULTED` with
  `GetSecurityDescriptorControl`. `SE_DACL_PROTECTED` is not required, but its absence means
  the DACL is inheritance-sensitive; inspect the inherited ACEs and document the point-in-time
  limitation.
- **ACE types:** accept `ACCESS_ALLOWED_ACE_TYPE` and `ACCESS_DENIED_ACE_TYPE` for analysis.
  Reject or fail closed on callback ACEs, object ACEs, conditional ACEs, and unknown types,
  because their effective access cannot be determined without evaluating conditions.
- **Dangerous mask:** `FILE_WRITE_DATA`/`FILE_ADD_FILE`, `FILE_APPEND_DATA`/
  `FILE_ADD_SUBDIRECTORY`, `FILE_WRITE_EA`, `FILE_WRITE_ATTRIBUTES`, `DELETE`, `WRITE_DAC`,
  `WRITE_OWNER`, `GENERIC_WRITE`, `GENERIC_ALL`, and for directories `FILE_DELETE_CHILD`.
- **Trusted trustees:** SYSTEM, Administrators, TrustedInstaller, and the specific service
  SIDs required by the installation. Any other allow ACE that grants a dangerous mask to a
  principal that an untrusted standard user could be a member of (Everyone, Users,
  Authenticated Users, INTERACTIVE, ANONYMOUS LOGON, RESTRICTED, and similar broad groups)
  is a failure. Treat `CREATOR OWNER` and `OWNER RIGHTS` as untrusted for dangerous masks:
  they are placeholders that can grant rights to whoever creates or owns a child object, and
  they are never added to the trusted set
  ([Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md)).
- **Inheritance (amended by [Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md)):**
  evaluate each object against its own effective DACL. An `INHERIT_ONLY_ACE` does not control
  access to the object that stores it; it is evaluated where it becomes effective, on the
  child. For a directory, reject an allow ACE that grants an untrusted principal
  `FILE_ADD_FILE`, `FILE_ADD_SUBDIRECTORY`, `FILE_DELETE_CHILD`, `DELETE`, `WRITE_DAC`,
  `WRITE_OWNER`, or another write-equivalent right. Every existing child on the trusted path
  is inspected as its own object, and a child with an untrusted owner or dangerous effective
  ACE fails. A harmless inherit-only `CREATOR OWNER`/`OWNER RIGHTS` ACE with no untrusted
  child-creation rights does not reject the parent. There is no blanket `CREATOR OWNER`
  exemption.
- **Hard links:** `GetFileInformationByHandle` reports `nNumberOfLinks`; a value greater than
  one is a residual risk. Fail closed unless the implementation can prove the other links are
  protected.
- **File identity:** record `VolumeSerialNumber` and `FileIndex` for the executable; use them
  for the pre-launch re-check.

#### 7.2.4 Fail-closed conditions

The tool is untrusted if any of the following occurs:

- the volume is not fixed or does not enforce ACLs;
- `GetNamedSecurityInfo`/`GetFileSecurity` fails or returns an incomplete descriptor;
- the DACL is NULL, missing, or defaulted;
- the owner is not in the trusted set;
- any ACE type is unsupported, callback-based, object-specific, or conditional;
- any dangerous allow ACE is granted to an untrusted principal where that ACE is effective on
  the object;
- an existing child on the trusted path has an untrusted owner or a dangerous effective ACE
  ([Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md));
- inheritance or effective-access semantics cannot be determined;
- the executable has more than one hard link and the other links cannot be proven protected;
- any API call fails, returns an unexpected error, or the descriptor changes during
  inspection.

Over-rejection is acceptable. A false pass is not.

#### 7.2.5 Evidence and limitations

Record per-object results such as `acl=ok`, `owner=trusted`, `volume=ntfs-fixed`,
`acl=reject:untrusted-write`, and `acl=reject:null-dacl`. Do not record absolute paths,
account names, or SIDs that could identify the host user. Record a coarse trust basis and the
tool SHA-256.

The ACL check is a **point-in-time** check. A parent ACL change after the check, a concurrent
security-descriptor change, or an administrator-level attacker can invalidate it. It does not
replace the reparse, identity, or TOCTOU controls.

### 7.3 Reparse-point and path validation

#### 7.3.1 Reparse types to reject

Reject every reparse point on the trusted path, including:

- symbolic links (`IO_REPARSE_TAG_SYMLINK`);
- directory junctions (`IO_REPARSE_TAG_MOUNT_POINT` with a directory target);
- volume mount points (`IO_REPARSE_TAG_MOUNT_POINT`);
- app-execution aliases (`IO_REPARSE_TAG_APPEXECLINK`);
- any other tag, including unknown or third-party reparse tags.

There is no "safe" reparse point for this path. A reparse point is rejected even if it
resolves inside the anchor, because it can be re-pointed later.

#### 7.3.2 Python 3.11 compatibility

`os.path.isjunction()` and `Path.is_junction()` are unavailable on Python 3.11. Use:

- `os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT` (Windows, since
  3.5);
- `getattr(os.lstat(path), "st_reparse_tag", 0)` (Windows, since 3.8) to classify the tag;
- `os.path.islink(path)` / `Path.is_symlink()` as a secondary symlink check;
- `is_junction()` only when `hasattr(os.path, "isjunction")` (3.12+).

Do not branch on the Python version alone; feature-detect the functions. A missing
`st_reparse_tag` must be treated as "unknown", not "not a reparse point".

#### 7.3.3 Component-by-component validation

Validate the exact chain; do not search recursively:

| Component | Required checks |
|---|---|
| OS-known anchor | Real directory; no reparse; fixed NTFS volume; ACL-safe. |
| `Windows Kits` | Direct child of the anchor; real directory; no reparse; ACL-safe. |
| SDK major (`10` or `8.1`) | Direct child of `Windows Kits`; exact name; no reparse; ACL-safe. |
| `bin` | Direct child of the SDK major; exact name; no reparse; ACL-safe. |
| Version | Direct child of `bin`; name matches `^\d+(\.\d+)*$`; no reparse; ACL-safe. |
| Architecture | Direct child of the version; name in `{x64,x86,arm64}`; no reparse; ACL-safe. |
| Executable | Direct child of the architecture; name `signtool.exe` case-insensitive; regular file; no reparse; ACL-safe; console PE; machine matches architecture. |

Reject a path if any component is missing, is not a directory where a directory is required,
is a reparse point, or is not a direct child of the previous component. Reject `..`,
alternate data streams (`:`), NUL, reserved names, and 8.3 aliases that do not normalize to
the expected long path.

#### 7.3.4 Containment

After component validation:

1. Resolve the anchor, the `bin` root, the version, the architecture, and the executable with
   `resolve(strict=True)`.
2. Require each resolved path to be inside the resolved anchor (`commonpath` with
   `normcase`).
3. Require each resolved path to be a **direct child** of the previous resolved path
   (`os.path.dirname(resolved) == previous_resolved`), not merely "within".
4. Require the resolved executable's parent to equal the resolved architecture directory.
5. Require the resolved path to equal the expected normalized path (case-insensitive). A
   difference indicates an alias or a redirect; fail closed.

`commonpath` alone is not sufficient: it allows siblings and nested paths. Direct-child
checks are mandatory.

#### 7.3.5 `Path.resolve()` is not trust

`Path.resolve()` follows reparse points and can hide a redirect. It is used only after the
reparse checks, to normalize and confirm containment. It does not establish that a component
is not a reparse point, that the ACL is safe, or that the publisher is Microsoft. Never use a
resolved path as the sole trust decision.

#### 7.3.6 Handle-based hardening and TOCTOU

For the executable and each directory, the implementation may use:

- `CreateFileW` with `FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS` to open the
  object itself, not its target;
- `GetFinalPathNameByHandleW` to obtain the final path from the handle;
- `GetFileInformationByHandle` for `VolumeSerialNumber`, `FileIndex`, and `nNumberOfLinks`.

Re-check reparse status, ACL, file identity, size, and mtime immediately before launch. A
change aborts execution. This narrows but does not eliminate TOCTOU. File identity is not
perfect: Microsoft documents that `ReplaceFile` can replace a file while retaining its file
ID, so combine the ID with size/mtime and treat the residual race as out of scope.
Handle-based process creation is not available through the standard library and is out of
scope.

### 7.4 Publisher identity

#### 7.4.1 Confinement versus publisher identity

These are different claims:

| Claim | What it proves | What it does not prove |
|---|---|---|
| Directory confinement (path + ACL + reparse + volume) | The file is in a location an untrusted standard user cannot modify. | Who published or signed the file. |
| Publisher identity (`WinVerifyTrust` + signer match) | The file's Authenticode signature chains to a trusted root and the signer matches a verified Microsoft identity. | That the file is safe to run; that its DLLs are trusted; that the host is uncompromised. |
| Cryptographically trusted host tool | Both of the above, plus a verified publisher identity. | Sandboxing or malware analysis. |

Confinement alone is **not** a publisher-identity claim. The report must not use the words
"trusted", "verified publisher", or "cryptographically trusted" for a tool that has only
passed confinement.

#### 7.4.2 Non-circular mechanism

Use `WinVerifyTrust` with the documented Authenticode action (`WINTRUST_ACTION_GENERIC_VERIFY_V2`)
and a `WINTRUST_DATA` describing the file:

- `WTD_UI_NONE` — no UI.
- `WTD_CHOICE_FILE` — verify the file.
- `WTD_STATEACTION_VERIFY` — perform the verification; `WTD_STATEACTION_CLOSE` to free the
  state handle.
- `WTD_CACHE_ONLY_URL_RETRIEVAL` — prevent network retrieval.
- The revocation policy chosen by the owner (`WTD_REVOKE_NONE` and/or
  `WTD_REVOCATION_CHECK_NONE`), with the trade-offs in §7.6.

A return value of zero means the trust provider accepted the subject; any other value is a
failure. Do not use `SUCCEEDED`/`HRESULT` macros; compare the `LONG` result to zero.

This is non-circular because the verifier is the OS trust provider, not the candidate. It is
not independent of the host trust store; a compromised store or `wintrust.dll` invalidates
the conclusion.

#### 7.4.3 Signer extraction

After a successful `WinVerifyTrust`, extract the signer certificate to compare the publisher
identity. Documented options:

- `WTHelperProvDataFromStateData` + `WTHelperGetProvSignerFromChain` from `wintrust.dll`
  (requires dynamic linking; Microsoft marks these helpers as possibly altered or
  unavailable in future versions);
- a separate CryptoAPI query (`CryptQueryObject`, `CryptMsgGetParam`,
  `CertFindCertificateInStore`, `CertGetNameString`), noting that `CryptQueryObject` is
  deprecated in favor of CNG;
- `CertGetCertificateChain` + `CertVerifyCertificateChainPolicy`, which Microsoft recommends
  for certificate-chain verification.

The exact extraction path must be selected and verified on Windows. The ADR does not assert
which helper is used, and no publisher value is asserted.

#### 7.4.4 Establishing the expected publisher identity

The expected Microsoft publisher identity must be established by research and Windows-native
evidence, not invented:

1. Obtain a genuine `signtool.exe` from a known Windows SDK build (for example, the
   documentation's `10.0.22621.0\x64` example) on a clean Windows host.
2. Record the file SHA-256, signer subject, issuer, root CA, EKU, serial number, thumbprint,
   validity period, and timestamp presence.
3. Confirm the identity with `Get-AuthenticodeSignature` (research only) and
   `WinVerifyTrust` (the actual check).
4. Repeat across supported SDK versions and architectures; decide whether multiple identities
   are acceptable.
5. Verify against Microsoft's published certificate information; do not rely on a subject
   string alone.
6. Define the matching rule: chain to a trusted root plus exact subject/organization, a
   thumbprint allowlist, or a signed publisher-certificate pin.
7. Define the certificate-rotation procedure and the update path for a new SDK identity.

Candidate matching rules:

| Rule | Strength | Cost |
|---|---|---|
| Chain to a trusted root + exact subject/organization | Good; tolerates certificate rotation. | Subject strings can be spoofed only if the CA is compromised or the root is trusted; require an exact match and a Microsoft root. |
| Thumbprint allowlist | Strongest against substitution. | Breaks on rotation; requires a release update. |
| Publisher-certificate pin (public key) | Strong and rotation-tolerant if the key is stable. | Requires a verified pin and a rotation plan. |

The owner must choose the rule after the research. Until then, the expected identity is
**TBD**.

#### 7.4.5 Fail-closed identity behavior

- Identity signature invalid or chain untrusted → do not execute; `CAPABILITY_UNAVAILABLE`;
  record the reason.
- Signer does not match the expected Microsoft identity → do not execute;
  `CAPABILITY_UNAVAILABLE`.
- Signer extraction fails, returns an unexpected certificate, or cannot be compared → do not
  execute; `CAPABILITY_UNAVAILABLE`.
- Certificate information is unavailable offline and the chosen revocation policy cannot
  complete → do not execute; `CAPABILITY_UNAVAILABLE`.
- The tool is never described as "cryptographically trusted" unless the identity check
  succeeded.

#### 7.4.6 DLL-planting caveat

Authenticode covers the executable, not its dependencies. A genuine signed `signtool.exe` in
a writable directory can still load a malicious DLL from that directory. Therefore publisher
identity does not replace ACL/reparse confinement; both are required.

### 7.5 Increment and release-gate policy

#### 7.5.1 Increment 1 — confinement

Increment 1 includes:

- OS-known-folder anchoring (`SHGetKnownFolderPath`, no environment trust);
- local fixed-volume and `FILE_PERSISTENT_ACLS` restrictions;
- ACL validation for the anchor and every component;
- reparse-point rejection at every component;
- component-level containment and direct-child validation;
- minimal child environment;
- neutral working directory;
- absolute executable invocation with explicit `executable=`;
- safe failure behavior (no pass, no invalid-signature conclusion).

Increment 1 does **not** include `WinVerifyTrust` or publisher identity.

#### 7.5.2 Increment 2 — publisher identity

Increment 2 includes:

- `WinVerifyTrust` validation of the SignTool executable;
- signer extraction and comparison to the verified Microsoft publisher identity;
- Windows-native identity tests;
- explicit handling of unavailable certificate information;
- evidence recording `trust_basis=PUBLISHER_VERIFIED`.

#### 7.5.3 May Increment 1 execute SignTool before Increment 2 exists?

**No, not in the default or release configuration.** Increment 1 without Increment 2 reports
`CAPABILITY_UNAVAILABLE` and does not run SignTool. Confinement alone does not establish O5,
and the report must not present its results as publisher-verified.

The owner explicitly **did not authorize** an interim directory-confinement mode in V1.1.
The following analysis is retained only for the record; it must not be implemented:

- it is **off by default**;
- it requires an explicit opt-in that is **not** an environment variable (for example, a
  CLI flag or configuration key; the exact surface is an implementation decision);
- it records `trust_basis=DIRECTORY_CONFINEMENT_ONLY` in check details;
- it never uses "trusted", "verified publisher", or "cryptographically trusted" for the tool;
- it is **advisory only** and must not raise readiness above `REVIEW_REQUIRED`; the
  implementation must record an audit-level coverage gap or equivalent without changing
  schema `1.0`;
- it is **excluded from release**: the V1.1 release gate fails if the only signature results
  came from the interim mode, and release/CI jobs must not enable it.

**Interim-mode threat model.** It protects against a project-supplied or project-redirected
tool through files, artifact contents, `PATH`, the current directory, or a project-controlled
environment value; against a weakly-ACLed SDK tree; and against a reparse-point redirect. It
does **not** protect against a tampered, unsigned, or non-Microsoft-signed SDK binary; a
compromised certificate store or `wintrust.dll`; an administrator-level attacker; TOCTOU; or
DLL planting from a directory that the ACL check failed to reject. It makes no publisher
identity claim and no cryptographic-trust claim. Its results are advisory, cannot raise
readiness above `REVIEW_REQUIRED`, and cannot be used for a release decision.

Because the owner did not authorize the interim mode, none of these conditions may be
implemented in V1.1. The accepted policy is that V1.1 is **not released** while SignTool is
unverified. No SignTool execution is permitted until both increments pass.

#### 7.5.4 Acceptance criteria

**Increment 1 acceptance:**

- OS-known-folder discovery; environment roots ignored.
- Fixed NTFS volume and ACL validation pass on a clean Windows SDK install.
- ACL failure, NULL/defaulted DACL, untrusted owner, unsupported ACE, or non-fixed/non-NTFS
  volume → `CAPABILITY_UNAVAILABLE`.
- Reparse points at every level are rejected, including junctions and mount points.
- Containment and direct-child checks pass for the real SDK shape and reject redirects.
- Minimal environment and neutral working directory are verified.
- Absolute executable invocation with no `PATH`/`shell` dependence.
- No signature result is reported when the tool is untrusted.
- Unit tests (injected providers) and Windows-native ACL/reparse tests pass.
- The report records `CAPABILITY_UNAVAILABLE`; no signature result is reported. No absolute
  paths.

**Increment 2 acceptance:**

- `WinVerifyTrust` succeeds on a genuine `signtool.exe` and fails on an unsigned, tampered,
  or non-Microsoft-signed candidate.
- Signer extraction returns the expected Microsoft identity; mismatch → no execution.
- Network-suppressed flags are set; offline behavior is documented and tested.
- Certificate-information unavailability → no execution; `CAPABILITY_UNAVAILABLE`.
- Evidence records `trust_basis=PUBLISHER_VERIFIED` and the identity outcome.
- Windows-native identity tests pass on the supported SDK versions/architectures.
- Only then may the report call the tool "trusted" and allow default execution.

### 7.6 Offline and network behavior

#### 7.6.1 Five distinct concepts

| Concept | What it means |
|---|---|
| Host-tool identity verification | Verify the `signtool.exe` file's own signature. |
| Audited artifact signature verification | Verify the inspected artifact's signature. |
| Certificate-chain validation | Build the signer's chain to a trusted root. |
| Revocation checking | Check CRL/OCSP for the signer and chain. |
| Network retrieval | Fetch AIA/CRL/OCSP data over the network. |

They are independent. A valid chain does not imply revocation was checked; a cached chain
does not imply network silence; identity of the tool does not imply identity of the artifact.

#### 7.6.2 `WinVerifyTrust` options and trade-offs

| Option | Effect | Trade-off |
|---|---|---|
| `WTD_UI_NONE` | No UI or prompt. | Does not affect network or revocation. |
| `WTD_CACHE_ONLY_URL_RETRIEVAL` | Uses only the local cache for revocation; Microsoft states this prevents network retrieval for code-signature verification. | May fail when the cache lacks CRL/OCSP data; then the result is unverifiable and must fail closed. |
| `WTD_REVOKE_NONE` (`fdwRevocationChecks`) | No additional revocation checking. | **Not sufficient alone** to guarantee zero network retrieval; pair with `WTD_CACHE_ONLY_URL_RETRIEVAL`. |
| `WTD_REVOCATION_CHECK_NONE` (`dwProvFlags`) | No revocation checking. | Reduces assurance; still pair with cache-only for a strict offline claim. |
| `WTD_REVOCATION_CHECK_END_CERT` / `CHAIN` | Revocation checking on the end certificate or chain. | More assurance; may require network/cache data and can fail offline. |

**Do not claim** that `WTD_REVOKE_NONE` alone guarantees zero network retrieval. Microsoft's
documentation ties the no-network guarantee to `WTD_CACHE_ONLY_URL_RETRIEVAL`.

#### 7.6.3 Missing certificate information

If the required chain or revocation data is not cached:

- host-tool identity → unverifiable → do not execute; `CAPABILITY_UNAVAILABLE`;
- artifact signature → `UNVERIFIED`; `SEC-007`/`SEC-008` `SKIPPED`; never `INVALID` or
  `VALID`.

The audit must not silently downgrade to a weaker check without recording it.

#### 7.6.4 Current SignTool invocation

The current `signtool verify /pa /all <file>` has no documented switch to forbid network
retrieval. The SignTool documentation states that `verify` checks revocation. The invocation
therefore **may** initiate network retrieval. This must be verified on Windows with network
monitoring; it cannot be claimed offline.

#### 7.6.5 Is direct `WinVerifyTrust` preferable?

For a genuinely offline mode, **yes** for host-tool identity: `WinVerifyTrust` exposes the
cache-only and revocation flags that the SignTool CLI does not. For artifact verification,
moving from `signtool` to `WinVerifyTrust` is a larger change because the text output and
signer/timestamp facts must be extracted differently. Options:

1. Use `WinVerifyTrust` for host-tool identity (Increment 2) and keep `signtool` for artifact
   verification with a documented network caveat.
2. Use `WinVerifyTrust` for both, with a new fact-extraction layer, in a separate decision.

The ADR recommends option 1 for V1.1, with the caveat **recorded in `LIMITATIONS.md`** as
part of the implementation. Option 2 is a follow-up if a strict offline guarantee for
artifact verification is required.

### 7.7 Child-process isolation

| Control | Implementation requirement | What it prevents |
|---|---|---|
| Explicit absolute executable | Pass an absolute `args[0]` and `executable=`; set `lpApplicationName` to the validated path. | `PATH`/current-directory search and command-line parsing ambiguity. |
| No shell | `shell=False`; fixed argument list. | Shell metacharacter injection and command interpolation. |
| Minimal environment | Allowlist `SystemRoot`, `windir`, and a private `TEMP`/`TMP`; no `PATH`, no `SIGNTOOL_*`, no `PYTHON*`, no project variables. Use `CREATE_UNICODE_ENVIRONMENT` when passing a block. | Project-controlled environment influence and `SIGNTOOL_*` behavior changes. |
| Neutral working directory | A private temporary directory or the SDK directory; never the project or artifact; must exist. | DLL planting from the project's current directory. |
| DLL search-order awareness | Rely on the application directory (ACL-protected SDK arch dir), system directories, and the Windows directory; no current directory or `PATH`. | Project-supplied DLL loading. |
| Fixed arguments | `verify`, `/pa`, `/all`, absolute artifact path; no response files, no user-controlled options. | Argument injection and response-file indirection. |
| Timeout and output limits | 15 s timeout; 1 MiB output cap; kill on timeout; bounded capture; `stdin=DEVNULL`; `close_fds=True`. | Resource exhaustion and unbounded output. |

These controls prevent the inspected project from supplying or redirecting the executable,
influencing its environment, planting a DLL in its search path, or injecting arguments. They
do not protect against an administrator-level attacker, a compromised SDK/system directory,
a compromised trust store, or TOCTOU. A Job Object may be used to contain the process tree;
that is an optional hardening, not a substitute for the controls above.

### 7.8 Diagnostic and evidence contracts

Preserve schema `1.0`, rule IDs, severities, confidences, check statuses, and skip reasons.
No new rule or skip reason is introduced by this ADR.

| Policy state | Meaning | Existing mapping |
|---|---|---|
| `CAPABILITY_UNAVAILABLE` | No trusted tool: non-Windows host, no SDK, or no candidate. | `SKIPPED` / `CAPABILITY_UNAVAILABLE` |
| `CANDIDATE_REJECTED_UNTRUSTED` | A candidate was found but failed ACL, reparse, containment, or identity. | `SKIPPED` / `CAPABILITY_UNAVAILABLE`, with a distinct detail |
| `TRUSTED_TOOL_AVAILABLE` | All checks passed. Internal only. | No report state |
| `SIGNATURE_UNSIGNED` | Verifier reports no embedded signature. | `SEC-006` `FAILED`/`HIGH` |
| `SIGNATURE_VALID` | Recognized success. | `SEC-006` `PASSED`; `SEC-007`/`SEC-008` `PASSED` |
| `SIGNATURE_INVALID` | Recognized rejection. | `SEC-007` `FAILED`/`CRITICAL` |
| `SIGNATURE_EXPIRED` | Recognized expired/not-yet-valid. | `SEC-008` `FAILED`/`HIGH` |
| `VERIFICATION_UNVERIFIED` | Tool ran; output missing, malformed, or unrecognized. | `SEC-007`/`SEC-008` `SKIPPED` |
| `VERIFICATION_EXECUTION_ERROR` | Tool could not launch or timed out. | Checks `ERROR` + `SYS-003` |

`CAPABILITY_UNAVAILABLE` and `CANDIDATE_REJECTED_UNTRUSTED` share the same check status but
must be distinguishable in the check detail. `CANDIDATE_REJECTED_UNTRUSTED` is not a finding
against the artifact. A machine-readable distinction would be a schema change and requires a
separate decision.

**Evidence requirements:** trust basis, anchor class, volume type, ACL result, reparse result,
SDK version/architecture, tool SHA-256, identity outcome, execution outcome. No absolute host
paths, no account names, no SIDs that identify the host user. The `host.capabilities.SIGNTOOL`
flag is `true` only for a fully trusted tool (`PUBLISHER_VERIFIED`); the interim
directory-confinement mode must not set it to `true`.

### 7.9 Preserved contracts

Unless a separate owner decision authorizes otherwise:

- static-only inspection; no inspected project code, build script, installer, or artifact is
  executed (ADR-0003);
- no project-provided binary is executed;
- rule IDs, severities, confidences, check statuses, and skip reasons are unchanged;
- report schema `1.0` is unchanged;
- package/CLI version `1.0.0` is unchanged during V1.1 remediation;
- CLI exit codes `0|1|2|3` and the default policy are unchanged;
- `scripts/check_security_invariants.py` and its subprocess allowlist are unchanged;
- no third-party runtime dependency is added (ADR-0011);
- a missing capability remains a coverage gap, never a pass.

If a new rule, a new skip reason, or a machine-readable trust field is desired, it is a
separate owner decision.

Acceptance also requires a documentation follow-up: `SECURITY_MODEL.md` §6 and
`ARCHITECTURE.md`'s capability table must define `SIGNTOOL` as "trusted under this policy",
not merely "a binary was found", and `LIMITATIONS.md` must state the offline/network and
ACL point-in-time limitations. Those documents are not changed by this proposed ADR.

---

## 8. Trust assumptions

The proposed model assumes:

1. The Windows known-folder API returns the real system Program Files location and is not
   redirected by the inspected project.
2. A standard user cannot create or replace files below Program Files; administrator rights
   are required (UAC: applications run with a standard token unless elevated,
   [How UAC works](https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works)).
3. The SDK tree is on NTFS (or a filesystem that reports `FILE_PERSISTENT_ACLS`) and on a
   fixed local volume.
4. The ACL of the real SDK tree grants write-equivalent access only to SYSTEM, Administrators,
   and TrustedInstaller; the implementation verifies this rather than assuming it.
5. `WinVerifyTrust` and the host certificate store are intact. A compromised `wintrust.dll`
   or store invalidates the identity conclusion.
6. The Microsoft publisher identity used for matching is correct and stable. **Unverified**
   in this investigation; no subject, thumbprint, or root is asserted.
7. `os.path.realpath` follows junctions and mount points on the supported Windows versions.
   Documented for junctions since Python 3.8; mount-point behavior needs Windows confirmation.
8. No other process can modify the SDK installation during the audit without administrator
   rights.
9. The auditor's own Python interpreter and standard library are trusted.
10. The owner accepts the point-in-time nature of ACL and file-identity checks; a concurrent
    change after the check is a documented residual risk.

Assumptions 6 and 7 are the most consequential and are explicitly deferred to Windows-native
validation.

---

## 9. Explicit security boundaries

**In bounds (the model claims):**

- The inspected project cannot supply, replace, or redirect the SignTool executable through
  its files, artifact, current directory, `PATH`, or a project-controlled environment value.
- The executable is confined to an OS-anchored, ACL-verified, administrator-protected
  Program Files root.
- Reparse points cannot redirect the trusted root outside that anchor.
- The child process receives a minimal environment and a neutral working directory; the
  project cannot plant a DLL in its search path.
- A missing, ACL-unsafe, reparse-redirected, or identity-unverified tool is a coverage gap,
  never a pass.
- An unrecognized result is never reported as valid or invalid.
- A tool is described as cryptographically trusted only after `WinVerifyTrust` and a verified
  Microsoft publisher identity.

**Out of bounds (the model does not claim):**

- Protection against an administrator-level or kernel-level attacker.
- Protection against a compromised Windows trust store, `wintrust.dll`, or SDK installation.
- Protection against DLL planting if the tool is run from a writable directory (the model
  forbids that, but Authenticode alone would not).
- Elimination of TOCTOU.
- Catalog-signed file detection.
- Correctness of the artifact's signature beyond what the host verifier reports.
- Network isolation of `signtool verify`; the CLI has no documented switch. Only
  `WinVerifyTrust` with the cache-only flag can support a strict offline claim.
- Any macOS or Linux Authenticode verification.
- A formal proof that an ACL cannot change after inspection.

---

## 10. Consequences and trade-offs

**Positive**

- The P1 class of defect is closed at the anchor, ACL, and reparse levels, not only at the
  filename level.
- The Windows reparse guarantee becomes explicit and testable.
- The report can state which verifier ran and on what trust basis.
- A tampered SDK binary is detected when identity verification is enabled.
- The release gate prevents an unverified tool from producing a release-ready verdict.
- Fail-closed behavior is consistent with ADR-0007 and ADR-0025.

**Negative**

- Users with a non-default SDK location, a non-NTFS volume, or a weak ACL may see
  `CAPABILITY_UNAVAILABLE` until Option 2 is revisited.
- `ctypes` known-folder, ACL, and `WinVerifyTrust` code increases the surface that must be
  tested on Windows.
- Offline identity verification may require relaxed revocation checking, reducing assurance.
- A minimal child environment could break unusual SDK installations that depend on
  environment variables; that must be validated.
- More `SKIPPED` results reduce the number of audits that can reach
  `READY_FOR_MANUAL_VALIDATION`.
- ACL over-rejection is intentional and may reject legitimate but unusually permissioned
  installations.

**Neutral**

- No schema, rule, version, or exit-code change is required by the model.
- The report already treats a missing capability as a coverage gap.

---

## 11. Failure and fallback behavior

| Failure | Behavior |
|---|---|
| Non-Windows host | `CAPABILITY_UNAVAILABLE`; no execution. |
| No SDK installed | `CAPABILITY_UNAVAILABLE`; no execution. |
| Environment-only root | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Non-fixed or non-NTFS volume | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| NULL, missing, or defaulted DACL | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Untrusted owner | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Dangerous ACE for an untrusted principal | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Unsupported/callback/conditional ACE | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Reparse point in the chain | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Candidate outside the OS-known root | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Candidate not a console PE / wrong architecture | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Identity signature invalid | Reject; `CAPABILITY_UNAVAILABLE`; record the reason; no execution. |
| Identity does not match Microsoft | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| `WinVerifyTrust` unavailable | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Required certificate data not cached | Reject; `CAPABILITY_UNAVAILABLE`; no execution. |
| Tool disappears before launch | `ERROR` + `SYS-003`; no execution. |
| Tool launch fails or times out | `ERROR` + `SYS-003`; not an invalid signature. |
| Output unrecognized or localized | `UNVERIFIED`; `SEC-007`/`SEC-008` `SKIPPED`. |
| Output says unsigned | `SEC-006` `FAILED`/`HIGH`. |
| Output says invalid | `SEC-007` `FAILED`/`CRITICAL`. |
| Output says expired | `SEC-008` `FAILED`/`HIGH`. |

Fallback never fabricates a pass and never upgrades a coverage gap to a finding about the
artifact.

---

## 12. Required regression tests

These tests are mandatory before the model is described as implemented. Cross-platform unit
tests use injected root, ACL, reparse, and identity providers so they can run on Linux.

**Discovery and anchoring**

1. A non-Windows host never discovers a tool, even with a valid-looking tree.
2. The OS-known root provider is used; `ProgramFiles`, `ProgramFiles(x86)`, and
   `ProgramW6432` are ignored even when set to a valid-looking tree.
3. A fake `ProgramFiles` containing a valid PE is not discovered.
4. Relative, empty, control-character, UNC, mapped-network, removable, and non-NTFS roots are
   rejected.
5. A valid SDK tree under the OS-known root is discovered with the canonical path and root.
6. The host architecture is preferred when several architecture directories exist.
7. A candidate inside an excluded project or artifact root is rejected.

**ACL**

8. A clean ACL with write access only for SYSTEM/Administrators/TrustedInstaller passes.
9. A dangerous allow ACE for Everyone, Users, Authenticated Users, INTERACTIVE, or ANONYMOUS
   LOGON fails.
10. A NULL DACL, missing DACL, or `SE_DACL_DEFAULTED` fails.
11. An untrusted owner fails.
12. `WRITE_DAC`, `WRITE_OWNER`, `DELETE`, `FILE_DELETE_CHILD`, and write-equivalent masks are
    treated as dangerous.
13. A dangerous inherit-only ACE on a directory is rejected when it also grants an untrusted
    principal child-creation rights; a harmless inherit-only `CREATOR OWNER` ACE with no
    untrusted child-creation rights does not reject the directory
    ([Amendment 1](ADR-0027-amendment-1-ace-inheritance-semantics.md)).
14. An unsupported, callback, object-specific, or conditional ACE fails closed.
15. A non-fixed or non-NTFS volume fails.
16. A hard link count greater than one fails unless the other link is proven protected.
17. ACL API failure or a descriptor that changes during inspection fails closed.

**Reparse points and containment**

18. A symlinked candidate is rejected.
19. A junction at the candidate, architecture directory, version directory, or `bin` root is
    rejected (Windows-native; POSIX symlink equivalent in unit tests).
20. A mount point in the chain is rejected.
21. A reparse point that redirects the root outside the OS-known anchor is rejected.
22. A resolved candidate outside the resolved OS-known root is rejected.
23. A non-direct-child path, `..`, alternate data stream, or 8.3 alias is rejected.
24. A non-numeric version directory or unknown architecture directory is rejected.

**File type and architecture**

25. A non-PE candidate is rejected.
26. A DLL candidate is rejected.
27. A GUI-subsystem candidate is rejected.
28. A machine/architecture mismatch is rejected.

**Publisher identity**

29. A valid `WinVerifyTrust` result and matching Microsoft signer permit execution.
30. An invalid, untrusted, unsigned, or non-Microsoft signer prevents execution and yields
    `CAPABILITY_UNAVAILABLE`.
31. The implementation never invokes `signtool` to verify `signtool`.
32. Identity verification is performed once per audit before the first invocation.
33. Signer extraction failure or an unexpected certificate prevents execution.
34. Unavailable certificate information prevents execution.

**Invocation hygiene**

35. The argument list is exactly `verify /pa /all <file>` with `shell=False`.
36. The application path is explicit and absolute; `executable=` is set.
37. The child environment contains only the allowlisted variables and no `PATH` or
    `SIGNTOOL_*`.
38. The working directory is neither the project nor the artifact.
39. `stdin` is closed/devnull and `close_fds=True`.
40. A timeout or oversized output is bounded and becomes an execution error.

**Output and state mapping**

41. Recognized success → `VALID`; recognized rejection → `INVALID`; expired → `EXPIRED`;
    unsigned → `UNSIGNED`.
42. Unrecognized and localized output → `UNVERIFIED`, never `INVALID`.
43. A missing tool is not reported as an invalid signature.
44. A launch failure or timeout is `ERROR` + `SYS-003`.
45. `SEC-007`/`SEC-008` remain `SKIPPED` for `UNVERIFIED`.
46. `CANDIDATE_REJECTED_UNTRUSTED` is distinguishable from `CAPABILITY_UNAVAILABLE` in the
    check detail.

**Evidence and invariants**

47. The report records the trust basis, anchor class, volume type, ACL result, reparse result,
    SDK version/architecture, tool SHA-256, and identity outcome without an absolute host
    path.
48. `scripts/check_security_invariants.py` still passes and the subprocess allowlist still
    contains only `parsing/authenticode.py`.
49. No test introduces `shell=True`, `eval`, `exec`, or project execution.
50. No new runtime dependency is introduced.

---

## 13. Required Windows-native validation

These cannot be replaced by Linux tests. Each must be run on a Windows host and recorded.

**ACL and volume**

1. On a clean Windows SDK install, confirm the anchor and every component pass the ACL check.
2. Create a test tree with a dangerous allow ACE for `Users` or `Everyone`; confirm rejection.
3. Create a NULL DACL and a defaulted DACL; confirm rejection.
4. Change the owner to an untrusted user; confirm rejection.
5. Grant `FILE_DELETE_CHILD` on a parent to `Users`; confirm rejection.
6. Test a non-NTFS volume (FAT32/exFAT) and a removable/network volume; confirm rejection.
7. Test inherited ACEs from a permissive parent; confirm rejection.
8. Test a hard link to an unprotected file; confirm rejection or documented residual.
9. Confirm the API behavior and failure modes of `GetNamedSecurityInfo`,
   `GetSecurityDescriptorDacl`, `GetSecurityDescriptorControl`, `GetAclInformation`, `GetAce`,
   and the optional `AuthzAccessCheck` cross-check.
10. Confirm `GetVolumeInformationW` `FILE_PERSISTENT_ACLS` and `GetDriveTypeW` behavior on
    NTFS, ReFS, Dev Drive, FAT32, and a mapped drive.

**Reparse points**

11. Create a junction (`mklink /J`) and a directory symlink (`mklink /D`) at each level of the
    SDK chain; confirm rejection.
12. Create a volume mount point; confirm rejection.
13. Create an app-execution alias or another reparse tag if feasible; confirm rejection.
14. Confirm `st_file_attributes`, `st_reparse_tag`, `islink`, and `isjunction` behavior on
    Python 3.11, 3.12, and 3.13.
15. Confirm `CreateFileW` with `FILE_FLAG_OPEN_REPARSE_POINT` and
    `GetFinalPathNameByHandleW` behavior for links and directories.

**Publisher identity**

16. Discover a real `signtool.exe` installed by the Windows SDK; confirm the resolved root and
    architecture.
17. Confirm `signtool.exe` is Authenticode-signed by Microsoft and record the exact signer
    subject/organization, issuer, root chain, EKU, and thumbprint.
18. Verify a genuine tool with `WinVerifyTrust`; confirm zero and successful signer extraction.
19. Verify an unsigned, tampered, expired, and non-Microsoft-signed candidate; confirm
    rejection.
20. Confirm offline behavior with `WTD_CACHE_ONLY_URL_RETRIEVAL` and the chosen revocation
    policy.
21. Confirm localized SignTool output becomes `UNVERIFIED`.
22. Confirm the certificate-rotation procedure and the update path for a new SDK identity.

**Execution and network**

23. Run a real signed artifact → `VALID`; an unsigned artifact → `SEC-006`; a tampered signed
    artifact → `SEC-007`.
24. Set `ProgramFiles` to a writable directory in a child process; confirm the tool is not
    discovered.
25. Run the audit with the current directory inside the project and a project-controlled DLL
    in that directory and on `PATH`; confirm the child does not load it.
26. Confirm the minimal environment and neutral working directory are applied.
27. Monitor network traffic while `signtool verify` runs; record whether it performs network
    retrieval.
28. Monitor network traffic while `WinVerifyTrust` runs with cache-only flags; confirm no
    network retrieval.
29. Confirm the timeout and output cap kill/bound the child.

**Platform and CI**

30. Confirm known-folder resolution with 32-bit and 64-bit Python on 64-bit Windows.
31. Confirm a standard user cannot write below Program Files.
32. Run the full matrix on GitHub Actions `windows-latest` and record whether an SDK is
    present.
33. Run the provisioning and audit paths under Windows PowerShell 5.1 and PowerShell 7.

---

## 14. Open questions and unresolved risks

1. **Identity policy.** Is `WinVerifyTrust` identity verification mandatory, optional, or a
   second increment? This ADR recommends mandatory before the report calls the tool
   "trusted".
2. **Publisher identity values.** Which exact subject fields, issuer, roots, and thumbprints
   identify Microsoft? Multiple Microsoft roots exist. This must be verified, not guessed.
3. **Matching rule.** Chain + exact subject/organization, thumbprint allowlist, or publisher
   certificate pin? Each has a different rotation cost.
4. **Revocation policy.** `WTD_REVOKE_NONE` maximizes offline determinism but reduces
   assurance; `WTD_CACHE_ONLY_URL_RETRIEVAL` keeps cached checks but may fail offline. The
   owner must choose.
5. **Network egress.** If `signtool verify` cannot be prevented from network retrieval, the
   no-network statement must be narrowed or the verifier moved to `WinVerifyTrust`. This is
   unresolved and product-visible.
6. **Non-default SDK locations.** Reject them (current proposal) or support them through a
   verified registry/metadata anchor (Option 2).
7. **32-bit Python on 64-bit Windows.** The known-folder mapping puts `ProgramFiles` at
   `Program Files (x86)`; confirm that this still covers the installed SDK and that no
   native-Program-Files SDK is missed.
8. **Evidence format.** Check-detail strings avoid a schema change but are not
   machine-readable. A structured field is a schema decision.
9. **Tampered SDK reporting.** A tampered tool currently maps to `CAPABILITY_UNAVAILABLE`.
   Whether it deserves a `SYS` finding is a new-rule decision.
10. **Post-launch image verification.** Confirming the launched process image path would add
    another check but requires native APIs; not proposed for V1.1.
11. **Hard-link residual risk.** Hard links cannot cross volumes and require directory write
    access; confirm that no supported configuration makes this an ordinary-user vector.
12. **SDK layout stability.** The `Windows Kits\{10,8.1}\bin\<version>\<arch>` shape is
    documented by example, not as a versioned contract. A future SDK could change it.
13. **ACL point-in-time.** A parent ACL change after the check, or a concurrent descriptor
    change, can invalidate the result. The model does not claim a formal proof.
14. **ACL API choice.** Direct ACE enumeration plus optional `AuthzAccessCheck` is the
    recommendation; the exact cross-check and error handling need Windows validation.
15. **TrustedInstaller identity.** Resolve the service SID by name with `LookupAccountNameW`;
    do not hardcode a display name or an unverified SID.
16. **ReFS/Dev Drive.** Confirm that `FILE_PERSISTENT_ACLS` and the ACL model behave as
    expected on supported non-NTFS Windows filesystems.
17. **Windows CI evidence.** The V1.1 remediation's remote `Tests` failure is still
    unexplained; a Windows-native SignTool validation must not be assumed from a green Linux
    run.

---

## 15. References and authoritative sources

Microsoft documentation (verified in this investigation):

- SignTool — installation under `\Bin` of the Windows SDK, commands, `/pa` policy, exit
  codes, revocation behavior: <https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool>
- WinVerifyTrust — trust-provider call, zero-only success: <https://learn.microsoft.com/en-us/windows/win32/api/wintrust/nf-wintrust-winverifytrust>
- WINTRUST_DATA — `WTD_UI_NONE`, `WTD_CHOICE_FILE`, `WTD_STATEACTION_*`,
  `WTD_CACHE_ONLY_URL_RETRIEVAL`, `WTD_REVOCATION_CHECK_NONE`, `WTD_REVOKE_NONE`:
  <https://learn.microsoft.com/en-us/windows/win32/api/wintrust/ns-wintrust-wintrust_data>
- WTHelperProvDataFromStateData — trust-provider state data:
  <https://learn.microsoft.com/en-us/windows/win32/api/wintrust/nf-wintrust-wthelperprovdatafromstatedata>
- WTHelperGetProvSignerFromChain — signer/countersigner extraction:
  <https://learn.microsoft.com/en-us/windows/win32/api/wintrust/nf-wintrust-wthelpergetprovsignerfromchain>
- CryptQueryObject — certificate/message query (deprecated; context for signer extraction):
  <https://learn.microsoft.com/en-us/windows/win32/api/wincrypt/nf-wincrypt-cryptqueryobject>
- Reparse Points — reparse tags and filters:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points>
- Hard Links and Junctions — junction semantics:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions>
- Determining Whether a Directory Is a Mounted Folder — `IO_REPARSE_TAG_MOUNT_POINT` /
  `IO_REPARSE_TAG_SYMLINK`:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/determining-whether-a-directory-is-a-volume-mount-point>
- Creating Symbolic Links — absolute/relative link semantics:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/creating-symbolic-links>
- CreateProcessW — `lpApplicationName`, search order, parent-set environment:
  <https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw>
- Environment Variables — per-process environment and inheritance:
  <https://learn.microsoft.com/en-us/windows/win32/procthread/environment-variables>
- Dynamic-link library search order — current folder and `PATH` positions, attacker-planted
  DLL risk: <https://learn.microsoft.com/en-us/windows/win32/dlls/dynamic-link-library-search-order>
- KNOWNFOLDERID — `FOLDERID_ProgramFiles` and `FOLDERID_ProgramFilesX86` GUIDs and the
  WOW64 table: <https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid>
- SHGetKnownFolderPath — OS-reported known-folder path:
  <https://learn.microsoft.com/en-us/windows/win32/api/shlobj_core/nf-shlobj_core-shgetknownfolderpath>
- How User Account Control works — standard vs administrator token:
  <https://learn.microsoft.com/en-us/windows/security/application-security/application-control/user-account-control/how-it-works>
- vswhere and Visual Studio detection tooling (context for Option 2):
  <https://learn.microsoft.com/en-us/visualstudio/install/tools-for-managing-visual-studio-instances>

Windows security-descriptor and access-check APIs (verified in this investigation):

- GetNamedSecurityInfoW — retrieve owner/DACL/security descriptor:
  <https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-getnamedsecurityinfow>
- GetSecurityDescriptorDacl — DACL presence and NULL-DACL semantics:
  <https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getsecuritydescriptordacl>
- GetSecurityDescriptorControl — `SE_DACL_PRESENT`, `SE_DACL_DEFAULTED`,
  `SE_DACL_PROTECTED`:
  <https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getsecuritydescriptorcontrol>
- SECURITY_DESCRIPTOR_CONTROL — control flag meanings:
  <https://learn.microsoft.com/en-us/windows/win32/secauthz/security-descriptor-control>
- GetAclInformation — ACL size/revision:
  <https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getaclinformation>
- GetAce — enumerate ACEs:
  <https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-getace>
- ACE_HEADER — `INHERIT_ONLY_ACE`, `INHERITED_ACE`, ACE types:
  <https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-ace_header>
- ACCESS_ALLOWED_ACE — mask and trustee SID:
  <https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-access_allowed_ace>
- AccessCheck — token-based access check:
  <https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-accesscheck>
- AuthzAccessCheck — Authz access check:
  <https://learn.microsoft.com/en-us/windows/win32/api/authz/nf-authz-authzaccesscheck>
- AuthzInitializeContextFromSid — client context from a SID:
  <https://learn.microsoft.com/en-us/windows/win32/api/authz/nf-authz-authzinitializecontextfromsid>
- GetEffectiveRightsFromAcl — documented limitations:
  <https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-geteffectiverightsfromacla>
- File Security and Access Rights — effective vs inherit-only ACEs, inheritance:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights>
- File Access Rights Constants — `FILE_DELETE_CHILD`, `FILE_WRITE_DATA`, `WRITE_DAC`,
  `WRITE_OWNER`, `DELETE`:
  <https://learn.microsoft.com/en-us/windows/win32/fileio/file-access-rights-constants>
- SECURITY_INFORMATION — `DACL_SECURITY_INFORMATION`, `OWNER_SECURITY_INFORMATION`:
  <https://learn.microsoft.com/en-us/windows/win32/secauthz/security-information>
- GetVolumeInformationW — `FILE_PERSISTENT_ACLS`:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getvolumeinformationw>
- GetDriveTypeW — `DRIVE_FIXED` / `DRIVE_REMOTE`:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getdrivetypew>
- GetFileInformationByHandle — `VolumeSerialNumber`, `FileIndex`, link count:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfileinformationbyhandle>
- BY_HANDLE_FILE_INFORMATION — `nNumberOfLinks`, `dwVolumeSerialNumber`, `nFileIndex*`, and
  the `ReplaceFile` file-ID caveat:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/ns-fileapi-by_handle_file_information>
- CreateFileW — `FILE_FLAG_OPEN_REPARSE_POINT`, `FILE_FLAG_BACKUP_SEMANTICS`:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew>
- GetFinalPathNameByHandleW — final path from a handle:
  <https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-getfinalpathnamebyhandlew>
- LookupAccountNameW — resolve a SID by account name:
  <https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-lookupaccountnamew>

Python documentation and source (verified):

- `os.path.realpath` — resolves symlinks and junctions on Windows since 3.8:
  <https://docs.python.org/3/library/os.path.html#os.path.realpath>
- `os.path.isjunction` — added in 3.12:
  <https://docs.python.org/3/library/os.path.html#os.path.isjunction>
- `stat` — Windows `FILE_ATTRIBUTE_*`, `IO_REPARSE_TAG_*`, `st_reparse_tag`:
  <https://docs.python.org/3/library/stat.html>
- CPython `subprocess` Windows `_execute_child` — `lpApplicationName` is `None` unless an
  explicit executable is supplied, and the command line is built with `list2cmdline`
  (inspected in the local Python 3.13 standard library; re-check 3.11).

Project sources (verified in the working tree):

- `src/release_doctor/parsing/authenticode.py`
- `src/release_doctor/platform/capabilities.py`
- `src/release_doctor/modules/security/module.py`
- `tests/unit/parsing/test_authenticode.py`
- `tests/unit/modules/test_security.py`
- `scripts/check_security_invariants.py`

Not verified in this investigation (do not treat as fact):

- the Windows SDK registry key contract (`Windows Kits\Installed Roots`,
  `Microsoft SDKs\Windows\v10.0`);
- the exact Microsoft publisher subject, issuer, root set, or thumbprint for `signtool.exe`;
- whether `signtool verify` performs network revocation retrieval;
- Windows junction/mount-point behavior of `Path.resolve`;
- Windows ACL behavior in the target CI environment;
- ReFS/Dev Drive ACL and `FILE_PERSISTENT_ACLS` behavior.

---

## 16. Verdict

**Proposed — revised; owner acceptance required.** This ADR does not authorize
implementation. If accepted, Increment 1 (OS-anchored roots, ACL validation, reparse
rejection, re-anchored containment, child environment and working directory, evidence) and
Increment 2 (`WinVerifyTrust` identity) must be implemented, tested, and validated on Windows
before the auditor may describe SignTool as a trusted verifier.

---

## 17. Owner decision summary

1. **Recommended complete trust policy.** Windows-only execution; OS-known-folder anchor;
   fixed NTFS volume; ACL validation; reparse rejection; component-level containment; minimal
   child environment and neutral working directory; explicit absolute invocation;
   `WinVerifyTrust` publisher identity; fail-closed coverage gaps; no absolute host paths in
   reports.
2. **Increment 1 and Increment 2 acceptance criteria.**
   - *Increment 1:* OS-anchored discovery, ACL/volume validation, reparse rejection,
     containment, child isolation, safe failure, evidence, unit tests, and Windows-native
     ACL/reparse tests. No signature result is reported for an untrusted tool.
   - *Increment 2:* `WinVerifyTrust` success on a genuine tool, failure on
     unsigned/tampered/non-Microsoft tools, verified signer identity, network-suppressed
     flags, explicit unavailable-certificate handling, evidence, and Windows-native identity
     tests.
3. **May Increment 1 execute SignTool independently?** No. The owner did not authorize the
   interim directory-confinement mode; it must not be implemented in V1.1. No SignTool
   execution is permitted until both increments pass.
4. **Unresolved publisher identity questions.** Exact subject/issuer/root/thumbprint; matching
   rule; certificate rotation; offline revocation policy; signer-extraction API choice.
5. **Required Windows-native tests.** ACL/volume, reparse/junction/mount point, identity,
   offline/network, child environment/DLL search, 32/64-bit Python, PowerShell 5.1/7, and the
   `windows-latest` CI matrix (§13).
6. **Release restrictions.** V1.1 must not be released while SignTool is unverified; the
   interim mode must not enable a release; no "cryptographically trusted" claim without
   publisher identity; no schema/rule change; no absolute host paths.
7. **Exact files changed by this revision.** This ADR
   (`docs/adr/ADR-0027-signtool-trust-model.md`) and the navigation entries
   `docs/adr/README.md`, `docs/DECISIONS.md`, and `docs/Home.md`. No production code, test,
   security invariant, package version, skill pin, or bundle is changed.
