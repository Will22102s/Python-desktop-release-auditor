"""Production diagnostic module registration.

The production registry contains project fingerprinting, dependency inspection,
resource/path inspection, framework deployment inspection, release-artifact
inspection, installer inspection, and security inspection. Reporting is handled
by the CLI and the ``reporting`` package, not by diagnostic modules.
"""

from release_doctor.engine.registry import ModuleRegistry
from release_doctor.modules.artifacts import ArtifactsModule
from release_doctor.modules.dependencies import DependencyModule
from release_doctor.modules.fingerprint import FingerprintModule
from release_doctor.modules.framework import FrameworkModule
from release_doctor.modules.installer import InstallerModule
from release_doctor.modules.resources import ResourcesModule
from release_doctor.modules.security import SecurityModule
from release_doctor.parsing.authenticode import SignatureVerifier
from release_doctor.rules.catalog import RuleCatalog
from release_doctor.rules.definitions import build_default_catalog


def build_default_registry(
    catalog: RuleCatalog | None = None,
    *,
    signature_verifier: SignatureVerifier | None = None,
) -> ModuleRegistry:
    """Return the production registry for the current build.

    ``signature_verifier`` is a test seam. Production callers omit it and the
    security module uses SignTool only when the host capability is present.
    """
    rules = catalog if catalog is not None else build_default_catalog()
    registry = ModuleRegistry()
    registry.register(FingerprintModule(rules))
    registry.register(DependencyModule(rules))
    registry.register(ResourcesModule(rules))
    registry.register(FrameworkModule(rules))
    registry.register(ArtifactsModule(rules))
    registry.register(InstallerModule(rules))
    registry.register(SecurityModule(rules, verifier=signature_verifier))
    return registry
