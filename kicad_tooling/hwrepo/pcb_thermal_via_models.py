"""Project-authored thermal-pad via requirements and compatibility exports."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Identifier,
    NetName,
    NonEmptyText,
    PositiveCount,
    Reference,
    StrictModel,
)
from .pcb_copper_stack_models import validate_copper_stack
from .pcb_thermal_via_aspect import ThermalViaAspectLimit
from .pcb_thermal_via_records import (
    PcbThermalViaCoverageEntry,
    PcbThermalViaCoverageReport,
    PcbThermalViaObservation,
    ThermalPlaneContour,
)
from .pcb_via_dimension_feasibility import via_dimension_bounds_feasible

__all__ = [
    "PcbThermalViaCoverageEntry",
    "PcbThermalViaCoverageReport",
    "PcbThermalViaMap",
    "PcbThermalViaObservation",
    "PcbThermalViaRequirement",
    "ThermalPlaneContour",
]


class PcbThermalViaRequirement(StrictModel):
    """Exact pad, net, stack, neighborhood, and project-reviewed via minimum."""

    id: Identifier
    basis: NonEmptyText
    reference: Identifier
    footprint: NonEmptyText
    pad: Reference
    net: NetName
    minimum_connected_through_vias: PositiveCount
    radius_um: PositiveCount
    minimum_radius_um: PositiveCount | None = None
    minimum_via_spacing_um: PositiveCount | None = None
    minimum_via_diameter_um: PositiveCount | None = None
    minimum_via_drill_um: PositiveCount | None = None
    maximum_via_drill_um: PositiveCount | None = Field(default=None, exclude_if=lambda v: v is None)
    via_aspect_limit: ThermalViaAspectLimit | None = None
    minimum_via_annular_ring_um: PositiveCount | None = None
    require_layer_specific_via_dimensions: bool = Field(default=False, exclude_if=lambda v: not v)
    minimum_via_spread_um2: PositiveCount | None = None
    minimum_occupied_quadrants: Annotated[int, Field(ge=1, le=4)] | None = None
    maximum_via_link_um: PositiveCount | None = None
    inner_via_radius_um: PositiveCount | None = None
    minimum_inner_vias: PositiveCount | None = None
    maximum_nearest_via_distance_um: PositiveCount | None = None
    maximum_via_centroid_offset_um: PositiveCount | None = None
    required_direct_plane_layers: (
        Annotated[tuple[NonEmptyText, ...], Field(min_length=1)] | None
    ) = None
    shared_plane_pads: Annotated[tuple[Reference, ...], Field(min_length=1)] | None = None
    require_common_plane_island: bool = False
    minimum_direct_plane_area_um2: PositiveCount | None = None
    copper_stack: Annotated[tuple[NonEmptyText, ...], Field(min_length=2)]

    @model_validator(mode="after")
    def exact_pad_and_stack(self) -> PcbThermalViaRequirement:
        if not via_dimension_bounds_feasible(
            minimum_drill_nm=(
                self.minimum_via_drill_um * 1000 if self.minimum_via_drill_um is not None else None
            ),
            maximum_drill_nm=(
                self.maximum_via_drill_um * 1000 if self.maximum_via_drill_um is not None else None
            ),
            maximum_diameter_nm=None,
            minimum_annular_nm=None,
            aspect=self.via_aspect_limit,
        ):
            raise ValueError("Thermal-via drill bounds cannot satisfy the aspect limit")
        if len({layer.casefold() for layer in self.copper_stack}) != len(self.copper_stack):
            raise ValueError("Thermal-via copper stack cannot repeat a layer")
        validate_copper_stack(self.copper_stack)
        if (
            self.minimum_via_drill_um is not None
            and self.maximum_via_drill_um is not None
            and self.minimum_via_drill_um > self.maximum_via_drill_um
        ):
            raise ValueError("Thermal-via drill minimum cannot exceed maximum")
        if (self.inner_via_radius_um is None) != (self.minimum_inner_vias is None):
            raise ValueError("Inner thermal-via radius and count must be specified together")
        if self.inner_via_radius_um is not None and (
            self.inner_via_radius_um > self.radius_um
            or self.minimum_radius_um is not None
            and self.inner_via_radius_um < self.minimum_radius_um
        ):
            raise ValueError("Inner thermal-via radius must lie within the search annulus")
        if self.require_common_plane_island and self.shared_plane_pads is None:
            raise ValueError("Common thermal plane islands require mapped peer pads")
        if self.minimum_radius_um is not None and self.minimum_radius_um > self.radius_um:
            raise ValueError("Thermal-via minimum radius cannot exceed the outer radius")
        if (
            self.minimum_connected_through_vias > 1
            and self.minimum_via_spacing_um is not None
            and self.minimum_via_spacing_um > 2 * self.radius_um
        ):
            raise ValueError("Thermal-via spacing exceeds the search diameter")
        if self.pad.count(".") != 1 or not self.pad.casefold().startswith(
            f"{self.reference}.".casefold()
        ):
            raise ValueError("Thermal-via target pad must belong to its exact component reference")
        if (
            self.minimum_direct_plane_area_um2 is not None
            and self.required_direct_plane_layers is None
        ):
            raise ValueError("Thermal-via plane area requires direct plane layers")
        if self.shared_plane_pads is not None:
            peers = {pad.casefold() for pad in self.shared_plane_pads}
            if (
                self.required_direct_plane_layers is None
                or len(peers) != len(self.shared_plane_pads)
                or self.pad.casefold() in peers
                or any(pad.count(".") != 1 for pad in self.shared_plane_pads)
            ):
                raise ValueError(
                    "Thermal-via shared plane pads require unique peers and direct plane layers"
                )
        if self.required_direct_plane_layers is not None:
            layers = {layer.casefold() for layer in self.required_direct_plane_layers}
            if len(layers) != len(self.required_direct_plane_layers):
                raise ValueError("Thermal-via direct plane layers must be unique")
            if not set(self.required_direct_plane_layers) <= set(self.copper_stack):
                raise ValueError("Thermal-via direct plane layers must belong to the copper stack")
        return self


class PcbThermalViaMap(StrictModel):
    """Explicit per-project thermal-pad via requirements; no universal count is assumed."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbThermalViaRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_requirements(self) -> PcbThermalViaMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("Thermal-via requirement IDs must be unique")
        if len({item.pad.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("A PCB pad can belong to only one thermal-via requirement")
        pad_nets: dict[str, str] = {}
        footprints: dict[str, str] = {}
        for item in self.requirements:
            reference = item.reference.casefold()
            if footprints.setdefault(reference, item.footprint) != item.footprint:
                raise ValueError("Thermal-via requirements disagree on component footprint")
            for pad in (item.pad, *(item.shared_plane_pads or ())):
                if pad_nets.setdefault(pad.casefold(), item.net) != item.net:
                    raise ValueError(f"Thermal-via requirements disagree on net for {pad}")
        return self
