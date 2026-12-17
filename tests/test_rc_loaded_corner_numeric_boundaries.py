"""Loaded RC corner decisions preserve precision beyond display floats."""

import math

import pytest

from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.component_lint,
    pytest.mark.design_lint_rule(rule_id="filter.rc_corner_mismatch"),
]


@pytest.mark.parametrize(
    ("upper", "status"),
    (
        (3183.0988618379065, "OUT_OF_RANGE"),
        (math.nextafter(3183.0988618379065, math.inf), "COMPLETE"),
    ),
)
def test_loaded_corner_compares_before_display_rounding(upper: float, status: str) -> None:
    mapping = rc_filter_map()
    item = mapping.filters[0].model_copy(
        update={
            "resistor_tolerance_percent": 0.000000000000001,
            "capacitor_tolerance_percent": 0.000000000000001,
            "tolerance_basis": "Synthetic",
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1000,
                load_maximum_ohms=1000,
                basis="Synthetic",
            ),
            "maximum_target_corner_hz": upper,
        }
    )
    (entry,) = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}), rc_filter_netlist(), "a" * 64
    ).entries
    assert entry.status == status
