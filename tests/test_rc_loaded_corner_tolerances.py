"""Loaded corner ranges require reviewed component bounds."""

import pytest
from pydantic import ValidationError

from tests.test_rc_filters import rc_filter_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


def test_loaded_corner_requires_tolerance_bounds() -> None:
    item = rc_filter_map().filters[0]
    payload = item.model_dump()
    payload["terminations"] = {
        "source_minimum_ohms": 0,
        "source_maximum_ohms": 0,
        "load_minimum_ohms": 1000,
        "load_maximum_ohms": 1000,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError, match="Loaded RC corner requires"):
        type(item).model_validate(payload)
    payload.update(
        resistor_tolerance_percent=1, capacitor_tolerance_percent=1, tolerance_basis="Synthetic"
    )
    assert type(item).model_validate(payload).terminations is not None
