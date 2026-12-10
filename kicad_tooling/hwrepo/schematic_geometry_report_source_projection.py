"""Capture and restore the exact typed observations behind schematic lint rows."""

from __future__ import annotations

from typing import TypeAlias

from .model_primitives import Digest
from .schematic_geometry import SchematicGeometryScan
from .schematic_geometry_models import SchematicGeometrySourceBinding
from .schematic_geometry_report_source_models import (
    SchematicCoincidentTextAnchorsReportFinding,
    SchematicFreeTextOverlapReportFinding,
    SchematicFreeTextSymbolBodyOverlapReportFinding,
    SchematicFreeTextWireOverlapReportFinding,
    SchematicGeometryLabelWireEndpoint,
    SchematicGeometryReportFinding,
    SchematicGeometryReportSource,
    SchematicGeometryWirePinEndpoint,
    SchematicLabelNearWireEndpointReportFinding,
    SchematicPinTipOnWireInteriorReportFinding,
    SchematicUnmarkedTJunctionReportFinding,
    SchematicUnmarkedWireCrossingReportFinding,
    SchematicWireEndOnPinLineReportFinding,
    SchematicWireEndpointNearPinTipReportFinding,
    SchematicWireThroughSymbolBodyReportFinding,
)
from .schematic_geometry_types import (
    CoincidentTextAnchors,
    FreeTextOverlap,
    FreeTextSymbolBodyOverlap,
    FreeTextWireOverlap,
    LabelNearWireEndpoint,
    LabelWireEndpointCandidate,
    PinTipOnWireInterior,
    UnmarkedTJunction,
    UnmarkedWireCrossing,
    WireBodyPinEndpointMatch,
    WireEndOnPinLine,
    WireEndpointNearPinTip,
    WireThroughSymbolBody,
)
from .schematic_geometry_types import (
    SchematicSourceBinding as ScanSourceBinding,
)

SchematicGeometryScanFinding: TypeAlias = (
    WireEndOnPinLine
    | PinTipOnWireInterior
    | WireEndpointNearPinTip
    | LabelNearWireEndpoint
    | UnmarkedWireCrossing
    | UnmarkedTJunction
    | CoincidentTextAnchors
    | FreeTextOverlap
    | FreeTextWireOverlap
    | FreeTextSymbolBodyOverlap
    | WireThroughSymbolBody
)


def capture_schematic_geometry_report_source(
    scan: SchematicGeometryScan | None,
    netlist_sha256: Digest | None,
) -> SchematicGeometryReportSource | None:
    """Keep every typed geometry observation and its scan identity for report replay."""
    if scan is None:
        return None
    findings = tuple(
        _capture_finding(item)
        for items in (
            scan.findings,
            scan.pin_tip_on_wire_interiors,
            scan.wire_endpoints_near_pin_tips,
            scan.labels_near_wire_endpoints,
            scan.unmarked_wire_crossings,
            scan.unmarked_t_junctions,
            scan.coincident_text_anchors,
            scan.free_text_overlaps,
            scan.free_text_wire_overlaps,
            scan.free_text_symbol_body_overlaps,
            scan.wires_through_symbol_bodies,
        )
        for item in items
    )
    return SchematicGeometryReportSource(
        scan_status=scan.status,
        source_path=scan.source_path,
        source_sha256=scan.source_sha256,
        source_tree_sha256=scan.source_tree_sha256 or scan.source_sha256,
        netlist_sha256=netlist_sha256,
        kicad_version=scan.kicad_version,
        schematic_version=scan.schematic_version,
        source_bindings=tuple(
            SchematicGeometrySourceBinding(
                source_path=item.source_path,
                source_sha256=item.source_sha256,
                sheet_instance_path=item.sheet_instance_path,
                sheet_path=item.sheet_path,
            )
            for item in scan.source_bindings
        ),
        findings=findings,
    )


