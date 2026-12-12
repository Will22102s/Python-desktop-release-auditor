"""Built-in engine rules.

Phase 1 contains only engine/system rules. Diagnostic domain rules are added by
their implementation phases; this module does not fake future checks.
"""

from __future__ import annotations

from release_doctor.domain.enums import Category, Confidence, Severity
from release_doctor.rules.catalog import RuleCatalog, RuleDefinition


def build_default_catalog() -> RuleCatalog:
    catalog = RuleCatalog()
    catalog.register(
        RuleDefinition(
            rule_id="SYS-001",
            module_id="engine",
            category=Category.ENGINE,
            title="Module registry invariant failure",
            description=(
                "The registry contains duplicate module ids, an unknown dependency, "
                "or a dependency cycle."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation="Fix the module registration or dependency declarations.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SYS-002",
            module_id="engine",
            category=Category.ENGINE,
            title="Diagnostic module crashed",
            description=(
                "A diagnostic module raised an unexpected exception or returned invalid data."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Inspect the module implementation and rerun the audit.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SYS-003",
            module_id="engine",
            category=Category.ENGINE,
            title="Input could not be parsed or read",
            description="A file required by a diagnostic could not be read or parsed safely.",
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Check file permissions and malformed project metadata, then rerun.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SYS-004",
            module_id="engine",
            category=Category.ENGINE,
            title="Diagnostic module exceeded its time budget",
            description="A module did not finish within the configured cooperative deadline.",
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Reduce the module's workload or raise the configured audit limits.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SYS-005",
            module_id="engine",
            category=Category.ENGINE,
            title="Packager is detected but not supported for deep diagnostics",
            description=(
                "The project uses a packager that Phase 1 does not diagnose deeply. "
                "This is a coverage gap, not a pass."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation="Use a supported packager or wait for a later release.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-001",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="No recognized project metadata found",
            description=(
                "No pyproject.toml, setup.py, setup.cfg, requirements file, or Pipfile "
                "was found in the project root."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Add standard Python project metadata before packaging.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-002",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Project metadata contains contradictory fields",
            description=("Project name or Python requirement differs across metadata sources."),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Make project metadata consistent across pyproject, setup.cfg, and setup.py."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-003",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Python requirement is missing",
            description=("The project does not declare a Python version requirement."),
            default_severity=Severity.LOW,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Declare requires-python in pyproject.toml or python_requires in setup.cfg."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-004",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Python requirement is incompatible with the audit host",
            description=(
                "The declared minimum Python version is newer than the interpreter "
                "running the audit."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Run the audit with a compatible Python version and verify the build interpreter."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-005",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Multiple dependency managers detected",
            description=(
                "More than one dependency-management convention is present in the project."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.HIGH,
            remediation="Choose one dependency manager and document the source of truth.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-006",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Multiple desktop frameworks detected",
            description=(
                "More than one of Tkinter, PySide6, PyQt6, or Flet appears in first-party "
                "source or declared dependencies."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation="Confirm the intended framework and remove or isolate the others.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-007",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="No entry point could be identified",
            description=(
                "No main.py, app.py, __main__.py, package entry point, or declared "
                "script could be resolved to a source file."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Declare the desktop entry point explicitly or add a conventional main module."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-008",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="No desktop packager detected",
            description=(
                "No PyInstaller spec, Flet configuration, pyside6-deploy spec, or "
                "Nuitka project file was detected."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation="Add the packaging configuration used for the desktop release.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-009",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Target platform could not be determined",
            description=("No explicit target was supplied and no target configuration was found."),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Pass --target (for example windows-x64) or add target configuration.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-010",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Custom build backend declared",
            description=("The project uses a build backend that the doctor does not recognize."),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation="Verify that the custom backend is compatible with the packaging workflow.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-011",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Virtual environment found inside the project tree",
            description=(
                "A local virtual environment directory is present and may be included "
                "in scans or packaging if not excluded."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Keep virtual environments outside the project or exclude them from packaging."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="PROJ-012",
            module_id="fingerprint",
            category=Category.PROJECT,
            title="Target is outside validated release coverage",
            description=(
                "The selected or inferred target operating system has no validated "
                "artifact, framework, or signature coverage in this release."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Audit a supported target (for example windows-x64) before a release "
                "decision; treat this report as source-level evidence only."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-001",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Imported module is not declared as a dependency",
            description=(
                "First-party source imports a module that is neither standard library, "
                "local, nor declared in project metadata."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Declare the dependency or confirm that the import is provided another way."
            ),
            references=("https://packaging.python.org/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-002",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Declared dependency is never imported",
            description=(
                "A production dependency is not imported by first-party source and may "
                "be unnecessary or dynamically loaded."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.MEDIUM,
            remediation="Verify whether the dependency is used dynamically or remove it.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-003",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Dynamic import detected",
            description=(
                "Source uses importlib.import_module or __import__. Static packaging "
                "analysis may not discover the imported module."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.MEDIUM,
            remediation="Verify whether PyInstaller needs an explicit hidden import.",
            references=("https://pyinstaller.org/en/stable/spec-files.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-004",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Possible hidden import for PyInstaller",
            description=(
                "A literal dynamic import is not declared in the PyInstaller hidden imports."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation="Add the module to hiddenimports if the packaged app needs it.",
            references=("https://pyinstaller.org/en/stable/spec-files.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-005",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Platform-specific import lacks an environment marker",
            description=(
                "An import is guarded by a platform condition, but its dependency "
                "declaration does not carry a matching environment marker."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation="Add a PEP 508 marker such as sys_platform == 'win32'.",
            references=("https://packaging.python.org/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-006",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Development dependency included in production configuration",
            description=(
                "A dev-only package, or a recognized development tool such as pytest, "
                "mypy, black, ruff, or coverage, is imported by first-party source or "
                "listed in PyInstaller hidden imports while being declared for production."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Move the package to development dependencies and remove it from the "
                "release, unless the application genuinely uses it at runtime."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-007",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Production dependency is unpinned",
            description=(
                "A production dependency has no version constraint, so builds are not reproducible."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.HIGH,
            remediation="Add a version constraint and use a lockfile for reproducible builds.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-008",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Dependency metadata files disagree",
            description=(
                "The same package has different version specifiers in different metadata files."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation="Choose one source of truth or align the version constraints.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="DEP-009",
            module_id="dependencies",
            category=Category.DEPENDENCIES,
            title="Native extension dependency requires platform-specific handling",
            description=(
                "A declared production dependency is known to ship native extensions "
                "that may need platform-specific packaging."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Verify the native extension is available for the target platform and architecture."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-001",
            module_id="resources",
            category=Category.RESOURCES,
            title="Referenced resource file is missing",
            description=(
                "A statically resolvable resource path does not exist in the project or "
                "in a declared PyInstaller data source."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Add the missing file, correct the path, or declare the resource in the "
                "packaging configuration."
            ),
            references=("https://pyinstaller.org/en/stable/runtime-information.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-002",
            module_id="resources",
            category=Category.RESOURCES,
            title="Resource path depends on the current working directory",
            description=(
                "A resource is opened through a relative path or a path built from the "
                "process working directory."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Resolve resources relative to the application bundle or module location, "
                "for example sys._MEIPASS for PyInstaller one-file builds."
            ),
            references=("https://pyinstaller.org/en/stable/runtime-information.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-003",
            module_id="resources",
            category=Category.RESOURCES,
            title="Resource is not covered by statically visible PyInstaller datas",
            description=(
                "A resource referenced by first-party source was not found in a "
                "statically inspectable PyInstaller spec datas declaration. The audit "
                "does not interpret --add-data arguments, build scripts, or "
                "environment-driven build commands, so this is a coverage limitation, "
                "not proof that the resource is absent from the final build."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Add the resource to datas, verify the build command or build script that "
                "adds it, or confirm that a custom hook or collection call includes it in "
                "the packaged application."
            ),
            references=("https://pyinstaller.org/en/stable/spec-files.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-004",
            module_id="resources",
            category=Category.RESOURCES,
            title="One-file build writes to a temporary extracted resource",
            description=(
                "A one-file PyInstaller build writes to a path under sys._MEIPASS, which "
                "is extracted to a temporary directory."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Write user data to a persistent per-user directory instead of the "
                "temporary extraction directory."
            ),
            references=("https://pyinstaller.org/en/stable/runtime-information.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-005",
            module_id="resources",
            category=Category.RESOURCES,
            title="External configuration file path is not robust after installation",
            description=(
                "A configuration path resolves outside the project root and may not exist "
                "after installation."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Ship a default configuration and resolve user configuration from a "
                "documented per-user location."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-006",
            module_id="resources",
            category=Category.RESOURCES,
            title="Absolute development path found in source or configuration",
            description=(
                "Source or PyInstaller configuration contains an absolute path tied to a "
                "development machine."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Use a path relative to the project, module, or application bundle instead "
                "of an absolute development path."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="RES-007",
            module_id="resources",
            category=Category.RESOURCES,
            title="Resource reference is dynamically constructed",
            description=(
                "A resource path is computed at runtime and cannot be resolved statically."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.LOW,
            remediation=(
                "Verify the resolved path and ensure the possible files are included in the "
                "packaging configuration."
            ),
            references=("https://pyinstaller.org/en/stable/spec-files.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-001",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Required Qt platform plugin is missing from the artifact",
            description=(
                "The inspected artifact does not contain the platform plugin required by "
                "the selected Windows target."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Verify the PyInstaller Qt hook or explicitly include the platform plugin "
                "for the target platform."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-002",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Required Qt core library is missing from the artifact",
            description=(
                "The inspected artifact does not contain a Qt core shared library required "
                "to start a PySide6 or PyQt6 application."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Include the Qt core library in the release artifact and verify the "
                "PyInstaller Qt hook ran."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-003",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Required Qt image-format plugin is missing",
            description=(
                "Source loads images through Qt, but the inspected artifact has no "
                "image-format plugin directory or plugin."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Include the Qt imageformats plugins needed by the image formats the "
                "application loads."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-004",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Qt plugin path is inconsistent with the artifact layout",
            description=(
                "Source adds an explicit Qt library path that does not exist in the "
                "inspected artifact."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Use the plugin path produced by the packaging tool or include the "
                "referenced plugin directory in the artifact."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-005",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Referenced QML module/resource is not bundled",
            description=(
                "Source loads a literal QML file that is absent from the inspected artifact."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Add the QML files or module to the packaging data configuration and "
                "verify the QML import path."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="QT-006",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Qt translation files are missing for declared locales",
            description=(
                "Source references Qt translation files or locales, but the inspected "
                "artifact contains no matching translation file."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Include the compiled .qm translation files in the artifact or remove the "
                "unused locale reference."
            ),
            references=("https://doc.qt.io/qtforpython-6/deployment/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="TK-001",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Tcl/Tk runtime data is missing from the artifact",
            description=(
                "The inspected artifact contains a Tkinter application but no Tcl/Tk "
                "runtime data directory or shared library."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Verify that the PyInstaller Tkinter hook collected the Tcl/Tk data and "
                "libraries for the target platform."
            ),
            references=("https://docs.python.org/3/library/tkinter.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="TK-002",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Application icon or image resource is missing",
            description=(
                "Tkinter source references a literal icon or image file that is absent "
                "from the inspected artifact."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Add the icon or image file to the packaging data configuration and "
                "resolve it relative to the application bundle."
            ),
            references=("https://docs.python.org/3/library/tkinter.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="TK-003",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Referenced Tk theme is missing",
            description=(
                "Tkinter source selects a non-built-in theme that is absent from the "
                "inspected artifact."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.MEDIUM,
            remediation=("Include the custom Tk theme data or use a built-in theme such as clam."),
            references=("https://docs.python.org/3/library/tkinter.ttk.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="FLET-001",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="flet build project detected; deep diagnostics unsupported",
            description=(
                "The project uses the flet build toolchain, whose Flutter and native "
                "packaging internals are outside the V1 static diagnostic scope."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Use flet pack for a PyInstaller-based artifact that this tool can inspect, "
                "or validate the flet build output manually."
            ),
            references=("https://flet.dev/docs/publish/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="FLET-002",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Extension may be unsupported by flet pack",
            description=(
                "A Flet extension package is used in a project packaged with flet pack, "
                "which may not collect the extension's native assets automatically."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Verify the extension is included in the PyInstaller artifact, or use "
                "flet build when the extension requires Flutter-side assets."
            ),
            references=("https://flet.dev/docs/publish/using-pyinstaller/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="FLET-003",
            module_id="framework",
            category=Category.FRAMEWORK,
            title="Flet asset is not declared for packaging",
            description=(
                "Flet source references a literal asset that is not covered by a declared "
                "assets directory or Flet asset configuration."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Declare the asset directory in the Flet configuration or add the asset "
                "to the packaging data configuration."
            ),
            references=("https://flet.dev/docs/publish/using-pyinstaller/",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-001",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Expected executable is missing from the release directory",
            description=(
                "The inspected release directory contains no expected executable for the "
                "detected packager and target."
            ),
            default_severity=Severity.CRITICAL,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Rebuild the release and verify the expected executable is present in the "
                "artifact directory."
            ),
            references=("https://pyinstaller.org/en/stable/usage.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-002",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Executable architecture does not match the target",
            description=(
                "The PE machine type of the main executable does not match the selected "
                "target architecture."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Build the executable with an interpreter and toolchain for the target "
                "architecture."
            ),
            references=("https://learn.microsoft.com/windows/win32/debug/pe-format",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-003",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Expected runtime DLL/library is missing",
            description=(
                "A one-folder Windows artifact contains no Python runtime DLL expected for "
                "a PyInstaller build."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Verify the PyInstaller build completed and that the Python runtime DLL is "
                "present in the one-folder artifact."
            ),
            references=("https://pyinstaller.org/en/stable/usage.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-004",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Development artifact found in the release directory",
            description=(
                "The release directory contains source, VCS metadata, virtual-environment, "
                "cache, or debug files that should not be distributed."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Remove development files from the release directory or exclude them from "
                "the packaging step."
            ),
            references=("https://pyinstaller.org/en/stable/usage.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-005",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Empty directory found in the release directory",
            description="The release directory contains a directory with no files.",
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation="Remove empty directories from the release artifact.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-006",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Unexpectedly large file found in the release directory",
            description=(
                "A single file is unusually large and may indicate an accidental bundled "
                "dataset, debug artifact, or packaging mistake."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.MEDIUM,
            remediation="Verify the large file is required and intentionally distributed.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-007",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Executable version metadata is missing",
            description=(
                "The main Windows executable has no PE version resource, so Windows "
                "Explorer and update tooling cannot show product version metadata."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Add a version resource to the executable build, for example with a "
                "PyInstaller version file."
            ),
            references=("https://learn.microsoft.com/windows/win32/debug/pe-format",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="ART-008",
            module_id="artifacts",
            category=Category.ARTIFACT,
            title="Release directory contains an unexpected top-level layout",
            description=(
                "The release artifact is wrapped in an extra directory, contains a nested "
                "dist/build directory, or otherwise does not match the expected layout."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Ship the packager output directory directly and remove nested build or "
                "distribution directories."
            ),
            references=("https://pyinstaller.org/en/stable/usage.html",),
        )
    )
    _register_security_rules(catalog)
    _register_installer_rules(catalog)
    return catalog


def _register_security_rules(catalog: RuleCatalog) -> None:
    catalog.register(
        RuleDefinition(
            rule_id="SEC-001",
            module_id="security",
            category=Category.SECURITY,
            title="Private key material found",
            description=(
                "A file contains a PEM or OpenSSH private-key block. The value is never "
                "copied into a finding, log, or report."
            ),
            default_severity=Severity.CRITICAL,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Remove the key from the project or release tree, rotate it, and load it "
                "from a secret store at build time."
            ),
            references=("https://cwe.mitre.org/data/definitions/312.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-002",
            module_id="security",
            category=Category.SECURITY,
            title="Environment or credential file included in the project or release",
            description=(
                "A file that conventionally stores credentials, environment values, or "
                "private keys is present. Only the file name is reported."
            ),
            default_severity=Severity.CRITICAL,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Remove the file, add it to .gitignore, and provide configuration through "
                "environment variables or a secret store."
            ),
            references=("https://cwe.mitre.org/data/definitions/538.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-003",
            module_id="security",
            category=Category.SECURITY,
            title="Likely API key or access token found",
            description=(
                "A provider token prefix or a credential-shaped assignment was found. "
                "Only the pattern class and length are reported."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Remove the credential, rotate it if it was real, and load it from the "
                "environment at runtime."
            ),
            references=("https://cwe.mitre.org/data/definitions/798.html",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-004",
            module_id="security",
            category=Category.SECURITY,
            title="Development database found in release",
            description=(
                "The release artifact contains a database file that is normally created "
                "by development or testing."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation="Remove the database from the release artifact.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-005",
            module_id="security",
            category=Category.SECURITY,
            title="Debug log or crash dump found in release",
            description=(
                "The release artifact contains a log, crash dump, or core file that may "
                "include environment details or user data."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Remove diagnostic output from the release artifact.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-006",
            module_id="security",
            category=Category.SECURITY,
            title="Windows executable is unsigned",
            description=(
                "The main Windows executable has no embedded Authenticode certificate "
                "table, or a verifier reported that no signature was found."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Sign the executable and installer with an Authenticode certificate before "
                "distribution."
            ),
            references=("https://learn.microsoft.com/windows/win32/seccrypto/tools-for-signing",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-007",
            module_id="security",
            category=Category.SECURITY,
            title="Authenticode signature is invalid",
            description=(
                "A signature verifier reported that the embedded Authenticode signature "
                "could not be validated."
            ),
            default_severity=Severity.CRITICAL,
            default_confidence=Confidence.HIGH,
            remediation="Re-sign the artifact and verify the certificate chain and timestamp.",
            references=("https://learn.microsoft.com/windows/win32/seccrypto/tools-for-signing",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-008",
            module_id="security",
            category=Category.SECURITY,
            title="Signing certificate is expired or not yet valid",
            description=(
                "A signature verifier reported that the signing certificate is outside "
                "its validity period."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation="Re-sign with a currently valid certificate and timestamp the signature.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-009",
            module_id="security",
            category=Category.SECURITY,
            title="Signature is not timestamped",
            description=(
                "The signature is valid but carries no timestamp, so it will not remain "
                "valid after the signing certificate expires."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Re-sign with a trusted timestamp server.",
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-010",
            module_id="security",
            category=Category.SECURITY,
            title="Signer identity does not match declared publisher",
            description=(
                "The signer name reported by the verifier does not match the publisher "
                "declared in project metadata."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Sign with the certificate that matches the declared publisher, or update "
                "the declared publisher."
            ),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="SEC-011",
            module_id="security",
            category=Category.DISTRIBUTION,
            title="SmartScreen reputation cannot be determined locally",
            description=(
                "Microsoft Defender SmartScreen reputation depends on Microsoft telemetry "
                "and cannot be established by a local static audit. This rule is guidance "
                "only and never reports trust or distrust."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Sign releases with a stable certificate, build reputation over time, and "
                "submit false positives to Microsoft."
            ),
            references=(
                "https://learn.microsoft.com/windows/win32/api/winbase/nf-winbase-winverifytrust",
            ),
        )
    )


def _register_installer_rules(catalog: RuleCatalog) -> None:
    catalog.register(
        RuleDefinition(
            rule_id="INST-001",
            module_id="installer",
            category=Category.INSTALLER,
            title="Installer writes to a protected location without elevation",
            description=(
                "The installer requests the lowest privilege level but writes to a "
                "machine-wide location that normally requires elevation."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Request administrative privileges for machine-wide locations, or install "
                "per user under the user profile."
            ),
            references=("https://jrsoftware.org/ishelp/index.php?topic=setup_privilegesrequired",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-002",
            module_id="installer",
            category=Category.INSTALLER,
            title="User data is stored under the installation directory",
            description=(
                "The installer places data that changes at runtime under the application "
                "installation directory, which may be read-only or removed on upgrade."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Store user data under the user profile or a writable application-data directory."
            ),
            references=("https://jrsoftware.org/ishelp/index.php?topic=consts",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-003",
            module_id="installer",
            category=Category.INSTALLER,
            title="Upgrade may overwrite user configuration or data",
            description=(
                "The installer copies a configuration or data file into the installation "
                "directory without a flag that preserves an existing file."
            ),
            default_severity=Severity.CRITICAL,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Use onlyifdoesntexist or a user-data location so upgrades do not replace "
                "user configuration."
            ),
            references=("https://jrsoftware.org/ishelp/index.php?topic=filessection",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-004",
            module_id="installer",
            category=Category.INSTALLER,
            title="Uninstaller may delete persistent user data",
            description=(
                "The uninstaller deletes a path that appears to contain user data or configuration."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Ask the user before deleting personal data, or leave user-data directories "
                "in place on uninstall."
            ),
            references=("https://jrsoftware.org/ishelp/index.php?topic=uninstalldeletesection",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-005",
            module_id="installer",
            category=Category.INSTALLER,
            title="Uninstaller is not configured",
            description=(
                "The installer disables the uninstaller, so users cannot remove the "
                "application through the normal Windows mechanism."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.HIGH,
            remediation="Enable the Inno Setup uninstaller unless the product is portable.",
            references=("https://jrsoftware.org/ishelp/index.php?topic=setup_uninstallable",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-006",
            module_id="installer",
            category=Category.INSTALLER,
            title="Installer lacks application version metadata",
            description=(
                "The installer script does not declare AppVersion, so Add/Remove Programs "
                "cannot show a meaningful version."
            ),
            default_severity=Severity.LOW,
            default_confidence=Confidence.HIGH,
            remediation="Declare AppVersion in the [Setup] section.",
            references=("https://jrsoftware.org/ishelp/index.php?topic=setup_appversion",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-007",
            module_id="installer",
            category=Category.INSTALLER,
            title="Per-user and per-machine install modes are inconsistent",
            description=(
                "The installer mixes a per-user privilege level with a machine-wide "
                "default directory or registry root."
            ),
            default_severity=Severity.MEDIUM,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Use {autopf} and {autoreg} so the directory and registry root follow the "
                "selected install mode."
            ),
            references=("https://jrsoftware.org/ishelp/index.php?topic=consts",),
        )
    )
    catalog.register(
        RuleDefinition(
            rule_id="INST-008",
            module_id="installer",
            category=Category.INSTALLER,
            title="NSIS or MSI project detected; deep inspection is unsupported",
            description=(
                "An NSIS script, WiX source, or MSI package was detected. Phase 5 inspects "
                "Inno Setup scripts only; this is a coverage gap, not a pass."
            ),
            default_severity=Severity.INFO,
            default_confidence=Confidence.HIGH,
            remediation=(
                "Use Inno Setup for deep installer diagnostics, or review the NSIS/MSI "
                "configuration manually."
            ),
        )
    )
