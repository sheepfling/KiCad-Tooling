"""Typed source and check records returned by native project validation."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from pydantic import Field, field_serializer, model_validator

from .catalog_source_models import CatalogSourceIdentity
from .model_primitives import (
    Identifier,
    NonEmptyText,
    RepositoryPath,
    StrictModel,
)
from .project_configuration_identity_models import ProjectConfigurationIdentity
from .project_models import ProjectKind
from .source_state_models import (
    SerializedPathDigestInventory,
    SourceState,
    SourceStateCaptureComparison,
    SourceStateCaptureComparisonStatus,
    freeze_path_digest_inventory,
)


class NativeProjectValidationRequest(StrictModel):
    """Select the native validation receipt, KiCad CLI, and optional config."""

    output: Path
    cli: NonEmptyText
    config_path: Path | None = None


class CheckEvidence(StrictModel):
    status: Literal["PASS", "FAIL", "NOT_RUN"]
    returncode: int | None = None
    error: NonEmptyText | None = None
    findings: int | None = None
    expected_ignored_checks: tuple[Identifier, ...] = ()
    files: tuple[RepositoryPath, ...] = ()
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    identity_status: Literal["PASS", "NOT_APPLICABLE"] | None = None
    observed_version: NonEmptyText | None = None
    image: NonEmptyText | None = None

    @model_validator(mode="after")
    def freeze_source_hashes(self) -> CheckEvidence:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        return self


class ValidationSummary(StrictModel):
    schema_version: Literal["1", "2"] = "1"
    lane: Literal["KICAD_CLI"] = "KICAD_CLI"
    timestamp_utc: NonEmptyText
    checked_commit: NonEmptyText
    source: SourceState | None = None
    source_capture: SourceStateCaptureComparison | None = None
    project_id: Identifier | None = None
    pr_head_commit: str | None = None
    assurance_profile: Literal["training", "development", "production"] | None = None
    not_for_manufacture: bool | None = None
    project_kind: ProjectKind | None = None
    toolchains_catalog_source: CatalogSourceIdentity | None = None
    project_configuration_identity: ProjectConfigurationIdentity | None = None
    checks: Mapping[Identifier, CheckEvidence]
    status: Literal["PASS", "FAIL"]
    artifacts_sha256: SerializedPathDigestInventory

    @model_validator(mode="after")
    def freeze_evidence_indexes(self) -> ValidationSummary:
        object.__setattr__(self, "checks", MappingProxyType(dict(self.checks)))
        object.__setattr__(
            self,
            "artifacts_sha256",
            freeze_path_digest_inventory(self.artifacts_sha256),
        )
        return self

    @model_validator(mode="after")
    def configuration_identity_matches_native_evidence(self) -> ValidationSummary:
        identity = self.project_configuration_identity
        if self.schema_version == "2" and identity is None:
            raise ValueError("Native summary schema 2 requires project configuration identity")
        if identity is None:
            return self
        if self.project_id != identity.project_id:
            raise ValueError("Native project configuration identity names another project")
        catalog_source = self.toolchains_catalog_source
        if catalog_source is not None and (
            catalog_source.path != identity.toolchains_catalog.path
            or catalog_source.sha256 != identity.toolchains_catalog.sha256
        ):
            raise ValueError("Native toolchain source differs from project configuration identity")
        configuration_check = self.checks.get("project_configuration_sources")
        if configuration_check is not None and (
            configuration_check.source_hashes != identity.source_hashes
        ):
            raise ValueError(
                "Native configuration hash check differs from project configuration identity"
            )
        if self.schema_version == "2" and (
            catalog_source is None
            or configuration_check is None
            or configuration_check.status != "PASS"
        ):
            raise ValueError("Native summary schema 2 requires the captured configuration check")
        return self

    @model_validator(mode="after")
    def source_capture_matches_native_status(self) -> ValidationSummary:
        comparison = self.source_capture
        if comparison is None:
            return self
        check = self.checks.get("repository_source_capture")
        expected_check_status = (
            "PASS" if comparison.status == SourceStateCaptureComparisonStatus.STABLE else "FAIL"
        )
        if check is None or check.status != expected_check_status:
            raise ValueError("Native source-capture comparison differs from its check record")
        before = comparison.before
        if before.source is None:
            if self.source is not None:
                raise ValueError("Failed initial source capture cannot provide a source identity")
            expected_commit = f"SOURCE_CAPTURE_{before.status.value}"
            if self.checked_commit != expected_commit:
                raise ValueError("Failed initial source capture cannot use a commit sentinel")
        else:
            expected_commit = before.source.commit or "LOCAL_UNBOUND"
            if self.checked_commit != expected_commit:
                raise ValueError("Captured native source uses a different commit sentinel")
            if (
                self.source is None
                or self.source.commit != before.source.commit
                or self.source.files_sha256 != before.source.files_sha256
            ):
                raise ValueError("Native source identity differs from its initial capture")
        if self.status == "PASS" and comparison.status != SourceStateCaptureComparisonStatus.STABLE:
            raise ValueError(
                "Native validation cannot pass without stable repository source capture"
            )
        return self

    @model_validator(mode="after")
    def schema_two_pass_matches_check_evidence(self) -> ValidationSummary:
        if self.schema_version != "2" or self.status != "PASS":
            return self
        if (
            self.source_capture is None
            or self.source_capture.status != SourceStateCaptureComparisonStatus.STABLE
        ):
            raise ValueError("Schema-v2 native validation PASS requires stable source evidence")
        required = {
            "source_scope",
            "toolchain",
            "source_unchanged",
            "repository_source_capture",
            "project_configuration_sources",
            "governance",
            "repository",
            "product_policy",
        }
        missing = tuple(sorted(required - self.checks.keys()))
        if missing:
            raise ValueError(
                "Schema-v2 native validation PASS is missing required checks: " + ", ".join(missing)
            )

        def has_failed_check(evidence_name: str, evidence: CheckEvidence) -> bool:
            expected_rule_sentinel = (
                evidence_name == "drc_rule_compilation"
                and evidence.status == "PASS"
                and evidence.returncode == 5
                and evidence.findings is not None
                and evidence.findings > 0
            )
            return (
                evidence.status != "PASS"
                or evidence.error is not None
                or (
                    evidence.returncode is not None
                    and evidence.returncode != 0
                    and not expected_rule_sentinel
                )
            )

        failed = tuple(
            name for name, evidence in self.checks.items() if has_failed_check(name, evidence)
        )
        if failed:
            raise ValueError(
                "Schema-v2 native validation PASS conflicts with check evidence: "
                + ", ".join(sorted(failed))
            )
        return self

    @field_serializer("checks")
    def serialize_checks(
        self, checks: Mapping[Identifier, CheckEvidence]
    ) -> dict[Identifier, CheckEvidence]:
        return dict(checks)
