"""Native-open capacitor pins cannot satisfy reviewed capacitance scope."""

import pytest

from kicad_tooling.hwrepo.i2c_pullup_contract import i2c_pullup_checks
from tests.design_lint_fixtures.i2c_arrays import (
    array_netlist_with_capacitor,
    array_requirement_with_capacitance_scope,
)
from tests.test_i2c_pullup_capacitance import CAPACITANCE_SCOPE

pytestmark = [pytest.mark.design_lint, pytest.mark.interface_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("pin", ("C1.1", "C1.2"))
def test_open_capacitor_pin_invalidates_scope(pin):
    source = array_netlist_with_capacitor()
    spec = array_requirement_with_capacitance_scope()

    def scope(observed):
        return next(
            item for item in i2c_pullup_checks(spec, observed) if item.id == CAPACITANCE_SCOPE
        )

    assert scope(source).status == "PASS"
    opened = source.model_copy(update={"unconnected_nets": {"open": (pin,)}})
    assert scope(opened).status == "FAIL"
