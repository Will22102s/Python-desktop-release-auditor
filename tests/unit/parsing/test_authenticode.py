"""Authenticode boundary tests."""

from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

import pytest
from tests.support.pe_builder import build_pe

from release_doctor.domain.enums import HostOS
from release_doctor.parsing import authenticode
from release_doctor.parsing.authenticode import (
    PUBLISHER_IDENTITY_VERIFIED,
    STATE_ERROR,
    STATE_EXPIRED,
    STATE_INVALID,
    STATE_UNSIGNED,
    STATE_UNVERIFIED,
    STATE_VALID,
    TRUST_BASIS_DIRECTORY_CONFINEMENT,
    SigntoolVerifier,
    classify_reparse,
    find_trusted_signtool,
    has_embedded_signature,
    parse_signtool_output,
    path_reparse_reason,
)
from release_doctor.parsing.pe import parse_pe
from release_doctor.platform.windows_trust import (
    DRIVE_FIXED,
    FILE_ATTRIBUTE_REPARSE_POINT,
    FILE_PERSISTENT_ACLS,
    FILE_WRITE_DATA,
    AceRecord,
    FileRecord,
    SecurityDescriptorRecord,
    VolumeRecord,
)

_TRUSTED_SIDS = {
    "NT AUTHORITY\\SYSTEM": "S-1-5-18",
    "BUILTIN\\Administrators": "S-1-5-32-544",
    "NT SERVICE\\TrustedInstaller": "S-1-5-80-0",
}


class FakeAclBackend:
    """Synthetic security-descriptor backend for host-independent tests."""

    def __init__(
        self,
        *,
        aces: tuple[AceRecord, ...] = (),
        owner_sid: str = "S-1-5-18",
        drive_type: int = DRIVE_FIXED,
        filesystem_flags: int = FILE_PERSISTENT_ACLS,
        link_count: int = 1,
        attributes: int = 0,
        unsupported_ace: bool = False,
        dacl_present: bool = True,
        dacl_null: bool = False,
        dacl_defaulted: bool = False,
    ) -> None:
        self._aces = aces
        self._owner_sid = owner_sid
        self._drive_type = drive_type
        self._filesystem_flags = filesystem_flags
        self._link_count = link_count
        self._attributes = attributes
        self._unsupported_ace = unsupported_ace
        self._dacl_present = dacl_present
        self._dacl_null = dacl_null
        self._dacl_defaulted = dacl_defaulted

    def volume_info(self, path: Path) -> VolumeRecord:
        return VolumeRecord(
            drive_type=self._drive_type,
            filesystem_flags=self._filesystem_flags,
            filesystem_name="NTFS",
        )

    def security_descriptor(self, path: Path) -> SecurityDescriptorRecord:
        return SecurityDescriptorRecord(
            owner_sid=self._owner_sid,
            dacl_present=self._dacl_present,
            dacl_null=self._dacl_null,
            dacl_defaulted=self._dacl_defaulted,
            dacl_protected=True,
            aces=self._aces,
            unsupported_ace=self._unsupported_ace,
        )

    def file_info(self, path: Path) -> FileRecord:
        return FileRecord(
            link_count=self._link_count,
            volume_serial=1,
            file_index=1,
            attributes=self._attributes,
        )

    def resolve_account_sid(self, name: str) -> str | None:
        return _TRUSTED_SIDS.get(name)


def _install_sdk_tool(
    base: Path,
    *,
    machine: int = 0x8664,
    subsystem: int = 3,
    arch: str = "x64",
    version: str = "10.0.22621.0",
) -> Path:
    """Create a synthetic Windows SDK ``signtool.exe`` below ``base``."""
    arch_dir = base / "Windows Kits" / "10" / "bin" / version / arch
    arch_dir.mkdir(parents=True)
    tool = arch_dir / "signtool.exe"
    tool.write_bytes(build_pe(machine=machine, subsystem=subsystem))
    return tool


def _windows(base: Path, backend: FakeAclBackend | None = None) -> dict[str, object]:
    return {
        "host_os": HostOS.WINDOWS,
        "known_folders": {"ProgramFiles": base},
        "acl_backend": backend or FakeAclBackend(),
    }


