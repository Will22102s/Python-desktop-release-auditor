"""Windows ACL, volume, and file-identity checks for trusted host tools.

The pure evaluator in this module is host-independent and unit-testable. The
``WindowsSecurityBackend`` is the only part that calls Windows APIs; it uses
``ctypes`` and the standard library, never a third-party dependency (ADR-0011).

The evaluator is intentionally conservative. It rejects a NULL or defaulted
DACL, an untrusted owner, unsupported ACE forms, dangerous access for an
untrusted principal, non-fixed or non-ACL volumes, and files with multiple hard
links. Over-rejection is acceptable; a false pass is not (ADR-0027 §7.2).

Inheritance follows the Windows effective-access model (ADR-0027 Amendment 1):
an ``INHERIT_ONLY`` ACE does not grant access to the object that stores it. It
is evaluated where it becomes effective, on the child object, when the child is
inspected as its own entry. A directory is rejected when an untrusted principal
can create, replace, delete, re-permission, or take ownership of an object in
it; a harmless inheritable ACE alone is not a rejection.

``CREATOR OWNER`` (``S-1-3-0``) and ``OWNER RIGHTS`` (``S-1-3-4``) are security
principals, not ordinary trustees. Neither is ever added to the trusted SID
set and neither receives a blanket exemption. ``OWNER RIGHTS`` is resolved
contextually: on an object it denotes that object's owner, whose identity and
trust were already validated before any ACE was examined. A materialized
``OWNER RIGHTS`` ACE with a trusted owner is therefore redundant with ownership
and does not reject the object, while the same ACE over an untrusted owner
cannot rescue it. ``CREATOR OWNER`` denotes a future child's creator and has no
resolvable identity on the object being inspected, so it stays fail-closed.
"""

from __future__ import annotations

import contextlib
import ctypes
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, cast

# File access rights (WinNT.h). Values are stable ABI constants.
FILE_READ_DATA = 0x00000001
FILE_WRITE_DATA = 0x00000002
FILE_APPEND_DATA = 0x00000004
FILE_READ_EA = 0x00000008
FILE_WRITE_EA = 0x00000010
FILE_EXECUTE = 0x00000020
FILE_DELETE_CHILD = 0x00000040
FILE_READ_ATTRIBUTES = 0x00000080
FILE_WRITE_ATTRIBUTES = 0x00000100
DELETE = 0x00010000
READ_CONTROL = 0x00020000
WRITE_DAC = 0x00040000
WRITE_OWNER = 0x00080000
SYNCHRONIZE = 0x00100000
GENERIC_ALL = 0x10000000
GENERIC_EXECUTE = 0x20000000
GENERIC_WRITE = 0x40000000
GENERIC_READ = 0x80000000

DANGEROUS_MASK = (
    FILE_WRITE_DATA
    | FILE_APPEND_DATA
    | FILE_WRITE_EA
    | FILE_WRITE_ATTRIBUTES
    | DELETE
    | WRITE_DAC
    | WRITE_OWNER
    | GENERIC_ALL
    | GENERIC_WRITE
)
DIRECTORY_DANGEROUS_MASK = DANGEROUS_MASK | FILE_DELETE_CHILD

# Rights that let an untrusted principal create, delete, or replace a child of
# a directory. ``FILE_WRITE_DATA`` is ``FILE_ADD_FILE`` and ``FILE_APPEND_DATA``
# is ``FILE_ADD_SUBDIRECTORY`` for a directory; ``FILE_DELETE_CHILD`` permits
# deleting or replacing an existing child.
CHILD_CREATION_MASK = FILE_WRITE_DATA | FILE_APPEND_DATA | FILE_DELETE_CHILD

