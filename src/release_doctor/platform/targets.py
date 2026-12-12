"""Target platform parsing.

A target is what the release is for. It is never inferred from the host unless
a caller explicitly asks for that behavior (not provided in Phase 1).
"""

from __future__ import annotations

from collections.abc import Iterable

from release_doctor.domain.enums import HostOS, TargetSource
from release_doctor.domain.models import TargetSpec

_OS_ALIASES = {
    "win": HostOS.WINDOWS,
    "windows": HostOS.WINDOWS,
    "linux": HostOS.LINUX,
    "mac": HostOS.MACOS,
    "macos": HostOS.MACOS,
    "darwin": HostOS.MACOS,
}

_ARCH_ALIASES = {
    "x64": "x86_64",
    "x86_64": "x86_64",
    "amd64": "x86_64",
    "x86": "x86",
    "i386": "x86",
    "i686": "x86",
    "arm64": "arm64",
    "aarch64": "arm64",
}

_TARGET_ARCH_LABEL = {"x86_64": "x64", "x86": "x86", "arm64": "arm64"}

# ADR-0026: artifact, framework, and signature coverage is Windows-first in V1/V1.1.
VALIDATED_TARGET_OSES: frozenset[HostOS] = frozenset({HostOS.WINDOWS})


def normalize_arch(machine: str) -> str:
    """Normalize an architecture name to x86_64, x86, arm64, or unknown."""
    return _ARCH_ALIASES.get(machine.strip().lower(), "unknown")


def parse_target(raw: str | None) -> TargetSpec:
    """Parse ``windows-x64``-style target ids.

    ``None`` means the target is unknown. Phase 1 never guesses it from the host.
    """
    if raw is None or not raw.strip():
        return TargetSpec(
            id="unknown",
            os=HostOS.UNKNOWN,
            arch="unknown",
            source=TargetSource.UNKNOWN,
        )

    value = raw.strip().lower()
    if "-" not in value:
        raise ValueError(f"invalid target {raw!r}; expected <os>-<arch>")
    os_name, arch_name = value.split("-", 1)
    target_os = _OS_ALIASES.get(os_name)
    if target_os is None:
        raise ValueError(f"unsupported target OS in {raw!r}")
    arch = normalize_arch(arch_name)
    if arch == "unknown":
        raise ValueError(f"unsupported target architecture in {raw!r}")
    arch_label = _TARGET_ARCH_LABEL[arch]
    return TargetSpec(
        id=f"{target_os.value}-{arch_label}",
        os=target_os,
        arch=arch,
        source=TargetSource.EXPLICIT,
    )


def target_is_outside_validated_coverage(target: TargetSpec) -> bool:
    """Return whether a known target OS has no validated release coverage."""
    return target.os is not HostOS.UNKNOWN and target.os not in VALIDATED_TARGET_OSES


def target_coverage_gap(target: TargetSpec) -> str | None:
    """Return the visible audit-level coverage-gap reason for a target, if any."""
    if target.source is TargetSource.UNKNOWN or target.os is HostOS.UNKNOWN:
        return "target platform is unknown; pass --target (for example windows-x64)"
    if target_is_outside_validated_coverage(target):
        return f"target {target.id} is outside validated release coverage (Windows targets only)"
    return None


def target_matches(applies_to: Iterable[str], target: TargetSpec) -> bool:
    """Return whether a rule/module applies to the selected target."""
    values = set(applies_to)
    return "*" in values or target.id in values
