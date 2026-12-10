"""Shared authored-span qualification for source-bound PCB via measurements."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class PcbThermalViaLayerRequirementShape(Protocol):
    """Fields needed to evaluate one authored thermal-via layer span."""

    start_layer: str
    end_layer: str
    minimum_diameter_um: int | None
    minimum_drill_um: int | None
    minimum_via_copper_edge_margin_um: int | None


class PcbThermalViaMeasurementShape(Protocol):
    """Fields needed from one source-bound native via measurement."""

    start_layer: str
    end_layer: str
    multiplicity: int
    diameter_nm: int
    drill_nm: int
    within_authored_radius: bool
    connected_to_pad_component: bool
    center_inside_pad_copper: bool | None
    copper_fully_contained_in_pad_copper: bool | None
    via_copper_edge_clearance_nm: int | None


@dataclass(frozen=True, slots=True)
class PcbThermalViaLayerSpanAssessment:
    """Derived counts for one exact authored span and captured coverage entry."""

    requirement_id: str
    pad: str
    span: PcbThermalViaLayerRequirementShape
    qualifying_via_count: int
    center_inside_pad_copper_count: int
    fully_contained_via_count: int
    edge_margin_via_count: int
    has_unmeasured_center_position: bool
    has_unmeasured_full_containment: bool
    has_unmeasured_edge_clearance: bool


def thermal_via_meets_size_limits(
    diameter_nm: int,
    drill_nm: int,
    requirement: PcbThermalViaLayerRequirementShape,
) -> bool:
    """Compare native via dimensions with optional project-authored micrometer minima."""
    return (
        requirement.minimum_diameter_um is None
        or diameter_nm >= requirement.minimum_diameter_um * 1_000
    ) and (requirement.minimum_drill_um is None or drill_nm >= requirement.minimum_drill_um * 1_000)


def assess_pcb_thermal_via_layer_span(
    *,
    requirement_id: str,
    pad: str,
    measurements: tuple[PcbThermalViaMeasurementShape, ...],
    span: PcbThermalViaLayerRequirementShape,
) -> PcbThermalViaLayerSpanAssessment:
    """Resolve one authored span against the exact native measurements in its entry."""
    span_measurements = tuple(
        item
        for item in measurements
        if {item.start_layer.casefold(), item.end_layer.casefold()}
        == {span.start_layer.casefold(), span.end_layer.casefold()}
    )
    connected_in_radius = tuple(
        item
        for item in span_measurements
        if item.connected_to_pad_component and item.within_authored_radius
    )
    qualifying = tuple(
        item
        for item in connected_in_radius
        if thermal_via_meets_size_limits(item.diameter_nm, item.drill_nm, span)
    )
    margin_nm = (
        None
        if span.minimum_via_copper_edge_margin_um is None
        else span.minimum_via_copper_edge_margin_um * 1_000
    )

    return PcbThermalViaLayerSpanAssessment(
        requirement_id=requirement_id,
        pad=pad,
        span=span,
        qualifying_via_count=sum(item.multiplicity for item in qualifying),
        center_inside_pad_copper_count=sum(
            item.multiplicity for item in qualifying if item.center_inside_pad_copper is True
        ),
        fully_contained_via_count=sum(
            item.multiplicity
            for item in qualifying
            if item.copper_fully_contained_in_pad_copper is True
        ),
        edge_margin_via_count=sum(
            item.multiplicity
            for item in qualifying
            if (
                margin_nm is not None
                and item.copper_fully_contained_in_pad_copper is True
                and item.via_copper_edge_clearance_nm is not None
                and item.via_copper_edge_clearance_nm >= margin_nm
            )
        ),
        has_unmeasured_center_position=any(
            item.center_inside_pad_copper is None for item in connected_in_radius
        ),
        has_unmeasured_full_containment=any(
            item.copper_fully_contained_in_pad_copper is None for item in connected_in_radius
        ),
        has_unmeasured_edge_clearance=any(
            item.copper_fully_contained_in_pad_copper is True
            and item.via_copper_edge_clearance_nm is None
            for item in connected_in_radius
        ),
    )
