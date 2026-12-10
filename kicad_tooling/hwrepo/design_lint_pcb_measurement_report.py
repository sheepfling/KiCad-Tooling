"""Render typed PCB measurement coverage sections."""

from __future__ import annotations

from .pcb_decoupling_models import PcbDecouplingCoverageReport
from .pcb_protection_path_models import PcbProtectionPathCoverageReport
from .pcb_reference_plane_models import PcbReferencePlaneCoverageReport
from .pcb_switching_loop_models import PcbSwitchingLoopCoverageReport
from .pcb_track_width_models import PcbTrackWidthCoverageReport


def _format_polygon_area_mm2(area_twice_nm2: int | None) -> str:
    if area_twice_nm2 is None:
        return "unavailable"
    millionths = (area_twice_nm2 + 1_000_000) // 2_000_000
    return f"{millionths // 1_000_000}.{millionths % 1_000_000:06d} mm^2"


def pcb_decoupling_report_lines(coverage: PcbDecouplingCoverageReport) -> list[str]:
    """Render the typed decoupling coverage record."""
    lines: list[str] = []
    lines.append(
        f"PCB decoupling coverage: {coverage.status} (mode: {coverage.mode or 'not configured'})"
    )

    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )

    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {coverage.snapshot_path} (SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; IC supply {entry.ic_supply_pad}; "
            f"selected capacitors {', '.join(entry.selected_capacitors) or 'none'}"
        )
        for candidate in entry.candidates:
            distance = (
                "unavailable"
                if candidate.distance_nm is None
                else f"{candidate.distance_nm // 1000}.{candidate.distance_nm % 1000:03d} um"
            )
            lines.append(
                f"    {candidate.reference}: {distance}; "
                f"eligible={'yes' if candidate.eligible else 'no'}"
            )

    if coverage.issue is not None:
        lines.append(f"  Issue: {coverage.issue}")
    return lines


def pcb_protection_path_report_lines(coverage: PcbProtectionPathCoverageReport) -> list[str]:
    """Render the typed protection path coverage record."""
    lines: list[str] = []
    lines.append(
        f"PCB protection-path coverage: {coverage.status} "
        f"(mode: {coverage.mode or 'not configured'})"
    )

    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )

    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {coverage.snapshot_path} "
            f"(SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        distance = (
            "unavailable"
            if entry.connector_to_protection_distance_nm is None
            else f"{entry.connector_to_protection_distance_nm} nm"
        )
        via_measurement = (
            "not configured"
            if entry.reference_vias_within_radius is None
            else f"{entry.reference_vias_within_radius} within {entry.reference_via_radius_um} um"
        )
        lines.append(
            f"  {entry.id}: {entry.status}; {entry.connector_signal_pad} to "
            f"{entry.protection_signal_pad} {distance}; reference pad "
            f"{entry.protection_reference_pad}, connected vias "
            f"{entry.connected_reference_via_count}, radius count {via_measurement}"
        )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if coverage.issue is not None:
        lines.append(f"  Issue: {coverage.issue}")
    return lines


def pcb_track_width_report_lines(coverage: PcbTrackWidthCoverageReport) -> list[str]:
    """Render the typed track width coverage record."""
    lines: list[str] = []
    lines.append(
        f"PCB track-width coverage: {coverage.status} (mode: {coverage.mode or 'not configured'})"
    )

    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )

    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {coverage.snapshot_path} "
            f"(SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; net {entry.net}; minimum {entry.minimum_width_um} um"
        )
        for item in entry.tracks:
            width = f"{item.width_nm // 1000}.{item.width_nm % 1000:03d} um"
            state = "below minimum" if item.below_minimum else "meets minimum"
            lines.append(
                f"    {item.track_uuid} {item.layer}: {width}; {state}; "
                f"start {item.start_nm[0]},{item.start_nm[1]} nm; "
                f"end {item.end_nm[0]},{item.end_nm[1]} nm"
            )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if coverage.issue is not None:
        lines.append(f"  Issue: {coverage.issue}")
    return lines


