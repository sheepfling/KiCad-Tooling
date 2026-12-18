"""Check authored thermal-pad via requirements against one native PCB snapshot."""

from __future__ import annotations

from collections.abc import Mapping
from math import isqrt
from typing import Literal

from .design_lint_pcb_coverage_common import PcbGeometrySourceEvidence, map_sha256
from .model_primitives import Digest
from .netlist_contract_models import NetlistContract
from .pcb_connectivity_observations import PcbViaObservation
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_filled_island_area import filled_island_area_twice_nm2
from .pcb_pad_net_comparison import schematic_pad_net_assignments
from .pcb_thermal_via_aspect import thermal_via_aspect_satisfied
from .pcb_thermal_via_dimensions import DimensionFailure, thermal_via_dimension_failure
from .pcb_thermal_via_linkage import thermal_via_group_sizes
from .pcb_thermal_via_models import (
    PcbThermalViaMap,
    PcbThermalViaRequirement,
)
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageEntry,
    PcbThermalViaCoverageReport,
    PcbThermalViaObservation,
    ThermalPlaneContour,
)
from .pcb_thermal_via_shared_plane import common_thermal_plane_layers, shared_plane_peers
from .pcb_thermal_via_spread import (
    nearest_via_center_distance_squared,
    occupied_via_quadrants,
    via_center_centroid_offset_squared,
    via_center_hull_area_twice_nm2,
    via_centers_within_radius,
)
from .pcb_via_center_spacing import via_center_spacing_satisfied


def _layer_key(layer: str) -> str:
    return layer.casefold()


def _observation(
    requirement: PcbThermalViaRequirement,
    via: PcbViaObservation,
    pad_position: tuple[int, int],
    *,
    stack_matches: bool,
    layer_widths_available: bool,
) -> PcbThermalViaObservation:
    dx = via.x_nm - pad_position[0]
    dy = via.y_nm - pad_position[1]
    distance_squared = dx * dx + dy * dy
    distance_nm = isqrt(distance_squared)
    radius_nm = requirement.radius_um * 1000
    dimension_failure = thermal_via_dimension_failure(
        min((item.diameter_nm for item in via.layer_widths), default=via.diameter_nm)
        if requirement.require_layer_specific_via_dimensions
        else via.diameter_nm,
        via.drill_nm,
        minimum_diameter_um=requirement.minimum_via_diameter_um,
        minimum_drill_um=requirement.minimum_via_drill_um,
        maximum_drill_um=requirement.maximum_via_drill_um,
        minimum_annular_ring_um=requirement.minimum_via_annular_ring_um,
    )
    disposition: (
        Literal[
            "COUNTED",
            "OUTSIDE_RADIUS",
            "INSIDE_MINIMUM_RADIUS",
            "WRONG_NET",
            "NOT_THROUGH",
            "WRONG_LAYER_SPAN",
            "VIA_ASPECT_RATIO_EXCEEDED",
            "VIA_LAYER_WIDTHS_UNAVAILABLE",
        ]
        | DimensionFailure
    )
    if via.net != requirement.net:
        disposition = "WRONG_NET"
    elif via.kind != "through":
        disposition = "NOT_THROUGH"
    elif not stack_matches or {
        _layer_key(via.start_layer),
        _layer_key(via.end_layer),
    } != {
        _layer_key(requirement.copper_stack[0]),
        _layer_key(requirement.copper_stack[-1]),
    }:
        disposition = "WRONG_LAYER_SPAN"
    elif distance_squared > radius_nm * radius_nm:
        disposition = "OUTSIDE_RADIUS"
    elif (
        requirement.minimum_radius_um is not None
        and distance_squared < (requirement.minimum_radius_um * 1000) ** 2
    ):
        disposition = "INSIDE_MINIMUM_RADIUS"
    elif requirement.require_layer_specific_via_dimensions and not layer_widths_available:
        disposition = "VIA_LAYER_WIDTHS_UNAVAILABLE"
    elif dimension_failure is not None:
        disposition = dimension_failure
    elif requirement.via_aspect_limit is not None and not thermal_via_aspect_satisfied(
        via.drill_nm,
        requirement.via_aspect_limit.drill_depth_um,
        requirement.via_aspect_limit.maximum_ratio_milli,
    ):
        disposition = "VIA_ASPECT_RATIO_EXCEEDED"
    else:
        disposition = "COUNTED"
    return PcbThermalViaObservation(
        id=via.id,
        position_nm=(via.x_nm, via.y_nm),
        net=via.net,
        kind=via.kind,
        start_layer=via.start_layer,
        end_layer=via.end_layer,
        distance_nm=distance_nm,
        diameter_nm=via.diameter_nm,
        drill_nm=via.drill_nm,
        layer_widths=via.layer_widths if requirement.require_layer_specific_via_dimensions else (),
        multiplicity=via.multiplicity,
        counted=disposition == "COUNTED",
        disposition=disposition,
    )


