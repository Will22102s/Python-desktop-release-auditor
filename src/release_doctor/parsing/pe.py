"""Minimal, read-only Portable Executable (PE) header inspection.

Phase 4 reads PE headers with :mod:`struct`. It never loads, maps, imports, or
executes the executable. The parser is deliberately small: machine type,
subsystem, DLL flag, and whether a version resource is present.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

_MAX_HEADER_BYTES = 4096
_MAX_SECTION_TABLE_BYTES = 4096
_MAX_RESOURCE_BYTES = 2 * 1024 * 1024

_MACHINE_NAMES = {
    0x014C: "x86",
    0x0166: "mips",
    0x01C0: "arm",
    0x01C2: "thumb",
    0x01C4: "armv7",
    0x0200: "ia64",
    0x8664: "x86_64",
    0xAA64: "arm64",
}
_SUBSYSTEM_NAMES = {
    1: "native",
    2: "windows_gui",
    3: "windows_console",
    5: "os2_console",
    7: "posix_console",
    9: "windows_ce_gui",
    10: "efi_application",
    11: "efi_boot_service_driver",
    12: "efi_runtime_driver",
    13: "efi_rom",
    14: "xbox",
    16: "windows_boot_application",
}
_RT_VERSION = 16
_RESOURCE_DIRECTORY_ENTRY_SIZE = 8
_RESOURCE_DIRECTORY_HEADER_SIZE = 16
_RESOURCE_DATA_ENTRY_SIZE = 16


@dataclass(frozen=True, slots=True)
class PeSection:
    name: str
    virtual_address: int
    virtual_size: int
    raw_size: int
    raw_pointer: int


@dataclass(frozen=True, slots=True)
class PeInfo:
    """Facts extracted from a PE header without executing the file."""

    is_pe: bool
    machine: int | None = None
    machine_name: str | None = None
    subsystem: int | None = None
    subsystem_name: str | None = None
    is_dll: bool = False
    has_version_info: bool = False
    security_directory_size: int = 0
    error: str | None = None
    version_error: str | None = None

    @property
    def has_signature(self) -> bool | None:
        """Whether an embedded Authenticode certificate table is present.

        ``None`` means the file is not a parseable PE, so the question cannot be
        answered. A size of zero means no embedded signature; it does not rule
        out catalog signing.
        """
        if not self.is_pe or self.error is not None:
            return None
        return self.security_directory_size > 0


def parse_pe(path: Path) -> PeInfo:
    """Parse a PE file's header.

    A non-PE file returns ``PeInfo(is_pe=False)``. A malformed PE file returns
    ``PeInfo(is_pe=True, error=...)`` so callers can distinguish "not a PE" from
    "could not be parsed".
    """
    try:
        size = path.stat().st_size
    except OSError as exc:
        return PeInfo(
            is_pe=False, error=f"cannot stat file: {exc.strerror or exc.__class__.__name__}"
        )

    if path.is_symlink():
        return PeInfo(is_pe=False, error="refusing to follow symlink")

    if size < 0x40:
        return PeInfo(is_pe=False)

    try:
        with path.open("rb") as handle:
            dos_header = _read_at(handle, 0, 0x40)
            if len(dos_header) < 0x40 or dos_header[:2] != b"MZ":
                return PeInfo(is_pe=False)
            (pe_offset,) = struct.unpack_from("<I", dos_header, 0x3C)
            if pe_offset <= 0 or pe_offset + 24 > size:
                return PeInfo(is_pe=False, error="invalid PE header offset")
            signature = _read_at(handle, pe_offset, 24)
            if len(signature) < 24 or signature[:4] != b"PE\x00\x00":
                return PeInfo(is_pe=False)
            machine, section_count = struct.unpack_from("<HH", signature, 4)
            (optional_size,) = struct.unpack_from("<H", signature, 20)
            (characteristics,) = struct.unpack_from("<H", signature, 22)
            if optional_size == 0 or optional_size > _MAX_HEADER_BYTES:
                return PeInfo(
                    is_pe=True,
                    machine=machine,
                    machine_name=_MACHINE_NAMES.get(machine),
                    error="invalid optional-header size",
                )
            optional = _read_at(handle, pe_offset + 24, optional_size)
            if len(optional) < 70:
                return PeInfo(
                    is_pe=True,
                    machine=machine,
                    machine_name=_MACHINE_NAMES.get(machine),
                    error="truncated optional header",
                )
            (magic,) = struct.unpack_from("<H", optional, 0)
            if magic not in (0x10B, 0x20B):
                return PeInfo(
                    is_pe=True,
                    machine=machine,
                    machine_name=_MACHINE_NAMES.get(machine),
                    error=f"unsupported optional-header magic 0x{magic:04x}",
                )
            (subsystem,) = struct.unpack_from("<H", optional, 68)
            data_directory_offset = 96 if magic == 0x10B else 112
            number_of_directories = 0
            if len(optional) >= data_directory_offset:
                (number_of_directories,) = struct.unpack_from(
                    "<I", optional, data_directory_offset - 4
                )

            sections = _read_sections(
                handle,
                offset=pe_offset + 24 + optional_size,
                count=section_count,
                file_size=size,
            )
            resource_rva = 0
            resource_size = 0
            resource_directory = data_directory_offset + 16
            if number_of_directories > 2 and len(optional) >= resource_directory + 8:
                resource_rva, resource_size = struct.unpack_from(
                    "<II", optional, resource_directory
                )

            security_directory_size = 0
            security_directory = data_directory_offset + 32
            if number_of_directories > 4 and len(optional) >= security_directory + 8:
                _, security_directory_size = struct.unpack_from("<II", optional, security_directory)

            version_error: str | None = None
            has_version_info = False
            if resource_rva and resource_size:
                try:
                    has_version_info = _has_version_resource(
                        handle,
                        file_size=size,
                        sections=sections,
                        resource_rva=resource_rva,
                        resource_size=resource_size,
                    )
                except _PeReadError as exc:
                    version_error = str(exc)

            return PeInfo(
                is_pe=True,
                machine=machine,
                machine_name=_MACHINE_NAMES.get(machine),
                subsystem=subsystem,
                subsystem_name=_SUBSYSTEM_NAMES.get(subsystem),
                is_dll=bool(characteristics & 0x2000),
                has_version_info=has_version_info,
                security_directory_size=security_directory_size,
                version_error=version_error,
            )
    except OSError as exc:
        return PeInfo(
            is_pe=False,
            error=f"cannot read file: {exc.strerror or exc.__class__.__name__}",
        )


class _PeReadError(Exception):
    pass


def _read_at(handle: BinaryIO, offset: int, size: int) -> bytes:
    if offset < 0 or size < 0 or size > _MAX_RESOURCE_BYTES:
        raise _PeReadError("read outside the bounded PE parser limits")
    try:
        handle.seek(offset)
        return handle.read(size)
    except OSError as exc:
        raise _PeReadError(f"cannot read PE data: {exc}") from exc


def _read_sections(
    handle: BinaryIO,
    *,
    offset: int,
    count: int,
    file_size: int,
) -> tuple[PeSection, ...]:
    if count <= 0 or count > 96:
        return ()
    length = min(count * 40, _MAX_SECTION_TABLE_BYTES)
    data = _read_at(handle, offset, length)
    sections: list[PeSection] = []
    for index in range(min(count, len(data) // 40)):
        start = index * 40
        raw_name = data[start : start + 8].split(b"\x00", 1)[0]
        name = raw_name.decode("ascii", errors="replace")
        virtual_size, virtual_address, raw_size, raw_pointer = struct.unpack_from(
            "<IIII", data, start + 8
        )
        if raw_pointer >= file_size:
            continue
        sections.append(
            PeSection(
                name=name,
                virtual_address=virtual_address,
                virtual_size=virtual_size,
                raw_size=raw_size,
                raw_pointer=raw_pointer,
            )
        )
    return tuple(sections)


def _rva_to_offset(rva: int, sections: tuple[PeSection, ...]) -> int | None:
    for section in sections:
        span = max(section.virtual_size, section.raw_size)
        if section.virtual_address <= rva < section.virtual_address + span:
            return section.raw_pointer + (rva - section.virtual_address)
    return None


def _has_version_resource(
    handle: BinaryIO,
    *,
    file_size: int,
    sections: tuple[PeSection, ...],
    resource_rva: int,
    resource_size: int,
) -> bool:
    base = _rva_to_offset(resource_rva, sections)
    if base is None or base < 0 or base >= file_size:
        raise _PeReadError("resource directory is outside the file")

    def read_directory(relative: int) -> tuple[tuple[int, int], ...]:
        offset = base + relative
        header = _read_at(handle, offset, _RESOURCE_DIRECTORY_HEADER_SIZE)
        if len(header) < _RESOURCE_DIRECTORY_HEADER_SIZE:
            raise _PeReadError("truncated resource directory header")
        named, ids = struct.unpack_from("<HH", header, 12)
        count = named + ids
        if count > 512:
            raise _PeReadError("resource directory entry count exceeds the parser limit")
        entries = _read_at(
            handle,
            offset + _RESOURCE_DIRECTORY_HEADER_SIZE,
            count * _RESOURCE_DIRECTORY_ENTRY_SIZE,
        )
        if len(entries) < count * _RESOURCE_DIRECTORY_ENTRY_SIZE:
            raise _PeReadError("truncated resource directory entries")
        result: list[tuple[int, int]] = []
        for index in range(count):
            entry_offset = index * _RESOURCE_DIRECTORY_ENTRY_SIZE
            name_or_id, target = struct.unpack_from("<II", entries, entry_offset)
            result.append((name_or_id, target))
        return tuple(result)

    root = read_directory(0)
    for name_or_id, target in root:
        if name_or_id != _RT_VERSION or not target & 0x80000000:
            continue
        for _, first_target in read_directory(target & 0x7FFFFFFF):
            if not first_target & 0x80000000:
                continue
            for _, second_target in read_directory(first_target & 0x7FFFFFFF):
                if second_target & 0x80000000:
                    continue
                data_entry = _read_at(
                    handle,
                    base + second_target,
                    _RESOURCE_DATA_ENTRY_SIZE,
                )
                if len(data_entry) < _RESOURCE_DATA_ENTRY_SIZE:
                    raise _PeReadError("truncated resource data entry")
                data_rva, data_size = struct.unpack_from("<II", data_entry, 0)
                if data_size <= 0 or data_size > _MAX_RESOURCE_BYTES:
                    continue
                data_offset = _rva_to_offset(data_rva, sections)
                if data_offset is None or data_offset + data_size > file_size:
                    continue
                payload = _read_at(handle, data_offset, data_size)
                marker = (
                    b"V\x00S\x00_\x00V\x00E\x00R\x00S\x00I\x00O\x00N\x00_\x00I\x00N\x00F\x00O\x00"
                )
                if marker in payload:
                    return True
    return False