def restore_schematic_geometry_scan(
    source: SchematicGeometryReportSource,
) -> SchematicGeometryScan:
    """Rebuild scanner-owned records from the report's discriminated source rows."""
    pin_line: list[WireEndOnPinLine] = []
    pin_interior: list[PinTipOnWireInterior] = []
    near_pin: list[WireEndpointNearPinTip] = []
    labels: list[LabelNearWireEndpoint] = []
    crossings: list[UnmarkedWireCrossing] = []
    t_junctions: list[UnmarkedTJunction] = []
    coincident_text: list[CoincidentTextAnchors] = []
    text_overlaps: list[FreeTextOverlap] = []
    text_wire_overlaps: list[FreeTextWireOverlap] = []
    text_body_overlaps: list[FreeTextSymbolBodyOverlap] = []
    wire_body_overlaps: list[WireThroughSymbolBody] = []

    for finding in source.findings:
        match finding:
            case SchematicWireEndOnPinLineReportFinding() as item:
                pin_line.append(
                    WireEndOnPinLine(
                        reference=item.reference,
                        symbol_library_id=item.symbol_library_id,
                        symbol_uuid=item.symbol_uuid,
                        pin_number=item.pin_number,
                        pin_name=item.pin_name,
                        pin_uuid=item.pin_uuid,
                        pin_tip_mm=item.pin_tip_mm,
                        pin_body_end_mm=item.pin_body_end_mm,
                        wire_uuid=item.wire_uuid,
                        wire_endpoint_mm=item.wire_endpoint_mm,
                        distance_to_pin_tip_mm=item.distance_to_pin_tip_mm,
                        distance_along_pin_mm=item.distance_along_pin_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicPinTipOnWireInteriorReportFinding() as item:
                pin_interior.append(
                    PinTipOnWireInterior(
                        reference=item.reference,
                        symbol_library_id=item.symbol_library_id,
                        symbol_uuid=item.symbol_uuid,
                        pin_number=item.pin_number,
                        pin_name=item.pin_name,
                        pin_uuid=item.pin_uuid,
                        pin_tip_mm=item.pin_tip_mm,
                        wire_uuid=item.wire_uuid,
                        wire_segment_start_mm=item.wire_segment_start_mm,
                        wire_segment_end_mm=item.wire_segment_end_mm,
                        distance_to_wire_mm=item.distance_to_wire_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicWireEndpointNearPinTipReportFinding() as item:
                near_pin.append(
                    WireEndpointNearPinTip(
                        reference=item.reference,
                        symbol_library_id=item.symbol_library_id,
                        symbol_uuid=item.symbol_uuid,
                        pin_number=item.pin_number,
                        pin_name=item.pin_name,
                        pin_uuid=item.pin_uuid,
                        pin_tip_mm=item.pin_tip_mm,
                        wire_uuid=item.wire_uuid,
                        wire_endpoint_mm=item.wire_endpoint_mm,
                        distance_to_pin_tip_mm=item.distance_to_pin_tip_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicLabelNearWireEndpointReportFinding() as item:
                labels.append(
                    LabelNearWireEndpoint(
                        label_kind=item.label_kind,
                        text=item.text,
                        label_uuid=item.label_uuid,
                        anchor_mm=item.anchor_mm,
                        candidates=tuple(
                            LabelWireEndpointCandidate(
                                wire_uuid=candidate.wire_uuid,
                                wire_endpoint_mm=candidate.wire_endpoint_mm,
                                distance_mm=candidate.distance_mm,
                            )
                            for candidate in item.candidates
                        ),
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicUnmarkedWireCrossingReportFinding() as item:
                crossings.append(
                    UnmarkedWireCrossing(
                        wire_uuids=item.wire_uuids,
                        crossing_mm=item.crossing_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicUnmarkedTJunctionReportFinding() as item:
                t_junctions.append(
                    UnmarkedTJunction(
                        endpoint_wire_uuid=item.endpoint_wire_uuid,
                        interior_wire_uuid=item.interior_wire_uuid,
                        junction_mm=item.junction_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicCoincidentTextAnchorsReportFinding() as item:
                coincident_text.append(
                    CoincidentTextAnchors(
                        first_text=item.first_text,
                        first_uuid=item.first_uuid,
                        second_text=item.second_text,
                        second_uuid=item.second_uuid,
                        anchor_mm=item.anchor_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicFreeTextOverlapReportFinding() as item:
                text_overlaps.append(
                    FreeTextOverlap(
                        first_text=item.first_text,
                        first_uuid=item.first_uuid,
                        first_box_mm=item.first_box_mm,
                        second_text=item.second_text,
                        second_uuid=item.second_uuid,
                        second_box_mm=item.second_box_mm,
                        overlap_box_mm=item.overlap_box_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicFreeTextWireOverlapReportFinding() as item:
                text_wire_overlaps.append(
                    FreeTextWireOverlap(
                        text=item.text,
                        text_uuid=item.text_uuid,
                        text_box_mm=item.text_box_mm,
                        wire_uuid=item.wire_uuid,
                        wire_segment_start_mm=item.wire_segment_start_mm,
                        wire_segment_end_mm=item.wire_segment_end_mm,
                        overlap_length_mm=item.overlap_length_mm,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicFreeTextSymbolBodyOverlapReportFinding() as item:
                text_body_overlaps.append(
                    FreeTextSymbolBodyOverlap(
                        text=item.text,
                        text_uuid=item.text_uuid,
                        text_box_mm=item.text_box_mm,
                        reference=item.reference,
                        symbol_library_id=item.symbol_library_id,
                        symbol_uuid=item.symbol_uuid,
                        body_box_mm=item.body_box_mm,
                        overlap_box_mm=item.overlap_box_mm,
                        overlap_area_mm2=item.overlap_area_mm2,
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )
            case SchematicWireThroughSymbolBodyReportFinding() as item:
                wire_body_overlaps.append(
                    WireThroughSymbolBody(
                        reference=item.reference,
                        symbol_library_id=item.symbol_library_id,
                        symbol_uuid=item.symbol_uuid,
                        wire_uuid=item.wire_uuid,
                        body_box_mm=item.body_box_mm,
                        overlap_start_mm=item.overlap_start_mm,
                        overlap_end_mm=item.overlap_end_mm,
                        overlap_length_mm=item.overlap_length_mm,
                        pin_endpoint_matches=tuple(
                            WireBodyPinEndpointMatch(
                                pin_number=match.pin_number,
                                pin_name=match.pin_name,
                                pin_uuid=match.pin_uuid,
                                endpoint_mm=match.endpoint_mm,
                            )
                            for match in item.pin_endpoint_matches
                        ),
                        sheet_instance_path=item.sheet_instance_path,
                    )
                )

    return SchematicGeometryScan(
        status=source.scan_status,
        source_path=source.source_path,
        source_sha256=source.source_sha256,
        source_tree_sha256=source.source_tree_sha256,
        kicad_version=source.kicad_version,
        schematic_version=source.schematic_version,
        findings=tuple(pin_line),
        pin_tip_on_wire_interiors=tuple(pin_interior),
        wire_endpoints_near_pin_tips=tuple(near_pin),
        labels_near_wire_endpoints=tuple(labels),
        unmarked_wire_crossings=tuple(crossings),
        unmarked_t_junctions=tuple(t_junctions),
        coincident_text_anchors=tuple(coincident_text),
        free_text_overlaps=tuple(text_overlaps),
        free_text_wire_overlaps=tuple(text_wire_overlaps),
        free_text_symbol_body_overlaps=tuple(text_body_overlaps),
        wires_through_symbol_bodies=tuple(wire_body_overlaps),
        source_bindings=tuple(
            ScanSourceBinding(
                source_path=item.source_path,
                source_sha256=item.source_sha256,
                sheet_instance_path=item.sheet_instance_path,
                sheet_path=item.sheet_path,
            )
            for item in source.source_bindings
        ),
    )


def _capture_finding(
    finding: SchematicGeometryScanFinding,
) -> SchematicGeometryReportFinding:
    """Convert one scanner record to its discriminated, lossless report row."""
    match finding:
        case WireEndOnPinLine() as item:
            return SchematicWireEndOnPinLineReportFinding(
                rule_id="schematic.wire_end_on_pin_line",
                sheet_instance_path=item.sheet_instance_path,
                reference=item.reference,
                symbol_library_id=item.symbol_library_id,
                symbol_uuid=item.symbol_uuid,
                pin_number=item.pin_number,
                pin_name=item.pin_name,
                pin_uuid=item.pin_uuid,
                pin_tip_mm=item.pin_tip_mm,
                pin_body_end_mm=item.pin_body_end_mm,
                wire_uuid=item.wire_uuid,
                wire_endpoint_mm=item.wire_endpoint_mm,
                distance_to_pin_tip_mm=item.distance_to_pin_tip_mm,
                distance_along_pin_mm=item.distance_along_pin_mm,
            )
        case PinTipOnWireInterior() as item:
            return SchematicPinTipOnWireInteriorReportFinding(
                rule_id="schematic.pin_tip_on_wire_interior",
                sheet_instance_path=item.sheet_instance_path,
                reference=item.reference,
                symbol_library_id=item.symbol_library_id,
                symbol_uuid=item.symbol_uuid,
                pin_number=item.pin_number,
                pin_name=item.pin_name,
                pin_uuid=item.pin_uuid,
                pin_tip_mm=item.pin_tip_mm,
                wire_uuid=item.wire_uuid,
                wire_segment_start_mm=item.wire_segment_start_mm,
                wire_segment_end_mm=item.wire_segment_end_mm,
                distance_to_wire_mm=item.distance_to_wire_mm,
            )
        case WireEndpointNearPinTip() as item:
            return SchematicWireEndpointNearPinTipReportFinding(
                rule_id="schematic.wire_endpoint_near_pin_tip",
                sheet_instance_path=item.sheet_instance_path,
                reference=item.reference,
                symbol_library_id=item.symbol_library_id,
                symbol_uuid=item.symbol_uuid,
                pin_number=item.pin_number,
                pin_name=item.pin_name,
                pin_uuid=item.pin_uuid,
                pin_tip_mm=item.pin_tip_mm,
                wire_uuid=item.wire_uuid,
                wire_endpoint_mm=item.wire_endpoint_mm,
                distance_to_pin_tip_mm=item.distance_to_pin_tip_mm,
            )
        case LabelNearWireEndpoint() as item:
            return SchematicLabelNearWireEndpointReportFinding(
                rule_id="schematic.label_near_wire_endpoint",
                sheet_instance_path=item.sheet_instance_path,
                label_kind=item.label_kind,
                text=item.text,
                label_uuid=item.label_uuid,
                anchor_mm=item.anchor_mm,
                candidates=tuple(
                    SchematicGeometryLabelWireEndpoint(
                        wire_uuid=candidate.wire_uuid,
                        wire_endpoint_mm=candidate.wire_endpoint_mm,
                        distance_mm=candidate.distance_mm,
                    )
                    for candidate in item.candidates
                ),
            )
        case UnmarkedWireCrossing() as item:
            return SchematicUnmarkedWireCrossingReportFinding(
                rule_id="schematic.unmarked_wire_crossing",
                sheet_instance_path=item.sheet_instance_path,
                wire_uuids=item.wire_uuids,
                crossing_mm=item.crossing_mm,
            )
        case UnmarkedTJunction() as item:
            return SchematicUnmarkedTJunctionReportFinding(
                rule_id="schematic.unmarked_t_junction",
                sheet_instance_path=item.sheet_instance_path,
                endpoint_wire_uuid=item.endpoint_wire_uuid,
                interior_wire_uuid=item.interior_wire_uuid,
                junction_mm=item.junction_mm,
            )
        case CoincidentTextAnchors() as item:
            return SchematicCoincidentTextAnchorsReportFinding(
                rule_id="schematic.coincident_text_anchors",
                sheet_instance_path=item.sheet_instance_path,
                first_text=item.first_text,
                first_uuid=item.first_uuid,
                second_text=item.second_text,
                second_uuid=item.second_uuid,
                anchor_mm=item.anchor_mm,
            )
        case FreeTextOverlap() as item:
            return SchematicFreeTextOverlapReportFinding(
                rule_id="schematic.free_text_overlap",
                sheet_instance_path=item.sheet_instance_path,
                first_text=item.first_text,
                first_uuid=item.first_uuid,
                first_box_mm=item.first_box_mm,
                second_text=item.second_text,
                second_uuid=item.second_uuid,
                second_box_mm=item.second_box_mm,
                overlap_box_mm=item.overlap_box_mm,
            )
        case FreeTextWireOverlap() as item:
            return SchematicFreeTextWireOverlapReportFinding(
                rule_id="schematic.free_text_over_wire",
                sheet_instance_path=item.sheet_instance_path,
                text=item.text,
                text_uuid=item.text_uuid,
                text_box_mm=item.text_box_mm,
                wire_uuid=item.wire_uuid,
                wire_segment_start_mm=item.wire_segment_start_mm,
                wire_segment_end_mm=item.wire_segment_end_mm,
                overlap_length_mm=item.overlap_length_mm,
            )
        case FreeTextSymbolBodyOverlap() as item:
            return SchematicFreeTextSymbolBodyOverlapReportFinding(
                rule_id="schematic.free_text_over_symbol_body",
                sheet_instance_path=item.sheet_instance_path,
                text=item.text,
                text_uuid=item.text_uuid,
                text_box_mm=item.text_box_mm,
                reference=item.reference,
                symbol_library_id=item.symbol_library_id,
                symbol_uuid=item.symbol_uuid,
                body_box_mm=item.body_box_mm,
                overlap_box_mm=item.overlap_box_mm,
                overlap_area_mm2=item.overlap_area_mm2,
            )
        case WireThroughSymbolBody() as item:
            return SchematicWireThroughSymbolBodyReportFinding(
                rule_id="schematic.wire_through_symbol_body",
                sheet_instance_path=item.sheet_instance_path,
                reference=item.reference,
                symbol_library_id=item.symbol_library_id,
                symbol_uuid=item.symbol_uuid,
                wire_uuid=item.wire_uuid,
                body_box_mm=item.body_box_mm,
                overlap_start_mm=item.overlap_start_mm,
                overlap_end_mm=item.overlap_end_mm,
                overlap_length_mm=item.overlap_length_mm,
                pin_endpoint_matches=tuple(
                    SchematicGeometryWirePinEndpoint(
                        pin_number=pin.pin_number,
                        pin_name=pin.pin_name,
                        pin_uuid=pin.pin_uuid,
                        endpoint_mm=pin.endpoint_mm,
                    )
                    for pin in item.pin_endpoint_matches
                ),
            )
    raise TypeError(f"Unsupported schematic geometry observation: {type(finding).__name__}")
