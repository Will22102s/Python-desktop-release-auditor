"""Deterministic minimal PE files for artifact tests.

The bytes are synthetic and contain no executable code. They exist so PE header
and resource-directory tests do not depend on downloaded binaries.
"""

from __future__ import annotations

import struct

_PE_OFFSET = 0x80
_OPTIONAL_OFFSET = _PE_OFFSET + 24
_OPTIONAL_SIZE = 0xF0
_SECTION_OFFSET = _OPTIONAL_OFFSET + _OPTIONAL_SIZE
_SECTION_RVA = 0x2000
_SECTION_RAW = 0x200
_VERSION_RVA = 0x2100
_FILE_SIZE = 0x400


def build_pe(
    *,
    machine: int = 0x8664,
    subsystem: int = 2,
    is_dll: bool = False,
    has_version_info: bool = True,
    has_signature: bool = False,
) -> bytes:
    """Return a minimal but structurally valid PE image.

    ``has_signature`` writes a non-empty certificate-table entry and a synthetic
    blob. The blob is not a cryptographically valid Authenticode signature; it
    only exercises the static "signature present" boundary.
    """
    data = bytearray(_FILE_SIZE)
    data[0:2] = b"MZ"
    struct.pack_into("<I", data, 0x3C, _PE_OFFSET)

    data[_PE_OFFSET : _PE_OFFSET + 4] = b"PE\x00\x00"
    struct.pack_into("<H", data, _PE_OFFSET + 4, machine)
    struct.pack_into("<H", data, _PE_OFFSET + 6, 1)
    struct.pack_into("<I", data, _PE_OFFSET + 8, 0)
    struct.pack_into("<I", data, _PE_OFFSET + 12, 0)
    struct.pack_into("<I", data, _PE_OFFSET + 16, 0)
    struct.pack_into("<H", data, _PE_OFFSET + 20, _OPTIONAL_SIZE)
    characteristics = 0x0022 | (0x2000 if is_dll else 0)
    struct.pack_into("<H", data, _PE_OFFSET + 22, characteristics)

    optional = _OPTIONAL_OFFSET
    struct.pack_into("<H", data, optional, 0x20B)
    struct.pack_into("<I", data, optional + 4, 0x200)
    struct.pack_into("<I", data, optional + 8, 0x200)
    struct.pack_into("<I", data, optional + 16, 0x1000)
    struct.pack_into("<I", data, optional + 20, 0x1000)
    struct.pack_into("<Q", data, optional + 24, 0x140000000)
    struct.pack_into("<I", data, optional + 32, 0x1000)
    struct.pack_into("<I", data, optional + 36, 0x200)
    struct.pack_into("<HH", data, optional + 40, 6, 0)
    struct.pack_into("<HH", data, optional + 44, 0, 0)
    struct.pack_into("<HH", data, optional + 48, 6, 0)
    struct.pack_into("<I", data, optional + 52, 0)
    struct.pack_into("<I", data, optional + 56, 0x3000)
    struct.pack_into("<I", data, optional + 60, 0x200)
    struct.pack_into("<I", data, optional + 64, 0)
    struct.pack_into("<H", data, optional + 68, subsystem)
    struct.pack_into("<H", data, optional + 70, 0)
    struct.pack_into("<Q", data, optional + 72, 0x100000)
    struct.pack_into("<Q", data, optional + 80, 0x1000)
    struct.pack_into("<Q", data, optional + 88, 0x100000)
    struct.pack_into("<Q", data, optional + 96, 0x1000)
    struct.pack_into("<I", data, optional + 104, 0)
    struct.pack_into("<I", data, optional + 108, 16)
    resource_size = 0x200 if has_version_info else 0
    struct.pack_into("<II", data, optional + 112 + 16, _SECTION_RVA, resource_size)
    security_offset = 0x380 if has_signature else 0
    security_size = 0x80 if has_signature else 0
    struct.pack_into("<II", data, optional + 112 + 32, security_offset, security_size)

    section = _SECTION_OFFSET
    data[section : section + 8] = b".rsrc\x00\x00\x00"
    struct.pack_into("<I", data, section + 8, 0x200)
    struct.pack_into("<I", data, section + 12, _SECTION_RVA)
    struct.pack_into("<I", data, section + 16, 0x200)
    struct.pack_into("<I", data, section + 20, _SECTION_RAW)
    struct.pack_into("<I", data, section + 36, 0x40000040)

    if has_version_info:
        _write_resource_directory(data)
        version = _version_info()
        data[0x300 : 0x300 + len(version)] = version
    if has_signature:
        # Synthetic certificate-table placeholder; never parsed as a signature.
        data[security_offset : security_offset + 8] = b"SYNTHCER"
    return bytes(data)


def _write_resource_directory(data: bytearray) -> None:
    base = _SECTION_RAW
    # Root directory: one ID entry (RT_VERSION = 16).
    struct.pack_into("<HH", data, base + 12, 0, 1)
    struct.pack_into("<II", data, base + 16, 16, 0x80000018)
    # Type subdirectory: one name entry.
    struct.pack_into("<HH", data, base + 0x18 + 12, 0, 1)
    struct.pack_into("<II", data, base + 0x18 + 16, 1, 0x80000030)
    # Name subdirectory: one language entry.
    struct.pack_into("<HH", data, base + 0x30 + 12, 0, 1)
    struct.pack_into("<II", data, base + 0x30 + 16, 0x409, 0x48)
    # Data entry points at the version resource.
    version = _version_info()
    struct.pack_into("<II", data, base + 0x48, _VERSION_RVA, len(version))


def _version_info() -> bytes:
    key = "VS_VERSION_INFO".encode("utf-16le") + b"\x00\x00"
    fixed = struct.pack(
        "<13I",
        0xFEEF04BD,
        0x00010000,
        0x00010000,
        0x00000000,
        0x00010000,
        0x00000000,
        0x3F,
        0x00000000,
        0x00040004,
        0x00000001,
        0x00000000,
        0x00000000,
        0x00000000,
    )
    length = 6 + len(key) + len(fixed)
    return struct.pack("<HHH", length, len(fixed), 0) + key + fixed
