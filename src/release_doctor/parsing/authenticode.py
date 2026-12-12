"""Authenticode verification boundary.

The only external process the audit may run is Microsoft ``signtool verify`` with
a fixed argument list. It is used solely to report signature facts; it never
signs, timestamps, or executes the inspected file. When a trusted verifier is
absent the caller must report ``SKIPPED``/``CAPABILITY_UNAVAILABLE`` rather than
guessing.

Trust model (ADR-0027)
----------------------
The inspected project is untrusted input, so it must never be able to supply the
verifier. Discovery uses the OS-reported Program Files known folders, never the
``ProgramFiles`` environment variables. Every path component must be a real
directory or file with no reparse point, must pass the Windows ACL/volume checks,
and must remain a direct child of the previous component inside the resolved
OS-known root. ``PATH``, the current working directory, and the project or
artifact roots are never searched.

Increment 1 (this implementation) establishes directory confinement and process
isolation. It does **not** establish Microsoft publisher identity. Increment 2
must verify the tool with ``WinVerifyTrust`` and match a verified Microsoft
publisher identity. Until both increments pass, the auditor must not launch
SignTool and must report ``SKIPPED``/``CAPABILITY_UNAVAILABLE``. The interim
advisory mode is not authorized in V1.1.

The committed fixtures contain synthetic PE headers. A valid cryptographic
signature cannot be generated without a certificate and signing tool, so
fixtures exercise the capability boundary with an injected verifier in tests.
"""

from __future__ import annotations

import os
import re
import stat
import subprocess
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from release_doctor.domain.enums import HostOS
from release_doctor.parsing.pe import PeInfo, parse_pe
from release_doctor.platform.known_folders import known_folder_paths
from release_doctor.platform.windows_trust import (
    AclDecision,
    SecurityBackend,
    default_backend,
    inspect_acl_chain,
)

_MAX_OUTPUT_BYTES = 1024 * 1024
_TIMEOUT_SECONDS = 15.0

STATE_UNSIGNED = "UNSIGNED"
STATE_VALID = "VALID"
STATE_INVALID = "INVALID"
STATE_EXPIRED = "EXPIRED"
STATE_UNVERIFIED = "UNVERIFIED"
STATE_ERROR = "ERROR"

TRUST_BASIS_DIRECTORY_CONFINEMENT = "DIRECTORY_CONFINEMENT_ONLY"
TRUST_BASIS_PUBLISHER_VERIFIED = "PUBLISHER_VERIFIED"

# Increment 2 is not implemented: the expected Microsoft publisher identity has
# not been established from reliable evidence (ADR-0027 §7.4). Do not remove
# this gate, add an environment bypass, or expose an interim execution mode.
PUBLISHER_IDENTITY_VERIFIED = False

_SIGNTOOL_NAME = "signtool.exe"
_WINDOWS_KITS_BIN = (
    ("Windows Kits", "10", "bin"),
    ("Windows Kits", "8.1", "bin"),
)
_VERSION_RE = re.compile(r"^\d+(?:\.\d+)*$")
_ARCH_ORDER = ("x64", "x86", "arm64")
_ARCH_MACHINE = {
    "x64": 0x8664,
    "x86": 0x014C,
    "arm64": 0xAA64,
}
_HOST_ARCH_DIR = {
    "x86_64": "x64",
    "amd64": "x64",
    "arm64": "arm64",
    "aarch64": "arm64",
    "x86": "x86",
    "i386": "x86",
    "i686": "x86",
}
_FILE_ATTRIBUTE_REPARSE_POINT = 0x00000400
_MINIMAL_ENV_KEYS = ("SystemRoot", "windir", "TEMP", "TMP")
# Only positive failure markers produce an INVALID conclusion. Unrecognized
# output is UNVERIFIED so a foreign tool cannot block a release.
_INVALID_MARKERS = (
    "signtool error",
    "a certificate chain could not be built",
    "certificate chain processed",
    "the signature is invalid",
    "hash does not match",
    "not trusted",
    "verification failed",
    "error: 0x",
)
_SIGNER_RE = re.compile(r"Issued to:\s*(.+)", re.IGNORECASE)
_WHITESPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class TrustedTool:
    """A SignTool candidate discovered inside a validated SDK root.

    ``trust_basis`` is ``DIRECTORY_CONFINEMENT_ONLY`` until Increment 2 verifies
    the publisher. Only ``PUBLISHER_VERIFIED`` may be executed.
    """

    executable: Path
    root: Path
    trust_basis: str = TRUST_BASIS_DIRECTORY_CONFINEMENT
    sdk_version: str | None = None
    arch: str | None = None


