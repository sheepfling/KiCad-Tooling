"""Project-authored thermal-pad via expectations and native coverage records."""

from __future__ import annotations

from math import isqrt
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .model_primitives import (
    Digest,
    Identifier,
    NetName,
    NonEmptyText,
    NonNegativeCount,
    PositiveCount,
    Reference,
    RepositoryPath,
    StrictModel,
)
from .pcb_connectivity_observations import PcbZoneFilledIslandObservation, PcbZoneIslandIdentity
from .pcb_filled_island_area import filled_island_area_twice_nm2
from .pcb_thermal_via_aspect import ThermalViaAspectLimit, require_counted_via_aspect
from .pcb_thermal_via_dimensions import thermal_via_dimension_failure
from .pcb_thermal_via_shared_plane import (
    ThermalPlanePeerObservation,
    common_thermal_plane_layers,
)
from .pcb_thermal_via_spread import (
    occupied_via_quadrants,
    via_center_centroid_offset_squared,
    via_center_hull_area_twice_nm2,
)
from .pcb_via_center_spacing import via_center_spacing_satisfied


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
    via_aspect_limit: ThermalViaAspectLimit | None = None
    minimum_via_annular_ring_um: PositiveCount | None = None
    minimum_via_spread_um2: PositiveCount | None = None
    minimum_occupied_quadrants: Annotated[int, Field(ge=1, le=4)] | None = None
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
        if self.require_common_plane_island and self.shared_plane_pads is None:
            raise ValueError("Common thermal plane islands require mapped peer pads")
        if self.minimum_radius_um is not None and self.minimum_radius_um > self.radius_um:
            raise ValueError("Thermal-via minimum radius cannot exceed the outer radius")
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
            if not layers <= {layer.casefold() for layer in self.copper_stack}:
                raise ValueError("Thermal-via direct plane layers must belong to the copper stack")
        if len({layer.casefold() for layer in self.copper_stack}) != len(self.copper_stack):
            raise ValueError("Thermal-via copper stack cannot repeat a layer")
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


class PcbThermalViaObservation(StrictModel):
    """One native-connected via considered against a mapped pad requirement."""

    id: Digest
    position_nm: tuple[int, int]
    net: NetName | None
    kind: Literal["through", "blind", "buried", "micro"]
    start_layer: NonEmptyText
    end_layer: NonEmptyText
    distance_nm: NonNegativeCount
    diameter_nm: PositiveCount | None = None
    drill_nm: PositiveCount | None = None
    multiplicity: PositiveCount
    counted: bool
    disposition: Literal[
        "COUNTED",
        "OUTSIDE_RADIUS",
        "INSIDE_MINIMUM_RADIUS",
        "WRONG_NET",
        "NOT_THROUGH",
        "WRONG_LAYER_SPAN",
        "VIA_INVALID_ANNULAR_GEOMETRY",
        "VIA_ASPECT_RATIO_EXCEEDED",
        "VIA_DIAMETER_BELOW_MINIMUM",
        "VIA_DRILL_BELOW_MINIMUM",
        "VIA_ANNULAR_RING_BELOW_MINIMUM",
    ]

    @model_validator(mode="after")
    def counted_matches_disposition(self) -> PcbThermalViaObservation:
        if self.counted != (self.disposition == "COUNTED"):
            raise ValueError("Thermal-via count flag must match its disposition")
        return self


class ThermalPlaneContour(StrictModel):
    """A directly contacted filled island and its native contour."""

    identity: PcbZoneIslandIdentity
    contour: PcbZoneFilledIslandObservation

    @model_validator(mode="after")
    def matching_index(self) -> ThermalPlaneContour:
        if self.identity.island_index != self.contour.island_index:
            raise ValueError("Thermal plane contour must match its island identity")
        return self


