"""Project-authored PCB pad-via coverage contracts and retained measurements."""

from __future__ import annotations

import hashlib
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
from .pcb_thermal_via_checks import (
    assess_pcb_thermal_via_layer_span,
)


class PcbThermalViaLayerRequirement(StrictModel):
    """Minimum via count and optional geometry screens for one authored layer span."""

    start_layer: NonEmptyText
    end_layer: NonEmptyText
    minimum_vias: PositiveCount
    minimum_diameter_um: PositiveCount | None = None
    minimum_drill_um: PositiveCount | None = None
    minimum_vias_inside_pad_copper: PositiveCount | None = None
    minimum_vias_fully_contained_in_pad_copper: PositiveCount | None = None
    minimum_via_copper_edge_margin_um: NonNegativeCount | None = None

    @model_validator(mode="after")
    def distinct_layers(self) -> PcbThermalViaLayerRequirement:
        if self.start_layer.casefold() == self.end_layer.casefold():
            raise ValueError("A PCB via-span requirement must name two distinct copper layers")
        if (
            self.minimum_via_copper_edge_margin_um is not None
            and self.minimum_vias_fully_contained_in_pad_copper is None
        ):
            raise ValueError("A via-copper edge margin requires a full-copper containment count")
        return self


class PcbThermalViaRequirement(StrictModel):
    """Exact thermal-pad identity and project-reviewed via geometry screen."""

    id: Identifier
    basis: NonEmptyText
    pad: Reference
    footprint: NonEmptyText
    net: NetName
    maximum_center_distance_um: PositiveCount
    required_layer_spans: Annotated[tuple[PcbThermalViaLayerRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def exact_pad_scope(self) -> PcbThermalViaRequirement:
        if self.pad.count(".") != 1:
            raise ValueError("A PCB thermal-via requirement must name one exact reference and pad")
        if not self.required_layer_spans:
            raise ValueError("A PCB thermal-via requirement needs at least one layer span")
        spans = {
            frozenset((item.start_layer.casefold(), item.end_layer.casefold()))
            for item in self.required_layer_spans
        }
        if len(spans) != len(self.required_layer_spans):
            raise ValueError("A PCB thermal-via requirement cannot repeat a layer span")
        return self


class PcbThermalViaMap(StrictModel):
    """Opt-in thermal-pad via screens; counts and geometry do not model heat transfer."""

    schema_version: Literal["1"] = "1"
    basis: NonEmptyText
    requirements: Annotated[tuple[PcbThermalViaRequirement, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_thermal_pad_scopes(self) -> PcbThermalViaMap:
        if len({item.id.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("PCB thermal-via requirement IDs must be unique")
        if len({item.pad.casefold() for item in self.requirements}) != len(self.requirements):
            raise ValueError("A PCB thermal pad can appear in only one thermal-via requirement")
        return self


def pcb_thermal_via_map_sha256(thermal_via_map: PcbThermalViaMap | None) -> Digest | None:
    """Return the canonical digest used to bind thermal-via policy evidence."""
    if thermal_via_map is None:
        return None
    return hashlib.sha256(thermal_via_map.model_dump_json().encode("utf-8")).hexdigest()


def thermal_via_pad_copper_request_set(
    requirements: PcbThermalViaMap,
) -> PcbThermalViaPadCopperRequestSet | None:
    """Build native requests for spans with an authored pad-copper geometry minimum."""
    requests = tuple(
        PcbThermalViaPadCopperRequest(
            requirement_id=item.id,
            pad=item.pad,
            net=item.net,
            maximum_center_distance_um=item.maximum_center_distance_um,
            spans=tuple(
                PcbThermalViaPadCopperSpanRequest(
                    start_layer=span.start_layer,
                    end_layer=span.end_layer,
                )
                for span in item.required_layer_spans
                if (
                    span.minimum_vias_inside_pad_copper is not None
                    or span.minimum_vias_fully_contained_in_pad_copper is not None
                )
            ),
        )
        for item in requirements.requirements
        if any(
            span.minimum_vias_inside_pad_copper is not None
            or span.minimum_vias_fully_contained_in_pad_copper is not None
            for span in item.required_layer_spans
        )
    )
    return PcbThermalViaPadCopperRequestSet(requests=requests) if requests else None


class PcbThermalViaPadCopperSpanRequest(StrictModel):
    """One layer span whose candidate vias need native pad-copper geometry observations."""

    start_layer: NonEmptyText
    end_layer: NonEmptyText


class PcbThermalViaPadCopperRequest(StrictModel):
    """Native geometry request derived from one explicitly authored thermal-pad rule."""

    requirement_id: Identifier
    pad: Reference
    net: NetName
    maximum_center_distance_um: PositiveCount
    spans: Annotated[tuple[PcbThermalViaPadCopperSpanRequest, ...], Field(min_length=1)]


class PcbThermalViaPadCopperRequestSet(StrictModel):
    """Canonical native requests for opted-in pad-copper via containment checks."""

    schema_version: Literal["1"] = "1"
    requests: Annotated[tuple[PcbThermalViaPadCopperRequest, ...], Field(min_length=1)]

    @model_validator(mode="after")
    def unique_request_ids(self) -> PcbThermalViaPadCopperRequestSet:
        if len({item.requirement_id.casefold() for item in self.requests}) != len(self.requests):
            raise ValueError("Native thermal-via pad-copper request IDs must be unique")
        return self


class PcbThermalViaPadCopperViaObservation(StrictModel):
    """Native containment and edge margin for one via and shared copper layers."""

    via_id: Digest
    shared_layers: tuple[NonEmptyText, ...]
    center_inside_pad_copper: bool
    copper_fully_contained_in_pad_copper: bool | None = None
    via_copper_edge_clearance_nm: NonNegativeCount | None = None

    @model_validator(mode="after")
    def inside_requires_shared_layer(self) -> PcbThermalViaPadCopperViaObservation:
        if self.center_inside_pad_copper and not self.shared_layers:
            raise ValueError("A via cannot be inside pad copper without a shared copper layer")
        if self.copper_fully_contained_in_pad_copper and not self.shared_layers:
            raise ValueError("Via copper cannot fit inside pad copper without a shared layer")
        if self.via_copper_edge_clearance_nm is not None and (
            self.copper_fully_contained_in_pad_copper is not True
        ):
            raise ValueError("Via copper edge clearance requires full containment in pad copper")
        if len({item.casefold() for item in self.shared_layers}) != len(self.shared_layers):
            raise ValueError("Thermal-via pad-copper shared layers must be unique")
        return self


class PcbThermalViaPadCopperObservation(StrictModel):
    """Source-bound native containment results for one exact mapped thermal pad."""

    requirement_id: Identifier
    pad: Reference
    observed_pad_net: NetName | None
    via_observations: tuple[PcbThermalViaPadCopperViaObservation, ...]
    status: Literal["MEASURED", "PAD_MISSING", "PAD_AMBIGUOUS"]

    @model_validator(mode="after")
    def coherent_measurement(self) -> PcbThermalViaPadCopperObservation:
        if self.status == "PAD_MISSING" and self.via_observations:
            raise ValueError("Missing pad cannot have via-to-pad-copper observations")
        if len({item.via_id for item in self.via_observations}) != len(self.via_observations):
            raise ValueError("Thermal-via pad-copper observations must have unique via identities")
        return self


class PcbThermalViaMeasurement(StrictModel):
    """One relevant native via's dimensions, distance, and pad connectivity."""

    via_id: Digest
    net: NetName | None
    start_layer: NonEmptyText
    end_layer: NonEmptyText
    multiplicity: PositiveCount
    diameter_nm: PositiveCount
    drill_nm: PositiveCount
    center_distance_squared_nm2: NonNegativeCount
    within_authored_radius: bool
    connected_to_pad_component: bool
    center_inside_pad_copper: bool | None = None
    copper_fully_contained_in_pad_copper: bool | None = None
    via_copper_edge_clearance_nm: NonNegativeCount | None = None

    @model_validator(mode="after")
    def edge_clearance_requires_containment(self) -> PcbThermalViaMeasurement:
        if self.via_copper_edge_clearance_nm is not None and (
            self.copper_fully_contained_in_pad_copper is not True
        ):
            raise ValueError("Via copper edge clearance requires full containment in pad copper")
        return self


class PcbThermalViaCoverageEntry(StrictModel):
    """Coverage result for one exact pad, footprint, net, radius, and layer-span contract."""

    id: Identifier
    status: Literal["COMPLETE", "INCOMPLETE"]
    basis: NonEmptyText
    pad: Reference
    expected_footprint: NonEmptyText
    observed_footprint: NonEmptyText | None
    expected_net: NetName
    observed_net: NetName | None
    fitted: bool
    maximum_center_distance_um: PositiveCount
    required_layer_spans: tuple[PcbThermalViaLayerRequirement, ...]
    measurements: tuple[PcbThermalViaMeasurement, ...]
    issues: tuple[NonEmptyText, ...] = ()

    @model_validator(mode="after")
    def complete_entries_explain_the_basis(self) -> PcbThermalViaCoverageEntry:
        if self.status == "COMPLETE" and self.issues:
            raise ValueError("Complete PCB thermal-via coverage cannot contain issues")
        if self.status == "INCOMPLETE" and not self.issues:
            raise ValueError("Incomplete PCB thermal-via coverage must explain its gap")
        if len({item.via_id for item in self.measurements}) != len(self.measurements):
            raise ValueError("PCB thermal-via measurements must have unique native identities")
        if any(
            item.connected_to_pad_component and item.net != self.observed_net
            for item in self.measurements
        ):
            raise ValueError(
                "A connected thermal-via measurement must match the pad's observed net"
            )
        radius_squared_nm2 = (self.maximum_center_distance_um * 1000) ** 2
        if any(
            item.within_authored_radius != (item.center_distance_squared_nm2 <= radius_squared_nm2)
            for item in self.measurements
        ):
            raise ValueError("Thermal-via radius flags must match the exact squared-distance limit")
        if self.status == "COMPLETE":
            if (
                not self.fitted
                or self.observed_footprint is None
                or self.observed_footprint.casefold() != self.expected_footprint.casefold()
                or self.observed_net is None
                or self.observed_net.casefold() != self.expected_net.casefold()
            ):
                raise ValueError("Complete thermal-via coverage must match its fitted pad identity")
            for span in self.required_layer_spans:
                assessment = assess_pcb_thermal_via_layer_span(
                    requirement_id=self.id,
                    pad=self.pad,
                    measurements=self.measurements,
                    span=span,
                )
                if assessment.qualifying_via_count < span.minimum_vias:
                    raise ValueError(
                        "Complete thermal-via coverage must meet every via-span count and size limit"
                    )
                if span.minimum_vias_fully_contained_in_pad_copper is not None:
                    if (
                        assessment.fully_contained_via_count
                        < span.minimum_vias_fully_contained_in_pad_copper
                    ):
                        raise ValueError(
                            "Complete thermal-via coverage must meet every full-copper containment minimum"
                        )
                    if assessment.has_unmeasured_full_containment:
                        raise ValueError(
                            "Complete thermal-via coverage needs measured full-copper containment"
                        )
                if span.minimum_via_copper_edge_margin_um is not None:
                    minimum_contained = span.minimum_vias_fully_contained_in_pad_copper
                    if minimum_contained is None:
                        raise ValueError("A via-copper edge margin requires a containment count")
                    if assessment.edge_margin_via_count < minimum_contained:
                        raise ValueError(
                            "Complete thermal-via coverage must meet every authored via-copper edge margin"
                        )
                    if assessment.has_unmeasured_edge_clearance:
                        raise ValueError(
                            "Complete thermal-via coverage needs measured via-copper edge clearance"
                        )
                if span.minimum_vias_inside_pad_copper is not None:
                    if (
                        assessment.center_inside_pad_copper_count
                        < span.minimum_vias_inside_pad_copper
                    ):
                        raise ValueError(
                            "Complete thermal-via coverage must meet the authored pad-copper count"
                        )
                    if assessment.has_unmeasured_center_position:
                        raise ValueError(
                            "Complete thermal-via coverage needs measured pad-copper positions"
                        )
        return self


class PcbThermalViaCoverageReport(StrictModel):
    """Source-bound via count and copper geometry evidence, not thermal adequacy."""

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
        if self.status in {"COMPLETE", "INCOMPLETE"} and not self.entries:
            raise ValueError("Scanned PCB thermal-via coverage needs requirement entries")
        if self.status == "COMPLETE" and any(item.status != "COMPLETE" for item in self.entries):
            raise ValueError("Complete PCB thermal-via coverage cannot contain incomplete entries")
        if self.status == "INCOMPLETE" and all(item.status == "COMPLETE" for item in self.entries):
            raise ValueError("Incomplete PCB thermal-via coverage must contain an incomplete entry")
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
            raise ValueError(
                "Scanned PCB thermal-via evidence must bind all sources and tool inputs"
            )
        if self.status == "BLOCKED" and self.issue is None:
            raise ValueError("Blocked PCB thermal-via coverage must explain its evidence gap")
        return self
