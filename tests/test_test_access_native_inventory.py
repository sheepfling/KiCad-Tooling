"""Test-access evidence must identify a unique native pin assignment."""

import pytest

from kicad_tooling.hwrepo.test_access import evaluate_test_access_checks
from tests.test_control_inputs import control_netlist
from tests.test_test_access import access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint]


@pytest.mark.parametrize("fault", ("none", "duplicate", "outside-inventory", "no-connect", "open"))
def test_test_access_rejects_contradictory_native_evidence(fault: str) -> None:
    observed = control_netlist()
    nets = dict(observed.nets)
    if fault == "duplicate":
        nets["RESET_N"] = (*nets["RESET_N"], "J1.9")
    if fault == "outside-inventory":
        nets["OTHER"] = ("J1.99",)
    updates = {"nets": nets}
    if fault == "no-connect":
        observed = observed.model_copy(update={"pin_electrical_types": {"J1.9": "no_connect"}})
    if fault == "open":
        observed = observed.model_copy(update={"unconnected_nets": {"open": ("J1.9",)}})
    observed = observed.model_copy(update=updates)
    rows = {row.id: row for row in evaluate_test_access_checks(access_requirement(), observed)}
    assert rows["test-access/schematic/reset-access"].status == (
        "PASS" if fault == "none" else "FAIL"
    )
