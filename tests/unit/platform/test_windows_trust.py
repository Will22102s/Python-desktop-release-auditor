"""Host-independent tests for the Windows ACL trust evaluator."""

from __future__ import annotations

from pathlib import Path

from release_doctor.platform.windows_trust import (
    DELETE,
    DRIVE_FIXED,
    FILE_ATTRIBUTE_REPARSE_POINT,
    FILE_DELETE_CHILD,
    FILE_PERSISTENT_ACLS,
    FILE_WRITE_DATA,
    WRITE_DAC,
    WRITE_OWNER,
    AceRecord,
    FileRecord,
    SecurityDescriptorRecord,
    VolumeRecord,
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


def _allow(mask: int, sid: str, *, inherit_only: bool = False) -> AceRecord:
    return AceRecord(
        ace_type="allow",
        mask=mask,
        sid=sid,
        inherit_only=inherit_only,
        inherited=False,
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


def test_inherit_only_dangerous_ace_fails_for_a_directory() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherit_only=True),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=True,
    )
    assert not decision.ok


def test_inherit_only_dangerous_ace_is_ignored_for_a_file() -> None:
    decision = evaluate_acl(
        _descriptor(aces=(_allow(FILE_WRITE_DATA, _EVERYONE, inherit_only=True),)),
        _volume(),
        _file(),
        trusted_sids=_TRUSTED,
        directory=False,
    )
    assert decision.ok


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
