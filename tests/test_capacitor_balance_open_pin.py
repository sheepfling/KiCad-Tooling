"""Explicit native open pins invalidate DC balancing evidence."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_dc_balancing import balanced_stack

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_open_balance_resistor_suppresses_dc_comparisons():
    spec, observed = balanced_stack()
    observed = observed.model_copy(update={"unconnected_nets": {"unconnected-test": ("R1.2",)}})
    checks = {check.id: check for check in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == "FAIL"
    assert checks["capacitor-series/stack/upper/dc-voltage"].status == "NOT_APPLICABLE"
