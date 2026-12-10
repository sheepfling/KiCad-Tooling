"""Role-tagged identities for the direct files that define a project configuration."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal

from pydantic import model_validator

from .model_primitives import Digest, Identifier, RepositoryPath, StrictModel
from .source_state_models import SourceHashInventory


class ProjectConfigurationFileIdentity(StrictModel):
    """Repository path and digest for one named project-configuration input."""

    path: RepositoryPath
    sha256: Digest


class ProjectConfigurationIdentity(StrictModel):
    """Exact direct inputs and selected toolchain for one project configuration."""

    schema_version: Literal["1"] = "1"
    project_id: Identifier
    toolchain_id: Identifier
    project_manifest: ProjectConfigurationFileIdentity
    checks_contract: ProjectConfigurationFileIdentity
    toolchains_catalog: ProjectConfigurationFileIdentity

    @model_validator(mode="after")
    def configuration_sources_are_distinct(self) -> ProjectConfigurationIdentity:
        paths = (
            self.project_manifest.path,
            self.checks_contract.path,
            self.toolchains_catalog.path,
        )
        if len(paths) != len(set(paths)):
            raise ValueError("Project configuration source roles must name distinct files")
        return self

    @property
    def source_hashes(self) -> SourceHashInventory:
        """Return the role-tagged inputs in the legacy path-to-digest form."""
        return MappingProxyType(
            {
                self.project_manifest.path: self.project_manifest.sha256,
                self.checks_contract.path: self.checks_contract.sha256,
                self.toolchains_catalog.path: self.toolchains_catalog.sha256,
            }
        )

    def matches_source_hashes(self, source_hashes: Mapping[str, str]) -> bool:
        """Compare this explicit configuration identity with a source hash inventory."""
        return all(source_hashes.get(path) == digest for path, digest in self.source_hashes.items())
