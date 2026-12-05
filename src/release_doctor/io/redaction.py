"""Secret-aware redaction.

Phase 5 adds pattern-based redaction so secret-bearing text cannot reach
evidence, logs, stdout, or a report. The patterns are shared with the static
secret scanner so detection and redaction cannot drift.

Redaction is deliberately conservative: it replaces the whole match with a
fixed marker and never echoes the matched value. A secret is never hashed or
partially printed by this module.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

# A PEM/OpenSSH private-key block. The bound prevents pathological input from
# making the expression scan an unbounded document.
_PRIVATE_KEY_RE = re.compile(
    r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY-----"
    r"[\s\S]{0,65536}?"
    r"-----END [A-Z0-9 ]{0,40}PRIVATE KEY-----"
)

# Well-known provider token prefixes. These are high-signal because the prefix
# is reserved by the provider; the length bound keeps ordinary prose from
# matching.
_PROVIDER_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_-])("
    r"sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|AKIA[0-9A-Z]{16}"
    r"|AIza[0-9A-Za-z_-]{35}"
    r"|glpat-[A-Za-z0-9_-]{20,}"
    r"|npm_[A-Za-z0-9]{36}"
    r")(?![A-Za-z0-9_-])"
)

# Assignment-shaped credential. The value group is redacted while the key name
# is preserved so a reader can still understand what was found.
_ASSIGNMENT_RE = re.compile(
    r"(?i)(?P<prefix>"
    r"(?<![A-Za-z0-9])(?:api[_-]?key|apikey|secret[_-]?key|client[_-]?secret|"
    r"access[_-]?token|auth[_-]?token|refresh[_-]?token|password|passwd|pwd)"
    r"(?![A-Za-z0-9])\s*[:=]\s*[\"']?)"
    r"(?P<value>[^\s\"'#;]{8,})"
)


@dataclass(frozen=True, slots=True)
class SecretPattern:
    """A detection class shared by the scanner and the redactor."""

    name: str
    pattern: re.Pattern[str]
    group: int = 0


SECRET_PATTERNS: tuple[SecretPattern, ...] = (
    SecretPattern("PRIVATE_KEY", _PRIVATE_KEY_RE),
    SecretPattern("PROVIDER_TOKEN", _PROVIDER_TOKEN_RE, group=1),
    SecretPattern("CREDENTIAL_ASSIGNMENT", _ASSIGNMENT_RE, group=2),
)

REDACTED = "[REDACTED]"
REDACTED_PRIVATE_KEY = "[REDACTED PRIVATE KEY]"
REDACTED_TOKEN = "[REDACTED TOKEN]"
REDACTED_CREDENTIAL = "[REDACTED CREDENTIAL]"

_MARKERS = {
    "PRIVATE_KEY": REDACTED_PRIVATE_KEY,
    "PROVIDER_TOKEN": REDACTED_TOKEN,
    "CREDENTIAL_ASSIGNMENT": REDACTED_CREDENTIAL,
}


class Redactor(Protocol):
    def redact(self, text: str) -> str:
        """Return text safe to place in evidence, logs, or reports."""
        ...


class NoopRedactor:
    """Pass-through redactor for callers that have no secret-bearing text."""

    def redact(self, text: str) -> str:
        return text


class PatternRedactor:
    """Replace known secret shapes with fixed markers."""

    def __init__(self, patterns: tuple[SecretPattern, ...] = SECRET_PATTERNS) -> None:
        self._patterns = patterns

    def redact(self, text: str) -> str:
        if not text:
            return text
        redacted = text
        for secret in self._patterns:
            if secret.name == "CREDENTIAL_ASSIGNMENT":
                redacted = secret.pattern.sub(_redact_assignment, redacted)
            else:
                redacted = secret.pattern.sub(_MARKERS[secret.name], redacted)
        return redacted


def _redact_assignment(match: re.Match[str]) -> str:
    value = match.group("value")
    if value.startswith("[REDACTED"):
        return match.group(0)
    return match.group("prefix") + REDACTED_CREDENTIAL


def redacted_length_summary(kind: str, length: int) -> str:
    """Return a safe summary that never includes the secret value."""
    return f"[REDACTED: {length}-char {kind}]"
