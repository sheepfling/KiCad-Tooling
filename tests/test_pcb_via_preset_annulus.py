"""Review via presets with nonpositive nominal annuli."""

import json

import pytest

from kicad_tooling.hwrepo.pcb_via_preset_annulus import nonpositive_via_presets

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.via_preset_nonpositive_annulus"),
]


def _document(pairs: list[tuple[float, float]]) -> str:
    return json.dumps(
        {
            "board": {
                "design_settings": {
                    "via_dimensions": [
                        {"diameter": diameter, "drill": drill} for diameter, drill in pairs
                    ]
                }
            }
        }
    )


def test_nonpositive_annulus_is_reviewed() -> None:
    presets = nonpositive_via_presets(_document([(0.3, 0.3), (0.2, 0.3)]))
    assert [(item.diameter_nm, item.drill_nm) for item in presets] == [
        (200_000, 300_000),
        (300_000, 300_000),
    ]


def test_positive_and_unset_are_controls() -> None:
    assert not nonpositive_via_presets(_document([(0.6, 0.3), (0, 0), (0.3, 0)]))


def test_preset_order_is_stable() -> None:
    assert nonpositive_via_presets(_document([(0.3, 0.3), (0.2, 0.3), (0.3, 0.3)])) == (
        nonpositive_via_presets(_document([(0.2, 0.3), (0.3, 0.3)]))
    )


@pytest.mark.parametrize("pair", [(-0.1, 0.2), (0.3, 0.0000001)])
def test_invalid_dimensions_are_rejected(pair: tuple[float, float]) -> None:
    with pytest.raises(ValueError):
        nonpositive_via_presets(_document([pair]))
