"""Power connectivity requires independent native pin inventory."""

import pytest

from kicad_tooling.hwrepo.power_connectivity import power_connectivity_checks
from tests.electrical_power_connectivity_support import (
    power_connectivity_netlist,
    power_connectivity_requirement,
)

pytestmark = [pytest.mark.design_lint, pytest.mark.power_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("inventory", (None, ("2",)))
def test_assigned_pin_without_native_inventory_cannot_pass(inventory):
    observed = power_connectivity_netlist()
    numbers = dict(observed.component_pin_numbers)
    if inventory is None:
        del numbers["U40"]
    else:
        numbers["U40"] = inventory
    observed = observed.model_copy(update={"component_pin_numbers": numbers})
    checks = {
        check.id: check
        for check in power_connectivity_checks(power_connectivity_requirement(), observed)
    }
    result = checks["power-connectivity/supply/load/load"]
    assert result.status == "FAIL"
    assert "U40.1" in result.detail
    assert "inventory" in result.detail


def test_matching_native_inventory_passes():
    checks = power_connectivity_checks(
        power_connectivity_requirement(), power_connectivity_netlist()
    )
    assert all(check.status == "PASS" for check in checks)


@pytest.mark.parametrize("duplicate", ("component", "symbol", "inventory"))
def test_ambiguous_reference_cannot_satisfy_power_endpoint(duplicate):
    observed = power_connectivity_netlist()
    field = {
        "component": "components",
        "symbol": "component_symbols",
        "inventory": "component_pin_numbers",
    }[duplicate]
    entries = dict(getattr(observed, field))
    entries["u40"] = entries["U40"]
    observed = observed.model_copy(update={field: entries})
    checks = {
        check.id: check
        for check in power_connectivity_checks(power_connectivity_requirement(), observed)
    }
    assert checks["power-connectivity/supply/load/load"].status == "FAIL"
