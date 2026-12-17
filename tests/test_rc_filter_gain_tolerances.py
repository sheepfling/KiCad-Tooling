"""Loaded DC gain requires reviewed component tolerance bounds."""

import pytest
from pydantic import ValidationError

from tests.test_rc_filters import rc_filter_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_dc_gain_requires_tolerance_bounds() -> None:
    item = rc_filter_map().filters[0]
    payload = item.model_dump()
    payload.update(
        terminations={
            "source_minimum_ohms": 0,
            "source_maximum_ohms": 0,
            "load_minimum_ohms": 1000,
            "load_maximum_ohms": 1000,
            "basis": "Synthetic",
        },
        minimum_dc_gain=0.4,
        maximum_dc_gain=0.6,
        dc_gain_basis="Synthetic",
    )
    with pytest.raises(ValidationError, match="component tolerance bounds"):
        type(item).model_validate(payload)
    payload.update(
        resistor_tolerance_percent=1, capacitor_tolerance_percent=1, tolerance_basis="Synthetic"
    )
    assert type(item).model_validate(payload).minimum_dc_gain == 0.4
