"""Typed whole-design views over retained native netlist membership."""

from __future__ import annotations

from typing import Literal

from pydantic import Field, model_validator

from .model_primitives import Digest, Identifier, NetName, Reference, RepositoryPath, StrictModel
from .source_state_models import (
    SerializedPathDigestInventory,
    freeze_source_artifact_hash_indexes,
)


class ConnectivityAtlasComponent(StrictModel):
    """One exact component record from the selected native netlist."""

    reference: Identifier
    value: str
    symbol: str | None = None
    footprint: str | None = None
    part_id: Identifier | None = None
    dnp: bool = False


class ConnectivityAtlasPin(StrictModel):
    """One native connected or explicitly unconnected pin record."""

    pin: Reference
    reference: Identifier
    net: NetName | None = None
    unconnected_group: NetName | None = None
    state: Literal["CONNECTED", "UNCONNECTED"]
    function: str | None = None
    electrical_type: str | None = None


class ConnectivityAtlasReport(StrictModel):
    """Offline all-net inventory bound to one current native export."""

    schema_version: Literal["1"] = "1"
    lane: Literal["CONNECTIVITY_ATLAS"] = "CONNECTIVITY_ATLAS"
    build_authorized: Literal[False] = False
    electrical_approval: Literal[False] = False
    physical_continuity_assessed: Literal[False] = False
    project_id: Identifier
    project_source_status: Literal["CURRENT"] = "CURRENT"
    source_commit: str
    toolchain_id: Identifier
    kicad_version: str
    native_summary: RepositoryPath
    native_summary_sha256: Digest
    netlist_sha256: Digest
    netlist_command_sha256: Digest
    native_summary_status: Literal["PASS", "FAIL"]
    native_netlist_check_status: Literal["PASS", "FAIL", "NOT_RUN"]
    native_netlist_findings: int | None = None
    native_netlist_error: str | None = None
    source_hashes: SerializedPathDigestInventory = Field(default_factory=dict)
    components: tuple[ConnectivityAtlasComponent, ...]
    pins: tuple[ConnectivityAtlasPin, ...]
    issues: tuple[str, ...] = ()
    output_directory: str
    artifacts_sha256: SerializedPathDigestInventory = Field(default_factory=dict)

    @model_validator(mode="after")
    def freeze_hash_indexes(self) -> ConnectivityAtlasReport:
        return freeze_source_artifact_hash_indexes(self)
