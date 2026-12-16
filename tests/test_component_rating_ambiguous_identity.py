"""Ambiguous native reference spellings cannot establish rating identity."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from kicad_tooling.hwrepo.component_voltage_ratings import component_voltage_rating_checks
from tests.test_component_power_ratings import netlist as power_netlist
from tests.test_component_power_ratings import requirement as power_requirement
from tests.test_component_voltage_ratings import netlist as voltage_netlist
from tests.test_component_voltage_ratings import requirement as voltage_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize("field", ("components", "component_symbols", "component_pin_numbers"))
@pytest.mark.parametrize("kind", ("voltage", "power"))
def test_ambiguous_reference_cannot_satisfy_rating_identity(field: str, kind: str) -> None:
    observed = voltage_netlist() if kind == "voltage" else power_netlist()
    reference = "C1" if kind == "voltage" else "R1"
    values = getattr(observed, field)
    observed = observed.model_copy(update={field: {**values, reference.lower(): values[reference]}})
    checks = (
        component_voltage_rating_checks(voltage_requirement(), observed)
        if kind == "voltage"
        else component_power_rating_checks(power_requirement(), observed)
    )
    assert checks[0].status == "FAIL"
    assert checks[-1].status == "NOT_APPLICABLE"


@pytest.mark.parametrize("kind", ("voltage", "power"))
def test_duplicate_native_pin_number_cannot_satisfy_inventory(kind: str) -> None:
    observed = voltage_netlist() if kind == "voltage" else power_netlist()
    reference = "C1" if kind == "voltage" else "R1"
    observed = observed.model_copy(update={"component_pin_numbers": {reference: ("1", "2", "2")}})
    checks = (
        component_voltage_rating_checks(voltage_requirement(), observed)
        if kind == "voltage"
        else component_power_rating_checks(power_requirement(), observed)
    )
    assert checks[0].status == "FAIL"
    assert checks[-1].status == "NOT_APPLICABLE"


@pytest.mark.parametrize("kind", ("voltage", "power"))
def test_duplicate_native_pin_assignment_cannot_satisfy_rating(kind: str) -> None:
    observed = voltage_netlist() if kind == "voltage" else power_netlist()
    net = "VINPUT" if kind == "voltage" else "SENSE"
    pin = "C1.1" if kind == "voltage" else "R1.1"
    observed = observed.model_copy(update={"nets": {**observed.nets, net: (pin, pin)}})
    checks = (
        component_voltage_rating_checks(voltage_requirement(), observed)
        if kind == "voltage"
        else component_power_rating_checks(power_requirement(), observed)
    )
    assert checks[1].status == "FAIL"
    assert checks[-1].status == "NOT_APPLICABLE"
