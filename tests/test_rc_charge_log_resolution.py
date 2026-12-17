"""RC charge time must retain small voltage steps against large sources."""

from decimal import ROUND_UP, Decimal, Inexact, localcontext

import pytest

from kicad_tooling.hwrepo.rc_log_precision import rc_log_precision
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


def test_log_precision_accounts_for_voltage_span() -> None:

    assert rc_log_precision(Decimal("1e100"), Decimal(0), Decimal(1)) == 160
    assert rc_log_precision(Decimal(10), Decimal(9)) == 61


def test_discharge_uses_same_voltage_span_precision() -> None:
    from tests.test_capacitor_discharge_time import discharge_check, discharge_envelope

    envelope = discharge_envelope().model_copy(
        update={
            "maximum_initial_voltage_v": 1e100,
            "target_voltage_v": 1,
            "allowable_duration_s": 200,
        }
    )
    assert discharge_check(envelope).status == "FAIL"


def test_rc_times_do_not_inherit_caller_decimal_traps_or_rounding() -> None:
    from tests.test_capacitor_discharge_time import discharge_check, discharge_envelope

    charge = charge_envelope()
    discharge = discharge_envelope()
    expected_charge = charge_checks(charge)
    expected_discharge = discharge_check(discharge)
    with localcontext() as context:
        context.prec = 3
        context.rounding = ROUND_UP
        context.traps[Inexact] = True
        assert charge_checks(charge) == expected_charge
        assert discharge_check(discharge) == expected_discharge
