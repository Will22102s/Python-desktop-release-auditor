"""Static secret detection over bounded text.

The scanner never copies a secret value. A hit records the file, line, pattern
class, and the value length so evidence can say what was found without leaking
it. Binary files are not decoded.

Phase 5 scans project source and, when supplied, the release artifact. A secret
in a test fixture or documentation example is still reported, but with lower
confidence; the scanner does not silently ignore tests.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from release_doctor.io.redaction import SECRET_PATTERNS, SecretPattern

_PRIVATE_KEY_MARKER = re.compile(r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY-----")

_SECRET_FILE_NAMES = frozenset(
    {
        ".env",
        ".netrc",
        ".pgpass",
        ".htpasswd",
        "credentials.json",
        "secrets.json",
        "secret.json",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
    }
)
_SECRET_FILE_SUFFIXES = frozenset({".pfx", ".p12", ".key", ".jks", ".keystore", ".ppk"})
_ENV_EXAMPLE_SUFFIXES = frozenset({"example", "sample", "template", "dist", "defaults", "schema"})

_TEXT_SUFFIXES = frozenset(
    {
        ".bat",
        ".bash",
        ".cfg",
        ".cmd",
        ".conf",
        ".crt",
        ".csr",
        ".css",
        ".dockerfile",
        ".env",
        ".htm",
        ".html",
        ".ini",
        ".iss",
        ".js",
        ".json",
        ".jsx",
        ".key",
        ".md",
        ".nsi",
        ".pem",
        ".properties",
        ".ps1",
        ".py",
        ".pyw",
        ".rst",
        ".sh",
        ".spec",
        ".sql",
        ".toml",
        ".ts",
        ".tsx",
        ".txt",
        ".wxs",
        ".xml",
        ".yaml",
        ".yml",
        ".zsh",
    }
)
_TEXT_NAMES = frozenset(
    {
        ".env",
        ".gitignore",
        ".netrc",
        "dockerfile",
        "makefile",
        "pipfile",
        "procfile",
        "setup.cfg",
    }
)

# Values that are clearly placeholders, code expressions, or documentation.
_PLACEHOLDER_VALUES = frozenset(
    {
        "changeme",
        "change_me",
        "example",
        "placeholder",
        "password",
        "secret",
        "token",
        "your_api_key_here",
        "your-token-here",
    }
)


@dataclass(frozen=True, slots=True)
class SecretHit:
    """A redacted description of one detected secret."""

    rule_id: str
    path: str
    line: int
    pattern: str
    length: int
    severity: str
    confidence: str

    def summary(self) -> str:
        return f"{self.pattern.lower().replace('_', ' ')} of {self.length} characters"


def secret_file_kind(name: str) -> str | None:
    """Return a credential-file class for a file name, or ``None``.

    Example files such as ``.env.example`` are intentionally not credential
    files; they are documentation templates.
    """
    lowered = name.lower()
    if lowered == ".env":
        return "environment file"
    if lowered in _SECRET_FILE_NAMES:
        return "credential file"
    if lowered.startswith(".env."):
        suffix = lowered[len(".env.") :]
        if suffix and suffix not in _ENV_EXAMPLE_SUFFIXES:
            return "environment file"
        return None
    suffix = PurePosixPath(lowered).suffix
    if suffix in _SECRET_FILE_SUFFIXES:
        return f"private key or keystore file ({suffix})"
    return None


def is_scannable_text(name: str) -> bool:
    """Return whether a file is likely UTF-8 text worth secret scanning."""
    lowered = name.lower()
    if lowered in _TEXT_NAMES or lowered.startswith(".env"):
        return True
    if lowered.endswith("rc") and lowered.startswith("."):
        return True
    if secret_file_kind(name) is not None:
        return PurePosixPath(lowered).suffix not in {".pfx", ".p12", ".jks", ".keystore"}
    return PurePosixPath(lowered).suffix in _TEXT_SUFFIXES


def scan_text(text: str, *, path: str) -> tuple[SecretHit, ...]:
    """Return redacted secret hits for a decoded text document."""
    hits: list[SecretHit] = []
    residual = text

    private_key = _pattern("PRIVATE_KEY")
    if private_key is not None:
        for match in private_key.pattern.finditer(text):
            value = match.group(0)
            hits.append(
                SecretHit(
                    rule_id="SEC-001",
                    path=path,
                    line=text.count("\n", 0, match.start()) + 1,
                    pattern="PRIVATE_KEY",
                    length=len(value),
                    severity="CRITICAL",
                    confidence="HIGH",
                )
            )
        # Blank the key body so its lines cannot also match token or
        # assignment patterns.
        residual = private_key.pattern.sub(
            lambda match: _blank(match.group(0)),
            text,
        )

    provider = _pattern("PROVIDER_TOKEN")
    assignment = _pattern("CREDENTIAL_ASSIGNMENT")
    for number, line in enumerate(residual.splitlines(), start=1):
        provider_found = False
        if provider is not None:
            for match in provider.pattern.finditer(line):
                provider_found = True
                value = match.group(provider.group)
                hits.append(
                    SecretHit(
                        rule_id="SEC-003",
                        path=path,
                        line=number,
                        pattern="PROVIDER_TOKEN",
                        length=len(value),
                        severity="HIGH",
                        confidence="MEDIUM",
                    )
                )
        if provider_found or assignment is None:
            continue
        for match in assignment.pattern.finditer(line):
            value = match.group(assignment.group)
            if not _looks_like_secret(value):
                continue
            hits.append(
                SecretHit(
                    rule_id="SEC-003",
                    path=path,
                    line=number,
                    pattern="CREDENTIAL_ASSIGNMENT",
                    length=len(value),
                    severity="MEDIUM",
                    confidence="LOW",
                )
            )

    return tuple(sorted(hits, key=lambda hit: (hit.line, hit.rule_id, hit.pattern)))


def has_private_key_marker(text: str) -> bool:
    """Return whether a decoded text contains a private-key header."""
    return bool(_PRIVATE_KEY_MARKER.search(text))


def _pattern(name: str) -> SecretPattern | None:
    for secret in SECRET_PATTERNS:
        if secret.name == name:
            return secret
    return None


def _blank(value: str) -> str:
    return "".join("\n" if character == "\n" else " " for character in value)


def _looks_like_secret(value: str) -> bool:
    candidate = value.strip().strip("\"'")
    if len(candidate) < 12:
        return False
    if candidate.lower() in _PLACEHOLDER_VALUES:
        return False
    if any(character in candidate for character in "(){}[]<>\\"):
        return False
    if candidate.startswith(("$", ".", "os.", "self.", "str(", "int(", "None", "True", "False")):
        return False
    if "@" in candidate or "/" in candidate or ":" in candidate:
        return False
    if candidate.isidentifier() or candidate.isdigit():
        return False
    letters = sum(character.isalpha() for character in candidate)
    digits = sum(character.isdigit() for character in candidate)
    symbols = len(candidate) - letters - digits
    return letters >= 4 and (digits >= 1 or symbols >= 2 or len(candidate) >= 32)
