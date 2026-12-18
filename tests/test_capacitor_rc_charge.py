"""Synthetic ideal RC charging bounds."""

from math import log

import pytest
from pydantic import ValidationError

from kicad_tooling.hwrepo.capacitor_rc_charge_models import CapacitorRcCharge
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from kicad_tooling.hwrepo.electrical_report_models import ElectricalCheck
from tests.test_component_voltage_ratings import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def charge_envelope() -> CapacitorRcCharge:
    return CapacitorRcCharge(
        minimum_source_voltage_v=10,
        maximum_source_voltage_v=12,
        minimum_initial_voltage_v=0,
        minimum_series_resistance_ohm=100,
        maximum_series_resistance_ohm=200,
        maximum_capacitance_f=0.001,
        allowable_initial_current_a=0.12,
        target_voltage_v=8,
        allowable_charge_time_s=0.4,
        source_basis="Synthetic source",
        resistance_basis="Synthetic resistance",
        capacitance_basis="Synthetic capacitance",
        target_basis="Synthetic target",
        current_basis="Synthetic current limit",
        time_basis="Synthetic time limit",
    )


def charge_checks(
    envelope: CapacitorRcCharge, *, fault: str | None = None
) -> tuple[ElectricalCheck, ...]:
    spec = requirement()
    entry = spec.requirements[0].model_copy(update={"rc_charge": envelope})
    return component_voltage_rating_checks(
        spec.model_copy(update={"requirements": (entry,)}), netlist(fault=fault)
    )


def test_charge_bounds_use_opposite_source_extremes():
    checks = charge_checks(charge_envelope())
    current = next(c for c in checks if c.id.endswith("/rc-charge-inrush"))
    duration = next(c for c in checks if c.id.endswith("/rc-charge-time"))
    assert current.status == duration.status == "PASS"
    assert current.observed == pytest.approx(0.12)
    assert duration.observed == pytest.approx(0.2 * log(5))


def test_charge_failures_and_missing_identity():
    envelope = charge_envelope().model_copy(
        update={
            "allowable_initial_current_a": 0.119,
            "allowable_charge_time_s": 0.3,
        }
    )
    checks = charge_checks(envelope)
    assert all(
        next(c for c in checks if c.id.endswith("/" + name)).status == "FAIL"
        for name in ("rc-charge-inrush", "rc-charge-time")
    )
    checks = charge_checks(envelope, fault="wrong-part-id")
    assert all(
        next(c for c in checks if c.id.endswith("/" + name)).status == "NOT_APPLICABLE"
        for name in ("rc-charge-inrush", "rc-charge-time")
    )


def test_charge_requires_ordered_bounds():
    envelope = charge_envelope()
    for change in (
        {"minimum_source_voltage_v": 13},
        {"minimum_series_resistance_ohm": 201},
        {"target_voltage_v": 10},
        {"minimum_initial_voltage_v": 9},
    ):
        with pytest.raises(ValidationError):
            CapacitorRcCharge.model_validate({**envelope.model_dump(), **change})
