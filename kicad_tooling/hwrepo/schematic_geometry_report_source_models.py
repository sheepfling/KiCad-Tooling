"""Typed report rows for exact schematic-geometry scan observations."""

from __future__ import annotations

from typing import Annotated, Literal, TypeAlias

from pydantic import Field, model_validator

from .model_primitives import Digest, FiniteMeasure, NonEmptyText, RepositoryPath, StrictModel
from .schematic_geometry_models import SchematicGeometrySourceBinding

PointMm: TypeAlias = tuple[FiniteMeasure, FiniteMeasure]
BoxMm: TypeAlias = tuple[FiniteMeasure, FiniteMeasure, FiniteMeasure, FiniteMeasure]


class SchematicGeometryLabelWireEndpoint(StrictModel):
    """One endpoint considered while reviewing a nearby schematic label."""

    wire_uuid: NonEmptyText
    wire_endpoint_mm: PointMm
    distance_mm: FiniteMeasure


class SchematicGeometryWirePinEndpoint(StrictModel):
    """One pin tip that coincides with an endpoint inside a symbol body."""

    pin_number: str
    pin_name: str
    pin_uuid: str | None
    endpoint_mm: PointMm


class SchematicWireEndOnPinLineReportFinding(StrictModel):
    """Native-unconnected pin and wire endpoint on its transformed pin segment."""

    rule_id: Literal["schematic.wire_end_on_pin_line"]
    sheet_instance_path: NonEmptyText
    reference: NonEmptyText
    symbol_library_id: str
    symbol_uuid: NonEmptyText
    pin_number: NonEmptyText
    pin_name: str
    pin_uuid: str | None
    pin_tip_mm: PointMm
    pin_body_end_mm: PointMm
    wire_uuid: NonEmptyText
    wire_endpoint_mm: PointMm
    distance_to_pin_tip_mm: FiniteMeasure
    distance_along_pin_mm: FiniteMeasure


class SchematicPinTipOnWireInteriorReportFinding(StrictModel):
    """Native-unconnected pin tip and the wire segment it touches."""

    rule_id: Literal["schematic.pin_tip_on_wire_interior"]
    sheet_instance_path: NonEmptyText
    reference: NonEmptyText
    symbol_library_id: str
    symbol_uuid: NonEmptyText
    pin_number: NonEmptyText
    pin_name: str
    pin_uuid: str | None
    pin_tip_mm: PointMm
    wire_uuid: NonEmptyText
    wire_segment_start_mm: PointMm
    wire_segment_end_mm: PointMm
    distance_to_wire_mm: FiniteMeasure


class SchematicWireEndpointNearPinTipReportFinding(StrictModel):
    """Native-unconnected pin and a nearby wire endpoint with exact gap."""

    rule_id: Literal["schematic.wire_endpoint_near_pin_tip"]
    sheet_instance_path: NonEmptyText
    reference: NonEmptyText
    symbol_library_id: str
    symbol_uuid: NonEmptyText
    pin_number: NonEmptyText
    pin_name: str
    pin_uuid: str | None
    pin_tip_mm: PointMm
    wire_uuid: NonEmptyText
    wire_endpoint_mm: PointMm
    distance_to_pin_tip_mm: FiniteMeasure


class SchematicLabelNearWireEndpointReportFinding(StrictModel):
    """Label anchor and every nearby wire endpoint considered by the scan."""

    rule_id: Literal["schematic.label_near_wire_endpoint"]
    sheet_instance_path: NonEmptyText
    label_kind: Literal["label", "global_label", "hierarchical_label"]
    text: str
    label_uuid: NonEmptyText
    anchor_mm: PointMm
    candidates: tuple[SchematicGeometryLabelWireEndpoint, ...]


class SchematicUnmarkedWireCrossingReportFinding(StrictModel):
    """The two wire interiors and coordinate of an unmarked crossing."""

    rule_id: Literal["schematic.unmarked_wire_crossing"]
    sheet_instance_path: NonEmptyText
    wire_uuids: tuple[NonEmptyText, ...]
    crossing_mm: PointMm


class SchematicUnmarkedTJunctionReportFinding(StrictModel):
    """Endpoint and interior wire identities at an unmarked T-junction."""

    rule_id: Literal["schematic.unmarked_t_junction"]
    sheet_instance_path: NonEmptyText
    endpoint_wire_uuid: NonEmptyText
    interior_wire_uuid: NonEmptyText
    junction_mm: PointMm


