"""Single-component faults in an explicitly mapped RC filter."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.rc_filter_faults import RcFaultLimits, rc_fault_dc_bounds
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_fault_bounds_with_source_and_load() -> None:
    term = RcFilterTerminations(
        source_minimum_ohms=100,
        source_maximum_ohms=200,
        load_minimum_ohms=1000,
        load_maximum_ohms=2000,
        basis="Synthetic",
    )
    limits = RcFaultLimits(
        input_minimum_v=10,
        input_maximum_v=20,
        minimum_output_v=0,
        maximum_output_v=20,
        basis="Synthetic",
    )
    bounds = rc_fault_dc_bounds(Fraction(1000), 10, term, limits)
    assert bounds["resistor_open"] == bounds["capacitor_short"] == (0, 0)
    assert bounds["resistor_short"] == (Fraction(10000, 1200), Fraction(40000, 2100))
    assert bounds["capacitor_open"] == (Fraction(10000, 2300), Fraction(40000, 3000))


@pytest.mark.parametrize(("maximum", "status"), [(25, "COMPLETE"), (1, "OUT_OF_RANGE")])
def test_fault_window_and_replay(maximum: float, status: str) -> None:
    mapping = rc_filter_map()
    item = mapping.filters[0].model_copy(
        update={
            "terminations": RcFilterTerminations(
                source_minimum_ohms=0,
                source_maximum_ohms=0,
                load_minimum_ohms=1000000000,
                load_maximum_ohms=2000000000,
                basis="Synthetic",
            ),
            "resistor_tolerance_percent": 1,
            "capacitor_tolerance_percent": 1,
            "tolerance_basis": "Synthetic",
            "fault_limits": RcFaultLimits(
                input_minimum_v=0,
                input_maximum_v=24,
                minimum_output_v=0,
                maximum_output_v=maximum,
                basis="Synthetic",
            ),
        }
    )
    entry = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}), rc_filter_netlist(), "a" * 64
    ).entries[0]
    assert len(entry.fault_results) == 4
    assert entry.status == status
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    for changes in (
        {"fault_results": entry.fault_results[:-1]},
        {"fault_resistance_decimal_ohms": "1"},
    ):
        with pytest.raises(ValueError, match="match retained source evidence"):
            type(entry).model_validate({**entry.model_dump(), **changes})
