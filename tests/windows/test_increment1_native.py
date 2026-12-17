"""Native Windows validation for ADR-0027 Increment 1.

These tests call the real Windows known-folder, volume, ACL, reparse, hard-link,
and process APIs. They are skipped on non-Windows hosts; a Linux run is not
Windows evidence.

Some tests need Developer Mode / ``SeCreateSymbolicLinkPrivilege`` or
administrator rights. A privilege failure is reported as a skip with the exact
requirement; it is never treated as a pass.
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys
from pathlib import Path

import pytest

from release_doctor.domain.enums import HostOS
from release_doctor.parsing.authenticode import (
    PUBLISHER_IDENTITY_VERIFIED,
    SigntoolVerifier,
    find_trusted_signtool,
    path_reparse_reason,
)
from release_doctor.platform.known_folders import (
    FOLDER_ID_PROGRAM_FILES,
    FOLDER_ID_PROGRAM_FILES_X86,
    known_folder_paths,
    resolve_known_folder,
)
from release_doctor.platform.windows_trust import (
    DANGEROUS_MASK,
    DIRECTORY_DANGEROUS_MASK,
    DRIVE_FIXED,
    FILE_PERSISTENT_ACLS,
    WindowsSecurityBackend,
    inspect_acl_chain,
    resolve_trusted_sids,
)

pytestmark = pytest.mark.skipif(
    os.name != "nt",
    reason="Windows-native validation requires a Windows host",
)

_SYSTEM32 = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32"


def _backend() -> WindowsSecurityBackend:
    return WindowsSecurityBackend()


def _current_user_sid(backend: WindowsSecurityBackend) -> str | None:
    domain = os.environ.get("USERDOMAIN", "")
    user = os.environ.get("USERNAME", "")
    if not user:
        return None
    name = f"{domain}\\{user}" if domain else user
    return backend.resolve_account_sid(name)


def _icacls(path: Path, *args: str) -> subprocess.CompletedProcess[str]:
    executable = _SYSTEM32 / "icacls.exe"
    if not executable.is_file():
        pytest.skip("icacls.exe is unavailable on this Windows host")
    return subprocess.run(
        [str(executable), str(path), *args],
        capture_output=True,
        text=True,
        check=False,
    )


def _trusted_including_owner(backend: WindowsSecurityBackend, path: Path) -> frozenset[str]:
    """Trusted principals plus the test directory's real owner.

    The fixture must establish a trusted owner so an ``Everyone`` write ACE is
    the reason for rejection. GitHub Actions runs elevated, so a temporary
    directory can be owned by ``Administrators`` rather than the current user.
    A broad group (for example ``Everyone``) is never promoted to trusted.
    """
    trusted = set(resolve_trusted_sids(backend))
    user_sid = _current_user_sid(backend)
    if user_sid is not None:
        trusted.add(user_sid)
    descriptor = backend.security_descriptor(path)
    owner = descriptor.owner_sid if descriptor is not None else None
    if owner and owner not in trusted:
        pytest.skip("the test directory owner is neither the current user nor a trusted principal")
    return frozenset(trusted)


def _grant(path: Path, grant: str) -> None:
    result = _icacls(path, "/grant", grant)
    if result.returncode != 0:
        pytest.skip(
            "could not set the test ACL (requires an NTFS temp directory and "
            f"WRITE_DAC): {result.stderr.strip() or result.stdout.strip()}"
        )


def _set_null_dacl(path: Path) -> None:
    advapi32 = ctypes.windll.advapi32  # type: ignore[attr-defined]
    advapi32.SetNamedSecurityInfoW.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_int,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
    ]
    advapi32.SetNamedSecurityInfoW.restype = ctypes.c_uint32
    result = advapi32.SetNamedSecurityInfoW(
        str(path),
        1,  # SE_FILE_OBJECT
        0x00000004,  # DACL_SECURITY_INFORMATION
        None,
        None,
        None,  # NULL DACL
        None,
    )
    if result != 0:
        pytest.skip(f"could not set a NULL DACL (error {result})")


def _make_junction(link: Path, target: Path) -> None:
    cmd = _SYSTEM32 / "cmd.exe"
    result = subprocess.run(
        [str(cmd), "/c", "mklink", "/J", str(link), str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.skip(
            "junction creation failed (NTFS and write access to the parent are "
            f"required): {result.stderr.strip() or result.stdout.strip()}"
        )


_CONTAINER_INHERIT_ACE = 0x02
_OBJECT_INHERIT_ACE = 0x01
_SID_LABELS = {
    "S-1-5-18": "SYSTEM",
    "S-1-5-32-544": "Administrators",
    "S-1-5-32-545": "Users",
    "S-1-5-11": "Authenticated Users",
    "S-1-5-7": "ANONYMOUS LOGON",
    "S-1-5-4": "INTERACTIVE",
    "S-1-5-12": "RESTRICTED",
    "S-1-1-0": "Everyone",
    "S-1-3-0": "CREATOR OWNER",
    "S-1-3-4": "OWNER RIGHTS",
}


def _sanitized_acl_report(path: Path, *, directory: bool) -> dict[str, object]:
    """Return ACL facts without absolute paths or non-well-known SIDs."""
    backend = _backend()
    descriptor = backend.security_descriptor(path)
    if descriptor is None:
        return {"error": "security descriptor unavailable"}
    trusted = resolve_trusted_sids(backend)
    dangerous = DIRECTORY_DANGEROUS_MASK if directory else DANGEROUS_MASK
    rows: list[dict[str, object]] = []
    for ace in descriptor.aces:
        applies_to_object = not ace.inherit_only
        applies_to_children = bool(ace.ace_flags & (_CONTAINER_INHERIT_ACE | _OBJECT_INHERIT_ACE))
        grants_dangerous = bool(ace.mask & dangerous)
        is_trusted = ace.sid in trusted
        rows.append(
            {
                "type": ace.ace_type,
                "trustee": _SID_LABELS.get(ace.sid, "OTHER-SID"),
                "trusted": is_trusted,
                "mask": hex(ace.mask),
                "inherit_only": ace.inherit_only,
                "inherited": ace.inherited,
                "container_inherit": bool(ace.ace_flags & _CONTAINER_INHERIT_ACE),
                "object_inherit": bool(ace.ace_flags & _OBJECT_INHERIT_ACE),
                "applies_to_object": applies_to_object,
                "applies_to_children": applies_to_children,
                "grants_write_equivalent": grants_dangerous,
                "effective_write_to_object": (
                    grants_dangerous and not is_trusted and applies_to_object
                ),
                "effective_write_to_children": (
                    grants_dangerous and not is_trusted and applies_to_children
                ),
            }
        )
    return {
        "owner": _SID_LABELS.get(descriptor.owner_sid or "", "OTHER-SID"),
        "owner_trusted": descriptor.owner_sid in trusted,
        "dacl_present": descriptor.dacl_present,
        "dacl_null": descriptor.dacl_null,
        "dacl_defaulted": descriptor.dacl_defaulted,
        "dacl_protected": descriptor.dacl_protected,
        "aces": rows,
    }


# --- A. Known-folder discovery ----------------------------------------------


def test_known_folders_are_absolute_and_exist() -> None:
    folders = known_folder_paths()
    assert "ProgramFiles" in folders
    assert folders["ProgramFiles"].is_absolute()
    assert folders["ProgramFiles"].is_dir()
    if sys.maxsize > 2**32:
        assert "ProgramFilesX86" in folders
        assert folders["ProgramFilesX86"].is_dir()


def test_known_folder_wow64_mapping() -> None:
    folders = known_folder_paths()
    program_files = folders["ProgramFiles"]
    is_32_bit_process_on_64_bit_os = bool(os.environ.get("PROCESSOR_ARCHITEW6432"))
    if is_32_bit_process_on_64_bit_os:
        assert program_files.name.lower() == "program files (x86)"
    elif sys.maxsize > 2**32:
        assert program_files.name.lower() == "program files"


def test_environment_cannot_redirect_known_folders(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.setenv("ProgramFiles(x86)", str(tmp_path))
    monkeypatch.setenv("ProgramW6432", str(tmp_path))
    folders = known_folder_paths()
    assert folders["ProgramFiles"] != tmp_path
    assert resolve_known_folder(FOLDER_ID_PROGRAM_FILES) != tmp_path
    assert resolve_known_folder(FOLDER_ID_PROGRAM_FILES_X86) != tmp_path


def test_find_trusted_signtool_ignores_environment_redirect(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    planted_base = tmp_path / "planted-program-files"
    arch = "x64" if sys.maxsize > 2**32 else "x86"
    arch_dir = planted_base / "Windows Kits" / "10" / "bin" / "10.0.22621.0" / arch
    arch_dir.mkdir(parents=True)
    planted = arch_dir / "signtool.exe"
    planted.write_bytes(b"MZ")
    monkeypatch.setenv("ProgramFiles", str(planted_base))
    monkeypatch.setenv("ProgramFiles(x86)", str(planted_base))
    monkeypatch.setenv("ProgramW6432", str(planted_base))
    found = find_trusted_signtool(HostOS.WINDOWS)
    assert found is None or found.executable != planted


# --- B. Volume validation ---------------------------------------------------


def test_system_volume_is_fixed_ntfs() -> None:
    info = _backend().volume_info(_SYSTEM32)
    assert info is not None
    assert info.drive_type == DRIVE_FIXED
    assert info.filesystem_flags & FILE_PERSISTENT_ACLS


def test_unavailable_volume_fails_closed() -> None:
    missing = Path("Q:\\release-doctor-native-validation-missing")
    decision = inspect_acl_chain([(missing, True)], _backend())
    assert not decision.ok


def test_non_ntfs_or_removable_volume_is_not_assumed() -> None:
    """Probe non-fixed drives; skip when the host has none available."""
    kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
    kernel32.SetErrorMode(0x0001)  # SEM_FAILCRITICALERRORS: no media prompts
    kernel32.GetLogicalDrives.restype = ctypes.c_uint32
    mask = int(kernel32.GetLogicalDrives())
    candidates: list[Path] = []
    for index in range(26):
        if not mask & (1 << index):
            continue
        root = Path(f"{chr(ord('A') + index)}:\\")
        info = _backend().volume_info(root)
        if info is not None and info.drive_type != DRIVE_FIXED:
            candidates.append(root)
    if not candidates:
        pytest.skip("no non-fixed volume is available on this host")
    for root in candidates:
        assert not inspect_acl_chain([(root, True)], _backend()).ok


# --- C. ACL validation ------------------------------------------------------


def test_system32_acl_passes() -> None:
    decision = inspect_acl_chain([(_SYSTEM32, True)], _backend())
    if not decision.ok:
        pytest.fail(
            f"{decision.reason}; sanitized ACL: {_sanitized_acl_report(_SYSTEM32, directory=True)}"
        )


def test_program_files_acl_passes() -> None:
    program_files = known_folder_paths()["ProgramFiles"]
    decision = inspect_acl_chain([(program_files, True)], _backend())
    if not decision.ok:
        pytest.fail(
            f"{decision.reason}; sanitized ACL: "
            f"{_sanitized_acl_report(program_files, directory=True)}"
        )


def test_install_root_creator_owner_ace_is_inherit_only() -> None:
    """The stock CREATOR OWNER ACE is a placeholder for children only."""
    backend = _backend()
    descriptor = backend.security_descriptor(known_folder_paths()["ProgramFiles"])
    assert descriptor is not None
    creator_owner = [ace for ace in descriptor.aces if ace.sid == "S-1-3-0"]
    if not creator_owner:
        pytest.skip("this installation root does not carry a CREATOR OWNER ACE")
    for ace in creator_owner:
        assert ace.inherit_only
        assert ace.ace_flags & (_CONTAINER_INHERIT_ACE | _OBJECT_INHERIT_ACE)


def test_inherit_only_untrusted_write_does_not_reject_the_parent(tmp_path: Path) -> None:
    backend = _backend()
    directory = tmp_path / "inherit-only"
    directory.mkdir()
    _grant(directory, "*S-1-1-0:(OI)(CI)(IO)(W)")
    decision = inspect_acl_chain(
        [(directory, True)],
        backend,
        trusted_sids=_trusted_including_owner(backend, directory),
    )
    assert decision.ok, decision.reason


def test_untrusted_child_creation_with_a_creator_owner_ace_fails(tmp_path: Path) -> None:
    backend = _backend()
    directory = tmp_path / "child-creation"
    directory.mkdir()
    _grant(directory, "*S-1-1-0:(OI)(CI)(W)")
    decision = inspect_acl_chain(
        [(directory, True)],
        backend,
        trusted_sids=_trusted_including_owner(backend, directory),
    )
    assert not decision.ok
    assert "S-1-1-0" in decision.reason


def test_existing_child_with_a_trusted_owner_passes(tmp_path: Path) -> None:
    backend = _backend()
    child = tmp_path / "clean.exe"
    child.write_bytes(b"MZ")
    decision = inspect_acl_chain(
        [(child, False)],
        backend,
        trusted_sids=_trusted_including_owner(backend, child),
    )
    assert decision.ok, decision.reason


def test_materialized_owner_rights_child_passes(tmp_path: Path) -> None:
    """An inherited OWNER RIGHTS ACE names the child's already-trusted owner."""
    backend = _backend()
    parent = tmp_path / "owner-rights-parent"
    parent.mkdir()
    _grant(parent, "*S-1-3-4:(OI)(CI)(IO)(W)")
    child = parent / "child.exe"
    child.write_bytes(b"MZ")
    decision = inspect_acl_chain(
        [(child, False)],
        backend,
        trusted_sids=_trusted_including_owner(backend, child),
    )
    assert decision.ok, decision.reason


