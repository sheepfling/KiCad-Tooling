"""Small synthetic maps and snapshots for thermal-pad via coverage tests."""

from __future__ import annotations

import hashlib
from typing import Literal, NotRequired, TypedDict

from kicad_tooling.hwrepo.contracts import model_json_bytes
from kicad_tooling.hwrepo.pcb_connectivity_observations import (
    PcbFootprintPlacementObservation,
    PcbPadConnectivityObservation,
    PcbViaObservation,
)
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_thermal_via_models import (
    PcbThermalViaLayerRequirement,
    PcbThermalViaMap,
    PcbThermalViaPadCopperObservation,
    PcbThermalViaPadCopperRequestSet,
    PcbThermalViaPadCopperViaObservation,
    PcbThermalViaRequirement,
)


class _ConnectivitySnapshotFields(TypedDict):
    board_sha256: str
    kicad_version: str
    image: str
    probe_sha256: str
    zones_refilled: bool
    pads: tuple[PcbPadConnectivityObservation, ...]
    net_ties: tuple[()]
    zones: tuple[()]
    vias: tuple[PcbViaObservation, ...]
    access_probe_observations: tuple[()]
    access_probe_requests_sha256: None
    tracks: tuple[()]
    copper_layers: tuple[str, ...]
    schema_version: Literal["7", "17", "18"]
    rule_areas: NotRequired[tuple[()]]
    footprints: NotRequired[tuple[PcbFootprintPlacementObservation, ...]]
    touch_pad_clearance_observations: NotRequired[tuple[()]]
    touch_pad_clearance_requests_sha256: NotRequired[None]
    thermal_via_pad_copper_observations: NotRequired[tuple[PcbThermalViaPadCopperObservation, ...]]
    thermal_via_pad_copper_requests_sha256: NotRequired[str]


def requirement(
    *,
    pad: str = "U1.1",
    footprint: str = "Synthetic:QFN",
    net: str = "GND",
    radius_um: int = 100,
    minimum: int = 1,
    span: tuple[str, str] = ("F.Cu", "In1.Cu"),
    minimum_diameter_um: int | None = None,
    minimum_drill_um: int | None = None,
    minimum_vias_inside_pad_copper: int | None = None,
    minimum_vias_fully_contained_in_pad_copper: int | None = None,
    minimum_via_copper_edge_margin_um: int | None = None,
) -> PcbThermalViaRequirement:
    return PcbThermalViaRequirement(
        id="u1-thermal-pad",
        basis="Synthetic exposed-pad via review requirement",
        pad=pad,
        footprint=footprint,
        net=net,
        maximum_center_distance_um=radius_um,
        required_layer_spans=(
            PcbThermalViaLayerRequirement(
                start_layer=span[0],
                end_layer=span[1],
                minimum_vias=minimum,
                minimum_diameter_um=minimum_diameter_um,
                minimum_drill_um=minimum_drill_um,
                minimum_vias_inside_pad_copper=minimum_vias_inside_pad_copper,
                minimum_vias_fully_contained_in_pad_copper=(
                    minimum_vias_fully_contained_in_pad_copper
                ),
                minimum_via_copper_edge_margin_um=minimum_via_copper_edge_margin_um,
            ),
        ),
    )


def mapping(item: PcbThermalViaRequirement | None = None) -> PcbThermalViaMap:
    return PcbThermalViaMap(
        basis="Synthetic source-authored thermal-pad via screen",
        requirements=(item or requirement(),),
    )


