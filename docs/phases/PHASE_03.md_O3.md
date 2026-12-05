# MASTER PROMPT — PHASE 3

# Python Desktop Release Doctor

## Static Analysis Engine

You are the Lead Python Engineer responsible for implementing Phase 3 of Python Desktop Release Doctor.

You are operating through OpenCode.

The project has completed:

- Phase 0: Project Foundation \& Architecture.
- Phase 1: Core Engine \& CLI.
- Phase 2: Project Fingerprinting \& Detection Engine.

Your task is to implement the first substantial diagnostic capabilities of Python Desktop Release Doctor.

Phase 2 enabled the application to understand a Python project's structure, dependencies, framework, packaging technology, build backend, and entry-point candidates.

Phase 3 must use that information to identify potential problems in the project before distribution.

You are implementing a STATIC ANALYSIS ENGINE.

The engine must inspect source code, dependency declarations, resource references, and PyInstaller configuration files without executing the inspected application.

The implementation must be deterministic, evidence-based, secure, testable, and maintainable.

Your most important responsibility is to produce trustworthy diagnostic findings.

A tool that reports fewer accurate problems is more valuable than one that produces hundreds of speculative warnings.

---

# 1\. PRODUCT CONTEXT

Product:

Python Desktop Release Doctor

Repository:

python-desktop-release-doctor

Product category:

Developer Productivity / DevOps / Python Desktop Release Quality Assurance.

Product positioning:

"Audit your Python desktop application before release. Find missing dependencies, broken resource paths, packaging problems, and distribution risks before they reach your users."

The product uses deterministic Python scripts to analyze applications.

An AI agent may interpret findings and explain remediation options, but it must not invent diagnostic results.

The diagnostic engine is the source of truth.

---

# 2\. FIRST TASK: REPOSITORY INSPECTION

Before modifying anything, inspect the actual repository.

Read the relevant Phase 0 documentation:

- docs/PRODUCT\_SPEC.md
- docs/ARCHITECTURE.md
- docs/DIAGNOSTIC\_RULES.md
- docs/REPORT\_SCHEMA.md
- docs/SECURITY\_MODEL.md
- docs/TEST\_STRATEGY.md
- docs/PHASE\_ROADMAP.md
- docs/adr/

Also inspect:

- README.md
- pyproject.toml
- Existing source code.
- Core models.
- Diagnostic module interface.
- Diagnostic registry.
- Diagnostic execution engine.
- Diagnostic context.
- Project fingerprinting implementation.
- ProjectProfile.
- Fingerprinting result models.
- Existing CLI.
- Existing tests and fixtures.
- Existing rule definitions.
- AGENTS.md and repository instructions.
- Git status.

Discover actual file locations rather than assuming the proposed structure was implemented exactly.

## Compatibility requirement

Phase 0, Phase 1, and Phase 2 are the architectural foundation.

Preserve existing functionality.

Do not unnecessarily rewrite:

- Core data models.
- Diagnostic execution engine.
- Registry.
- Project fingerprinting.
- CLI.
- Path handling.
- Existing tests.

If additional functionality requires extending existing models, make backward-compatible changes wherever practical.

Document significant architectural changes in ADRs.

Do not silently redesign previous phases.

---

# 3\. PHASE 3 OBJECTIVES

Implement three diagnostic subsystems.

## A. Dependency Inspector

Identify:

- Declared dependency inconsistencies.
- Third-party import candidates not represented in declared dependency metadata.
- Potentially missing dependencies.
- Dynamic import patterns.
- Optional imports.
- Platform-specific imports.
- Development dependency contamination.
- Potential hidden import candidates.
- Imports that cannot be confidently classified.

## B. Resource \& Path Inspector

Identify:

- Missing referenced assets.
- Missing images.
- Missing JSON and YAML resources.
- Missing templates.
- Missing fonts and other application assets.
- Potentially problematic relative paths.
- Potential current-working-directory assumptions.
- Resource references that may be problematic after packaging.
- Unresolved dynamic resource paths.
- Resource declarations that reference nonexistent files.

## C. PyInstaller Configuration Inspector

Statically inspect:

- PyInstaller spec files.
- Hidden imports.
- Datas.
- Binaries.
- Exclusions.
- Collection settings.
- Runtime hooks.
- Application entry points.
- One-file versus one-folder configuration.
- Potentially missing resource declarations.
- Suspicious or unresolved configuration expressions.

These three subsystems must integrate with the existing diagnostic engine.

---

# 4\. STRICT SCOPE

## IN SCOPE

- Dependency metadata analysis.
- Python AST import analysis.
- Import classification.
- Dynamic import detection.
- Potential hidden import detection.
- Optional dependency analysis.
- Source-based resource discovery.
- Static path analysis.
- Asset existence checking.
- PyInstaller spec-file parsing.
- Diagnostic rule implementation.
- Evidence generation.
- Finding classification.
- Confidence classification.
- Diagnostic registry integration.
- `doctor audit` integration.
- Unit tests.
- Integration tests.
- Synthetic test fixtures.
- Documentation updates.

## OUT OF SCOPE

Do NOT implement:

