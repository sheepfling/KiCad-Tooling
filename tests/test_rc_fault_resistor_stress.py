"""Resistor stress under reviewed RC single faults."""

from fractions import Fraction

import pytest

from kicad_tooling.hwrepo.rc_fault_resistor_stress import (
    RcFaultResistorLimits,
    rc_fault_resistor_stress,
)
from kicad_tooling.hwrepo.rc_filter_faults import RcFaultLimits
from kicad_tooling.hwrepo.rc_filter_models import RcFilterTerminations
from kicad_tooling.hwrepo.rc_filters import scan_rc_filter_map
from tests.test_rc_filters import rc_filter_map, rc_filter_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


def test_short_capacitor_stress_includes_source_resistance() -> None:
    term = RcFilterTerminations(
        source_minimum_ohms=100,
        source_maximum_ohms=200,
        load_minimum_ohms=1000,
        load_maximum_ohms=2000,
        basis="Synthetic",
    )
    faults = RcFaultLimits(
        input_minimum_v=-10,
        input_maximum_v=20,
        minimum_output_v=0,
        maximum_output_v=20,
        basis="Synthetic",
    )
    voltage, power = rc_fault_resistor_stress(Fraction(1000), 10, term, faults)
    assert voltage == Fraction(20 * 1100, 1200)
    assert power == Fraction(400 * 900, 1000**2)


@pytest.mark.parametrize(
    ("voltage", "power", "status"), [(10, 1, "COMPLETE"), (1, 0.001, "OUT_OF_RANGE")]
)
def test_fault_stress_limits_and_replay(voltage: float, power: float, status: str) -> None:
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
            "fault_resistor_limits": RcFaultResistorLimits(
                maximum_voltage_v=voltage,
                maximum_power_w=power,
                maximum_utilization_fraction=1,
                basis="Synthetic",
            ),
        }
    )
    entry = scan_rc_filter_map(
        mapping.model_copy(update={"filters": (item,)}), rc_filter_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == status
    assert entry.fault_resistor_voltage_maximum_v == 3.3
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    with pytest.raises(ValueError, match="match retained source evidence"):
        type(entry).model_validate({**entry.model_dump(), "fault_resistor_power_maximum_w": 0.123})


def test_zero_input_fault_stress_is_valid() -> None:
    term = RcFilterTerminations(
        source_minimum_ohms=0,
        source_maximum_ohms=0,
        load_minimum_ohms=1000,
        load_maximum_ohms=1000,
        basis="Synthetic",
    )
    limits = RcFaultLimits(
        input_minimum_v=0,
        input_maximum_v=0,
        minimum_output_v=0,
        maximum_output_v=0,
        basis="Synthetic",
    )
    assert rc_fault_resistor_stress(Fraction(1000), 1, term, limits) == (0, 0)
