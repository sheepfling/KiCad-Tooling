"""Reject contradictory native midpoint assignments in series stacks."""

import pytest

from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_capacitor_series_sharing import series_netlist, series_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("fault", ("none", "duplicate", "other-net", "open", "outside-inventory"))
def test_series_midpoint_requires_unique_connected_native_pins(fault):
    spec = series_spec()
    spec = spec.model_copy(
        update={
            "requirements": tuple(
                item.model_copy(update={"rated_working_voltage_v": 40})
                for item in spec.requirements
            )
        }
    )
    observed = series_netlist()
    nets = dict(observed.nets)
    if fault == "duplicate":
        nets["MID"] = (*nets["MID"], "C1.2")
    if fault == "other-net":
        nets["OTHER"] = ("C1.2",)
    if fault == "outside-inventory":
        nets["OTHER"] = ("C1.99",)
    observed = observed.model_copy(
        update={"nets": nets, "unconnected_nets": {"open": ("C1.2",)} if fault == "open" else {}}
    )
    checks = {check.id: check for check in component_voltage_rating_checks(spec, observed)}
    assert checks["capacitor-series/stack/topology"].status == (
        "PASS" if fault == "none" else "FAIL"
    )
    assert checks["capacitor-series/stack/upper/voltage"].status == (
        "PASS" if fault == "none" else "NOT_APPLICABLE"
    )