- Framework-specific Qt plugin validation.
- Tkinter runtime validation.
- PySide6 deployment validation.
- PyQt6 deployment validation.
- Flet packaging validation.
- DLL inspection.
- PE executable analysis.
- Binary architecture detection.
- Windows code-signing verification.
- SmartScreen analysis.
- Secret scanning.
- Installer inspection.
- Runtime smoke testing.
- HTML report generation.
- Final JSON report generation.
- Markdown checklist generation.
- CI/CD release gating.
- GitHub Actions integration.
- GitLab CI integration.
- Final SKILL.md.

These features belong to later phases.

Do not implement future-phase functionality just because the code could be reused.

---

# 5\. STATIC ANALYSIS SAFETY MODEL

This requirement overrides all implementation convenience.

The inspected project must be treated as untrusted input.

The following operations are strictly prohibited during ordinary auditing:

- Importing target project modules.
- Executing target project source files.
- Running setup.py.
- Executing PyInstaller `.spec` files.
- Executing custom build backends.
- Installing project dependencies.
- Running package installation scripts.
- Activating project virtual environments.
- Executing shell commands found in configuration files.
- Running application tests.
- Launching packaged executables.

Use static parsing only.

## 5.1 Python source analysis

Use Python AST parsing.

For example:

``` python
import ast

source = file_path.read_text(encoding="utf-8")
tree = ast.parse(source)
```

This is a conceptual example.

Production code must handle:

- Invalid UTF-8.
- Syntax errors.
- Large files.
- Unexpected encodings.
- Permission errors.
- File changes during scanning.

AST analysis must never execute the source being inspected.

## 5.2 PyInstaller spec analysis

PyInstaller `.spec` files are executable Python configuration files.

They must be treated as untrusted Python code.

You MUST NOT:

- Import spec files.
- Execute spec files.
- Use `exec`.
- Use `eval`.
- Invoke PyInstaller to evaluate configurations.
- Invoke arbitrary functions declared inside them.

Use AST parsing and safe literal extraction.

For example, `ast.literal_eval()` may be used on suitable literal expression nodes.

However, it must never be treated as a general-purpose evaluator.

If a configuration expression requires execution to understand, classify it as unresolved.

---

# 6\. DEPENDENCY INSPECTOR ARCHITECTURE

Implement a dependency inspection subsystem.

Suggested logical components:

``` text
dependency/
├── inspector.py
├── import_analyzer.py
├── dependency_parser.py
├── import_classifier.py
├── dynamic_import_detector.py
├── optional_import_analyzer.py
├── distribution_mapping.py
└── models.py
```

Adapt this to the actual project architecture.

Avoid creating unnecessary files or abstractions.

The inspector should consume the ProjectProfile created in Phase 2.

---

# 7\. DEPENDENCY DECLARATION ANALYSIS

Parse common dependency declaration sources.

Support the project's actual declared package formats, including:

- pyproject.toml.
- requirements.txt.
- requirements-dev.txt.
- Poetry dependency declarations.
- Optional dependency groups.
- PDM configuration.
- Pipfile.
- Relevant dependency metadata from setup.cfg.

Also inspect lockfiles where useful for identifying declared dependency state.

Do not assume every dependency format has identical semantics.

## 7.1 Dependency categories

Distinguish:

- Runtime dependencies.
- Development dependencies.
- Optional dependencies.
- Platform-specific dependencies.
- Build-system dependencies.
- Transitive dependencies.
- Unclassified declarations.

Build-system dependencies should not automatically be treated as runtime application dependencies.

Development-only packages should not automatically be treated as release dependencies.

## 7.2 Requirements parsing

Support common requirements syntax.

Examples:

``` text
PySide6>=6.8
requests==2.32.0
Pillow>=10
```

Where supported, account for:

- Version specifiers.
- Environment markers.
- Extras.
- Editable declarations.
- Requirement includes.
- Comments.
- Constraints.
- Direct references.

Do not blindly treat every line in a requirements file as a simple package name.

Handle unsupported syntax explicitly.

Do not execute pip or dependency installation commands to resolve requirements.

## 7.3 Dependency normalization

Package names can have different textual representations.

For example:

``` text
PySide6
pyside6
PySide-6
```

Apply appropriate canonical package-name normalization where valid.

Do not invent equivalencies between unrelated packages.

Use a packaging library only if already selected or justified by the Phase 0 architecture.

---

# 8\. PYTHON IMPORT ANALYSIS

Use Python AST to inspect imports.

Recognize:

``` python
import requests
```

``` python
from pathlib import Path
```

``` python
from PySide6.QtWidgets import QApplication
```

``` python
from . import helpers
```

``` python
from myapp.services import database
```

Collect:

- Absolute imports.
- Relative imports.
- Imported module names.
- Root module names.
- Import locations.
- Import context.
- Conditional import context, where detectable.

Do not import modules to determine what they contain.

## 8.1 Import classification

Each import should be assigned an appropriate classification.

Suggested categories:

- STANDARD\_LIBRARY.
- LOCAL\_PROJECT.
- THIRD\_PARTY\_CANDIDATE.
- OPTIONAL.
- PLATFORM\_SPECIFIC.
- DYNAMIC.
- UNKNOWN.

The exact values should follow the existing architecture.

