"""Typed, source-bound PCB return-copper visualization receipts."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    Reference,
    RepositoryPath,
    StrictModel,
)
from .pcb_connectivity_status import PcbConnectivityEvidenceStatus
from .pcb_copper_view_models import (
    PcbCopperComponent as ReturnCopperComponent,
)
from .pcb_copper_view_models import (
    PcbCopperPad as ReturnCopperPad,
)
from .pcb_copper_view_models import (
    PcbCopperZoneIsland as ReturnCopperZoneIsland,
)
from .source_state_models import SerializedPathDigestInventory, freeze_path_digest_inventory

__all__ = (
    "PcbReturnPathViewReport",
    "ReturnCopperComponent",
    "ReturnCopperPad",
    "ReturnCopperZoneIsland",
    "ReturnPathBond",
    "ReturnPathEndpoint",
)


class ReturnPathEndpoint(StrictModel):
    """An authored PCB pad and its exact observed identity and component."""

    pad: Reference
    expected_net: NetName
    expected_footprint: NonEmptyText
    observed_net: NetName | None = None
    observed_footprint: NonEmptyText | None = None
    dnp: bool | None = None
    positions_nm: tuple[tuple[int, int], ...] = ()
    copper_component: Identifier | None = None
    status: Literal[
        "MATCHED",
        "MISSING",
        "DIFFERENT_NET",
        "DIFFERENT_FOOTPRINT",
        "DNP",
        "UNREVIEWED",
    ]


class ReturnPathBond(StrictModel):
    """One authored net-tie bridge and its retained native result."""

    reference: Identifier
    footprint: NonEmptyText
    pad_groups: tuple[tuple[Reference, ...], ...]
    status: Literal["PASS", "FAIL", "UNREVIEWED"]
    detail: NonEmptyText | None = None


class PcbReturnPathViewReport(StrictModel):
    """An offline view of one authored relationship and its native copper evidence."""

    schema_version: Literal["1"] = "1"
    lane: Literal["PCB_RETURN_PATH_VIEW"] = "PCB_RETURN_PATH_VIEW"
    build_authorized: Literal[False] = False
    manufactured_continuity_assessed: Literal[False] = False
    project_id: Identifier
    domain_id: Identifier
    basis: NonEmptyText
    topology: Literal["direct", "bonded"]
    status: Literal["PASS", "FAIL", "STALE", "UNREVIEWED", "UNKNOWN", "UNAVAILABLE"]
    connectivity_status: Literal["PASS", "FAIL", "UNREVIEWED"]
    source_status: Literal["CURRENT", "STALE", "UNKNOWN", "UNAVAILABLE"]
    native_status: PcbConnectivityEvidenceStatus
    source_receipt: RepositoryPath
    source_report_sha256: Digest
    requirements_sha256: Digest
    snapshot_sha256: Digest | None = None
    native_command_sha256: Digest | None = None
    board_sha256: Digest | None = None
    probe_sha256: Digest | None = None
    endpoints: tuple[ReturnPathEndpoint, ...]
    bonds: tuple[ReturnPathBond, ...]
    components: tuple[ReturnCopperComponent, ...]
    issues: tuple[NonEmptyText, ...] = ()
    output_directory: NonEmptyText
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_artifact_inventory(self) -> Self:
        object.__setattr__(
            self, "artifacts_sha256", freeze_path_digest_inventory(self.artifacts_sha256)
        )
        return self
