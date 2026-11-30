"""Host capability detection.

Capabilities are facts about the machine running the audit. They are never
inferred from the target platform.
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

    capabilities = {
        "HOST_WINDOWS": host_os is HostOS.WINDOWS,
        "HOST_LINUX": host_os is HostOS.LINUX,
        "HOST_MACOS": host_os is HostOS.MACOS,
        "SIGNTOOL": _which_any("signtool", "signtool.exe"),
        "WINVERIFYTRUST": host_os is HostOS.WINDOWS,
        "MSITOOLS": _which_any("msiinfo", "msiexec", "msiexec.exe"),
        "SEVENZIP": _which_any("7z", "7za", "7zz"),
        "PE_PARSER": True,
    }
    return HostInfo(
        os=host_os,
        arch=normalize_arch(platform.machine()),
        python_version=platform.python_version(),
        capabilities=capabilities,
    )


def _which_any(*names: str) -> bool:
    return any(shutil.which(name) is not None for name in names)


def missing_capabilities(host: HostInfo, required: Iterable[str]) -> tuple[str, ...]:
    """Return required capability names the host does not provide."""
    return tuple(
        capability for capability in required if not host.capabilities.get(capability, False)
    )