## 8.2 Standard library detection

Distinguish standard-library imports from third-party imports.

Use the available interpreter's standard-library module information carefully.

However, remember that the interpreter running Release Doctor may differ from the application's declared Python version.

Where possible, account for the target Python version.

If classification is uncertain, use UNKNOWN rather than confidently misclassifying an import.

Do not mistake standard-library modules for missing external dependencies.

## 8.3 Local project module detection

Resolve imports that belong to the project itself.

Support common source layouts:

``` text
project/
├── main.py
├── helpers.py
└── services/
    ├── __init__.py
    └── database.py
```

And:

``` text
project/
├── src/
│   └── myapp/
│       ├── __init__.py
│       ├── main.py
│       └── services/
│           └── database.py
```

Account for:

- Source roots.
- Package directories.
- Relative imports.
- Namespace-package structures where practical.
- Generated modules that may not exist in source form.

Do not classify unresolved local imports as confirmed missing third-party dependencies.

---

# 9\. DISTRIBUTION PACKAGE MAPPING

Python import names and installable distribution names are not always identical.

Examples:

``` text
PIL      -> Pillow
cv2      -> opencv-python
yaml     -> PyYAML
bs4      -> beautifulsoup4
```

Implement a controlled mapping strategy.

Do not assume:

``` text
import_name == distribution_name
```

Use:

1. Known standard-library information.
2. Known local project module information.
3. A curated mapping for recognized popular packages.
4. Available metadata from Phase 2.
5. Explicit UNKNOWN results when mapping is uncertain.

Do not depend on packages installed in the machine running Release Doctor to determine whether the target project declares a dependency.

That would make detection environment-dependent and unreliable.

Do not use `importlib.metadata.packages_distributions()` as the sole source of truth for the inspected project.

Any optional mapping database should be documented and testable.

---

# 10\. POTENTIALLY UNDECLARED DEPENDENCIES

Compare imports against declared dependencies.

However, this operation must be conservative.

A package appearing in source imports but not in the main dependency group is not automatically missing.

It might be:

- A standard-library module.
- A local project module.
- An optional dependency.
- A development-only dependency.
- A platform-specific dependency.
- A dependency declared in another configuration.
- A dynamically provided module.
- A package with a different distribution name.
- A generated or vendored module.

Use evidence-based classifications.

Example finding:

``` text
[MEDIUM] DEP-001

Potential undeclared dependency

Import:
requests

Source:
src/myapp/api_client.py

Finding:
The third-party import "requests" was detected,
but no corresponding runtime dependency declaration
was identified in the inspected dependency metadata.

Impact:
The application may fail in environments where the
dependency is not otherwise available.

Recommendation:
Verify whether requests is provided through another
dependency mechanism or declare it as a runtime dependency.
```

This must be reported as a potential issue, not a proven runtime failure.

## Important

If the dependency manager or declaration format is unsupported, explain that limitation.

Never claim dependency completeness when the entire project dependency configuration could not be understood.

---

# 11\. DYNAMIC IMPORT DETECTION

Identify common dynamic import patterns.

Examples:

``` python
importlib.import_module("myapp.backends.pdf")
```

``` python
__import__("some_module")
```

``` python
module_name = get_backend_name()
importlib.import_module(module_name)
```

Distinguish between:

- Static literal module names.
- Partially computed module names.
- Fully dynamic module names.
- Conditional imports.

Literal dynamic imports can provide useful evidence.

Computed imports should be reported as unresolved dynamic import candidates.

Do not execute code to resolve them.

Example:

``` text
[INFO] IMP-001

Dynamic import detected.

Location:
src/myapp/plugin_loader.py:42

Expression:
importlib.import_module(module_name)

Finding:
The imported module is determined dynamically.

Impact:
Static packaging tools may not discover all dynamically
loaded modules.

Recommendation:
Verify whether the possible modules are included in
the packaging configuration.
```

Do not automatically declare a missing PyInstaller hidden import.

That conclusion requires additional evidence.

---

# 12\. OPTIONAL AND CONDITIONAL IMPORTS

Recognize common optional import patterns.

Example:

``` python
try:
    import optional_backend
except ImportError:
    optional_backend = None
```

Recognize:

- try/except ImportError.
- importlib.util.find\_spec.
- TYPE\_CHECKING blocks.
- Platform-specific conditional imports.
- Known optional plugin loading patterns.

Distinguish optional dependencies from mandatory application dependencies.

Example:

``` python
if sys.platform == "win32":
    import win32api
```

This is not necessarily a missing dependency on Linux.

Record the platform condition where statically identifiable.

Do not treat every conditional import as a defect.

---

# 13\. DEPENDENCY FINDING RULES

Implement stable diagnostic rule identifiers.

Use the Phase 0 rule naming convention.

Suggested initial rules:

| Rule ID | Description |
| --- | --- |
| DEP-001 | Potential undeclared third-party dependency |
| DEP-002 | Dependency declaration could not be parsed |
| DEP-003 | Potential runtime dependency placed only in development dependencies |
| DEP-004 | Potential dependency declaration inconsistency |
| IMP-001 | Dynamic import detected |
| IMP-002 | Potential hidden import candidate |
| IMP-003 | Unresolved import classification |
| IMP-004 | Platform-specific import detected |
| IMP-005 | Optional dependency pattern detected |