def snapshot(
    vias: tuple[tuple[int, int, str, str, bool], ...],
    *,
    pad_net: str | None = "GND",
    footprint: str = "Synthetic:QFN",
    dnp: bool = False,
    pad_present: bool = True,
    layers: tuple[str, ...] = ("F.Cu", "In1.Cu", "B.Cu"),
    diameter_nm: int = 600_000,
    drill_nm: int = 300_000,
    pad_copper_requests: PcbThermalViaPadCopperRequestSet | None = None,
    center_inside_by_via: tuple[bool, ...] = (),
    copper_contained_by_via: tuple[bool, ...] | None = None,
    copper_edge_clearances_by_via: tuple[int | None, ...] | None = None,
) -> PcbConnectivitySnapshot:
    observations: list[PcbViaObservation] = []
    connected: list[str] = []
    for index, (x_nm, y_nm, start, end, is_connected) in enumerate(vias):
        via_id = hashlib.sha256(f"thermal-screen-via-{index}".encode()).hexdigest()
        observations.append(
            PcbViaObservation(
                id=via_id,
                net="GND",
                x_nm=x_nm,
                y_nm=y_nm,
                start_layer=start,
                end_layer=end,
                diameter_nm=diameter_nm,
                drill_nm=drill_nm,
                kind="through",
                multiplicity=1,
            )
        )
        if is_connected:
            connected.append(via_id)
    pads = (
        (
            PcbPadConnectivityObservation(
                pad="U1.1",
                net=pad_net,
                footprint=footprint,
                dnp=dnp,
                connected_pads=("U1.1",),
                connected_zones=(),
                connected_islands=(),
                connected_vias=tuple(connected) if pad_net == "GND" else (),
                positions_nm=((0, 0),),
            ),
        )
        if pad_present
        else ()
    )
    copper_observations: list[PcbThermalViaPadCopperObservation] = []
    if pad_copper_requests is not None:
        if len(center_inside_by_via) != len(vias):
            raise ValueError("Synthetic pad-copper results must cover each supplied via")
        if copper_contained_by_via is None:
            copper_contained_by_via = center_inside_by_via
        if len(copper_contained_by_via) != len(vias):
            raise ValueError("Synthetic via-copper results must cover each supplied via")
        if copper_edge_clearances_by_via is not None and len(copper_edge_clearances_by_via) != len(
            vias
        ):
            raise ValueError("Synthetic via-copper edge clearances must cover each supplied via")
        for request in pad_copper_requests.requests:
            request_spans = {
                frozenset((span.start_layer.casefold(), span.end_layer.casefold()))
                for span in request.spans
            }
            radius_nm = request.maximum_center_distance_um * 1_000
            radius_squared_nm2 = radius_nm * radius_nm
            via_observations = tuple(
                PcbThermalViaPadCopperViaObservation(
                    via_id=observations[index].id,
                    shared_layers=("F.Cu",),
                    center_inside_pad_copper=center_inside_by_via[index],
                    copper_fully_contained_in_pad_copper=copper_contained_by_via[index],
                    via_copper_edge_clearance_nm=(
                        copper_edge_clearances_by_via[index]
                        if copper_edge_clearances_by_via is not None
                        else None
                    ),
                )
                for index, (x_nm, y_nm, start, end, connected_to_pad) in enumerate(vias)
                if pad_present
                and frozenset((start.casefold(), end.casefold())) in request_spans
                and (connected_to_pad or x_nm * x_nm + y_nm * y_nm <= radius_squared_nm2)
            )
            copper_observations.append(
                PcbThermalViaPadCopperObservation(
                    requirement_id=request.requirement_id,
                    pad=request.pad,
                    observed_pad_net=pad_net if pad_present else None,
                    via_observations=via_observations,
                    status="MEASURED" if pad_present else "PAD_MISSING",
                )
            )
    footprint_rows = (
        PcbFootprintPlacementObservation(
            reference="U1",
            footprint=footprint,
            dnp=dnp,
            value="Synthetic",
            position_nm=(0, 0),
            orientation_microdegrees=0,
            side="F.Cu",
        ),
    )
    snapshot_fields: _ConnectivitySnapshotFields = {
        "board_sha256": "a" * 64,
        "kicad_version": "10.0.5",
        "image": "ghcr.io/example/kicad:10.0.5@sha256:" + "b" * 64,
        "probe_sha256": "c" * 64,
        "zones_refilled": True,
        "pads": pads,
        "net_ties": (),
        "zones": (),
        "vias": tuple(observations),
        "access_probe_observations": (),
        "access_probe_requests_sha256": None,
        "tracks": (),
        "copper_layers": layers,
        "schema_version": "7",
    }
    if pad_copper_requests is not None:
        snapshot_fields["schema_version"] = (
            "18" if copper_edge_clearances_by_via is not None else "17"
        )
        snapshot_fields["rule_areas"] = ()
        snapshot_fields["footprints"] = footprint_rows
        snapshot_fields["touch_pad_clearance_observations"] = ()
        snapshot_fields["touch_pad_clearance_requests_sha256"] = None
        snapshot_fields["thermal_via_pad_copper_observations"] = tuple(copper_observations)
        snapshot_fields["thermal_via_pad_copper_requests_sha256"] = hashlib.sha256(
            model_json_bytes(pad_copper_requests)
        ).hexdigest()
    return PcbConnectivitySnapshot(
        **snapshot_fields,
    )