def test_unsigned_pe_has_no_certificate_table(tmp_path: Path) -> None:
    path = tmp_path / "unsigned.exe"
    path.write_bytes(build_pe(has_signature=False))
    info = parse_pe(path)
    assert info.is_pe
    assert info.has_signature is False
    assert has_embedded_signature(info) is False


def test_signed_placeholder_has_certificate_table(tmp_path: Path) -> None:
    path = tmp_path / "signed.exe"
    path.write_bytes(build_pe(has_signature=True))
    info = parse_pe(path)
    assert info.has_signature is True


def test_non_pe_has_unknown_signature_state(tmp_path: Path) -> None:
    path = tmp_path / "app.txt"
    path.write_text("not a PE", encoding="utf-8")
    info = parse_pe(path)
    assert info.is_pe is False
    assert info.has_signature is None


def test_parse_signtool_success() -> None:
    output = (
        "Verifying: C:\\build\\App.exe\n"
        "Issued to: Fixture Publisher\n"
        "Successfully verified: C:\\build\\App.exe\n"
        "The signature is timestamped: 2026-01-01 00:00:00\n"
    )
    info = parse_signtool_output(output, returncode=0)
    assert info.state == STATE_VALID
    assert info.signer == "Fixture Publisher"
    assert info.timestamped is True


def test_parse_signtool_unsigned() -> None:
    info = parse_signtool_output("SignTool Error: No signature found.", returncode=1)
    assert info.state == STATE_UNSIGNED


def test_parse_signtool_invalid() -> None:
    info = parse_signtool_output(
        "SignTool Error: A certificate chain could not be built.",
        returncode=1,
    )
    assert info.state == STATE_INVALID


def test_parse_signtool_expired() -> None:
    info = parse_signtool_output(
        "SignTool Error: A certificate in the chain has expired.",
        returncode=1,
    )
    assert info.state == STATE_EXPIRED


def test_parse_signtool_unrecognized_output() -> None:
    info = parse_signtool_output("something unexpected", returncode=0)
    assert info.state == STATE_UNVERIFIED


def test_parse_signtool_unrecognized_failure_is_not_invalid() -> None:
    """A nonzero result with unknown text must not become an invalid signature."""
    info = parse_signtool_output("unexpected localized failure text", returncode=1)
    assert info.state == STATE_UNVERIFIED


# --- Reparse classification --------------------------------------------------


def test_classify_plain_path_is_not_a_reparse_point() -> None:
    assert classify_reparse(attributes=0, reparse_tag=None, is_symlink=False) is None


def test_classify_symlink_by_is_symlink() -> None:
    assert classify_reparse(attributes=0, reparse_tag=None, is_symlink=True) == "symbolic link"


def test_classify_unknown_reparse_point() -> None:
    assert (
        classify_reparse(
            attributes=FILE_ATTRIBUTE_REPARSE_POINT,
            reparse_tag=None,
            is_symlink=False,
        )
        == "reparse point"
    )


def test_classify_junction_and_mount_point(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stat, "IO_REPARSE_TAG_MOUNT_POINT", 0xA0000003, raising=False)
    assert (
        classify_reparse(
            attributes=FILE_ATTRIBUTE_REPARSE_POINT,
            reparse_tag=0xA0000003,
            is_symlink=False,
        )
        == "junction or mount point"
    )


def test_classify_symlink_tag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(stat, "IO_REPARSE_TAG_SYMLINK", 0xA000000C, raising=False)
    assert (
        classify_reparse(
            attributes=FILE_ATTRIBUTE_REPARSE_POINT,
            reparse_tag=0xA000000C,
            is_symlink=False,
        )
        == "symbolic link"
    )


def test_path_reparse_reason_detects_symlink(tmp_path: Path) -> None:
    target = tmp_path / "real"
    target.mkdir()
    link = tmp_path / "link"
    os.symlink(target, link)
    assert path_reparse_reason(link) == "symbolic link"


def test_path_reparse_reason_detects_junction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(os.path, "isjunction", lambda path: True, raising=False)
    assert path_reparse_reason(tmp_path) == "junction or mount point"


def test_path_reparse_reason_fails_closed_for_missing_path(tmp_path: Path) -> None:
    assert path_reparse_reason(tmp_path / "missing") == "path could not be inspected"


# --- Trusted discovery -------------------------------------------------------


