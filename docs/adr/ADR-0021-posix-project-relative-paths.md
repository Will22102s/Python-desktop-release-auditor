# ADR-0021 — Canonical POSIX project-relative paths

- **Status:** Accepted
- **Date:** 2026-12-05
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md), [REPORT_SCHEMA.md](../REPORT_SCHEMA.md), [TEST_STRATEGY.md](../TEST_STRATEGY.md), [ADR-0005](ADR-0005-report-schema-and-versioning.md)

## Context

Diagnostic models and reports describe files inside the inspected project, the release
artifact, or the installer tree. Those labels were produced in several places with
`str(path.relative_to(root))`. On Windows, `pathlib` renders that value with backslashes,
while other producers already used `.as_posix()`. The same project therefore produced two
different strings for one file: `src/acme_notes/main.py` from a declared entry point and
`src\acme_notes\main.py` from the source scan. Deduplication and sorting treated them as
different paths, so Windows CI failed assertions that pass on Linux, and report content
depended on the host OS.

The path value is report data, not a filesystem handle. It must be stable across hosts.
Native `Path` objects remain correct for filesystem access, but they are the wrong
representation once a path is stored in a model or rendered into a report.

## Decision

1. Every project-relative path stored in a domain model or report uses **POSIX `/`
   separators on every host**. This covers entry points, entry-point candidates, nested
   projects, `files_present`, requirement sources, spec and Inno Setup file paths, archive
   labels, artifact inventory paths, scan warnings, parse-error labels, and evidence file
   locations.
2. `release_doctor.io.paths` is the single normalization boundary:
   - `relative_posix_path(path, root, *, resolve=False)` converts a native `Path` that is
     inside `root` to a POSIX relative string, falling back to `path.name` when it cannot
     be expressed relative to the root.
   - `normalize_relative_path(value)` converts an existing path string to POSIX form and
     collapses redundant components. Absolute POSIX, Windows-drive, and UNC paths are
     returned unchanged.
   - `relative_error_text(error, root)` replaces the root in an exception message with `.`
     and normalizes separators when the message mentions the root.
3. Normalization happens **before** deduplication, sorting, comparison, or storage.
   Producers must not emit a native-separator relative path and rely on a later consumer to
   repair it.
4. Absolute paths, user-configured output locations, command lines, and filesystem
   operations keep native `Path`/`str` behavior. The convention applies only to
   project-relative labels that enter models or reports.
5. Installer-internal text values (for example an Inno Setup `Source: dist\Demo.exe`
   directive) are parsed data, not project-relative file labels, and keep their original
   spelling.
6. Parse diagnostics and configuration warnings use the same POSIX relative label as the
   model. The `ast.parse` filename is the project-relative POSIX path, so a syntax-error
   message cannot leak a host-native absolute filename into `parse_errors`,
   `spec_errors`, or framework warning text.

## Consequences

- Linux, macOS, and Windows produce identical path strings for an identical project tree.
- Equivalent paths deduplicate correctly regardless of how they were discovered.
- Sorting and finding order are host-independent.
- Tests assert the POSIX representation directly; they do not skip Windows or use
  platform-specific expected values.
- The report schema does not change: path fields keep their existing types and meanings,
  and the convention is documented in [REPORT_SCHEMA.md](../REPORT_SCHEMA.md).
- New path-producing code must use `io.paths`; a raw
  `str(path.relative_to(root))` in a model or report producer is a defect.

## Alternatives considered

- **Normalize only in tests or only in the report writers.** Rejected: models would still
  contain duplicate, host-dependent values, and deduplication would already have happened.
- **Normalize inside every model constructor.** Rejected: models would silently rewrite
  caller input, and path handling would remain duplicated across dataclasses.
- **Store native paths and normalize at serialization.** Rejected: sorting, deduplication,
  finding fingerprints, and comparisons use the stored value before serialization.
- **Use `os.sep` or detect the host.** Rejected: output would remain host-dependent by
  design, which is the defect being fixed.

## Verification

- `tests/unit/test_paths.py` covers Windows and POSIX separators, redundant components,
  absolute-path preservation, deterministic conversion, the outside-root fallback, and
  root-relative exception text.
- `tests/unit/modules/test_fingerprint.py` covers Windows-style entry-point labels and
  deduplication of the same file discovered with two separator styles.
- `tests/unit/parsing/test_project_metadata_extended.py` covers nested projects, spec paths,
  requirement sources, and deterministic sorting.
- Parser tests cover nested requirements, PyInstaller spec, Inno Setup, archive labels,
  framework parse diagnostics, and Flet configuration warnings.
- The full suite, Ruff, formatting, Mypy, and the security-invariant gate pass on Linux;
  the Windows matrix in `.github/workflows/ci.yml` is the host evidence for Windows.