@dataclass(frozen=True, slots=True)
class SignatureInfo:
    """Signature facts obtained from a verifier or from static PE inspection."""

    state: str
    signer: str | None = None
    timestamped: bool | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.state not in {
            STATE_UNSIGNED,
            STATE_VALID,
            STATE_INVALID,
            STATE_EXPIRED,
            STATE_UNVERIFIED,
            STATE_ERROR,
        }:
            raise ValueError(f"unknown signature state: {self.state}")

    @property
    def is_signed(self) -> bool:
        return self.state not in {STATE_UNSIGNED, STATE_UNVERIFIED, STATE_ERROR}


class SignatureVerifier(Protocol):
    def verify(self, path: Path) -> SignatureInfo:
        """Return signature facts for a file without executing it."""
        ...


def has_embedded_signature(pe_info: PeInfo) -> bool | None:
    """Return whether a PE has an embedded certificate table.

    ``None`` means the file is not a parseable PE. A ``False`` result is strong
    evidence of an unsigned executable, but catalog signing is not ruled out.
    """
    return pe_info.has_signature


def classify_reparse(
    *,
    attributes: int,
    reparse_tag: int | None,
    is_symlink: bool,
) -> str | None:
    """Return a rejection reason for a path entry, or ``None`` if it is plain.

    Any reparse point is rejected, including symlinks, junctions, mount points,
    and unknown third-party tags. The tag is used only for evidence.
    """
    if is_symlink:
        return "symbolic link"
    if not (attributes & _FILE_ATTRIBUTE_REPARSE_POINT):
        return None
    if reparse_tag is not None and reparse_tag == getattr(stat, "IO_REPARSE_TAG_SYMLINK", object()):
        return "symbolic link"
    if reparse_tag is not None and reparse_tag == getattr(
        stat, "IO_REPARSE_TAG_MOUNT_POINT", object()
    ):
        return "junction or mount point"
    if reparse_tag is not None and reparse_tag == getattr(
        stat, "IO_REPARSE_TAG_APPEXECLINK", object()
    ):
        return "app-execution alias"
    return "reparse point"


def path_reparse_reason(path: Path) -> str | None:
    """Inspect one path entry without following it."""
    is_junction = getattr(os.path, "isjunction", None)
    if is_junction is not None:
        try:
            if is_junction(path):
                return "junction or mount point"
        except OSError:
            return "path could not be inspected"
    try:
        info = os.lstat(path)
    except OSError:
        return "path could not be inspected"
    attributes = int(getattr(info, "st_file_attributes", 0))
    reparse_tag = getattr(info, "st_reparse_tag", None)
    return classify_reparse(
        attributes=attributes,
        reparse_tag=int(reparse_tag) if reparse_tag is not None else None,
        is_symlink=os.path.islink(path),
    )


