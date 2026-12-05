"""Static project structure detection.

The detector looks only inside the supplied project root. It never traverses
parent directories and never follows symlinks.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from release_doctor.io.safe_fs import DEFAULT_EXCLUDED_DIRS, scan_files

_ROOT_CONFIG_FILES = (
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "requirements.txt",
    "requirements-dev.txt",
    "Pipfile",
    "Pipfile.lock",
    "poetry.lock",
    "uv.lock",
    "pdm.lock",
    "tox.ini",
    "pytest.ini",
    "mypy.ini",
    "ruff.toml",
    ".python-version",
    ".tool-versions",
    "pysidedeploy.spec",
    "nuitka-project.toml",
    "MANIFEST.in",
)
_SOURCE_DIR_NAMES = ("src", "app", "application")
_TEST_DIR_NAMES = ("tests", "test")
_BUILD_DIR_NAMES = ("build",)
_DIST_DIR_NAMES = ("dist", "release", "out")
_NESTED_PROJECT_FILES = ("pyproject.toml", "setup.py", "setup.cfg")


@dataclass(frozen=True, slots=True)
class ProjectStructure:
    """Recognized layout facts about one project root."""

    source_dirs: tuple[str, ...] = ()
    test_dirs: tuple[str, ...] = ()
    build_dirs: tuple[str, ...] = ()
    dist_dirs: tuple[str, ...] = ()
    config_files: tuple[str, ...] = ()
    nested_projects: tuple[str, ...] = ()
    is_src_layout: bool = False
    warnings: tuple[str, ...] = ()
    complete: bool = True

    @property
    def is_monorepo_candidate(self) -> bool:
        return bool(self.nested_projects)


def detect_project_structure(
    root: Path,
    *,
    excluded_dirs: frozenset[str] | None = None,
) -> ProjectStructure:
    """Describe the project layout using bounded, read-only inspection."""
    root = root.resolve()
    excluded = DEFAULT_EXCLUDED_DIRS | (excluded_dirs or frozenset())
    source_dirs = _existing_dirs(root, _SOURCE_DIR_NAMES)
    source_dirs = tuple(
        sorted(
            {
                *source_dirs,
                *(
                    entry.name
                    for entry in root.iterdir()
                    if entry.is_dir()
                    and not entry.is_symlink()
                    and (entry / "__init__.py").is_file()
                    and entry.name not in DEFAULT_EXCLUDED_DIRS
                ),
            }
        )
    )
    test_dirs = _existing_dirs(root, _TEST_DIR_NAMES)
    build_dirs = _existing_dirs(root, _BUILD_DIR_NAMES)
    dist_dirs = _existing_dirs(root, _DIST_DIR_NAMES)

    config_files = [
        name
        for name in _ROOT_CONFIG_FILES
        if (root / name).is_file() and not (root / name).is_symlink()
    ]
    config_files.extend(
        sorted(
            path.name for path in root.glob("*.spec") if path.is_file() and not path.is_symlink()
        )
    )
    config_files.extend(
        sorted(
            path.name
            for path in root.glob("*.nuitka-project")
            if path.is_file() and not path.is_symlink()
        )
    )

    scan = scan_files(
        root,
        max_depth=4,
        max_files=5_000,
        excluded_dirs=excluded,
    )
    nested: list[str] = []
    for path in scan.files:
        if path.name not in _NESTED_PROJECT_FILES:
            continue
        relative = path.relative_to(root)
        if len(relative.parts) == 1:
            continue
        nested.append(relative.as_posix())

    return ProjectStructure(
        source_dirs=tuple(sorted(set(source_dirs))),
        test_dirs=test_dirs,
        build_dirs=build_dirs,
        dist_dirs=dist_dirs,
        config_files=tuple(sorted(set(config_files))),
        nested_projects=tuple(sorted(set(nested))),
        is_src_layout="src" in source_dirs,
        warnings=scan.warnings,
        complete=scan.complete,
    )


def _existing_dirs(root: Path, names: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(
        name for name in names if (root / name).is_dir() and not (root / name).is_symlink()
    )
