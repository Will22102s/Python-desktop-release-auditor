"""Host-independent tests for the Windows ACL trust evaluator."""

from __future__ import annotations

from pathlib import Path

import pytest

from release_doctor.platform.windows_trust import (
    CONTAINER_INHERIT_ACE,
    CREATOR_OWNER_SID,
    DELETE,
    DRIVE_FIXED,
    FILE_APPEND_DATA,
    FILE_ATTRIBUTE_REPARSE_POINT,
    FILE_DELETE_CHILD,
    FILE_PERSISTENT_ACLS,
    FILE_WRITE_DATA,
    GENERIC_ALL,
    GENERIC_EXECUTE,
    GENERIC_READ,
    GENERIC_WRITE,
    INHERIT_ONLY_ACE,
    INHERITED_ACE,
    NO_PROPAGATE_INHERIT_ACE,
    OBJECT_INHERIT_ACE,
    OWNER_RIGHTS_SID,
    TRUSTED_ACCOUNT_NAMES,
    WRITE_DAC,
    WRITE_OWNER,
    AceRecord,
    FileRecord,
    SecurityDescriptorRecord,
    VolumeRecord,
    _trustee_is_trusted,
    evaluate_acl,
    inspect_acl_chain,
    resolve_trusted_sids,
)

_TRUSTED = frozenset({"S-1-5-18", "S-1-5-32-544", "S-1-5-80-0"})
_EVERYONE = "S-1-1-0"
_USERS = "S-1-5-32-545"


def _descriptor(
    *,
    aces: tuple[AceRecord, ...] = (),
    owner_sid: str = "S-1-5-18",
    dacl_present: bool = True,
    dacl_null: bool = False,
    dacl_defaulted: bool = False,
    unsupported_ace: bool = False,
) -> SecurityDescriptorRecord:
    return SecurityDescriptorRecord(
        owner_sid=owner_sid,
        dacl_present=dacl_present,
        dacl_null=dacl_null,
        dacl_defaulted=dacl_defaulted,
        dacl_protected=True,
        aces=aces,
        unsupported_ace=unsupported_ace,
    )


def _volume(
    *,
    drive_type: int = DRIVE_FIXED,
    filesystem_flags: int = FILE_PERSISTENT_ACLS,
) -> VolumeRecord:
    return VolumeRecord(
        drive_type=drive_type,
        filesystem_flags=filesystem_flags,
        filesystem_name="NTFS",
    )


def _file(*, link_count: int = 1, attributes: int = 0) -> FileRecord:
    return FileRecord(
        link_count=link_count,
        volume_serial=1,
        file_index=1,
        attributes=attributes,
    )


def _allow(
    mask: int,
    sid: str,
    *,
    inherit_only: bool = False,
    inherited: bool = False,
    ace_flags: int = 0,
) -> AceRecord:
    return AceRecord(
        ace_type="allow",
        mask=mask,
        sid=sid,
        inherit_only=inherit_only,
        inherited=inherited,
        ace_flags=ace_flags,
    )


def test_clean_acl_passes() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok
    assert decision.reason == "acl-ok"


