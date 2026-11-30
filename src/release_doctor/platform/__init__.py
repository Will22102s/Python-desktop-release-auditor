"""Host and target platform handling."""

from release_doctor.platform.capabilities import detect_host, missing_capabilities
from release_doctor.platform.targets import normalize_arch, parse_target, target_matches

__all__ = [
    "detect_host",
    "missing_capabilities",
    "normalize_arch",
    "parse_target",
    "target_matches",
]