def evaluate_pcb_thermal_via_requirement(
    requirement: PcbThermalViaRequirement,
    snapshot: PcbConnectivitySnapshot,
    schematic_nets: Mapping[tuple[str, str], str | None],
) -> PcbThermalViaCoverageEntry:
    """Evaluate one explicit thermal-pad requirement against native snapshot facts."""
    pads = tuple(
        item for item in snapshot.pads if item.pad.casefold() == requirement.pad.casefold()
    )
    issues: list[str] = []
    pad = pads[0] if len(pads) == 1 else None
    if not pads:
        issues.append(f"Required PCB pad {requirement.pad} is absent from the native snapshot.")
    elif len(pads) > 1:
        issues.append(f"Required PCB pad {requirement.pad} is ambiguous in the native snapshot.")

    observed_footprint = None if pad is None else pad.footprint
    observed_net = None if pad is None else pad.net
    reference, _separator, pin_number = requirement.pad.rpartition(".")
    schematic_net = schematic_nets.get((reference.casefold(), pin_number))
    dnp = None if pad is None else pad.dnp
    pad_position = None
    if pad is not None:
        if observed_footprint != requirement.footprint:
            issues.append(
                f"{requirement.pad} footprint is {observed_footprint}; "
                f"expected exact {requirement.footprint}."
            )
        if observed_net != requirement.net:
            issues.append(
                f"{requirement.pad} net is {observed_net}; expected exact {requirement.net}."
            )
        if pad.dnp:
            issues.append(f"{requirement.reference} is marked DNP on the native PCB.")
        if len(pad.positions_nm) != 1 or pad.physical_count != 1:
            issues.append(
                f"{requirement.pad} has {len(pad.positions_nm)} native pad centers and "
                f"physical count {pad.physical_count}; exactly one physical pad is required."
            )
        else:
            pad_position = pad.positions_nm[0]
    if schematic_net is None:
        issues.append(f"Required schematic pad {requirement.pad} has no assigned net.")
    elif schematic_net != requirement.net:
        issues.append(
            f"Schematic net for {requirement.pad} is {schematic_net}; "
            f"expected exact {requirement.net}."
        )

    observed_stack = snapshot.copper_layers
    stack_matches = tuple(map(_layer_key, observed_stack)) == tuple(
        map(_layer_key, requirement.copper_stack)
    )
    if not stack_matches:
        issues.append(
            f"Native copper stack {observed_stack!r} does not match the authored stack "
            f"{requirement.copper_stack!r}."
        )

    observations: tuple[PcbThermalViaObservation, ...] = ()
    if pad is not None and pad_position is not None:
        via_by_id = {item.id: item for item in snapshot.vias}
        observations = tuple(
            sorted(
                (
                    _observation(
                        requirement,
                        via_by_id[via_id],
                        pad_position,
                        stack_matches=stack_matches,
                        layer_widths_available=(
                            int(snapshot.schema_version) >= 18
                            and tuple(item.layer for item in via_by_id[via_id].layer_widths)
                            == requirement.copper_stack
                        ),
                    )
                    for via_id in pad.connected_vias
                ),
                key=lambda item: (item.id, item.position_nm),
            )
        )
    connected_via_count = len({item.position_nm for item in observations if item.counted})
    if connected_via_count < requirement.minimum_connected_through_vias:
        issues.append(
            f"{requirement.pad} has {connected_via_count} connected through-vias within "
            f"{requirement.radius_um} um; at least "
            f"{requirement.minimum_connected_through_vias} are required."
        )
    if requirement.minimum_via_spacing_um is not None and not via_center_spacing_satisfied(
        tuple(item.position_nm for item in observations if item.counted),
        requirement.minimum_via_spacing_um,
    ):
        issues.append(
            f"{requirement.pad} connected via centers violate the authored "
            f"{requirement.minimum_via_spacing_um} um spacing limit."
        )
    zones = {(zone.uuid.casefold(), zone.layer.casefold()): zone for zone in snapshot.zones}
    direct_plane_islands = ()
    if requirement.required_direct_plane_layers is not None:
        if not snapshot.zones_refilled:
            issues.append("Direct thermal-plane coverage requires refilled native copper zones.")
        if pad is not None and snapshot.zones_refilled:
            direct_plane_islands = tuple(
                island
                for island in pad.connected_islands
                if (zone := zones.get((island.uuid.casefold(), island.layer.casefold())))
                is not None
                and zone.net == requirement.net
            )
        observed_layers = {item.layer.casefold() for item in direct_plane_islands}
        for layer in requirement.required_direct_plane_layers:
            if layer.casefold() not in observed_layers:
                issues.append(
                    f"{requirement.pad} does not directly touch filled {requirement.net} "
                    f"copper on required layer {layer}."
                )
    plane_areas: dict[str, int] = {}
    plane_contours: list[ThermalPlaneContour] = []
    if requirement.minimum_direct_plane_area_um2 is not None:
        for layer in requirement.required_direct_plane_layers or ():
            areas: list[int] = []
            for island in direct_plane_islands:
                if island.layer.casefold() != layer.casefold():
                    continue
                zone = zones.get((island.uuid.casefold(), island.layer.casefold()))
                if zone is None:
                    continue
                for contour in zone.filled_islands:
                    if contour.island_index == island.island_index:
                        plane_contours.append(ThermalPlaneContour(identity=island, contour=contour))
                        area = filled_island_area_twice_nm2(contour)
                        if area is not None:
                            areas.append(area)
            # Each qualifying island touches the pad. Use the largest single island.
            area = max(areas, default=0)
            plane_areas[layer.casefold()] = area
            if area < 2 * requirement.minimum_direct_plane_area_um2 * 1_000_000:
                issues.append(
                    f"{requirement.pad} has insufficient direct filled island area on {layer}."
                )
    plane_peers = ()
    if requirement.shared_plane_pads is not None:
        peer_islands = direct_plane_islands
        if requirement.minimum_direct_plane_area_um2 is not None:
            minimum_area = 2 * requirement.minimum_direct_plane_area_um2 * 1_000_000
            qualifying = {
                (
                    item.identity.uuid.casefold(),
                    item.identity.layer.casefold(),
                    item.identity.island_index,
                )
                for item in plane_contours
                if (filled_island_area_twice_nm2(item.contour) or 0) >= minimum_area
            }
            peer_islands = tuple(
                island
                for island in direct_plane_islands
                if (island.uuid.casefold(), island.layer.casefold(), island.island_index)
                in qualifying
            )
        plane_peers = shared_plane_peers(
            requirement.shared_plane_pads,
            peer_islands,
            snapshot,
            schematic_nets,
            requirement.net,
        )
        required_layers = {
            layer.casefold() for layer in requirement.required_direct_plane_layers or ()
        }
        for peer in plane_peers:
            if not required_layers <= {layer.casefold() for layer in peer.shared_layers}:
                issues.append(
                    f"{requirement.pad} and {peer.pad} do not share the required filled islands."
                )
        if (
            requirement.require_common_plane_island
            and not required_layers <= common_thermal_plane_layers(plane_peers)
        ):
            issues.append(
                f"{requirement.pad} and all mapped peers must share one filled island on each required layer."
            )
    spread_area = None
    if requirement.minimum_via_spread_um2 is not None:
        spread_area = via_center_hull_area_twice_nm2(
            tuple(item.position_nm for item in observations if item.counted)
        )
        if spread_area < 2 * requirement.minimum_via_spread_um2 * 1_000_000:
            issues.append(
                f"{requirement.pad} counted via centers do not meet the authored "
                f"{requirement.minimum_via_spread_um2} um² spread area limit."
            )
    group_sizes = None
    if requirement.maximum_via_link_um is not None:
        group_sizes = thermal_via_group_sizes(
            tuple(item.position_nm for item in observations if item.counted),
            requirement.maximum_via_link_um,
        )
        if len(group_sizes) != 1:
            issues.append(
                f"{requirement.pad} counted vias do not form one spatial group at the authored "
                f"{requirement.maximum_via_link_um} um link distance."
            )
    inner_count = None
    if requirement.inner_via_radius_um is not None and requirement.minimum_inner_vias is not None:
        inner_count = (
            len(
                via_centers_within_radius(
                    tuple(item.position_nm for item in observations if item.counted),
                    pad_position,
                    requirement.inner_via_radius_um,
                )
            )
            if pad_position is not None
            else 0
        )
        if inner_count < requirement.minimum_inner_vias:
            issues.append(
                f"{requirement.pad} has {inner_count} counted vias within the authored "
                f"{requirement.inner_via_radius_um} um inner radius; "
                f"{requirement.minimum_inner_vias} are required."
            )
    nearest_distance = None
    if requirement.maximum_nearest_via_distance_um is not None:
        if pad_position is not None:
            nearest_distance = nearest_via_center_distance_squared(
                tuple(item.position_nm for item in observations if item.counted), pad_position
            )
        if (
            nearest_distance is None
            or nearest_distance > (requirement.maximum_nearest_via_distance_um * 1000) ** 2
        ):
            issues.append(
                f"{requirement.pad} has no counted via within the authored "
                f"{requirement.maximum_nearest_via_distance_um} um center distance."
            )
    centroid_offset = None
    if requirement.maximum_via_centroid_offset_um is not None:
        if pad_position is not None:
            centroid_offset = via_center_centroid_offset_squared(
                tuple(item.position_nm for item in observations if item.counted), pad_position
            )
        if (
            centroid_offset is None
            or centroid_offset[0]
            > centroid_offset[1] * (requirement.maximum_via_centroid_offset_um * 1000) ** 2
        ):
            issues.append(
                f"{requirement.pad} counted via centers do not meet the authored "
                f"{requirement.maximum_via_centroid_offset_um} um centroid offset limit."
            )
    quadrants = ()
    if requirement.minimum_occupied_quadrants is not None:
        if pad_position is not None:
            quadrants = occupied_via_quadrants(
                tuple(
                    (item.position_nm[0], item.position_nm[1])
                    for item in observations
                    if item.counted
                ),
                pad_position,
            )
        if len(quadrants) < requirement.minimum_occupied_quadrants:
            issues.append(
                f"{requirement.pad} counted via centers occupy too few authored quadrants."
            )
    return PcbThermalViaCoverageEntry(
        id=requirement.id,
        status="COMPLETE" if not issues else "INCOMPLETE",
        reference=requirement.reference,
        expected_footprint=requirement.footprint,
        observed_footprint=observed_footprint,
        pad=requirement.pad,
        expected_net=requirement.net,
        schematic_net=schematic_net,
        observed_net=observed_net,
        dnp=dnp,
        pad_position_nm=pad_position,
        copper_stack_matches=stack_matches,
        required_copper_stack=requirement.copper_stack,
        observed_copper_stack=observed_stack,
        minimum_connected_through_vias=requirement.minimum_connected_through_vias,
        radius_um=requirement.radius_um,
        minimum_radius_um=requirement.minimum_radius_um,
        minimum_via_spacing_um=requirement.minimum_via_spacing_um,
        minimum_via_diameter_um=requirement.minimum_via_diameter_um,
        minimum_via_drill_um=requirement.minimum_via_drill_um,
        maximum_via_drill_um=requirement.maximum_via_drill_um,
        via_aspect_limit=requirement.via_aspect_limit,
        minimum_via_annular_ring_um=requirement.minimum_via_annular_ring_um,
        require_layer_specific_via_dimensions=requirement.require_layer_specific_via_dimensions,
        minimum_via_spread_um2=requirement.minimum_via_spread_um2,
        minimum_occupied_quadrants=requirement.minimum_occupied_quadrants,
        occupied_quadrants=quadrants,
        via_spread_area_twice_nm2=spread_area,
        maximum_via_link_um=requirement.maximum_via_link_um,
        via_group_sizes=group_sizes,
        inner_via_radius_um=requirement.inner_via_radius_um,
        minimum_inner_vias=requirement.minimum_inner_vias,
        inner_via_count=inner_count,
        maximum_nearest_via_distance_um=requirement.maximum_nearest_via_distance_um,
        nearest_via_distance_squared_nm2=nearest_distance,
        maximum_via_centroid_offset_um=requirement.maximum_via_centroid_offset_um,
        via_centroid_offset_squared=centroid_offset,
        required_direct_plane_layers=requirement.required_direct_plane_layers,
        direct_plane_islands=direct_plane_islands,
        minimum_direct_plane_area_um2=requirement.minimum_direct_plane_area_um2,
        direct_plane_areas_twice_nm2=plane_areas,
        direct_plane_contours=tuple(plane_contours),
        plane_zones_refilled=snapshot.zones_refilled
        if requirement.required_direct_plane_layers is not None
        else None,
        shared_plane_pads=requirement.shared_plane_pads,
        require_common_plane_island=requirement.require_common_plane_island,
        plane_peers=plane_peers,
        connected_via_count=connected_via_count,
        vias=observations,
        issues=tuple(issues),
    )


