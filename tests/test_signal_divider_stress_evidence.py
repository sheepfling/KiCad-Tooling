"""Serialized divider stress results must retain their supporting bounds."""

import pytest

from kicad_tooling.hwrepo.signal_divider_models import SignalDividerSourceResistance
from kicad_tooling.hwrepo.signal_divider_power import SignalDividerPowerLimits
from kicad_tooling.hwrepo.signal_divider_voltage import SignalDividerVoltageLimits
from kicad_tooling.hwrepo.signal_dividers import scan_signal_divider_map
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


def test_stress_results_require_complete_paired_evidence() -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 1))
    divider = mapping.dividers[0].model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "power_limits": SignalDividerPowerLimits(
                upper_allowable_w=1,
                lower_allowable_w=1,
                maximum_utilization_fraction=1,
                basis="Synthetic power",
            ),
            "voltage_limits": SignalDividerVoltageLimits(
                upper_allowable_v=50,
                lower_allowable_v=50,
                maximum_utilization_fraction=1,
                basis="Synthetic voltage",
            ),
        }
    )
    entry = scan_signal_divider_map(
        mapping.model_copy(update={"dividers": (divider,)}), signal_divider_netlist(), "a" * 64
    ).entries[0]
    assert entry.status == "COMPLETE"
    assert type(entry).model_validate_json(entry.model_dump_json()) == entry
    for field in (
        "calculated_upper_power_maximum_w",
        "calculated_lower_power_maximum_w",
        "calculated_upper_voltage_maximum_v",
        "calculated_lower_voltage_maximum_v",
    ):
        with pytest.raises(ValueError):
            type(entry).model_validate({**entry.model_dump(), field: None})
    with pytest.raises(ValueError, match="requires calculated bounds"):
        type(entry).model_validate(
            {
                **entry.model_dump(),
                "calculated_upper_power_maximum_w": None,
                "calculated_lower_power_maximum_w": None,
            }
        )
    for field in (
        "calculated_upper_power_maximum_w",
        "calculated_lower_power_maximum_w",
        "calculated_upper_voltage_maximum_v",
        "calculated_lower_voltage_maximum_v",
    ):
        with pytest.raises(ValueError, match="match retained resistance and source evidence"):
            type(entry).model_validate({**entry.model_dump(), field: 0})
    for changes in (
        {"stress_resistor_order": ("R2", "R1")},
        {"nominal_resistance_decimal_ohms": {"R1": "1", "R2": "33000"}},
        {"source_maximum_v": 20},
        {"power_limits": {**entry.power_limits.model_dump(), "upper_allowable_w": 1e-9}},
        {"voltage_limits": {**entry.voltage_limits.model_dump(), "lower_allowable_v": 1e-9}},
    ):
        with pytest.raises(ValueError, match="match retained resistance and source evidence"):
            type(entry).model_validate({**entry.model_dump(), **changes})
