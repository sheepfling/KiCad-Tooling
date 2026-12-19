"""Review via preset dimensions below their board minima."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_via_preset_floor import via_presets_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.via_preset_below_minimum"),
]


def _document(pairs: list[tuple[float, float]]) -> str:
    return json.dumps(
        {
            "board": {
                "design_settings": {
                    "via_dimensions": [{"diameter": d, "drill": h} for d, h in pairs],
                    "rules": {"min_via_diameter": 0.6, "min_through_hole_diameter": 0.3},
                }
            }
        }
    )


def test_below_floor_dimensions_are_reviewed() -> None:
    findings = via_presets_below_floor(_document([(0.5, 0.2)]))
    assert [(f.dimension, f.minimum_nm) for f in findings] == [
        ("diameter", 600_000),
        ("drill", 300_000),
    ]


def test_equal_above_and_unset_are_controls() -> None:
    assert not via_presets_below_floor(_document([(0.6, 0.3), (0.8, 0.4), (0, 0)]))
    assert not via_presets_below_floor("{}")


def test_preset_order_is_stable() -> None:
    assert via_presets_below_floor(_document([(0.5, 0.2), (0.4, 0.25), (0.5, 0.2)])) == (
        via_presets_below_floor(_document([(0.4, 0.25), (0.5, 0.2)]))
    )
