#!/usr/bin/env python3
"""Build the curated Agensi skill bundle.

The bundle is a deliberate subset of the repository, not a copy of the working tree.
It contains the skill contract, the typed package, the bundled launcher, the schemas,
and the documentation the skill links to. Local vault/AI tooling, GitHub workflows,
tests, caches, and generated output are excluded (ADR-0020).

The script is deterministic in content and refuses to replace an existing bundle unless
``--force`` is supplied. The canonical ``SKILL.md`` is copied byte-for-byte and verified
after the copy, so the bundle cannot silently drift from the repository skill contract.
It never executes the packaged CLI; verification is a separate release step.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLE_NAME = "python-desktop-release-auditor"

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

IGNORED_NAMES = (
    "__pycache__",
    "*.py[cod]",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".coverage*",
    ".DS_Store",
)


def _build(output: Path, *, force: bool) -> Path:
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
        description="Build the curated Agensi skill bundle (ADR-0020).",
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
    args = parser.parse_args(argv)

    output = args.output.resolve()
    if output == ROOT:
        print("error: --output must not be the repository root", file=sys.stderr)
        return 2

    target = _build(output, force=args.force)
    file_count, total_bytes = _summary(target)
    print(f"bundle: {target}")
    print(f"files: {file_count}")
    print(f"bytes: {total_bytes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
