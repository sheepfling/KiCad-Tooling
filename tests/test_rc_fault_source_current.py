"""Source-current limits during single RC faults."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.rc_fault_source_current import (
    RcFaultSourceCurrentLimits,
    rc_fault_source_current_bounds,
)
from kicad_tooling.hwrepo.rc_filter_faults import RcFaultLimits
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_source_current_short_and_reverse_bounds() -> None:
    term = RcFilterTerminations(
        source_minimum_ohms=100,
        source_maximum_ohms=200,
        load_minimum_ohms=1000,
        load_maximum_ohms=2000,
        basis="Synthetic",
    )
    limits = RcFaultLimits(
        input_minimum_v=-10,
        input_maximum_v=20,
        minimum_output_v=-10,
        maximum_output_v=20,
        basis="Synthetic",
    )
    assert rc_fault_source_current_bounds(Fraction(1000), 10, term, limits) == (
        Fraction(-10, 1000),
        Fraction(20, 1000),
    )


@pytest.mark.parametrize(("maximum", "status"), [(0.01, "COMPLETE"), (0.001, "OUT_OF_RANGE")])
def test_fault_source_limit_replays(maximum: float, status: str) -> None:
    mapping = rc_filter_map()
    item = mapping.filters[0].model_copy(
        update={
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1e9,
                load_maximum_ohms=1e9,
                basis="Synthetic",
            ),
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic",
            "fault_limits": RcFaultLimits(
                input_minimum_v=0,
                input_maximum_v=3.3,
                minimum_output_v=0,
                maximum_output_v=3.3,
                basis="Synthetic",
            ),
            "fault_source_current_limits": RcFaultSourceCurrentLimits(
                minimum_a=0, maximum_a=maximum, basis="Synthetic"
            ),
        }
    )
    entry = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}), rc_filter_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert entry.fault_source_current_maximum_a == pytest.approx(3.3 / 990)
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValueError, match="match retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "fault_source_current_maximum_a": 0})
