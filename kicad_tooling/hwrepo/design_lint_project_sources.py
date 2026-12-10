"""Bind design-lint policy identity to shared project configuration sources."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .catalog_source_documents import CatalogSourceDocument
from .design_lint_report_evidence_validation import ProjectPolicySourceIdentity
from .discovery import ProjectConfigDocument, ProjectRegistryEntry, ProjectRegistrySnapshot
from .project_configuration_sources import (
    ProjectConfigurationSources,
    capture_project_configuration_by_id,
)
from .project_models import ProjectConfig, ProjectRecord, ToolchainsCatalog


@dataclass(frozen=True, slots=True)
class DesignLintProjectSources:
    """Project configuration sources plus design-lint's policy identity."""

    configuration: ProjectConfigurationSources
    policy_identity: ProjectPolicySourceIdentity

    def __post_init__(self) -> None:
        project_id = self.configuration.project.id
        contract_source = self.configuration.config_document.test_contract.source
        if self.policy_identity.project_id != project_id:
            raise ValueError("Design-lint policy identity must belong to the captured project")
        if self.policy_identity.project_manifest_sha256 != self.configuration.entry.source.sha256:
            raise ValueError("Design-lint manifest identity must come from the captured registry")
        if (
            self.policy_identity.policy_path != contract_source.path
            or self.policy_identity.policy_sha256 != contract_source.sha256
        ):
            raise ValueError("Design-lint policy identity must come from the captured contract")

    @property
    def registry(self) -> ProjectRegistrySnapshot:
        """Expose the registry snapshot used by the shared configuration owner."""
        return self.configuration.registry

    @property
    def entry(self) -> ProjectRegistryEntry:
        """Expose the exact manifest-selected project entry."""
        return self.configuration.entry

    @property
    def toolchains_document(self) -> CatalogSourceDocument[ToolchainsCatalog]:
        """Expose the captured toolchain catalog document."""
        return self.configuration.toolchains_document

    @property
    def config_document(self) -> ProjectConfigDocument:
        """Expose the project config and captured checks-contract document."""
        return self.configuration.config_document

    @property
    def project(self) -> ProjectRecord:
        """Return the project record selected by the captured registry."""
        return self.configuration.project

    @property
    def config(self) -> ProjectConfig:
        """Return config parsed from the captured manifest and checks contract."""
        return self.configuration.config

    def require_current(self, root: Path) -> None:
        """Block if the registry, project contract, or toolchain catalog changed during lint."""
        try:
            self.configuration.require_current(root, label="Project manifest or lint policy")
        except OSError as exc:
            raise OSError(
                f"Project manifest or lint policy changed during inspection: {exc}"
            ) from exc
        except ValueError as exc:
            raise ValueError(
                f"Project manifest or lint policy changed during inspection: {exc}"
            ) from exc


def capture_design_lint_project_sources(
    root: Path,
    project_id: str,
    *,
    configuration_sources: ProjectConfigurationSources | None = None,
) -> DesignLintProjectSources:
    """Resolve config and report identity from one shared configuration capture."""
    configuration = configuration_sources
    if configuration is None:
        configuration = capture_project_configuration_by_id(root, project_id)
    if configuration.project.id != project_id:
        raise ValueError("Design-lint configuration belongs to another project")
    contract_source = configuration.config_document.test_contract.source
    identity = ProjectPolicySourceIdentity(
        project_id=project_id,
        project_manifest_sha256=configuration.entry.source.sha256,
        policy_path=contract_source.path,
        policy_sha256=contract_source.sha256,
    )
    return DesignLintProjectSources(configuration=configuration, policy_identity=identity)
