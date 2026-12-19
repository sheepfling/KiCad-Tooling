"""Compare net-class differential-pair widths with the board floor."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_diff_pair_width import netclass_diff_pair_widths_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_diff_pair_width_below_minimum"),
]


def _document(classes: Sequence[Mapping[str, object]]) -> str:
    return json.dumps(
        {
            "net_settings": {"classes": classes},
            "board": {"design_settings": {"rules": {"min_track_width": 0.6}}},
        }
    )


def test_width_below_floor_is_reviewed() -> None:
    result = netclass_diff_pair_widths_below_floor(
        _document([{"name": "Power", "diff_pair_width": 0.5}])
    )
    assert [(item.name, item.width_nm, item.minimum_nm) for item in result] == [
        ("Power", 500_000, 600_000)
    ]


def test_equal_above_and_unset_are_controls() -> None:
    assert not netclass_diff_pair_widths_below_floor(
        _document(
            [
                {"name": "A", "diff_pair_width": 0.6},
                {"name": "B", "diff_pair_width": 0.8},
                {"name": "C", "diff_pair_width": 0},
                {"name": "D"},
            ]
        )
    )


def test_width_order_is_stable() -> None:
    classes = [{"name": "B", "diff_pair_width": 0.4}, {"name": "A", "diff_pair_width": 0.5}]
    assert netclass_diff_pair_widths_below_floor(
        _document(classes)
    ) == netclass_diff_pair_widths_below_floor(_document(classes[::-1]))