These are proposed initial rules.

Review their necessity and overlap before implementing them.

Not every observation must create a warning.

Informational records may be sufficient for some cases.

## Evidence

Every finding must include useful evidence:

- Rule ID.
- Affected file.
- Line number where available.
- Import name.
- Declaration source.
- Relevant context.
- Explanation of uncertainty.

Do not include unrelated source code.

Avoid copying secrets or sensitive configuration values.

---

# 14\. RESOURCE \& PATH INSPECTOR ARCHITECTURE

Implement a separate resource-analysis subsystem.

Suggested logical components:

``` text
resources/
├── inspector.py
├── resource_discovery.py
├── path_analyzer.py
├── reference_detector.py
├── existence_checker.py
├── pyinstaller_resource_analyzer.py
└── models.py
```

Adapt to the real architecture.

The subsystem should identify references to external resources and determine whether those resources exist in the project.

---

# 15\. RESOURCE REFERENCE DETECTION

Recognize common patterns that reference files.

Examples:

``` python
open("config.json")
```

``` python
Path("assets/logo.png")
```

``` python
Image.open("assets/photo.png")
```

``` python
loadUi("ui/main_window.ui")
```

``` python
open("templates/report.html")
```

Also consider:

- YAML files.
- SQLite database paths.
- Fonts.
- Images.
- Audio files.
- Video files.
- UI definition files.
- JSON data files.
- Configuration files.
- HTML templates.
- Static resources referenced through common library APIs.

Do not treat every string literal as a resource.

Use AST context and recognized API patterns.

## 15.1 Supported analysis

Initially support:

- Literal relative paths.
- Literal absolute paths.
- Simple path joins.
- Common `pathlib.Path` expressions.
- Recognizable resource-loading calls.
- Common package resource patterns where safely identifiable.

## 15.2 Dynamic resource references

Example:

``` python
resource_path = get_resource_directory() / filename
```

If the path cannot be resolved statically, report an unresolved resource reference where appropriate.

Do not invent a path.

Do not assume that an unresolved resource is missing.

---

# 16\. PATH ANALYSIS

Detect potentially problematic path assumptions.

Examples:

``` python
open("assets/logo.png")
```

``` python
Path.cwd() / "config.json"
```

``` python
os.getcwd()
```

``` python
os.path.abspath("assets/logo.png")
```

Evaluate how paths are constructed.

Consider:

- Current working directory.
- Source file directory.
- Package directory.
- `__file__`.
- `sys._MEIPASS`.
- Explicit absolute paths.
- Package resource APIs.

Distinguish a potential problem from a confirmed problem.

For example:

``` python
open("assets/logo.png")
```

is not automatically incorrect.

It becomes suspicious when the application assumes a particular working directory without evidence that it is consistently established.

## Resource path analysis should identify:

- Which expression creates the path.
- Which file references it.
- The likely resolution base.
- Whether the referenced resource currently exists.
- Whether resolution is uncertain.
- Whether packaging-specific behavior may matter.

Example finding:

``` text
[MEDIUM] PATH-001

Potential working-directory dependency.

Location:
src/myapp/main.py:28

Expression:
Path.cwd() / "assets" / "logo.png"

Finding:
The application constructs a resource path using
the current working directory.

Impact:
The resource may not be found when the application
is launched through a shortcut or installer that uses
a different working directory.

Recommendation:
Verify the intended resource location and consider
using an application-relative or package-resource path.
```

This is a heuristic warning, not proof of a defect.

---

# 17\. RESOURCE EXISTENCE CHECKING

For supported static references:

1. Resolve the reference using a documented resolution strategy.
2. Check whether the expected file exists.
3. Record the evidence.
4. Report unresolved references honestly.

Do not search the entire filesystem to find a similarly named file.

Search only within the allowed project boundary and configured scan roots.

Handle:

- Missing files.
- Directories referenced as files.
- Symlinks.
- Case sensitivity.
- Relative paths.
- Permission errors.
- Broken symlinks.
- Ambiguous multiple matches.

Do not automatically select a similarly named file.

## Important

A missing resource in the source tree does not always prove a packaging defect.

It may be generated during the build.

It may be provided externally.

It may be optional.

Use confidence and impact classifications appropriately.

---

# 18\. PYINSTALLER RESOURCE COMPATIBILITY

Analyze resource-related code patterns that may matter when packaging with PyInstaller.

Consider:

- Paths relative to `__file__`.
- Paths relative to `sys._MEIPASS`.
- Paths based on `Path.cwd()`.
- External data files.
- Referenced resources not declared in known spec-file data collections.

Understand that PyInstaller has different behaviors for one-folder and one-file builds.

However, do not claim that every application requires a particular resource-path pattern.

The tool must consider the actual code and packaging configuration.

Example:

``` text
[MEDIUM] RES-001

Potential packaging resource issue.

Source:
src/myapp/main.py

Referenced resource:
assets/logo.png

Packaging evidence:
The resource does not appear in the statically
inspectable PyInstaller data declarations.

Impact:
The resource may be absent from the packaged application.

Recommendation:
Verify whether the resource is included through another
build mechanism or add it to the appropriate packaging data.
```

