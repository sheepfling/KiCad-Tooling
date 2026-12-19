"""Compare net-class drill defaults with matching board floors."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_drill_floor import netclass_drills_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_via_drill_below_minimum"),
]


def _document(classes: Sequence[Mapping[str, object]]) -> str:
    return json.dumps(
        {
            "net_settings": {"classes": classes},
            "board": {
                "design_settings": {
                    "rules": {
                        "min_through_hole_diameter": 0.3,
                        "min_microvia_drill": 0.1,
                    }
                }
            },
        }
    )


def test_drills_below_matching_floors_are_reviewed() -> None:
    result = netclass_drills_below_floor(
        _document(
            [
                {"name": "Power", "via_drill": 0.2, "microvia_drill": 0.08},
            ]
        )
    )
    assert [(item.via_kind, item.drill_nm, item.minimum_nm) for item in result] == [
        ("through", 200_000, 300_000),
        ("micro", 80_000, 100_000),
    ]


def test_equal_above_and_unset_drills_are_controls() -> None:
    assert not netclass_drills_below_floor(
        _document(
            [
                {"name": "A", "via_drill": 0.3, "microvia_drill": 0.1},
                {"name": "B", "via_drill": 0.4, "microvia_drill": 0.2},
                {"name": "C", "via_drill": 0},
            ]
        )
    )


def test_drill_order_is_stable() -> None:
    classes = [{"name": "B", "via_drill": 0.2}, {"name": "A", "microvia_drill": 0.05}]
    assert netclass_drills_below_floor(_document(classes)) == netclass_drills_below_floor(
        _document(classes[::-1])
    )