# Generic rights map to the concrete file rights an object actually receives.
# The mapping is access-check-time state, not stored in the ACE, so the
# evaluator expands it before deciding whether a mask is dangerous.
_FILE_GENERIC_READ = (
    FILE_READ_DATA | FILE_READ_EA | FILE_READ_ATTRIBUTES | READ_CONTROL | SYNCHRONIZE
)
_FILE_GENERIC_WRITE = (
    FILE_WRITE_DATA
    | FILE_APPEND_DATA
    | FILE_WRITE_EA
    | FILE_WRITE_ATTRIBUTES
    | READ_CONTROL
    | SYNCHRONIZE
)
_FILE_GENERIC_EXECUTE = FILE_EXECUTE | FILE_READ_ATTRIBUTES | READ_CONTROL | SYNCHRONIZE
_FILE_ALL_ACCESS = 0x001F01FF

# File attributes and volume information.
FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
FILE_PERSISTENT_ACLS = 0x00000008
DRIVE_FIXED = 3

# ACE types and inheritance flags (WinNT.h ACE_HEADER.AceFlags).
ACCESS_ALLOWED_ACE_TYPE = 0
ACCESS_DENIED_ACE_TYPE = 1
OBJECT_INHERIT_ACE = 0x01
CONTAINER_INHERIT_ACE = 0x02
NO_PROPAGATE_INHERIT_ACE = 0x04
INHERIT_ONLY_ACE = 0x08
INHERITED_ACE = 0x10
_INHERITANCE_FLAGS = OBJECT_INHERIT_ACE | CONTAINER_INHERIT_ACE

# Security descriptor control flags.
SE_DACL_PRESENT = 0x0004
SE_DACL_DEFAULTED = 0x0008
SE_DACL_PROTECTED = 0x1000

# Security information and object type.
OWNER_SECURITY_INFORMATION = 0x00000001
DACL_SECURITY_INFORMATION = 0x00000004
SE_FILE_OBJECT = 1
ACL_SIZE_INFORMATION_CLASS = 2

# Share and open flags for a metadata-only handle.
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
FILE_SHARE_DELETE = 0x00000004
OPEN_EXISTING = 3
FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

TRUSTED_ACCOUNT_NAMES = (
    "NT AUTHORITY\\SYSTEM",
    "BUILTIN\\Administrators",
    "NT SERVICE\\TrustedInstaller",
)

# Security principals whose meaning depends on the security descriptor being
# evaluated (WinNT.h WELL_KNOWN_SID_TYPE). They are never trusted by name.
CREATOR_OWNER_SID = "S-1-3-0"
OWNER_RIGHTS_SID = "S-1-3-4"


@dataclass(frozen=True, slots=True)
class AceRecord:
    """A normalized discretionary ACE.

    ``ace_flags`` preserves the raw inheritance flags. ``inherit_only`` is the
    evaluator's view of ``INHERIT_ONLY_ACE``: the ACE is not effective on the
    object that stores it, but it can be inherited by a child. The object/ and
    container-inherit bits decide whether the ACE can reach a child at all.
    """

    ace_type: str  # "allow" | "deny" | "unsupported"
    mask: int
    sid: str
    inherit_only: bool
    inherited: bool
    ace_flags: int = 0


@dataclass(frozen=True, slots=True)
class SecurityDescriptorRecord:
    """The parts of a security descriptor the evaluator needs."""

    owner_sid: str | None
    dacl_present: bool
    dacl_null: bool
    dacl_defaulted: bool
    dacl_protected: bool
    aces: tuple[AceRecord, ...]
    unsupported_ace: bool


@dataclass(frozen=True, slots=True)
class VolumeRecord:
    """Volume facts for one path."""

    drive_type: int
    filesystem_flags: int
    filesystem_name: str


@dataclass(frozen=True, slots=True)
class FileRecord:
    """File identity and link facts for one path."""

    link_count: int
    volume_serial: int
    file_index: int
    attributes: int


@dataclass(frozen=True, slots=True)
class AclDecision:
    """The result of an ACL chain inspection."""

    ok: bool
    reason: str


class SecurityBackend(Protocol):
    """The Windows API surface the evaluator depends on."""

    def volume_info(self, path: Path) -> VolumeRecord | None: ...

    def security_descriptor(self, path: Path) -> SecurityDescriptorRecord | None: ...

    def file_info(self, path: Path) -> FileRecord | None: ...

    def resolve_account_sid(self, name: str) -> str | None: ...