This finding must account for the fact that a spec file may use computed configuration that cannot be resolved statically.

If configuration is incomplete, lower confidence or mark the check as inconclusive.

---

# 19\. PYINSTALLER SPEC INSPECTOR

Implement a dedicated static PyInstaller configuration analyzer.

It must never execute `.spec` files.

Recognize the common structure:

``` python
a = Analysis(
    ["src/main.py"],
    pathex=[],
    binaries=[],
    datas=[
        ("assets", "assets"),
    ],
    hiddenimports=[
        "myapp.backends.pdf",
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
)

pyz = PYZ(a.pure)

exe = EXE(...)
```

This is an illustrative example.

## 19.1 Inspectable fields

Where statically extractable, inspect:

- Entry-point scripts.
- `pathex`.
- `datas`.
- `binaries`.
- `hiddenimports`.
- `hookspath`.
- `runtime_hooks`.
- `excludes`.
- `collect_submodules`.
- `collect_data_files`.
- One-file versus one-folder configuration indicators.

Some of these values may be defined indirectly.

Do not execute expressions to discover their results.

## 19.2 Safe AST inspection

Use AST parsing.

For suitable literal nodes, use safe literal extraction.

For calls or computed values:

- Identify their presence.
- Extract static arguments where possible.
- Record unresolved expressions.
- Avoid assuming their runtime result.

Never execute arbitrary function calls.

## 19.3 Static configuration model

Create an internal model containing:

- Spec file path.
- Entry-point candidates.
- Declared data files.
- Declared binaries.
- Hidden imports.
- Exclusions.
- Hooks.
- Collection operations.
- Unresolved expressions.
- Parse status.
- Extraction confidence.

## 19.4 Potential diagnostic rules

Use the established rule naming scheme.

Suggested identifiers:

| Rule ID | Description |
| --- | --- |
| PYI-001 | PyInstaller spec file could not be parsed |
| PYI-002 | Potentially missing referenced data file |
| PYI-003 | Unresolved dynamic spec configuration |
| PYI-004 | Potential hidden import candidate not represented in statically visible configuration |
| PYI-005 | Potentially excluded required module |
| PYI-006 | Potentially missing application entry-point script |

Review each rule for evidence quality.

Do not produce a finding merely because a spec file contains executable code.

All PyInstaller spec files contain executable configuration syntax by design.

---

# 20\. DIAGNOSTIC RULE ENGINE INTEGRATION

Use the existing diagnostic rule architecture.

If Phase 0 defined JSON rule metadata, implement compatible rule definitions.

Do not force complex AST logic into JSON.

A rule definition may contain:

- Rule ID.
- Title.
- Category.
- Default severity.
- Description.
- Recommendation.
- Documentation reference.
- Enabled status.

The Python implementation should contain the actual detection logic.

Do not duplicate rule metadata unnecessarily.

Follow the existing rule loading and validation architecture.

## Severity guidelines

Use the established severity model:

- CRITICAL.
- HIGH.
- MEDIUM.
- LOW.
- INFO.

Recommended conservative defaults:

| Finding | Suggested severity |
| --- | --- |
| Confirmed referenced required resource missing | HIGH or MEDIUM depending on evidence |
| Potential undeclared dependency | MEDIUM |
| Dynamic import candidate | INFO |
| Potential hidden import | MEDIUM or LOW |
| Unresolved resource path | INFO or LOW |
| Potential working-directory assumption | MEDIUM |
| Malformed relevant dependency metadata | MEDIUM |
| Unresolved computed spec expression | INFO |

These are starting recommendations.

Severity must reflect actual impact and certainty.

Do not inflate severity to make the report look more impressive.

Confidence and severity must remain independent.

---

# 21\. DIAGNOSTIC MODULE INTEGRATION

Register the implemented inspectors through the existing diagnostic registry.

Recommended production modules:

1. Dependency Inspector.
2. Resource \& Path Inspector.
3. PyInstaller Configuration Inspector.

Follow the actual DiagnosticModule interface established in Phase 1.

Each module must:

- Have a stable identifier.
- Receive DiagnosticContext.
- Use the ProjectProfile from Phase 2.
- Produce standardized DiagnosticResult objects.
- Return findings with evidence.
- Report skipped checks correctly.
- Handle operational errors consistently.

Do not bypass the execution engine.

Do not create a parallel diagnostic framework.

## Module applicability

A PyInstaller-specific diagnostic should be marked NOT\_APPLICABLE or SKIPPED when the project does not use PyInstaller, according to the Phase 0 status definitions.

Do not report PyInstaller findings for unrelated packaging systems.

Likewise, unsupported or unresolved project structures should not silently produce a successful diagnostic status.

---

# 22\. AUDIT COMMAND INTEGRATION

Make the existing command:

``` bash
doctor audit ./MyDesktopApp
```

execute the new diagnostic modules.

Expected workflow:

