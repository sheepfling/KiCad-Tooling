"""Compare nominal through-via annuli without rounding radial widths."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_annular_floor import netclass_annuli_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_annular_width_below_minimum"),
]


def _document(classes: Sequence[Mapping[str, object]]) -> str:
    return json.dumps(
        {
            "net_settings": {"classes": classes},
            "board": {"design_settings": {"rules": {"min_via_annular_width": 0.05}}},
        }
    )


def test_positive_annulus_below_floor_is_reviewed() -> None:
    (item,) = netclass_annuli_below_floor(
        _document(
            [
                {"name": "A", "via_diameter": 0.399999, "via_drill": 0.3},
            ]
        )
    )
    assert (item.diameter_nm, item.drill_nm, item.minimum_nm) == (399999, 300000, 50000)


def test_equal_above_nonpositive_and_unset_are_controls() -> None:
    assert not netclass_annuli_below_floor(
        _document(
            [
                {"name": "A", "via_diameter": 0.4, "via_drill": 0.3},
                {"name": "B", "via_diameter": 0.5, "via_drill": 0.3},
                {"name": "C", "via_diameter": 0.3, "via_drill": 0.3},
                {"name": "D", "via_diameter": 0, "via_drill": 0.3},
                {"name": "E"},
            ]
        )
    )


def test_annular_floor_order_is_stable() -> None:
    classes = [
        {"name": "B", "via_diameter": 0.35, "via_drill": 0.3},
        {"name": "A", "via_diameter": 0.32, "via_drill": 0.3},
    ]
    assert netclass_annuli_below_floor(_document(classes)) == netclass_annuli_below_floor(
        _document(classes[::-1])
    )