def _expand_generic_rights(mask: int) -> int:
    """Expand generic access bits to the concrete file rights they map to."""
    expanded = mask
    if mask & GENERIC_ALL:
        expanded |= _FILE_ALL_ACCESS
    if mask & GENERIC_WRITE:
        expanded |= _FILE_GENERIC_WRITE
    if mask & GENERIC_READ:
        expanded |= _FILE_GENERIC_READ
    if mask & GENERIC_EXECUTE:
        expanded |= _FILE_GENERIC_EXECUTE
    return expanded


def _grants(mask: int, dangerous: int) -> bool:
    """Return whether ``mask`` grants any right in ``dangerous``."""
    return bool(_expand_generic_rights(mask) & dangerous)


def _is_inheritable(ace: AceRecord) -> bool:
    """Return whether an ACE can be inherited by a child object."""
    return bool(ace.ace_flags & _INHERITANCE_FLAGS)


def _trustee_is_trusted(
    ace: AceRecord,
    owner_sid: str | None,
    trusted_sids: frozenset[str],
) -> bool:
    """Resolve an ACE trustee without ever trusting a placeholder globally.

    * ``OWNER RIGHTS`` (``S-1-3-4``) is the current object's owner. The owner is
      checked against ``trusted_sids`` before this function is reached, so an
      OWNER RIGHTS ACE can only be trusted when the actual owner is trusted.
      It can never make an untrusted owner pass.
    * ``CREATOR OWNER`` (``S-1-3-0``) is the creator of a future child. The
      inspected object has no such identity, so it remains unresolved and is
      not trusted here; its dangerous inheritance is handled fail-closed by the
      caller.
    * Any other SID is trusted only when it is in ``trusted_sids``.
    """
    if ace.sid == OWNER_RIGHTS_SID:
        return owner_sid is not None and owner_sid in trusted_sids
    if ace.sid == CREATOR_OWNER_SID:
        return False
    return ace.sid in trusted_sids


