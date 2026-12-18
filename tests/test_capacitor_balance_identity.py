"""Balancing resistor identity must be unique under reference case folding."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_dc_balancing import balanced_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("ambiguous", (False, True))
def test_balance_reference_casefold_requires_unique_evidence(ambiguous):
    spec, observed = balanced_stack()
    updates = {}
    for field in ("components", "component_symbols", "component_pin_numbers"):
        values = dict(getattr(observed, field))
        value = values.pop("R1")
        values["r1"] = value
        if ambiguous:
            values["R1"] = value
        updates[field] = values
    observed = observed.model_copy(update=updates)
    checks = {check.id: check for check in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == ("FAIL" if ambiguous else "PASS")
    assert checks["capacitor-series/stack/upper/dc-voltage"].status == (
        "NOT_APPLICABLE" if ambiguous else "FAIL"
    )


def test_balance_inventory_rejects_casefold_duplicate_numbers():
    spec, observed = balanced_stack()
    observed = observed.model_copy(
        update={"component_pin_numbers": {**observed.component_pin_numbers, "R1": ("1", "2", "2")}}
    )
    checks = {check.id: check for check in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == "FAIL"
