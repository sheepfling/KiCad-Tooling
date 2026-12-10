"""Typed public Alphus catalog inputs and consumer-facing gate inventory."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from .model_primitives import Digest, Identifier, NonEmptyText, StrictModel

ConsumerRollout = Literal["mainline", "provisional", "advisory", "not_specified"]
CiEnforcement = Literal["blocking", "informational", "not_in_ci"]


class AlphusCatalogRule(StrictModel):
    """Fields exposed by Alphus's public ``--catalog --json`` response."""

    selector: Identifier
    summary: NonEmptyText
    applies_to: tuple[NonEmptyText, ...]
    domains: tuple[NonEmptyText, ...]
    output_shape: NonEmptyText
    plugin: Identifier | None
    policy_section: NonEmptyText
    requires_files: bool


class AlphusCatalogResponse(BaseModel):
    """Typed fields used from the public response; unused plugin rows are ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    schema_version: int
    activation: NonEmptyText
    domain_tags_are_advisory: bool
    rules: tuple[AlphusCatalogRule, ...]


class QualityGateFileScope(StrictModel):
    include: tuple[NonEmptyText, ...]
    exclude: tuple[NonEmptyText, ...] = ()


class QualityGateStep(BaseModel):
    """Typed fields consumed from a rule step; unused Alphus fields are ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    kind: Literal["rule"]
    name: NonEmptyText
    rule: Identifier
    rollout: ConsumerRollout | None = None


class QualityGateProfile(StrictModel):
    name: Identifier
    steps: tuple[NonEmptyText, ...]


class QualityGateOrchestration(BaseModel):
    """Typed routing fields consumed from orchestration; unrelated metadata is ignored."""

    model_config = ConfigDict(extra="ignore", frozen=True, strict=True)

    steps: tuple[QualityGateStep, ...]
    profiles: tuple[QualityGateProfile, ...]


class QualityGateInputs(StrictModel):
    """The typed config sections consumed here; unrelated Alphus checks are ignored."""

    files: QualityGateFileScope
    orchestration: QualityGateOrchestration


class ConsumerProfilePolicy(StrictModel):
    name: Identifier
    ci_enforcement: CiEnforcement


class ConsumerPolicy(StrictModel):
    schema_version: Literal[1]
    profiles: tuple[ConsumerProfilePolicy, ...]


class GateProfileAssignment(StrictModel):
    profile: Identifier
    rollout: ConsumerRollout
    ci_enforcement: CiEnforcement


class QualityGateEntry(StrictModel):
    selector: Identifier
    summary: NonEmptyText
    applies_to: tuple[NonEmptyText, ...]
    domains_advisory: tuple[NonEmptyText, ...]
    plugin: Identifier | None
    policy_section: NonEmptyText
    output_shape: NonEmptyText
    requires_files: bool
    profile_assignments: tuple[GateProfileAssignment, ...] = ()


class QualityGateCatalogSources(StrictModel):
    repository_root: NonEmptyText
    quality_gates_path: NonEmptyText
    quality_gates_sha256: Digest
    consumer_policy_path: NonEmptyText
    consumer_policy_sha256: Digest
    ci_entrypoint_path: NonEmptyText
    ci_entrypoint_sha256: Digest
    alphus_catalog_sha256: Digest


class QualityGateCatalog(StrictModel):
    schema_version: Literal[1]
    morphology_status: Literal["not_exposed_by_public_catalog"]
    domain_tags_are_advisory: bool
    sources: QualityGateCatalogSources
    file_scope: QualityGateFileScope
    total_gate_count: int
    configured_gate_count: int
    selected_gate_count: int
    gates: tuple[QualityGateEntry, ...]
