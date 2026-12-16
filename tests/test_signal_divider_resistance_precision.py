"""Retain native resistor precision in signal-divider calculations."""

import pytest

from kicad_tooling.hwrepo.models import ComponentContract
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


@pytest.mark.parametrize(
    ("value", "status"), (("1k", "COMPLETE"), ("1000.00000000000001R", "OUT_OF_RANGE"))
)
def test_divider_voltage_uses_exact_native_resistance(value: str, status: str) -> None:
    mapping = signal_divider_map()
    (item,) = mapping.dividers
    upper = item.upper_resistor.model_copy(
        update={"minimum_nominal_resistance_ohms": 900, "maximum_nominal_resistance_ohms": 1100}
    )
    lower = item.lower_resistor.model_copy(
        update={"minimum_nominal_resistance_ohms": 900, "maximum_nominal_resistance_ohms": 1100}
    )
    item = item.model_copy(
        update={
            "upper_resistor": upper,
            "lower_resistor": lower,
            "minimum_source_voltage_v": 10,
            "maximum_source_voltage_v": 10,
            "minimum_input_voltage_v": 5,
            "maximum_input_voltage_v": 5,
        }
    )
    observed = signal_divider_netlist()
    observed = observed.model_copy(
        update={
            "components": {
                **observed.components,
                "R1": ComponentContract(value=value, footprint="Synthetic:0603"),
                "R2": ComponentContract(value="1k", footprint="Synthetic:0603"),
            }
        }
    )
    report = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (item,)}), observed, "a" * 64
    )
    (entry,) = report.entries
    assert entry.calculated_input_minimum_v == entry.calculated_input_maximum_v == 5
    assert entry.status == status
