"""RC charge time must retain small voltage steps against large sources."""

import pytest

from tests.test_capacitor_rc_charge import charge_checks, charge_envelope

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_small_relative_target_does_not_round_to_zero_duration() -> None:
    envelope = charge_envelope().model_copy(
        update={
            "minimum_source_voltage_v": 1e100,
            "maximum_source_voltage_v": 1e100,
            "minimum_series_resistance_ohm": 1,
            "maximum_series_resistance_ohm": 1,
            "maximum_capacitance_f": 1e100,
            "target_voltage_v": 1,
            "allowable_initial_current_a": 1e101,
            "allowable_charge_time_s": 0.5,
        }
    )
    duration = next(
        check for check in charge_checks(envelope) if check.id.endswith("/rc-charge-time")
    )
    assert duration.status == "FAIL"
    assert duration.observed == pytest.approx(1)