def test_everyone_write_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_users_write_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _USERS),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_write_dac_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(WRITE_DAC, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_write_owner_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(WRITE_OWNER, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_delete_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(DELETE, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_file_delete_child_fails_for_a_directory() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_DELETE_CHILD, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok


def test_trusted_principal_write_passes() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, "S-1-5-32-544"),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert decision.ok


def test_null_dacl_fails() -> None:
    decision = evaluate_acl(
        _descriptor(dacl_null=True),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "NULL" in decision.reason


def test_missing_dacl_fails() -> None:
    decision = evaluate_acl(
        _descriptor(dacl_present=False),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_defaulted_dacl_fails() -> None:
    decision = evaluate_acl(
        _descriptor(dacl_defaulted=True),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "defaulted" in decision.reason


def test_untrusted_owner_fails() -> None:
    decision = evaluate_acl(
        _descriptor(owner_sid=_EVERYONE),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "owner" in decision.reason


def test_unsupported_ace_fails() -> None:
    decision = evaluate_acl(
        _descriptor(unsupported_ace=True),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_inherit_only_ace_without_inheritance_flags_fails_closed() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherit_only=True),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "inheritance flags" in decision.reason


def test_inherit_only_dangerous_ace_is_ignored_for_a_file() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherit_only=True),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert decision.ok


# --- Inheritance and CREATOR OWNER semantics (ADR-0027 Amendment 1) ---------
#
# Accepted 2026-12-13. An INHERIT_ONLY ACE does not control access to the
# object that stores it; it is evaluated where it becomes effective, on the
# child. A directory is still rejected when an untrusted principal can create,
# replace, delete, re-permission, or take ownership of an object in it.

_CREATOR_OWNER = "S-1-3-0"
_OWNER_RIGHTS = "S-1-3-4"
_AUTHENTICATED_USERS = "S-1-5-11"
_ANONYMOUS_LOGON = "S-1-5-7"
_FILE_ALL_ACCESS = 0x001F01FF
_INSTALL_ROOT_ACE_FLAGS = OBJECT_INHERIT_ACE | CONTAINER_INHERIT_ACE | INHERIT_ONLY_ACE


def _creator_owner_ace(
    mask: int = _FILE_ALL_ACCESS,
    *,
    ace_flags: int = _INSTALL_ROOT_ACE_FLAGS,
) -> AceRecord:
    """The ``CREATOR OWNER:(OI)(CI)(IO)(F)`` ACE of a default install root."""
    return AceRecord(
        ace_type="allow",
        mask=mask,
        sid=_CREATOR_OWNER,
        inherit_only=bool(ace_flags & INHERIT_ONLY_ACE),
        inherited=False,
        ace_flags=ace_flags,
    )


def _owner_rights_ace(
    mask: int = _FILE_ALL_ACCESS,
    *,
    inherit_only: bool = False,
    inherited: bool = False,
    ace_flags: int = 0,
) -> AceRecord:
    """An ``OWNER RIGHTS`` ACE naming the security descriptor's current owner."""
    return AceRecord(
        ace_type="allow",
        mask=mask,
        sid=_OWNER_RIGHTS,
        inherit_only=inherit_only,
        inherited=inherited,
        ace_flags=ace_flags,
    )


def _standard_install_root_descriptor() -> SecurityDescriptorRecord:
    return _descriptor(
        aces=(
            _allow(GENERIC_ALL, "S-1-5-18"),  # SYSTEM
            _allow(GENERIC_ALL, "S-1-5-32-544"),  # Administrators
            _allow(0x00000001, "S-1-5-32-545"),  # Users: read/execute
            _creator_owner_ace(),
        ),
        owner_sid="S-1-5-32-544",
    )


@pytest.mark.parametrize("root", ["Program Files", "System32"])
def test_standard_install_root_acl_is_accepted(root: str) -> None:
    decision = evaluate_acl(
        _standard_install_root_descriptor(),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok, root


def test_inherit_only_creator_owner_without_child_creation_rights_passes() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_creator_owner_ace(),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok


def test_owner_rights_inherit_only_without_child_creation_rights_passes() -> None:
    decision = evaluate_acl(
        _descriptor(
            aces=(_owner_rights_ace(inherit_only=True, ace_flags=_INSTALL_ROOT_ACE_FLAGS),)
        ),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok


def test_owner_rights_is_contextual_to_the_trusted_owner() -> None:
    # A materialized OWNER RIGHTS ACE names the object's owner. Both are
    # trusted here, so the redundant grant must not reject the object.
    decision = evaluate_acl(
        _descriptor(aces=(_owner_rights_ace(),), owner_sid="S-1-5-32-544"),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert decision.ok


def test_owner_rights_never_rescues_an_untrusted_owner() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_owner_rights_ace(),), owner_sid=_EVERYONE),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "owner" in decision.reason


def test_inherit_only_owner_rights_without_inheritance_flags_is_harmless() -> None:
    # The owner is trusted, so a malformed inherit-only OWNER RIGHTS ACE cannot
    # grant anything and does not reject the object. CREATOR OWNER in the same
    # position stays fail-closed (see the dedicated case below).
    decision = evaluate_acl(
        _descriptor(aces=(_owner_rights_ace(inherit_only=True),), owner_sid="S-1-5-32-544"),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok


def test_owner_rights_does_not_mask_untrusted_child_creation() -> None:
    decision = evaluate_acl(
        _descriptor(
            aces=(
                _owner_rights_ace(inherit_only=True, ace_flags=_INSTALL_ROOT_ACE_FLAGS),
                _allow(FILE_WRITE_DATA, _EVERYONE),  # FILE_ADD_FILE
            )
        ),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_security_principals_are_not_global_trust_entries() -> None:
    # CREATOR OWNER and OWNER RIGHTS stay distinct contextual principals. They
    # are not account names in the trusted catalog, so resolve_trusted_sids can
    # never add them to the trusted set.
    assert CREATOR_OWNER_SID != OWNER_RIGHTS_SID
    assert "CREATOR OWNER" not in TRUSTED_ACCOUNT_NAMES
    assert "OWNER RIGHTS" not in TRUSTED_ACCOUNT_NAMES

    owner_rights = _owner_rights_ace()
    assert _trustee_is_trusted(owner_rights, "S-1-5-32-544", _TRUSTED)
    assert not _trustee_is_trusted(owner_rights, _EVERYONE, _TRUSTED)
    assert not _trustee_is_trusted(owner_rights, None, _TRUSTED)
    # CREATOR OWNER cannot be resolved on the inspected object, even when the
    # object's own owner is trusted.
    assert not _trustee_is_trusted(_creator_owner_ace(), "S-1-5-32-544", _TRUSTED)


def test_effective_creator_owner_stays_rejected() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_creator_owner_ace(ace_flags=0),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_inherit_only_creator_owner_without_inheritance_flags_fails_closed() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_creator_owner_ace(ace_flags=INHERIT_ONLY_ACE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "inheritance flags" in decision.reason


def test_creator_owner_with_untrusted_file_creation_rights_fails() -> None:
    decision = evaluate_acl(
        _descriptor(
            aces=(
                _creator_owner_ace(),
                _allow(FILE_WRITE_DATA, _EVERYONE),  # FILE_ADD_FILE
            )
        ),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_creator_owner_with_untrusted_directory_creation_rights_fails() -> None:
    decision = evaluate_acl(
        _descriptor(
            aces=(
                _creator_owner_ace(),
                _allow(FILE_APPEND_DATA, _EVERYONE),  # FILE_ADD_SUBDIRECTORY
            )
        ),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_untrusted_directory_creation_rights_fail() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_APPEND_DATA, _EVERYONE),)),  # FILE_ADD_SUBDIRECTORY
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_direct_everyone_write_on_a_directory_fails() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


@pytest.mark.parametrize(
    "flags",
    [
        OBJECT_INHERIT_ACE | INHERIT_ONLY_ACE,
        CONTAINER_INHERIT_ACE | INHERIT_ONLY_ACE,
    ],
)
def test_inheritable_dangerous_ace_without_creation_rights_passes(flags: int) -> None:
    decision = evaluate_acl(
        _descriptor(
            aces=(
                AceRecord(
                    ace_type="allow",
                    mask=_FILE_ALL_ACCESS,
                    sid=_CREATOR_OWNER,
                    inherit_only=True,
                    inherited=False,
                    ace_flags=flags,
                ),
            )
        ),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok


def test_no_propagate_inherit_ace_on_parent_passes_without_creation_rights() -> None:
    ace = AceRecord(
        ace_type="allow",
        mask=_FILE_ALL_ACCESS,
        sid=_CREATOR_OWNER,
        inherit_only=True,
        inherited=False,
        ace_flags=CONTAINER_INHERIT_ACE | NO_PROPAGATE_INHERIT_ACE | INHERIT_ONLY_ACE,
    )
    decision = evaluate_acl(
        _descriptor(aces=(ace,)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert decision.ok


def test_no_propagate_inherit_ace_on_a_child_is_effective() -> None:
    # On the immediate child the ACE is no longer inherit-only; a dangerous ACE
    # for an untrusted principal is rejected there.
    inherited = AceRecord(
        ace_type="allow",
        mask=_FILE_ALL_ACCESS,
        sid=_EVERYONE,
        inherit_only=False,
        inherited=True,
        ace_flags=INHERITED_ACE,
    )
    decision = evaluate_acl(
        _descriptor(aces=(inherited,)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


@pytest.mark.parametrize("inherited", [False, True])
def test_dangerous_allow_ace_is_evaluated_whether_explicit_or_inherited(
    inherited: bool,
) -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherited=inherited),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


def test_deny_ace_does_not_mask_a_dangerous_allow_ace() -> None:
    deny = AceRecord(
        ace_type="deny",
        mask=FILE_WRITE_DATA,
        sid=_EVERYONE,
        inherit_only=False,
        inherited=False,
        ace_flags=0,
    )
    allow = _allow(FILE_WRITE_DATA, _EVERYONE)
    decision = evaluate_acl(
        _descriptor(aces=(deny, allow)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


@pytest.mark.parametrize("mask", [GENERIC_ALL, GENERIC_WRITE])
def test_generic_write_rights_are_dangerous(mask: int) -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(mask, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok


@pytest.mark.parametrize("mask", [GENERIC_READ, GENERIC_EXECUTE])
def test_generic_read_and_execute_are_not_dangerous(mask: int) -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(mask, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert decision.ok


def test_generic_all_on_a_directory_includes_child_creation() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(GENERIC_ALL, _EVERYONE),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "child" in decision.reason


@pytest.mark.parametrize("sid", [_EVERYONE, _USERS, _AUTHENTICATED_USERS, _ANONYMOUS_LOGON])
def test_broad_untrusted_principals_fail(sid: str) -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, sid),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert sid in decision.reason


def test_unsupported_security_descriptor_structure_fails_closed() -> None:
    decision = evaluate_acl(
        _descriptor(unsupported_ace=True),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok
    assert "unsupported" in decision.reason


def test_existing_child_with_a_trusted_owner_passes(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "tool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert decision.ok


def test_existing_child_with_dangerous_effective_permissions_fails(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE),)),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "tool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_existing_child_with_inherited_dangerous_ace_fails(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherited=True),)),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "tool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok


def test_existing_child_whose_acl_cannot_be_read_fails_closed(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=None,
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "tool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok
    assert "security descriptor" in decision.reason


def test_inspect_acl_chain_rejects_a_dangerous_child_after_a_clean_parent(
    tmp_path: Path,
) -> None:
    clean = _descriptor()
    dangerous = _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE),))

    class _PerPathBackend(_Backend):
        def security_descriptor(self, path: Path) -> SecurityDescriptorRecord | None:
            return clean if path.name == "Windows" else dangerous

    backend = _PerPathBackend(volume=_volume(), file=_file())
    decision = inspect_acl_chain(
        [(tmp_path / "Windows", True), (tmp_path / "tool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok
    assert "tool.exe" in decision.reason


def test_existing_child_with_an_untrusted_owner_fails(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(owner_sid=_EVERYONE),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "child.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok
    assert "owner" in decision.reason


def test_existing_child_with_materialized_owner_rights_passes(tmp_path: Path) -> None:
    # A child inherits the install-root placeholder and materializes it as an
    # effective OWNER RIGHTS ACE. The child's own owner is trusted, so the ACE
    # is redundant and the child passes.
    backend = _Backend(
        descriptor=_descriptor(
            aces=(
                _allow(GENERIC_EXECUTE, "S-1-5-18"),
                _owner_rights_ace(inherited=True, ace_flags=INHERITED_ACE),
            ),
            owner_sid="S-1-5-32-544",
        ),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "child.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert decision.ok


def test_existing_child_owner_rights_does_not_rescue_an_untrusted_owner(
    tmp_path: Path,
) -> None:
    backend = _Backend(
        descriptor=_descriptor(
            aces=(_owner_rights_ace(inherited=True, ace_flags=INHERITED_ACE),),
            owner_sid=_EVERYONE,
        ),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path / "child.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert not decision.ok
    assert "owner" in decision.reason


def test_unresolved_trusted_principals_fail_closed_for_a_directory() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(),
        _file(),
        trusted_sids=frozenset(),
        directory=True,
    )
    assert not decision.ok
    assert "trusted SIDs" in decision.reason


def test_non_fixed_volume_fails() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(drive_type=4),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "fixed" in decision.reason


def test_non_persistent_acl_volume_fails() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(filesystem_flags=0),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "ACL" in decision.reason


def test_hard_link_fails() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(),
        _file(link_count=2),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "hard links" in decision.reason


def test_reparse_attribute_fails() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(),
        _file(attributes=FILE_ATTRIBUTE_REPARSE_POINT),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert not decision.ok
    assert "reparse" in decision.reason


def test_missing_trusted_sids_fails_closed() -> None:
    decision = evaluate_acl(
        _descriptor(),
        _volume(),
        _file(),
        trusted_sids=frozenset(),
        directory=False,
    )
    assert not decision.ok


class _Backend:
    def __init__(
        self,
        *,
        descriptor: SecurityDescriptorRecord | None = None,
        volume: VolumeRecord | None = None,
        file: FileRecord | None = None,
        sid: str | None = "S-1-5-18",
    ) -> None:
        self._descriptor = descriptor
        self._volume = volume
        self._file = file
        self._sid = sid

    def volume_info(self, path: Path) -> VolumeRecord | None:
        return self._volume

    def security_descriptor(self, path: Path) -> SecurityDescriptorRecord | None:
        return self._descriptor

    def file_info(self, path: Path) -> FileRecord | None:
        return self._file

    def resolve_account_sid(self, name: str) -> str | None:
        return self._sid


def test_resolve_trusted_sids_returns_resolved_values() -> None:
    backend = _Backend()
    assert resolve_trusted_sids(backend) == frozenset({"S-1-5-18"})


def test_inspect_acl_chain_passes_for_clean_entries(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain(
        [(tmp_path, True), (tmp_path / "signtool.exe", False)],
        backend,
        trusted_sids=_TRUSTED,
    )
    assert decision.ok


def test_inspect_acl_chain_fails_on_the_first_bad_entry(tmp_path: Path) -> None:
    backend = _Backend(
        descriptor=_descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE),)),
        volume=_volume(),
        file=_file(),
    )
    decision = inspect_acl_chain([(tmp_path, True)], backend, trusted_sids=_TRUSTED)
    assert not decision.ok
    assert tmp_path.name in decision.reason