class PcbThermalViaCoverageEntry(StrictModel):
    """Result for one exact project-authored thermal pad requirement."""

    id: Identifier
    status: Literal["COMPLETE", "INCOMPLETE"]
    reference: Identifier
    expected_footprint: NonEmptyText
    observed_footprint: NonEmptyText | None
    pad: Reference
    expected_net: NetName
    schematic_net: NetName | None
    observed_net: NetName | None
    dnp: bool | None
    pad_position_nm: tuple[int, int] | None
    copper_stack_matches: bool
    required_copper_stack: tuple[NonEmptyText, ...]
    observed_copper_stack: tuple[NonEmptyText, ...]
    minimum_connected_through_vias: PositiveCount
    radius_um: PositiveCount
    minimum_radius_um: PositiveCount | None = None
    minimum_via_spacing_um: PositiveCount | None = None
    minimum_via_diameter_um: PositiveCount | None = None
    minimum_via_drill_um: PositiveCount | None = None
    via_aspect_limit: ThermalViaAspectLimit | None = None
    minimum_via_annular_ring_um: PositiveCount | None = None
    minimum_via_spread_um2: PositiveCount | None = None
    minimum_occupied_quadrants: Annotated[int, Field(ge=1, le=4)] | None = None
    occupied_quadrants: tuple[str, ...] = ()
    maximum_via_centroid_offset_um: PositiveCount | None = None
    via_spread_area_twice_nm2: NonNegativeCount | None = None
    via_centroid_offset_squared: tuple[NonNegativeCount, PositiveCount] | None = None
    required_direct_plane_layers: tuple[NonEmptyText, ...] | None = None
    direct_plane_islands: tuple[PcbZoneIslandIdentity, ...] = ()
    plane_zones_refilled: bool | None = None
    minimum_direct_plane_area_um2: PositiveCount | None = None
    direct_plane_areas_twice_nm2: dict[str, NonNegativeCount] = Field(default_factory=dict)
    direct_plane_contours: tuple[ThermalPlaneContour, ...] = ()
    shared_plane_pads: tuple[Reference, ...] | None = None
    require_common_plane_island: bool = False
    plane_peers: tuple[ThermalPlanePeerObservation, ...] = ()
    connected_via_count: NonNegativeCount
    vias: tuple[PcbThermalViaObservation, ...] = ()
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def consistent_result(self) -> PcbThermalViaCoverageEntry:
        if len(self.required_copper_stack) < 2:
            raise ValueError("Thermal-via coverage requires at least two copper layers")
        if self.copper_stack_matches != (
            tuple(layer.casefold() for layer in self.required_copper_stack)
            == tuple(layer.casefold() for layer in self.observed_copper_stack)
        ):
            raise ValueError("Thermal-via stack match must agree with retained layers")
        if len({via.id for via in self.vias}) != len(self.vias):
            raise ValueError("Thermal-via observations must have unique identities")
        quadrants = (
            occupied_via_quadrants(
                tuple(v.position_nm for v in self.vias if v.counted), self.pad_position_nm
            )
            if self.minimum_occupied_quadrants is not None and self.pad_position_nm is not None
            else ()
        )
        if self.occupied_quadrants != quadrants:
            raise ValueError("Thermal-via quadrants must match retained centers")
        if (
            self.status == "COMPLETE"
            and self.minimum_occupied_quadrants is not None
            and len(quadrants) < self.minimum_occupied_quadrants
        ):
            raise ValueError("Complete thermal coverage must meet the authored quadrant limit")
        for via in self.vias:
            require_counted_via_aspect(via.counted, via.drill_nm, self.via_aspect_limit)
            if self.pad_position_nm is None:
                raise ValueError("Thermal-via observations require a native pad center")
            dx = via.position_nm[0] - self.pad_position_nm[0]
            dy = via.position_nm[1] - self.pad_position_nm[1]
            squared = dx * dx + dy * dy
            if via.distance_nm != isqrt(squared):
                raise ValueError("Thermal-via distance must match native centers")
            if (
                via.counted
                and thermal_via_dimension_failure(
                    via.diameter_nm,
                    via.drill_nm,
                    minimum_diameter_um=self.minimum_via_diameter_um,
                    minimum_drill_um=self.minimum_via_drill_um,
                    minimum_annular_ring_um=self.minimum_via_annular_ring_um,
                )
                is not None
            ):
                raise ValueError("Counted thermal vias must meet authored dimension limits")
            if via.counted and (
                via.net != self.expected_net
                or via.kind != "through"
                or not self.copper_stack_matches
                or {via.start_layer.casefold(), via.end_layer.casefold()}
                != {
                    self.required_copper_stack[0].casefold(),
                    self.required_copper_stack[-1].casefold(),
                }
                or squared > (self.radius_um * 1000) ** 2
                or self.minimum_radius_um is not None
                and squared < (self.minimum_radius_um * 1000) ** 2
            ):
                raise ValueError("Counted thermal vias must meet the retained scope")
        if (
            self.status == "COMPLETE"
            and self.minimum_via_spacing_um is not None
            and not via_center_spacing_satisfied(
                tuple(item.position_nm for item in self.vias if item.counted),
                self.minimum_via_spacing_um,
            )
        ):
            raise ValueError("Complete thermal-via coverage must meet the authored spacing limit")
        if self.status == "COMPLETE" and (
            self.issues
            or self.schematic_net != self.expected_net
            or self.observed_net != self.expected_net
            or self.observed_footprint != self.expected_footprint
            or self.dnp is not False
            or self.pad_position_nm is None
            or not self.copper_stack_matches
            or self.connected_via_count < self.minimum_connected_through_vias
        ):
            raise ValueError("Complete thermal-via coverage must satisfy the authored requirement")
        if self.status == "INCOMPLETE" and not self.issues:
            raise ValueError("Incomplete thermal-via coverage must explain the mismatch")
        if self.via_spread_area_twice_nm2 is not None or self.minimum_via_spread_um2 is not None:
            area = via_center_hull_area_twice_nm2(
                tuple(item.position_nm for item in self.vias if item.counted)
            )
            if self.via_spread_area_twice_nm2 != area:
                raise ValueError("Thermal-via spread area must match retained centers")
            if (
                self.status == "COMPLETE"
                and self.minimum_via_spread_um2 is not None
                and area < 2 * self.minimum_via_spread_um2 * 1_000_000
            ):
                raise ValueError(
                    "Complete thermal-via coverage must meet the authored spread limit"
                )
        if (
            self.via_centroid_offset_squared is not None
            or self.maximum_via_centroid_offset_um is not None
        ):
            if self.pad_position_nm is None:
                offset = None
            else:
                offset = via_center_centroid_offset_squared(
                    tuple(item.position_nm for item in self.vias if item.counted),
                    self.pad_position_nm,
                )
            if self.via_centroid_offset_squared != offset:
                raise ValueError("Thermal-via centroid offset must match retained centers")
            if (
                self.status == "COMPLETE"
                and self.maximum_via_centroid_offset_um is not None
                and (
                    offset is None
                    or offset[0] > offset[1] * (self.maximum_via_centroid_offset_um * 1000) ** 2
                )
            ):
                raise ValueError(
                    "Complete thermal-via coverage must meet the authored centroid limit"
                )
        island_keys = {
            (item.uuid.casefold(), item.layer.casefold(), item.island_index)
            for item in self.direct_plane_islands
        }
        if len(island_keys) != len(self.direct_plane_islands):
            raise ValueError("Thermal-via direct plane islands must be unique")
        for peer in self.plane_peers:
            if any(
                (item.uuid.casefold(), item.layer.casefold(), item.island_index) not in island_keys
                for item in peer.shared_islands
            ):
                raise ValueError("Shared thermal plane islands must belong to the target pad")
        if self.status == "COMPLETE" and self.required_direct_plane_layers is not None:
            if self.plane_zones_refilled is not True:
                raise ValueError("Complete thermal-via plane coverage requires refilled zones")
            observed_layers = {item.layer.casefold() for item in self.direct_plane_islands}
            if (
                not {layer.casefold() for layer in self.required_direct_plane_layers}
                <= observed_layers
            ):
                raise ValueError(
                    "Complete thermal-via coverage must meet direct plane requirements"
                )
        if self.minimum_direct_plane_area_um2 is not None:
            expected_areas: dict[str, int] = {
                layer.casefold(): 0 for layer in self.required_direct_plane_layers or ()
            }
            for item in self.direct_plane_contours:
                if item.identity not in self.direct_plane_islands:
                    raise ValueError(
                        "Thermal plane contour must belong to a directly touched island"
                    )
                layer = item.identity.layer.casefold()
                if layer in expected_areas:
                    expected_areas[layer] = max(
                        expected_areas[layer], filled_island_area_twice_nm2(item.contour) or 0
                    )
            if self.direct_plane_areas_twice_nm2 != expected_areas:
                raise ValueError("Thermal plane areas must match retained contours")
            qualifying_layers = {
                item.identity.layer.casefold()
                for item in self.direct_plane_contours
                if (filled_island_area_twice_nm2(item.contour) or 0)
                >= 2 * self.minimum_direct_plane_area_um2 * 1_000_000
            }
            if any(
                not {layer.casefold() for layer in peer.shared_layers} <= qualifying_layers
                for peer in self.plane_peers
            ):
                raise ValueError("Shared thermal plane layers require area-qualified contours")
            qualifying_islands = {
                (
                    item.identity.uuid.casefold(),
                    item.identity.layer.casefold(),
                    item.identity.island_index,
                )
                for item in self.direct_plane_contours
                if (filled_island_area_twice_nm2(item.contour) or 0)
                >= 2 * self.minimum_direct_plane_area_um2 * 1_000_000
            }
            if any(
                (item.uuid.casefold(), item.layer.casefold(), item.island_index)
                not in qualifying_islands
                for peer in self.plane_peers
                for item in peer.shared_islands
            ):
                raise ValueError("Shared thermal plane islands require area-qualified contours")
            if self.status == "COMPLETE" and any(
                area < 2 * self.minimum_direct_plane_area_um2 * 1_000_000
                for area in expected_areas.values()
            ):
                raise ValueError("Complete thermal-via coverage must meet direct plane area limits")
        if self.shared_plane_pads is not None:
            if tuple(item.pad for item in self.plane_peers) != self.shared_plane_pads:
                raise ValueError("Thermal-via plane peer evidence must match authored pads")
            required = {layer.casefold() for layer in self.required_direct_plane_layers or ()}
            if self.status == "COMPLETE" and any(
                item.observed_net != self.expected_net
                or item.schematic_net != self.expected_net
                or item.dnp is not False
                or not required <= {layer.casefold() for layer in item.shared_layers}
                for item in self.plane_peers
            ):
                raise ValueError(
                    "Complete thermal-via coverage must share the required filled islands"
                )
        if self.require_common_plane_island:
            if (
                not self.required_direct_plane_layers
                or not self.shared_plane_pads
                or tuple(item.pad for item in self.plane_peers) != self.shared_plane_pads
            ):
                raise ValueError("Common thermal plane islands require mapped peer evidence")
            if self.status == "COMPLETE" and not common_thermal_plane_layers(self.plane_peers) >= {
                layer.casefold() for layer in self.required_direct_plane_layers or ()
            }:
                raise ValueError("Complete thermal coverage requires common shared islands")
        if self.connected_via_count != len(
            {item.position_nm for item in self.vias if item.counted}
        ):
            raise ValueError("Thermal-via count must equal the distinct counted centers")
        return self


