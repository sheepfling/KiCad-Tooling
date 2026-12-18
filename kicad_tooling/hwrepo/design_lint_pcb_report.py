"""Format source-bound PCB lint coverage evidence."""

from __future__ import annotations

from .design_lint_pcb_board_only_report import board_only_footprint_report_lines
from .design_lint_pcb_drc_report import pcb_drc_rule_coverage_report_lines
from .design_lint_pcb_required_fitted_reference_report import (
    required_fitted_reference_report_lines,
)
from .design_lint_report_models import DesignLintReport


def _format_polygon_area_mm2(area_twice_nm2: int | None) -> str:
    if area_twice_nm2 is None:
        return "unavailable"
    millionths = (area_twice_nm2 + 1_000_000) // 2_000_000
    return f"{millionths // 1_000_000}.{millionths % 1_000_000:06d} mm^2"


def pcb_coverage_report_lines(report: DesignLintReport) -> list[str]:
    """Render PCB measurement, geometry, and native-rule coverage sections."""
    lines: list[str] = []
    decoupling = report.pcb_decoupling

    lines.append(
        f"PCB decoupling coverage: {decoupling.status} (mode: {decoupling.mode or 'not configured'})"
    )

    if decoupling.board_path is not None:
        lines.append(
            f"  Board: {decoupling.board_path} (SHA-256 {decoupling.board_sha256 or 'unavailable'})"
        )

    if decoupling.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {decoupling.snapshot_path} (SHA-256 {decoupling.snapshot_sha256 or 'unavailable'})"
        )

    for entry in decoupling.entries:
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

    if decoupling.issue is not None:
        lines.append(f"  Issue: {decoupling.issue}")

    protection_path = report.pcb_protection_path

    lines.append(
        f"PCB protection-path coverage: {protection_path.status} "
        f"(mode: {protection_path.mode or 'not configured'})"
    )

    if protection_path.board_path is not None:
        lines.append(
            f"  Board: {protection_path.board_path} "
            f"(SHA-256 {protection_path.board_sha256 or 'unavailable'})"
        )

    if protection_path.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {protection_path.snapshot_path} "
            f"(SHA-256 {protection_path.snapshot_sha256 or 'unavailable'})"
        )

    for entry in protection_path.entries:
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
            + (f", required layer {entry.reference_via_layer}" if entry.reference_via_layer else "")
        )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if protection_path.issue is not None:
        lines.append(f"  Issue: {protection_path.issue}")

    track_width = report.pcb_track_width

    lines.append(
        f"PCB track-width coverage: {track_width.status} "
        f"(mode: {track_width.mode or 'not configured'})"
    )

    if track_width.board_path is not None:
        lines.append(
            f"  Board: {track_width.board_path} "
            f"(SHA-256 {track_width.board_sha256 or 'unavailable'})"
        )

    if track_width.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {track_width.snapshot_path} "
            f"(SHA-256 {track_width.snapshot_sha256 or 'unavailable'})"
        )

    for entry in track_width.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; net {entry.net}; minimum {entry.minimum_width_um} um"
        )
        if entry.maximum_width_loss_nm is not None:
            lines.append(
                f"    Maximum width loss: {entry.maximum_width_loss_nm} nm; "
                f"basis: {entry.width_loss_basis}"
            )
        if entry.maximum_width_um is not None:
            lines.append(f"    Maximum width: {entry.maximum_width_um} um")
        if entry.maximum_width_gain_nm is not None:
            lines.append(
                f"    Maximum width gain: {entry.maximum_width_gain_nm} nm; "
                f"basis: {entry.width_gain_basis}"
            )
        for item in entry.tracks:
            width = f"{item.width_nm // 1000}.{item.width_nm % 1000:03d} um"
            state = "below minimum" if item.below_minimum else "meets minimum"
            if item.above_maximum:
                state = "above maximum"
            if entry.maximum_width_loss_nm is not None:
                state += f" at finished minimum {item.finished_minimum_width_nm} nm"
            if entry.maximum_width_um is not None:
                state += f"; finished maximum {item.finished_maximum_width_nm} nm"
            lines.append(
                f"    {item.track_uuid} {item.layer}: {width}; {state}; "
                f"start {item.start_nm[0]},{item.start_nm[1]} nm; "
                f"end {item.end_nm[0]},{item.end_nm[1]} nm"
            )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if track_width.issue is not None:
        lines.append(f"  Issue: {track_width.issue}")

    reference_plane = report.pcb_reference_plane

    lines.append(
        f"PCB reference-plane coverage: {reference_plane.status} "
        f"(mode: {reference_plane.mode or 'not configured'})"
    )

    if reference_plane.board_path is not None:
        lines.append(
            f"  Board: {reference_plane.board_path} "
            f"(SHA-256 {reference_plane.board_sha256 or 'unavailable'})"
        )

    if reference_plane.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {reference_plane.snapshot_path} "
            f"(SHA-256 {reference_plane.snapshot_sha256 or 'unavailable'})"
        )

    for entry in reference_plane.entries:
        lines.append(
            f"  {entry.id}: {entry.status}; {entry.signal_net} on "
            f"{', '.join(entry.signal_layers)}; reference {entry.reference_net}; "
            f"minimum centerline coverage {entry.minimum_referenced_fraction}; "
            f"minimum track length {entry.minimum_track_length_um} um; "
            "short-track review "
            f"{'enabled' if entry.review_excluded_short_tracks else 'disabled'}"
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
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if reference_plane.issue is not None:
        lines.append(f"  Issue: {reference_plane.issue}")

    switching_loop = report.pcb_switching_loop

    lines.append(
        f"PCB switching-loop coverage: {switching_loop.status} "
        f"(mode: {switching_loop.mode or 'not configured'})"
    )

    if switching_loop.board_path is not None:
        lines.append(
            f"  Board: {switching_loop.board_path} "
            f"(SHA-256 {switching_loop.board_sha256 or 'unavailable'})"
        )

    if switching_loop.snapshot_path is not None:
        lines.append(
            f"  Native geometry: {switching_loop.snapshot_path} "
            f"(SHA-256 {switching_loop.snapshot_sha256 or 'unavailable'})"
        )

    for entry in switching_loop.entries:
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

    if switching_loop.issue is not None:
        lines.append(f"  Coverage issue: {switching_loop.issue}")

    lines.extend(pcb_drc_rule_coverage_report_lines(report))

    keepouts = report.pcb_keepout_coverage

    lines.append(
        f"PCB keepout intent coverage: {keepouts.status} "
        f"(mode: {keepouts.mode or 'not configured'})"
    )

    if keepouts.board_path is not None:
        lines.append(
            f"  Board: {keepouts.board_path} (SHA-256 {keepouts.board_sha256 or 'unavailable'})"
        )

    if keepouts.snapshot_path is not None:
        lines.append(
            f"  Native PCB snapshot: {keepouts.snapshot_path} "
            f"(SHA-256 {keepouts.snapshot_sha256 or 'unavailable'})"
        )

    for entry in keepouts.entries:
        observed_geometry = entry.observed_geometry_sha256 or "unavailable"
        observed_layers = ", ".join(entry.observed_layers) or "none"
        lines.append(
            f"  {entry.id} ({entry.name}): {entry.status}; "
            f"geometry {observed_geometry}; layers {observed_layers}"
        )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if keepouts.issue is not None:
        lines.append(f"  Coverage issue: {keepouts.issue}")

    rf_antennas = report.pcb_rf_module_antenna_coverage

    lines.append(
        f"PCB RF module antenna coverage: {rf_antennas.status} "
        f"(mode: {rf_antennas.mode or 'not configured'})"
    )

    if rf_antennas.board_path is not None:
        lines.append(
            f"  Board: {rf_antennas.board_path} "
            f"(SHA-256 {rf_antennas.board_sha256 or 'unavailable'})"
        )

    if rf_antennas.snapshot_path is not None:
        lines.append(
            f"  Native PCB snapshot: {rf_antennas.snapshot_path} "
            f"(SHA-256 {rf_antennas.snapshot_sha256 or 'unavailable'})"
        )

    for entry in rf_antennas.entries:
        lines.append(
            f"  {entry.reference} ({entry.disposition}): {entry.status}; "
            f"symbol {entry.observed_symbol or 'unknown'}; "
            f"schematic footprint {entry.observed_schematic_footprint or 'unknown'}; "
            f"board footprint {entry.observed_board_footprint or 'unknown'}"
        )
        if entry.rf_feed_pad is not None:
            lines.append(
                f"    RF feed: {entry.rf_feed_pad}; expected "
                f"{entry.expected_rf_feed_net or 'none'}; schematic "
                f"{', '.join(entry.observed_schematic_rf_feed_nets) or 'unconnected'}; "
                f"board {entry.observed_board_rf_feed_net or 'unconnected'}"
            )
        if entry.expected_keepout_name is not None:
            lines.append(
                f"    Keepout {entry.expected_keepout_name}: expected geometry "
                f"{entry.expected_geometry_sha256 or 'unavailable'}; observed "
                f"{entry.observed_geometry_sha256 or 'unavailable'}"
            )
        for issue in entry.issues:
            lines.append(f"    Coverage issue: {issue}")

    if rf_antennas.issue is not None:
        lines.append(f"  Coverage issue: {rf_antennas.issue}")

    touch_clearance = report.pcb_touch_pad_clearance_coverage
    if touch_clearance.status != "NOT_REQUESTED":
        lines.append(
            f"PCB touch-pad reference clearance: {touch_clearance.status} "
            f"(mode: {touch_clearance.mode or 'not configured'})"
        )
        if touch_clearance.board_path is not None:
            lines.append(
                f"  Board: {touch_clearance.board_path} "
                f"(SHA-256 {touch_clearance.board_sha256 or 'unavailable'})"
            )
        if touch_clearance.snapshot_path is not None:
            lines.append(
                f"  Native PCB snapshot: {touch_clearance.snapshot_path} "
                f"(SHA-256 {touch_clearance.snapshot_sha256 or 'unavailable'})"
            )
        for entry in touch_clearance.entries:
            measured = (
                "unavailable"
                if entry.measured_clearance_nm is None
                else f"{entry.measured_clearance_nm} nm"
            )
            lines.append(
                f"  {entry.pad} to {entry.reference_net} on {entry.layer}: {entry.status}; "
                f"schematic net {entry.schematic_pad_net or 'unassigned'}; "
                f"board net {entry.observed_pad_net or 'unassigned'}; "
                f"measured {measured}; minimum {entry.minimum_clearance_nm} nm"
            )
            for issue in entry.issues:
                lines.append(f"    Coverage issue: {issue}")
        if touch_clearance.issue is not None:
            lines.append(f"  Coverage issue: {touch_clearance.issue}")

    thermal_via = report.pcb_thermal_via_coverage
    if thermal_via.status != "NOT_REQUESTED":
        lines.append(
            f"PCB authored thermal-via coverage: {thermal_via.status} "
            f"(mode: {thermal_via.mode or 'not configured'})"
        )
        if thermal_via.board_path is not None:
            lines.append(
                f"  Board: {thermal_via.board_path} "
                f"(SHA-256 {thermal_via.board_sha256 or 'unavailable'})"
            )
        if thermal_via.snapshot_path is not None:
            lines.append(
                f"  Native PCB snapshot: {thermal_via.snapshot_path} "
                f"(SHA-256 {thermal_via.snapshot_sha256 or 'unavailable'})"
            )
        for entry in thermal_via.entries:
            lines.append(
                f"  {entry.id}: {entry.pad} on {entry.expected_net}; {entry.status}; "
                f"{entry.connected_via_count}/{entry.minimum_connected_through_vias} connected "
                f"through-vias within {entry.radius_um} um"
            )
            for via in entry.vias:
                lines.append(
                    f"    Via {via.id}: {via.disposition}; {via.kind}; "
                    f"{via.start_layer} to {via.end_layer}; {via.distance_nm} nm; "
                    f"multiplicity {via.multiplicity}"
                )
            for issue in entry.issues:
                lines.append(f"    Coverage issue: {issue}")
        if thermal_via.issue is not None:
            lines.append(f"  Coverage issue: {thermal_via.issue}")

    inventory = report.pcb_component_inventory
    if inventory.status != "NOT_APPLICABLE":
        lines.append(
            f"PCB schematic component inventory: {inventory.status} "
            f"(mode: {inventory.mode or 'not configured'})"
        )
        if inventory.board_path is not None:
            lines.append(
                f"  Board: {inventory.board_path} "
                f"(SHA-256 {inventory.board_sha256 or 'unavailable'})"
            )
        if inventory.snapshot_path is not None:
            lines.append(
                f"  Native footprint inventory: {inventory.snapshot_path} "
                f"(SHA-256 {inventory.snapshot_sha256 or 'unavailable'}; "
                f"schema {inventory.snapshot_schema or 'unknown'}; "
                f"KiCad {inventory.kicad_version or 'unknown'})"
            )
        for item in inventory.missing_placements:
            lines.append(f"  Missing board footprint: {item.reference} ({item.assigned_footprint})")
        for item in inventory.footprint_mismatches:
            lines.append(
                f"  Footprint identity mismatch: {item.reference}; schematic "
                f"{item.assigned_footprint}; PCB {item.placed_footprint}"
            )
        if inventory.issue is not None:
            lines.append(f"  Coverage issue: {inventory.issue}")
    lines.extend(board_only_footprint_report_lines(inventory))
    lines.extend(required_fitted_reference_report_lines(inventory))
    return lines
