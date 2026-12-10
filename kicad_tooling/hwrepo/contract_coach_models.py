"""Non-authorizing authored-versus-observed netlist review records."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .command_evidence_models import (
    CommandEvidenceInventory,
    freeze_command_evidence_inventory,
)
from .connector_peer_pin_models import SimilarConnectorPinGroup
from .model_primitives import Digest, Identifier, NonEmptyText, StrictModel
from .netlist_contract_models import NetlistContract
from .project_models import ProjectKind
from .return_net_models import ReturnNetGroup
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory


class ContractDifference(StrictModel):
    kind: Literal["component", "net"]
    identifier: NonEmptyText
    difference: Literal["observed_only", "authored_only", "different"]


class ContractCoachReport(StrictModel):
    """Observed netlist inventory for human contract review, never an approval."""

    schema_version: Literal["1"] = "1"
    lane: Literal["CONTRACT_COACH"] = "CONTRACT_COACH"
    status: Literal["READY_FOR_REVIEW", "BLOCKED"]
    project_id: Identifier
    project_kind: ProjectKind | None = None
    review_state: Literal["UNREVIEWED"] = "UNREVIEWED"
    electrical_coverage: Literal[False] = False
    build_authorized: Literal[False] = False
    selected_runner: Literal["local", "container"] | None = None
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    netlist_sha256: Digest | None = None
    native_summary: str | None = None
    native_status: Literal["PASS", "FAIL"] | None = None
    observed: NetlistContract | None = None
    authored: NetlistContract | None = None
    differences: tuple[ContractDifference, ...] = ()
    return_net_groups: tuple[ReturnNetGroup, ...] = ()
    similar_connector_pin_groups: tuple[SimilarConnectorPinGroup, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()
    next_actions: tuple[NonEmptyText, ...] = ()
    commands: CommandEvidenceInventory = Field(default_factory=dict)
    receipt_dir: str | None = None

    @model_validator(mode="after")
    def freeze_evidence_mappings(self) -> Self:
        object.__setattr__(self, "source_hashes", freeze_path_digest_inventory(self.source_hashes))
        object.__setattr__(self, "commands", freeze_command_evidence_inventory(self.commands))
        return self
