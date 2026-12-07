"""Phase 8 packaging, documentation, and release-surface tests."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from release_doctor.version import __version__

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_DOCUMENTS = (
    "SKILL.md",
    "README.md",
    "CHANGELOG.md",
    "docs/CLI.md",
    "docs/TROUBLESHOOTING.md",
    "docs/LIMITATIONS.md",
    "docs/RELEASING.md",
    "docs/security/PHASE_8_SECURITY_REVIEW.md",
    "docs/phases/PHASE_08.md",
    "docs/adr/ADR-0019-agensi-skill-packaging-and-cli-orchestration.md",
    ".github/workflows/ci.yml",
    ".github/workflows/release.yml",
    "scripts/doctor.py",
    "scripts/check_security_invariants.py",
    "scripts/benchmark_large_project.py",
)

LINKED_DOCUMENTS = (
    "SKILL.md",
    "docs/CLI.md",
    "docs/TROUBLESHOOTING.md",
    "docs/LIMITATIONS.md",
    "docs/RELEASING.md",
    "docs/security/PHASE_8_SECURITY_REVIEW.md",
    "docs/phases/PHASE_08.md",
)

_MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _run(
    script: Path,
    *args: str,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        env=env,
    )


def _pythonpath_env() -> dict[str, str]:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH")
    src = str(ROOT / "src")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{existing}" if existing else src
    return env


def _relative_links(text: str) -> list[str]:
    links: list[str] = []
    for raw in _MARKDOWN_LINK.findall(text):
        target = raw.strip()
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        target = target.split("#", 1)[0]
        if target:
            links.append(target)
    return links


@pytest.mark.parametrize("relative", REQUIRED_DOCUMENTS)
def test_phase8_artifacts_exist(relative: str) -> None:
    assert (ROOT / relative).is_file(), f"missing Phase 8 artifact: {relative}"


def test_bundled_launcher_prints_version() -> None:
    completed = _run(ROOT / "scripts" / "doctor.py", "--version")
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == f"doctor {__version__}"


def _without_embedded_provisioning_code(text: str) -> str:
    """Remove the shared verifier and sanitizer bodies before checking the skill prose."""

    text = re.sub(
        r"<<'SANITIZER'.*?\nSANITIZER\n",
        "\n",
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"<<'VERIFIER'.*?\nVERIFIER\n",
        "\n",
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        r"\$SanitizerCode = @'.*?\n'@\n",
        "\n",
        text,
        flags=re.DOTALL,
    )
    return re.sub(
        r"\$VerifierCode = @'.*?\n'@\n",
        "\n",
        text,
        flags=re.DOTALL,
    )


def test_skill_is_an_orchestrator_not_a_second_engine() -> None:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert text.startswith("---\n")
    frontmatter = text.split("---", 2)[1]
    assert "name: python-desktop-release-auditor" in frontmatter
    assert "description:" in frontmatter
    assert "doctor audit" in text
    assert "release-doctor-report.json" in text
    assert "--ci" in text
    assert "do not invent" in text.lower()
    assert "clean-machine" in text.lower()
    # The skill may embed only the shared provisioning verifier and Git-error sanitizer.
    # It must not embed a rule implementation, a report writer, or a second diagnostic engine.
    prose = _without_embedded_provisioning_code(text)
    assert "class " not in prose
    assert "def " not in prose
    assert "import release_doctor" not in prose
    assert "from release_doctor" not in prose


def test_ci_matrix_covers_windows_linux_and_supported_python() -> None:
    text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for token in ("ubuntu-latest", "windows-latest", '"3.11"', '"3.12"', '"3.13"'):
        assert token in text
    for token in ("ruff check", "ruff format --check", "mypy src", "pytest", "scripts/doctor.py"):
        assert token in text


def test_release_workflow_builds_and_verifies_a_wheel() -> None:
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    assert 'tags: ["v*"]' in text
    assert "python -m build" in text
    assert '"$DOCTOR" --version' in text
    assert "gh release create" in text
    assert "if: startsWith(github.ref, 'refs/tags/v')" in text


@pytest.mark.parametrize("relative", LINKED_DOCUMENTS)
def test_new_document_links_resolve(relative: str) -> None:
    path = ROOT / relative
    text = path.read_text(encoding="utf-8")
    missing = [
        link for link in _relative_links(text) if not (path.parent / link).resolve().exists()
    ]
    assert not missing, f"{relative}: unresolved links {missing}"


def test_security_invariants_script_passes() -> None:
    completed = _run(ROOT / "scripts" / "check_security_invariants.py")
    assert completed.returncode == 0, completed.stderr
    assert "security invariants: OK" in completed.stdout


def test_benchmark_generates_a_deterministic_auditable_project() -> None:
    completed = _run(
        ROOT / "scripts" / "benchmark_large_project.py",
        "--modules",
        "4",
        "--resources",
        "2",
        "--repeat",
        "1",
        "--json",
        env=_pythonpath_env(),
    )
    assert completed.returncode == 0, completed.stderr
    payload = json.loads(completed.stdout)
    assert payload["modules"] == 4
    assert payload["resources"] == 2
    assert payload["repeat"] == 1
    assert payload["checks_total"] > 0
    assert payload["modules_executed"] == 7
