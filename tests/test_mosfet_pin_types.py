"""Reviewed MOSFET pin types gate dependent stress checks."""

import pytest

from kicad_tooling.hwrepo.mosfet_stress import mosfet_stress_checks
from tests.test_mosfet_stress import netlist, requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.component_lint]


@pytest.mark.parametrize(
    ("types", "expected"),
    [
        pytest.param({"Q1.1": "passive", "Q1.2": "input", "Q1.3": "passive"}, "PASS", id="match"),
        pytest.param(
            {"Q1.1": "passive", "Q1.2": "output", "Q1.3": "passive"}, "FAIL", id="changed"
        ),
        pytest.param({"Q1.1": "passive", "Q1.3": "passive"}, "FAIL", id="missing"),
    ],
)
def test_reviewed_pin_types_gate_stress(types: dict[str, str], expected: str) -> None:
    spec = requirement()
    rated = spec.requirements[0].model_copy(
        update={"expected_pin_electrical_types": ("passive", "input", "passive")}
    )
    spec = spec.model_copy(update={"requirements": (rated,)})
    observed = netlist().model_copy(update={"pin_electrical_types": types})
    checks = {row.id: row for row in mosfet_stress_checks(spec, observed)}
    assert checks["mosfet-stress/switch-q1/pin-gate"].status == expected
    assert checks["mosfet-stress/switch-q1/state-on/vgs"].status == (
        "PASS" if expected == "PASS" else "NOT_APPLICABLE"
    )
