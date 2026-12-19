"""Review differential-pair width presets below the track minimum."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_diff_pair_preset_width_floor import (
    diff_pair_preset_widths_below_floor,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.diff_pair_preset_width_below_minimum"),
]


def _document(widths: list[float]) -> str:
    return json.dumps(
        {
            "board": {
                "design_settings": {
                    "diff_pair_dimensions": [
                        {"width": width, "gap": 0.2, "via_gap": 0.3} for width in widths
                    ],
                    "rules": {"min_track_width": 0.2},
                }
            }
        }
    )


def test_preset_below_floor_is_reviewed() -> None:
    (item,) = diff_pair_preset_widths_below_floor(_document([0.15]))
    assert (item.width_nm, item.minimum_nm) == (150_000, 200_000)


def test_equal_above_and_unset_are_controls() -> None:
    assert not diff_pair_preset_widths_below_floor(_document([0, 0.2, 0.3]))
    assert not diff_pair_preset_widths_below_floor("{}")


def test_preset_order_is_stable() -> None:
    assert diff_pair_preset_widths_below_floor(_document([0.1, 0.15, 0.1])) == (
        diff_pair_preset_widths_below_floor(_document([0.15, 0.1]))
    )
