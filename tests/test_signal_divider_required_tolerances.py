"""Worst-case divider checks require independently authored resistor bounds."""

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.signal_divider_models import SignalDividerRequirement
from tests.design_lint_fixtures.signal_divider import signal_divider_map

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


@pytest.mark.parametrize("check", ("driving_resistance", "acquisition_budget"))
def test_worst_case_checks_require_both_resistor_tolerances(check: str) -> None:
    settings = {
        "driving_resistance": {"maximum_ohms": 30000, "basis": "Synthetic limit"},
        "acquisition_budget": {
            "maximum_sampling_capacitance_pf": 10,
            "maximum_switch_resistance_ohms": 1000,
            "required_time_constants": 8,
            "available_acquisition_ns": 3000,
            "basis": "Synthetic timing",
        },
    }
    source = {"minimum_ohms": 0, "maximum_ohms": 1000, "basis": "Synthetic source"}
    without_bounds = signal_divider_map().dividers[0].model_dump()
    without_bounds.update({"source_resistance": source, check: settings[check]})
    with pytest.raises(ValidationError, match="both resistor tolerance bounds"):
        SignalDividerRequirement.model_validate(without_bounds)
    with_bounds = signal_divider_map(tolerance_percents=(1, 2)).dividers[0].model_dump()
    with_bounds.update({"source_resistance": source, check: settings[check]})
    assert getattr(SignalDividerRequirement.model_validate(with_bounds), check) is not None
