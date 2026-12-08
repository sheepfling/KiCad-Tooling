"""Deterministic comparison for project-required board-only PCB references."""

from __future__ import annotations

import hashlib
import json

from .netlist_contract_models import NetlistContract
from .pcb_connectivity_snapshot import PcbConnectivitySnapshot
from .pcb_required_board_only_hole_checks import compare_required_board_only_hole_geometry
from .pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReferenceMap,
    PcbRequiredBoardOnlyReferenceMismatch,
    PcbRequiredBoardOnlyReferenceViolation,
)

SUPPORTED_SNAPSHOT_SCHEMAS = frozenset(str(version) for version in range(12, 27))


def compare_required_board_only_references(
    requirements: PcbRequiredBoardOnlyReferenceMap,
    netlist: NetlistContract,
    snapshot: PcbConnectivitySnapshot,
) -> tuple[PcbRequiredBoardOnlyReferenceMismatch, ...]:
    """Require each exact mapped reference on the board and absent from the schematic."""
    if snapshot.schema_version not in SUPPORTED_SNAPSHOT_SCHEMAS:
        raise ValueError("Required board-only references need native footprint snapshot schema 12+")

    schematic: dict[str, str] = {}
    for reference, component in netlist.components.items():
        key = reference.casefold()
        if key in schematic:
            raise ValueError("Native netlist has duplicate case-insensitive component references")
        schematic[key] = component.footprint.strip()

    board: dict[str, str] = {}
    for item in snapshot.footprints:
        key = item.reference.casefold()
        if key in board:
            raise ValueError("Native PCB has duplicate case-insensitive footprint references")
        board[key] = item.footprint.strip()

    mismatches: list[PcbRequiredBoardOnlyReferenceMismatch] = []
    for requirement in requirements.requirements:
        key = requirement.reference.casefold()
        schematic_footprint = schematic.get(key)
        board_footprint = board.get(key)
        violations: list[PcbRequiredBoardOnlyReferenceViolation] = []
        if schematic_footprint is not None:
            violations.append("schematic_reference_present")
        if board_footprint is None:
            violations.append("board_reference_missing")
        elif board_footprint.casefold() != requirement.footprint.casefold():
            violations.append("board_footprint_mismatch")
        hole_mismatches = compare_required_board_only_hole_geometry(requirement, snapshot)
        if hole_mismatches:
            violations.append("required_hole_geometry_mismatch")
        if violations:
            mismatches.append(
                PcbRequiredBoardOnlyReferenceMismatch(
                    reference=requirement.reference,
                    basis=requirement.basis,
                    expected_footprint=requirement.footprint,
                    schematic_footprint=schematic_footprint,
                    board_footprint=board_footprint,
                    violations=tuple(violations),
                    hole_mismatches=hole_mismatches,
                )
            )
    return tuple(sorted(mismatches, key=lambda item: item.reference.casefold()))


def required_board_only_reference_map_sha256(
    requirements: PcbRequiredBoardOnlyReferenceMap,
) -> str:
    """Hash a map independent of requirement ordering for stable review evidence."""
    requirements_by_reference = sorted(
        requirements.requirements, key=lambda item: item.reference.casefold()
    )
    canonical_requirements: list[dict[str, object]] = []
    for item in requirements_by_reference:
        hole_records: list[dict[str, object]] = []
        for hole in sorted(item.holes, key=lambda hole: hole.id.casefold()):
            record: dict[str, object] = {
                "id": hole.id,
                "center_nm": hole.center_nm,
                "position_tolerance_nm": hole.position_tolerance_nm,
                "drill_diameter_nm": hole.drill_diameter_nm,
                "drill_tolerance_nm": hole.drill_tolerance_nm,
            }
            if hole.shape == "obround":
                assert hole.centerline_endpoints_nm is not None
                record.update(
                    {
                        "shape": "obround",
                        "centerline_endpoints_nm": tuple(sorted(hole.centerline_endpoints_nm)),
                        "centerline_tolerance_nm": hole.centerline_tolerance_nm,
                        "drill_width_nm": hole.drill_width_nm,
                        "drill_width_tolerance_nm": hole.drill_width_tolerance_nm,
                    }
                )
            hole_records.append(record)
        requirement_record: dict[str, object] = {
            "reference": item.reference,
            "footprint": item.footprint,
            "basis": item.basis,
            "holes": hole_records,
        }
        if item.npth_board_edge_clearance_rule_name is not None:
            requirement_record.update(
                {
                    "npth_board_edge_clearance_rule_name": (
                        item.npth_board_edge_clearance_rule_name
                    ),
                    "npth_board_edge_clearance_minimum_nm": (
                        item.npth_board_edge_clearance_minimum_nm
                    ),
                }
            )
        if item.npth_board_copper_clearance_rule_name is not None:
            requirement_record.update(
                {
                    "npth_board_copper_clearance_rule_name": (
                        item.npth_board_copper_clearance_rule_name
                    ),
                    "npth_board_copper_clearance_minimum_nm": (
                        item.npth_board_copper_clearance_minimum_nm
                    ),
                }
            )
        canonical_requirements.append(requirement_record)
    payload = {
        "schema_version": requirements.schema_version,
        "basis": requirements.basis,
        "requirements": canonical_requirements,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
