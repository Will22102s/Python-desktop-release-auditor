#!/usr/bin/env python3
"""Build the curated Agensi skill bundle.

The bundle is a deliberate subset of the repository, not a copy of the working tree.
It contains the skill contract, the typed package, the bundled launcher, the schemas,
the machine-readable engine manifest, and the documentation the skill links to. Local
vault/AI tooling, GitHub workflows, tests, caches, and generated output are excluded
(ADR-0020, ADR-0024).

The script is deterministic in content and refuses to replace an existing bundle unless
``--force`` is supplied. The canonical ``SKILL.md`` is copied byte-for-byte and verified
after the copy, so the bundle cannot silently drift from the repository skill contract.
The manifest records the engine revision, version, required files, and a SHA-256 hash for
every other bundle file. It is an integrity and consistency record, not a signature or a
publisher-authentication mechanism. It never executes the packaged CLI; verification is a
separate release step.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE_NAME = "python-desktop-release-auditor"
MANIFEST_NAME = "engine-manifest.json"
MANIFEST_VERSION = 1
PRODUCT = "Python Desktop Release Auditor"

BUNDLE_FILES = (
    "SKILL.md",
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "pyproject.toml",
)

BUNDLE_DIRECTORIES = (
    "src",
    "scripts",
    "schemas",
)

# Public product documentation only. Internal session notes, status pages, phase
# completion records, prompts, and agent workflow notes stay in the repository and are
# never copied into the marketplace bundle (ADR-0020).
BUNDLE_DOCS = (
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
    "docs/adr",
    "docs/examples",
    "docs/security/PHASE_8_SECURITY_REVIEW.md",
)

REQUIRED_FILES = (
    "SKILL.md",
    "scripts/doctor.py",
    "scripts/verify_engine.py",
    "src/release_doctor/cli/app.py",
    "src/release_doctor/version.py",
    "pyproject.toml",
    "schemas/report.schema.json",
    "schemas/engine-manifest.schema.json",
)

IGNORED_NAMES = (
    "__pycache__",
    "*.py[cod]",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".coverage*",
    ".DS_Store",
)


def _git(*args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )
    if completed.returncode != 0:
        raise SystemExit(f"error: git {' '.join(args)} failed: {completed.stderr.strip()}")
    return completed.stdout


def _skill_pin() -> str:
    """Read the one full-SHA pin shared by the Bash and PowerShell bootstraps."""

    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    bash = re.search(r'AUDITOR_REVISION="([0-9a-f]{40})"', text)
    powershell = re.search(r"\$AuditorRevision = '([0-9a-f]{40})'", text)
    if bash is None or powershell is None:
        raise SystemExit(
            "error: SKILL.md does not declare a full 40-character pin in both bootstraps"
        )
    if bash.group(1) != powershell.group(1):
        raise SystemExit("error: SKILL.md declares different Bash and PowerShell pins")
    return bash.group(1)


def _engine_version() -> str:
    text = (ROOT / "src" / "release_doctor" / "version.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__ = "([^"]+)"$', text, re.MULTILINE)
    if match is None:
        raise SystemExit("error: src/release_doctor/version.py does not declare __version__")
    return match.group(1)


def _commit_exists(revision: str) -> bool:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), "cat-file", "-e", f"{revision}^{{commit}}"],
        capture_output=True,
        timeout=60,
    )
    return completed.returncode == 0


def _source_state(pin: str, *, pin_available: bool) -> tuple[str, bool]:
    """Return the engine pin and whether bundled inputs differ from it.

    The skill wrapper may be newer than the pinned engine. The manifest records the engine
    revision, so ``source_tree`` is clean when the bundled engine files match the pin and the
    bundle inputs have no uncommitted changes. A shallow checkout that does not contain the
    pin is treated as modified; ``--allow-dirty`` permits a local verification bundle.
    """

    paths = [*BUNDLE_FILES, *BUNDLE_DIRECTORIES, *BUNDLE_DOCS]
    status = _git("status", "--porcelain", "--untracked-files=normal", "--", *paths)
    if status.strip():
        return pin, True
    if not pin_available:
        return pin, True
    engine_paths = ("src", "scripts/doctor.py", "pyproject.toml", "schemas/report.schema.json")
    diff = subprocess.run(
        ["git", "-C", str(ROOT), "diff", "--quiet", pin, "--", *engine_paths],
        capture_output=True,
        timeout=60,
    )
    return pin, diff.returncode != 0


def _manifest(target: Path, revision: str, source_tree: str) -> dict[str, object]:
    files: list[dict[str, object]] = []
    for path in sorted(target.rglob("*")):
        if path == target / MANIFEST_NAME:
            continue
        if path.is_symlink():
            raise SystemExit(f"error: refusing to package a symlink: {path}")
        if not path.is_file():
            continue
        data = path.read_bytes()
        files.append(
            {
                "path": path.relative_to(target).as_posix(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
            }
        )
    return {
        "manifest_version": MANIFEST_VERSION,
        "product": PRODUCT,
        "engine_version": _engine_version(),
        "engine_revision": revision,
        "source_tree": source_tree,
        "required_files": list(REQUIRED_FILES),
        "files": files,
    }


def _write_manifest(target: Path, manifest: dict[str, object]) -> None:
    payload = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    (target / MANIFEST_NAME).write_text(payload, encoding="utf-8")


def _verify_manifest(target: Path, revision: str) -> None:
    """Self-check the generated manifest before reporting success."""

    manifest = json.loads((target / MANIFEST_NAME).read_text(encoding="utf-8"))
    if manifest.get("manifest_version") != MANIFEST_VERSION:
        raise SystemExit("error: generated manifest has the wrong format version")
    if manifest.get("product") != PRODUCT:
        raise SystemExit("error: generated manifest has the wrong product name")
    if manifest.get("engine_revision") != revision:
        raise SystemExit("error: generated manifest has the wrong engine revision")
    if manifest.get("engine_version") != _engine_version():
        raise SystemExit("error: generated manifest has the wrong engine version")
    listed = set()
    for entry in manifest.get("files", []):
        relative = entry["path"]
        listed.add(relative)
        path = target / relative
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"error: manifest entry is not a regular file: {relative}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"]:
            raise SystemExit(f"error: manifest hash does not match: {relative}")
    for required in REQUIRED_FILES:
        if required not in listed:
            raise SystemExit(f"error: manifest does not list a required file: {required}")
        if not (target / required).is_file():
            raise SystemExit(f"error: bundle is missing a required file: {required}")


def _build(output: Path, *, force: bool, allow_dirty: bool) -> Path:
    target = output / BUNDLE_NAME
    if target.exists():
        if not force:
            raise SystemExit(f"error: bundle already exists: {target} (use --force)")
        if target.is_symlink() or not target.is_dir():
            raise SystemExit(f"error: refusing to remove non-directory: {target}")
        shutil.rmtree(target)

    missing = [
        name
        for name in (*BUNDLE_FILES, *BUNDLE_DIRECTORIES, *BUNDLE_DOCS)
        if not (ROOT / name).exists()
    ]
    if missing:
        raise SystemExit(f"error: missing bundle input: {', '.join(missing)}")

    pin = _skill_pin()
    pin_available = _commit_exists(pin)
    if not pin_available and not allow_dirty:
        raise SystemExit(
            f"error: the pin {pin} declared by SKILL.md is not a commit in this repository; "
            "fetch the pinned revision before building the bundle"
        )
    revision, dirty = _source_state(pin, pin_available=pin_available)
    if dirty and not allow_dirty:
        raise SystemExit(
            "error: bundled engine inputs differ from the pin; commit them or pass "
            "--allow-dirty for a local verification bundle"
        )

    target.mkdir(parents=True)
    for name in BUNDLE_FILES:
        shutil.copy2(ROOT / name, target / name)
    for name in BUNDLE_DIRECTORIES:
        shutil.copytree(
            ROOT / name,
            target / name,
            ignore=shutil.ignore_patterns(*IGNORED_NAMES),
        )
    for name in BUNDLE_DOCS:
        source = ROOT / name
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(
                source,
                destination,
                ignore=shutil.ignore_patterns(*IGNORED_NAMES),
            )
        else:
            shutil.copy2(source, destination)

    _verify_skill_identity(target)
    manifest = _manifest(target, revision, "modified" if dirty else "clean")
    _write_manifest(target, manifest)
    _verify_manifest(target, revision)
    return target


def _verify_skill_identity(target: Path) -> None:
    """Refuse a bundle whose skill contract differs from the canonical file."""

    canonical = (ROOT / "SKILL.md").read_bytes()
    bundled = (target / "SKILL.md").read_bytes()
    if bundled != canonical:
        raise SystemExit("error: bundled SKILL.md differs from the canonical repository SKILL.md")


def _summary(target: Path) -> tuple[int, int]:
    files = sorted(path for path in target.rglob("*") if path.is_file())
    total = sum(path.stat().st_size for path in files)
    return len(files), total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build the curated Agensi skill bundle (ADR-0020, ADR-0024).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "dist" / "agensi-bundle",
        help="parent directory for the bundle (default: dist/agensi-bundle)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace an existing bundle directory",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="build from uncommitted inputs and record source_tree=modified",
    )
    args = parser.parse_args(argv)

    output = args.output.resolve()
    if output == ROOT:
        print("error: --output must not be the repository root", file=sys.stderr)
        return 2

    target = _build(output, force=args.force, allow_dirty=args.allow_dirty)
    file_count, total_bytes = _summary(target)
    manifest = json.loads((target / MANIFEST_NAME).read_text(encoding="utf-8"))
    print(f"bundle: {target}")
    print(f"manifest: {target / MANIFEST_NAME}")
    print(f"engine: {manifest['engine_version']} ({manifest['engine_revision']})")
    print(f"source tree: {manifest['source_tree']}")
    print(f"files: {file_count}")
    print(f"bytes: {total_bytes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
