"""Board-only NPTH clearance map schema and hash contracts."""

from __future__ import annotations

import pytest

from kicad_tooling.hwrepo.pcb_required_board_only_reference_checks import (
    required_board_only_reference_map_sha256,
)
from kicad_tooling.hwrepo.pcb_required_board_only_reference_models import (
    PcbRequiredBoardOnlyReference,
    PcbRequiredBoardOnlyReferenceMap,
)
from tests.design_lint_fixtures.pcb_required_board_only_clearance import (
    board_only_clearance_map,
    board_only_clearance_requirement,
)

RULE_ID = "pcb.required_board_only_hole_copper_clearance"

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def requirement(
    reference: str = "H1",
    *,
    rule_name: str = "mount-hole-copper-minimum",
    minimum_nm: int = 500_000,
) -> PcbRequiredBoardOnlyReference:
    return board_only_clearance_requirement(
        reference,
        target="*.Cu",
        rule_name=rule_name,
        minimum_nm=minimum_nm,
    )


def requirement_map(
    *entries: PcbRequiredBoardOnlyReference,
) -> PcbRequiredBoardOnlyReferenceMap:
    return board_only_clearance_map("5", *(entries or (requirement(),)))


def test_schema_five_copper_requirement_is_complete_and_legacy_schema_four_stays_edge_only() -> (
    None
):
    copper = requirement()
    edge = board_only_clearance_requirement(
        "H2",
        target="Edge.Cuts",
        rule_name="mount-hole-edge-minimum",
        minimum_nm=1_000_000,
    )
    assert requirement_map(copper).schema_version == "5"
    assert requirement_map(edge).schema_version == "5"
    with pytest.raises(ValueError, match="schema version 5"):
        PcbRequiredBoardOnlyReferenceMap(schema_version="4", basis="legacy", requirements=(copper,))
    with pytest.raises(ValueError, match="both a native rule name and minimum"):
        PcbRequiredBoardOnlyReference(
            reference="H1",
            footprint="Synthetic:Mount_Hole",
            basis="incomplete requirement",
            holes=copper.holes,
            npth_board_copper_clearance_rule_name="incomplete",
        )
    with pytest.raises(ValueError, match="schema version 5"):
        PcbRequiredBoardOnlyReferenceMap(
            schema_version="5",
            basis="no clearance requirement",
            requirements=(
                copper.model_copy(
                    update={
                        "npth_board_copper_clearance_rule_name": None,
                        "npth_board_copper_clearance_minimum_nm": None,
                    }
                ),
            ),
        )


def test_schema_five_rejects_duplicate_edge_and_copper_rule_names() -> None:
    edge = board_only_clearance_requirement(
        "H2", target="Edge.Cuts", rule_name="same-rule", minimum_nm=1_000_000
    )

    with pytest.raises(ValueError, match="unique across targets"):
        requirement_map(edge, requirement(rule_name="SAME-RULE"))


def test_copper_rule_name_and_minimum_are_required_together() -> None:
    with pytest.raises(ValueError, match="both a native rule name and minimum"):
        PcbRequiredBoardOnlyReference(
            reference="H1",
            footprint="Synthetic:Mount_Hole",
            basis="incomplete copper requirement",
            holes=requirement().holes,
            npth_board_copper_clearance_minimum_nm=500_000,
        )


def test_schema_five_keeps_independent_edge_and_copper_targets() -> None:
    entry = requirement()
    combined = entry.model_copy(
        update={
            "npth_board_edge_clearance_rule_name": "mount-hole-edge-minimum",
            "npth_board_edge_clearance_minimum_nm": 1_000_000,
        }
    )

    assert requirement_map(combined).requirements[0].npth_board_copper_clearance_rule_name == (
        "mount-hole-copper-minimum"
    )


def test_clearance_map_digest_ignores_order_but_binds_copper_minimum() -> None:
    h1 = requirement("H1", rule_name="h1-copper-minimum")
    h2 = requirement("H2", rule_name="h2-copper-minimum", minimum_nm=750_000)
    ordered = requirement_map(h1, h2)
    reversed_map = requirement_map(h2, h1)
    changed = requirement_map(
        h1,
        h2.model_copy(update={"npth_board_copper_clearance_minimum_nm": 850_000}),
    )

    assert required_board_only_reference_map_sha256(ordered) == (
        required_board_only_reference_map_sha256(reversed_map)
    )
    assert required_board_only_reference_map_sha256(ordered) != (
        required_board_only_reference_map_sha256(changed)
    )
