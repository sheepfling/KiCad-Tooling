"""Typed native snapshot builders shared by required board-only hole tests."""

from __future__ import annotations

import json

from kicad_tooling.hwrepo.pcb_connectivity_holes import PcbDrillHoleObservation
from kicad_tooling.hwrepo.pcb_connectivity_snapshot import PcbConnectivitySnapshot
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyHoleGeometry,
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_component_inventory import snapshot

FOOTPRINT = "Synthetic:Mount_Hole"
CENTER = (40_000_000, 30_000_000)
DRILL_NM = 3_200_000


def hole(
    *,
    identity: str = "pad:11111111-1111-4111-8111-111111111111",
    center_nm: tuple[int, int] = CENTER,
    drill_nm: int = DRILL_NM,
    non_plated: bool = True,
) -> PcbDrillHoleObservation:
    return PcbDrillHoleObservation(
        id=identity,
        kind="pad",
        pad_uuid=identity.removeprefix("pad:"),
        footprint_reference="H1",
        footprint=FOOTPRINT,
        position_nm=center_nm,
        drill_size_nm=(drill_nm, drill_nm),
        shape="circle",
        non_plated=non_plated,
        surfaces=("front", "back"),
    )


def requirement(
    *,
    center_nm: tuple[int, int] = CENTER,
    position_tolerance_nm: int = 50_000,
    drill_nm: int = DRILL_NM,
    drill_tolerance_nm: int = 25_000,
    identity: str = "mount-1",
) -> PcbRequiredBoardOnlyReferenceMap:
    return PcbRequiredBoardOnlyReferenceMap(
        schema_version="2",
        basis="synthetic mechanical drawing with explicit board coordinates",
        requirements=(
            PcbRequiredBoardOnlyReference(
                reference="H1",
                footprint=FOOTPRINT,
                basis="required base-board NPTH",
                holes=(
                    PcbRequiredBoardOnlyHoleGeometry(
                        id=identity,
                        center_nm=center_nm,
                        position_tolerance_nm=position_tolerance_nm,
                        drill_diameter_nm=drill_nm,
                        drill_tolerance_nm=drill_tolerance_nm,
                    ),
                ),
            ),
        ),
    )


def hole_snapshot(
    *holes: PcbDrillHoleObservation,
    schema_version: str = "25",
) -> PcbConnectivitySnapshot:
    """Build a small source-shaped snapshot with the exact requested hole schema."""
    base = snapshot(
        "H1",
        schema_version="22",
        footprint_by_reference={"H1": FOOTPRINT},
    )
    payload = base.model_dump(mode="json")
    payload["schema_version"] = schema_version
    payload["board_thickness_nm"] = 1_600_000
    payload["drill_holes"] = [item.model_dump(mode="json", exclude_none=True) for item in holes]
    payload["via_pad_overlaps"] = []
    return PcbConnectivitySnapshot.model_validate_json(json.dumps(payload), strict=True)
