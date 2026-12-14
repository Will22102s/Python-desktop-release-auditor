# ADR-0027 Amendment 1 — ACE Inheritance and CREATOR OWNER Semantics

- **Status:** Accepted (2026-12-13) — **Option B is implemented**
- **Date:** 2026-12-13
- **Decider:** Project owner
- **Decision:** Option B — inheritance-aware evaluation with child inspection; no blanket
  `CREATOR OWNER` exemption. The owner selected Option B explicitly on 2026-12-13.
- **Amends:** [ADR-0027](ADR-0027-signtool-trust-model.md) §7.2.1 item 8 (`Inherited ACEs are
  considered`), §7.2.3 (the `Inheritance` bullet), §7.2.4 (the `dangerous inherit-only ACE`
  fail-closed condition), and acceptance test 13 (`A dangerous inherit-only ACE on a directory
  fails`)
- **Related:** [SECURITY_MODEL.md](../SECURITY_MODEL.md),
  [phases/V1_1_ACL_INHERITANCE_REMEDIATION.md](../phases/V1_1_ACL_INHERITANCE_REMEDIATION.md),
  [phases/V1_1_WINDOWS_TRUST_VALIDATION.md](../phases/V1_1_WINDOWS_TRUST_VALIDATION.md),
  [phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md](../phases/V1_1_WINDOWS_CI_FAILURE_REMEDIATION.md),
  [platform/windows_trust.py](../../src/release_doctor/platform/windows_trust.py)

> **Status and authority.** ADR-0027 remains **Accepted**. This amendment is **Accepted** as
> of 2026-12-13 and authorizes only the inheritance-aware ACL evaluation described in §6. It
> preserves every ADR-0027 objective and every other fail-closed condition. It does **not**
> authorize Increment 2, a publisher-identity claim, an interim or environment-gated SignTool
> execution mode, a report-schema change, or a release. There is **no blanket `CREATOR
> OWNER`/`OWNER RIGHTS` exemption**: those SIDs are placeholders, never trusted trustees.

## 1. Context

The first native Windows CI execution of ADR-0027 Increment 1 (GitHub Actions run
`48995275868`, commit `ab153cf005c683334bd8fbe6134475bca89598bb`, Python 3.11, 3.12, and
3.13) failed these two native tests:

- `tests/windows/test_increment1_native.py::test_system32_acl_passes`
- `tests/windows/test_increment1_native.py::test_program_files_acl_passes`

Both report `S-1-3-0` in the sanitized ACL diagnostics. `S-1-3-0` is the well-known
`CREATOR OWNER` placeholder SID. The rejected ACE has the shape:

```text
CREATOR OWNER:(OI)(CI)(IO)(F)
```

That is an access-allowed ACE whose trustee is `CREATOR OWNER`, with `OBJECT_INHERIT_ACE`
(`OI`), `CONTAINER_INHERIT_ACE` (`CI`), `INHERIT_ONLY_ACE` (`IO`), and an `F` (file
all-access) mask. Windows creates it on standard installation roots such as `C:\Program
Files` and `C:\Windows\System32` (inherited from `C:\Windows`).

ADR-0027 §7.2.3 currently says: "for directories, a dangerous `INHERIT_ONLY_ACE` for an
untrusted principal is a failure because it can propagate to children." The implemented
evaluator follows that text, so a stock Windows installation root is rejected. ADR-0027
§7.2.4 also lists "a dangerous inherit-only ACE can propagate to the executable" as a
fail-closed condition.

The policy is conservative and fail-closed, which is correct as a default. The question is
whether the current interpretation matches Windows effective-access semantics closely enough
to keep trusted OS installation roots usable without opening a child-creation path for an
untrusted principal.

## 2. Investigation — Windows semantics