def evaluate_acl(
    descriptor: SecurityDescriptorRecord | None,
    volume: VolumeRecord | None,
    file: FileRecord | None,
    *,
    trusted_sids: frozenset[str],
    directory: bool,
) -> AclDecision:
    """Evaluate one object's ACL against the accepted trust policy.

    The object claim and the propagation claim are separate:

    * an ACE that applies to the object (not ``INHERIT_ONLY``) is evaluated
      here; a dangerous allow ACE for an untrusted principal is a failure;
    * an ``INHERIT_ONLY`` ACE grants nothing on this object. It matters only if
      an untrusted principal can create or replace a child here, which is
      already a failure through :data:`CHILD_CREATION_MASK`. An existing child
      is inspected as its own object by :func:`inspect_acl_chain`, where the
      inherited ACE is no longer ``INHERIT_ONLY``.

    The evaluator does not attempt to resolve deny-ACE precedence. A dangerous
    allow ACE for an untrusted principal is a failure even if a deny ACE might
    override it; this is deliberately conservative.
    """
    if volume is None:
        return AclDecision(False, "volume information unavailable")
    if volume.drive_type != DRIVE_FIXED:
        return AclDecision(False, "volume is not a fixed local volume")
    if not (volume.filesystem_flags & FILE_PERSISTENT_ACLS):
        return AclDecision(False, "filesystem does not enforce persistent ACLs")

    if descriptor is None:
        return AclDecision(False, "security descriptor unavailable")
    if not descriptor.dacl_present or descriptor.dacl_null:
        return AclDecision(False, "DACL is missing or NULL")
    if descriptor.dacl_defaulted:
        return AclDecision(False, "DACL is defaulted")
    if descriptor.unsupported_ace:
        return AclDecision(False, "unsupported ACE form")
    if not trusted_sids:
        return AclDecision(False, "trusted SIDs could not be resolved")
    if descriptor.owner_sid is None or descriptor.owner_sid not in trusted_sids:
        return AclDecision(False, "owner is not a trusted principal")

    if file is None:
        return AclDecision(False, "file information unavailable")
    if file.attributes & FILE_ATTRIBUTE_REPARSE_POINT:
        return AclDecision(False, "path is a reparse point")
    if file.link_count > 1:
        return AclDecision(False, "file has multiple hard links")

    dangerous = DIRECTORY_DANGEROUS_MASK if directory else DANGEROUS_MASK

    # 1. Access granted to this object. An inherit-only ACE is not an effective
    #    ACE here, so it cannot reject the object merely because its mask is
    #    dangerous (ADR-0027 Amendment 1 §6).
    for ace in descriptor.aces:
        if ace.ace_type != "allow" or ace.inherit_only:
            continue
        if _trustee_is_trusted(ace, descriptor.owner_sid, trusted_sids):
            continue
        if not _grants(ace.mask, dangerous):
            continue
        if directory and _grants(ace.mask, CHILD_CREATION_MASK):
            return AclDecision(
                False,
                f"untrusted principal can create or replace child objects: {ace.sid}",
            )
        return AclDecision(False, f"untrusted principal has write-equivalent access: {ace.sid}")

    # 2. Inherited permissions for future children. A dangerous inheritable ACE
    #    is only reachable when an untrusted principal can create or replace a
    #    child of this directory, and that condition is the object claim above.
    #    If execution reaches here, no untrusted principal has creation or
    #    replacement rights. The ACE is still evaluated on each existing child
    #    by ``inspect_acl_chain``. An inherit-only ACE with no inheritance flag
    #    cannot be inherited at all; its semantics are unresolved, so a
    #    dangerous one fails closed instead of being silently ignored.
    if directory:
        for ace in descriptor.aces:
            if ace.ace_type != "allow" or not ace.inherit_only:
                continue
            if _trustee_is_trusted(ace, descriptor.owner_sid, trusted_sids):
                continue
            if not _grants(ace.mask, dangerous):
                continue
            if not _is_inheritable(ace):
                return AclDecision(
                    False,
                    "inherit-only ACE has no inheritance flags",
                )

    return AclDecision(True, "acl-ok")


def resolve_trusted_sids(backend: SecurityBackend) -> frozenset[str]:
    """Resolve the trusted principals by name; empty means fail closed."""
    return frozenset(
        sid
        for name in TRUSTED_ACCOUNT_NAMES
        if (sid := backend.resolve_account_sid(name)) is not None
    )


def inspect_acl_chain(
    entries: Sequence[tuple[Path, bool]],
    backend: SecurityBackend,
    *,
    trusted_sids: frozenset[str] | None = None,
) -> AclDecision:
    """Inspect every ``(path, is_directory)`` entry in order.

    Each entry is evaluated as its own object with its own owner, DACL, volume,
    and file identity. Inheritance is therefore resolved from the actual child
    security descriptor, never inferred from the parent's ACE list. The caller
    is responsible for supplying every component of the trusted path, including
    the executable, in order.
    """
    resolved_sids = trusted_sids if trusted_sids is not None else resolve_trusted_sids(backend)
    for path, is_directory in entries:
        decision = evaluate_acl(
            backend.security_descriptor(path),
            backend.volume_info(path),
            backend.file_info(path),
            trusted_sids=resolved_sids,
            directory=is_directory,
        )
        if not decision.ok:
            return AclDecision(False, f"{path.name}: {decision.reason}")
    return AclDecision(True, "acl-ok")


# --- ctypes structures -------------------------------------------------------


class _AclSizeInformation(ctypes.Structure):
    _fields_ = [
        ("AceCount", ctypes.c_uint32),
        ("AclBytesInUse", ctypes.c_uint32),
        ("AclBytesFree", ctypes.c_uint32),
    ]


class _AceHeader(ctypes.Structure):
    _fields_ = [
        ("AceType", ctypes.c_ubyte),
        ("AceFlags", ctypes.c_ubyte),
        ("AceSize", ctypes.c_uint16),
    ]


