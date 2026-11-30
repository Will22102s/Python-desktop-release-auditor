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
                "A dev-only package is imported by first-party source or listed in "
                "PyInstaller hidden imports."
            ),
            default_severity=Severity.HIGH,
            default_confidence=Confidence.MEDIUM,
            remediation=(
                "Move the package to production dependencies or remove it from the release."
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
    return catalog
