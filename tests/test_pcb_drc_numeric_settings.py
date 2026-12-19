"""Reject explicit null native DRC floors while retaining absent settings."""

import json
from collections.abc import Callable

import pytest

from kicad_tooling.hwrepo.pcb_drc_project_settings import (
    configured_minimum_clearance_nm,
    configured_minimum_resolved_spokes,
    configured_minimum_track_width_nm,
)

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.pcb_lint,
    pytest.mark.design_lint_rule(rule_id="pcb.clearance_minimum_underconfigured"),
    pytest.mark.design_lint_rule(rule_id="pcb.track_width_minimum_underconfigured"),
]


@pytest.mark.parametrize(
    ("setting", "read"),
    (
        ("min_clearance", configured_minimum_clearance_nm),
        ("min_track_width", configured_minimum_track_width_nm),
    ),
)
def test_numeric_floor_null_is_distinct_from_missing_and_zero(
    setting: str, read: Callable[[str], int | None]
) -> None:
    def document(rules: dict[str, object]) -> str:
        return json.dumps({"board": {"design_settings": {"rules": rules}}})

    assert read(document({})) is None
    assert read(document({setting: 0})) == 0
    assert read(document({setting: 0.2})) == 200_000
    with pytest.raises(ValueError, match="cannot be null"):
        read(document({setting: None}))


@pytest.mark.parametrize("invalid", [None, True, "0.2", [], {}])
def test_unrelated_invalid_floor_does_not_hide_selected_evidence(invalid: object) -> None:
    document = json.dumps(
        {
            "board": {
                "design_settings": {
                    "rules": {
                        "min_clearance": 0.2,
                        "min_resolved_spokes": 2,
                        "min_track_width": invalid,
                    }
                }
            }
        }
    )
    assert configured_minimum_clearance_nm(document) == 200_000
    assert configured_minimum_resolved_spokes(document) == 2
    with pytest.raises(ValueError):
        configured_minimum_track_width_nm(document)