class _AccessAllowedAce(ctypes.Structure):
    _fields_ = [
        ("Header", _AceHeader),
        ("Mask", ctypes.c_uint32),
        ("SidStart", ctypes.c_uint32),
    ]


class _FileTime(ctypes.Structure):
    _fields_ = [
        ("dwLowDateTime", ctypes.c_uint32),
        ("dwHighDateTime", ctypes.c_uint32),
    ]


class _ByHandleFileInformation(ctypes.Structure):
    _fields_ = [
        ("dwFileAttributes", ctypes.c_uint32),
        ("ftCreationTime", _FileTime),
        ("ftLastAccessTime", _FileTime),
        ("ftLastWriteTime", _FileTime),
        ("dwVolumeSerialNumber", ctypes.c_uint32),
        ("nFileSizeHigh", ctypes.c_uint32),
        ("nFileSizeLow", ctypes.c_uint32),
        ("nNumberOfLinks", ctypes.c_uint32),
        ("nFileIndexHigh", ctypes.c_uint32),
        ("nFileIndexLow", ctypes.c_uint32),
    ]


_SID_OFFSET = ctypes.sizeof(_AceHeader) + ctypes.sizeof(ctypes.c_uint32)


def _windll(name: str) -> Any | None:
    if os.name != "nt":
        return None
    windll = getattr(ctypes, "windll", None)
    if windll is None:
        return None
    try:
        return getattr(windll, name)
    except (AttributeError, OSError):
        return None


