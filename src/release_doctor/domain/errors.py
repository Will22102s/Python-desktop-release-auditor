"""Typed exceptions used by the CLI, engine, and diagnostic modules."""

from __future__ import annotations


class ReleaseDoctorError(Exception):
    """Base class for expected tool errors."""


class InputError(ReleaseDoctorError):
    """Invalid user input such as a missing project directory."""


class ConfigurationError(InputError):
    """Invalid tool configuration."""


class RegistryError(ReleaseDoctorError):
    """Module registry invariant violation (duplicate, cycle, invalid module)."""


class EngineError(ReleaseDoctorError):
    """Unrecoverable engine failure."""


class DiagnosticModuleError(ReleaseDoctorError):
    """A module failed in a controlled, expected way.

    The engine converts this into an ``ERROR`` module result and continues with
    unrelated modules.
    """

    def __init__(
        self,
        message: str,
        *,
        module_id: str | None = None,
        code: str = "SYS-002",
    ) -> None:
        super().__init__(message)
        self.module_id = module_id
        self.code = code


class ReportError(ReleaseDoctorError):
    """The audit report model cannot be serialized or is incomplete."""