Sources: Microsoft Learn, [Well-known SIDs](https://learn.microsoft.com/en-us/windows/win32/secauthz/well-known-sids),
[ACE Inheritance Rules](https://learn.microsoft.com/en-us/windows/win32/secauthz/ace-inheritance-rules),
[File Security and Access Rights](https://learn.microsoft.com/en-us/windows/win32/fileio/file-security-and-access-rights),
[How AccessCheck Works](https://learn.microsoft.com/en-us/windows/win32/secauthz/how-dacls-control-access-to-an-object).

### 2.1 Does an `INHERIT_ONLY` ACE grant access to the directory containing it?

No. `INHERIT_ONLY_ACE` means the ACE is not an effective ACE on the object that stores it.
It is inherited by child objects, where it becomes effective according to its container and
object inheritance flags. Microsoft's File Security documentation distinguishes "effective
ACEs" that control access to the object from "inherit-only ACEs" that do not. On the parent
directory itself, the ACE grants nothing.

### 2.2 When does Windows replace `CREATOR OWNER` with the creator's SID?

`CREATOR OWNER` (`S-1-3-0`) is a placeholder in an **inheritable** ACE. When the ACE is
inherited by a newly created child, the system replaces the placeholder with the SID of the
child's creator. It is not replaced on the parent, and it does not identify an existing
account on the parent's DACL.

Therefore a `CREATOR OWNER:(OI)(CI)(IO)(F)` ACE on `C:\Program Files` means: "a child created
under this directory is owned by whoever created it, and the inherited ACE gives that
creator full control of the child." It does not give every user full control of `C:\Program
Files`, and it does not by itself give any untrusted principal the right to create a child.

### 2.3 What rights must an untrusted principal possess to create a child file or directory?

For a directory object, the relevant access rights are:

| Operation | Access right on the parent directory | Win32 alias |
|---|---|---|
| Create a file in the directory | `FILE_WRITE_DATA` (`0x00000002`) | `FILE_ADD_FILE` |
| Create a subdirectory | `FILE_APPEND_DATA` (`0x00000004`) | `FILE_ADD_SUBDIRECTORY` |
| Delete or replace a child | `FILE_DELETE_CHILD` (`0x00000040`) | — |
| Change the directory DACL / owner | `WRITE_DAC`, `WRITE_OWNER` | — |
| Delete the directory itself | `DELETE` | — |
| Traverse the directory | `FILE_TRAVERSE` / `FILE_EXECUTE` | — |

A principal that has none of the write-equivalent rights above cannot create, rename,
replace, or delete children of that directory through normal access checking. Privileged
accounts can bypass ordinary ACL checks through `SeRestorePrivilege` or backup semantics, but
those are trusted principals and outside the untrusted-principal threat model.

### 2.4 Can the parent's ACL prevent an untrusted principal from creating children?

Yes. If the parent grants no `FILE_ADD_FILE` and no `FILE_ADD_SUBDIRECTORY` to an untrusted
principal, that principal cannot create children there. A `CREATOR OWNER` inherited ACE
cannot be exercised because the untrusted principal never becomes a creator in that
directory. Microsoft's File Security documentation also states that, by default, the parent
security descriptor is **not** used to authorize access to an existing child; the parent's
role is limited to inheritance and to `FILE_DELETE_CHILD` (delete/replace of a child).

### 2.5 How should current-directory permissions and inherited child permissions be evaluated separately?

The auditor should evaluate two distinct claims:

1. **Directory claim (current object):** no untrusted principal may have write-equivalent
   rights on the directory itself, including `FILE_ADD_FILE`, `FILE_ADD_SUBDIRECTORY`,
   `FILE_DELETE_CHILD`, `DELETE`, `WRITE_DAC`, `WRITE_OWNER`, and the generic write/all
   masks. An `INHERIT_ONLY` ACE is excluded from this claim.
2. **Propagation claim (children):** for each child on the trusted path (and for the existing
   executable), inspect the child's own effective DACL. A dangerous ACE inherited from the
   parent is then evaluated on the child, where it is no longer inherit-only. The
   `CREATOR OWNER` placeholder has already been replaced by the child's creator SID on the
   child's DACL.

The propagation claim is not a reason to reject the parent. It is a reason to reject a
child whose effective DACL, owner, or identity is unsafe.

### 2.6 How should an existing child owned by an untrusted creator be rejected?

Directly: inspect the child's owner and DACL as its own object. If the child's owner is an
untrusted principal, reject it. This is required because Windows grants an object's owner
implicit `READ_CONTROL` and `WRITE_DAC` and the owner can take further control of the object;
the `OWNER RIGHTS` SID exists to override those implicit owner rights. It also covers the
case where a `CREATOR OWNER` ACE was materialized on the child and granted dangerous rights
to an untrusted creator.

The current evaluator already rejects an untrusted owner for every object in
`inspect_acl_chain`, so this stays unchanged under either option.

### 2.7 Can `AccessCheck` or `AuthzAccessCheck` provide more accurate evidence?

`AccessCheck` needs a token for a representative untrusted principal. The auditor does not
have such a token; using its own token is not representative. `AuthzAccessCheck` with
`AuthzInitializeContextFromSid` can check one SID, optionally with
`AUTHZ_SKIP_TOKEN_GROUPS`; that is useful as a cross-check for a specific concrete SID, but
it does not model group membership, logon-session SIDs, or privileges unless those are
supplied. Microsoft also documents that `GetEffectiveRightsFromAcl` ignores implicit owner
rights, privileges, and logon-session groups. These APIs are therefore **cross-checks**, not
the primary gate; the deterministic ACE enumeration remains the primary evidence.

### 2.8 How can the implementation remain fail-closed when effective rights cannot be established?

Keep the existing fail-closed set: missing/NULL/defaulted DACL, unsupported or conditional
ACE types, unresolved trustees, unavailable security descriptor or volume facts, reparse
points, hard links, and API failure. For this amendment specifically:

- reject any ACE whose inheritance semantics cannot be determined;
- reject a directory that grants child-creation, replacement, deletion, DACL, or owner
  rights to an untrusted principal;
- reject an existing child whose owner or effective DACL is unsafe;
- reject if the object is not a fixed NTFS volume with persistent ACLs.

The amendment narrows **one** over-rejection (a harmless inherit-only ACE on the parent); it
does not relax the fail-closed set.

## 3. Options

### Option A — Retain strict rejection of all dangerous inherit-only ACEs

Keep ADR-0027 §7.2.3 exactly as written and accept that default Windows installation roots
may be unavailable. `SEC-006`–`SEC-010` remain `SKIPPED`/`CAPABILITY_UNAVAILABLE` for a
present signature on a standard Windows host. The native `test_system32_acl_passes` and
`test_program_files_acl_passes` tests would have to be reclassified as expected rejections.

- **Pros:** no policy change; the most conservative reading; zero risk of a new false pass;
  no new inheritance reasoning to verify.
- **Cons:** SignTool can never be found on a default Windows installation, so Increment 2's
  publisher identity can never be established on a normal host. The tool cannot distinguish
  "hardened installation root" from "stock Windows", which contradicts the purpose of
  anchoring discovery to OS-known Program Files.
- **Security impact:** no weakening, but the feature is unusable on the platform it targets.

### Option B — Evaluate ACEs by Windows inheritance and effective-access semantics

Amend §7.2.3/§7.2.4 so that:

- an `INHERIT_ONLY_ACE` on a directory is **not** evaluated against the directory object;
- `CREATOR OWNER`/`OWNER RIGHTS` inherit-only ACEs are evaluated where they become
  effective (on children), not on the parent;
- the directory is rejected if an untrusted principal has `FILE_ADD_FILE`,
  `FILE_ADD_SUBDIRECTORY`, `FILE_DELETE_CHILD`, `DELETE`, `WRITE_DAC`, `WRITE_OWNER`, or
  another write-equivalent right;
- every existing child on the trusted path (including the executable) is inspected as its
  own object and rejected if its owner or effective DACL is unsafe;
- unresolved or unsupported semantics remain fail-closed.

- **Pros:** matches documented Windows behavior; keeps default installation roots usable;
  keeps the untrusted-child-creation boundary; the child-object check closes the
  `CREATOR OWNER` materialization path.
- **Cons:** requires careful implementation and new regression coverage; the auditor must
  inspect children rather than relying on a single parent verdict; a parent ACL changed
  after the check still invalidates the result (already a documented point-in-time
  limitation).
- **Security impact:** a deliberate, scoped reduction of over-rejection. No new allow path
  for child creation, deletion, DACL, or owner rights by an untrusted principal. Residual
  risk is bounded by the child-object inspection and the existing reparse/hard-link/volume
  checks.

## 4. Security analysis

| Threat | Option A | Option B |
|---|---|---|
| Untrusted user writes to Program Files | Rejected (whole root unusable) | Rejected by directory claim (no `FILE_ADD_FILE`/`FILE_ADD_SUBDIRECTORY`) |
| Untrusted user creates a child, then receives `CREATOR OWNER` full control | Not reachable (root rejected) | Rejected by directory claim (no creation right); if a creation right exists, rejected |
| Untrusted user deletes/replaces a child | Not reachable | Rejected by `FILE_DELETE_CHILD` directory claim and/or child owner/DACL check |
| Untrusted user owns an existing child | Rejected | Rejected by child-owner check (unchanged) |
| Unknown/conditional ACE semantics | Rejected | Rejected (unchanged) |
| DACL changes after the check | Point-in-time limitation | Point-in-time limitation (unchanged) |
| Hard link / reparse / non-NTFS | Rejected | Rejected (unchanged) |

Option B does not accept `CREATOR OWNER` as a trusted trustee. It changes only **where** the
ACE is evaluated. `CREATOR OWNER` on a child that materializes to an untrusted creator remains
a failure through the child-object owner/DACL check.

## 5. Decision

**Option B was selected by the owner on 2026-12-13.** Option A would keep the strongest
possible rule but makes ADR-0027 Increment 1 and Increment 2 unusable on the default Windows
installation roots the design explicitly targets. Option B preserves the security claim:
untrusted principals still cannot create, replace, or delete children, and existing children
are inspected directly on their own effective DACL and owner.

Option A was rejected because it would require reclassifying the stock Program Files and
System32 roots as expected failures, permanently blocking publisher-identity work on a normal
Windows host. Option B was accepted with the explicit condition that every existing child on
the trusted path is inspected and that a `CREATOR OWNER`/`OWNER RIGHTS` ACE is never treated
as a trusted trustee or blanket exemption.

The accepted implementation is `evaluate_acl` in
[platform/windows_trust.py](../../src/release_doctor/platform/windows_trust.py) plus the
existing per-component `inspect_acl_chain` calls in
[parsing/authenticode.py](../../src/release_doctor/parsing/authenticode.py).

## 6. Accepted normative changes

Replace the `Inheritance` bullet in ADR-0027 §7.2.3 with:

> **Inheritance:** evaluate each object against its own effective DACL. An
> `INHERIT_ONLY_ACE` does not control access to the object that stores it; it is evaluated
> when it becomes effective on a child. For a directory, reject an allow ACE that grants an
> untrusted principal `FILE_WRITE_DATA`/`FILE_ADD_FILE`, `FILE_APPEND_DATA`/
> `FILE_ADD_SUBDIRECTORY`, `FILE_DELETE_CHILD`, `DELETE`, `WRITE_DAC`, `WRITE_OWNER`, or
> another write-equivalent right. `CREATOR OWNER` and `OWNER RIGHTS` are placeholders, not
> trusted trustees: their materialized effect is evaluated on the child, and an existing
> child with an untrusted owner is a failure.

Replace the inherit-only condition in §7.2.4 with:

> - a dangerous ACE that applies to the object itself (not inherit-only) is granted to an
>   untrusted principal;
> - an existing child on the trusted path has an untrusted owner or a dangerous effective
>   ACE;
> - inheritance or effective-access semantics cannot be determined.

Acceptance test 13 becomes: "A dangerous inherit-only ACE on a directory is rejected when it
also grants an untrusted principal child-creation rights; a harmless inherit-only
`CREATOR OWNER` ACE with no untrusted child-creation rights does not reject the directory."

### 6.1 Implementation rules derived from the decision

1. **Current-object claim.** Only non-`INHERIT_ONLY` allow ACEs are evaluated against the
   object. A dangerous one for an untrusted principal is a failure. If it includes
   `FILE_ADD_FILE`, `FILE_ADD_SUBDIRECTORY`, or `FILE_DELETE_CHILD` on a directory, the
   failure says the principal can create or replace children.
2. **Child-propagation claim.** An `INHERIT_ONLY` ACE is never a reason to reject the object
   that stores it. It is evaluated on the child, where the inherited ACE is no longer
   inherit-only, because every child component on the trusted path is inspected by
   `inspect_acl_chain`.
3. **Unresolved inheritance.** A dangerous inherit-only allow ACE with no object- or
   container-inherit flag cannot reach any child; because that is a malformed/unresolved ACE
   form, it fails closed rather than being silently ignored.
4. **`CREATOR OWNER` / `OWNER RIGHTS`.** Never added to the trusted SID set. On the parent
   they are inherit-only placeholders; on an existing child the materialized owner and DACL
   are evaluated normally, and an untrusted owner is a failure.

> **Implementation clarification (2026-12-14).** `OWNER RIGHTS` (`S-1-3-4`) is resolved
> contextually against the owner of the descriptor being evaluated. The owner's identity and
> trust are validated before any ACE, so an effective or materialized `OWNER RIGHTS` ACE names
> an already-trusted principal and is redundant; it is not a global trust entry and cannot
> make an untrusted owner pass. `CREATOR OWNER` (`S-1-3-0`) denotes a future child's creator,
> has no resolvable identity on the inspected object, and remains fail-closed. This is the
> implementation of item 4, not a change to ADR-0027's policy or to this amendment's
> normative rules. See
> [V1_1_POST_CI_REMEDIATION_2](../phases/V1_1_POST_CI_REMEDIATION_2.md).
5. **Generic rights.** `GENERIC_ALL`, `GENERIC_WRITE`, `GENERIC_READ`, and `GENERIC_EXECUTE`
   are expanded to their concrete file-right mappings before the danger test.
6. **Unchanged fail-closed set.** NULL/missing/defaulted DACL, unsupported/conditional ACEs,
   unavailable descriptor or volume facts, non-fixed or non-NTFS volume, reparse point, hard
   link, unresolved trusted SIDs, and API failure all still fail.

## 7. Regression cases (implemented)

`tests/unit/platform/test_windows_trust.py` contains the host-independent cases below and
they all pass under Option B. The three cases that were strict `xfail` under the proposal are
now normal passing tests. No case was converted to a skip, and no expected result was changed
without the evaluator change it exercises.

| Case | Result under Option B |
|---|---|
| Standard Program Files ACL (`CREATOR OWNER:(OI)(CI)(IO)(F)`) | accept |
| Standard System32 ACL | accept |
| Inherit-only `CREATOR OWNER` with no untrusted child-creation rights | accept |
| Inherit-only `OWNER RIGHTS` with no untrusted child-creation rights | accept |
| `CREATOR OWNER` + untrusted `FILE_ADD_FILE` | reject |
| `CREATOR OWNER` + untrusted `FILE_ADD_SUBDIRECTORY` | reject |
| Untrusted `FILE_ADD_SUBDIRECTORY` | reject |
| Direct `Everyone` write on a directory | reject |
| `FILE_DELETE_CHILD` on a directory | reject |
| Inheritable dangerous ACE without creation rights (OI/OI+IO, CI/CI+IO) | accept |
| `NO_PROPAGATE_INHERIT` on the parent | accept |
| `NO_PROPAGATE_INHERIT` materialized on a child | reject |
| Dangerous allow ACE explicit vs inherited | reject both |
| Deny ACE in the same DACL | still reject the allow ACE |
| `GENERIC_ALL` / `GENERIC_WRITE` | dangerous |
| `GENERIC_READ` / `GENERIC_EXECUTE` | not dangerous |
| `GENERIC_ALL` on a directory | reject as child creation |
| Broad principals (Everyone, Users, Authenticated Users, Anonymous Logon) | reject |
| Unsupported ACE / unresolved trusted principals | reject |
| Existing child with a trusted owner | accept |
| Existing child with dangerous effective permissions | reject |
| Existing child with inherited dangerous ACE | reject |
| Existing child ACL unreadable | reject |
| Existing child with an untrusted owner | reject |

The two native Windows tests (`test_system32_acl_passes`, `test_program_files_acl_passes`)
remain real assertions, not skips. Additional native cases in
`tests/windows/test_increment1_native.py` cover the stock inherit-only `CREATOR OWNER` ACE,
harmless inherit-only grants, untrusted child creation, and existing-child owner/DACL checks.

## 8. Consequences

- **Accepted:** the inheritance-aware evaluator is implemented; the three former strict
  `xfail` cases are passing tests; the native install-root tests remain assertions; Windows
  CI must be re-run on 3.11–3.13 (Linux results are not Windows evidence).
- `PUBLISHER_IDENTITY_VERIFIED` stays `false`, `SIGNTOOL` stays unavailable, no SignTool
  process is launched, and Increment 2 remains blocked.
- Report schema `1.0`, package `1.0.0`, rule catalog `2026.12.5`, exit codes, and the skill
  pin are unchanged.

## 9. Evidence

- GitHub Actions run `48995275868`, commit
  `ab153cf005c683334bd8fbe6134475bca89598bb`, Windows jobs: `39 failed, 754 passed,
  11 skipped`; both native install-root tests reported `S-1-3-0`.
- Local Linux verification of the implemented evaluator: `55 passed` in
  `tests/unit/platform/test_windows_trust.py` (no xfail), and `802 passed, 42 skipped` for the
  full suite. The 42 skips are 37 Windows-native and 5 PowerShell (`pwsh` absent). Linux is
  not Windows evidence.
- Exact file, command, and per-case evidence is recorded in
  [phases/V1_1_ACL_INHERITANCE_REMEDIATION.md](../phases/V1_1_ACL_INHERITANCE_REMEDIATION.md).
