"""Versioned source identity retained beside a project diagnosis receipt."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator

from .model_primitives import Digest, Identifier, NonEmptyText, StrictModel
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .source_state_models import SerializedPathDigestInventory

InputCaptureState = Literal["CAPTURED", "NOT_PROVIDED", "UNAVAILABLE", "STALE"]


class DiagnosticInputFileIdentity(StrictModel):
    """Absolute selected path and SHA-256 of the exact stable bytes read."""

    path: Path
    sha256: Digest

    @field_validator("path")
    @classmethod
    def require_absolute_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("Diagnostic input identity path must be absolute")
        return value


class ProjectDiagnosticConfigurationIdentity(StrictModel):
    """Selected project configuration plus the discovery adapters used to select it."""

    project: ProjectConfigurationIdentity
    discovery_policy: DiagnosticInputFileIdentity
    repository_layout_state: Literal["AUTHORED", "DEFAULTED"]
    repository_layout: DiagnosticInputFileIdentity | None = None

    @model_validator(mode="after")
    def validate_layout_identity(self) -> ProjectDiagnosticConfigurationIdentity:
        if (self.repository_layout_state == "AUTHORED") != (self.repository_layout is not None):
            raise ValueError("Repository layout state must agree with its source identity")
        return self


class ProjectDiagnosticInputIdentityManifest(StrictModel):
    """Local provenance receipt; it carries identity, never approval or release authority."""

    schema_version: Literal["1"] = "1"
    project_id: Identifier
    root: Path
    configuration_state: Literal["CAPTURED", "UNAVAILABLE", "STALE"]
    configuration: ProjectDiagnosticConfigurationIdentity | None = None
    portable_state: InputCaptureState
    portable_source_stable: bool | None = None
    checkout_source_hashes: SerializedPathDigestInventory
    native_state: InputCaptureState
    native_summary: DiagnosticInputFileIdentity | None = None
    native_project_id: Identifier | None = None
    native_source_hashes: SerializedPathDigestInventory
    native_declared_artifacts_sha256: SerializedPathDigestInventory
    native_consumed_artifacts: tuple[DiagnosticInputFileIdentity, ...] = ()
    netlist_state: InputCaptureState
    netlist_input: DiagnosticInputFileIdentity | None = None
    bom_state: InputCaptureState
    bom_input: DiagnosticInputFileIdentity | None = None
    parts_catalog_state: InputCaptureState
    parts_catalog: DiagnosticInputFileIdentity | None = None
    closeout_state: Literal["CURRENT", "STALE", "INCOMPLETE"]
    closeout_issues: tuple[NonEmptyText, ...] = ()

    @field_validator("root")
    @classmethod
    def require_absolute_root(cls, value: Path) -> Path:
        if not value.is_absolute():
            raise ValueError("Diagnostic input manifest root must be absolute")
        return value

    @model_validator(mode="after")
    def validate_capture_states(self) -> ProjectDiagnosticInputIdentityManifest:
        if (self.configuration_state in {"CAPTURED", "STALE"}) != (self.configuration is not None):
            raise ValueError("Configuration state must agree with its captured identity")
        if (self.native_state in {"CAPTURED", "STALE"}) != (self.native_summary is not None):
            raise ValueError("Native state must agree with its captured summary identity")
        if (self.bom_state in {"CAPTURED", "STALE"}) != (self.bom_input is not None):
            raise ValueError("BOM state must agree with its captured input identity")
        if (self.netlist_state in {"CAPTURED", "STALE"}) != (self.netlist_input is not None):
            raise ValueError("Netlist state must agree with its captured input identity")
        if (self.parts_catalog_state in {"CAPTURED", "STALE"}) != (self.parts_catalog is not None):
            raise ValueError("Parts-catalog state must agree with its captured identity")
        if self.portable_state == "CAPTURED" and self.portable_source_stable is not True:
            raise ValueError("A captured portable report requires a stable source inventory")
        if self.closeout_state != "CURRENT" and not self.closeout_issues:
            raise ValueError("Non-current diagnosis inputs require a closeout issue")
        return self


__all__ = [
    "DiagnosticInputFileIdentity",
    "InputCaptureState",
    "ProjectDiagnosticConfigurationIdentity",
    "ProjectDiagnosticInputIdentityManifest",
]
