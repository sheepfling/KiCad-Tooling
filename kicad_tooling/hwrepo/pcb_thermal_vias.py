"""Deterministic coverage for explicitly mapped PCB thermal-pad via screens."""

from __future__ import annotations

import hashlib

from .contracts import model_json_bytes
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_thermal_via_checks import assess_pcb_thermal_via_layer_span
from .pcb_thermal_via_models import (
    PcbThermalViaCoverageEntry,
    PcbThermalViaMap,
    PcbThermalViaMeasurement,
    PcbThermalViaPadCopperObservation,
    PcbThermalViaRequirement,
    thermal_via_pad_copper_request_set,
)


def _layer_span(start_layer: str, end_layer: str) -> frozenset[str]:
    return frozenset((start_layer.casefold(), end_layer.casefold()))


def _entry(
    requirement: PcbThermalViaRequirement,
    snapshot: PcbConnectivitySnapshot,
    pad_copper_observation: PcbThermalViaPadCopperObservation | None,
    pad_copper_request_matches: bool,
) -> PcbThermalViaCoverageEntry:
    issues: list[str] = []
    pad = next(
        (item for item in snapshot.pads if item.pad.casefold() == requirement.pad.casefold()),
        None,
    )
    if pad is None:
        return PcbThermalViaCoverageEntry(
            id=requirement.id,
            status="INCOMPLETE",
            basis=requirement.basis,
            pad=requirement.pad,
            expected_footprint=requirement.footprint,
            observed_footprint=None,
            expected_net=requirement.net,
            observed_net=None,
            fitted=False,
            maximum_center_distance_um=requirement.maximum_center_distance_um,
            required_layer_spans=requirement.required_layer_spans,
            measurements=(),
            issues=(
                f"Mapped thermal pad {requirement.pad} is absent from the native PCB inventory",
            ),
        )

    if pad.footprint.casefold() != requirement.footprint.casefold():
        issues.append(
            f"{requirement.pad} footprint {pad.footprint!r} does not match mapped footprint "
            f"{requirement.footprint!r}"
        )
    if pad.net is None or pad.net.casefold() != requirement.net.casefold():
        issues.append(f"{requirement.pad} is not assigned to mapped net {requirement.net!r}")
    if pad.dnp:
        issues.append(f"{requirement.pad} belongs to a DNP footprint")
    if not pad.positions_nm:
        issues.append(f"{requirement.pad} has no native pad-center geometry")
    if pad_copper_observation is not None and (
        pad_copper_observation.pad.casefold() != requirement.pad.casefold()
        or pad_copper_observation.requirement_id.casefold() != requirement.id.casefold()
    ):
        issues.append("native pad-copper observation does not match the authored requirement")
    if pad_copper_observation is not None and pad_copper_observation.status != "MEASURED":
        issues.append(f"native pad-copper observation is {pad_copper_observation.status}")
    if (
        pad_copper_observation is not None
        and pad_copper_observation.observed_pad_net != requirement.net
    ):
        issues.append("native pad-copper observation net differs from the authored net")

    copper_layers = {item.casefold() for item in snapshot.copper_layers}
    for span in requirement.required_layer_spans:
        if (
            span.start_layer.casefold() not in copper_layers
            or span.end_layer.casefold() not in copper_layers
        ):
            issues.append(
                f"Required via span {span.start_layer} to {span.end_layer} is absent from the "
                "native copper stack"
            )

    max_radius_nm = requirement.maximum_center_distance_um * 1000
    max_radius_squared_nm2 = max_radius_nm * max_radius_nm
    connected_ids = set(pad.connected_vias)
    pad_copper_vias = (
        {item.via_id: item for item in pad_copper_observation.via_observations}
        if pad_copper_observation is not None and pad_copper_observation.status == "MEASURED"
        else {}
    )
    measurements: list[PcbThermalViaMeasurement] = []
    for via in snapshot.vias:
        if via.net is None or via.net.casefold() != requirement.net.casefold():
            continue
        if pad.positions_nm:
            distance_squared_nm2 = min(
                (via.x_nm - x_nm) ** 2 + (via.y_nm - y_nm) ** 2 for x_nm, y_nm in pad.positions_nm
            )
        else:
            continue
        within_radius = distance_squared_nm2 <= max_radius_squared_nm2
        connected = via.id in connected_ids
        if not within_radius and not connected:
            continue
        measurement = PcbThermalViaMeasurement(
            via_id=via.id,
            net=via.net,
            start_layer=via.start_layer,
            end_layer=via.end_layer,
            multiplicity=via.multiplicity,
            diameter_nm=via.diameter_nm,
            drill_nm=via.drill_nm,
            center_distance_squared_nm2=distance_squared_nm2,
            within_authored_radius=within_radius,
            connected_to_pad_component=connected,
            center_inside_pad_copper=(
                pad_copper_vias[via.id].center_inside_pad_copper
                if via.id in pad_copper_vias
                else None
            ),
            copper_fully_contained_in_pad_copper=(
                pad_copper_vias[via.id].copper_fully_contained_in_pad_copper
                if via.id in pad_copper_vias
                else None
            ),
            via_copper_edge_clearance_nm=(
                pad_copper_vias[via.id].via_copper_edge_clearance_nm
                if via.id in pad_copper_vias
                else None
            ),
        )
        measurements.append(measurement)

    captured_measurements = tuple(measurements)
    for span in requirement.required_layer_spans:
        assessment = assess_pcb_thermal_via_layer_span(
            requirement_id=requirement.id,
            pad=requirement.pad,
            measurements=captured_measurements,
            span=span,
        )
        observed = assessment.qualifying_via_count
        if observed < span.minimum_vias:
            size_limits: list[str] = []
            if span.minimum_diameter_um is not None:
                size_limits.append(f"diameter >= {span.minimum_diameter_um} um")
            if span.minimum_drill_um is not None:
                size_limits.append(f"drill >= {span.minimum_drill_um} um")
            size_detail = (
                f" meeting authored via size ({', '.join(size_limits)})" if size_limits else ""
            )
            issues.append(
                f"{requirement.pad} has {observed} native-connected vias within "
                f"{requirement.maximum_center_distance_um} um{size_detail} for span "
                f"{span.start_layer} to {span.end_layer}; {span.minimum_vias} required"
            )
        if (
            span.minimum_vias_inside_pad_copper is not None
            or span.minimum_vias_fully_contained_in_pad_copper is not None
        ):
            if not pad_copper_request_matches:
                issues.append(
                    f"{requirement.pad} has no source-matched native pad-copper via observations"
                )
            requested_spans = {
                _layer_span(item.start_layer, item.end_layer)
                for item in requirement.required_layer_spans
                if (
                    item.minimum_vias_inside_pad_copper is not None
                    or item.minimum_vias_fully_contained_in_pad_copper is not None
                )
            }
            expected_via_ids = {
                item.via_id
                for item in captured_measurements
                if _layer_span(item.start_layer, item.end_layer) in requested_spans
                and (item.connected_to_pad_component or item.within_authored_radius)
            }
            observed_via_ids = set(pad_copper_vias)
            if pad_copper_observation is not None and observed_via_ids != expected_via_ids:
                issues.append(
                    f"{requirement.pad} native pad-copper via inventory differs from the mapped candidates"
                )
        if span.minimum_vias_inside_pad_copper is not None:
            inside_count = assessment.center_inside_pad_copper_count
            if inside_count < span.minimum_vias_inside_pad_copper:
                issues.append(
                    f"{requirement.pad} has {inside_count} native-connected vias within "
                    f"{requirement.maximum_center_distance_um} um whose centers lie inside "
                    f"mapped pad copper for span {span.start_layer} to {span.end_layer}; "
                    f"{span.minimum_vias_inside_pad_copper} required"
                )
        if span.minimum_vias_fully_contained_in_pad_copper is not None:
            contained_count = assessment.fully_contained_via_count
            if contained_count < span.minimum_vias_fully_contained_in_pad_copper:
                issues.append(
                    f"{requirement.pad} has {contained_count} native-connected vias within "
                    f"{requirement.maximum_center_distance_um} um whose full copper diameter "
                    f"fits inside mapped pad copper for span {span.start_layer} to "
                    f"{span.end_layer}; "
                    f"{span.minimum_vias_fully_contained_in_pad_copper} required"
                )
        if span.minimum_via_copper_edge_margin_um is not None:
            margin_count = assessment.edge_margin_via_count
            minimum_contained = span.minimum_vias_fully_contained_in_pad_copper
            if minimum_contained is None:
                issues.append("A via-copper edge margin is missing its containment count")
            elif margin_count < minimum_contained:
                issues.append(
                    f"{requirement.pad} has {margin_count} native-connected vias within "
                    f"{requirement.maximum_center_distance_um} um whose full copper fits "
                    f"inside mapped pad copper with at least "
                    f"{span.minimum_via_copper_edge_margin_um} um of edge margin for span "
                    f"{span.start_layer} to {span.end_layer}; {minimum_contained} required"
                )

    return PcbThermalViaCoverageEntry(
        id=requirement.id,
        status="INCOMPLETE" if issues else "COMPLETE",
        basis=requirement.basis,
        pad=requirement.pad,
        expected_footprint=requirement.footprint,
        observed_footprint=pad.footprint,
        expected_net=requirement.net,
        observed_net=pad.net,
        fitted=not pad.dnp,
        maximum_center_distance_um=requirement.maximum_center_distance_um,
        required_layer_spans=requirement.required_layer_spans,
        measurements=tuple(sorted(captured_measurements, key=lambda item: item.via_id)),
        issues=tuple(issues),
    )


