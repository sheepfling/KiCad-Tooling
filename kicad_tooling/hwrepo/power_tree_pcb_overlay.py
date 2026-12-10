"""Project authored power-rail pins onto retained native PCB copper evidence."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from .pcb_connectivity_evidence import PcbConnectivityEvidence
from .pcb_connectivity_status import PcbConnectivityEvidenceStatus
from .pcb_copper_components import PcbCopperComponentsForPads, copper_components_for_pads
from .pcb_copper_view_models import PcbCopperComponent
from .power_connectivity_models import (
    PowerConnectivityRailRequirement,
    PowerPinEndpointRequirement,
)
from .power_tree_view_models import PowerTreeBoardEndpoint


@dataclass(frozen=True, slots=True)
class PowerTreePcbOverlay:
    """Named projection from one authored rail and retained PCB capture."""

    native_status: PcbConnectivityEvidenceStatus
    snapshot_sha256: str | None
    native_command_sha256: str | None
    probe_sha256: str | None
    board_sha256: str | None
    kicad_version: str | None
    image: str | None
    endpoints: tuple[PowerTreeBoardEndpoint, ...]
    copper_components: tuple[PcbCopperComponent, ...]
    undeclared_pads: tuple[str, ...]
    issues: tuple[str, ...]


def _board_endpoints(
    rail: PowerConnectivityRailRequirement,
    native: PcbConnectivityEvidence,
    copper_components: PcbCopperComponentsForPads | None,
) -> tuple[PowerTreeBoardEndpoint, ...]:
    snapshot = native.snapshot
    observed_pads = (
        {} if snapshot is None else {item.pad.casefold(): item for item in snapshot.pads}
    )
    rows: list[PowerTreeBoardEndpoint] = []

    def append_relationship(
        relationship_id: str,
        role: Literal["SOURCE_GROUP", "LOAD"],
        selection: Literal["all", "any"] | None,
        endpoints: tuple[PowerPinEndpointRequirement, ...],
    ) -> None:
        for endpoint in endpoints:
            for pin in endpoint.pins:
                pad = observed_pads.get(pin.casefold())
                if snapshot is None:
                    status = "UNREVIEWED"
                elif pad is None:
                    status = "MISSING"
                elif pad.net != rail.net:
                    status = "DIFFERENT_NET"
                elif pad.footprint != endpoint.footprint:
                    status = "DIFFERENT_FOOTPRINT"
                elif pad.dnp:
                    status = "DNP"
                else:
                    status = "MATCHED"
                rows.append(
                    PowerTreeBoardEndpoint(
                        relationship_id=relationship_id,
                        role=role,
                        selection=selection,
                        endpoint_id=endpoint.id,
                        reference=endpoint.reference,
                        pin=pin,
                        expected_net=rail.net,
                        expected_footprint=endpoint.footprint,
                        observed_net=None if pad is None else pad.net,
                        observed_footprint=None if pad is None else pad.footprint,
                        dnp=None if pad is None else pad.dnp,
                        positions_nm=() if pad is None else pad.positions_nm,
                        copper_component=(
                            None
                            if copper_components is None
                            else copper_components.component_id_by_casefolded_pad.get(
                                pin.casefold()
                            )
                        ),
                        status=status,
                    )
                )

    for group in rail.source_groups:
        append_relationship(group.id, "SOURCE_GROUP", group.selection, group.endpoints)
    for load in rail.loads:
        append_relationship(load.id, "LOAD", None, load.endpoints)
    return tuple(rows)


def build_power_tree_pcb_overlay(
    rail: PowerConnectivityRailRequirement,
    native: PcbConnectivityEvidence,
) -> PowerTreePcbOverlay:
    """Join exact authored pins to the validated snapshot without inferring nets."""
    snapshot = native.snapshot
    authored_pins = tuple(
        pin
        for relationship in (*rail.source_groups, *rail.loads)
        for endpoint in relationship.endpoints
        for pin in endpoint.pins
    )
    declared_pins = {pin.casefold() for pin in authored_pins}
    undeclared_pads = (
        ()
        if snapshot is None
        else tuple(
            sorted(
                (
                    pad.pad
                    for pad in snapshot.pads
                    if pad.net == rail.net and pad.pad.casefold() not in declared_pins
                ),
                key=str.casefold,
            )
        )
    )
    copper_components = (
        None
        if snapshot is None
        else copper_components_for_pads(
            snapshot,
            (
                *authored_pins,
                *(pad.pad for pad in snapshot.pads if pad.net == rail.net),
            ),
        )
    )
    return PowerTreePcbOverlay(
        native_status=native.native_status,
        snapshot_sha256=native.snapshot_sha256,
        native_command_sha256=native.native_command_sha256,
        probe_sha256=native.probe_sha256,
        board_sha256=None if snapshot is None else snapshot.board_sha256,
        kicad_version=None if snapshot is None else snapshot.kicad_version,
        image=None if snapshot is None else snapshot.image,
        endpoints=_board_endpoints(rail, native, copper_components),
        copper_components=(() if copper_components is None else copper_components.components),
        undeclared_pads=undeclared_pads,
        issues=native.issues,
    )