def find_trusted_signtool(
    host_os: HostOS,
    *,
    host_arch: str | None = None,
    excluded_roots: Iterable[Path] = (),
    known_folders: Mapping[str, Path] | None = None,
    acl_backend: SecurityBackend | None = None,
) -> TrustedTool | None:
    """Return a confined SignTool candidate, or ``None``.

    ``None`` is returned on a non-Windows host, when no OS-known anchor exists,
    when the ACL backend is unavailable, when no SDK is installed, or when every
    candidate fails the path, ACL, reparse, PE, or architecture checks.

    The result is always ``DIRECTORY_CONFINEMENT_ONLY`` in this implementation.
    It is not executable until Increment 2 sets ``PUBLISHER_VERIFIED``.
    """
    if host_os is not HostOS.WINDOWS:
        return None

    folders = known_folders if known_folders is not None else known_folder_paths()
    backend = acl_backend if acl_backend is not None else default_backend()
    if backend is None:
        return None

    excluded = tuple(
        resolved for root in excluded_roots if (resolved := _resolved(root)) is not None
    )
    seen: set[str] = set()
    for base in folders.values():
        if not base.is_absolute():
            continue
        key = os.path.normcase(str(base))
        if key in seen:
            continue
        seen.add(key)
        tool = _search_program_files(base, host_arch, excluded, backend)
        if tool is not None:
            return tool
    return None