def pcb_thermal_via_coverage(
    requirements: PcbThermalViaMap | None,
    *,
    evidence: PcbGeometrySourceEvidence | None,
    netlist_sha256: Digest | None,
    netlist: NetlistContract | None,
    mode: Literal["review", "block", "off"] | None,
    issue: str | None = None,
) -> PcbThermalViaCoverageReport:
    """Compare exact connected through-vias with a project-authored pad requirement."""
    if requirements is None:
        return PcbThermalViaCoverageReport()
    requirements_sha256 = map_sha256(requirements)
    if mode == "off":
        return PcbThermalViaCoverageReport(
            status="DISABLED",
            mode="off",
            map_sha256=requirements_sha256,
        )
    if evidence is None or netlist_sha256 is None or netlist is None:
        return PcbThermalViaCoverageReport(
            status="BLOCKED",
            mode=mode,
            map_sha256=requirements_sha256,
            issue=issue or "Source-bound native PCB geometry or netlist evidence is unavailable.",
        )
    if evidence.board_sha256 != evidence.snapshot.board_sha256:
        raise ValueError("Thermal-via board hash must match its native PCB snapshot")
    entries = tuple(
        evaluate_pcb_thermal_via_requirement(
            requirement,
            evidence.snapshot,
            schematic_pad_net_assignments(netlist),
        )
        for requirement in sorted(requirements.requirements, key=lambda item: item.id.casefold())
    )
    return PcbThermalViaCoverageReport(
        status="COMPLETE" if all(item.status == "COMPLETE" for item in entries) else "INCOMPLETE",
        mode=mode,
        map_sha256=requirements_sha256,
        board_path=evidence.board_path,
        board_sha256=evidence.board_sha256,
        snapshot_path=evidence.snapshot_relative_path,
        snapshot_sha256=evidence.snapshot_sha256,
        probe_sha256=evidence.probe_sha256,
        kicad_version=evidence.snapshot.kicad_version,
        image=evidence.snapshot.image,
        netlist_sha256=netlist_sha256,
        entries=entries,
    )
