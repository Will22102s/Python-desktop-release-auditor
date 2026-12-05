# Phase 4 — Framework & Artifact Inspector

- **Status:** ✅ Complete (2026-12-03)
- **Canonical scope:** [[PHASE_ROADMAP#Phase 4 — Framework & Artifact Inspector]]
- **Decision record:** [[adr/ADR-0016-framework-and-artifact-inspection-boundaries]]
- **Predecessor:** [[PHASE-3-RESOURCES-PATHS]]

## Objective

Validate framework-specific packaging and the actual release output after the Phase 3
static resource/path groundwork.

## Implemented

### Framework module

- `QT-001`–`QT-006`: platform plugin, core library, image plugins, explicit plugin paths,
  QML files, and translations.
- `TK-001`–`TK-003`: Tcl/Tk data, icons/images, and custom themes.
- `FLET-001`–`FLET-003`: `flet build` detection, `flet pack` extension warnings, and
  declared assets.
- `parsing/framework_usage.py`: AST API detection with import aliases and simple
  instance-type tracking; `pyproject.toml` Flet configuration; extension packages.
- Artifact-dependent checks are `SKIPPED`/`INPUT_NOT_PROVIDED` without `--artifact`.
- Ambiguous frameworks run relevant checks at `MEDIUM` confidence.
- Qt/Tk artifact checks are Windows-first; non-Windows targets are `NOT_APPLICABLE`.

### Artifact module

- `ART-001`–`ART-008`: expected executable, PE architecture, runtime DLL, development
  artifacts, empty directories, large files, Windows version metadata, and layout.
- `parsing/artifact.py`: bounded, symlink-safe inventory; development directories are
  recorded but not traversed.
- `parsing/pe.py`: read-only PE header, section table, and resource directory parsing with
  `struct`.
- `reporting/artifact_manifest.py` and `schemas/artifact-manifest.schema.json`: sorted
  SHA-256 manifest with explicit completeness.
- `parsing/pyinstaller_spec.py` now extracts `EXE`/`COLLECT` names.

### Registry and catalog

- Production registry: `fingerprint`, `dependencies`, `resources`, `framework`,
  `artifacts`.
- Rule catalog version `2026.12.1`.

## Fixtures

Project fixtures: `healthy_tkinter`, `broken_tkinter`, `healthy_pyside6`,
`broken_pyside6`, `healthy_pyqt6`, `broken_pyqt6`, `healthy_flet`, `broken_flet`,
`artifact_wrong_arch`, `unsigned_windows_artifact`.

Artifact fixtures under `tests/fixtures/artifacts/` are generated deterministically by
`build_artifacts.py` from `tests/support/pe_builder.py`. They contain no executable code.

## Acceptance evidence

- Missing `qwindows.dll` → `QT-001` `FAILED`/`HIGH` only with an artifact:
  `test_missing_platform_plugin_is_failed_high`, `test_broken_pyside6_missing_platform_plugin`.
- No Qt findings without an artifact; checks are `SKIPPED`/`INPUT_NOT_PROVIDED`:
  `test_no_artifact_skips_qt_checks_without_findings`,
  `test_qt_project_without_artifact_skips_qt_checks`.
- Tkinter missing Tcl/Tk data → `TK-001`:
  `test_missing_tcl_tk_data_and_icon_are_reported`, `test_broken_tkinter_reports_tcl_tk_and_icon`.
- x86 executable against x64 target → `ART-002`:
  `test_wrong_architecture_is_failed_high`, `test_artifact_wrong_arch_is_review_required`.
- Artifact manifest hashes stable: `test_manifest_hashes_are_stable`,
  `test_manifest_writer_is_atomic_and_deterministic`.
- Linux host cannot grant readiness for a Windows-only check:
  `test_linux_host_does_not_grant_ready_for_windows_only_check`.
- Determinism and schema: Phase 4 integration projection tests and `jsonschema.validate`.
- No execution: `test_audit_does_not_execute_release_artifact`; artifact symlinks are not
  followed.
- Verification: `378 passed`; coverage `91%` (5324 statements, 493 missed); Ruff and Mypy
  clean; `doctor 0.1.0`.

## Known limitations

- Artifact checks are Windows-first; macOS/Linux artifact deep checks are out of V1 scope.
- `ART-007` is Windows-host-only in V1.
- Flet `flet build` internals are not inspected; `flet pack` is partial.
- Qt/Tk plugin/theme layouts vary across packager versions; checks lower confidence or
  skip when the layout is ambiguous.
- Artifact inventory intentionally excludes development-directory contents; the manifest
  marks that inventory incomplete.
- Report writers and `report.artifacts` population remain Phase 6.

## Next

Phase 5 — Security & Distribution Inspector.
