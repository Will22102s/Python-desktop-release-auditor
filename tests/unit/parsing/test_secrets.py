"""Static secret detection and redaction tests."""

from __future__ import annotations

from release_doctor.io.redaction import PatternRedactor
from release_doctor.parsing.secrets import (
    is_scannable_text,
    scan_text,
    secret_file_kind,
)

_FAKE_PEM = (
    "-----BEGIN RSA PRIVATE KEY-----\n"
    "MIIEowIBAAKCAQEAfixturefixturefixturefixturefixturefixture\n"
    "-----END RSA PRIVATE KEY-----\n"
)
_FAKE_OPENAI = "sk-proj-FAKE000000000000000000000000000000000000000000"
_FAKE_GITHUB = "ghp_FAKE000000000000000000000000000000"


def test_private_key_block_is_critical() -> None:
    hits = scan_text(f"before\n{_FAKE_PEM}after\n", path="key.pem")
    assert len(hits) == 1
    hit = hits[0]
    assert hit.rule_id == "SEC-001"
    assert hit.line == 2
    assert hit.severity == "CRITICAL"
    assert hit.confidence == "HIGH"


def test_provider_token_is_detected_without_value() -> None:
    hits = scan_text(f"OPENAI_API_KEY={_FAKE_OPENAI}\n", path=".env")
    assert len(hits) == 1
    hit = hits[0]
    assert hit.rule_id == "SEC-003"
    assert hit.pattern == "PROVIDER_TOKEN"
    assert hit.line == 1
    assert _FAKE_OPENAI not in hit.summary()
    assert str(hit.length) in hit.summary()


def test_github_token_is_detected() -> None:
    hits = scan_text(f"token: {_FAKE_GITHUB}\n", path="config.py")
    assert any(hit.pattern == "PROVIDER_TOKEN" for hit in hits)


def test_placeholder_assignment_is_not_detected() -> None:
    hits = scan_text('password = "changeme"\n', path="settings.py")
    assert hits == ()


def test_code_expression_is_not_detected() -> None:
    hits = scan_text("password = get_password_from_store()\n", path="settings.py")
    assert hits == ()


def test_credential_assignment_is_low_confidence() -> None:
    hits = scan_text('DATABASE_PASSWORD = "fixture-password-9f3a2b1c7d"\n', path="config.py")
    assert len(hits) == 1
    assert hits[0].pattern == "CREDENTIAL_ASSIGNMENT"
    assert hits[0].severity == "MEDIUM"
    assert hits[0].confidence == "LOW"


def test_credential_file_names() -> None:
    assert secret_file_kind(".env") == "environment file"
    assert secret_file_kind(".env.production") == "environment file"
    assert secret_file_kind(".env.example") is None
    assert secret_file_kind(".env.sample") is None
    assert secret_file_kind("id_rsa") == "credential file"
    assert secret_file_kind("release.pfx") is not None
    assert secret_file_kind("public.pem") is None
    assert secret_file_kind("main.py") is None


def test_scannable_text_selection() -> None:
    assert is_scannable_text(".env")
    assert is_scannable_text("main.py")
    assert is_scannable_text("app.spec")
    assert not is_scannable_text("app.exe")
    assert not is_scannable_text("logo.png")


def test_redactor_removes_private_key_and_tokens() -> None:
    redactor = PatternRedactor()
    text = f"{_FAKE_PEM}\nOPENAI_API_KEY={_FAKE_OPENAI}\npassword = 'fixture-password-9f3a2b1c7d'\n"
    redacted = redactor.redact(text)
    assert _FAKE_PEM.splitlines()[1] not in redacted
    assert _FAKE_OPENAI not in redacted
    assert "fixture-password-9f3a2b1c7d" not in redacted
    assert "[REDACTED" in redacted
    assert "OPENAI_API_KEY=" in redacted
    assert "password" in redacted


def test_redactor_is_idempotent() -> None:
    redactor = PatternRedactor()
    once = redactor.redact(f"OPENAI_API_KEY={_FAKE_OPENAI}\n")
    twice = redactor.redact(once)
    assert once == twice


def test_scan_result_is_deterministic() -> None:
    text = f"{_FAKE_PEM}OPENAI_API_KEY={_FAKE_OPENAI}\n"
    first = scan_text(text, path="a.env")
    second = scan_text(text, path="a.env")
    assert first == second
