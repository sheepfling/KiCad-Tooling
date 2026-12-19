"""Test-access evidence preserves native pin-number spelling."""

import pytest

from kicad_tooling.hwrepo.test_access import evaluate_test_access_checks
from kicad_tooling.hwrepo.test_access_copper import test_access_copper_checks as copper_checks
from tests.design_lint_fixtures.pcb_return_paths import pad
from tests.power_copper_snapshot_support import power_copper_snapshot
from tests.test_access_support import routed_access_requirement
from tests.test_control_inputs import control_netlist

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.pcb_lint]


@pytest.mark.parametrize("requested", ("A", "a"))
def test_native_pin_number_case_is_preserved(requested: str) -> None:
    observed = control_netlist()
    observed = observed.model_copy(
        update={
            "nets": {
                net: tuple("J1.A" if pin == "J1.9" else pin for pin in pins)
                for net, pins in observed.nets.items()
            },
            "component_pin_numbers": {**observed.component_pin_numbers, "J1": ("A",)},
            "pin_functions": {
                ("J1.A" if pin == "J1.9" else pin): value
                for pin, value in observed.pin_functions.items()
            },
            "pin_electrical_types": {
                ("J1.A" if pin == "J1.9" else pin): value
                for pin, value in observed.pin_electrical_types.items()
            },
        }
    )
    spec = routed_access_requirement()
    decision = spec.decisions[0]
    assert decision.mode == "required"
    endpoint = decision.endpoints[0].model_copy(update={"pin": f"J1.{requested}"})
    spec = spec.model_copy(
        update={"decisions": (decision.model_copy(update={"endpoints": (endpoint,)}),)}
    )
    expected = "PASS" if requested == "A" else "FAIL"
    assert evaluate_test_access_checks(spec, observed)[0].status == expected
    group = ("J1.A", "U1.1")
    snapshot = power_copper_snapshot(
        (
            pad("J1.A", "RESET_N", footprint=endpoint.footprint, connected=group),
            pad("U1.1", "RESET_N", footprint="Package_QFN:QFN-16", connected=group),
        )
    )
    assert copper_checks(spec, observed, snapshot, evidence_valid=True)[0].status == expected