def test_inherit_only_owner_rights_does_not_hide_untrusted_child_creation(
    tmp_path: Path,
) -> None:
    backend = _backend()
    parent = tmp_path / "owner-rights-creation"
    parent.mkdir()
    _grant(parent, "*S-1-3-4:(OI)(CI)(IO)(W)")
    _grant(parent, "*S-1-1-0:(W)")
    decision = inspect_acl_chain(
        [(parent, True)],
        backend,
        trusted_sids=_trusted_including_owner(backend, parent),
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason
    assert "S-1-1-0" in decision.reason


def test_existing_child_with_dangerous_effective_permissions_fails(tmp_path: Path) -> None:
    backend = _backend()
    child = tmp_path / "dangerous.exe"
    child.write_bytes(b"MZ")
    _grant(child, "*S-1-1-0:(W)")
    decision = inspect_acl_chain(
        [(child, False)],
        backend,
        trusted_sids=_trusted_including_owner(backend, child),
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_existing_child_with_inherited_aces_fails(tmp_path: Path) -> None:
    backend = _backend()
    parent = tmp_path / "inherit-parent"
    parent.mkdir()
    _grant(parent, "*S-1-1-0:(OI)(CI)(W)")
    child = parent / "tool.exe"
    child.write_bytes(b"MZ")
    decision = inspect_acl_chain(
        [(child, False)],
        backend,
        trusted_sids=_trusted_including_owner(backend, child),
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_existing_child_with_null_dacl_fails(tmp_path: Path) -> None:
    backend = _backend()
    child = tmp_path / "null-dacl.exe"
    child.write_bytes(b"MZ")
    _set_null_dacl(child)
    decision = inspect_acl_chain(
        [(child, False)],
        backend,
        trusted_sids=_trusted_including_owner(backend, child),
    )
    assert not decision.ok
    assert "NULL" in decision.reason


def test_existing_executable_with_unavailable_acl_fails_closed(tmp_path: Path) -> None:
    decision = inspect_acl_chain(
        [(tmp_path / "missing-signtool.exe", False)],
        _backend(),
    )
    assert not decision.ok


def test_dangerous_writable_directory_fails(tmp_path: Path) -> None:
    backend = _backend()
    directory = tmp_path / "writable"
    directory.mkdir()
    _grant(directory, "*S-1-1-0:(OI)(CI)W")
    decision = inspect_acl_chain(
        [(directory, True)],
        backend,
        trusted_sids=_trusted_including_owner(backend, directory),
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason
    assert "S-1-1-0" in decision.reason


def test_file_delete_child_fails(tmp_path: Path) -> None:
    backend = _backend()
    directory = tmp_path / "delete-child"
    directory.mkdir()
    _grant(directory, "*S-1-1-0:(OI)(CI)(DC)")
    decision = inspect_acl_chain(
        [(directory, True)],
        backend,
        trusted_sids=_trusted_including_owner(backend, directory),
    )
    assert not decision.ok
    assert "untrusted principal" in decision.reason


def test_null_dacl_fails(tmp_path: Path) -> None:
    backend = _backend()
    user_sid = _current_user_sid(backend)
    if user_sid is None:
        pytest.skip("could not resolve the current user SID")
    directory = tmp_path / "null-dacl"
    directory.mkdir()
    _set_null_dacl(directory)
    decision = inspect_acl_chain(
        [(directory, True)],
        backend,
        trusted_sids=frozenset({user_sid}),
    )
    assert not decision.ok
    assert "NULL" in decision.reason


def test_untrusted_owner_fails(tmp_path: Path) -> None:
    directory = tmp_path / "untrusted-owner"
    directory.mkdir()
    result = _icacls(directory, "/setowner", "*S-1-1-0")
    if result.returncode != 0:
        pytest.skip(
            "setting an untrusted owner requires SeRestorePrivilege or "
            f"administrator rights: {result.stderr.strip() or result.stdout.strip()}"
        )
    decision = inspect_acl_chain([(directory, True)], _backend())
    assert not decision.ok
    assert "owner" in decision.reason


def test_acl_query_failure_fails_closed(tmp_path: Path) -> None:
    decision = inspect_acl_chain([(tmp_path / "missing", True)], _backend())
    assert not decision.ok


def test_defaulted_dacl_native_fixture_is_unavailable() -> None:
    pytest.skip(
        "a defaulted DACL cannot be created reliably through public Windows "
        "APIs; the evaluator is covered by tests/unit/platform/test_windows_trust.py"
    )


def test_unsupported_ace_native_fixture_is_unavailable() -> None:
    pytest.skip(
        "a callback/conditional ACE fixture requires a native helper; the "
        "evaluator is covered by tests/unit/platform/test_windows_trust.py"
    )


# --- D. Reparse points ------------------------------------------------------


def test_file_symlink_rejected(tmp_path: Path) -> None:
    target = tmp_path / "target.exe"
    target.write_bytes(b"MZ")
    link = tmp_path / "link.exe"
    try:
        os.symlink(target, link)
    except OSError as exc:
        pytest.skip(
            f"file symlink creation requires Developer Mode or SeCreateSymbolicLinkPrivilege: {exc}"
        )
    assert path_reparse_reason(link) == "symbolic link"


def test_directory_symlink_rejected(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError as exc:
        pytest.skip(
            "directory symlink creation requires Developer Mode or "
            f"SeCreateSymbolicLinkPrivilege: {exc}"
        )
    assert path_reparse_reason(link) == "symbolic link"


def test_junction_rejected(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "junction"
    _make_junction(link, target)
    assert path_reparse_reason(link) == "junction or mount point"


def test_volume_mount_point_requires_administrator() -> None:
    pytest.skip(
        "creating a volume mount point requires administrator rights and a "
        "spare volume; it is not silently treated as passed"
    )


def test_nested_reparse_component_is_detected(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "junction"
    _make_junction(link, target)
    nested = link / "child"
    nested.mkdir()
    # The leaf itself is not a reparse point; the chain check must reject the
    # junction component. This test records the component-level behavior.
    assert path_reparse_reason(link) == "junction or mount point"
    assert path_reparse_reason(nested) is None


# --- E. Hard links ----------------------------------------------------------


def test_normal_file_has_one_link(tmp_path: Path) -> None:
    path = tmp_path / "tool.exe"
    path.write_bytes(b"MZ")
    info = _backend().file_info(path)
    assert info is not None
    assert info.link_count == 1


def test_hard_link_is_reported(tmp_path: Path) -> None:
    path = tmp_path / "tool.exe"
    path.write_bytes(b"MZ")
    link = tmp_path / "tool-link.exe"
    os.link(path, link)
    info = _backend().file_info(path)
    assert info is not None
    assert info.link_count >= 2


def test_file_identity_changes_on_replace(tmp_path: Path) -> None:
    path = tmp_path / "tool.exe"
    path.write_bytes(b"one")
    before = _backend().file_info(path)
    replacement = tmp_path / "replacement.exe"
    replacement.write_bytes(b"two")
    os.replace(replacement, path)
    after = _backend().file_info(path)
    assert before is not None and after is not None
    if (before.volume_serial, before.file_index) == (
        after.volume_serial,
        after.file_index,
    ):
        pytest.skip(
            "this filesystem preserved the file ID across os.replace; "
            "ReplaceFile can also preserve it, so identity is a narrowing check"
        )
    assert (before.volume_serial, before.file_index) != (
        after.volume_serial,
        after.file_index,
    )


# --- F. Child-process isolation --------------------------------------------


def _harmless_executable() -> Path:
    where = _SYSTEM32 / "where.exe"
    if not where.is_file():
        pytest.skip("where.exe is unavailable on this Windows host")
    return where


def test_process_isolation_kwargs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    executable = _harmless_executable()
    app = tmp_path / "App.exe"
    app.write_bytes(b"MZ")
    captured: dict[str, object] = {}

    def fake_run(args: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        captured["args"] = args
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(args, 1, "unknown", "")

    monkeypatch.setattr("release_doctor.parsing.authenticode.subprocess.run", fake_run)
    SigntoolVerifier(
        executable,
        trusted_root=executable.parent,
        working_directory=tmp_path,
    ).verify(app)
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert captured["args"] == [
        str(executable),
        "verify",
        "/pa",
        "/all",
        str(app),
    ]
    assert kwargs["executable"] == str(executable)
    assert kwargs["shell"] is False
    assert kwargs["cwd"] == str(tmp_path)
    assert kwargs["stdin"] is subprocess.DEVNULL
    assert kwargs["close_fds"] is True
    assert kwargs["timeout"] == 15.0
    environment = kwargs["env"]
    assert isinstance(environment, dict)
    assert "PATH" not in environment
    assert not any(key.upper().startswith("SIGNTOOL_") for key in environment)


def test_process_isolation_native_launch_is_harmless(tmp_path: Path) -> None:
    """Launch a harmless system tool, never SignTool."""
    executable = _harmless_executable()
    app = tmp_path / "App.exe"
    app.write_bytes(b"MZ")
    result = SigntoolVerifier(
        executable,
        trusted_root=executable.parent,
        working_directory=tmp_path,
    ).verify(app)
    assert result.state in {"UNVERIFIED", "ERROR"}


def test_increment2_gate_blocks_host_verifier() -> None:
    assert PUBLISHER_IDENTITY_VERIFIED is False
    assert SigntoolVerifier.from_host(HostOS.WINDOWS) is None


def test_project_cannot_influence_executable_selection(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    planted = project / "signtool.exe"
    planted.write_bytes(_harmless_executable().read_bytes())
    monkeypatch.setenv("PATH", str(project))
    monkeypatch.setenv("ProgramFiles", str(project))
    monkeypatch.setenv("ProgramFiles(x86)", str(project))
    monkeypatch.setenv("ProgramW6432", str(project))
    found = find_trusted_signtool(HostOS.WINDOWS)
    assert found is None or found.executable != planted
    assert SigntoolVerifier.from_host(HostOS.WINDOWS) is None


def test_planted_signtool_marker_is_never_created(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    marker = tmp_path / "marker"
    script = project / "signtool.cmd"
    script.write_text(f'@echo off\r\ntype nul > "{marker}"\r\n', encoding="utf-8")
    monkeypatch.setenv("PATH", str(project))
    monkeypatch.setenv("ProgramFiles", str(project))
    monkeypatch.setenv("ProgramFiles(x86)", str(project))
    monkeypatch.setenv("ProgramW6432", str(project))
    find_trusted_signtool(HostOS.WINDOWS)
    SigntoolVerifier.from_host(HostOS.WINDOWS)
    assert not marker.exists()