class PcbThermalViaCoverageReport(StrictModel):
    """Source-bound result for the configured thermal-pad via map."""

    status: Literal["NOT_REQUESTED", "DISABLED", "COMPLETE", "INCOMPLETE", "BLOCKED"] = (
        "NOT_REQUESTED"
    )
    mode: Literal["review", "block", "off"] | None = None
    map_sha256: Digest | None = None
    board_path: RepositoryPath | None = None
    board_sha256: Digest | None = None
    snapshot_path: RepositoryPath | None = None
    snapshot_sha256: Digest | None = None
    probe_sha256: Digest | None = None
    kicad_version: NonEmptyText | None = None
    image: NonEmptyText | None = None
    netlist_sha256: Digest | None = None
    entries: tuple[PcbThermalViaCoverageEntry, ...] = ()
    issue: NonEmptyText | None = None

    @model_validator(mode="after")
    def source_bound_when_scanned(self) -> PcbThermalViaCoverageReport:
        if self.status in {"COMPLETE", "INCOMPLETE"}:
            if not self.entries:
                raise ValueError("Scanned thermal-via coverage requires authored entries")
            if len({entry.id.casefold() for entry in self.entries}) != len(self.entries):
                raise ValueError("Thermal-via coverage requirement IDs must be unique")
            if len({entry.pad.casefold() for entry in self.entries}) != len(self.entries):
                raise ValueError("Thermal-via coverage pads must be unique")
            expected_status = (
                "COMPLETE"
                if all(entry.status == "COMPLETE" for entry in self.entries)
                else "INCOMPLETE"
            )
            if self.status != expected_status:
                raise ValueError("Thermal-via coverage status must match its entries")
        if self.status in {"COMPLETE", "INCOMPLETE"} and any(
            item is None
            for item in (
                self.map_sha256,
                self.board_path,
                self.board_sha256,
                self.snapshot_path,
                self.snapshot_sha256,
                self.probe_sha256,
                self.kicad_version,
                self.image,
                self.netlist_sha256,
            )
        ):
            raise ValueError("Scanned thermal-via coverage must bind all source and tool inputs")
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked thermal-via coverage must explain the evidence gap")
        if self.status != "BLOCKED" and self.issue is not None:
            raise ValueError("Only blocked thermal-via coverage may include a report issue")
        return self
