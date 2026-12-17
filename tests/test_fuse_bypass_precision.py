"""Exact decimal boundary controls for chained fuse bypasses."""

import pytest

from tests.test_fuse_bypass import bypass_netlist, bypass_result

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


def test_bypass_preserves_native_decimal_precision():
    observed = bypass_netlist()
    r1 = observed.components["R1"].model_copy(update={"value": "0.20000000000000000001"})
    r2 = observed.components["R2"].model_copy(update={"value": "0.3"})
    observed = observed.model_copy(
        update={"components": {**observed.components, "R1": r1, "R2": r2}}
    )
    assert bypass_result(observed, 2).status == "PASS"
    r1 = r1.model_copy(update={"value": "0.2"})
    observed = observed.model_copy(update={"components": {**observed.components, "R1": r1}})
    assert bypass_result(observed, 2).status == "FAIL"
