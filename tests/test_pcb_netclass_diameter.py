"""Compare net-class via diameters with the board floor."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_via_diameter import netclass_via_diameters_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_via_diameter_below_minimum"),
]


def _document(classes: Sequence[Mapping[str, object]]) -> str:
    return json.dumps(
        {
            "net_settings": {"classes": classes},
            "board": {"design_settings": {"rules": {"min_via_diameter": 0.6}}},
        }
    )


def test_diameter_below_floor_is_reviewed() -> None:
    result = netclass_via_diameters_below_floor(_document([{"name": "Power", "via_diameter": 0.5}]))
    assert [(item.name, item.diameter_nm, item.minimum_nm) for item in result] == [
        ("Power", 500_000, 600_000)
    ]


def test_equal_above_and_unset_are_controls() -> None:
    assert not netclass_via_diameters_below_floor(
        _document(
            [
                {"name": "A", "via_diameter": 0.6},
                {"name": "B", "via_diameter": 0.8},
                {"name": "C", "via_diameter": 0},
                {"name": "D"},
            ]
        )
    )


def test_diameter_order_is_stable() -> None:
    classes = [{"name": "B", "via_diameter": 0.4}, {"name": "A", "via_diameter": 0.5}]
    assert netclass_via_diameters_below_floor(
        _document(classes)
    ) == netclass_via_diameters_below_floor(_document(classes[::-1]))