``` text
Project path
     |
     v
Project Fingerprinting
     |
     v
ProjectProfile
     |
     v
Diagnostic Context
     |
     +----------------------+
     |                      |
     v                      v
Dependency Inspector   Resource Inspector
     |                      |
     v                      v
Import Analysis         Path Analysis
     |                      |
     v                      v
Dependency Findings     Resource Findings
     |                      |
     +----------+-----------+
                |
                v
       PyInstaller Inspector
                |
                v
       Diagnostic Engine
                |
                v
       Result Aggregation
                |
                v
       Terminal Summary
```

This is a conceptual execution diagram.

Follow the actual orchestration architecture.

## Terminal output

Display:

- Project name.
- Detected framework.
- Detected packager.
- Modules executed.
- Findings by severity.
- Key findings.
- Skipped checks.
- Operational errors.
- Audit completeness.
- Readiness status.

Do not implement final HTML or machine-readable report generation yet.

That belongs to Phase 6.

The CLI must accurately represent what actually happened.

---

# 23\. SYNTHETIC TEST FIXTURES

Create synthetic projects specifically designed to test the new diagnostics.

Do not use real user projects.

All fixtures must be safe static-analysis inputs.

## A. Dependency fixtures

### 01 — Healthy Dependency Project

Contains:

- Standard-library imports.
- Declared third-party dependencies.
- Local project modules.
- Valid dependency metadata.

Expected:

No false undeclared-dependency findings.

### 02 — Potential Undeclared Dependency

Contains:

``` python
import requests
```

But no corresponding runtime dependency declaration.

Expected:

A potential undeclared dependency finding with evidence.

### 03 — Import/Distribution Name Mapping

Contains:

``` python
import PIL
import yaml
```

Declared dependencies:

``` text
Pillow
PyYAML
```

Expected:

Correct package-to-import mapping.

### 04 — Optional Dependencies

Contains imports protected by ImportError handling.

Expected:

Optional imports are not incorrectly classified as mandatory missing dependencies.

### 05 — Dynamic Imports

Contains literal and computed dynamic import patterns.

Expected:

Literal patterns are recognized; computed imports remain unresolved.

### 06 — Local Project Imports

Contains local packages and relative imports.

Expected:

Local imports are not incorrectly reported as missing third-party dependencies.

### 07 — Platform-Specific Imports

Contains Windows-only and Linux-only imports.

Expected:

Conditional imports are classified appropriately.

### 08 — Standard Library Imports

Contains imports available in the relevant Python version.

Expected:

No false external dependency findings.

## B. Resource fixtures

### 09 — Healthy Resource Project

All statically recognized resources exist.

Expected:

No missing resource findings.

### 10 — Missing Resource Project

References an intentionally nonexistent image.

Expected:

A missing resource finding with source location.

### 11 — Working Directory Assumption

Contains resource paths based on Path.cwd().

Expected:

A potential path warning, not a confirmed missing file unless evidence supports it.

### 12 — Dynamic Resource Paths

Contains computed resource references.

Expected:

Unresolved resource observations without fabricated missing-file findings.

### 13 — Resource Path Resolution

Contains resources referenced using `__file__` and pathlib.

Expected:

Correct relative resolution where the expression is statically understandable.

## C. PyInstaller fixtures

### 14 — Healthy PyInstaller Spec

Contains valid static declarations.

Expected:

Correct extraction of entry point, datas, binaries, and hidden imports.

### 15 — Missing Static Data File

Declares a nonexistent resource in datas.

Expected:

A potential or confirmed missing source-file finding, depending on static evidence.

### 16 — Dynamic Spec Expressions

Contains computed values and function calls.

Expected:

Unresolved expressions are recorded without execution.

### 17 — Hidden Import Candidate

Source contains a literal dynamic import not represented in visible hiddenimports.

Expected:

A carefully classified potential hidden-import finding.

### 18 — Malformed Spec File

Contains invalid Python syntax.

Expected:

Controlled parse failure.

## D. Security fixtures

Include:

- Symlink outside project root.
- Large files.
- Malformed files.
- Permission errors.
- Deep directory trees.
- Binary files.
- Unexpected encodings.

Verify that scanning remains bounded and safe.

---

# 24\. TESTING REQUIREMENTS

Implement comprehensive automated tests.

At minimum:

## Dependency tests

- Standard-library classification.
- Local module resolution.
- Third-party import identification.
- Package/distribution name mapping.
- Optional import handling.
- Dynamic import detection.
- Conditional import detection.
- Platform-specific imports.
- Dependency metadata parsing.
- Malformed dependency configuration.
- Unknown distribution mapping.
- Duplicate declarations.
- Lockfile interpretation.

## Resource tests

- Literal path detection.
- Relative path resolution.
- `__file__`-based resolution.
- pathlib expressions.
- Path.cwd() detection.
- Missing resource detection.
- Existing resource detection.
- Dynamic path handling.
- Unsupported path expressions.
- Symlink handling.
- Resource scanning boundaries.

## PyInstaller tests

- Spec parsing.
- Entry-point extraction.
- Datas extraction.
- Binaries extraction.
- Hidden imports extraction.
- Exclusions extraction.
- Runtime hooks.
- Collection calls.
- Unresolved expressions.
- Invalid spec files.
- Resource existence checks.
- No execution of spec files.

## Engine integration tests

