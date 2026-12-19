"""Power ratings require reliable native pin evidence."""

import pytest

from kicad_tooling.hwrepo.component_power_ratings import component_power_rating_checks
from tests.test_fuse_interrupting import fuse_netlist, fuse_rating, fuse_spec

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint, pytest.mark.power_lint]


@pytest.mark.parametrize(
    "changes,expected",
    [
        ({}, "PASS"),
        ({"pin_electrical_types": {"F1.1": "no_connect"}}, "FAIL"),
        ({"unconnected_nets": {"open": ("F1.1",)}}, "FAIL"),
        ({"nets": {"VIN": ("F1.1", "F1.1"), "FUSED": ("F1.2",)}}, "FAIL"),
        ({"nets": {"VIN": ("F1.1",), "vin": (), "FUSED": ("F1.2",)}}, "PASS"),
        ({"nets": {"VIN": ("F1.1",), "vin": ("F1.1",), "FUSED": ("F1.2",)}}, "FAIL"),
        ({"nets": {"VIN": ("F1.1", "F1.3"), "FUSED": ("F1.2",)}}, "FAIL"),
        ({"pin_functions": {"f1.1": "1"}}, "FAIL"),
    ],
)
def test_power_rating_rejects_unreliable_native_pins(changes, expected):
    observed = fuse_netlist().model_copy(update=changes)
    checks = component_power_rating_checks(fuse_spec(fuse_rating()), observed)
    pin = next(c for c in checks if c.id.endswith("/pin-1"))
    assert pin.status == expected
    utilization = next(c for c in checks if c.id.endswith("/utilization"))
    assert utilization.status == ("PASS" if expected == "PASS" else "NOT_APPLICABLE")