class WindowsSecurityBackend:
    """ctypes implementation of :class:`SecurityBackend`.

    Construction fails on a non-Windows host. Every query returns ``None`` on an
    API failure so the evaluator can fail closed.
    """

    def __init__(self) -> None:
        if os.name != "nt":
            raise RuntimeError("WindowsSecurityBackend requires a Windows host")
        kernel32 = _windll("kernel32")
        advapi32 = _windll("advapi32")
        if kernel32 is None or advapi32 is None:
            raise RuntimeError("Windows security APIs are unavailable")
        self._kernel32: Any = kernel32
        self._advapi32: Any = advapi32
        try:
            self._configure_prototypes()
        except (AttributeError, OSError) as exc:
            raise RuntimeError("Windows security APIs are unavailable") from exc

    def _configure_prototypes(self) -> None:
        self._advapi32.GetNamedSecurityInfoW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_int,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        self._advapi32.GetNamedSecurityInfoW.restype = ctypes.c_uint32
        self._advapi32.GetSecurityDescriptorControl.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint16),
            ctypes.POINTER(ctypes.c_uint32),
        ]
        self._advapi32.GetSecurityDescriptorControl.restype = ctypes.c_int
        self._advapi32.GetSecurityDescriptorDacl.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(ctypes.c_int),
        ]
        self._advapi32.GetSecurityDescriptorDacl.restype = ctypes.c_int
        self._advapi32.GetAclInformation.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_int,
        ]
        self._advapi32.GetAclInformation.restype = ctypes.c_int
        self._advapi32.GetAce.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        self._advapi32.GetAce.restype = ctypes.c_int
        self._advapi32.ConvertSidToStringSidW.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_wchar_p),
        ]
        self._advapi32.ConvertSidToStringSidW.restype = ctypes.c_int
        self._advapi32.LookupAccountNameW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_wchar_p,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_int),
        ]
        self._advapi32.LookupAccountNameW.restype = ctypes.c_int
        self._kernel32.GetDriveTypeW.argtypes = [ctypes.c_wchar_p]
        self._kernel32.GetDriveTypeW.restype = ctypes.c_uint32
        self._kernel32.GetVolumeInformationW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.c_wchar_p,
            ctypes.c_uint32,
        ]
        self._kernel32.GetVolumeInformationW.restype = ctypes.c_int
        self._kernel32.CreateFileW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        ]
        self._kernel32.CreateFileW.restype = ctypes.c_void_p
        self._kernel32.GetFileInformationByHandle.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_ByHandleFileInformation),
        ]
        self._kernel32.GetFileInformationByHandle.restype = ctypes.c_int
        self._kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        self._kernel32.CloseHandle.restype = ctypes.c_int
        self._kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        self._kernel32.LocalFree.restype = ctypes.c_void_p

    def volume_info(self, path: Path) -> VolumeRecord | None:
        root = _volume_root(path)
        if root is None:
            return None
        try:
            drive_type = int(self._kernel32.GetDriveTypeW(root))
            flags = ctypes.c_uint32()
            name = ctypes.create_unicode_buffer(256)
            ok = self._kernel32.GetVolumeInformationW(
                root,
                None,
                0,
                None,
                None,
                ctypes.byref(flags),
                name,
                256,
            )
        except (AttributeError, OSError, ValueError):
            return None
        if not ok:
            return None
        return VolumeRecord(
            drive_type=drive_type,
            filesystem_flags=int(flags.value),
            filesystem_name=name.value,
        )

    def security_descriptor(self, path: Path) -> SecurityDescriptorRecord | None:
        owner = ctypes.c_void_p()
        dacl = ctypes.c_void_p()
        descriptor = ctypes.c_void_p()
        try:
            result = self._advapi32.GetNamedSecurityInfoW(
                str(path),
                SE_FILE_OBJECT,
                OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
                ctypes.byref(owner),
                None,
                ctypes.byref(dacl),
                None,
                ctypes.byref(descriptor),
            )
        except (AttributeError, OSError, ValueError):
            return None
        if result != 0 or not descriptor.value:
            return None
        try:
            return self._read_descriptor(descriptor, owner)
        finally:
            with contextlib.suppress(AttributeError, OSError):
                self._kernel32.LocalFree(descriptor)

    def _read_descriptor(
        self,
        descriptor: ctypes.c_void_p,
        owner: ctypes.c_void_p,
    ) -> SecurityDescriptorRecord | None:
        control = ctypes.c_uint16()
        revision = ctypes.c_uint32()
        if not self._advapi32.GetSecurityDescriptorControl(
            descriptor, ctypes.byref(control), ctypes.byref(revision)
        ):
            return None

        present = ctypes.c_int()
        dacl_ptr = ctypes.c_void_p()
        defaulted = ctypes.c_int()
        if not self._advapi32.GetSecurityDescriptorDacl(
            descriptor,
            ctypes.byref(present),
            ctypes.byref(dacl_ptr),
            ctypes.byref(defaulted),
        ):
            return None

        owner_sid = self._sid_to_string(owner) if owner.value else None
        aces: list[AceRecord] = []
        unsupported = False
        dacl_null = bool(present.value) and not dacl_ptr.value
        if present.value and dacl_ptr.value:
            size_info = _AclSizeInformation()
            if not self._advapi32.GetAclInformation(
                dacl_ptr,
                ctypes.byref(size_info),
                ctypes.sizeof(size_info),
                ACL_SIZE_INFORMATION_CLASS,
            ):
                return None
            ace_count = int(cast(Any, size_info).AceCount)
            for index in range(ace_count):
                ace_ptr = ctypes.c_void_p()
                if not self._advapi32.GetAce(dacl_ptr, index, ctypes.byref(ace_ptr)):
                    return None
                ace = ctypes.cast(ace_ptr, ctypes.POINTER(_AceHeader)).contents
                ace_type = int(cast(Any, ace).AceType)
                ace_flags = int(cast(Any, ace).AceFlags)
                if ace_type not in (ACCESS_ALLOWED_ACE_TYPE, ACCESS_DENIED_ACE_TYPE):
                    unsupported = True
                    continue
                allowed = ctypes.cast(ace_ptr, ctypes.POINTER(_AccessAllowedAce)).contents
                sid_ptr = ctypes.c_void_p(ctypes.addressof(allowed) + _SID_OFFSET)
                sid = self._sid_to_string(sid_ptr)
                if sid is None:
                    unsupported = True
                    continue
                aces.append(
                    AceRecord(
                        ace_type=("allow" if ace_type == ACCESS_ALLOWED_ACE_TYPE else "deny"),
                        mask=int(cast(Any, allowed).Mask),
                        sid=sid,
                        inherit_only=bool(ace_flags & INHERIT_ONLY_ACE),
                        inherited=bool(ace_flags & INHERITED_ACE),
                        ace_flags=ace_flags,
                    )
                )

        return SecurityDescriptorRecord(
            owner_sid=owner_sid,
            dacl_present=bool(present.value),
            dacl_null=dacl_null,
            dacl_defaulted=bool(defaulted.value or (int(control.value) & SE_DACL_DEFAULTED)),
            dacl_protected=bool(int(control.value) & SE_DACL_PROTECTED),
            aces=tuple(aces),
            unsupported_ace=unsupported,
        )

    def file_info(self, path: Path) -> FileRecord | None:
        try:
            handle = self._kernel32.CreateFileW(
                str(path),
                0,
                FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                None,
                OPEN_EXISTING,
                FILE_FLAG_BACKUP_SEMANTICS | FILE_FLAG_OPEN_REPARSE_POINT,
                None,
            )
        except (AttributeError, OSError, ValueError):
            return None
        if handle in (None, INVALID_HANDLE_VALUE):
            return None
        try:
            info = _ByHandleFileInformation()
            if not self._kernel32.GetFileInformationByHandle(handle, ctypes.byref(info)):
                return None
            raw = cast(Any, info)
            return FileRecord(
                link_count=int(raw.nNumberOfLinks),
                volume_serial=int(raw.dwVolumeSerialNumber),
                file_index=(int(raw.nFileIndexHigh) << 32) | int(raw.nFileIndexLow),
                attributes=int(raw.dwFileAttributes),
            )
        finally:
            with contextlib.suppress(AttributeError, OSError):
                self._kernel32.CloseHandle(handle)

    def resolve_account_sid(self, name: str) -> str | None:
        sid_size = ctypes.c_uint32(0)
        domain_size = ctypes.c_uint32(0)
        use = ctypes.c_int()
        try:
            self._advapi32.LookupAccountNameW(
                None,
                name,
                None,
                ctypes.byref(sid_size),
                None,
                ctypes.byref(domain_size),
                ctypes.byref(use),
            )
            if sid_size.value == 0:
                return None
            sid_buffer = ctypes.create_string_buffer(sid_size.value)
            domain_buffer = ctypes.create_unicode_buffer(domain_size.value)
            ok = self._advapi32.LookupAccountNameW(
                None,
                name,
                sid_buffer,
                ctypes.byref(sid_size),
                domain_buffer,
                ctypes.byref(domain_size),
                ctypes.byref(use),
            )
        except (AttributeError, OSError, ValueError):
            return None
        if not ok:
            return None
        return self._sid_to_string(ctypes.cast(sid_buffer, ctypes.c_void_p))

    def _sid_to_string(self, sid: ctypes.c_void_p) -> str | None:
        if not sid.value:
            return None
        string_ptr = ctypes.c_wchar_p()
        try:
            if not self._advapi32.ConvertSidToStringSidW(sid, ctypes.byref(string_ptr)):
                return None
        except (AttributeError, OSError, ValueError):
            return None
        try:
            return string_ptr.value
        finally:
            with contextlib.suppress(AttributeError, OSError):
                self._kernel32.LocalFree(ctypes.cast(string_ptr, ctypes.c_void_p))


def _volume_root(path: Path) -> str | None:
    drive, _ = os.path.splitdrive(str(path))
    if not drive:
        return None
    return drive + "\\"


def default_backend() -> SecurityBackend | None:
    """Return the native backend on Windows, otherwise ``None``."""
    if os.name != "nt":
        return None
    try:
        return WindowsSecurityBackend()
    except RuntimeError:
        return None


def acl_entries(paths: Iterable[tuple[Path, bool]]) -> tuple[tuple[Path, bool], ...]:
    """Materialize an ACL inspection plan."""
    return tuple(paths)
