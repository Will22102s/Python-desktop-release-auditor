"""Release packaging and supply-chain tests for the V1 distribution boundaries."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path

import pytest

from release_doctor.version import __version__

ROOT = Path(__file__).resolve().parents[2]
PYPROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

SDIST_INCLUDE = {
    "/src",
    "/tests",
    "/docs",
    "/schemas",
    "/scripts",
    "/SKILL.md",
    "/README.md",
    "/CHANGELOG.md",
    "/LICENSE",
    "/pyproject.toml",
}
SDIST_EXCLUDE = {
    "/.github",
    "/.obsidian",
    "/.opencode",
    "/graphify-out",
    "/opencode.json",
    "/.graphifyignore",
    "/AGENTS.md",
    "/docs/Home.md",
    "/docs/agent-context.md",
    "/docs/DEVELOPMENT_WORKFLOW.md",
    "/docs/SESSION_STATE.md",
    "/docs/SESSION_MEMORY.md",
    "/docs/status",
    "/docs/phases",
    "/docs/prompts",
}
SDIST_REQUIRED_TOP_LEVEL = {
    "src",
    "tests",
    "docs",
    "schemas",
    "scripts",
    "SKILL.md",
    "README.md",
    "CHANGELOG.md",
    "pyproject.toml",
    "PKG-INFO",
}
SDIST_REQUIRED_PUBLIC_DOCS = {
    "docs/ARCHITECTURE.md",
    "docs/CI.md",
    "docs/CLI.md",
    "docs/DECISIONS.md",
    "docs/DIAGNOSTIC_RULES.md",
    "docs/LIMITATIONS.md",
    "docs/PHASE_ROADMAP.md",
    "docs/PRODUCT_SPEC.md",
    "docs/PROJECT_OVERVIEW.md",
    "docs/RELEASING.md",
    "docs/REPORT_SCHEMA.md",
    "docs/SECURITY_MODEL.md",
    "docs/TEST_STRATEGY.md",
    "docs/TROUBLESHOOTING.md",
    "docs/adr/README.md",
    "docs/adr/ADR-0020-distribution-packaging-and-release-supply-chain.md",
    "docs/examples/report.example.json",
    "docs/security/PHASE_8_SECURITY_REVIEW.md",
}
SDIST_FORBIDDEN_DOCS = (
    "AGENTS.md",
    "docs/Home.md",
    "docs/agent-context.md",
    "docs/DEVELOPMENT_WORKFLOW.md",
    "docs/SESSION_STATE.md",
    "docs/SESSION_MEMORY.md",
    "docs/status/",
    "docs/phases/",
    "docs/prompts/",
)
SDIST_FORBIDDEN_PREFIXES = (
    ".github/",
    ".obsidian/",
    ".opencode/",
    "opencode.json",
    ".graphifyignore",
    "graphify-out/",
    ".venv/",
    "build/",
    "dist/",
    "release-doctor-output/",
    "__pycache__/",
)
BUNDLE_TOP_LEVEL = {
    "SKILL.md",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "pyproject.toml",
    "engine-manifest.json",
    "src",
    "scripts",
    "schemas",
    "docs",
}
BUNDLE_FORBIDDEN = (
    ".github",
    ".obsidian",
    ".opencode",
    "AGENTS.md",
    "tests",
    "opencode.json",
    ".graphifyignore",
    "graphify-out",
    "build",
    "dist",
    "docs/Home.md",
    "docs/agent-context.md",
    "docs/DEVELOPMENT_WORKFLOW.md",
    "docs/SESSION_STATE.md",
    "docs/SESSION_MEMORY.md",
    "docs/status",
    "docs/phases",
    "docs/prompts",
)
PUBLIC_DOCUMENTS = (
    "README.md",
    "SKILL.md",
    "CHANGELOG.md",
    *sorted(SDIST_REQUIRED_PUBLIC_DOCS),
    *sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "docs" / "adr").glob("*.md")),
)
PRIVATE_MARKERS = (
    "/" + "home/",
    "/" + "Users/",
    # Reserved example values only. Never put a real workspace identifier here.
    "graphify." + "example.com",
    "example" + "-workspace",
    "00000000" + "-0000-4000-8000-000000000000",
)
# Generic patterns catch the class of leak without embedding any real identifier.
PRIVATE_PATTERNS = (
    re.compile(r"graphify\.com", re.IGNORECASE),
    re.compile(r"[A-Za-z]:\\Users\\", re.IGNORECASE),
)
# P5: the only credential-shaped fixture allowed in the sdist. It is explicitly synthetic
# and is required by the SEC-002/SEC-003 secret-detection tests. Never replace these values
# with real credentials.
SYNTHETIC_SECRET_FIXTURE = "tests/fixtures/projects/secret_leak/.env"
SYNTHETIC_SECRET_MARKERS = ("sk-proj-FAKE", "fixture-password-")
TEXT_SUFFIXES = (
    ".md",
    ".py",
    ".toml",
    ".json",
    ".yml",
    ".yaml",
    ".txt",
    ".iss",
    ".nsi",
    ".spec",
    ".cfg",
    ".ini",
    ".env",
)

_ACTION_USE = re.compile(r"uses:\s*([^\s#]+)")
_SHA = re.compile(r"[0-9a-f]{40}")
_MARKDOWN_LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def _run(
    command: list[str],
    *,
    cwd: Path = ROOT,
    env: dict[str, str] | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        cwd=cwd,
        env=env,
    )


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


def _assert_no_private_text(label: str, text: str) -> None:
    for marker in PRIVATE_MARKERS:
        assert marker not in text, f"{label} contains a private marker"
    for pattern in PRIVATE_PATTERNS:
        assert pattern.search(text) is None, f"{label} contains a private pattern"


def _assert_text_file_has_no_private_text(label: str, data: bytes) -> None:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return
    _assert_no_private_text(label, text)


def test_release_tooling_is_declared_and_not_a_runtime_dependency() -> None:
    project = PYPROJECT["project"]
    assert project["dependencies"] == []

    release = project["optional-dependencies"]["release"]
    assert any(item.startswith("build") for item in release)
    assert any(item.startswith("twine") for item in release)

    # Packaging tests need the build frontend in the development environment.
    dev = project["optional-dependencies"]["dev"]
    assert any(item.startswith("build") for item in dev)


def test_sdist_configuration_is_a_curated_allowlist() -> None:
    config = PYPROJECT["tool"]["hatch"]["build"]["targets"]["sdist"]
    include = set(config["include"])
    exclude = set(config["exclude"])

    assert include == SDIST_INCLUDE
    assert exclude >= SDIST_EXCLUDE


def test_public_document_links_resolve() -> None:
    for relative in PUBLIC_DOCUMENTS:
        path = ROOT / relative
        text = path.read_text(encoding="utf-8")
        missing = [
            link for link in _relative_links(text) if not (path.parent / link).resolve().exists()
        ]
        assert not missing, f"{relative}: unresolved links {missing}"


def test_every_github_action_is_pinned_to_a_commit_sha() -> None:
    workflows = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
    assert workflows

    for workflow in workflows:
        text = workflow.read_text(encoding="utf-8")
        targets = _ACTION_USE.findall(text)
        assert targets, f"{workflow.name}: no actions found"
        for target in targets:
            if target.startswith("./"):
                continue
            name, _, ref = target.partition("@")
            assert name, f"{workflow.name}: malformed action {target}"
            assert _SHA.fullmatch(ref), (
                f"{workflow.name}: {name} is not pinned to a 40-character commit SHA"
            )
            assert re.search(
                rf"uses:\s*{re.escape(target)}\s+#\s+v\d+\.\d+\.\d+",
                text,
            ), f"{workflow.name}: {name} is missing its reviewed version comment"


def test_release_workflow_requires_quality_checks_before_publish() -> None:
    text = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
    for token in (
        "quality:",
        "ruff check .",
        "ruff format --check .",
        "mypy src",
        "python -m pytest -q",
        "python -m pytest tests/security -q",
        "python scripts/check_security_invariants.py",
        "needs: quality",
        "needs: [verify, quality]",
        "if: startsWith(github.ref, 'refs/tags/v')",
    ):
        assert token in text, f"release workflow is missing: {token}"


def test_version_and_changelog_agree() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{__version__}]" in changelog


@pytest.mark.skipif(
    importlib.util.find_spec("build") is None,
    reason="the build frontend is not installed (install the dev extra)",
)
def test_distributions_are_curated(tmp_path: Path) -> None:
    output = tmp_path / "dist"
    completed = _run(
        [sys.executable, "-m", "build", "--outdir", str(output), str(ROOT)],
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout

    sdists = list(output.glob("*.tar.gz"))
    wheels = list(output.glob("*.whl"))
    assert len(sdists) == 1, output
    assert len(wheels) == 1, output

    with tarfile.open(sdists[0]) as archive:
        members = {member.name: member for member in archive.getmembers() if member.name}
        names = list(members)
        prefix = names[0].split("/", 1)[0]
        relative = {
            name.split("/", 1)[1] for name in names if name.startswith(f"{prefix}/") and "/" in name
        }
        top_level = {name.split("/", 1)[0] for name in relative}
        assert top_level >= SDIST_REQUIRED_TOP_LEVEL
        assert relative >= SDIST_REQUIRED_PUBLIC_DOCS
        assert "src/release_doctor/version.py" in relative

        for forbidden in SDIST_FORBIDDEN_PREFIXES:
            assert not any(name == forbidden or name.startswith(forbidden) for name in relative), (
                f"sdist contains local tooling: {forbidden}"
            )
        for forbidden in SDIST_FORBIDDEN_DOCS:
            assert not any(name == forbidden or name.startswith(forbidden) for name in relative), (
                f"sdist contains internal documentation: {forbidden}"
            )

        assert not any("__pycache__" in name for name in relative)
        assert not any(name.endswith(".pyc") for name in relative)

        # P5: allow exactly one synthetic credential fixture, and verify it is synthetic.
        env_files = sorted(name for name in relative if name.endswith(".env"))
        assert env_files == [SYNTHETIC_SECRET_FIXTURE], env_files
        fixture_handle = archive.extractfile(members[f"{prefix}/{SYNTHETIC_SECRET_FIXTURE}"])
        assert fixture_handle is not None
        fixture_text = fixture_handle.read().decode("utf-8")
        for marker in SYNTHETIC_SECRET_MARKERS:
            assert marker in fixture_text, "synthetic secret fixture lost its marker"
        assert "not real credentials" in fixture_text

        for name in relative:
            if not name.endswith(TEXT_SUFFIXES):
                continue
            handle = archive.extractfile(members[f"{prefix}/{name}"])
            assert handle is not None
            _assert_text_file_has_no_private_text(name, handle.read())

    with zipfile.ZipFile(wheels[0]) as archive:
        wheel_names = archive.namelist()
        metadata_name = next(name for name in wheel_names if name.endswith(".dist-info/METADATA"))
        metadata = archive.read(metadata_name).decode("utf-8")
    assert "release_doctor/version.py" in wheel_names
    assert f"Version: {__version__}" in metadata
    assert not any(
        name.startswith(("tests/", "docs/", ".obsidian/", ".opencode/")) for name in wheel_names
    )
    assert not any("__pycache__" in name for name in wheel_names)


def test_agensi_bundle_is_curated_runs_and_stays_bytecode_free(tmp_path: Path) -> None:
    completed = _run(
        [
            sys.executable,
            str(ROOT / "scripts" / "build_agensi_bundle.py"),
            "--output",
            str(tmp_path),
            "--force",
            "--allow-dirty",
        ],
    )
    assert completed.returncode == 0, completed.stderr

    bundle = tmp_path / "python-desktop-release-auditor"
    assert {path.name for path in bundle.iterdir()} == BUNDLE_TOP_LEVEL
    assert (bundle / "SKILL.md").read_bytes() == (ROOT / "SKILL.md").read_bytes()
    for forbidden in BUNDLE_FORBIDDEN:
        assert not (bundle / forbidden).exists(), f"bundle contains {forbidden}"
    for relative in SDIST_REQUIRED_PUBLIC_DOCS:
        assert (bundle / relative).is_file(), f"bundle is missing public doc: {relative}"

    assert (bundle / "src" / "release_doctor" / "version.py").is_file()
    assert (bundle / "scripts" / "doctor.py").is_file()
    assert (bundle / "scripts" / "verify_engine.py").is_file()
    assert (bundle / "scripts" / "sanitize_git_error.py").is_file()

    manifest = json.loads((bundle / "engine-manifest.json").read_text(encoding="utf-8"))
    assert manifest["manifest_version"] == 1
    assert manifest["product"] == "Python Desktop Release Auditor"
    assert manifest["engine_version"] == __version__
    assert re.fullmatch(r"[0-9a-f]{40}", manifest["engine_revision"])
    pin = re.search(
        r'AUDITOR_REVISION="([0-9a-f]{40})"', (ROOT / "SKILL.md").read_text(encoding="utf-8")
    )
    assert pin is not None
    assert manifest["engine_revision"] == pin.group(1)
    assert manifest["source_tree"] in {"clean", "modified"}
    required = (
        "SKILL.md",
        "scripts/doctor.py",
        "scripts/verify_engine.py",
        "src/release_doctor/cli/app.py",
        "src/release_doctor/version.py",
        "pyproject.toml",
        "schemas/report.schema.json",
        "schemas/engine-manifest.schema.json",
    )
    assert tuple(manifest["required_files"]) == required
    listed = {entry["path"]: entry for entry in manifest["files"]}
    assert set(required) <= set(listed)
    assert "engine-manifest.json" not in listed
    for relative, entry in listed.items():
        data = (bundle / relative).read_bytes()
        assert entry["size"] == len(data), f"manifest size is wrong: {relative}"
        assert entry["sha256"] == hashlib.sha256(data).hexdigest(), (
            f"manifest hash is wrong: {relative}"
        )

    verified = _run(
        [
            sys.executable,
            str(bundle / "scripts" / "verify_engine.py"),
            str(bundle),
            manifest["engine_revision"],
        ],
        timeout=120,
    )
    assert verified.returncode == 0, verified.stderr
    assert f"ENGINE_VERSION={__version__}" in verified.stdout
    assert f"ENGINE_REVISION={manifest['engine_revision']}" in verified.stdout

    for path in bundle.rglob("*"):
        if not path.is_file() or not path.name.endswith(TEXT_SUFFIXES):
            continue
        _assert_text_file_has_no_private_text(
            path.relative_to(bundle).as_posix(),
            path.read_bytes(),
        )

    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = _run(
        [sys.executable, str(bundle / "scripts" / "doctor.py"), "--version"],
        cwd=bundle,
        env=env,
        timeout=120,
    )
    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip() == f"doctor {__version__}"

    assert not [path for path in bundle.rglob("__pycache__") if path.is_dir()]
    assert not [path for path in bundle.rglob("*.pyc") if path.is_file()]


def test_agensi_bundle_refuses_to_overwrite_without_force(tmp_path: Path) -> None:
    command = [
        sys.executable,
        str(ROOT / "scripts" / "build_agensi_bundle.py"),
        "--output",
        str(tmp_path),
        "--allow-dirty",
    ]
    first = _run(command)
    assert first.returncode == 0, first.stderr

    second = _run(command)
    assert second.returncode != 0
    assert "use --force" in second.stderr
