"""Small synthetic contracts shared by board-only NPTH clearance suites."""

from __future__ import annotations

from typing import Literal

from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)

ClearanceTarget = Literal["Edge.Cuts", "*.Cu"]


def board_only_clearance_requirement(
    reference: str,
    *,
    target: ClearanceTarget,
    rule_name: str,
    minimum_nm: int,
) -> PcbRequiredBoardOnlyReference:
    """Build one exact synthetic reference requirement for a clearance target."""
    values: dict[str, str | int | None] = {
        "npth_board_edge_clearance_rule_name": None,
        "npth_board_edge_clearance_minimum_nm": None,
        "npth_board_copper_clearance_rule_name": None,
        "npth_board_copper_clearance_minimum_nm": None,
    }
    suffix = "edge" if target == "Edge.Cuts" else "copper"
    values[f"npth_board_{suffix}_clearance_rule_name"] = rule_name
    values[f"npth_board_{suffix}_clearance_minimum_nm"] = minimum_nm
    return PcbRequiredBoardOnlyReference(
        reference=reference,
        footprint="Synthetic:Mount_Hole",
        basis=f"Synthetic drawing specifies NPTH {suffix} clearance",
        holes=(
            PcbRequiredBoardOnlyHoleGeometry(
                id="mount-hole",
                center_nm=(2_100_000, 25_000_000),
                drill_diameter_nm=3_200_000,
            ),
        ),
        **values,
    )


def board_only_clearance_map(
    schema_version: Literal["4", "5"],
    *requirements: PcbRequiredBoardOnlyReference,
) -> PcbRequiredBoardOnlyReferenceMap:
    """Build a reviewed synthetic map for exact native hole-clearance tests."""
    return PcbRequiredBoardOnlyReferenceMap(
        schema_version=schema_version,
        basis="Reviewed synthetic hole drawing",
        requirements=requirements,
    )


def board_only_clearance_rule(
    reference: str,
    *,
    target: ClearanceTarget,
    name: str,
    minimum: str,
    severity: str | None,
    condition: str | None,
    constraint: str,
) -> str:
    """Build one exact native custom rule for the selected hole target."""
    severity_clause = "" if severity is None else f"(severity {severity})"
    condition_text = condition or f"A.Reference == '{reference}' && B.Layer == '{target}'"
    return (
        "(version 1)\n"
        f'(rule "{name}"\n'
        f"  {severity_clause}\n"
        f"  (constraint {constraint} (min {minimum}))\n"
        f'  (condition "{condition_text}"))'
    )
