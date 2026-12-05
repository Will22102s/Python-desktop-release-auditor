# ADR-0015 — Resource Path Resolution and Static PyInstaller Analysis

- **Status:** Accepted
- **Date:** 2026-12-03
- **Deciders:** Lead Engineer
- **Related:** [ARCHITECTURE.md](../ARCHITECTURE.md), [DIAGNOSTIC_RULES.md](../DIAGNOSTIC_RULES.md), [SECURITY_MODEL.md](../SECURITY_MODEL.md), [ADR-0003](ADR-0003-static-inspection-by-default.md), [ADR-0014](ADR-0014-fingerprint-evidence-scan-bounds-and-target-inference.md)

## Context

Phase 3 must find resource references that break after packaging without executing the
inspected application. A path such as `open("assets/logo.png")` can mean different things
depending on the working directory, while `Path(__file__).parent / "assets"` and
`Path(sys._MEIPASS) / "assets"` have different runtime semantics. PyInstaller spec files
are executable Python and must be parsed, never run. The same observation can also be a
missing file, a working-directory assumption, an undeclared data file, or a dynamic
expression; the tool must not collapse these into one alarm.

The Phase 3 master prompt suggested `IMP-*` and `PYI-*` rule identifiers. The repository's
canonical vocabulary in `docs/DIAGNOSTIC_RULES.md` defines `PROJ`, `DEP`, `RES`, `QT`,
`TK`, `FLET`, `ART`, `INST`, `SEC`, `RUN`, and `SYS`. Phase 2 already implemented the
prompt's dependency and dynamic-import observations as `DEP-*`. Adding new prefixes would
fork the canonical rule catalog and make reports incomparable.

## Decision

### 1. Every path reference has an explicit resolution base

`parsing/resource_paths.py` classifies a path expression as one of:

| Base | Meaning | Existence check |
|---|---|---|
| `relative` | literal relative path, runtime base is the process working directory | checked against the project root |
| `cwd` | `Path.cwd()`, `os.getcwd()`, `os.path.abspath(relative)` | checked against the project root |
| `source_dir` | `Path(__file__).parent`, `os.path.dirname(__file__)` | checked relative to the source file |
| `meipass` | `sys._MEIPASS` | not checked; compared with `datas` for `RES-003` |
| `absolute` | literal absolute path | never checked; `RES-006` |
| `home` | `Path.home()`, `~` expansion | not checked; not a development-path finding |
| `executable` | `sys.executable` | not checked |
| `dynamic` | variable, call, or computed f-string | not checked; `RES-007` |

Only a small, documented subset of expressions is evaluated: string constants,
module-level string constants, `Path(...)`, `/` and `+`, `os.path.join`, `dirname`,
`abspath`, `normpath`, `realpath`, `Path.cwd()`, `Path.home()`, `sys._MEIPASS`,
`sys.executable`, `__file__`, `.parent`, `.resolve()`, `.absolute()`, and `.joinpath()`.
Anything else is `dynamic`. No expression is evaluated with `eval`, `exec`, or a target
import.

### 2. A string is not a resource until context says so

Detection requires a recognized consumer API (`open`, `io.open`, `codecs.open`,
`Path`/`pathlib.Path`, `Image.open`, Qt loaders, `loadUi`, Tk `PhotoImage`, pygame
loaders, `sqlite3.connect`, and read/write methods on a path expression) or a recognized
resource/config suffix. A bare string constant is ignored. `open(path, "w"/"a"/"x"/"+")`
is a write; a missing write target is not `RES-001`. Write targets are still eligible for
`RES-002` only when the path is a resource-like read, and for `RES-004` when the base is
`sys._MEIPASS` in a one-file build.

### 3. PyInstaller spec files are parsed, never executed

`parsing/pyinstaller_spec.py` uses `ast.parse` and `ast.literal_eval` only. It extracts:

- `Analysis` entry scripts and first positional argument;
- `datas` and `binaries` as `(source, dest)` entries;
- `hiddenimports`, `pathex`, `hookspath`, `runtime_hooks`, and `excludes`;
- `EXE`/`COLLECT` presence and the resulting one-file/one-folder mode;
- collection calls (`Tree`, `collect_*`, `copy_metadata`, `glob`).

Any value that is not a literal is recorded in `SpecInfo.unresolved` with the field,
bounded expression text, and line. It is never evaluated. A malformed spec becomes a
controlled parse error: `inspect_spec()` returns `parse_error`; the metadata layer records
it in `ProjectMetadata.spec_errors` and keeps the PyInstaller packager detection instead
of aborting fingerprinting; the resource module reports a `RES-003` `SKIPPED` check and
continues.

### 4. `RES-003` coverage is evidence-based and uncertainty-aware

A resource is covered when a `datas` source is an exact file, a parent directory, or a
glob that matches it. Spec-relative paths are resolved against the spec file directory.
Absolute `datas` sources are compared only when they resolve inside the project root.
Unresolved resource fields, collection calls, and unmatched globs set
`uncertain=True`; findings are then `Confidence.LOW` instead of `MEDIUM`. A resource that
does not exist is `RES-001`, not `RES-003`.

### 5. Rule-prefix mapping preserves the canonical catalog

The master prompt's suggested rules map as follows:

| Prompt rule | Canonical implementation |
|---|---|
| `DEP-001`–`DEP-004`, `IMP-001`–`IMP-005` | existing `DEP-001`–`DEP-009` (Phase 2) |
| `PYI-001` spec parse failure | `SYS-003` input error / `RES-003` skipped check |
| `PYI-002` missing referenced data | `RES-001` |
| `PYI-003` unresolved dynamic spec configuration | `RES-007` |
| `PYI-004` hidden import candidate | `DEP-004` (Phase 2) |
| `PYI-006` missing entry script | `RES-001` on the spec entry script |

`PYI-005` (excluded required module) is not implemented: a reliable required-module
mapping needs framework/artifact evidence from Phase 4. No `IMP-*` or `PYI-*` identifiers
are added to the catalog.

### 6. Archive and installer groundwork stays read-only

`parsing/archive.py` lists ZIP/TAR members with entry, size, and uncompressed-size bounds.
It never extracts. Absolute, parent-traversal, NUL, drive-letter, and symlink entries are
marked unsafe. `parsing/iss.py` parses common Inno Setup sections as text; it is
groundwork for Phase 5 and produces no installer findings.

## Consequences

- Resource findings are deterministic: references, specs, and findings are sorted; no
  timestamps or host absolute paths enter findings.
- The tool can explain why a path is checked or not checked, rather than treating every
  relative path as broken.
- False positives remain possible for resources generated during the build, package data
  collected by custom hooks, and resources provided externally. These are reflected in
  confidence and documented in `DIAGNOSTIC_RULES.md` §5.3.1.
- Phase 4 can reuse `SpecInfo`, `ArchiveListing`, and the `resources` reference model for
  framework and artifact checks without changing the Phase 3 rule semantics.

## Alternatives considered

- **Execute the spec in a sandbox.** Rejected: the spec is arbitrary Python and executing
  it violates ADR-0003 and the security model.
- **Treat every relative path as a missing-file error.** Rejected: it would flood healthy
  projects and contradict the false-positive controls.
- **Add `IMP-*` and `PYI-*` prefixes.** Rejected: it would fork the canonical rule
  vocabulary and duplicate Phase 2 dependency checks.
- **Use `importlib.metadata.packages_distributions()` for mapping.** Rejected: it depends
  on the audit host's installed packages, not the inspected project.
