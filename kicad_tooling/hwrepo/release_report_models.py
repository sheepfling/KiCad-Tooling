"""Typed readiness and package reports shared by release operations and surfaces."""

from __future__ import annotations

from typing import Literal

from pydantic import model_validator

from .command_evidence_models import (
    CommandEvidenceInventory,
    freeze_command_evidence_inventory,
)
from .model_primitives import Identifier, NonEmptyText, StrictModel
from .policy_issue_models import PolicyIssue
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .project_models import ReleaseExportSettings
from .project_static_pipeline_models import ProjectStaticPipelineReport
from .release_export_contract import (
    release_export_commands_succeeded,
    release_export_inventories_complete,
)
from .release_model_types import ReleaseClass
from .source_state_models import (
    SerializedPathDigestInventory,
    SourceState,
    freeze_path_digest_inventory,
)


class ReleaseReadinessReport(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    lane: Literal["RELEASE_READINESS"] = "RELEASE_READINESS"
    build_authorized: Literal[False] = False
    release_id: Identifier
    release_class: ReleaseClass
    # Historical saved readiness views predate source identity on this report.
    # Fresh release checks always provide the captured source.
    source: SourceState | None = None
    status: Literal["PASS", "FAIL"]
    issues: tuple[PolicyIssue, ...]

    @model_validator(mode="after")
    def status_matches_policy_issues(self) -> ReleaseReadinessReport:
        """Keep source requirements and readiness status consistent with captured evidence."""
        if self.schema_version == "2" and self.source is None:
            raise ValueError("Release readiness schema 2 requires the captured source")
        if self.status == "PASS" and self.issues:
            raise ValueError("Release readiness with status PASS cannot contain policy issues")
        if self.status == "FAIL" and not self.issues:
            raise ValueError("Release readiness with status FAIL must contain a policy issue")
        if (
            self.status == "PASS"
            and self.source is not None
            and (self.source.commit is None or not self.source.clean)
        ):
            raise ValueError("Release readiness with status PASS requires clean committed source")
        return self


class ReleaseExportReport(StrictModel):
    schema_version: Literal["1", "2"] = "2"
    project_id: Identifier
    source: SourceState
    project_configuration_identity: ProjectConfigurationIdentity | None = None
    toolchain_id: Identifier
    settings: ReleaseExportSettings
    assembly_variant: NonEmptyText | None = None
    commands: CommandEvidenceInventory
    artifacts_sha256: SerializedPathDigestInventory
    status: Literal["PASS", "FAIL"]
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def pass_status_matches_export_evidence(self) -> ReleaseExportReport:
        """Reject a passing receipt that contradicts its captured command or source evidence."""
        identity = self.project_configuration_identity
        if self.schema_version == "2" and identity is None:
            raise ValueError("Release export schema 2 requires project configuration identity")
        if identity is not None and (
            identity.project_id != self.project_id or identity.toolchain_id != self.toolchain_id
        ):
            raise ValueError(
                "Release export project configuration identity differs from its report"
            )
        if self.status != "PASS":
            return self
        if self.issues:
            raise ValueError("Release export with status PASS cannot contain issues")
        if not self.source.clean or self.source.commit is None:
            raise ValueError("Release export with status PASS requires clean committed source")
        if not release_export_commands_succeeded(self.commands.values()):
            raise ValueError("Release export with status PASS cannot contain failed commands")
        if not release_export_inventories_complete(
            self.settings,
            self.commands.keys(),
            self.artifacts_sha256.keys(),
        ):
            raise ValueError(
                "Release export with status PASS requires complete command and artifact inventories"
            )
        return self

    @model_validator(mode="after")
    def freeze_evidence_indexes(self) -> ReleaseExportReport:
        object.__setattr__(self, "commands", freeze_command_evidence_inventory(self.commands))
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self

    def with_source_drift_failure(self) -> ReleaseExportReport:
        """Return a typed failing receipt when source changes after export capture."""
        issue = "Project source changed during export; artifacts are not passing evidence"
        return self.with_source_verification_failure(issue)

    def with_source_verification_failure(self, issue: str) -> ReleaseExportReport:
        """Retain a failing receipt when source identity could not be confirmed."""
        if self.status == "FAIL" and issue in self.issues:
            return self
        issues = self.issues if issue in self.issues else (*self.issues, issue)
        return ReleaseExportReport(
            schema_version=self.schema_version,
            project_id=self.project_id,
            source=self.source,
            project_configuration_identity=self.project_configuration_identity,
            toolchain_id=self.toolchain_id,
            settings=self.settings,
            assembly_variant=self.assembly_variant,
            commands=self.commands,
            artifacts_sha256=self.artifacts_sha256,
            status="FAIL",
            issues=issues,
        )


class ScopedReleasePortableReport(StrictModel):
    """Committed-source binding for the selected portable release lane.

    This is deliberately a different type from StaticPipelineReport: a
    selected lane can never masquerade as the repository-wide portable gate.
    """

    schema_version: Literal["1"] = "1"
    scope: Literal["release_projects"] = "release_projects"
    source: SourceState
    projects: tuple[Identifier, ...]
    checks: ProjectStaticPipelineReport