class SigntoolVerifier:
    """Run Microsoft ``signtool verify /pa /all`` with a fixed argument list.

    Construction from the host is gated on ``PUBLISHER_IDENTITY_VERIFIED``. In
    this implementation Increment 2 is not complete, so ``from_host`` always
    returns ``None`` and the audit never launches SignTool.
    """

    def __init__(
        self,
        executable: Path,
        *,
        trusted_root: Path,
        working_directory: Path | None = None,
        validator: Callable[[Path], bool] | None = None,
    ) -> None:
        self._executable = executable
        self._trusted_root = trusted_root
        self._working_directory = working_directory
        self._validator = validator

    @classmethod
    def from_host(
        cls,
        host_os: HostOS,
        *,
        host_arch: str | None = None,
        excluded_roots: Iterable[Path] = (),
        known_folders: Mapping[str, Path] | None = None,
        acl_backend: SecurityBackend | None = None,
    ) -> SigntoolVerifier | None:
        tool = find_trusted_signtool(
            host_os,
            host_arch=host_arch,
            excluded_roots=excluded_roots,
            known_folders=known_folders,
            acl_backend=acl_backend,
        )
        if tool is None:
            return None
        if not PUBLISHER_IDENTITY_VERIFIED:
            return None
        if tool.trust_basis != TRUST_BASIS_PUBLISHER_VERIFIED:
            return None
        return cls(
            tool.executable,
            trusted_root=tool.root,
            working_directory=tool.executable.parent,
            validator=lambda path: _revalidate_candidate(path, tool.root, acl_backend),
        )

    def verify(self, path: Path) -> SignatureInfo:
        executable = self._validated_executable()
        if executable is None:
            return SignatureInfo(
                state=STATE_ERROR,
                detail="the trusted SignTool executable is no longer available",
            )
        environment = {key: os.environ[key] for key in _MINIMAL_ENV_KEYS if key in os.environ}
        creationflags = 0
        if os.name == "nt":
            creationflags = int(getattr(subprocess, "CREATE_UNICODE_ENVIRONMENT", 0)) | int(
                getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        try:
            completed = subprocess.run(
                [
                    str(executable),
                    "verify",
                    "/pa",
                    "/all",
                    str(path),
                ],
                executable=str(executable),
                capture_output=True,
                text=True,
                timeout=_TIMEOUT_SECONDS,
                shell=False,
                check=False,
                env=environment,
                cwd=str(self._working_directory or executable.parent),
                stdin=subprocess.DEVNULL,
                close_fds=True,
                creationflags=creationflags,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            return SignatureInfo(
                state=STATE_ERROR,
                detail=_summarize(f"{type(exc).__name__}: {exc}"),
            )

        output = _bounded_output(completed.stdout, completed.stderr)
        return parse_signtool_output(output, returncode=completed.returncode)

    def _validated_executable(self) -> Path | None:
        executable = self._executable
        if not executable.is_absolute():
            return None
        if path_reparse_reason(executable) is not None:
            return None
        try:
            resolved = executable.resolve(strict=True)
            root = self._trusted_root.resolve(strict=True)
        except OSError:
            return None
        if not resolved.is_file() or not _is_within(resolved, root):
            return None
        if self._validator is not None and not self._validator(resolved):
            return None
        return resolved


def parse_signtool_output(output: str, *, returncode: int) -> SignatureInfo:
    """Translate Microsoft SignTool text into signature facts.

    Only unambiguous English markers are used. Positive success and failure
    phrases produce ``VALID``/``INVALID``; anything else becomes ``UNVERIFIED``
    so unrecognized or foreign output cannot fabricate a pass or block a release.
    """
    lowered = output.lower()
    signer = _signer(output)

    if "no signature found" in lowered or "is not signed" in lowered:
        return SignatureInfo(state=STATE_UNSIGNED, detail="no embedded signature found")
    if "expired" in lowered or "not yet valid" in lowered:
        return SignatureInfo(
            state=STATE_EXPIRED,
            signer=signer,
            detail="signing certificate is outside its validity period",
        )
    if returncode == 0 and (
        "successfully verified" in lowered or "number of files successfully verified" in lowered
    ):
        return SignatureInfo(
            state=STATE_VALID,
            signer=signer,
            timestamped="timestamp" in lowered,
            detail="signature verified",
        )
    if returncode != 0 and any(marker in lowered for marker in _INVALID_MARKERS):
        return SignatureInfo(
            state=STATE_INVALID,
            signer=signer,
            detail=_first_meaningful_line(output),
        )
    return SignatureInfo(
        state=STATE_UNVERIFIED,
        signer=signer,
        detail=_first_meaningful_line(output),
    )


def _search_program_files(
    base: Path,
    host_arch: str | None,
    excluded: tuple[Path, ...],
    backend: SecurityBackend,
) -> TrustedTool | None:
    base_resolved = _resolved(base)
    if base_resolved is None or path_reparse_reason(base) is not None:
        return None
    if not base_resolved.is_dir() or _is_excluded(base_resolved, excluded):
        return None
    if not _acl_ok([(base_resolved, True)], backend):
        return None

    for parts in _WINDOWS_KITS_BIN:
        kits = base_resolved.joinpath(parts[0])
        sdk = kits.joinpath(parts[1])
        bin_root = sdk.joinpath(parts[2])
        chain = [(base_resolved, True), (kits, True), (sdk, True), (bin_root, True)]
        if not _validate_directory_chain(chain, excluded, backend):
            continue
        tool = _search_bin_root(bin_root, host_arch, excluded, backend)
        if tool is not None:
            return tool
    return None


def _search_bin_root(
    bin_root: Path,
    host_arch: str | None,
    excluded: tuple[Path, ...],
    backend: SecurityBackend,
) -> TrustedTool | None:
    bin_resolved = _resolved(bin_root)
    if bin_resolved is None:
        return None
    try:
        versions = [
            child
            for child in bin_resolved.iterdir()
            if child.is_dir()
            and path_reparse_reason(child) is None
            and _VERSION_RE.fullmatch(child.name)
        ]
    except OSError:
        return None
    versions.sort(key=lambda path: (_version_key(path.name), path.name), reverse=True)
    for version in versions:
        if not _validate_directory_chain(
            [(bin_resolved, True), (version, True)], excluded, backend
        ):
            continue
        for arch in _arch_order(host_arch):
            arch_dir = version / arch
            if not _validate_directory_chain(
                [(version, True), (arch_dir, True)], excluded, backend
            ):
                continue
            candidate = arch_dir / _SIGNTOOL_NAME
            tool = _validate_candidate(
                candidate,
                arch_dir,
                bin_resolved,
                arch,
                version.name,
                excluded,
                backend,
            )
            if tool is not None:
                return tool
    return None


def _validate_directory_chain(
    entries: list[tuple[Path, bool]],
    excluded: tuple[Path, ...],
    backend: SecurityBackend,
) -> bool:
    previous: Path | None = None
    for path, _ in entries:
        if path_reparse_reason(path) is not None:
            return False
        resolved = _resolved(path)
        if resolved is None or not resolved.is_dir():
            return False
        if _is_excluded(resolved, excluded):
            return False
        if previous is not None and not _is_direct_child(resolved, previous):
            return False
        previous = resolved
    return _acl_ok(entries, backend)


def _validate_candidate(
    candidate: Path,
    arch_dir: Path,
    bin_root: Path,
    arch: str,
    sdk_version: str,
    excluded: tuple[Path, ...],
    backend: SecurityBackend,
) -> TrustedTool | None:
    if candidate.name.lower() != _SIGNTOOL_NAME:
        return None
    if path_reparse_reason(candidate) is not None:
        return None
    try:
        resolved = candidate.resolve(strict=True)
        root = bin_root.resolve(strict=True)
        parent = arch_dir.resolve(strict=True)
    except OSError:
        return None
    if not resolved.is_file() or not _is_within(resolved, root):
        return None
    if not _is_direct_child(resolved, parent):
        return None
    if _is_excluded(resolved, excluded):
        return None
    if not _acl_ok([(resolved, False)], backend):
        return None
    info = parse_pe(resolved)
    if not info.is_pe or info.error is not None or info.is_dll:
        return None
    if info.subsystem != 3:
        return None
    expected_machine = _ARCH_MACHINE.get(arch)
    if expected_machine is None or info.machine != expected_machine:
        return None
    return TrustedTool(
        executable=resolved,
        root=root,
        trust_basis=TRUST_BASIS_DIRECTORY_CONFINEMENT,
        sdk_version=sdk_version,
        arch=arch,
    )


def _revalidate_candidate(
    path: Path,
    root: Path,
    backend: SecurityBackend | None,
) -> bool:
    if path_reparse_reason(path) is not None:
        return False
    try:
        resolved = path.resolve(strict=True)
        root_resolved = root.resolve(strict=True)
    except OSError:
        return False
    if not resolved.is_file() or not _is_within(resolved, root_resolved):
        return False
    if backend is None:
        return False
    return _acl_ok([(resolved, False)], backend)


def _acl_ok(entries: list[tuple[Path, bool]], backend: SecurityBackend) -> bool:
    decision: AclDecision = inspect_acl_chain(entries, backend)
    return decision.ok


def _arch_order(host_arch: str | None) -> tuple[str, ...]:
    preferred = _HOST_ARCH_DIR.get((host_arch or "").lower())
    rest = tuple(arch for arch in _ARCH_ORDER if arch != preferred)
    return ((preferred,) if preferred else ()) + rest


def _version_key(name: str) -> tuple[int, ...]:
    return tuple(int(part) if part.isdigit() else -1 for part in name.split("."))


def _resolved(path: Path) -> Path | None:
    try:
        return path.resolve(strict=True)
    except OSError:
        return None


def _is_within(path: Path, root: Path) -> bool:
    try:
        common = os.path.commonpath([os.path.normcase(str(path)), os.path.normcase(str(root))])
    except ValueError:
        return False
    return common == os.path.normcase(str(root))


def _is_direct_child(path: Path, parent: Path) -> bool:
    return os.path.normcase(os.path.dirname(str(path))) == os.path.normcase(str(parent))


def _is_excluded(path: Path, excluded: tuple[Path, ...]) -> bool:
    return any(_is_within(path, root) for root in excluded)


def _bounded_output(stdout: str | None, stderr: str | None) -> str:
    combined = f"{stdout or ''}\n{stderr or ''}"
    if len(combined) > _MAX_OUTPUT_BYTES:
        return combined[:_MAX_OUTPUT_BYTES]
    return combined


def _signer(output: str) -> str | None:
    match = _SIGNER_RE.search(output)
    if match is None:
        return None
    value = _summarize(match.group(1))
    return value or None


def _first_meaningful_line(output: str) -> str:
    for line in output.splitlines():
        collapsed = _summarize(line)
        if collapsed:
            return collapsed
    return "verification did not produce a recognizable result"


def _summarize(value: str) -> str:
    collapsed = _WHITESPACE_RE.sub(" ", value).strip()
    return collapsed[:200]
