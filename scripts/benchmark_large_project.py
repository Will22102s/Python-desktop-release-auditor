#!/usr/bin/env python3
"""Deterministic large-project performance harness.

Generates a synthetic Python desktop project, runs the static audit against it,
and reports wall-clock timings plus report counts. The generated project is
never imported or executed; it is only parsed by the audit.

This is a development tool, not part of the diagnostic engine or the default
test suite.
"""

from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PYPROJECT = """\
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "large-fixture"
version = "1.0.0"
requires-python = ">=3.11"
dependencies = []

[tool.setuptools]
packages = ["app"]
"""

SPEC = """\
# -*- mode: python ; coding: utf-8 -*-

datas = [("app/assets", "app/assets")]
hiddenimports = []

a = Analysis(
    ["app/main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, name="LargeFixture")
coll = COLLECT(exe, a.binaries, a.datas, name="LargeFixture")
"""

MODULE_TEMPLATE = """\
from __future__ import annotations

from pathlib import Path

ASSET = Path(__file__).with_name("assets") / "asset_{index:04d}.dat"


def load() -> str:
    return ASSET.read_text(encoding="utf-8")
"""


def build_project(root: Path, *, modules: int, resources: int) -> None:
    """Write a deterministic project tree under ``root``."""
    app = root / "app"
    assets = app / "assets"
    assets.mkdir(parents=True)

    (root / "pyproject.toml").write_text(PYPROJECT, encoding="utf-8")
    (root / "README.md").write_text("Generated large fixture for performance tests.\n")
    (root / "app.spec").write_text(SPEC, encoding="utf-8")
    (app / "__init__.py").write_text('"""Generated large fixture."""\n', encoding="utf-8")

    module_names: list[str] = []
    for index in range(modules):
        name = f"mod_{index:04d}"
        module_names.append(name)
        (app / f"{name}.py").write_text(MODULE_TEMPLATE.format(index=index), encoding="utf-8")

    for index in range(resources):
        (assets / f"asset_{index:04d}.dat").write_text(f"asset {index:04d}\n" * 8, encoding="utf-8")

    imports = "\n".join(f"from app import {name}" for name in module_names)
    names = ", ".join(module_names)
    main_source = (
        "from __future__ import annotations\n\n"
        f"{imports}\n\n\n"
        "def main() -> None:\n"
        f"    modules = [{names}]\n"
        "    print(len(modules))\n\n\n"
        'if __name__ == "__main__":\n'
        "    main()\n"
    )
    (app / "main.py").write_text(main_source, encoding="utf-8")


def run_audit(project: Path, output: Path, *, repeat: int) -> dict[str, object]:
    """Run the audit ``repeat`` times and return timings and report counts."""
    timings: list[float] = []
    report: dict[str, object] = {}
    command = [
        sys.executable,
        "-m",
        "release_doctor",
        "audit",
        str(project),
        "--target",
        "windows-x64",
        "--ci",
        "--output",
        str(output),
        "--allow-incomplete",
        "--fail-on",
        "critical",
        "--force",
    ]
    for _ in range(repeat):
        started = time.perf_counter()
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        timings.append(time.perf_counter() - started)
        if completed.returncode not in (0, 1):
            raise RuntimeError(
                f"audit failed with exit {completed.returncode}: {completed.stderr.strip()}"
            )
        report_path = output / "release-doctor-report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))

    summary = report.get("summary", {})
    audit = report.get("audit", {})
    return {
        "repeat": repeat,
        "wall_seconds": {
            "min": round(min(timings), 4),
            "median": round(statistics.median(timings), 4),
            "max": round(max(timings), 4),
        },
        "reported_duration_ms": audit.get("duration_ms"),
        "checks_total": summary.get("checks_total"),
        "findings_total": summary.get("findings_total"),
        "modules_executed": summary.get("modules_executed"),
        "completeness": report.get("completeness", {}).get("status"),
        "readiness": report.get("readiness", {}).get("status"),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modules", type=int, default=500, help="number of app modules")
    parser.add_argument("--resources", type=int, default=200, help="number of asset files")
    parser.add_argument("--repeat", type=int, default=3, help="audit repetitions")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of a table")
    parser.add_argument("--keep", action="store_true", help="keep the generated project")
    args = parser.parse_args()

    if args.modules < 1 or args.resources < 0 or args.repeat < 1:
        parser.error("--modules and --repeat must be >= 1; --resources must be >= 0")

    temporary = None
    if args.keep:
        base = Path(tempfile.mkdtemp(prefix="release-doctor-bench-"))
    else:
        temporary = tempfile.TemporaryDirectory(prefix="release-doctor-bench-")
        base = Path(temporary.name)

    try:
        project = base / "project"
        output = base / "output"
        build_project(project, modules=args.modules, resources=args.resources)
        result = run_audit(project, output, repeat=args.repeat)
        result["modules"] = args.modules
        result["resources"] = args.resources
        result["project"] = str(project) if args.keep else "<temporary>"
        if args.keep:
            print(f"kept project: {project}", file=sys.stderr)
        if args.json:
            print(json.dumps(result, indent=2, sort_keys=True))
        else:
            wall = result["wall_seconds"]
            assert isinstance(wall, dict)
            print(
                f"modules={args.modules} resources={args.resources} "
                f"repeat={args.repeat} "
                f"wall_min={wall['min']}s wall_median={wall['median']}s "
                f"wall_max={wall['max']}s "
                f"reported_ms={result['reported_duration_ms']} "
                f"checks={result['checks_total']} findings={result['findings_total']} "
                f"completeness={result['completeness']} readiness={result['readiness']}"
            )
    finally:
        if temporary is not None:
            temporary.cleanup()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