def pcb_reference_plane_report_lines(coverage: PcbReferencePlaneCoverageReport) -> list[str]:
    """Render the typed reference plane coverage record."""
    lines: list[str] = []
    lines.append(
        f"PCB reference-plane coverage: {coverage.status} "
        f"(mode: {coverage.mode or 'not configured'})"
    )

    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )

    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {coverage.snapshot_path} "
            f"(SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; {entry.signal_net} on "
            f"{', '.join(entry.signal_layers)}; reference {entry.reference_net}; "
            f"minimum centerline coverage {entry.minimum_referenced_fraction}; "
            f"minimum track length {entry.minimum_track_length_um} um; "
            "short-track review "
            f"{'enabled' if entry.review_excluded_short_tracks else 'disabled'}; "
            "centered endpoint-via clearance exclusion "
            f"{'enabled' if entry.exclude_centered_endpoint_via_clearances else 'disabled'}"
        )
        for item in entry.tracks:
            fraction = f"{item.covered_fraction_numerator}/{item.covered_fraction_denominator}"
            state = "below minimum" if item.below_minimum else "meets minimum"
            lines.append(
                f"    {item.track_uuid}: {item.signal_layer} over {item.reference_layer}; "
                f"centerline coverage {fraction}; {state}; zones "
                f"{', '.join(item.reference_zone_uuids) or 'none'}"
            )
        if entry.excluded_short_track_uuids:
            lines.append(
                "    Excluded tracks below minimum length: "
                + ", ".join(entry.excluded_short_track_uuids)
            )
        for item in entry.tracks:
            if item.excluded_endpoint_via_clearance_via_ids:
                lines.append(
                    f"    Centered endpoint-via clearances excluded for: "
                    f"{', '.join(item.excluded_endpoint_via_clearance_via_ids)}"
                )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if coverage.issue is not None:
        lines.append(f"  Issue: {coverage.issue}")
    return lines


def pcb_switching_loop_report_lines(coverage: PcbSwitchingLoopCoverageReport) -> list[str]:
    """Render the typed switching loop coverage record."""
    lines: list[str] = []
    lines.append(
        f"PCB switching-loop coverage: {coverage.status} "
        f"(mode: {coverage.mode or 'not configured'})"
    )

    if coverage.board_path is not None:
        lines.append(
            f"  Board: {coverage.board_path} (SHA-256 {coverage.board_sha256 or 'unavailable'})"
        )

    if coverage.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {coverage.snapshot_path} "
            f"(SHA-256 {coverage.snapshot_sha256 or 'unavailable'})"
        )

    for entry in coverage.entries:
        area = _format_polygon_area_mm2(entry.loop_area_twice_nm2)
        limit = (
            "not configured" if entry.maximum_area_um2 is None else f"{entry.maximum_area_um2} um^2"
        )
        lines.append(
            f"  {entry.id}: {entry.status}; pad-center polygon {area}; limit {limit}; "
            f"return plane {entry.return_net} on {entry.return_plane_layer}: "
            f"{entry.return_plane_status}; trace-route coverage {entry.route_status}"
        )
        if entry.return_zone_uuid is not None:
            lines.append(
                f"    Filled zone {entry.return_zone_uuid}, island {entry.return_island_index}"
            )
        for route_edge in entry.route_edges:
            length = "unavailable" if route_edge.length_nm is None else f"{route_edge.length_nm} nm"
            tracks = ", ".join(route_edge.track_uuids) or "none"
            detail = (
                f"    Route edge {route_edge.edge_index} {route_edge.from_pad} to "
                f"{route_edge.to_pad}: {route_edge.kind} {route_edge.status}; "
                f"length {length}; tracks {tracks}"
            )
            if route_edge.plane_zone_uuid is not None:
                contour_area = (
                    "unavailable"
                    if route_edge.plane_island_area_twice_nm2 is None
                    else f"{route_edge.plane_island_area_twice_nm2} nm^2"
                )
                detail += (
                    f"; filled zone {route_edge.plane_zone_uuid}, "
                    f"island {route_edge.plane_island_index}; contour doubled area {contour_area}"
                )
            if route_edge.issue is not None:
                detail += f"; {route_edge.issue}"
            lines.append(detail)
        for issue in entry.issues:
            lines.append(f"    Review: {issue}")

    if coverage.issue is not None:
        lines.append(f"  Coverage issue: {coverage.issue}")
    return lines


def pcb_measurement_report_lines(
    *,
    decoupling: PcbDecouplingCoverageReport,
    protection_path: PcbProtectionPathCoverageReport,
    track_width: PcbTrackWidthCoverageReport,
    reference_plane: PcbReferencePlaneCoverageReport,
    switching_loop: PcbSwitchingLoopCoverageReport,
) -> list[str]:
    """Compose the measurement-owned report sections in their stable order."""
    lines: list[str] = []
    lines.extend(pcb_decoupling_report_lines(decoupling))
    lines.extend(pcb_protection_path_report_lines(protection_path))
    lines.extend(pcb_track_width_report_lines(track_width))
    lines.extend(pcb_reference_plane_report_lines(reference_plane))
    lines.extend(pcb_switching_loop_report_lines(switching_loop))
    return lines
