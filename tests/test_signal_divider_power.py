"""Unloaded signal divider power limits and interior extrema."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.design_lint import evaluate, text_report
from kicad_tooling.hwrepo.models import ContractCoachReport, DesignLintPolicy
from kicad_tooling.hwrepo.signal_divider_models import (
    SignalDividerInputCurrent,
    SignalDividerRequirement,
    SignalDividerSourceResistance,
)
from kicad_tooling.hwrepo.signal_divider_power import (
    SignalDividerPowerLimits,
    divider_unloaded_power_maxima,
)
from tests.design_lint_fixtures.signal_divider import signal_divider_map, signal_divider_netlist

RULE_ID = "interface.signal_divider_input_range_mismatch"
pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id=RULE_ID),
]


def test_power_extremum_can_be_inside_resistor_tolerance() -> None:
    upper, lower = divider_unloaded_power_maxima(10, 1000, 1000, 50, 0, 0)
    assert float(upper) == pytest.approx(0.025)
    assert float(lower) == pytest.approx(100 / 1500**2 * 1000)


@pytest.mark.parametrize(("allowance", "status"), ((0.1, "COMPLETE"), (0.0001, "OUT_OF_RANGE")))
def test_power_limits_compare_each_mapped_resistor(allowance: float, status: str) -> None:
    mapping = signal_divider_map(tolerance_percents=(1, 2))
    (divider,) = mapping.dividers
    divider = divider.model_copy(
        update={
            "source_resistance": SignalDividerSourceResistance(
                minimum_ohms=0, maximum_ohms=1000, basis="Synthetic source"
            ),
            "power_limits": SignalDividerPowerLimits(
                upper_allowable_w=allowance,
                lower_allowable_w=allowance,
                maximum_utilization_fraction=0.8,
                basis="Synthetic derating",
            ),
        }
    )
    report = evaluate(
        "synthetic-power",
        ContractCoachReport(
            status="READY_FOR_REVIEW",
            project_id="synthetic-power",
            observed=signal_divider_netlist(),
            netlist_sha256="a" * 64,
        ),
        DesignLintPolicy(signal_divider_map=mapping.model_copy(update={"dividers": (divider,)})),
    )
    entry = report.signal_divider_coverage.entries[0]
    assert entry.status == status
    assert entry.calculated_upper_power_maximum_w is not None
    assert entry.calculated_lower_power_maximum_w is not None
    assert "Synthetic derating" in text_report(report)
    findings = [item for item in report.findings if item.rule_id == RULE_ID]
    assert bool(findings) == (status == "OUT_OF_RANGE")
    if findings:
        assert findings[0].evidence["power_basis"] == ("Synthetic derating",)


def test_power_requires_tolerances_and_source() -> None:
    (divider,) = signal_divider_map(tolerance_percents=(1, 1)).dividers
    data = divider.model_dump()
    data["power_limits"] = {
        "upper_allowable_w": 0.1,
        "lower_allowable_w": 0.1,
        "maximum_utilization_fraction": 0.8,
        "basis": "Synthetic",
    }
    with pytest.raises(ValidationError):
        SignalDividerRequirement.model_validate(data)
    data["source_resistance"] = {"minimum_ohms": 0, "maximum_ohms": 0, "basis": "Ideal"}
    assert SignalDividerRequirement.model_validate(data).power_limits is not None
    data["input_current"] = SignalDividerInputCurrent(minimum_a=0, maximum_a=0, basis="Test")
    assert SignalDividerRequirement.model_validate(data).input_current is not None


def test_loaded_power_bounds_cover_signed_current_and_interior_extrema() -> None:
    from fractions import Fraction

    from kicad_tooling.hwrepo.signal_divider_power import divider_loaded_power_maxima

    upper, lower = divider_loaded_power_maxima(
        10, 1000, 1000, 50, 50, 0, 100, -0.02, 0.01, source_minimum_v=5
    )
    for voltage in (5, 7, 10):
        for source in (0, 50, 100):
            for current in (Fraction(-2, 100), Fraction(0), Fraction(1, 100)):
                for top in (500, 750, 1000, 1250, 1500):
                    for bottom in (500, 750, 1000, 1250, 1500):
                        total = source + top + bottom
                        assert (voltage + current * bottom) ** 2 * top / total**2 <= upper
                        assert (
                            voltage - current * (source + top)
                        ) ** 2 * bottom / total**2 <= lower
    assert upper > 0 and lower > 0


def test_loaded_power_uses_actual_minimum_voltage() -> None:
    from kicad_tooling.hwrepo.signal_divider_power import divider_loaded_power_maxima

    upper, lower = divider_loaded_power_maxima(
        10, 1000, 1000, 0, 0, 0, 0, -0.1, -0.1, source_minimum_v=10
    )
    assert float(upper) == pytest.approx(2.025)
    assert float(lower) == pytest.approx(3.025)
