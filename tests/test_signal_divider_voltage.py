"""Working-voltage checks for loaded signal dividers."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerInputCurrent,
    SignalDividerRequirement,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_divider_voltage import (
    SignalDividerVoltageLimits,
    divider_resistor_voltage_maxima,
)
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def test_loaded_voltage_extrema_include_reverse_polarity() -> None:
    upper, lower = divider_resistor_voltage_maxima((10, 10), 1000, 1000, 0, 0, (0, 0), (-0.1, 0.1))
    assert float(upper) == 55
    assert float(lower) == 55


@pytest.mark.parametrize(("limit", "status"), ((100, "COMPLETE"), (1, "OUT_OF_RANGE")))
def test_voltage_limit_compares_each_resistor(limit: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 1))
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "input_current": SignalDividerInputCurrent(
                minimum_a=-1e-6, maximum_a=1e-6, basis="Synthetic load"
            ),
            "voltage_limits": SignalDividerVoltageLimits(
                upper_allowable_v=limit,
                lower_allowable_v=limit,
                maximum_utilization_fraction=0.8,
                basis="Synthetic working ratings",
            ),
        }
    )
    report = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    )
    entry = report.entries[0]
    assert entry.status == status
    assert entry.calculated_upper_voltage_maximum_v is not None
    assert entry.calculated_lower_voltage_maximum_v is not None


def test_voltage_limits_require_source_and_tolerances() -> None:
    divider = signal_divider_map().dividers[0]
    data = divider.model_dump()
    data["voltage_limits"] = {
        "upper_allowable_v": 50,
        "lower_allowable_v": 50,
        "maximum_utilization_fraction": 0.8,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError, match="source resistance and both tolerances"):
        SignalDividerRequirement.model_validate(data)
