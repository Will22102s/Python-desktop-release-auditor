"""Host capability detection.

Capabilities are facts about the machine running the audit. They are never
inferred from the target platform.

``SIGNTOOL`` is true only when a Microsoft SignTool candidate is confined to an
OS-anchored, ACL-verified Windows SDK root **and** its publisher identity has
been verified under ADR-0027 Increment 2. In this implementation Increment 2 is
blocked because the expected Microsoft publisher identity has not been
established from reliable evidence, so ``SIGNTOOL`` is false and the signature
checks remain ``SKIPPED``/``CAPABILITY_UNAVAILABLE``. ``PATH``, the current
working directory, environment variables, and the inspected project are never
treated as evidence of trust.
"""

from __future__ import annotations

import platform
import shutil
from collections.abc import Iterable

from release_doctor.domain.enums import HostOS
from release_doctor.domain.models import HostInfo
from release_doctor.platform.targets import normalize_arch


def detect_host() -> HostInfo:
    system = platform.system().lower()
    if system == "windows":
        host_os = HostOS.WINDOWS
    elif system == "darwin":
        host_os = HostOS.MACOS
    elif system == "linux":
        host_os = HostOS.LINUX
    else:
        host_os = HostOS.UNKNOWN

    arch = normalize_arch(platform.machine())
    capabilities = {
        "HOST_WINDOWS": host_os is HostOS.WINDOWS,
        "HOST_LINUX": host_os is HostOS.LINUX,
        "HOST_MACOS": host_os is HostOS.MACOS,
        "SIGNTOOL": _publisher_verified_signtool(host_os, arch),
        "WINVERIFYTRUST": host_os is HostOS.WINDOWS,
        "MSITOOLS": _which_any("msiinfo", "msiexec", "msiexec.exe"),
        "SEVENZIP": _which_any("7z", "7za", "7zz"),
        "PE_PARSER": True,
    }
    return HostInfo(
        os=host_os,
        arch=arch,
        python_version=platform.python_version(),
        capabilities=capabilities,
    )


def _publisher_verified_signtool(host_os: HostOS, arch: str) -> bool:
    """Return whether a publisher-verified SignTool is available.

    The import is local to avoid a package import cycle: ``authenticode``
    imports the ``platform`` package for known folders and ACL checks, while
    this module is imported by ``platform/__init__``.
    """
    if host_os is not HostOS.WINDOWS:
        return False
    from release_doctor.parsing.authenticode import (
        PUBLISHER_IDENTITY_VERIFIED,
        TRUST_BASIS_PUBLISHER_VERIFIED,
        find_trusted_signtool,
    )

    tool = find_trusted_signtool(host_os, host_arch=arch)
    if tool is None:
        return False
    return PUBLISHER_IDENTITY_VERIFIED and tool.trust_basis == TRUST_BASIS_PUBLISHER_VERIFIED


def _which_any(*names: str) -> bool:
    return any(shutil.which(name) is not None for name in names)


def missing_capabilities(host: HostInfo, required: Iterable[str]) -> tuple[str, ...]:
    """Return required capability names the host does not provide."""
    return tuple(
        capability for capability in required if not host.capabilities.get(capability, False)
    )
