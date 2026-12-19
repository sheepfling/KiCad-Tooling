"""Review positive via preset annuli below the board minimum."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_via_preset_annular_floor import via_preset_annuli_below_floor

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.via_preset_annular_below_minimum"),
]


def _document(pairs: list[tuple[float, float]]) -> str:
    return json.dumps(
        {
            "board": {
                "design_settings": {
                    "via_dimensions": [{"diameter": d, "drill": h} for d, h in pairs],
                    "rules": {"min_via_annular_width": 0.1},
                }
            }
        }
    )


def test_positive_annulus_below_floor_is_reviewed() -> None:
    (finding,) = via_preset_annuli_below_floor(_document([(0.45, 0.3)]))
    assert (finding.diameter_nm, finding.drill_nm, finding.minimum_nm) == (
        450_000,
        300_000,
        100_000,
    )


def test_equal_above_nonpositive_and_unset_are_controls() -> None:
    assert not via_preset_annuli_below_floor(
        _document([(0.5, 0.3), (0.6, 0.3), (0.3, 0.3), (0, 0)])
    )
    assert not via_preset_annuli_below_floor("{}")


def test_preset_order_is_stable() -> None:
    assert via_preset_annuli_below_floor(_document([(0.45, 0.3), (0.4, 0.3), (0.45, 0.3)])) == (
        via_preset_annuli_below_floor(_document([(0.4, 0.3), (0.45, 0.3)]))
    )


def test_half_nanometer_boundary_is_preserved() -> None:
    assert len(via_preset_annuli_below_floor(_document([(0.499999, 0.3)]))) == 1
    assert not via_preset_annuli_below_floor(_document([(0.5, 0.3)]))
