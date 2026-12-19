"""Net-class routing defaults are compared with explicit board floors."""

import json
from collections.abc import Mapping, Sequence

import pytest

from kicad_tooling.hwrepo.pcb_netclass_track_width import under_minimum_netclass_track_widths

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.evidence_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.netclass_track_width_below_minimum"),
]


def _document(classes: Sequence[Mapping[str, object]], minimum: float | None = 0.2) -> str:
    return json.dumps(
        {
            "net_settings": {"classes": classes},
            "board": {
                "design_settings": {
                    "rules": {} if minimum is None else {"min_track_width": minimum}
                }
            },
        }
    )


def test_width_below_minimum_is_reviewed() -> None:
    (width,) = under_minimum_netclass_track_widths(
        _document([{"name": "Power", "track_width": 0.15}])
    )
    assert (width.name, width.width_nm, width.minimum_nm) == ("Power", 150_000, 200_000)


def test_equal_stricter_and_missing_widths_are_controls() -> None:
    classes = [
        {"name": "Equal", "track_width": 0.2},
        {"name": "Wide", "track_width": 0.3},
        {"name": "Unset", "track_width": 0},
        {"name": "Unknown"},
    ]
    assert not under_minimum_netclass_track_widths(_document(classes))
    assert not under_minimum_netclass_track_widths(_document(classes, None))


def test_class_order_does_not_change_width_results() -> None:
    classes = [{"name": "B", "track_width": 0.1}, {"name": "A", "track_width": 0.15}]
    assert under_minimum_netclass_track_widths(
        _document(classes)
    ) == under_minimum_netclass_track_widths(_document(classes[::-1]))


@pytest.mark.parametrize("width", [-0.1, 0.0000001, "0.1"])
def test_invalid_width_evidence_is_rejected(width: object) -> None:
    with pytest.raises(ValueError):
        under_minimum_netclass_track_widths(_document([{"name": "A", "track_width": width}]))
