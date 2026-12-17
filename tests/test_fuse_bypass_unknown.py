"""Unknown resistor values must not silently clear a fuse bypass screen."""

import pytest

from tests.test_fuse_bypass import bypass_netlist, bypass_result

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def unknown_resistor(observed, reference):
    component = observed.components[reference].model_copy(update={"value": "unknown"})
    return observed.model_copy(update={"components": {**observed.components, reference: component}})


def test_unknown_on_possible_chain_is_inconclusive():
    observed = unknown_resistor(bypass_netlist(), "R1")
    assert bypass_result(observed, 1).status == "PASS"
    check = bypass_result(observed, 2)
    assert check.status == "NOT_APPLICABLE"
    assert "R1 → R2" in check.detail
    assert (
        bypass_result(observed.model_copy(update={"dnp_components": ("R2",)}), 2).status == "PASS"
    )


def test_known_bypass_still_fails_with_unknown_alternative():
    observed = unknown_resistor(bypass_netlist(), "R2")
    observed = observed.model_copy(
        update={"nets": {"VIN": ("F1.1", "R1.1", "R2.1"), "FUSED": ("F1.2", "R1.2", "R2.2")}}
    )
    assert bypass_result(observed, 1).status == "FAIL"
