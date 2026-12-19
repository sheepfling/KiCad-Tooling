"""Test-access evidence cannot select case-colliding native identities."""

import pytest

from kicad_tooling.hwrepo.test_access import evaluate_test_access_checks
from tests.test_control_inputs import control_netlist
from tests.test_test_access import access_requirement

pytestmark = [pytest.mark.design_lint, pytest.mark.evidence_lint, pytest.mark.schematic_lint]


@pytest.mark.parametrize(
    "field", ("components", "component_symbols", "component_pin_numbers", "pin_electrical_types")
)
@pytest.mark.parametrize("reverse", (False, True))
def test_ambiguous_native_identity_cannot_pass(field: str, reverse: bool) -> None:
    observed = control_netlist()
    values = dict(getattr(observed, field))
    key = "J1.9" if field == "pin_electrical_types" else "J1"
    original = values.pop(key)
    conflicting = {
        "components": observed.components["J1"].model_copy(update={"footprint": "Wrong:Footprint"}),
        "component_symbols": "Wrong:Symbol",
        "component_pin_numbers": ("8",),
        "pin_electrical_types": "output",
    }[field]
    pair = [(key, original), (key.lower(), conflicting)]
    if reverse:
        pair.reverse()
    values.update(pair)
    observed = observed.model_copy(update={field: values})
    rows = evaluate_test_access_checks(access_requirement(), observed)
    assert rows[0].status == "FAIL"


def test_unique_native_identity_passes() -> None:
    assert evaluate_test_access_checks(access_requirement(), control_netlist())[0].status == "PASS"
