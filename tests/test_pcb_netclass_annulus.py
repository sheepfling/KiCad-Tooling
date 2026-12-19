"""Review explicit nominal via dimensions in net classes."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_via_annulus import nonpositive_netclass_annuli

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_nonpositive_via_annulus"),
]


def _document(classes: Sequence[Mapping[str, object]]) -> str:
    return json.dumps({"net_settings": {"classes": classes}})


def test_nonpositive_annuli_are_reviewed() -> None:
    result = nonpositive_netclass_annuli(
        _document(
            [
                {
                    "name": "Power",
                    "via_diameter": 0.3,
                    "via_drill": 0.3,
                    "microvia_diameter": 0.1,
                    "microvia_drill": 0.2,
                },
            ]
        )
    )
    assert [(item.via_kind, item.diameter_nm, item.drill_nm) for item in result] == [
        ("through", 300_000, 300_000),
        ("micro", 100_000, 200_000),
    ]


def test_positive_and_unset_annuli_are_controls() -> None:
    assert not nonpositive_netclass_annuli(
        _document(
            [
                {"name": "A", "via_diameter": 0.6, "via_drill": 0.3},
                {"name": "B", "via_diameter": 0, "via_drill": 0.3},
                {"name": "C", "microvia_diameter": 0.2},
            ]
        )
    )


def test_annulus_results_are_order_independent() -> None:
    classes = [
        {"name": "B", "via_diameter": 0.2, "via_drill": 0.3},
        {"name": "A", "via_diameter": 0.2, "via_drill": 0.2},
    ]
    assert nonpositive_netclass_annuli(_document(classes)) == nonpositive_netclass_annuli(
        _document(classes[::-1])
    )


@pytest.mark.parametrize("value", [-0.1, 0.0000001, "0.2"])
def test_invalid_dimensions_fail_closed(value: object) -> None:
    with pytest.raises(ValueError):
        nonpositive_netclass_annuli(
            _document([{"name": "A", "via_diameter": value, "via_drill": 0.2}])
        )