def pcb_thermal_via_entries(
    requirements: PcbThermalViaMap,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[PcbThermalViaCoverageEntry, ...]:
    """Count only native-connected vias on exact authored layer spans and within radius."""
    request_set = thermal_via_pad_copper_request_set(requirements)
    expected_request_sha256 = (
        None if request_set is None else hashlib.sha256(model_json_bytes(request_set)).hexdigest()
    )
    margin_requested = any(
        span.minimum_via_copper_edge_margin_um is not None
        for item in requirements.requirements
        for span in item.required_layer_spans
    )
    full_containment_requested = any(
        span.minimum_vias_fully_contained_in_pad_copper is not None
        for item in requirements.requirements
        for span in item.required_layer_spans
    )
    required_snapshot_schema = 18 if margin_requested else 17 if full_containment_requested else 16
    request_matches = request_set is None or (
        int(snapshot.schema_version) >= required_snapshot_schema
        and "thermal_via_pad_copper_observations" in snapshot.model_fields_set
        and "thermal_via_pad_copper_requests_sha256" in snapshot.model_fields_set
        and snapshot.thermal_via_pad_copper_requests_sha256 == expected_request_sha256
    )
    observations = {
        item.requirement_id.casefold(): item
        for item in snapshot.thermal_via_pad_copper_observations
    }
    return tuple(
        _entry(
            item,
            snapshot,
            observations.get(item.id.casefold()) if request_set is not None else None,
            request_matches,
        )
        for item in requirements.requirements
    )