- All three diagnostic modules register correctly.
- All three modules produce standardized results.
- Unrelated modules continue after an error.
- Not-applicable modules are correctly classified.
- Finding ordering is deterministic.
- Aggregated summaries are correct.

## CLI integration tests

Verify:

``` bash
doctor audit ./fixtures/healthy_project
```

and:

``` bash
doctor audit ./fixtures/broken_project
```

Confirm that output reflects actual diagnostic findings.

---

# 25\. FALSE-POSITIVE PREVENTION

This is a major product-quality requirement.

The diagnostic engine must distinguish:

1. Confirmed defect.
2. Strongly supported problem.
3. Heuristic warning.
4. Informational observation.
5. Unknown or unresolved condition.

Examples:

### Incorrect

"Missing dependency detected: requests."

Based solely on seeing `import requests` and not finding it in one requirements file.

### Correct

"Potential undeclared dependency: requests. The import is present in application source, but no corresponding runtime declaration was identified in the dependency metadata that could be inspected."

### Incorrect

"Resource path is broken."

Based solely on seeing `Path.cwd()`.

### Correct

"The application constructs a resource path relative to its working directory. This may cause failures when launched from another directory."

### Incorrect

"PyInstaller hidden import is missing."

Based solely on finding `importlib.import_module()`.

### Correct

"A dynamic import is present. Verify that the possible imported modules are included in the final packaging configuration."

### Incorrect

"Missing file."

Based on a resource path whose dynamic resolution could not be determined.

### Correct

"The resource path could not be resolved statically. No missing-file conclusion was reached."

These distinctions should be reflected in finding evidence, severity, and confidence.

---

# 26\. PERFORMANCE AND SCANNING LIMITS

Follow the file-scanning policy from Phase 0 and Phase 2.

Use reasonable bounds.

Do not scan:

- `.git/`
- `.venv/`
- `venv/`
- `env/`
- `site-packages/`
- `__pycache__/`
- `.tox/`
- `.nox/`
- `.pytest_cache/`
- `build/`, where unnecessary
- Other configured generated directories.

Do not blindly exclude useful source directories named `build` without considering the project structure.

Avoid processing the same source file repeatedly.

Consider bounded caching within an audit.

Ensure deterministic output regardless of filesystem enumeration order.

When a scan limit is reached:

- Record the limitation.
- Identify incomplete analysis.
- Do not silently report success.

Do not perform full-project filesystem searches for unresolved assets.

Keep searches within configured project boundaries.

---

# 27\. DOCUMENTATION UPDATES

Update the existing documentation.

## docs/ARCHITECTURE.md

Document:

- Dependency analysis architecture.
- Import classification.
- Resource analysis.
- Path resolution.
- PyInstaller static parsing.
- Diagnostic registration.
- Data flow.

## docs/DIAGNOSTIC\_RULES.md

Document every implemented rule:

- Rule identifier.
- Title.
- Severity.
- Confidence behavior.
- Detection logic.
- Evidence requirements.
- False-positive limitations.
- Recommended remediation.

## docs/SECURITY\_MODEL.md

Document:

- AST-based inspection.
- Safe spec parsing.
- File traversal boundaries.
- Symlink handling.
- File-size limits.
- No-execution guarantees.
- Error handling.

## docs/TEST\_STRATEGY.md

Add dependency, resource, PyInstaller, and false-positive test coverage.

## docs/PHASE\_ROADMAP.md

Update Phase 3 completion status.

## README.md

Add the new audit capabilities.

Use actual tested examples.

Do not claim support for checks that remain incomplete.

## ADRs

Create or update ADRs for significant decisions involving:

- Import classification.
- Distribution package mapping.
- Resource path resolution.
- Dynamic import interpretation.
- PyInstaller AST analysis.
- Scan limitations.
- Confidence and severity assignment.

---

# 28\. IMPLEMENTATION WORKFLOW

Follow this sequence.

### Step 1 — Inspect

Read Phase 0–2 documentation and existing implementation.

### Step 2 — Plan

Prepare a short implementation plan identifying the models and interfaces that must be extended.

### Step 3 — Dependency models

Implement the dependency-analysis data structures and classification system.

### Step 4 — Dependency parser

Implement static dependency metadata parsing.

### Step 5 — AST import analyzer

Implement import collection and classification.

### Step 6 — Dependency findings

Implement conservative undeclared dependency and dynamic import rules.

### Step 7 — Resource models

Implement resource reference and resolution data structures.

### Step 8 — Resource detector

Implement AST-based resource reference detection.

### Step 9 — Path analysis

Implement relative path and working-directory analysis.

### Step 10 — Resource existence checking

Verify statically resolvable references.

### Step 11 — PyInstaller inspector

Implement safe static `.spec` analysis.

### Step 12 — Diagnostic integration

Register all three production diagnostic modules.

### Step 13 — CLI integration

Integrate the modules with `doctor audit`.

### Step 14 — Synthetic fixtures

Create test projects with known expected results.

### Step 15 — Automated tests

Execute the complete test suite.

### Step 16 — False-positive review

Inspect findings manually against expected behavior.

### Step 17 — Security review

Confirm that no project code or spec files were executed.

### Step 18 — Documentation

Update architecture, rules, tests, roadmap, and README.

