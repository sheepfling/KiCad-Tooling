"""ADC half-LSB acquisition targets use reviewed full-scale and resolution."""

from fractions import Fraction
from math import log

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.signal_divider_acquisition import divider_required_acquisition_ns
from kicad_tooling.hwrepo.signal_divider_models import SignalDividerAcquisitionBudget

pytestmark = [
    pytest.mark.design_lint,
    pytest.mark.interface_lint,
    pytest.mark.design_lint_rule(rule_id="interface.signal_divider_input_range_mismatch"),
]


def adc_budget() -> SignalDividerAcquisitionBudget:
    return SignalDividerAcquisitionBudget(
        maximum_sampling_capacitance_pf=10,
        maximum_switch_resistance_ohms=1000,
        required_time_constants=1,
        available_acquisition_ns=3000,
        maximum_input_step_v=3.3,
        adc_resolution_bits=12,
        adc_full_scale_v=3.3,
        basis="Synthetic ADC acquisition specification",
    )


def test_half_lsb_requires_thirteen_log_two_time_constants() -> None:
    result = divider_required_acquisition_ns(Fraction(10000), adc_budget())
    assert float(result) == pytest.approx(110 * log(2**13))
    longer = adc_budget().model_copy(update={"adc_resolution_bits": 16})
    assert divider_required_acquisition_ns(Fraction(10000), longer) > result


def test_adc_target_requires_complete_exclusive_parameters() -> None:
    for changes in (
        {"adc_full_scale_v": None},
        {"adc_resolution_bits": 0},
        {"maximum_input_step_v": None},
        {"maximum_residual_error_v": 0.001},
    ):
        with pytest.raises(ValidationError):
            SignalDividerAcquisitionBudget.model_validate({**adc_budget().model_dump(), **changes})