def test_find_trusted_signtool_requires_a_windows_host(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.LINUX,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )
    assert (
        find_trusted_signtool(
            HostOS.MACOS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )
    assert (
        find_trusted_signtool(
            HostOS.UNKNOWN,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_discovers_an_sdk_tool(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    tool = _install_sdk_tool(base)
    found = find_trusted_signtool(
        HostOS.WINDOWS,
        host_arch="x86_64",
        known_folders={"ProgramFiles": base},
        acl_backend=FakeAclBackend(),
    )
    assert found is not None
    assert found.executable == tool.resolve()
    assert found.root == (base / "Windows Kits" / "10" / "bin").resolve()
    assert found.trust_basis == TRUST_BASIS_DIRECTORY_CONFINEMENT
    assert found.sdk_version == "10.0.22621.0"
    assert found.arch == "x64"


def test_environment_program_files_is_ignored(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted_base = tmp_path / "planted-program-files"
    _install_sdk_tool(planted_base)
    empty_base = tmp_path / "real-program-files"
    empty_base.mkdir()
    monkeypatch.setenv("ProgramFiles", str(planted_base))
    monkeypatch.setenv("ProgramFiles(x86)", str(planted_base))
    monkeypatch.setenv("ProgramW6432", str(planted_base))
    found = find_trusted_signtool(
        HostOS.WINDOWS,
        known_folders={"ProgramFiles": empty_base},
        acl_backend=FakeAclBackend(),
    )
    assert found is None


def test_find_trusted_signtool_requires_an_acl_backend(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    # ``acl_backend=None`` means "use the host backend". On Windows that backend
    # exists and can validate this synthetic tree, which made the test depend on
    # the host; disable discovery explicitly so the missing-backend path is tested
    # on every platform.
    monkeypatch.setattr(authenticode, "default_backend", lambda: None)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=None,
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_dangerous_ace(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    backend = FakeAclBackend(
        aces=(
            AceRecord(
                ace_type="allow",
                mask=FILE_WRITE_DATA,
                sid="S-1-1-0",
                inherit_only=False,
                inherited=False,
            ),
        )
    )
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=backend,
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_non_fixed_volume(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(drive_type=4),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_non_persistent_acl_volume(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(filesystem_flags=0),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_hard_link(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(link_count=2),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_non_pe_candidate(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    tool = _install_sdk_tool(base)
    tool.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_an_architecture_mismatch(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base, machine=0x014C, arch="x64")
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_gui_subsystem_candidate(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base, subsystem=2)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_symlinked_candidate(tmp_path: Path) -> None:
    real = tmp_path / "real-tool.exe"
    real.write_bytes(build_pe())
    base = tmp_path / "program-files"
    tool = _install_sdk_tool(base)
    tool.unlink()
    os.symlink(real, tool)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_redirected_root(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    _install_sdk_tool(outside)
    base = tmp_path / "program-files"
    base.mkdir()
    os.symlink(outside / "Windows Kits", base / "Windows Kits")
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_an_excluded_audit_root(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            excluded_roots=(base,),
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_prefers_the_host_architecture(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base, machine=0x014C, arch="x86", version="10.0.1.0")
    x64_tool = _install_sdk_tool(base, machine=0x8664, arch="x64", version="10.0.1.0")
    found = find_trusted_signtool(
        HostOS.WINDOWS,
        host_arch="x86_64",
        known_folders={"ProgramFiles": base},
        acl_backend=FakeAclBackend(),
    )
    assert found is not None
    assert found.executable == x64_tool.resolve()


def test_find_trusted_signtool_rejects_a_non_numeric_version(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base, version="latest")
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(),
        )
        is None
    )


def test_find_trusted_signtool_rejects_an_unsupported_ace(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(unsupported_ace=True),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_null_dacl(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(dacl_null=True),
        )
        is None
    )


def test_find_trusted_signtool_rejects_a_defaulted_dacl(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    assert (
        find_trusted_signtool(
            HostOS.WINDOWS,
            known_folders={"ProgramFiles": base},
            acl_backend=FakeAclBackend(dacl_defaulted=True),
        )
        is None
    )


# --- Increment 2 execution gate ---------------------------------------------


def test_publisher_identity_is_not_implemented() -> None:
    """Increment 2 is blocked until reliable publisher evidence exists."""
    assert PUBLISHER_IDENTITY_VERIFIED is False


def test_signtool_verifier_from_host_requires_publisher_identity(tmp_path: Path) -> None:
    base = tmp_path / "program-files"
    _install_sdk_tool(base)
    verifier = SigntoolVerifier.from_host(
        HostOS.WINDOWS,
        known_folders={"ProgramFiles": base},
        acl_backend=FakeAclBackend(),
    )
    assert verifier is None


# --- Verifier identity and fixed arguments ----------------------------------


def test_missing_signtool_binary_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "app.exe"
    path.write_bytes(build_pe())
    info = SigntoolVerifier(
        tmp_path / "missing-signtool",
        trusted_root=tmp_path,
    ).verify(path)
    assert info.state == STATE_ERROR


def test_signtool_verifier_refuses_an_executable_outside_its_trusted_root(
    tmp_path: Path,
) -> None:
    trusted = tmp_path / "kits"
    trusted.mkdir()
    outside = tmp_path / "signtool.exe"
    outside.write_bytes(build_pe())
    info = SigntoolVerifier(outside, trusted_root=trusted).verify(tmp_path / "app.exe")
    assert info.state == STATE_ERROR


def test_signtool_verifier_refuses_a_symlinked_executable(tmp_path: Path) -> None:
    real = tmp_path / "real-tool.exe"
    real.write_bytes(build_pe())
    link = tmp_path / "signtool.exe"
    os.symlink(real, link)
    info = SigntoolVerifier(link, trusted_root=tmp_path).verify(tmp_path / "app.exe")
    assert info.state == STATE_ERROR


def test_signtool_verifier_uses_a_fixed_argument_list(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = tmp_path / "App.exe"
    app.write_bytes(build_pe())
    tool = tmp_path / "signtool.exe"
    tool.write_bytes(build_pe())
    captured: dict[str, object] = {}

    def fake_run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(
            args,
            0,
            "Issued to: Fixture Publisher\nSuccessfully verified: App.exe\n",
            "",
        )

    monkeypatch.setattr(authenticode.subprocess, "run", fake_run)
    info = SigntoolVerifier(
        tool,
        trusted_root=tmp_path,
        working_directory=tmp_path,
    ).verify(app)

    assert captured["args"] == [str(tool.resolve()), "verify", "/pa", "/all", str(app)]
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["shell"] is False
    assert kwargs["executable"] == str(tool.resolve())
    assert kwargs["cwd"] == str(tmp_path)
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["close_fds"] is True
    assert kwargs["env"] == {
        key: os.environ[key] for key in ("SystemRoot", "windir", "TEMP", "TMP") if key in os.environ
    }
    assert info.state == STATE_VALID
    assert info.signer == "Fixture Publisher"


def test_signtool_verifier_uses_a_neutral_working_directory(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    sdk = tmp_path / "sdk"
    sdk.mkdir()
    app = project / "App.exe"
    app.write_bytes(build_pe())
    tool = sdk / "signtool.exe"
    tool.write_bytes(build_pe())
    captured: dict[str, object] = {}

    def fake_run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(args, 0, "Successfully verified\n", "")

    monkeypatch.setattr(authenticode.subprocess, "run", fake_run)
    SigntoolVerifier(tool, trusted_root=sdk).verify(app)
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["cwd"] == str(sdk.resolve())
    assert kwargs["cwd"] != str(project.resolve())


def test_signtool_verifier_strips_project_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = tmp_path / "App.exe"
    app.write_bytes(build_pe())
    tool = tmp_path / "signtool.exe"
    tool.write_bytes(build_pe())
    captured: dict[str, object] = {}

    def fake_run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(args, 0, "Successfully verified\n", "")

    monkeypatch.setenv("PATH", str(tmp_path / "project-bin"))
    monkeypatch.setenv("SIGNTOOL_PAGE_HASHES", "1")
    monkeypatch.setenv("PROJECT_TOKEN", "secret")
    monkeypatch.setattr(authenticode.subprocess, "run", fake_run)
    SigntoolVerifier(tool, trusted_root=tmp_path).verify(app)
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    environment = kwargs["env"]
    assert isinstance(environment, dict)
    assert "PATH" not in environment
    assert "SIGNTOOL_PAGE_HASHES" not in environment
    assert "PROJECT_TOKEN" not in environment