### Step 19 — Final verification

Run:

- Unit tests.
- Integration tests.
- Security tests.
- Linting.
- Formatting checks.
- Type checking, where configured.

### Step 20 — Completion report

Provide the structured report defined below.

Do not begin Phase 4.

---

# 29\. ACCEPTANCE CRITERIA

Phase 3 is complete only when:

| Requirement | Acceptance criteria |
| --- | --- |
| Dependency parsing | Supported dependency metadata is parsed safely |
| Import analysis | Imports are collected using AST |
| Import classification | Standard library, local, third-party, optional, and unknown states are distinguished |
| Package mapping | Known import/distribution differences are handled |
| Dynamic imports | Literal and computed dynamic imports are differentiated |
| Undeclared dependencies | Findings are conservative and evidence-based |
| Resource discovery | Supported resource references are identified |
| Path analysis | Potential working-directory problems are identified |
| Resource resolution | Statically resolvable files are checked |
| PyInstaller parsing | Spec files are inspected without execution |
| PyInstaller extraction | Static configuration values are extracted accurately |
| Diagnostic integration | Three modules use the existing execution engine |
| Error handling | Malformed inputs do not crash unrelated diagnostics |
| Determinism | Equivalent inputs produce equivalent results |
| Security | No target application code is executed |
| False-positive controls | Heuristic observations are not presented as confirmed defects |
| Testing | All relevant tests pass |
| Documentation | Implemented capabilities are documented accurately |

Do not declare the phase complete if critical tests fail.

If some detection patterns are unsupported, document them clearly.

---

# 30\. FINAL COMPLETION REPORT

When finished, provide:

# Phase 3 Completion Report

## 1\. Implementation Summary

Describe the implemented subsystems.

## 2\. Dependency Inspector

Include:

- Supported dependency formats.
- Import classification methods.
- Package-name mapping coverage.
- Dynamic import detection.
- Known limitations.

## 3\. Resource \& Path Inspector

Include:

- Supported resource patterns.
- Path-resolution capabilities.
- Missing-file detection.
- Working-directory analysis.
- Known limitations.

## 4\. PyInstaller Inspector

Include:

- Supported spec-file constructs.
- Extracted configuration values.
- Unresolved expression handling.
- Known limitations.

## 5\. Diagnostic Rules

Provide a table:

| Rule ID | Description | Severity | Confidence behavior |
| --- | --- | --- | --- |

## 6\. Files Created

List all new files.

## 7\. Files Modified

List all modified files.

## 8\. CLI Demonstrations

Show actual output for:

- A healthy synthetic project.
- A project with an undeclared dependency candidate.
- A project with a missing resource.
- A project with dynamic imports.
- A project with a PyInstaller configuration problem.

Do not fabricate output.

## 9\. Testing Results

Report:

- Tests executed.
- Tests passed.
- Tests failed.
- Coverage, if measured.
- Linting.
- Type checking.
- Security tests.

## 10\. False-Positive Assessment

Identify known limitations and remaining uncertainty.

## 11\. Security Verification

Explain how you verified that:

- Target source files were not executed.
- PyInstaller spec files were not executed.
- No dependencies were installed.
- Filesystem boundaries were respected.
- Sensitive content was not exposed.

## 12\. Acceptance Checklist

Mark every criterion:

- PASS
- FAIL
- NOT TESTED
- DEFERRED

## 13\. Phase 4 Readiness

Explain whether the system is ready for framework-specific and release-artifact diagnostics.

Identify remaining blockers.

## 14\. Git Status

Summarize repository modifications.

Do not commit unless explicitly instructed.

---

# 31\. EXECUTION RULES

1. Inspect the repository before editing.
2. Read the actual Phase 0–2 architecture documentation.
3. Preserve existing functionality.
4. Use the existing diagnostic engine.
5. Implement real static analysis.
6. Never execute target application code.
7. Never execute PyInstaller spec files.
8. Never install target dependencies.
9. Never invoke build backends.
10. Never run arbitrary project commands.
11. Keep findings evidence-based.
12. Distinguish unknown from missing.
13. Distinguish heuristic warnings from confirmed defects.
14. Write automated tests alongside implementation.
15. Validate against synthetic projects.
16. Document significant architectural changes.
17. Do not implement Phase 4 features.
18. Do not generate the final SKILL.md.
19. Do not claim unsupported detection capabilities.
20. Do not claim successful completion without verification.

If Phase 1 or Phase 2 contains a defect blocking Phase 3, make the smallest necessary correction.

Document and test that correction.

Do not rewrite unrelated systems.

Work independently using sound engineering judgment.

---

# FINAL DIRECTIVE

Implement the first three production diagnostic capabilities of Python Desktop Release Doctor:

1. Dependency Inspector.
2. Resource \& Path Inspector.
3. PyInstaller Configuration Inspector.

The system must inspect real Python projects and produce meaningful, evidence-backed findings.

It must distinguish confirmed problems from heuristic observations and unresolved conditions.

It must never execute the inspected project or its packaging configuration.

**Accuracy, safety, and diagnostic trustworthiness take priority over the number of findings.**

Begin by inspecting the repository and reading the actual architecture and implementation from Phases 0, 1, and 2.