class SchematicCoincidentTextAnchorsReportFinding(StrictModel):
    """Both free-text identities and their shared insertion anchor."""

    rule_id: Literal["schematic.coincident_text_anchors"]
    sheet_instance_path: NonEmptyText
    first_text: str
    first_uuid: NonEmptyText
    second_text: str
    second_uuid: NonEmptyText
    anchor_mm: PointMm


class SchematicFreeTextOverlapReportFinding(StrictModel):
    """Both text envelopes and their measured intersection box."""

    rule_id: Literal["schematic.free_text_overlap"]
    sheet_instance_path: NonEmptyText
    first_text: str
    first_uuid: NonEmptyText
    first_box_mm: BoxMm
    second_text: str
    second_uuid: NonEmptyText
    second_box_mm: BoxMm
    overlap_box_mm: BoxMm


class SchematicFreeTextWireOverlapReportFinding(StrictModel):
    """Text envelope, crossed wire segment, and measured overlap length."""

    rule_id: Literal["schematic.free_text_over_wire"]
    sheet_instance_path: NonEmptyText
    text: str
    text_uuid: NonEmptyText
    text_box_mm: BoxMm
    wire_uuid: NonEmptyText
    wire_segment_start_mm: PointMm
    wire_segment_end_mm: PointMm
    overlap_length_mm: FiniteMeasure


class SchematicFreeTextSymbolBodyOverlapReportFinding(StrictModel):
    """Text and symbol-body envelopes with their measured intersection."""

    rule_id: Literal["schematic.free_text_over_symbol_body"]
    sheet_instance_path: NonEmptyText
    text: str
    text_uuid: NonEmptyText
    text_box_mm: BoxMm
    reference: NonEmptyText
    symbol_library_id: str
    symbol_uuid: NonEmptyText
    body_box_mm: BoxMm
    overlap_box_mm: BoxMm
    overlap_area_mm2: FiniteMeasure


class SchematicWireThroughSymbolBodyReportFinding(StrictModel):
    """Wire/body overlap geometry and all pin-tip endpoint matches."""

    rule_id: Literal["schematic.wire_through_symbol_body"]
    sheet_instance_path: NonEmptyText
    reference: NonEmptyText
    symbol_library_id: str
    symbol_uuid: NonEmptyText
    wire_uuid: NonEmptyText
    body_box_mm: BoxMm
    overlap_start_mm: PointMm
    overlap_end_mm: PointMm
    overlap_length_mm: FiniteMeasure
    pin_endpoint_matches: tuple[SchematicGeometryWirePinEndpoint, ...]


SchematicGeometryReportFinding: TypeAlias = Annotated[
    SchematicWireEndOnPinLineReportFinding
    | SchematicPinTipOnWireInteriorReportFinding
    | SchematicWireEndpointNearPinTipReportFinding
    | SchematicLabelNearWireEndpointReportFinding
    | SchematicUnmarkedWireCrossingReportFinding
    | SchematicUnmarkedTJunctionReportFinding
    | SchematicCoincidentTextAnchorsReportFinding
    | SchematicFreeTextOverlapReportFinding
    | SchematicFreeTextWireOverlapReportFinding
    | SchematicFreeTextSymbolBodyOverlapReportFinding
    | SchematicWireThroughSymbolBodyReportFinding,
    Field(discriminator="rule_id"),
]


class SchematicGeometryReportSource(StrictModel):
    """One scan's complete source identity and typed candidate observations."""

    scan_status: Literal["COMPLETE", "PARTIAL", "UNSUPPORTED"]
    source_path: RepositoryPath
    source_sha256: Digest
    source_tree_sha256: Digest
    netlist_sha256: Digest | None
    kicad_version: NonEmptyText
    schematic_version: NonEmptyText | None
    source_bindings: tuple[SchematicGeometrySourceBinding, ...]
    findings: tuple[SchematicGeometryReportFinding, ...]

    @model_validator(mode="after")
    def bindings_cover_findings(self) -> SchematicGeometryReportSource:
        by_instance = {item.sheet_instance_path: item for item in self.source_bindings}
        if len(by_instance) != len(self.source_bindings):
            raise ValueError("Schematic geometry report bindings must be unique by instance path")
        roots = tuple(
            item
            for item in self.source_bindings
            if item.sheet_path == () and item.source_path == self.source_path
        )
        if len(roots) != 1:
            raise ValueError("Schematic geometry report bindings must contain the root sheet")
        root = roots[0]
        if root.source_sha256 != self.source_sha256:
            raise ValueError("Schematic geometry report root binding must match its digest")
        if any(item.sheet_instance_path not in by_instance for item in self.findings):
            raise ValueError("Schematic geometry report findings must use captured sheet bindings")
        return self
