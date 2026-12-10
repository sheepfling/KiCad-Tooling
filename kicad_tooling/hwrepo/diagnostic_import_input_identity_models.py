"""Typed provenance for direct import diagnosis inputs."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import StrictStr, model_validator

from .model_primitives import Digest, NonEmptyText, RepositoryPath, StrictModel

ImportDiagnosticInputRole = Literal[
    "discovery_policy",
    "project_manifest",
    "repository_layout",
    "toolchains_catalog",
    "import_template",
    "copied_source",
    "cad_parser_input",
]


class ImportDiagnosticInputFileIdentity(StrictModel):
    """One exact file consumed by import diagnosis, with its domain role."""

    role: ImportDiagnosticInputRole
    path: Path
    sha256: Digest

    @model_validator(mode="after")
    def require_absolute_path(self) -> ImportDiagnosticInputFileIdentity:
        if not self.path.is_absolute():
            raise ValueError("Import diagnosis input identity path must be absolute")
        return self


class ImportDiagnosticInputIdentityManifest(StrictModel):
    """Source and policy identity for one import diagnosis; it grants no approval."""

    schema_version: Literal["1"] = "1"
    project_id: StrictStr
    toolchain_id: StrictStr
    source_project: Path
    source_root: Path
    preview_status: Literal["PASS", "FAIL"] | None
    preview_report_sha256: Digest | None
    capture_state: Literal["CAPTURED", "UNAVAILABLE", "STALE"]
    destination: Path | None = None
    destination_absent: bool | None = None
    repository_layout_state: Literal["AUTHORED", "DEFAULTED"] | None = None
    selected_kicad_version: NonEmptyText | None = None
    inputs: tuple[ImportDiagnosticInputFileIdentity, ...] = ()
    copied_source_paths: tuple[RepositoryPath, ...] = ()
    excluded_source_paths: tuple[RepositoryPath, ...] = ()
    cad_input_paths: tuple[RepositoryPath, ...] = ()
    closeout_state: Literal["CURRENT", "STALE", "INCOMPLETE"]
    closeout_issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def validate_identity_scope(self) -> ImportDiagnosticInputIdentityManifest:
        if not self.source_project.is_absolute() or not self.source_root.is_absolute():
            raise ValueError("Import diagnosis source paths must be absolute")
        if self.source_project.parent != self.source_root:
            raise ValueError(
                "Import diagnosis source project must be directly under its source root"
            )
        if self.destination is not None and not self.destination.is_absolute():
            raise ValueError("Import diagnosis destination must be absolute")
        if len({(item.role, item.path) for item in self.inputs}) != len(self.inputs):
            raise ValueError("Import diagnosis input identities must be unique by role and path")
        if set(self.copied_source_paths) & set(self.excluded_source_paths):
            raise ValueError("Copied and excluded import source paths must be disjoint")
        if not set(self.cad_input_paths).issubset(self.copied_source_paths):
            raise ValueError("CAD parser inputs must come from the captured import preview")
        if self.closeout_state != "CURRENT" and not self.closeout_issues:
            raise ValueError("Non-current import diagnosis closeout requires an issue")
        if self.closeout_state == "CURRENT" and self.capture_state != "CAPTURED":
            raise ValueError("Current import diagnosis closeout requires a complete capture")
        if self.capture_state == "CAPTURED":
            roles = {item.role for item in self.inputs}
            required = {"discovery_policy", "toolchains_catalog", "import_template"}
            if self.preview_status != "PASS" or not required.issubset(roles):
                raise ValueError(
                    "Captured import diagnosis requires a passing preview and direct inputs"
                )
            if self.preview_report_sha256 is None:
                raise ValueError("Captured import diagnosis requires its preview report identity")
            if self.selected_kicad_version is None or self.destination is None:
                raise ValueError(
                    "Captured import diagnosis requires its selected toolchain and destination"
                )
        if self.repository_layout_state is None and self.capture_state == "CAPTURED":
            raise ValueError("Captured import diagnosis requires repository-layout source state")
        return self


__all__ = [
    "ImportDiagnosticInputFileIdentity",
    "ImportDiagnosticInputIdentityManifest",
    "ImportDiagnosticInputRole",
]
