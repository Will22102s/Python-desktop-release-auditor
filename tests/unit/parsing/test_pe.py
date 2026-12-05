"""PE header parser tests."""

from __future__ import annotations

from pathlib import Path

from tests.support.pe_builder import build_pe

from release_doctor.parsing.pe import parse_pe


def write(path: Path, data: bytes) -> Path:
    path.write_bytes(data)
    return path


def test_parses_x64_gui_executable_with_version_info(tmp_path: Path) -> None:
    info = parse_pe(write(tmp_path / "app.exe", build_pe()))
    assert info.is_pe is True
    assert info.machine == 0x8664
    assert info.machine_name == "x86_64"
    assert info.subsystem == 2
    assert info.subsystem_name == "windows_gui"
    assert info.is_dll is False
    assert info.has_version_info is True
    assert info.error is None


def test_parses_x86_console_executable_without_version_info(tmp_path: Path) -> None:
    info = parse_pe(
        write(
            tmp_path / "app.exe",
            build_pe(machine=0x014C, subsystem=3, has_version_info=False),
        )
    )
    assert info.machine_name == "x86"
    assert info.subsystem_name == "windows_console"
    assert info.has_version_info is False


def test_detects_dll_flag(tmp_path: Path) -> None:
    info = parse_pe(write(tmp_path / "plugin.dll", build_pe(is_dll=True)))
    assert info.is_dll is True


def test_non_pe_file_is_not_pe(tmp_path: Path) -> None:
    info = parse_pe(write(tmp_path / "notes.txt", b"not an executable\n"))
    assert info.is_pe is False
    assert info.error is None


def test_truncated_pe_reports_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    data[0x3C:0x40] = b"\xff\xff\xff\x7f"
    info = parse_pe(write(tmp_path / "broken.exe", bytes(data)))
    assert info.is_pe is False
    assert info.error is not None


def test_malformed_resource_directory_reports_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    # Corrupt the resource directory entry count so the bounded parser fails.
    data[0x200 + 14 : 0x200 + 16] = b"\xff\xff"
    info = parse_pe(write(tmp_path / "bad-resource.exe", bytes(data)))
    assert info.is_pe is True
    assert info.version_error is not None


def test_small_file_is_not_pe(tmp_path: Path) -> None:
    info = parse_pe(write(tmp_path / "small.exe", b"MZ"))
    assert info.is_pe is False
    assert info.error is None


def test_mz_without_pe_header_is_not_pe(tmp_path: Path) -> None:
    data = bytearray(0x40)
    data[0:2] = b"MZ"
    data[0x3C:0x40] = (0x80).to_bytes(4, "little")
    info = parse_pe(write(tmp_path / "no-pe.exe", bytes(data)))
    assert info.is_pe is False
    assert info.error is not None


def test_invalid_optional_header_size_reports_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    data[0x80 + 20 : 0x80 + 22] = b"\x00\x00"
    info = parse_pe(write(tmp_path / "bad-optional.exe", bytes(data)))
    assert info.is_pe is True
    assert info.error is not None


def test_truncated_optional_header_reports_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    data[0x80 + 20 : 0x80 + 22] = (10).to_bytes(2, "little")
    info = parse_pe(write(tmp_path / "truncated-optional.exe", bytes(data)))
    assert info.is_pe is True
    assert info.error is not None


def test_unsupported_optional_magic_reports_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    data[0x98:0x9A] = b"\x99\x09"
    info = parse_pe(write(tmp_path / "bad-magic.exe", bytes(data)))
    assert info.is_pe is True
    assert info.error is not None


def test_resource_directory_outside_file_reports_version_error(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    # Resource data directory RVA is at optional offset 112 + 16.
    data[0x98 + 112 + 16 : 0x98 + 112 + 20] = (0x9000).to_bytes(4, "little")
    info = parse_pe(write(tmp_path / "bad-rva.exe", bytes(data)))
    assert info.is_pe is True
    assert info.version_error is not None


def test_oversized_resource_data_is_not_version_info(tmp_path: Path) -> None:
    data = bytearray(build_pe())
    # The version data-entry size field is at resource offset 0x48 + 4.
    data[0x200 + 0x48 + 4 : 0x200 + 0x48 + 8] = (3 * 1024 * 1024).to_bytes(4, "little")
    info = parse_pe(write(tmp_path / "large-resource.exe", bytes(data)))
    assert info.is_pe is True
    assert info.has_version_info is False
    assert info.version_error is None


def test_broken_symlink_reports_stat_error(tmp_path: Path) -> None:
    target = tmp_path / "broken.exe"
    target.symlink_to(tmp_path / "missing.exe")
    info = parse_pe(target)
    assert info.is_pe is False
    assert info.error is not None


def test_symlinked_pe_is_not_followed(tmp_path: Path) -> None:
    real = write(tmp_path / "real.exe", build_pe())
    link = tmp_path / "link.exe"
    link.symlink_to(real)
    info = parse_pe(link)
    assert info.is_pe is False
    assert info.error is not None
