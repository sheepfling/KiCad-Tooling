"""Render typed PCB layout coverage sections."""

from __future__ import annotations

from .pcb_keepout_models import PcbKeepoutCoverageReport
from .pcb_rf_antenna_models import PcbRfModuleAntennaCoverageReport
from .pcb_touch_pad_clearance_models import PcbTouchPadClearanceCoverageReport


def pcb_layout_report_lines(
    *,
    keepouts: PcbKeepoutCoverageReport,
    rf_antennas: PcbRfModuleAntennaCoverageReport,
    touch_clearance: PcbTouchPadClearanceCoverageReport,
) -> list[str]:
    lines: list[str] = []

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
    return lines
